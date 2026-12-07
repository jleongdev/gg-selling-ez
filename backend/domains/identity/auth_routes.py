"""
Buyer authentication. The backend talks to Supabase; the browser gets a cookie.

Every route here used to be a `supabase.auth.*` call in the SPA, which is why the
buyer's access token had to be readable by JavaScript in the first place. Moving
the calls behind the API is what lets the session become an opaque id the page
cannot read (SPEC-093, ADR-0028).

Shapes worth knowing:
  * Success returns the *user*, never a token. If a response body here ever grows
    an `access_token`, the whole exercise is undone.
  * The email flows (confirm signup, recovery, email change) and the OAuth return
    all land on `GET /auth/callback`, which establishes the session server-side
    and then 302s into the SPA. The browser never holds the code.
  * Failures are deliberately vague on the login path and deliberately identical
    on the forgot-password path, so neither can be used to enumerate accounts.
"""

import json
import time
from urllib.parse import quote_plus, urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from core.cache import check_rate_limit
from core.connector import admin_supabase, new_user_client
from core.csrf import USER_SCOPE, generate_csrf_token, set_csrf_cookie, verify_user_csrf_token
from core.env import (
    API_BASE_URL,
    FRONTEND_URL,
    SUPABASE_URL,
    USER_COOKIE_NAME,
    USER_PKCE_COOKIE_NAME,
)
from core.ip import get_client_ip
from core.logger import logger
from core.media import media_url
from core.schemas import AuthCredentialsRequest, AuthEmailRequest, AuthPasswordResetRequest
from core.security import verify_turnstile
from domains.identity.auth_middleware import verify_user_token
from domains.identity.user_session import (
    clear_pkce_cookie,
    clear_recovery_flag,
    clear_session_cookies,
    clear_signup_cookie,
    new_pkce_pair,
    open_session_for,
    read_session,
    read_signup_cookie,
    revoke_other_sessions,
    set_pkce_cookie,
    set_signup_cookie,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# Audit SEC-14. Turnstile makes a guess cost a solve, not a limit on how many
# one account takes. Per address+IP first, then per address from anywhere —
# the same pair the console login uses (SPEC-104), set wider because buyers
# mistype more and a lockout here costs a sale.
_LOGIN_MAX, _LOGIN_WINDOW = 10, 900
_LOGIN_ACCOUNT_MAX = 30
# Audit SEC-23: backstop register and password-recovery email dispatch if
# Turnstile is degraded or bypassed in non-prod.
_REGISTER_MAX, _REGISTER_WINDOW = 5, 900
_FORGOT_MAX, _FORGOT_WINDOW = 5, 900

_CALLBACK_URL = f"{API_BASE_URL}/auth/callback"


def _safe_next(value: str | None) -> str:
    """A post-auth landing path, restricted to this app.

    The value reaches us from a query string, so an absolute or protocol-relative
    URL here would turn every auth route into an open redirect — mirrors
    `safeRedirectPath` on the frontend.
    """
    if not value or not value.startswith("/") or value.startswith("//") or value.startswith("/\\"):
        return "/"
    return value


# Where each kind of link should put the visitor once the session is open. An
# email link has no `next` (nothing started it in this browser), so without this
# every confirmation would silently land on the homepage and leave the person
# wondering whether it worked.
_EMAIL_CHANGE_HALF_DONE = "/profile?status=email_change_pending"

_EMAIL_LINK_LANDINGS = {
    "recovery": "/reset-password",
    "signup": "/confirm?status=confirmed&signed_in=1",
    "invite": "/confirm?status=confirmed&signed_in=1",
    "email_change": "/profile?status=email_updated",
}


def _landing_for(link_type: str | None, stored_next: str | None) -> str:
    """The SPA path to 302 to after a successful callback."""
    if link_type in _EMAIL_LINK_LANDINGS:
        return _EMAIL_LINK_LANDINGS[link_type]
    return _safe_next(stored_next)


def _user_payload(user) -> dict:
    """The subset of the Supabase user the SPA actually renders.

    An uploaded avatar is stored as a media key (SPEC-108); the SPA gets its
    CDN URL. A provider's `avatar_url` passes through `media_url` unchanged.
    """
    metadata = dict(getattr(user, "user_metadata", None) or {})
    for field in ("custom_avatar_url", "avatar_url"):
        if metadata.get(field):
            metadata[field] = media_url(metadata[field])
    return {
        "id": getattr(user, "id", None),
        "email": getattr(user, "email", None),
        "user_metadata": metadata,
    }


# ---------------------------------------------------------------------------
# Password
# ---------------------------------------------------------------------------


@router.post("/login", dependencies=[Depends(verify_turnstile)])
def login(payload: AuthCredentialsRequest, request: Request, response: Response):
    """Exchange credentials for a session cookie.

    Turnstile-gated for the same reason admin login is: this is an
    unauthenticated credential endpoint, and the per-IP limiter alone does not
    make one cheap to grind.
    """
    email = payload.email.strip().lower()
    # An address already refused here never reaches the account counter, so one
    # attacker cannot spend the owner's budget from everywhere.
    if not check_rate_limit(f"login:{email}:{get_client_ip(request)}", _LOGIN_MAX, _LOGIN_WINDOW):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Please wait a few minutes.")
    if not check_rate_limit(f"login:acct:{email}", _LOGIN_ACCOUNT_MAX, _LOGIN_WINDOW):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Please wait a few minutes.")

    client = new_user_client()
    try:
        result = client.auth.sign_in_with_password({"email": email, "password": payload.password})
    except Exception:
        # One message for wrong password, unknown address and unconfirmed
        # account alike — the three are not distinguishable from outside.
        raise HTTPException(status_code=401, detail="Invalid email or password") from None

    session = getattr(result, "session", None)
    if not session or not getattr(session, "access_token", None):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    open_session_for(response, session)
    return {"user": _user_payload(session.user)}


# A confirmation link opened in a browser that did not register: the address is
# confirmed (Supabase checked the link before redirecting), but no session opens.
_CONFIRMED_ELSEWHERE = "/confirm?status=confirmed"


def _signup_verifier(client) -> str | None:
    """The PKCE verifier supabase-py stored for the sign-up it just sent.

    With the PKCE flow the confirmation link returns `?code=`, which is
    redeemable only with this verifier. The client is thrown away after the
    request, so the verifier must leave with the browser (in the sign-up cookie)
    or the link can never sign anyone in.
    """
    auth = getattr(client, "auth", None)
    storage = getattr(auth, "_storage", None)
    key = getattr(auth, "_storage_key", None)
    if storage is None or not isinstance(key, str):
        return None
    try:
        stored = storage.get_item(f"{key}-code-verifier")
    except Exception:  # noqa: BLE001 — a missing verifier only costs the auto sign-in
        return None
    return stored.partition("/")[0] if isinstance(stored, str) and stored else None


@router.post("/register", dependencies=[Depends(verify_turnstile)])
def register(payload: AuthCredentialsRequest, request: Request, response: Response):
    """Create an account. Confirmation happens through the emailed link.

    No session is opened here even when Supabase returns one (it does when email
    confirmation is disabled): sign-in is `/auth/login`'s job, and keeping the
    two apart means there is exactly one place that mints a cookie.
    """
    email = payload.email.strip().lower()
    if not check_rate_limit(f"register:{email}:{get_client_ip(request)}", _REGISTER_MAX, _REGISTER_WINDOW):
        raise HTTPException(status_code=429, detail="Too many registration attempts. Please wait a few minutes.")

    client = new_user_client()
    try:
        client.auth.sign_up(
            {
                "email": email,
                "password": payload.password,
                "options": {"email_redirect_to": _CALLBACK_URL},
            }
        )
    except Exception as e:
        message = str(e).lower()
        if "already" in message or "registered" in message:
            # Supabase itself is ambiguous here by design; stay ambiguous.
            return {"confirmation_sent": True}
        logger.warning(f"Sign-up failed: {e}")
        raise HTTPException(status_code=400, detail="Could not create that account") from None

    # Only this browser gets signed in by the emailed link (see set_signup_cookie).
    set_signup_cookie(response, _signup_verifier(client), email)
    return {"confirmation_sent": True}


@router.post("/logout", dependencies=[Depends(verify_user_csrf_token)])
def logout(request: Request, response: Response):
    """End the session. Safe to call without one."""
    clear_session_cookies(request, response)
    return {"message": "Logged out"}


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------


@router.get("/session")
def session(request: Request, response: Response):
    """Who the cookie belongs to. The SPA's boot call and its route guard.

    Also re-issues the CSRF cookie, which has a shorter life in practice than the
    session: a browser that dropped it (private-mode eviction, a clear-on-exit
    setting) would otherwise be authenticated but unable to POST anything.
    """
    sid = request.cookies.get(USER_COOKIE_NAME, "")
    stored = read_session(sid) if sid else None
    if not stored:
        raise HTTPException(status_code=401, detail="No session")

    client = new_user_client()
    try:
        user_response = client.auth.get_user(stored["access_token"])
        user = getattr(user_response, "user", None)
    except Exception:
        user = None

    if not user:
        raise HTTPException(status_code=401, detail="No session")

    set_csrf_cookie(response, generate_csrf_token(sid, USER_SCOPE), USER_SCOPE)
    return {"user": _user_payload(user)}


# ---------------------------------------------------------------------------
# OAuth (PKCE, brokered server-side)
# ---------------------------------------------------------------------------


@router.get("/oauth/start")
def oauth_start(response: Response, provider: str = "google", next: str = "/"):
    """Begin an OAuth sign-in.

    We build the authorize URL and own the PKCE verifier ourselves rather than
    calling `sign_in_with_oauth`, because the SDK stores the verifier in the
    client's own storage — and this client is a throwaway that will not exist by
    the time the callback arrives.
    """
    if provider not in ("google",):
        raise HTTPException(status_code=400, detail="Unsupported provider")

    verifier, challenge = new_pkce_pair()
    query = urlencode(
        {
            "provider": provider,
            "redirect_to": _CALLBACK_URL,
            "code_challenge": challenge,
            "code_challenge_method": "s256",
        }
    )
    redirect = RedirectResponse(url=f"{SUPABASE_URL}/auth/v1/authorize?{query}", status_code=302)
    set_pkce_cookie(redirect, verifier, _safe_next(next))
    return redirect


@router.get("/callback")
def callback(
    request: Request,
    code: str | None = None,
    token_hash: str | None = None,
    type: str | None = None,
    error_description: str | None = None,
    change: str | None = None,
):
    """Where every Supabase redirect lands: OAuth, signup confirm, recovery, email change.

    Two shapes arrive here. `?code=` is the PKCE authorization code from an OAuth
    round trip, redeemable only with the verifier in the cookie we set at
    `/oauth/start`. `?token_hash=&type=` is what the email templates carry. Both
    end the same way — a session on the server, a cookie on the browser, and a
    302 into the SPA with nothing sensitive in the URL.
    """
    verifier = None
    stored_next = None
    raw_pkce = request.cookies.get(USER_PKCE_COOKIE_NAME)
    if raw_pkce:
        try:
            parsed = json.loads(raw_pkce)
            verifier, stored_next = parsed.get("v"), parsed.get("r")
        except (TypeError, ValueError):
            verifier, stored_next = None, None

    signup_verifier, signup_email = read_signup_cookie(request)

    def _leave(path: str, session=None, *, is_recovery: bool = False, signup_done: bool = False) -> RedirectResponse:
        """One exit: 302 into the SPA, session attached if we have one, verifier
        expired either way — it is single-use by construction."""
        redirect = RedirectResponse(url=f"{FRONTEND_URL}{path}", status_code=302)
        if session is not None:
            open_session_for(redirect, session, is_recovery=is_recovery)
        clear_pkce_cookie(redirect)
        if signup_done:
            clear_signup_cookie(redirect)
        return redirect

    if error_description:
        return _leave(f"/login?error={quote_plus(error_description)}")

    client = new_user_client()
    supabase_session = None

    if code:
        # An OAuth round trip carries the nl_pkce verifier; a sign-up confirmation
        # link opened in the registering browser carries the nl_signup one.
        for candidate, link_type in ((verifier, None), (signup_verifier, "signup")):
            if not candidate:
                continue
            try:
                result = client.auth.exchange_code_for_session(
                    {"auth_code": code, "code_verifier": candidate, "redirect_to": _CALLBACK_URL}
                )
            except Exception as e:
                logger.info(f"Auth callback code exchange rejected: {e}")
                continue
            supabase_session = getattr(result, "session", None)
            if supabase_session and getattr(supabase_session, "access_token", None):
                return _leave(_landing_for(link_type, stored_next), supabase_session, signup_done=link_type == "signup")

        if not verifier and not signup_verifier:
            # GoTrue only issues a code after it has verified the emailed link,
            # so a code with no verifier in this browser is a sign-up confirmed
            # from another browser. The address is confirmed; nobody signs in.
            return _leave(_CONFIRMED_ELSEWHERE)
        return _leave("/login?error=link_invalid", signup_done=bool(signup_verifier) and not verifier)

    if change and type == "email_change":
        # Our email-change links (SPEC-089) carry an id, not a token.
        from domains.identity.email_change import redeem_email_change_link

        params = redeem_email_change_link(change)
        if not params:
            return _leave("/login?error=link_invalid")
        try:
            result = client.auth.verify_otp(params)
        except Exception as e:
            logger.info(f"Email change link rejected: {e}")
            return _leave("/login?error=link_invalid")
        supabase_session = getattr(result, "session", None)
        if not supabase_session or not getattr(supabase_session, "access_token", None):
            # One of the two addresses confirmed; the other link is still open.
            return _leave(_EMAIL_CHANGE_HALF_DONE)
        return _leave(_landing_for("email_change", stored_next), supabase_session)

    try:
        if token_hash and type:
            result = client.auth.verify_otp({"token_hash": token_hash, "type": type})
            supabase_session = getattr(result, "session", None)
    except Exception as e:
        logger.info(f"Auth callback rejected: {e}")
        supabase_session = None

    if not supabase_session or not getattr(supabase_session, "access_token", None):
        return _leave("/login?error=link_invalid")

    if type in ("signup", "invite"):
        user_email = (getattr(getattr(supabase_session, "user", None), "email", "") or "").lower()
        if not signup_email or signup_email.lower() != user_email:
            # Confirmed, but this is not the browser that registered.
            return _leave(_CONFIRMED_ELSEWHERE)
        return _leave(_landing_for(type, stored_next), supabase_session, signup_done=True)

    return _leave(_landing_for(type, stored_next), supabase_session, is_recovery=(type == "recovery"))


# ---------------------------------------------------------------------------
# Password recovery
# ---------------------------------------------------------------------------


def _send_recovery_link(email: str) -> bool:
    """Mint a recovery token_hash and email the link ourselves (SPEC-088).

    Supabase's default recovery email returns `?code=`, which only redeems
    with a PKCE verifier this API never keeps. The callback then could not
    open a recovery session, so the reset form never appeared. A token_hash
    link verifies in any browser. Returns True when the request is handled:
    sent, or no such account (which must look the same to the caller).
    """
    from core.email_service import send_password_reset_email

    try:
        result = admin_supabase.auth.admin.generate_link(
            {"type": "recovery", "email": email, "options": {"redirect_to": _CALLBACK_URL}}
        )
        token_hash = getattr(getattr(result, "properties", None), "hashed_token", None)
    except Exception as e:  # noqa: BLE001 — unknown address; never disclosed
        logger.info(f"Password reset link not generated: {e}")
        return True
    if not token_hash:
        return False
    url = f"{_CALLBACK_URL}?{urlencode({'token_hash': token_hash, 'type': 'recovery'})}"
    return send_password_reset_email(email, url)


@router.post("/password/forgot", dependencies=[Depends(verify_turnstile)])
def password_forgot(payload: AuthEmailRequest, request: Request):
    """Send a recovery link. Always reports success.

    Whether the address has an account is not this endpoint's to disclose, so the
    response and its timing do not vary.
    """
    email = payload.email.strip().lower()
    if not check_rate_limit(f"forgot:{email}:{get_client_ip(request)}", _FORGOT_MAX, _FORGOT_WINDOW):
        raise HTTPException(status_code=429, detail="Too many password reset requests. Please wait a few minutes.")

    if _send_recovery_link(email):
        return {"sent": True}

    # Our mailer is unavailable: let Supabase send its own email instead.
    client = new_user_client()
    try:
        client.auth.reset_password_email(
            email,
            {"redirect_to": _CALLBACK_URL},
        )
    except Exception as e:
        logger.info(f"Password reset request not delivered: {e}")

    return {"sent": True}


@router.post("/password/reset", dependencies=[Depends(verify_user_csrf_token)])
def password_reset(payload: AuthPasswordResetRequest, request: Request, user_id: str = Depends(verify_user_token)):
    """Set a new password, using the recovery session the callback established.

    This is the one password change that does not ask for the current one — the
    emailed link is the factor. `PUT /user/{id}/password` remains the path for a
    signed-in change and still costs the old password (SPEC-056 #3).
    """
    sid = request.cookies.get(USER_COOKIE_NAME, "")
    stored = read_session(sid) if sid else None
    if not stored:
        raise HTTPException(status_code=401, detail="No recovery session")
    # SPEC-116 (SEC-17): an ordinary login/OAuth session must not bypass
    # `current_password` verification on PUT /user/{id}/password.
    if not stored.get("is_recovery"):
        raise HTTPException(status_code=403, detail="Password reset requires a recovery link")

    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    client = new_user_client()
    try:
        client.auth.set_session(stored["access_token"], stored["refresh_token"])
        client.auth.update_user({"password": payload.new_password})
    except Exception as e:
        logger.warning(f"Password reset failed for {user_id}: {e}")
        raise HTTPException(status_code=400, detail="Could not update the password") from None
    finally:
        try:
            client.auth.sign_out()
        except Exception as e:
            logger.debug(f"Best-effort sign_out failed (ignored): {e}")

    # Single-use recovery authority + evict every other session (SEC-10 / SEC-17).
    clear_recovery_flag(sid)
    revoke_other_sessions(user_id, keep_sid=sid)
    return {"updated": True, "at": int(time.time())}
