"""Admin chat monitoring: read-only conversation list and history."""

from fastapi import APIRouter, HTTPException

from core.logger import logger
from domains.identity import IdentityService

router = APIRouter()


@router.get("/chats")
def get_all_chats():
    """Get read-only list of all buyer conversations with user metadata and AI status."""
    from core.connector import admin_supabase
    from domains.negotiation.memory import conversation_memory

    profiles_map = {}
    users_map = {}
    settings_map = {}
    try:
        profiles_map = IdentityService.get_display_profiles()
        for u in IdentityService.list_all_users(admin_supabase):
            users_map[u.id] = u
        settings = admin_supabase.table("chat_settings").select("user_id, ai_enabled").execute()
        settings_map = {s.get("user_id"): s for s in (settings.data or []) if s.get("user_id")}
    except Exception as e:
        logger.warning(f"Could not enrich chats with user info: {e}")

    def _user_info(user_id: str):
        user = users_map.get(user_id)
        profile = profiles_map.get(user_id, {})
        meta = (user.user_metadata or {}) if user else {}
        email = user.email if user else None
        display_name = (
            meta.get("display_name")
            or profile.get("display_name")
            or (email.split("@")[0] if email else "Unknown user")
        )
        return {
            "display_name": display_name,
            "avatar_url": IdentityService.resolve_avatar_url(meta, profile),
            "email": email,
            "created_at": getattr(user, "created_at", None) if user else None,
            "is_banned": bool(profile.get("is_banned", False)),
        }

    try:
        inbox = conversation_memory.get_inbox()
    except Exception as e:
        logger.error(f"Could not load the chat inbox: {e}")
        raise HTTPException(status_code=503, detail="Could not load conversations") from e

    chats = []
    for user_id, summary in inbox.items():
        setting = settings_map.get(user_id, {})
        info = _user_info(user_id)
        chats.append(
            {
                "user_id": user_id,
                "display_name": info["display_name"],
                "avatar_url": info["avatar_url"],
                "email": info["email"],
                "created_at": info["created_at"],
                "is_banned": info["is_banned"],
                "message_count": int(summary.get("message_count") or 0),
                "last_message": (summary.get("last_content") or "")[:100],
                "last_role": summary.get("last_role") or "",
                "ai_enabled": setting.get("ai_enabled", True),
                "last_activity": summary.get("last_activity"),
            }
        )

    return chats


@router.get("/chats/{user_id}")
def get_user_chat(user_id: str, limit: int = 10, offset: int = 0):
    """Get a specific buyer's conversation history (read-only)."""
    from domains.negotiation.memory import conversation_memory

    history = conversation_memory.get_history(user_id, limit=limit, offset=offset)
    return {"user_id": user_id, "messages": history}
