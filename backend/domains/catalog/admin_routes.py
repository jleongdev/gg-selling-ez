"""Admin catalogue moderation: list and soft-delete item listings."""

from fastapi import APIRouter, Depends, HTTPException

from domains.identity import verify_admin, write_audit

router = APIRouter()


@router.get("/items")
def admin_list_items():
    """List every live item (including sold), newest first. Soft-deleted items are hidden."""
    from core.connector import admin_supabase
    from domains.catalog.items import resolve_image_path

    res = admin_supabase.table("items").select("*").is_("deleted_at", "null").order("created_at", desc=True).execute()
    rows = res.data or []
    for row in rows:
        if "image_path" in row:
            row["image_path"] = resolve_image_path(row["image_path"])
    return rows


@router.delete("/items/{item_id}")
def admin_delete_item(item_id: str, admin: dict = Depends(verify_admin)):
    """Soft-delete a listing for platform moderation."""
    from domains.catalog.items import delete_item

    ok = delete_item(item_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Item not found or delete failed")
    write_audit(admin.get("user_id"), admin.get("email"), "item.delete", item_id, admin.get("ip"))
    return {"message": "Item deleted successfully"}
