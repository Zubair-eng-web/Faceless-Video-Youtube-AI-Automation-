"""Thumbnail readability check (Pillow). OCR nahi: text ki asli jagah nahi dekhta."""
from pathlib import Path

from app.services.qa_score import grade

MAX_BYTES = 2_000_000
MAX_WORDS = 5
MAX_CHARS = 40
MIN_CONTRAST = 35.0


def check_thumbnail(path, text=None) -> dict:
    issues, stats = [], {}

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "message": msg})

    def done():
        s = max(0, 100 - sum(15 if i["level"] == "error" else 4 for i in issues))
        return {"available": True, "score": s, "grade": grade(s), "issues": issues, "stats": stats}

    p = Path(path) if path else None
    if p is None or not p.is_file():
        add("error", "missing", "Thumbnail file nahi mili")
        return done()
    size = p.stat().st_size
    stats["size_mb"] = round(size / 1024 ** 2, 2)
    if size > MAX_BYTES:
        add("error", "too_big", f"File {stats['size_mb']} MB hai, YouTube ki hadd 2 MB")
    try:
        from PIL import Image, ImageStat
        with Image.open(p) as im:
            im.load()
            w, h = im.size
            gray = im.convert("L")
            gray.thumbnail((256, 256))
            st = ImageStat.Stat(gray)
    except Exception as exc:  # noqa: BLE001
        add("error", "unreadable", "Image parhi nahi ja saki: " + str(exc)[:100])
        return done()
    stats.update(width=w, height=h, contrast=round(st.stddev[0], 1), brightness=round(st.mean[0], 1))
    ratio = w / h
    if abs(ratio - 16 / 9) > 0.02 and abs(ratio - 9 / 16) > 0.02:
        add("warning", "aspect_ratio", f"Aspect ratio {w}x{h} na 16:9 hai na 9:16")
    elif ratio > 1 and (w < 1280 or h < 720):
        add("warning", "low_resolution", f"{w}x{h} chhota hai; YouTube 1280x720 ya zyada chahta hai")
    elif ratio < 1 and w < 640:
        add("warning", "low_resolution", f"{w}x{h} chhota hai")
    if st.stddev[0] < MIN_CONTRAST:
        add("warning", "low_contrast", f"Contrast kam hai ({st.stddev[0]:.0f}); chhote screen par text dhundla ho sakta hai")
    if st.mean[0] < 40 or st.mean[0] > 215:
        add("warning", "brightness", f"Image bohat {'andheri' if st.mean[0] < 40 else 'roshan'} hai")
    if text:
        words = len(text.split())
        stats["text_words"] = words
        if words > MAX_WORDS:
            add("warning", "text_long", f"Thumbnail text {words} lafz ka hai, {MAX_WORDS} tak behtar")
        if len(text) > MAX_CHARS:
            add("warning", "text_chars", f"Thumbnail text {len(text)} harf ka hai, {MAX_CHARS} tak behtar")
    return done()