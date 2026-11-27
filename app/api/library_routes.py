"""Character aur Voice library ke routes (Task 106): /library/*"""
from fastapi import HTTPException
from pydantic import BaseModel

from app.services import voice_library as lib


class ProfileBody(BaseModel):
    kind: str
    name: str
    language: str = "English"
    voice: str | None = None
    rate_pct: int = 0
    pitch_hz: int = 0
    description: str = ""


class ProfilePatch(BaseModel):
    name: str | None = None
    language: str | None = None
    voice: str | None = None
    rate_pct: int | None = None
    pitch_hz: int | None = None
    description: str | None = None


class PronunciationBody(BaseModel):
    language: str
    word: str
    spelling: str
    profile_id: int = 0


class ApplyBody(BaseModel):
    text: str
    language: str
    profile_id: int = 0


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except lib.LibraryNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except lib.LibraryDuplicate as exc:
        raise HTTPException(409, str(exc)) from exc
    except lib.LibraryError as exc:
        raise HTTPException(422, str(exc)) from exc


def register_library_routes(app, path):
    lib.init_tables(path)

    @app.get("/library/voices")
    def library_voices(language: str = "English"):
        return {"language": language, "voices": _call(lib.available_voices, language)}

    @app.get("/library/profiles")
    def library_profiles(kind: str | None = None, language: str | None = None):
        return _call(lib.list_profiles, path, kind, language)

    @app.post("/library/profiles", status_code=201)
    def library_profile_create(body: ProfileBody):
        return _call(lib.create_profile, path, body.kind, body.name, body.language, body.voice,
                     body.rate_pct, body.pitch_hz, body.description)

    @app.get("/library/profiles/{profile_id}")
    def library_profile_get(profile_id: int):
        return _call(lib.get_profile, path, profile_id)

    @app.put("/library/profiles/{profile_id}")
    def library_profile_update(profile_id: int, body: ProfilePatch):
        return _call(lib.update_profile, path, profile_id, **body.model_dump(exclude_none=True))

    @app.delete("/library/profiles/{profile_id}")
    def library_profile_delete(profile_id: int):
        _call(lib.delete_profile, path, profile_id)
        return {"deleted": True}

    @app.get("/library/profiles/{profile_id}/resolve")
    def library_profile_resolve(profile_id: int, text: str | None = None):
        return _call(lib.resolve_profile, path, profile_id, text)

    @app.get("/library/pronunciations")
    def library_pron_list(language: str | None = None, profile_id: int | None = None):
        return _call(lib.list_pronunciations, path, language, profile_id)

    @app.post("/library/pronunciations", status_code=201)
    def library_pron_add(body: PronunciationBody):
        return _call(lib.add_pronunciation, path, body.language, body.word, body.spelling, body.profile_id)

    @app.post("/library/pronunciations/apply")
    def library_pron_apply(body: ApplyBody):
        return {"text": _call(lib.apply_pronunciation, path, body.text, body.language, body.profile_id)}

    @app.delete("/library/pronunciations/{rule_id}")
    def library_pron_delete(rule_id: int):
        _call(lib.delete_pronunciation, path, rule_id)
        return {"deleted": True}

    @app.get("/library/assets")
    def library_assets(kind: str | None = None, profile_id: int | None = None):
        return _call(lib.list_assets, path, kind, profile_id)

    @app.delete("/library/assets/{asset_id}")
    def library_asset_delete(asset_id: int):
        _call(lib.delete_asset, path, asset_id)
        return {"deleted": True}