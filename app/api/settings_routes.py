"""Settings API: GET/POST /settings/app (sirf safe keys)."""
from typing import Any

from fastapi import Body, FastAPI, HTTPException

from app.services import app_settings as aps


def register_settings_routes(app: FastAPI, env_path=None) -> None:
    @app.get("/settings/app")
    def get_settings_app():
        return {"values": aps.get_app_settings(env_path), "restart_needed_for": list(aps.RESTART_NEEDED)}

    @app.post("/settings/app")
    def post_settings_app(body: dict[str, Any] = Body(...)):
        try:
            values = aps.update_app_settings(body, env_path)
        except aps.SettingsError as exc:
            raise HTTPException(422, str(exc))
        return {"values": values, "restart_needed_for": list(aps.RESTART_NEEDED),
                "message": "Saved. Restart the API server for AUTO_*, privacy and limit changes."}
