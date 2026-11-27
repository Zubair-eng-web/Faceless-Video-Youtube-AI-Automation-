"""Shayari pipeline (Task 95): poem -> emotion -> awaaz -> scenes -> clips -> music -> video -> SEO -> thumbnail -> QA -> checks."""
import shutil
from datetime import datetime
from pathlib import Path

from app import pipeline as pipeline_mod
from app.agents.seo_agent import SEOPack  # noqa: F401
from app.core.config import settings
from app.pipeline import PipelineResult, _save, _step, core_video
from app.services import shayari_core as core
from app.services import shayari_ledger as ledger
from app.services import shayari_text as text_mod
from app.services.quality import check_video
from app.services.thumbnail import extract_frame, make_thumbnail

TOTAL_STEPS = 8


def run_shayari_pipeline(text, *, language=None, rights=None, title="", unit="auto", voice=None, gender="female",
                         visual_mode=None, out_root=None, db_path=None, video_id=None, gemini=None, http=None, resume_dir=None, stop_after=None, recording=None, recording_confirmed=False, style="tarannum",
                         progress=print, now=datetime.now, analyze_fn=None, voice_fn=None, music_fn=None,
                         clips_fn=None, render_fn=None, seo_fn=None, frame_fn=extract_frame,
                         thumb_fn=make_thumbnail, check_fn=check_video, similarity_fn=None) -> PipelineResult:
    from app.services import shayari_captions as captions_mod
    from app.services import shayari_emotion as emo
    from app.services import shayari_music as music_mod
    from app.services import shayari_scenes as scenes_mod
    from app.services import shayari_seo as seo_mod
    from app.services import shayari_similarity as sim_mod
    from app.services import shayari_voice as voice_mod

    core.require_enabled()
    analyze_fn = analyze_fn or emo.analyze_poem
    if recording and voice_fn is None:
        def voice_fn(poem, analysis, out_dir, voice=None, gender=None, db_path=None, video_id=None,
                     run_dir=None, **kw):
            return voice_mod.ingest_recording(poem, recording, out_dir, owner_confirmed=recording_confirmed,
                                              db_path=db_path, video_id=video_id, run_dir=run_dir)
    _explicit_voice = voice_fn
    _base_voice = voice_fn or voice_mod.build_voiceover

    def voice_fn(poem, analysis, out_dir, **kw):
        if _explicit_voice is None and poem.get("language") == "Sindhi":
            from app.services import compliance as _comp
            if _comp.env_value("SINDHI_GEMINI_TTS", "false").strip().lower() not in ("1", "true", "yes", "on"):
                raise core.ShayariError("Sindhi ki Gemini awaaz abhi band hai (free quota bohat kam). "
                                        "Apni recording use karein (--recording), ya .env mein SINDHI_GEMINI_TTS=true karein.")
            from app.services import shayari_sindhi
            return shayari_sindhi.build_sindhi_voiceover(poem, analysis, out_dir, client=gemini, **kw)
        return _base_voice(poem, analysis, out_dir, **kw)

    music_fn = music_fn or music_mod.generate_music
    clips_fn = clips_fn or scenes_mod.collect_poem_clips
    render_fn = render_fn or captions_mod.render_poem_video
    seo_fn = seo_fn or seo_mod.generate_shayari_seo
    similarity_fn = similarity_fn or sim_mod.check_similarity

    root = Path(out_root) if out_root else settings.output_dir / "runs"
    run_dir = Path(resume_dir) if resume_dir else root / ("%s_shayari" % now().strftime("%Y%m%d_%H%M%S"))
    if resume_dir and not run_dir.is_dir():
        raise core.ShayariError("Resume folder nahi mila: %s" % run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    pipeline_mod.LAST_RUN_DIR = str(run_dir)
    rid = str(run_dir)

    progress("[1/%d] Shayari text, zaban aur rights..." % TOTAL_STEPS)

    def make_poem():
        poem = text_mod.build_poem(text, language, rights, title, unit)
        text_mod.assert_ready(poem)
        if poem["stats"]["est_seconds"] > core.SHORT_MAX_SECONDS:
            raise core.ShayariError("Shayari %.0f second se lambi hai (hadd %d)" % (
                poem["stats"]["est_seconds"], core.SHORT_MAX_SECONDS))
        return poem

    poem = _step("poem", make_poem)
    text_mod.save_poem(run_dir, poem)

    progress("[2/%d] Emotion aur matlab ka tajziya..." % TOTAL_STEPS)
    analysis = _step("emotion", analyze_fn, poem, client=gemini, run_dir=rid, db_path=db_path, video_id=video_id)

    progress("[3/%d] Recitation (awaaz)..." % TOTAL_STEPS)
    vo = _step("voice", voice_fn, poem, analysis, run_dir / "audio", voice=voice, gender=gender, style=style,
               db_path=db_path, video_id=video_id, run_dir=rid)
    if vo.duration > core.SHORT_MAX_SECONDS:
        raise pipeline_mod.PipelineError("voice", "Awaaz %.0f second ki bani, hadd %d second hai" % (
            vo.duration, core.SHORT_MAX_SECONDS))

    if stop_after == "voice":
        raise pipeline_mod.PipelineError("stop", "Jaan boojh kar roka gaya (stop_after=voice)")
    progress("[4/%d] Scenes aur clips..." % TOTAL_STEPS)
    planned = _step("scenes", scenes_mod.plan, poem, analysis, vo, None, run_dir.name)
    scenes_mod.save_plan(run_dir, planned)
    board = planned["board"]
    avoid = scenes_mod.used_clip_ids(db_path, root, exclude_run=run_dir)
    clips = _step("clips", clips_fn, board, http, run_dir=rid, db_path=db_path, video_id=video_id,
                  visual_mode=visual_mode, avoid_ids=avoid)

    progress("[5/%d] Original music..." % TOTAL_STEPS)
    music = _step("music", music_fn, poem, analysis, run_dir / "music_gen", seconds=max(5.0, float(vo.duration)),
                  salt=run_dir.name, melodic=(style == "tarannum"), db_path=db_path, video_id=video_id, run_dir=rid)
    music_dir = run_dir / "music"
    music_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(music["files"]["audio"], music_dir / "shayari_music.wav")
    core.write_json(run_dir / "shayari_music.json", music)

    progress("[6/%d] Video render..." % TOTAL_STEPS)
    video = _step("render", render_fn, board, clips, vo, poem, run_dir, music_dir=music_dir)

    progress("[7/%d] SEO, thumbnail aur quality check..." % TOTAL_STEPS)
    seo = _step("seo", seo_fn, poem, analysis, gemini)
    _save(run_dir / "seo.json", seo)
    thumb = _step("thumbnail", seo_mod.make_shayari_thumbnail, run_dir, seo, frame_fn=frame_fn, thumb_fn=thumb_fn)
    report = _step("quality", check_fn, core_video(run_dir, video), vo, board, clips, run_dir / "captions.ass",
                   caption_mode="verse")
    _save(run_dir / "quality.json", report)

    progress("[8/%d] Similarity aur ledger..." % TOTAL_STEPS)
    similar = _step("similarity", similarity_fn, run_dir, runs_root=root, db_path=db_path)
    if db_path:
        ledger.export_json(db_path, rid)

    result = PipelineResult(
        topic=poem["title"] or poem["units"][0]["lines"][0][:60], language=poem["language"],
        status="ready" if report.passed and similar.get("ok", True) else "needs_review",
        run_dir=rid, video_path=str(video), thumbnail_path=str(thumb), title=seo.title,
        duration=vo.duration, seo=seo, quality=report, fact_check=None)
    _save(run_dir / "result.json", result)
    return result