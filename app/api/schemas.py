"""API ke request models."""
from typing import Literal

from pydantic import BaseModel, Field


class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    niche: str = ""
    language: str = "English"
    voice: str | None = None


class GenerateRequest(BaseModel):
    topic: str | None = None
    channel_id: int | None = None
    niche: str | None = None
    language: str | None = None
    seconds: int = Field(40, ge=15, le=90)
    voice: str | None = None
    music_mode: Literal["auto", "manual", "off"] = "auto"
    music_track_id: str | None = Field(default=None, max_length=400)
    music_volume: float | None = Field(default=None, ge=0.0, le=1.0)
    music_duck: bool = True
