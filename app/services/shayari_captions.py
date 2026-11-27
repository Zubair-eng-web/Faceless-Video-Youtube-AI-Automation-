"""Poetry captions (Task 91): sher-by-sher captions (RTL ke saath), ASS format.

Render purane video_editor.render_video se hi hota hai. Bas final FFmpeg call se pehle captions.ass
hamari file se badal di jati hai, video_editor.py ko chheda nahi jata.
"""
from pathlib import Path

from app.core.config import settings
from app.services import fonts as fonts_mod
from app.services import shayari_core as core
from app.services import video_editor
from app.services.captions import fmt_time

MAX_DISPLAY_LINES = 6
MIN_SIZE = 40
LEAD = 0.25
MIN_GAP = 0.25
FADE_MS = 350
FONT_PREFS = {
    "Urdu": ("Noto Nastaliq Urdu", "Noto Naskh Arabic"),
    "Sindhi": ("Noto Naskh Arabic", "Noto Nastaliq Urdu"),
}
CAPTIONS_COPY = "shayari_captions.ass"


def choose_font(language, fonts_dir=None) -> str:
    have = fonts_mod.installed_families(fonts_dir or settings.fonts_dir)
    for family in FONT_PREFS.get(language, ()):
        if family in have:
            return family
    base = {"Urdu": "Urdu", "Sindhi": "Arabic"}.get(language, "English")
    return fonts_mod.font_for_language(base, fonts_dir)


def font_metrics(family):
    """(base size, line spacing factor, andaza-e-harf-chaurai)."""
    low = family.lower()
    if "nastaliq" in low:
        return 76, 1.9, 0.40
    if "naskh" in low or "arab" in low:
        return 84, 1.55, 0.46
    return 72, 1.35, 0.52


def wrap_line(line, max_chars):
    lines, cur = [], ""
    for word in str(line).split():
        trial = (cur + " " + word).strip()
        if cur and len(trial) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def plan_layout(poem, family, width) -> dict:
    base, line_factor, char_w = font_metrics(family)
    max_px = width * 0.84
    size = base
    while True:
        max_chars = max(8, int(max_px / (size * char_w)))
        wrapped = [[wrap_line(ln, max_chars) for ln in u["lines"]] for u in poem["units"]]
        most = max(sum(len(g) for g in unit) for unit in wrapped)
        if most <= MAX_DISPLAY_LINES or size <= MIN_SIZE:
            return {"size": size, "line_factor": line_factor, "wrapped": wrapped, "max_chars": max_chars}
        size -= 4


def line_start_times(lines, scene_start, scene_end, words, lead=LEAD):
    """Har misre ka shuru hone ka waqt. words: scene ke andar ke WordTiming (scene ke start se)."""
    n = len(lines)
    span = max(0.1, scene_end - scene_start)
    counts = [max(1, len(ln.split())) for ln in lines]
    total = sum(counts)
    cap = max(scene_start, scene_end - 0.6)
    starts, cum = [], 0
    for k in range(n):
        if words:
            if k == 0:
                t = words[0].start
            else:
                idx = min(len(words) - 1, int(round(cum / float(total) * len(words))))
                t = words[idx].start
            st = scene_start + max(0.0, t - lead)
        else:
            st = scene_start + span * 0.8 * cum / float(total)
        if starts:
            st = max(st, starts[-1] + MIN_GAP)
        starts.append(min(st, cap))
        cum += counts[k]
    return starts


def credit_text(poem) -> str:
    r = poem.get("rights") or {}
    poet = str(r.get("poet") or "").strip()
    if not poet:
        return ""
    text = "\u2014 " + poet
    tr = str(r.get("translator") or "").strip()
    if r.get("is_translation") and tr:
        text += " (tr. %s)" % tr
    return text


def _escape(text) -> str:
    return str(text).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def build_poem_ass(poem, voiceover, *, width=1080, height=1920, family=None, fonts_dir=None, credit=None,
                   y_frac=0.60) -> str:
    language = poem.get("language") or "English"
    family = family or choose_font(language, fonts_dir)
    layout = plan_layout(poem, family, width)
    size = layout["size"]
    line_h = int(size * layout["line_factor"])
    by_number = {s.number: s for s in voiceover.scenes}
    events = []
    for unit, groups in zip(poem["units"], layout["wrapped"]):
        scene = by_number.get(int(unit["index"]))
        if scene is None:
            raise core.ShayariError("Voiceover mein unit %s ka scene nahi hai" % unit["index"])
        s0 = float(scene.start_offset)
        s1 = s0 + float(scene.duration) - 0.05
        starts = line_start_times(unit["lines"], s0, s1, scene.words)
        total_lines = sum(len(g) for g in groups)
        y0 = height * y_frac - (total_lines - 1) * line_h / 2.0
        row = 0
        for start, group in zip(starts, groups):
            for text in group:
                end = max(s1, start + 0.6)
                y = int(round(y0 + row * line_h))
                tag = "{\\an5\\pos(%d,%d)\\fad(%d,%d)}" % (width // 2, y, FADE_MS, FADE_MS)
                events.append((start, end, "Verse", tag + _escape(text)))
                row += 1
    credit_line = credit_text(poem) if credit is None else credit
    if credit_line and float(voiceover.duration) > 1.5:
        tag = "{\\an5\\pos(%d,%d)\\fad(500,500)}" % (width // 2, int(height * 0.88))
        events.append((0.5, min(4.5, float(voiceover.duration)), "Credit", tag + _escape(credit_line)))
    events.sort(key=lambda e: (e[0], e[1]))
    csize = max(30, int(size * 0.5))
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % width, "PlayResY: %d" % height,
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Verse,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,5,3,5,60,60,0,1"
        % (family, size),
        "Style: Credit,%s,%d,&H00D8D8D8,&H00D8D8D8,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,3,2,5,60,60,0,1"
        % (family, csize),
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for start, end, style, text in events:
        lines.append("Dialogue: 0,%s,%s,%s,,0,0,0,,%s" % (fmt_time(start), fmt_time(end), style, text))
    return "\n".join(lines) + "\n"


def make_render_runner(ass_text, inner=None):
    """render_video ka runner: final ffmpeg call (cwd wali) se pehle captions.ass hamari file se badal deta hai."""
    inner = inner or video_editor.run_ffmpeg

    def runner(args, cwd=None):
        if cwd is not None:
            (Path(cwd) / video_editor.CAPTIONS_FILE).write_text(ass_text, encoding="utf-8")
        return inner(args, cwd=cwd)

    return runner


def render_poem_video(board, clips, voiceover, poem, out_dir, *, music_dir=None, fonts_dir=None, width=None,
                      height=None, credit=None, transition=0.8, runner=None, render_fn=None, **render_kwargs):
    """Purana render_video, shayari captions ke saath. music_dir na dein to music nahi lagegi
    (assets/music ka random track kabhi nahi)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    w = width or settings.video_width
    h = height or settings.video_height
    ass = build_poem_ass(poem, voiceover, width=w, height=h, fonts_dir=fonts_dir, credit=credit)
    (out / CAPTIONS_COPY).write_text(ass, encoding="utf-8")
    render = render_fn or video_editor.render_video
    mdir = music_dir if music_dir is not None else out / "_no_music"
    return render(board, clips, voiceover, out, music_dir=mdir, fonts_dir=fonts_dir, transition=transition,
                  sfx=False, runner=make_render_runner(ass, runner), width=w, height=h, **render_kwargs)
