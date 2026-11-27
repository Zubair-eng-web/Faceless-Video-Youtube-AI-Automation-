"""MCP server: Claude se Faceless Video AI ko control karna.
Ye sirf maujooda FastAPI endpoints call karta hai. YouTube upload phir bhi
connected channel ke OAuth token se hota hai (scripts.connect_youtube).
Chalane se pehle API server (port 8001) chalna chahiye.
"""
from __future__ import annotations

import os
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
mcp = FastMCP("faceless-video")


def _env(name: str, default: str = "") -> str:
    if os.environ.get(name):
        return os.environ[name]
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == name:
                return v.strip().strip('"').strip("'")
    return default


def _call(method: str, path: str, body: dict | None = None):
    base = _env("API_URL", "http://127.0.0.1:8001").rstrip("/")
    headers = {}
    token = _env("API_TOKEN")
    if token:
        headers["X-API-Key"] = token
    try:
        r = httpx.request(method, base + path, json=body, headers=headers, timeout=60)
    except httpx.HTTPError as e:
        return {"error": f"API se rabta nahi hua ({e}). Kya API server chal raha hai?"}
    try:
        data = r.json()
    except ValueError:
        data = {"text": r.text[:500]}
    if r.status_code >= 400:
        return {"error": r.status_code, "detail": data}
    return data


@mcp.tool()
def list_videos() -> object:
    """Saari videos ki list (id, title, status, channel)."""
    return _call("GET", "/videos")


@mcp.tool()
def get_video(video_id: int) -> object:
    """Ek video ki poori detail (quality, fact-check, SEO)."""
    return _call("GET", f"/videos/{video_id}")


@mcp.tool()
def list_channels() -> object:
    """Channels ki list."""
    return _call("GET", "/channels")


@mcp.tool()
def youtube_status(channel_id: int) -> object:
    """Channel YouTube se connected hai ya nahi."""
    return _call("GET", f"/channels/{channel_id}/youtube/status")


@mcp.tool()
def publishing_status() -> object:
    """Publishing ki halat (scheduled, failed, AUTO_PUBLISH)."""
    return _call("GET", "/publishing")


@mcp.tool()
def approve_video(video_id: int, is_long: bool = False) -> object:
    """Video approve karein. Pehle video khud review karein."""
    path = f"/videos/{video_id}/long/approve" if is_long else f"/videos/{video_id}/approve"
    return _call("POST", path)


@mcp.tool()
def schedule_video(video_id: int, publish_at: str) -> object:
    """Approved video ko schedule karein. publish_at ISO format (2026-12-01T10:00:00).
    Field ka naam /docs se verify karein."""
    return _call("POST", f"/videos/{video_id}/schedule", {"publish_at": publish_at})


@mcp.tool()
def unschedule_video(video_id: int) -> object:
    """Schedule hata dein."""
    return _call("POST", f"/videos/{video_id}/unschedule")


@mcp.tool()
def publish_video(video_id: int, confirm: bool = False) -> object:
    """Video abhi YouTube par upload karein. confirm=True zaroori hai."""
    if not confirm:
        return {"error": "Publish ke liye confirm=True dein. Pehle approve aur review zaroor karein."}
    return _call("POST", f"/videos/{video_id}/publish")


@mcp.tool()
def retry_publish(video_id: int) -> object:
    """Failed publish dobara chalayen."""
    return _call("POST", f"/videos/{video_id}/retry-publish")


if __name__ == "__main__":
    mcp.run()