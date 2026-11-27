"""Shayari ka SEO (title, description, hashtags) aur thumbnail (Task 92)."""
from pathlib import Path

from app.agents.seo_agent import SEODraft, SEOPack, finalize_seo
from app.core.config import settings

SYSTEM = (
    "You are a YouTube Shorts SEO specialist for poetry videos. Be honest: never invent facts about the poet, "
    "never claim the poem is by a famous poet unless the rights data says so, never quote more than the first line."
)
DISCLOSURE = "Voice and music in this video are AI-generated."


def poet_name(poem) -> str:
    return str((poem.get("rights") or {}).get("poet") or "").strip()


def build_prompt(poem, analysis) -> str:
    a = analysis or {}
    lang = poem.get("language") or "English"
    lines = poem["units"][0]["lines"][:2]
    poet = poet_name(poem)
    return (
        f"Poetry language: {lang}\n"
        f"Opening lines: {' / '.join(lines)}\n"
        f"Emotion: {a.get('overall_emotion') or 'neutral'}\n"
        f"Theme: {a.get('theme') or '-'}\n"
        f"Summary: {a.get('summary') or '-'}\n"
        f"Poet (only if given): {poet or 'not given'}\n\n"
        f"Write the publishing details in {lang}:\n"
        "- title: under 70 characters, emotional but accurate.\n"
        "- description: 2 sentences about the feeling of the poem, then one line asking viewers to follow. No hashtags.\n"
        "- hashtags: 5 to 7 short relevant hashtags, written without the # sign.\n"
        "- tags: 8 to 12 search keywords or short phrases.\n"
        f"- thumbnail_text: 2 to 5 striking words in {lang}, taken from the poem or its theme.\n"
        "Do not invent facts about the poet."
    )


def fallback_draft(poem, analysis) -> SEODraft:
    a = analysis or {}
    first = poem["units"][0]["lines"][0]
    lang = poem.get("language") or "English"
    emotion = a.get("overall_emotion") or "poetry"
    return SEODraft(
        title=(poem.get("title") or first)[:90],
        description=first + "\n\nFollow for more poetry.",
        hashtags=["shayari", "poetry", lang.replace(" ", ""), emotion],
        tags=["shayari", "poetry", lang, emotion, "short poem"],
        thumbnail_text=" ".join(first.split()[:4]),
    )


def generate_shayari_seo(poem, analysis, client=None) -> SEOPack:
    """Gemini se SEO (1 request). Fail ho to local fallback. Credit aur AI disclosure description mein jorte hain."""
    try:
        if client is None:
            from app.services.gemini_client import make_gemini_client
            client = make_gemini_client()
        draft = client.generate_json(build_prompt(poem, analysis), SEODraft, system=SYSTEM, temperature=0.4)
        pack = finalize_seo(draft)
    except Exception:  # noqa: BLE001
        pack = finalize_seo(fallback_draft(poem, analysis))
    extras = []
    poet = poet_name(poem)
    if poet:
        extras.append("\u2014 " + poet)
    extras.append(DISCLOSURE)
    return pack.model_copy(update={"description": (pack.description + "\n\n" + "\n".join(extras)).strip()})


def make_shayari_thumbnail(run_dir, seo, *, frame_fn, thumb_fn, font_path=None, at=1.0) -> Path:
    run = Path(run_dir)
    frame = frame_fn(run / "segments" / "seg_01.mp4", at, run / "thumb_frame.jpg")
    return thumb_fn(frame, seo.thumbnail_text, run / "thumbnail.jpg",
                    font_path=font_path or settings.fonts_dir / "arialbd.ttf")