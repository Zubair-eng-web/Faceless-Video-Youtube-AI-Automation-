"""Task 112: /social/presets aur /social/validate."""
from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.services import social_presets


class ValidateRequest(BaseModel):
    preset: str
    metadata: dict = Field(default_factory=dict)


def register_social_routes(app) -> None:
    @app.get("/social/presets")
    def social_presets_list():
        return {"presets": social_presets.list_presets()}

    @app.post("/social/validate")
    def social_validate(req: ValidateRequest):
        try:
            return social_presets.publishing_checklist(req.preset, req.metadata)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))