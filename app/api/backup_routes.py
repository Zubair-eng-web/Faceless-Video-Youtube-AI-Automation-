"""Backup API: /backups (list), POST /backups/database, /backups/config, /backups/restore, /backups/recover."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.core.context import scoped_user_id
from app.services import backup_center as bc


class RestoreBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    confirm: bool = False


def register_backup_routes(app: FastAPI, path, base=None) -> None:
    def admin_only():
        if scoped_user_id() is not None:
            raise HTTPException(403, "Only an admin can run backups")

    def guard(fn, *a, **k):
        try:
            return fn(*a, **k)
        except bc.BackupError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/backups")
    def backups():
        admin_only()
        return {"backups": bc.history(base), "usage": bc.disk_usage(base)}

    @app.post("/backups/database", status_code=201)
    def make_db():
        admin_only()
        return guard(bc.backup_database, path, base)

    @app.post("/backups/config", status_code=201)
    def make_config():
        admin_only()
        return guard(bc.backup_config, None, base)

    @app.post("/backups/restore")
    def restore(body: RestoreBody):
        admin_only()
        if not body.confirm:
            raise HTTPException(422, "Restore needs confirmation")
        return guard(bc.restore_database, path, body.name, base)

    @app.post("/backups/recover")
    def recover():
        admin_only()
        return guard(bc.recover_interrupted, path)