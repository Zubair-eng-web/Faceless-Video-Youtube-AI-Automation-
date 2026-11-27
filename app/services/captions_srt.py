"""SRT captions banana aur YouTube par upload karna (captions.insert, ~400 quota units).
Naye scope youtube.force-ssl ki zaroorat hai, purane token ko channel dobara connect karna hoga."""
from pathlib import Path

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from app.services import youtube as yt
from app.services.youtube_stats import token_scopes

CAPTION_QUOTA_UNITS = 400
LANG_CODES = {"english": "en", "hindi": "hi", "urdu": "ur", "arabic": "ar", "spanish": "es", "french": "fr"}
SENTENCE_END = (".", "!", "?", "\u061f", "\u0964", "\u06d4")


class CaptionError(RuntimeError):
    pass


def lang_code(language: str) -> str:
    """'Urdu' -> 'ur'. Pehle se code ho (ur, en-US) to wahi wapas."""
    s = (language or "").strip()
    return LANG_CODES.get(s.lower(), s.lower() or "en")


def fmt_srt_time(seconds: float) -> str:
    ms = max(int(round(float(seconds) * 1000)), 0)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cues_from_words(words, max_chars: int = 42, max_seconds: float = 5.0, pause: float = 0.8):
    """words = [(text, start, end), ...] -> [(start, end, text), ...]. Jumla khatam, lambi pause,
    zyada characters ya zyada waqt par naya cue."""
    cues, cur, cur_start, cur_end = [], [], 0.0, 0.0

    def flush():
        nonlocal cur
        if cur:
            cues.append((cur_start, cur_end, " ".join(cur)))
            cur = []

    for text, start, end in words:
        text = str(text).strip()
        if not text:
            continue
        start, end = float(start), float(end)
        if cur:
            too_long = len(" ".join(cur + [text])) > max_chars or end - cur_start > max_seconds
            if too_long or start - cur_end > pause:
                flush()
        if not cur:
            cur_start = start
        cur.append(text)
        cur_end = max(end, start)
        if text.endswith(SENTENCE_END):
            flush()
    flush()
    return cues


def build_srt(cues, min_seconds: float = 0.3) -> str:
    """Cues -> SRT text. Overlap nahi, har cue kam az kam min_seconds."""
    blocks, prev_end = [], 0.0
    for i, (start, end, text) in enumerate(cues, 1):
        start = max(float(start), prev_end)
        end = max(float(end), start + min_seconds)
        blocks.append(f"{i}\n{fmt_srt_time(start)} --> {fmt_srt_time(end)}\n{text}\n")
        prev_end = end
    return "\n".join(blocks)


def write_srt(cues, path) -> Path:
    if not cues:
        raise CaptionError("Koi caption cue nahi mili")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(build_srt(cues), encoding="utf-8")
    return p


def has_caption_scope(channel_id, tokens_dir=None) -> bool:
    return yt.SCOPE_FORCE_SSL in token_scopes(channel_id, tokens_dir)


def upload_caption(service, video_id: str, srt_path, language: str, name: str = "",
                   media_cls=MediaFileUpload) -> str:
    p = Path(srt_path)
    if not p.is_file() or p.stat().st_size == 0:
        raise CaptionError(f"SRT file nahi mili ya khali hai: {p}")
    body = {"snippet": {"videoId": video_id, "language": lang_code(language),
                        "name": name or language or "Captions", "isDraft": False}}
    media = media_cls(str(p), mimetype="application/octet-stream")
    try:
        resp = service.captions().insert(part="snippet", body=body, media_body=media).execute()
    except HttpError as exc:
        raise yt._translate(exc) from exc
    return resp.get("id", "")
