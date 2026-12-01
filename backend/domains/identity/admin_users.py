"""Admin user and Telegram seller moderation."""

from fastapi import APIRouter, Depends, HTTPException

from core import bus
from core.cache import cache_ban_status
from core.logger import logger
from core.media import media_store
from core.schemas import BanRequest
from domains.identity.admin_session import verify_admin, write_audit
from domains.identity.sellers import SellerService
from domains.identity.services import IdentityService
from domains.identity.user_session import revoke_other_sessions

from .profiles import resolve_avatar_url

router = APIRouter()


@router.get("/sellers")
def get_all_sellers():
    """List all Telegram consignment sellers for the Admin Console."""
    return SellerService.list_telegram_sellers()


@router.get("/users")
def get_all_users():
    """Get all buyer users with their profiles and AI toggle status."""
    from core.connector import admin_supabase

    try:
        users_response = IdentityService.list_all_users(admin_supabase)
        profiles = admin_supabase.table("user_profiles").select("*").execute()
        settings_map = bus.ask("negotiation.ai_settings_map", {})

        profiles_map = {p["id"]: p for p in (profiles.data or [])}

        users = []
        for user in users_response:
            user_id = user.id
            profile = profiles_map.get(user_id, {})
            setting = settings_map.get(user_id, {})
            meta = user.user_metadata or {}

            display_name = (
                meta.get("display_name")
                or profile.get("display_name")
                or (user.email.split("@")[0] if user.email else "User")
            )
            avatar_url = resolve_avatar_url(meta, profile)

            users.append(
                {
                    "id": user_id,
                    "email": user.email,
                    "display_name": display_name,
                    "avatar_url": avatar_url,
                    "is_banned": profile.get("is_banned", False),
                    "ai_enabled": setting.get("ai_enabled", True),
                    "created_at": user.created_at,
                }
            )

        return users
    except Exception as e:
        logger.error(f"Error in get_all_users: {e}")
        raise HTTPException(status_code=500, detail="Failed to load users") from e


@router.put("/users/{user_id}/ban")
def ban_user(user_id: str, request: BanRequest, admin: dict = Depends(verify_admin)):
    """Ban or unban a buyer user."""
    from core.connector import admin_supabase
    from domains.identity.admin_session import _is_admin_user

    if request.is_banned:
        if user_id == admin.get("user_id"):
            raise HTTPException(status_code=400, detail="You cannot ban your own account")
        try:
            target = admin_supabase.auth.admin.get_user_by_id(user_id)
            if target and target.user and _is_admin_user(target.user):
                raise HTTPException(status_code=403, detail="Cannot ban an admin account")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Could not verify admin status for {user_id}: {e}")

    admin_supabase.table("user_profiles").upsert(
        {"id": user_id, "is_banned": request.is_banned, "updated_at": "now()"}
    ).execute()

    try:
        admin_supabase.auth.admin.update_user_by_id(
            user_id,
            {"ban_duration": "876000h" if request.is_banned else "none"},
        )
    except Exception as e:
        logger.error(f"Failed to set Supabase auth ban for {user_id}: {e}")

    from core.cache import invalidate_ban_status

    invalidate_ban_status(user_id)
    if request.is_banned:
        revoke_other_sessions(user_id, keep_sid=None)

    write_audit(
        admin.get("user_id"),
        admin.get("email"),
        "user.ban" if request.is_banned else "user.unban",
        user_id,
        admin.get("ip"),
    )
    return {"message": f"User {'banned' if request.is_banned else 'unbanned'} successfully"}


@router.delete("/users/{user_id}")
def admin_delete_user(user_id: str, admin: dict = Depends(verify_admin)):
    """Permanently delete a buyer account while retaining business orders."""
    from core.connector import admin_supabase

    bus.emit("user.deleted", user_id=user_id)
    IdentityService.purge_user_profile(user_id)

    try:
        admin_supabase.auth.admin.delete_user(user_id)
    except Exception as e:
        logger.error(f"Error deleting auth user {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete user") from e

    revoke_other_sessions(user_id, keep_sid=None)
    cache_ban_status(user_id, True, ttl=2 * 3600)
    try:
        keys = media_store.list(f"avatars/{user_id}/") + media_store.list(f"avatars/{user_id}_")
        if keys:
            media_store.delete(keys)
    except Exception as e:
        logger.warning(f"Avatar cleanup failed for admin-deleted user {user_id}: {e}")

    write_audit(admin.get("user_id"), admin.get("email"), "user.delete", user_id, admin.get("ip"))
    return {"message": "User deleted successfully"}
