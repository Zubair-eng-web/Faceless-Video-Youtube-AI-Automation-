"""Notification Center routes: list, unread count, mark read, clear read."""
from fastapi import FastAPI, HTTPException, Query

from app.services import notifications as nf
from app.services.queue_notify import sync_all


def register_notification_routes(app: FastAPI, path) -> None:
    @app.get("/notifications")
    def list_notifications(unread_only: bool = False, limit: int = Query(100, ge=1, le=500)):
        sync_all(path)
        return {"items": nf.list_items(path, unread_only, limit), "unread": nf.unread_count(path)}

    @app.get("/notifications/unread-count")
    def notifications_unread():
        sync_all(path)
        return {"unread": nf.unread_count(path)}

    @app.post("/notifications/read-all")
    def notifications_read_all():
        return {"marked": nf.mark_all_read(path)}

    @app.post("/notifications/clear-read")
    def notifications_clear_read():
        return {"deleted": nf.clear_read(path)}

    @app.post("/notifications/{nid}/read")
    def notification_read(nid: int):
        if not nf.mark_read(path, nid):
            raise HTTPException(404, "Notification not found")
        return {"id": nid, "is_read": True}