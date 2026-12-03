#  Faceless-Video-YouTube-AI-Automation
AI-powered YouTube video automation platform for Shorts, long-form videos, AI Shayari, educational content, documentaries, and multilingual content creation. Built with Python, Gemini AI, FastAPI, FFmpeg, and Streamlit.

One topic to a publish-ready YouTube video: research, script, voiceover, visuals, editing, captions, thumbnail, SEO, fact-check, quality check and publishing. **The Shorts (9:16) workflow is implemented.** **The long-form (16:9, 10-20 minute) workflow is also ready end to end: from research to render, QA, YouTube package and publishing.**

Status: 111 long-form upgrade tasks complete; 1 remaining.

## Progress at a glance

<!-- PROGRESS-START -->
**Complete: 111 | Remaining: 1 | Backlog: 6** (112 planned tasks, 99% complete)

Tests: 1412 (`python -m pytest tests -q`)
<!-- PROGRESS-END -->

The task list below is the current long-form implementation scope. Previous long-form task numbering and unrelated backlog entries have been replaced by this plan.

---

## 1. What this project does

You give a topic (or just a niche, like "space facts") and the system does the rest. The only human step is **review and Approve**, so a video with wrong facts is never published automatically.

**Shorts mode (ready):**
- Script and scenes from Gemini (English, Hindi, Urdu, Arabic, Spanish, French)
- Voiceover with Edge TTS, with a timestamp for every word
- Clips from Pixabay, 9:16 video with FFmpeg: transitions, animated word-by-word captions, mood-matched music (quieter under the voice), sound effects
- Channel branding: caption colors, logo, intro/outro
- Fact-check, SEO (title, description, hashtags, tags), thumbnail, quality check
- Review from the dashboard: edit script, swap clips, regenerate, Approve/Reject
- Publish or schedule on YouTube, daily limit, auto production, trend research, analytics and AI recommendations
- Multi-channel (niche, language, voice, schedule and branding per channel) and multi-language variations of one topic

**Long-form mode (ready; verified with a real 9.8-minute 1920x1080 episode):**
- Targets 10-20 minute 16:9 (1920x1080) educational, documentary or storytelling videos
- Outline first, then a chapter-by-chapter script, with a separate fact-check per chapter (Google Search grounding)
- Scene breakdown and landscape clip collection, with less repetition and resume support
- Remaining work is in section 13.2 (public publishing) and 13.3 (backlog).

## 2. Flow

Topic -> research -> script -> scenes -> voiceover -> clips -> edit/render -> captions -> thumbnail + SEO -> fact-check aur quality check -> review (Approve) -> publish ya schedule.

Each video gets its own folder: `output/runs/<time>_<topic>/` (JSON files for video, thumbnail, captions, storyboard, voiceover, clips, seo, quality, result).

## 3. Tech stack

| Kaam | Technology | Note |
|---|---|---|
| AI | Google Gemini (`google-genai`) | Model `.env` se; Google Search grounding fact-check ke liye |
| Backend | Python + FastAPI + Uvicorn | |
| Voiceover | Edge TTS | Free, no key needed, word timestamps |
| Stock footage | Pixabay API | Free key |
| Video editing | FFmpeg + subprocess | |
| Captions | ASS format | Word-by-word highlight, Hindi/Urdu/Arabic shaping (libass) |
| Thumbnail | Pillow aur FFmpeg libass | Non-Latin text libass se |
| Database | SQLite (`data/app.db`) | Migrations ke saath |
| Dashboard | Streamlit | |
| Publishing | YouTube Data API v3 | OAuth Desktop app |
| Scheduler | APScheduler | Auto publish aur auto production |
| Tests | pytest | Asli API calls nahi, sab fake |

## 4. Feature status

### 4.1 The first 16 features

| # | Feature | Halat | Note |
|---|---|---|---|
| 1 | AI Topic Research | DONE | Gemini aur YouTube trends (Step 18) |
| 2 | AI Script Generation | DONE | |
| 3 | AI Storyboard | DONE | |
| 4 | Automated Voiceover | DONE | Edge TTS |
| 5 | Smart Stock Video | DONE | Pixabay |
| 6 | Automatic Video Editing | DONE | FFmpeg |
| 7 | Animated Captions | DONE | 6 languages |
| 8 | Background Music & SFX | DONE | Mood-matched music, ducking, whoosh (Step 15) |
| 9 | Thumbnail & SEO | DONE | |
| 10 | Multiple Variations | DONE | One topic in several languages (Step 14) |
| 11 | AI Quality Checker | DONE | Technical checks and fact-check |
| 12 | Multilingual Videos | DONE | Hindi, Urdu, Arabic, English, Spanish, French |
| 13 | Autonomous Publishing | DONE | YouTube (subject to audit restrictions). Other platforms are not supported |
| 14 | Content Scheduling | DONE | Publish and production schedule |
| 15 | Analytics & Optimization | DONE | Views, likes, AI recommendations |
| 16 | Multi-Channel Management | DONE | Niche, language, voice, schedule, branding |

### 4.2 Long-form feature status

The codebase already includes outline-and-chapter script generation, chapter-level fact-checking, long-form scene breakdown, landscape clip collection, and resume support. Ye ab poore long-form workflow (research se publish tak) ka hissa hain. The remaining work is tracked only in the task list below.

### 4.3 Multi-Topic Video Builder (Long-form)

Only on the **Create Video** page: choose Long, then "Multi-Topic Builder". Single topic and Short work as before.

- Duration 10, 15 or 20 minutes; main topic; 1 to 8 subtopics (add, edit, remove, up/down reorder, AI suggestions)
- Time per topic: AI splits it by complexity and you can adjust it manually; the total always equals the video duration, and each topic gets at least 60 seconds
- An outline preview is generated; you can edit title, hook, summary and key points. Any edit clears the approval; generation does not start without approval (the API also returns 409)
- Generation: each topic becomes one chapter, one connected script, continuous narration, scenes and transitions, and one final video. It uses the existing Gemini key, voice, clips, captions and render services
- Retrying a failed topic: each topic's script is saved in its own file (`long_chapter_XX.json`); on resume only the failed topic is regenerated
- The finished video becomes `ready`; Approve and Publish work as before from the Videos page
- Files: `app/services/multitopic*.py`, `app/api/multi_routes.py`, `dashboard/multi_panel.py`. Routes: `/multi/suggest`, `/multi/plan`, `/multi/outline`, `/multi/start`, `/videos/{id}/multi`, `/videos/{id}/multi/resume`
- Retry a multi-topic video from the Create Video panel; the Long-form page's Resume runs the single-topic pipeline

## 5. Folder structure

<!-- AUTO-STRUCTURE-START -->
```
app/core/      analytics, config, context, db, db_limits, db_production, db_publish, db_series, db_users, models, storyboard
app/agents/    insights_agent, research_agent, script_agent, seo_agent
app/services/  ai_image, api_key, app_settings, asset_dupes, asset_index, audio_lab, audio_mix, background, backup_center, branding, captions, captions_source, captions_srt, chat_assistant, comment_drafts, compliance, cost_breakdown, create_studio, documentary, fact_check, fonts, gemini_client, jobcontrol, legal_docs, long_clips, long_factcheck, long_narration, long_package, long_pipeline, long_quality, long_render, long_research, long_script, long_validation, long_visuals, maintenance, multitopic, multitopic_ai, multitopic_gen, multitopic_state, music, news_core, news_gen, news_pipeline, news_render, news_voice, notifications, notify, oauth_google, originality, perf_intel, performance, pexels, pixabay, production, projects, publisher, qa_score, quality, queue_notify, redo, render_queue, repurpose, scene_edit, scene_render, scheduler, sfx, shayari_audiofp, shayari_captions, shayari_checklist, shayari_core, shayari_draft, shayari_emotion, shayari_grounded, shayari_ledger, shayari_music, shayari_pipeline, shayari_pronounce, shayari_scenes, shayari_seo, shayari_similarity, shayari_sindhi, shayari_sindhi_letters, shayari_text, shayari_voice, short_clips, social_presets, stock, story_data, story_intel, story_pipeline, supabase_auth, thumb_ab, thumb_check, thumbnail, thumbnail_ass, token_crypto, topic_intel, trends, tts, usage, variations, veo_clip, video_editor, voice_library, youtube, youtube_stats, youtube_web
app/api/       asset_routes, audio_lab_routes, auth, backup_routes, chat_routes, cost_routes, create_routes, documentary_routes, intel_routes, isolation, job_routes, library_routes, limits, long_routes, main, multi_routes, music_routes, news_routes, notification_routes, originality_routes, perf_routes, performance_routes, production_routes, project_routes, publish_routes, qa_routes, queue_routes, repurpose_routes, runner, scene_routes, schemas, settings_routes, shayari_routes, social_routes, story_intel_routes, story_routes, system_routes, usage_routes, variation_routes, video_routes, youtube_oauth_routes
dashboard/     api_client, auth_ui, charts, chat_page, create_page, documentary_panel, helpers, home_page, key_panel, library_page, long_page, multi_panel, news_panel, ops_helpers, projects_page, settings_page, shayari_draft_panel, shayari_page, shayari_panel, shorts_page, skin, story_panel, streamlit_app, theme, theme_light, thumb_page, ui, usage_page, video_actions, videos_page, voice_library_panel, voice_page, yt_connect
```
<!-- AUTO-STRUCTURE-END -->

Other folders: `frontend/` (React, Task 114), `tests/`, `scripts/` (and `scripts/archive/` for old one-time scripts), `assets/` (fonts, music, cache), `data/` (SQLite, YouTube tokens), `output/` (one folder per video).

## 6. Setup (one time)

1. Requirements: Python 3.11+, FFmpeg (`ffmpeg` and `ffprobe` on PATH; for multilingual captions use a build with libass/harfbuzz/fribidi), the VS Code PowerShell terminal.
2. Create a virtual environment in the project root and install the dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` and `PIXABAY_API_KEY`:

   ```powershell
   Copy-Item .env.example .env
   ```

   The Gemini key can also be set from the dashboard key manager while the API and dashboard are running.
4. Check FFmpeg and the Python dependencies: `python check_env.py`.

### Supabase Google Sign-In (local)

Google Sign-In uses a Google OAuth **Web application** client configured as a Supabase Google provider. It is separate from the YouTube Data API OAuth Desktop client and must not replace `client_secret.json`.

1. In `.env`, set `SUPABASE_URL` to your Supabase project URL, set `SUPABASE_ANON_KEY` to that project's anon/publishable key, set `AUTH_REQUIRED=true` and `GOOGLE_LOGIN=true`, and set `DASHBOARD_URL=http://localhost:8501`. Never put a service-role key in the dashboard configuration or commit `.env`.
2. In Google Cloud Console, open the Web OAuth client used by the Supabase Google provider and add this exact **Authorized redirect URI**:

   ```text
   https://dcvtsvfsifbsywjvqerm.supabase.co/auth/v1/callback
   ```

   Do not use `http://localhost:8501` as the Google Authorized redirect URI. Google returns to Supabase first.
3. In Supabase Dashboard, enable the Google provider and configure it with that Web client. Under **Authentication → URL Configuration**, set the local Site URL to `http://localhost:8501` and add this **Redirect URL**:

   ```text
   http://localhost:8501/**
   ```

4. Verify the Google Web client in Google Cloud Console has exactly the Authorized redirect URI above, and verify Supabase has `http://localhost:8501` as the Site URL plus `http://localhost:8501/**` in its Redirect URLs. Then test locally:

   - Start the API: `python -m uvicorn app.api.main:create_app --factory --port 8001`
   - In another terminal, start the dashboard: `python -m streamlit run dashboard/streamlit_app.py --server.port 8501`
   - Open `http://localhost:8501`, choose **Google se login**, and complete the Google sign-in.
   - The browser should return to `http://localhost:8501/?s=...` with Supabase's one-time `code`; the app exchanges it with the saved PKCE verifier and shows the signed-in dashboard.

   If Google reports `redirect_uri_mismatch`, recheck the Authorized redirect URI on the Google Web client configured in Supabase. It must be the Supabase callback above, not the local dashboard URL. The callback and PKCE verifier are handled by the Supabase login flow, not YouTube OAuth.

Google Cloud Console and Supabase Dashboard settings are external to this repository; verify/save them manually. `GOOGLE_LOGIN` only displays the button and does not configure either console.

## 7. How to run

First run `.\.venv\Scripts\Activate.ps1`. Key commands:

| Task | Command |
|---|---|
| Tests | `python -m pytest tests -q` |
| Shorts video with one command | `python -m scripts.make_video "topic"` (`--niche`, `--language`, `--seconds`, `--voice`) |
| API server | `python -m uvicorn app.api.main:create_app --factory --port 8001` |
| Dashboard | `python -m streamlit run dashboard/streamlit_app.py` (http://localhost:8501) |
| Both together | `powershell -ExecutionPolicy Bypass -File scripts\run_all.ps1` |
| Connect a YouTube channel | `python -m scripts.connect_youtube 1` |
| README status | `python -m scripts.readme_tool status` |

All scripts (auto-generated):

<!-- AUTO-SCRIPTS-START -->
| Command | Kaam |
|---|---|
| `python -m scripts.accept_documentary` | Step 119: Documentary live acceptance. Asli Gemini + Edge TTS + Pixabay chahiye. |
| `python -m scripts.accept_news` | Step 120: News / Talk Show live acceptance (fictional mode). Asli Gemini + Edge TTS chahiye. |
| `python -m scripts.accept_shayari` | Task 96 acceptance: asli Shayari Short + report. Usage: |
| `python -m scripts.asset_index` | Task 111: asset library search aur storage usage (kuch nahi badalta). |
| `python -m scripts.audit_project` | Task 100: project audit. Usage: python -m scripts.audit_project [--run-tests] |
| `python -m scripts.bundle_code` | Code bundle: chune hue files (ya poora project) text files mein, chat mein bhejne ke liye. Secrets shamil nahi. Usage: python -m scripts.bundle_code [--tests] [--max-kb 150] [--out output/bundle] [path ...] |
| `python -m scripts.channels_report` | Kai channels ki tayari: python -m scripts.channels_report [--connect-missing] |
| `python -m scripts.check_fonts` | Fonts aur FFmpeg ki jaanch, aur Hindi/Urdu/Arabic ke caption aur thumbnail ke sample images. |
| `python -m scripts.check_progress` | - |
| `python -m scripts.check_shayari_grounded` | Usage: python -m scripts.check_shayari_grounded output |
| `python -m scripts.check_sindhi_voice` | Edge TTS mein Sindhi ki awaaz hai ya nahi. Kuch badalta nahi. Usage: python -m scripts.check_sindhi_voice |
| `python -m scripts.check_supabase` | Supabase project ki jaanch: python -m scripts.check_supabase (kuch badalta nahi). |
| `python -m scripts.check_wav` | WAV ki jaanch (kuch nahi badalta). Usage: python -m scripts.check_wav <file.wav> |
| `python -m scripts.comment_drafts` | Comment reply drafts. Usage: |
| `python -m scripts.compare_runs` | Video muqabla: python -m scripts.compare_runs. Kuch badalta nahi. |
| `python -m scripts.compliance_check` | Compliance check: python -m scripts.compliance_check. Kuch badalta nahi. |
| `python -m scripts.connect_youtube` | YouTube channel connect: python -m scripts.connect_youtube 1 (1 = database me channel ki id). |
| `python -m scripts.content_audit` | Content audit: python -m scripts.content_audit. Music, duplicate titles aur har video ki report. |
| `python -m scripts.diagnose_production` | - |
| `python -m scripts.diagnose_run` | Ek run ka tajziya: har scene ka waqt, awaaz ki khamoshi, kala screen aur clip. Kuch badalta nahi. |
| `python -m scripts.encrypt_tokens` | Maujooda plain YouTube tokens ko encrypt karna (pehle backup). Chalayen: python -m scripts.encrypt_tokens |
| `python -m scripts.failed_report` | Failed videos ki wajah: python -m scripts.failed_report. Kuch badalta nahi. |
| `python -m scripts.import_long_run` | Maujooda long run folder ko database mein import karna (dashboard par dikhane ke liye). |
| `python -m scripts.inspect_wav` | WAV ka naksha (kuch nahi badalta, sirf <naam>_fixed.wav banata hai). Usage: python -m scripts.inspect_wav <file.wav> |
| `python -m scripts.last_errors` | Aakhri failed videos ka poora error (kuch nahi badalta). Usage: python -m scripts.last_errors |
| `python -m scripts.legal_docs` | Task 113: legal templates, data export aur delete. |
| `python -m scripts.maintenance` | Maintenance: log rotation + database backup + purane run folders ki list. |
| `python -m scripts.make_video` | Topic se poori video: python -m scripts.make_video "topic" ya --niche "niche". |
| `python -m scripts.originality_check` | Originality check: python -m scripts.originality_check <video id>. 1 Gemini request lagti hai. |
| `python -m scripts.preflight` | Production preflight: python -m scripts.preflight [--port 8001] |
| `python -m scripts.preflight_public` | Public publishing se pehle jaanch: python -m scripts.preflight_public. Kuch badalta nahi. |
| `python -m scripts.pronounce_test` | Lafz ki awaaz sunna aur theek spelling dictionary mein jodna. |
| `python -m scripts.public_readiness` | Step 121: Public publishing readiness. Sab jaanch ek report mein. Kuch badalta nahi. |
| `python -m scripts.readme_tool` | README.md ko ek hi, hamesha sahi file rakhne ka tool: progress, tasks, steps log aur auto sections. |
| `python -m scripts.run_long_acceptance` | Task 36 acceptance run: topic se poori long-form episode + report. |
| `python -m scripts.run_production_once` | Production ek baar chalana: jin channels ka waqt aa chuka un ki ek ek video banti hai. |
| `python -m scripts.scene_edit` | Task 110: scene edit. Render sirf `render` command par. |
| `python -m scripts.set_branding` | Channel ki branding lagana/dekhna. |
| `python -m scripts.set_schedule_now` | - |
| `python -m scripts.set_schedule_one` | - |
| `python -m scripts.shayari_draft` | Task 109: AI draft, qafiya/radeef jaanch aur pronunciation test. |
| `python -m scripts.shayari_music_preview` | Shayari music preview: python -m scripts.shayari_music_preview [emotion] [seconds]. Sirf output/shayari_preview mein WAV banata hai. |
| `python -m scripts.sindhi_units` | Failed Sindhi videos ke cached sher ki lambai (koi Gemini request nahi). Usage: python -m scripts.sindhi_units |
| `python -m scripts.sort_steps_log` | Steps log ko Step number ke hisaab se tarteeb mein rakhna: python -m scripts.sort_steps_log. Sirf README.md ka steps log badalta hai. |
| `python -m scripts.status` | Project ka haal: keys, channels, schedule, videos, YouTube permissions. |
| `python -m scripts.thumb_ab` | Thumbnail A/B. Usage: |
| `python -m scripts.translate_api_messages` | API error messages Roman Urdu -> English (app/api/*.py). Pehle backup banata hai. |
| `python -m scripts.translate_publisher` | - |
| `python -m scripts.translate_readme` | README hand-written lines: Roman Urdu -> English. Makes a backup first. |
| `python -m scripts.try_ai_image` | Live test: Gemini se ek AI image + Ken Burns clip. 1 Gemini image request lagti hai. |
| `python -m scripts.try_analytics` | Live test: published videos ke stats YouTube se lena (youtube.readonly permission chahiye). |
| `python -m scripts.try_audio_graph` | Live test: asli FFmpeg par ducking + sfx wala audio graph chalakar dekhna ke syntax theek hai. |
| `python -m scripts.try_branding` | Live test: nakli logo ko asli FFmpeg se test video par lagana. |
| `python -m scripts.try_clips` | Live test: storyboard ke pehle scenes ke liye Pixabay se clips. Asli PIXABAY_API_KEY chahiye. |
| `python -m scripts.try_factcheck` | Live test: output/last_storyboard.json ka asli Gemini se fact-check (auto-fix band, sirf report). |
| `python -m scripts.try_finish` | Live test: SEO (1 Gemini request) + thumbnail + quality check. |
| `python -m scripts.try_gemini_tts` | Gemini TTS test (AI Studio key). Text UTF-8 file se. Usage: |
| `python -m scripts.try_long_clips` | Live test: long script ke scenes ke liye asli Pixabay clips + visual report + credits. |
| `python -m scripts.try_long_factcheck` | Live test: long script ka chapter-wise fact-check (asli Gemini + Google Search). |
| `python -m scripts.try_long_package` | Live test: long-form YouTube package. Usage: python -m scripts.try_long_package [--scenes 10] [--force] [run folder] |
| `python -m scripts.try_long_quality` | Live test: long-form quality check. Usage: python -m scripts.try_long_quality [--scenes 10] [--skip-black] [run folder] |
| `python -m scripts.try_long_render` | Render existing long-form narration and clips as a 16:9 video. |
| `python -m scripts.try_long_script` | Live test: asli Gemini se long script (research + script + jaanch). Free API calls lagti hain |
| `python -m scripts.try_long_voice` | Live test: long script ki narration (Edge TTS, key nahi chahiye). Pehle 10 scenes (jaldi). |
| `python -m scripts.try_multilingual` | Live test: Hindi/Urdu/Arabic ki chhoti video (Gemini aur Pixabay ke baghair, sirf Edge TTS aur FFmpeg). |
| `python -m scripts.try_news_core` | Task 107a demo: sample script, validation, timeline aur ASS. Network nahi. |
| `python -m scripts.try_notify` | Test alert: python -m scripts.try_notify |
| `python -m scripts.try_pexels` | Live test: Pexels (aur Pixabay) se search + ek clip download. Usage: python -m scripts.try_pexels "black hole space" |
| `python -m scripts.try_script` | Live test: niche -> topics -> script -> storyboard. 2 Gemini requests lagti hain. |
| `python -m scripts.try_shayari` | Live test: shayari file se poori Short. Usage: python -m scripts.try_shayari poem.txt --original [--language Urdu] |
| `python -m scripts.try_sindhi_style` | Sirf Sindhi awaaz (bina video). 1 emotion + 1 plan + har sher par 1 TTS request. |
| `python -m scripts.try_trends` | Live test: asli YouTube se trending titles. Usage: python -m scripts.try_trends "space facts" [--language Urdu] |
| `python -m scripts.try_upload` | Live test: sab se nayi video YouTube par upload (default PRIVATE). Ek upload = 1600 quota units. |
| `python -m scripts.try_veo` | Live test (PAISE LAGTE HAIN): Veo se ek clip. Usage: |
| `python -m scripts.try_video` | Live test: storyboard -> voiceover + clips -> pehli poori video. Asli PIXABAY key aur internet chahiye. |
| `python -m scripts.try_voice` | Live test: storyboard -> voiceover + word timings. Internet chahiye, key nahi. |
| `python -m scripts.try_voice_library` | Live test (Task 106): voice library se ek profile banakar asli Edge TTS se preview. |
| `python -m scripts.tts_check` | TTS jaanch: python -m scripts.tts_check. Kuch badalta nahi. |
| `python -m scripts.tts_check2` | TTS jaanch 2: python -m scripts.tts_check2. Kuch badalta nahi. |
| `python -m scripts.tts_check3` | TTS jaanch 3: python -m scripts.tts_check3. Asli edge_synthesize se. Kuch badalta nahi. |
| `python -m scripts.tts_check4` | TTS jaanch 4: python -m scripts.tts_check4. Kuch badalta nahi. |
| `python -m scripts.tts_check5` | TTS retry test: python -m scripts.tts_check5. Asli _synth_with_retry se. Kuch badalta nahi. |
| `python -m scripts.upload_captions` | Captions YouTube par upload. Usage: |
| `python -m scripts.usage_report` | Usage report: python -m scripts.usage_report. Kuch badalta nahi. |
<!-- AUTO-SCRIPTS-END -->

To watch a video use the browser or the Windows default player. The VS Code preview does not play mp4 audio.

## 8. API endpoints (auto-generated)

API docs: http://127.0.0.1:8001/docs

<!-- AUTO-API-START -->
| Method | Route |
|---|---|
| GET | /analytics |
| POST | /analytics/insights |
| POST | /analytics/refresh |
| GET | /assets |
| GET | /assets/duplicates |
| GET | /assets/file |
| POST | /audio-lab/validate-upload |
| GET | /auth/me |
| GET | /backups |
| POST | /backups/config |
| POST | /backups/database |
| POST | /backups/recover |
| POST | /backups/restore |
| GET | /channels |
| POST | /channels |
| DELETE | /channels/{channel_id} |
| GET | /channels/{channel_id} |
| GET | /channels/{channel_id}/branding |
| PUT | /channels/{channel_id}/branding |
| PUT | /channels/{channel_id}/schedule |
| POST | /channels/{channel_id}/variations |
| POST | /channels/{channel_id}/youtube/connect |
| GET | /channels/{channel_id}/youtube/status |
| POST | /chat |
| GET | /cost/breakdown |
| POST | /create/content |
| GET | /create/file/{name} |
| POST | /create/image |
| POST | /create/thumbnail |
| POST | /documentary/generate |
| GET | /documentary/templates |
| POST | /generate |
| GET | /health |
| POST | /jobs/cleanup |
| GET | /jobs/status |
| POST | /jobs/{video_id}/cancel |
| GET | /library/assets |
| DELETE | /library/assets/{asset_id} |
| GET | /library/profiles |
| POST | /library/profiles |
| DELETE | /library/profiles/{profile_id} |
| GET | /library/profiles/{profile_id} |
| PUT | /library/profiles/{profile_id} |
| GET | /library/profiles/{profile_id}/resolve |
| GET | /library/pronunciations |
| POST | /library/pronunciations |
| POST | /library/pronunciations/apply |
| DELETE | /library/pronunciations/{rule_id} |
| GET | /library/voices |
| GET | /limits/me |
| PUT | /limits/{user_id} |
| GET | /long |
| POST | /long/generate |
| POST | /multi/edit |
| POST | /multi/outline |
| POST | /multi/plan |
| POST | /multi/start |
| POST | /multi/suggest |
| GET | /music/file |
| GET | /music/library |
| GET | /music/recommend |
| POST | /news/script |
| POST | /news/start |
| GET | /notifications |
| POST | /notifications/clear-read |
| POST | /notifications/read-all |
| GET | /notifications/unread-count |
| POST | /notifications/{nid}/read |
| GET | /performance |
| GET | /performance/compare |
| GET | /production |
| GET | /projects |
| POST | /projects/drafts |
| DELETE | /projects/drafts/{draft_id} |
| POST | /projects/{ref}/duplicate |
| POST | /projects/{ref}/rename |
| GET | /publishing |
| GET | /qa |
| GET | /queue |
| POST | /queue |
| POST | /queue/{job_id}/cancel |
| GET | /queue/{job_id}/logs |
| POST | /queue/{job_id}/pause |
| POST | /queue/{job_id}/resume |
| POST | /queue/{job_id}/retry |
| GET | /research |
| POST | /research/run |
| POST | /research/titles |
| GET | /series |
| POST | /series |
| GET | /settings/app |
| POST | /settings/app |
| GET | /settings/gemini |
| POST | /settings/gemini |
| POST | /shayari/analyze |
| POST | /shayari/draft |
| GET | /shayari/drafts |
| POST | /shayari/drafts |
| GET | /shayari/drafts/{name} |
| POST | /shayari/generate |
| POST | /shayari/pronounce |
| POST | /shayari/pronounce/audio |
| POST | /shayari/pronounce/rule |
| POST | /shayari/rhyme |
| GET | /shayari/videos |
| GET | /shayari/{video_id}/checklist |
| POST | /shayari/{video_id}/checklist/{key} |
| GET | /social/presets |
| POST | /social/validate |
| GET | /stats |
| POST | /story/analyze |
| POST | /story/generate |
| GET | /system/health |
| GET | /usage |
| GET | /videos |
| DELETE | /videos/{video_id} |
| GET | /videos/{video_id} |
| POST | /videos/{video_id}/approve |
| GET | /videos/{video_id}/audio-lab |
| POST | /videos/{video_id}/audio-lab/run |
| GET | /videos/{video_id}/documentary |
| POST | /videos/{video_id}/documentary/resume |
| GET | /videos/{video_id}/download |
| GET | /videos/{video_id}/file |
| GET | /videos/{video_id}/long |
| POST | /videos/{video_id}/long/approve |
| POST | /videos/{video_id}/long/resume |
| GET | /videos/{video_id}/multi |
| POST | /videos/{video_id}/multi/resume |
| GET | /videos/{video_id}/news |
| POST | /videos/{video_id}/news/resume |
| GET | /videos/{video_id}/originality |
| POST | /videos/{video_id}/originality |
| POST | /videos/{video_id}/publish |
| GET | /videos/{video_id}/qa |
| POST | /videos/{video_id}/qa/review |
| POST | /videos/{video_id}/redo |
| POST | /videos/{video_id}/reject |
| GET | /videos/{video_id}/repurpose |
| POST | /videos/{video_id}/repurpose |
| GET | /videos/{video_id}/repurpose/file/{name} |
| POST | /videos/{video_id}/retry-publish |
| GET | /videos/{video_id}/scenes |
| POST | /videos/{video_id}/scenes/delete |
| POST | /videos/{video_id}/scenes/duplicate |
| POST | /videos/{video_id}/scenes/move |
| POST | /videos/{video_id}/scenes/render |
| POST | /videos/{video_id}/scenes/replace-clip |
| POST | /videos/{video_id}/scenes/settings |
| POST | /videos/{video_id}/scenes/swap |
| POST | /videos/{video_id}/schedule |
| GET | /videos/{video_id}/story |
| POST | /videos/{video_id}/story/resume |
| GET | /videos/{video_id}/storyboard |
| GET | /videos/{video_id}/storyboard/analysis |
| POST | /videos/{video_id}/storyboard/annotate |
| GET | /videos/{video_id}/thumbnail |
| GET | /videos/{video_id}/thumbnail/ab |
| GET | /videos/{video_id}/thumbnail/check |
| POST | /videos/{video_id}/unschedule |
| GET | /youtube/channels |
| GET | /youtube/oauth/callback |
<!-- AUTO-API-END -->

## 9. Dashboard

<!-- AUTO-DASHBOARD-START -->
Pages: Dashboard, Create Video, Chat Assistant, Videos, My Projects, Generate, Channels, Production, Analytics, Variations, Long-form, Shorts, Shayari Studio, Content Library, Thumbnail Studio, AI Voiceover, Settings, Profile
<!-- AUTO-DASHBOARD-END -->

### Background Music Library

The React dashboard's **Music Library** (`#/music`) contains 18 locally stored, license-recorded tracks across 18 filters, with search, full-track preview, manual selection, and a topic/script mood suggestion. Track IDs, durations, categories, source/download URLs, license summaries, and attribution flags are catalogued in `assets/music/library.json`; human-readable records are in `assets/music/LICENSES.md`. Licensed audio files are intentionally excluded from source control; provision them from an authorized private store before deploying a fresh checkout.

The library includes 17 MP3s from Mixkit's free-stock-music catalog and the existing verified YouTube Audio Library track. Mixkit's [Stock Music Free License](https://mixkit.co/license/modal/musicFree/) permits commercial and non-commercial projects, including YouTube/social videos, podcasts, online marketing ads, and educational content without attribution. It excludes CDs/DVDs, TV/radio broadcasts, and games, and prohibits music-only tracks, false ownership claims, and rights-management registration. Mixkit's [User Terms](https://mixkit.co/terms/) also prohibit making its Items available to third parties as a stock/inventory service or building a competing service. Keep this catalog private to internal video production: do not expose it as a public download library or bundle the MP3s in a public source release. Set `API_TOKEN` or Supabase authentication before any non-local deployment. Recheck the item-specific license before publishing; these are summaries, not legal advice.

`GET /music/library` supports `q` and `category` filters; `GET /music/file?id=<track-id>` serves a local preview; `GET /music/recommend?text=<topic-or-script>` returns a mood-matched suggestion. Unverified local audio is not eligible for automatic or manual video rendering. The Create Video and Long-form pages pass the saved library selection, volume, and voice-ducking setting to `/generate` and `/long/generate`.

Automatic mode analyzes the storyboard title, hook, and individual scene narration with local keyword-weighted mood scoring (no extra AI/API request); when scene moods change, FFmpeg crossfades between suitable licensed tracks. Each segment is looped/trimmed to its exact scene-group duration, faded at its boundaries, mixed below narration, and optionally sidechain-ducked. Each render records the selected track(s), source, license, mood, and timeline in `music_selection.json`. Preferences are stored in browser local storage; use **Music Library** to change them.

## 10. Settings (`.env` and environment variables)

<!-- AUTO-ENV-START -->
| Variable | Default | Kahan |
|---|---|---|
| `ADMIN_EMAILS` | - | app/api/auth.py |
| `AI_IMAGE_FALLBACK` | False | app/core/config.py |
| `AI_IMAGE_MAX_PER_VIDEO` | 6 | app/core/config.py |
| `AI_IMAGE_MODEL` | gemini-2.5-flash-image | app/core/config.py |
| `AI_PROVIDER` | gemini | app/core/config.py |
| `API_TOKEN` | (secret) | app/api/auth.py |
| `API_URL` | http://127.0.0.1:8001 | app/mcp_server.py |
| `AUTH_REQUIRED` | - | dashboard/auth_ui.py |
| `AUTO_PRODUCE` | False | app/core/config.py |
| `AUTO_PUBLISH` | False | app/core/config.py |
| `BACKUP_KEEP` | 7 | app/services/backup_center.py |
| `CACHE_DIR` | (computed) | app/core/config.py |
| `COMPLIANCE_GUARD` | true | app/services/compliance.py |
| `DAILY_GEMINI_LIMIT` | 0 | app/services/usage.py |
| `DAILY_UPLOAD_LIMIT` | 5 | app/core/config.py |
| `DASHBOARD_URL` | - | app/api/youtube_oauth_routes.py |
| `DB_PATH` | (computed) | app/core/config.py |
| `DEFAULT_PRIVACY` | private | app/core/config.py |
| `FONTS_DIR` | (computed) | app/core/config.py |
| `FRONTEND_ORIGINS` | http://localhost:5173,http://127.0.0.1:5173 | app/api/main.py |
| `GEMINI_API_KEY` | (secret) | app/core/config.py |
| `GEMINI_MAX_ATTEMPTS` | 4 | app/core/config.py |
| `GEMINI_MIN_INTERVAL_SECONDS` | 0.0 | app/core/config.py |
| `GEMINI_MODEL` | gemini-3.1-flash-lite | app/core/config.py |
| `GEMINI_RETRY_DELAY` | 5.0 | app/core/config.py |
| `GOOGLE_LOGIN` | - | dashboard/auth_ui.py |
| `LONG_AUTO_APPROVE` | - | app/services/app_settings.py |
| `LONG_CHAPTER_PAUSE` | 0.7 | app/services/long_narration.py |
| `LONG_FACTCHECK_AUTOFIX` | - | app/services/long_factcheck.py |
| `LONG_FACTCHECK_GROUNDED` | - | app/services/long_factcheck.py |
| `LONG_GEMINI_MODEL` | - | .env.example |
| `LONG_MAX_MINUTES` | 20.0 | app/services/long_script.py |
| `LONG_MAX_SCENES` | 150 | app/services/long_script.py |
| `LONG_MAX_SCENE_WORDS` | 32 | app/services/long_script.py |
| `LONG_MIN_MINUTES` | 3.0 | app/services/long_script.py |
| `LONG_SCENE_PAUSE` | 0.15 | app/services/long_narration.py |
| `LONG_SCENE_SECONDS` | 7.0 | app/services/long_script.py |
| `LONG_TARGET_LUFS` | - | app/services/long_narration.py |
| `LONG_VIDEO_HEIGHT` | 1080 | app/core/config.py |
| `LONG_VIDEO_WIDTH` | 1920 | app/core/config.py |
| `LONG_VOICE` | - | .env.example |
| `LONG_VOICE_RATE` | - | .env.example |
| `LONG_WORDS_PER_MINUTE` | 150 | app/services/long_script.py |
| `MAX_CPU_PERCENT` | 95.0 | app/core/config.py |
| `MAX_FILE_MB` | 2048.0 | app/core/config.py |
| `MAX_MEMORY_PERCENT` | 90.0 | app/core/config.py |
| `MIN_FREE_DISK_GB` | 2.0 | app/core/config.py |
| `MUSIC_DIR` | (computed) | app/core/config.py |
| `ORIGINALITY_MIN_SCORE` | 6 | app/services/originality.py |
| `OUTPUT_DIR` | (computed) | app/core/config.py |
| `PEXELS_API_KEY` | (secret) | app/core/config.py |
| `PIXABAY_API_KEY` | (secret) | app/core/config.py |
| `PRODUCE_CHECK_MINUTES` | 10 | app/core/config.py |
| `PUBLISH_CHECK_MINUTES` | 5 | app/core/config.py |
| `PUBLISH_MIN_GAP_MINUTES` | 0 | app/services/compliance.py |
| `PYTEST_CURRENT_TEST` | - | app/api/auth.py |
| `QUEUE_CONCURRENCY` | 1 | app/services/render_queue.py |
| `QUEUE_MAX_RETRIES` | 2 | app/services/render_queue.py |
| `SHAYARI_ENABLED` | false | dashboard/shayari_panel.py |
| `SINDHI_GEMINI_TTS` | false | app/services/shayari_pipeline.py |
| `SINDHI_TTS_MODEL` | - | app/services/shayari_sindhi.py |
| `SUPABASE_ANON_KEY` | (secret) | app/api/auth.py |
| `SUPABASE_URL` | - | app/api/auth.py |
| `SYNTHETIC_DISCLOSURE` | false | app/services/compliance.py |
| `TELEGRAM_BOT_TOKEN` | (secret) | app/services/notify.py |
| `TELEGRAM_CHAT_ID` | - | app/services/notify.py |
| `TEMP_MAX_AGE_DAYS` | 7.0 | app/core/config.py |
| `TOKEN_ENCRYPTION_KEY` | (secret) | app/services/token_crypto.py |
| `TRENDS_REGION` | - | app/services/trends.py |
| `USER_DAILY_GEMINI` | 200 | app/core/db_limits.py |
| `USER_DAILY_VIDEOS` | 5 | app/core/db_limits.py |
| `VEO_ENABLED` | False | app/core/config.py |
| `VEO_MAX_PER_VIDEO` | 1 | app/core/config.py |
| `VEO_MAX_USD_PER_VIDEO` | 6.0 | app/core/config.py |
| `VEO_MODEL` | veo-3.1-generate-preview | app/core/config.py |
| `VEO_SCENES` | - | app/core/config.py |
| `VEO_USD_PER_SECOND` | 0.75 | app/core/config.py |
| `VIDEO_FPS` | 30 | app/core/config.py |
| `VIDEO_HEIGHT` | 1920 | app/core/config.py |
| `VIDEO_WIDTH` | 1080 | app/core/config.py |
| `YOUTUBE_REDIRECT_URI` | - | app/services/youtube_web.py |
<!-- AUTO-ENV-END -->

Please note:
- With **`AUTO_PUBLISH=true`**, approved videos that are scheduled are uploaded to YouTube automatically.
- With **`AUTO_PRODUCE=true`**, while the server runs, channels with a schedule above 0 produce videos automatically and use up Gemini quota.
- Write each key only once in `.env`.
- Long-video settings use the `LONG_*` variables.
- `FRONTEND_ORIGINS` (default `http://localhost:5173`) is for the React frontend CORS. `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (alerts) and `TRENDS_REGION` are optional; they appear as comments in `.env.example`.
- Long-form uploads use category 27 (Education) from the `long_package.json` metadata; Shorts stay on category 22.
- With **`LONG_AUTO_APPROVE=true`**, a long-form video is approved and scheduled automatically as soon as it is `ready` (`needs_review` is never uploaded automatically). Off by default.

## 11. YouTube setup and limits

1. Create a project in Google Cloud and enable **YouTube Data API v3**.
2. **Google Auth Platform:** External, scopes `youtube.upload` and `youtube.readonly`, then **Publish app** (otherwise the token expires in 7 days).
3. Save the **Desktop app** client JSON as `client_secret.json` in the project folder.
4. Run `python -m scripts.connect_youtube <channel id>`.

Limits (according to the YouTube docs):
- Until a new API project passes the compliance audit, its uploaded videos stay **private**.
- One upload costs about 1600 quota units; you get 10,000 units per day.
- Videos longer than 15 minutes usually require the channel to be verified.

## 12. Security

- Never share `.env`, `client_secret.json` or `data/tokens/`, and never commit them to git.
- If a key is shared in a chat or screenshot, create a new one and revoke the old one.
- The API uses token login (`API_TOKEN` in `.env`, Step 45). The dashboard sends the token itself. Also add HTTPS before exposing it to the internet.
- For a paid Gemini key, use a separate Google Cloud project and set a budget alert in Cloud Billing.

## 13. Tasks

### 13.1 Completed long-form upgrade tasks

<!-- DONE-START -->
| # | Task | Completed work |
|---|---|---|
| 25 | Source-backed research and fact verification | Google Search se chapter-wise facts aur source links; long_research.json |
| 26 | Long-form outline and chapter script generation | Script validation: words, scenes, pacing, hook, dohrayi narration |
| 27 | Relevant scenes and visual assets | Clip author/license tracking, visual report aur credits |
| 28 | Professional long-form narration | Pronunciation rules, scene/chapter pauses, loudness balance, resume aur narration report |
| 29 | Synchronized 16:9 editing and chunk rendering | 1920x1080 chunk render, resume, concat aur final audio mix; drift 0.01s |
| 30 | End-to-end long-form quality assurance | Coverage, timing, captions, audio, black frames, 16:9 aur episode checks; 0 error live run |
| 31 | Long-form YouTube metadata and packaging | Title/description/tags, chapter timestamps, credits, 1280x720 thumbnail aur publishing metadata; live Gemini SEO check Task 36 mein |
| 32 | YouTube series continuity | Series table, episode numbering, style aur structure reuse |
| 33 | Configurable AI providers, models, and limits | AI_PROVIDER, retry/throttle limits aur long-form video size .env se configurable |
| 34 | Long-form API and dashboard workflow | 8-stage long pipeline, progress, resume, approve, series API aur Long-form dashboard page; Shorts routes unchanged |
| 35 | Shorts compatibility and regression coverage | Poori suite pass; 9:16 aur 16:9 profile aur shared helpers ke regression tests |
| 36 | Full long-form acceptance run | 9.8 min 1920x1080 episode: research, script, narration, render, QA 0 error, thumbnail, SEO; 14 Gemini requests, 21 min runtime |
| 37 | UI: navigation, header, Dashboard | Icon navigation, branded header, Dashboard page with real stats, API status, recent videos and quick actions |
| 38 | UI: Gemini API Key panel | Sidebar key panel with status, masked key, model name, Test connection and change key without restart |
| 39 | UI: Videos page | KPI cards on Videos page |
| 40 | UI: Long-form page | Stage progress line and colored QA issues |
| 41 | UI: Content Library and Shorts | Searchable library with thumbnails and Shorts workspace |
| 42 | UI: Thumbnail Studio and AI Voiceover | Thumbnail gallery with download and narration viewer |
| 43 | UI: charts and pagination | Dashboard charts (daily videos, status, Short/Long) with 7/30/90 day range; Videos grid pagination |
| 44 | UI: Settings page | Settings page and /settings/app API for 5 safe .env settings with validation; other keys and secrets untouched |
| 45 | API login (token) | auth.py, API_TOKEN, dashboard token header, 11 tests |
| 46 | Public publishing ki tayari | public + LONG_AUTO_APPROVE guard, scripts.preflight_public, 6 tests |
| 47 | Content audit | scripts.content_audit: music duplicates/license, duplicate titles, video report, 7 tests |
| 48 | README safai aur remaining tasks | Steps ka order, purane jumle, raw commands hata diye, naye tasks jode |
| 49 | Long-form kala screen fix | 5 kali clips (scene 16,23,25,56,72) badli; QA ok, sirf 3 chunks dobara render |
| 50 | Clip relevance check | Scene 22 aur 24 ki galat clips badli (astronaut moon walk, sun heat space) |
| 51 | Music safai aur license | Historical cleanup kept the verified Snowfall track; the expanded, verified library is documented in Background Music Library above |
| 52 | Videos ka manual review | #6 approved, #5 rejected, #1 ready (claim review baqi), #2 published private, #13 aur #14 ready |
| 53 | Dashboard port jaanch | Dashboard API port 8001; port 8000 par ek doosri service chal rahi ho to us se takraav nahi |
| 55 | Videos par Delete aur Download | DELETE aur download route, dashboard par buttons (Videos aur Long-form), safe run folder delete |
| 56 | Simple Create Video page | Ek form se Short ya Long video, madad ke text, validation |
| 57 | AI Chat Assistant | Chat se topic ideas aur guide, idea se seedha video banane ka button |
| 58 | Supabase Auth setup | Supabase JWT validation, admin role (ADMIN_EMAILS), /auth/me, API_TOKEN service admin |
| 59 | User isolation | users table, user_id, har route par user ka filter, admin sab dekhe |
| 60 | Auth UI | Email login/signup, verification, reset code, session refresh, Google login (PKCE), logout, profile |
| 61 | Admin role | ADMIN_EMAILS se admin, admin sab dekhe, user sirf apni rows, /settings sirf admin |
| 63 | Per-user limits | Har user ki daily videos aur Gemini limit, channel naam per-user unique, scheduler user-wise |
| 67 | Multi-Topic: time distribution | 1-8 subtopics, add/remove/edit/move, total 10/15/20 minute ka hisaab, manual adjust |
| 68 | Multi-Topic: AI suggestions aur outline | Subtopic suggestions, complexity se waqt, outline preview (maujooda Gemini client) |
| 69 | Multi-Topic: outline edit aur approval | Outline edit, approve ke baad hi generation |
| 70 | Multi-Topic: generation | Topic-wise connected script, ek final video, failed topic ka retry |
| 71 | Multi-Topic: Create Video UI | Create Video page par Long mein Single ya Multi-Topic Builder |
| 72 | Multi-Topic: tests aur README | Regression tests aur Multi-Topic feature docs |
| 73 | Pexels clips | Pixabay + Pexels merge (Short aur Long), duplicate se bachao, license/credits record |
| 74 | AI image + Ken Burns fallback | Stock clip na mile to Gemini image + zoompan, Short (9:16) aur Long (16:9) dono |
| 75 | Optional Veo video source | Veo (Gemini API) optional visual source, default band, sirf chune hue scenes, kharche ki hadd |
| 76 | Thumbnail A/B | Har video ke 3 thumbnails (A asli, B/C naye frame aur text), 48 ghante rotation, views/din se muqabla |
| 77 | Multi-language SRT upload | Run folder se SRT banana (Short aur Long) aur YouTube par caption upload |
| 78 | Comment reply drafts | AI comment ka jawab draft likhta hai, aap approve karte hain, tab hi YouTube par post hota hai |
| 79 | Cost aur quota dashboard | Gemini requests aur YouTube upload quota ek jagah |
| 80 | Originality & Compliance Guard | Publish se pehle license, duplicate title/script, upload gap, disclosure flag aur Gemini originality check |
| 81 | Create Video: channel ke saath khali topic | Create page ka validate channel ko ginta hai, Generate jaisa behaviour |
| 82 | Long-form narration fail (Edge TTS) | Long narration ko Short jaisi 6 koshish aur fallback voice |
| 83 | Urdu TTS aarzi failure: scene cache | tts.py: saaf text, har language ki fallback voice, kamyab scenes ka cache (resume par sirf failed scene dobara) |
| 84 | Long-form kala frame fix (#7 scene 37) | Scene 37 ki kali clip badli, sirf zaroori chunk dobara render |
| 85 | Shayari Studio: bunyad | SHAYARI_ENABLED flag (default band), shayari_core.py aur shayari_ledger.py (provenance table) |
| 86 | Poetry input aur zaban | shayari_text.py: Urdu/Sindhi/Roman Urdu/English pehchan, text safai, sher/misra taqseem, rights declaration |
| 87 | Emotion aur matlab ka tajziya | shayari_emotion.py: Gemini se har sher ka emotion, intensity, matlab aur imagery, keyword fallback, manual override |
| 88 | Recitation engine | shayari_voice.py: emotion ke hisaab se rate/pitch/pause, tts.py reuse, output tts.Voiceover, apni recording upload |
| 89 | Original music engine | shayari_music.py: emotion se rule-based composition, numpy synthesis (koi sample/SoundFont nahi), WAV + MIDI + JSON, seed se dobara wahi |
| 90 | Cinematic scene planner | shayari_scenes.py: har sher ka alag chehre ke baghair scene, purana collect_short_clips reuse, pichli clips se bachao |
| 91 | Poetry captions (RTL) | shayari_captions.py: misra-by-misra captions, Nastaliq/Naskh font choice, credit line, purana render_video reuse |
| 92 | Title, description, hashtags, thumbnail | shayari_seo.py: Gemini SEO (1 request) ya local fallback, shayar credit aur AI voice/music disclosure description mein, thumbnail purane make_thumbnail se |
| 93 | Similarity aur copyright-risk checks | text (shingles), thumbnail (dhash), clips, music (seed/key/chords), audio fingerprint (pitch-class) apni library ke khilaf, aur Gemini grounded web check; rights original ho to likely_copy block, warna warning; checklist mein jura; monetization ki guarantee nahi |
| 94 | Pre-upload checklist | shayari_checklist.py: rights, similarity, ledger, originality auto jaanch aur 6 manual ticks; compliance.check_compliance shayari run par ise chalata hai (naya duplicate nahi) |
| 95 | Shayari pipeline, API aur Create Video mode | shayari_pipeline.py (8 steps), /shayari/analyze, /shayari/generate, /shayari/{id}/checklist, Create Video mein Studio radio (sirf SHAYARI_ENABLED par), scripts.try_shayari |
| 96 | Shorts end-to-end acceptance | English aur Urdu ki asli Short ready, resume_dir se usi folder mein dobara chalna, --stop-after se resume test, music report run folder mein, ledger check; scripts.accept_shayari |
| 97 | Sindhi support | Sindhi text pehchan, huroof ki jaanch, emotion tajziya aur captions; awaaz sirf apni recording se (--recording file.mp3 --i-own-recording) |
| 98 | Melodic recitation (tarannum style) | Gaana nahi, tarannum-style recitation: dheemi awaaz, har sher ka halka sur-utaar (TARANNUM_PITCH), lambe pause, music mein zyada melody (melodic=True); pipeline/API/dashboard mein style option (default tarannum, spoken bhi); koi singing model nahi, koi gulukar ki nakal nahi |
| 99 | Shayari regression aur docs | 6 regression tests (flag band par 403, rights ke baghair nahi chalta, purane pipelines mein shayari nahi, quality default words, compliance normal video par checklist nahi chalata) aur README ka Shayari Studio section |
| 100 | Audit report | scripts.audit_project: syntax, imports, routes, env, README, backup files aur tests ki read-only report |
| 101 | Light-only UI foundation | dashboard/theme_light.py: light theme layer (theme.CSS ke upar), har module ka accent rang, empty state, toast; .streamlit/config.toml base light |
| 102 | My Projects page | Drafts, processing, completed, failed; search, type filter, rename, duplicate, resume; Videos page nahi toota |
| 103 | Job control | Cancel flag, ek waqt mein ek AI kaam (lock), disk space aur file size check, temp safai, CPU/memory hadd (.env se); runner mein hook agla step |
| 104 | Story data aur memory | story_data.py: Story, chapters, scenes, characters, locations ka structured data, compact summary, multi-part continuation, story.json |
| 105 | Story-to-Video pipeline | story_pipeline.py, story_routes.py, story_panel.py: story se video (chapter/scene split, visuals ek Gemini request per chapter, long pipeline ke stages fact-check ke baghair, parts, resume) |
| 106 | Character aur Voice library | Kirdar, narrator, host profiles, voice aur pronunciation dictionary, apni assets; voice cloning nahi |
| 107 | News aur Talk Show Studio | news_core.py, news_gen.py, news_voice.py, news_render.py, news_pipeline.py, news_routes.py, news_panel.py: multi-speaker script (news ya talk show), har speaker ki alag Edge TTS awaaz, lower-thirds, scrolling ticker, captions, FACTUAL/FICTIONAL label, Create Video mein News / Talk Show mode |
| 108 | Documentary Studio | documentary.py, documentary_routes.py, documentary_panel.py: 4 templates (history, science, tech, biography), sources report |
| 109 | Poetry Studio ki AI generation | shayari_draft.py, scripts.shayari_draft, Shayari Studio ka AI Draft tab: topic se draft, qafiya/radeef jaanch, pronunciation test |
| 110 | Scene editing tools | scene_edit.py, scene_render.py, scripts.scene_edit: reorder, duplicate, delete, clip swap, apni video/image se clip replace, transition type/lambai, music volume, ducking, sfx on/off, settings ke saath render |
| 111 | Asset library | asset_index.py, scripts.asset_index, Content Library ka Assets tab: search, filter, preview, license aur storage usage |
| 112 | Social presets aur metadata | social_presets.py, social_routes.py: 16:9, 9:16, 1:1 presets, metadata jaanch aur publishing checklist |
| 113 | Privacy, Terms, licenses | legal_docs.py, scripts.legal_docs: privacy/terms templates, third-party notice, data export aur delete |
| 114 | React frontend | frontend/ (Vite + React, light-only, har module ka alag accent): Dashboard, Videos, Create Video (Short aur Long), Shayari Studio, Long-form, Channels, Analytics, Settings pages; Streamlit dashboard saath chalta hai |
| 115 | Premium UI (React) | Design system, Approval Center, Production, Cost, System Health, Calendar, Asset Manager, Notification Center, Repurposing Studio, Gemini Key panel, Multi-Topic Builder, Documentary, News aur Shayari AI Draft (Steps 115a-115k) |
| 116 | README safai aur backlog | Purana Creative Studio jumla theek kiya, backlog mein 8 baqi items jode |
| 117 | README env scanner fix | os.environ[...], in os.environ, env/flag helpers, dashboard aur .env.example bhi scan hote hain |
| 118 | Scene edit API aur React panel | Short run ke scenes ka API aur Scene Editor page: reorder, duplicate, delete, clip swap/replace, transition/music settings, background render |
| 123 | React/Streamlit parity batch 1 | Chat, My Projects, Variations, Thumbnail Studio, Voice Library, Usage pages (React) |
| 124 | Smart Render Queue | SQLite job queue: queue, pause/resume (queued jobs), cancel, auto-retry, logs, resource gating; /queue routes aur React Render Queue page |
| 125 | Video QA score aur review UI | Maujooda quality reports par 0-100 score, grade, category breakdown, aspect ratio aur duplicate scene checks, review accept/needs_fix, React Quality Check page |
| 126 | Script and Storyboard Intelligence | Storyboard ki local jaanch (khali scene, numbering, duplicate/milti-julti narration, pace, repetitive opening, duplicate visual), optional Gemini notes (character, emotion, camera, continuity), React Storyboard page |
| 127 | Voice and Audio Intelligence Lab | Audio validation (corrupted, silence, quiet/loud, clipping), music balance, subtitle sync, scene loudness consistency, upload validation, voice preset form (React Audio Lab) |
| 128 | Backup and Recovery Center | Database aur config backup, history, restore (pehle safety backup), retention, disk usage, interrupted jobs recovery, React Backup & Recovery page |
| 129 | Trend Research and Thumbnail Intelligence | Topic opportunity score (trend match, novelty, title length), research history DB, AI title suggestions, thumbnail readability check, A/B report view (React Research & Thumbnails) |
| 130 | Content Performance Intelligence | Published videos ka overview (views, likes, comments, engagement), best topics, language aur channel breakdown, do videos ka comparison, AI insights, React Performance page; retention/CTR unavailable |
| 131 | Dashboard live activity and KPIs | React Dashboard me render queue summary, running jobs, unreviewed QA errors aur last database backup ka card; har card alag se unavailable ho sakta hai |
| 132 | Queue Long/Multi jobs, queue failure notifications, cost breakdown | Render Queue ab Short, Long, Multi-Topic aur Redo chalati hai (JOB_LOCK ke saath); fail par video failed mark hoti hai aur retry usi video se resume; queue failures Notification Center me; Cost page par per-channel aur per-video estimate |
| 133 | Sources and Licenses view | React page: documentary sources (links, publishers, grounded flag) aur unknown-license assets |
| 134 | UTF-8 console fix, delete buttons, Content Hub, aqua border | Windows charmap error (Urdu progress print) fix, Thumbnail Studio me delete, Content Hub page, har page par aqua border |
| 135 | Delete buttons on Videos and Approvals | Videos aur Approvals pages me delete button (confirm, force option) |
| 136 | Create Studio | Image (Gemini), content (description/post/script), thumbnail (video frame + text) ek React page par |
| 137 | ChatGPT-style Chat Assistant | Chat page: multiple chats (browser me saved), New chat/delete, modes (Chat, Write content, Create image), tone/length/language options, Copy aur Regenerate |
| 138 | MCP server for video control | app/mcp_server.py: list, approve, schedule, publish via FastAPI |
| 139 | Publish button on Videos page | PublishButton.jsx: approve then publish/retry with confirm |
| 140 | English API and publish messages | PublishButton English errors; API detail strings translated |
| 141 | English API error messages | app/api detail strings translated via scripts/translate_api_messages.py |
| 142 | English publisher messages | publisher.py PublishError strings translated |
| 143 | GitHub push | Clean repo pushed to private GitHub repo |
| 144 | README English cleanup | Hand-written README sections translated to English via scripts/translate_readme.py |
<!-- DONE-END -->

### 13.2 Remaining long-form upgrade tasks

<!-- TODO-START -->
| # | Task | Details | Requirement |
|---|---|---|---|
| 54 | Public publishing | Videos are still private; audit pending | LONG_AUTO_APPROVE=false, preflight clean, YouTube compliance audit, then DEFAULT_PRIVACY=public |
<!-- TODO-END -->

### 13.3 Additional backlog

<!-- BACKLOG-START -->
| Item | Details |
|---|---|
| Documentary live run | Run with real Gemini + Edge TTS still pending (Steps 108, 115j) |
| News and Talk Show live run | Run with real Gemini + Edge TTS still pending (Step 107) |
| Sindhi Gemini TTS live verify | Code exists, not live-verified (Step 97) |
| Grounded web check live verify | Needs Search grounding quota, 429 on the free key (Step 93) |
| Veo live test | Needs a paid key (Step 75) |
| Commercial license verify | Edge TTS UNVERIFIED, Gemini TTS Preview terms; check before monetization |
<!-- BACKLOG-END -->

### 13.4 Dropped tasks

| # | Task | Reason |
|---|---|---|
| 62 | Per-user YouTube OAuth | The project has a single owner (admin). The current channel connect flow is enough |
| 64 | Subscription / Plans | There are no other users, so it is not needed |

## 14. Complete implementation steps

These steps are the implementation history of the Shorts pipeline and its support services. The pending long-form tasks are in the separate list above.

| Steps | Work completed |
|---|---|
| 1-2 | Python environment, dependencies/configuration, project structure aur environment checks |
| 3-5 | Gemini research/script/storyboard, Edge TTS voiceover/timestamps aur Pixabay stock clip search |
| 6-8 | FFmpeg vertical video editing/captions, SEO/thumbnail/quality checks aur ek-command pipeline |
| 9-10 | SQLite data layer, FastAPI backend aur Streamlit dashboard |
| 11-13 | YouTube OAuth/upload, approve/schedule/retry, auto-production controls aur analytics |
| 14-18 | Multilingual captions, variations, background music/ducking/SFX, fact-check, channel branding aur trend research |
| 19-20 | Script/clip edit aur redo/resume, maintenance, database backups, log rotation aur local service/Docker helpers |
| 21-22 | Dashboard theme aur Gemini API-key management |
| 23-24 | Long-form outline/chapter script generation aur grounded, chapter-wise fact-check |

### Step 25: Source-backed research and fact verification
- long_research.py, LONG_RESEARCH_GROUNDED, facts har chapter ke prompt mein
- Total 480 tests.

### Step 26: Long-form outline and chapter script generation
- long_validation.py, try_long_script mein research aur jaanch
- Total 480 tests.

### Step 27: Relevant scenes and visual assets
- long_visuals.py, visual_report.json, visual_credits.json, credits_text for description
- Total 488 tests.

### Step 28: Professional long-form narration
- long_narration.py, LONG_VOICE/LONG_VOICE_RATE/LONG_*_PAUSE, narration_report.json
- Total 495 tests.

### Step 29: Synchronized 16:9 editing and chunk rendering
- long_render.py (plan_chunks, chunk signature resume, concat -c copy, render_report.json), try_long_render
- Total 498 tests.

### Step 30: End-to-end long-form quality assurance
- long_quality.py (check_long_quality, long_quality.json), try_long_quality
- Total 501 tests.

### Step 31: Long-form YouTube metadata and packaging
- long_package.py (build_long_package, chapter_timestamps, long_package.json), try_long_package; 3 unit tests
- Total 513 tests.

### Step 32: YouTube series continuity
- db_series.py (create_series, attach_episode, save_structure, series_style), migration series + videos.series_id/episode_no
- Total 506 tests.

### Step 33: Configurable AI providers, models, and limits
- make_gemini_client factory, requests_made counter, GEMINI_MIN_INTERVAL_SECONDS, LONG_* values ab .env se bhi parhi jati hain
- Total 469 tests.

### Step 34: Long-form API and dashboard workflow
- long_pipeline.py, long_routes.py (/long/generate, /long, /videos/{id}/long, resume, approve, /series), dashboard/long_page.py
- Total 510 tests.

### Step 35: Shorts compatibility and regression coverage
- tests/test_profiles_regression.py (default profiles, segment_args crop, shared segment_args/build_ass)
- Total 513 tests.

### Step 36: Full long-form acceptance run
- run_long_acceptance.py, acceptance_report.json; music ke saath final mix alag verify
- Total 513 tests.

### Step 37: UI: navigation, header, Dashboard
- dashboard/ui.py, dashboard/home_page.py, streamlit_app.py patches
- Total 516 tests.

### Step 38: UI: Gemini API Key panel
- dashboard/key_panel.py patch
- Total 516 tests.

### Step 39: UI: Videos page
- streamlit_app.py page_videos patch
- Total 516 tests.

### Step 40: UI: Long-form page
- dashboard/long_page.py
- Total 516 tests.

### Step 41: UI: Content Library and Shorts
- dashboard/library_page.py, shorts_page.py
- Total 516 tests.

### Step 42: UI: Thumbnail Studio and AI Voiceover
- dashboard/thumb_page.py, voice_page.py
- Total 516 tests.

### Step 43: UI: charts and pagination
- dashboard/charts.py, home_page.py and streamlit_app.py patches
- Total 518 tests.

### Step 44: UI: Settings page
- app/services/app_settings.py, app/api/settings_routes.py, dashboard/settings_page.py
- Total 521 tests.

### Step 45: API login (token)
- app/api/auth.py (install_auth, load_token), api_token parameter create_app mein, dashboard/api_client.py token header bhejta hai
- `API_TOKEN` `.env` mein set ho to har route par `X-API-Key` ya `Bearer` token zaroori (sirf /health khula). Khali ho to login band
- Video/thumbnail file links par `?token=` chalta hai (browser header nahi bhej sakta)
- tests/test_auth.py

### Step 46: Public publishing ki tayari
- app_settings.py mein guard: DEFAULT_PRIVACY=public ke sath LONG_AUTO_APPROVE=true allowed nahi
- scripts/preflight_public.py: public karne se pehle jaanch (keys, token, channels, limits, audit checklist)
- tests/test_public_guard.py

### Step 47: Content audit
- scripts/content_audit.py: music (duplicates, hash naam, LICENSES.md), duplicate titles, har video ka quality/fact-check summary
- assets/music/LICENSES.md mein har track ka source aur license likhein (khud bharna hai)
- tests/test_content_audit.py

### Step 48: README safai
- Steps log sort kiya, purana '12 tasks' jumla theek kiya, raw commands hataye, tasks 49-54 jode
- Total 551 tests.

### Step 49: Long-form kala screen fix
- Wajah: LEADING_BLACK_MAX=2s se lambi kali clips; clips.backup.json mein purani halat
- Total 551 tests.

### Step 50: Clip relevance check
- Naye clips roshan landscape, avg brightness 49+
- Total 551 tests.

### Step 51: Music safai aur license
- LICENSES.md update; mood tracks nahi hain, Snowfall fallback
- Total 554 tests.

### Step 52: Videos ka manual review
- #8/#9 retry se #13, #14 bane
- Total 554 tests.

### Step 53: Dashboard port jaanch
- Dashboard API port 8001; port 8000 par ek doosri service chal rahi ho to us se takraav nahi
- Total 554 tests.

### Step 55: Videos par Delete aur Download
- published video YouTube par rehti hai; delete ke liye confirm
- Total 564 tests.

### Step 56: Simple Create Video page
- dashboard/create_page.py, menu mein sab se upar; purane Generate aur Long-form pages rahe
- Total 567 tests.

### Step 57: AI Chat Assistant
- POST /chat, dashboard/chat_page.py, har sawal par 1 Gemini request
- Total 576 tests.

### Step 58: Supabase Auth setup
- app/api/auth.py, scripts/check_supabase.py; login UI Task 60 mein
- Total 585 tests.

### Step 59a: User isolation, schema
- Backup data/backups/, migration 6: users table, user_id (channels, videos, series); purana data NULL = admin ka
- app/core/db_users.py: ensure_user, can_see, owner_filter, set_owner; tests/test_db_users.py
- API ka behaviour abhi wahi; route-wise filter 59b mein

### Step 59b: User isolation, routes
- app/core/context.py (CURRENT_USER), app/api/isolation.py: har request user ke context mein, /videos/{id} aur /channels/{id} par dusre ki row 404, /settings/* sirf admin
- db.py, db_series.py, db_production.py: list/get/create user_id se filter; admin, API_TOKEN aur scheduler sab dekhte hain
- Abhi baqi: channel ka naam sab users mein unique hai; scheduler sab users ke scheduled channels chalata hai (Task 63 mein limits)
- tests/test_isolation.py

### Step 59: User isolation
- 59a schema, 59b context + middleware guard; purana data admin ka (NULL)
- Total 597 tests.

### Step 60a: Login page (email + password)
- app/services/supabase_auth.py (signup, login, refresh, reset code, logout), dashboard/auth_ui.py (login page, sidebar logout, Profile page)
- AUTH_REQUIRED=true ho to login zaroori; false ho to API_TOKEN wala purana tareeqa. File links par ?token= se login token bhi chalta hai
- Google login 60b mein; tests/test_supabase_login.py, tests/test_login_support.py

### Step 60: Auth UI
- 60b: app/services/oauth_google.py, Google button in dashboard/auth_ui.py (GOOGLE_LOGIN=true), tests/test_oauth_google.py, tests/conftest.py (tests ko .env ke AUTH_REQUIRED se alag rakhta hai)
- Total 632 tests.

### Step 61: Admin role
- tests/test_admin_role.py: 401/403/503, user vs admin, service token, verifier role
- Total 632 tests.

### Step 63: Per-user limits
- app/core/db_limits.py, app/api/limits.py (429, /limits/me, /limits/{id} admin), migration 7 (channels unique per user, user_limits, gemini_usage), gemini_client _count_usage, tests/test_limits.py, tests/test_gemini_limit.py
- Total 662 tests.

### Decision: single-owner project
- Task 62 aur 64 chhode gaye. Login, user isolation aur limits (58-63) code mein rahe, par naya multi-user kaam nahi hoga
- Baqi sirf Task 54 (public publishing)

### Step 65: Kai channels ki tayari
- scripts/channels_report.py: har channel ka connect status, daily plan, quota check (roz 10,000 units / 1600 = 6 uploads, sab channels mila kar); --connect-missing se baqi channels ek ek karke connect
- YouTube quota aur Gemini limit poore project ki shared hain, channel ki alag nahi
- tests/test_channels_report.py
- Total 664 tests.

### Decision: login abhi band
- Supabase ka confirmation email nahi ja raha tha (Error sending confirmation email), is liye .env mein AUTH_REQUIRED=false aur GOOGLE_LOGIN=false
- Code (Task 58-61) wahi hai; baad mein SMTP set karke AUTH_REQUIRED=true karna hoga

### Plan: Multi-Topic Video Builder (Tasks 67-72)
- Scope: user-facing feature sirf Create Video page par; sidebar, Dashboard, Videos, Long-form wagaira unchanged
- Backend: naye files (service module aur routes), Short aur Single Long ka code nahi badalta; maujooda Gemini key aur services use hongi
- Pehle Step 66 ke 3 failing dashboard tests theek honge, phir 67 se 72

### Step 66: UI: Videos aur Create Video pages
- dashboard/videos_page.py: har card par Open aur Delete (confirm popup); Open par sirf us video ka page (player, description, tags, quality, fact-check, actions) aur Back to Videos; streamlit_app.page_videos ab isko call karta hai
- dashboard/create_page.py: sections wala form; Short 30s/45s/1m/1.5m aur Custom, Long 3-20 minute aur Custom; summary aur banne ka andaaza
- 2 minute abhi nahi: Short ki hadd 90 second (GenerateRequest, db_production) aur Long ki kam az kam 3 minute (LongRequest)
- tests/test_dashboard_publish.py ka run_app ab vid_open set karta hai (detail Open ke baad dikhti hai)
- tests/test_videos_page.py, tests/test_create_duration.py

### Step 67: Multi-Topic: time distribution
- app/services/multitopic.py (clean_topics, add/remove/edit/move_topic, allocate, adjust, validate_plan, build_plan); jod hamesha total ke barabar, har topic kam az kam 60 second
- tests/test_multitopic.py
- Total 694 tests.

### Step 68: Multi-Topic: AI suggestions aur outline
- app/services/multitopic_ai.py (suggest_topics, weigh_topics, smart_plan, build_outline); har kaam 1 Gemini request, AI fail ho to barabar waqt; outline multi_outline.json mein cache
- tests/test_multitopic_ai.py
- Total 700 tests.

### Step 69: Multi-Topic: outline edit aur approval
- app/services/multitopic_state.py (new_state, set_outline, update_plan, edit_outline, edit_outline_topic, approve, require_approved); multi_state.json; koi bhi edit approval hata deta hai; signature se file ki chheda-chhaad pakri jati hai
- tests/test_multitopic_state.py
- Total 708 tests.

### Step 70: Multi-Topic: generation
- app/services/multitopic_gen.py: har topic ek chapter (long_chapter_XX.json cache), phir maujooda long_pipeline stages (validate, factcheck, continuous narration, clips, render, quality, package); approve ke baghair run_multi_pipeline nahi chalti
- app/api/multi_routes.py: /multi/suggest, /multi/plan, /multi/outline, /multi/start (approved ke baghair 409), /videos/{id}/multi, /videos/{id}/multi/resume; main.py mein register_multi_routes ki ek line
- Approve aur Publish ka maujooda flow wahi; multi video ka retry /multi/resume se (Long-form page ka Resume single pipeline chalata hai)
- tests/test_multitopic_gen.py, tests/test_multi_routes.py
- Total 717 tests.

### Step 71: Multi-Topic: Create Video UI
- dashboard/multi_panel.py: 10/15/20 minute, 1-8 subtopics (add/edit/remove/reorder/AI suggest), topic-wise waqt (manual adjust, total barabar, AI se baantna), outline edit aur approve, approve ke baad start, topic-wise progress aur failed topic resume
- dashboard/create_page.py: Long mein mode radio (Single topic / Multi-Topic Builder); Short aur Single Long wahi; sidebar aur baqi pages unchanged
- tests/test_multi_panel.py (helpers aur Create page ke teeno modes)
- Total 723 tests.

### Step 72: Multi-Topic: tests aur README
- tests/test_multi_regression.py: sidebar ke 16 pages ka naam/tarteeb wahi, Multi-Topic sidebar mein nahi, Short aur Single Long ke purane API calls, validation, main.py mein dono routes
- README 4.3 Multi-Topic section; arrow aur emoji labels ko \u escape se likha (paste mein non-ASCII bigad jata tha)
- Total 729 tests.

### Step 73: Pexels clips
- app/services/short_clips.py (collect_short_clips, portrait ko tarjih), pipeline.py ab short_clips use karta hai (redo bhi), pexels.py, stock.py; 6 naye tests; Total 800 tests.
- Total 800 tests.

### Step 74: AI image + Ken Burns fallback
- ai_image.py build_prompt(portrait) aur portrait flag; AI_IMAGE_FALLBACK=true se on, AI_IMAGE_MAX_PER_VIDEO hadd; Shorts mein short_clips.py ke zariye; Total 800 tests.
- Total 800 tests.

### Step 75: Optional Veo video source
- app/services/veo_clip.py (generate_video, make_scene_clip_fn), long_clips.py aur short_clips.py mein veo_fn (chune hue scenes par stock se pehle); settings VEO_ENABLED=false, VEO_SCENES, VEO_MODEL, VEO_MAX_PER_VIDEO=1, VEO_MAX_USD_PER_VIDEO=6.0, VEO_USD_PER_SECOND; cache hui clip free; pehle fail par Veo band; scripts/try_veo.py (--yes ke baghair nahi chalta); 9 naye tests; asli key par live test NAHI hua (is key par Veo maujood nahi, paid key chahiye); Total 836 tests.
- Total 836 tests.

### Step 76: Thumbnail A/B
- app/services/thumb_ab.py (create_variants, rotate, report, apply_winner; tables thumb_variants/thumb_windows/thumb_ab_state CREATE IF NOT EXISTS), scripts/thumb_ab.py (create/tick/report/apply), 6 tests; winner kam az kam 10% behtar hona chahiye; CTR nahi, views/din ishara hai; Total 806 tests.
- Total 806 tests.

### Step 77: Multi-language SRT upload
- app/services/captions_srt.py (cues, SRT, upload_caption, lang_code), captions_source.py (voiceover.json ya narration/scene_*.json se words, ffprobe offsets), scripts/upload_captions.py (--dry-run, scope check), youtube.py SCOPE_FORCE_SSL; ek upload ~400 quota units; channel dobara connect karna hoga; 13 naye tests; Total 819 tests.
- Total 819 tests.

### Step 78: Comment reply drafts
- app/services/comment_drafts.py (fetch_comments, draft_comments, approve, reject, post_approved; table comment_drafts CREATE IF NOT EXISTS), scripts/comment_drafts.py (fetch/list/approve/reject/post); sirf approved draft post hota hai, auto-post nahi; reply par pehle se jawab wale comments skip; har run mein max 20 naye drafts; comments.list 1 unit, reply post 50 units; force-ssl scope, channel dobara connect karna hoga; 8 naye tests; Total 827 tests.
- Total 827 tests.

### Step 79: Cost aur quota dashboard
- usage.py, GET /usage, dashboard/usage_page.py (Dashboard mein expander), scripts.usage_report, bina login Gemini ginti (user local); Total 758 tests
- Total 758 tests.

### Step 80: Originality & Compliance Guard
- compliance.py (publish guard, COMPLIANCE_GUARD), originality.py aur /videos/{id}/originality, PUBLISH_MIN_GAP_MINUTES, SYNTHETIC_DISCLOSURE, ORIGINALITY_MIN_SCORE; Total 750 tests
- Total 750 tests.

### Step 81: Create Video: channel ke saath khali topic
- dashboard/create_page.py validate(has_channel), tests/test_create_validate.py; Total 764 tests
- Total 764 tests.

### Step 82: Long-form narration fail (Edge TTS)
- long_narration.py default max_attempts 3 se 6, tests/test_long_narration_retry.py; Total 766 tests
- Total 766 tests.

### Step 83: Urdu TTS aarzi failure: scene cache
- tests/test_tts_cache.py; Total 768 tests
- Total 768 tests.

### Step 84: Long-form kala frame fix (#7 scene 37)
- clips.backup_scene37.json aur render/video.before_fix.mp4 mein purani halat; #4 aur #7 ka run_dir ek hi hai
- Total 794 tests.

### Plan: AI Shayari Video Studio (Tasks 85-99)
- Scope: Urdu, Sindhi aur English shayari ki Short videos (pehle 9:16, 90 second tak); purane Shorts aur Long-form ka code nahi badalta
- Sab kuch feature flag (SHAYARI_ENABLED) ke peeche, naye shayari_* services aur Create Video ka ek naya mode; sidebar ke 16 pages unchanged
- Maujooda services reuse hongi: tts, audio_mix, captions, video_editor, thumbnail, seo_agent, compliance, originality; koi duplicate nahi
- Free tools pehle, har tool ka license aur pricing verify karke ledger mein likha jayega
- Copyright aur similarity checks risk kam karte hain, YouTube monetization ki guarantee nahi dete
- Kisi gulukar ya artist ki nakal nahi

### Step 85: Shayari Studio: bunyad
- shayari_ledger table khud banti hai (CREATE IF NOT EXISTS), asset type/source/license/model/prompt/seed/sha256/cost record, shayari_ledger.json export; koi purani file nahi badli; tests/test_shayari_foundation.py
- Total 868 tests.

### Step 86: Poetry input aur zaban
- Zaban pehchan heuristic hai (UI se override hoga), Urdu normalize, units (auto/couplet/stanza/line), 90 second andaza, rights check (original/public_domain/licensed/permission), assert_ready rights ke baghair rokta hai; tests/test_shayari_text.py
- Total 868 tests.

### Step 87: Emotion aur matlab ka tajziya
- Ek poem par 1 Gemini request, rights ke baghair request nahi jati, Gemini fail ho to local fallback, melodic sirf recommendation (effective delivery spoken, Task 98 tak), shayari_analysis.json aur ledger entry; tests/test_shayari_emotion.py
- Total 893 tests.

### Step 88: Recitation engine
- Har unit ek scene, misron ke beech comma break, consistent voice (max_attempts 3), kamyab units ka cache, ingest_recording (owner_confirmed zaroori, timing andaze se), Edge TTS ledger mein UNVERIFIED likha jata hai, ledger patch (unverified license unlicensed gina jata hai); tests/test_shayari_voice.py
- Total 893 tests.

### Step 89: Original music engine
- 10 emotion profiles, mode ke hisaab se safe chord progressions, pad/bass/arp/melody, stereo reverb, fade, peak 0.7, salt se har video ka alag music, ledger entry (own code), scripts/shayari_music_preview.py; numpy requirements mein; tests/test_shayari_music.py
- Total 925 tests.

### Step 90: Cinematic scene planner
- Koi extra Gemini request nahi, imagery Task 87 se, video-wide palette, shots alag alag, visual_mode stock/ai_first (AI_IMAGE_FALLBACK se auto), used_clip_ids (ledger + output/runs), clips ledger mein record; tests/test_shayari_scenes.py
- Total 925 tests.

### Step 91: Poetry captions (RTL)
- ASS verse captions fade ke saath, har misra bolne ke waqt aata hai, lambi lines wrap aur font chhota, final ffmpeg call se pehle captions.ass badli jati hai (video_editor.py unchanged), SFX band, music sirf is video ki; tests/test_shayari_captions.py
- Total 925 tests.

### Step 92a: Quality check, Shayari caption mode
- quality.check_video(caption_mode='words'|'verse'): verse mode mein har lafz ke caption ki ginti nahi parkhi jati, sirf captions ka hona, tarteeb aur waqt; Shorts aur Long ka behaviour wahi (default words); tests/test_quality_caption_mode.py

### Step 92: Title, description, hashtags, thumbnail
- tests/test_shayari_seo.py
- Total 948 tests.

### Step 93 (hissa): Similarity checks
- shayari_similarity.py: text (3-lafz shingles), thumbnail (dhash), clips (pichli videos ke ids), music (seed/key/bpm/chords) apni purani mukammal runs ke khilaf; sirf result.json wali runs; Baqi: audio fingerprint aur Gemini grounded check, is liye Task 93 abhi TODO mein; tests/test_shayari_similarity.py

### Step 93 (hissa 2): Audio fingerprint
- shayari_audiofp.py: music ka pitch-class sequence (0.5s frames), transposition aur chhote time shift ke saath muqabla, warn 75% / block 90%; shayari_similarity.py mein jora; sirf apni library ke khilaf; Baqi: Gemini grounded text check; tests/test_shayari_audiofp.py

### Step 93: Similarity aur copyright-risk checks
- tests/test_shayari_audiofp.py, tests/test_shayari_grounded.py
- Total 965 tests.

### Step 94: Pre-upload checklist
- tests/test_shayari_checklist.py
- Total 948 tests.

### Step 95a: Shayari Studio sidebar page
- dashboard/shayari_page.py: 4 tabs (Naya Video, Meri Videos, Checklist, Madad), SHAYARI_ENABLED band ho to page khud batata hai; sidebar ab 17 pages (Shorts ke baad Shayari Studio); Create Video se purana Studio radio hata diya; tests/test_shayari_page.py, test_multi_regression.py update

### Step 95: Shayari pipeline, API aur Create Video mode
- tests/test_shayari_pipeline.py, tests/test_shayari_routes.py
- Total 948 tests.

### Step 96: Shorts end-to-end acceptance
- tests/test_shayari_resume.py
- Total 953 tests.

### Step 97: Sindhi support
- Live check: scripts.check_sindhi_voice ne Edge TTS ki 318 awaazon mein 0 Sindhi dikhayi; Urdu awaaz Sindhi par nahi chalayi jati; Gemini TTS ka code maujood hai lekin live verify nahi hua (quota aur lambi awaaz ka masla ho sakta hai); Sindhi emotion tajziya kam bharosemand, khud padh kar check karein
- Total 1217 tests.

### Step 98: Melodic recitation (tarannum style)
- tests/test_shayari_tarannum.py
- Total 973 tests.

### Step 99: Shayari regression aur docs
- tests/test_shayari_regression.py
- Total 971 tests.

### Step 100: Audit report
- docs/audit_report.md aur docs/code_surface.txt; 992 tests pass; 34 backup files backups_local/archive_20261125 mein; steps log ki tarteeb scripts.sort_steps_log se
- Total 992 tests.

### Step 101: Light-only UI foundation
- theme_light.py, tests/test_theme_light.py.
- Total 1022 tests.

### Step 102: My Projects page
- services/projects.py, api/project_routes.py, dashboard/projects_page.py, tables project_drafts/project_names (CREATE IF NOT EXISTS), sidebar ab 18 pages.
- Total 1022 tests.

### Step 103: Job control
- services/jobcontrol.py, api/job_routes.py, config mein 5 settings.
- Total 1022 tests.

### Step 104: Story data aur memory
- Chapter/scene auto-split, characters aur locations ki pehchan, continuation_context (pichla summary + tail), split_parts; koi Gemini request nahi; tests/test_story_data.py. Total 1032 tests.
- Total 1032 tests.

### Step 105: Story-to-Video pipeline
- POST /story/analyze, /story/generate (rights_confirmed zaroori, chapters se part), GET /videos/{id}/story, POST /videos/{id}/story/resume; visuals story_visuals_XX.json mein cache; narration ek awaaz mein, character ki ek jaisi shakal ka daawa nahi; tests/test_story_pipeline.py, test_story_routes.py, test_story_panel.py.
- Total 1049 tests.

### Step 106: Character aur Voice library
- services/voice_library.py (tables lib_profiles, lib_pronunciations, lib_assets CREATE IF NOT EXISTS), api/library_routes.py (/library/*), dashboard/voice_library_panel.py (AI Voiceover page ka Voice Library tab, sidebar pages unchanged), scripts/try_voice_library.py; asset ke liye owner_confirmed aur license zaroori, voice sirf Edge TTS naam, zaban se match. Total 1089 tests.
- Total 1089 tests.

### Step 107a: News aur Talk Show Studio: bunyad
- app/services/news_core.py: Speaker/Line/Source/NewsScript, validate (factual ko source chahiye, claim lines ka source, asli shakhs ki nakal block, talk show mein 2+ speakers), timeline, assign_voices (Edge TTS awaazen), lower-thirds aur scrolling ticker ka ASS, FACTUAL/FICTIONAL label; koi Gemini ya network nahi; scripts/try_news_core.py; tests/test_news_core.py
- Baqi: 107b Gemini script aur multi-voice pipeline, 107c API aur dashboard panel

### Step 107b: News aur Talk Show: script, awaaz, render
- news_gen.py (Gemini, 1 request per attempt, validation fail par ek dafa galtiyan bata kar dobara; factual mode sirf user ke sources se, sources Gemini nahi banata; fictional mein asli shakhs block), news_voice.py (har speaker ki alag Edge TTS awaaz, tts._synth_with_retry reuse, asli timeline), news_render.py (studio background, lower-thirds, ticker, captions, FACTUAL/FICTIONAL label, FFmpeg), news_pipeline.py (voice, render, quality, package; factual video hamesha needs_review; description mein AI-voice disclosure); news_core.build_ass mein tl aur captions option; stock b-roll abhi nahi, background rang ka studio hai; tests/test_news_gen.py, test_news_voice_render.py, test_news_pipeline.py

### Step 107c: News aur Talk Show: API aur panel
- app/api/news_routes.py: POST /news/script, POST /news/start (approve ke baghair 409), GET /videos/{id}/news, POST /videos/{id}/news/resume; main.py mein register ki ek line; dashboard/news_panel.py (script review, lines edit, approve, progress); tests/test_news_routes.py, test_news_panel.py
- Baqi: panel ko Create Video page mein jodna (107d)

### Step 107: News aur Talk Show Studio
- Factual mode sirf user ke diye sources aur text se likhta hai (sources Gemini nahi banata), claim lines ka source zaroori, factual video hamesha needs_review; fictional mein tasdeeq zaroori aur asli shakhs ya jhoote quotes block; script approve ke baghair /news/start 409; description mein AI-voice disclosure; background rang ka studio hai, stock b-roll nahi; asli Gemini aur Edge TTS ke saath live run baqi; 1199 tests
- Total 1199 tests.

### Step 108: Documentary Studio
- Long-form pipeline reuse; /documentary/* routes, Create Video page mein panel, 7 tests; asli documentary run ki live jaanch baqi
- Total 1117 tests.

### Step 109: Poetry Studio ki AI generation
- Gemini se 1 request per draft (Urdu, English, 1-8 sher, optional radeef/qafiya); draft par ai_generated aur original_declared=False, rights declaration Naya Video mein aap karte hain; local qafiya/radeef jaanch spelling ke aakhri harf par (ghazal ya all mode), awaaz par nahi; pronunciation test shayari_pronounce rules aur Edge TTS (license UNVERIFIED, sirf sunne ke liye); drafts output/shayari_drafts mein, overwrite nahi; ledger se nahi jura; AI draft kisi maujooda shayari se anjaane mein mil sakta hai, publish se pehle khud check karein; 16 tests
- Total 1152 tests.

### Step 110: Scene editing tools
- Sirf Short runs (storyboard.json + clips.json); har edit se pehle scene_edit_backups; edit ke baad voiceover dobara banti hai (purani awaaz yaad rehti hai); replace ke liye license aur ownership tasdeeq zaroori, files custom_assets mein, asset index mein unknown; transition type render ke waqt build_filter_complex par lagta hai, video_editor.py unchanged; manual scene duration nahi (duration voiceover se aati hai, text badlein); custom music/voice file aur channel branding ka re-apply, dashboard/API panel baqi; 11 tests
- Total 1136 tests.

### Step 111: Asset library
- lib_assets, output/runs aur assets/music ka read-only index; segments aur TTS audio bina license gine jate hain; koi table ya file nahi badli
- Total 1117 tests.

### Step 112: Social presets aur metadata
- /social/presets aur /social/validate; title/description/tags/hashtags ki hadd, size aur duration jaanch; owner_approved ke baghair ready nahi; 2 test files
- Total 1109 tests.

### Step 113: Privacy, Terms, licenses
- docs/legal/ mein 3 template files; export mein tokens/secrets shamil nahi; delete default dry-run, --yes se asli; qanooni mashwara nahi, sirf template
- Total 1109 tests.

### Plan: AI Creative Studio (Tasks 100-113)
- Scope: Story-to-Video, News/Talk Show, Documentary, Character/Voice library, My Projects, asset library, light-only UI, commercial foundation. Maujooda Shorts, Long-form, Multi-Topic aur Shayari ka code nahi badalta
- Dashboard pehle Streamlit par raha; baad mein Task 114 mein React frontend bhi bana
- Sindhi awaaz Gemini TTS par bharosemand nahi (roz 10 requests, lambi awaaz); naye studios Urdu aur English mein, Sindhi sirf apni recording se
- Commercial license verify baaki: Edge TTS UNVERIFIED and Gemini TTS Preview terms; background-music track records are in `assets/music/LICENSES.md`
- Har phase ke baad tests, README aur regression check

### Step 114a: React frontend ki bunyad
- frontend/ (Vite + React, sirf react, react-dom, vite, plugin-react), app/api/main.py mein CORS (FRONTEND_ORIGINS, default localhost:5173), Dashboard aur Videos pages; chalane ke liye: API restart, phir `cd frontend; npm run dev` (http://localhost:5173); tests/test_cors.py

### Step 114b: React frontend: Create Video page
- frontend/src/api.js mein apiPost, pages/Create.jsx (Short aur Long single topic, channel, language, duration, validation purane dashboard jaisi, har 4 second progress polling), App.jsx mein route #/create; purane endpoints /generate aur /long/generate; backend nahi badla; Multi-Topic, Documentary aur News abhi sirf Streamlit par; tests/test_frontend_files.py
- Baqi (Task 114): Shayari Studio, Long-form, Channels, Analytics, Settings pages

### Step 114c: React frontend: Channels page
- frontend/src/pages/Channels.jsx: channel banana/delete (confirm), production schedule (roz videos, HH:MM waqt, lambai), branding (rang, caption size, logo, intro/outro), YouTube connect status aur Google login link; api.js mein apiSend (PUT/DELETE/POST); App.jsx mein route #/channels; purane endpoints (/channels, /production, /channels/{id}/schedule, branding, youtube); backend nahi badla; YouTube connect ke baad Google purane dashboard (port 8501) par wapas bhejta hai (DASHBOARD_URL); tests/test_frontend_channels.py
- Baqi (Task 114): Shayari Studio, Long-form, Analytics, Settings pages

### Step 114d: React frontend: Analytics aur Settings pages
- frontend/src/pages/Analytics.jsx (stats cards, video table, Stats refresh, AI recommendations 1 Gemini request), pages/Settings.jsx (5 safe settings, public ya auto publish ON karne se pehle confirm, public ke saath long auto-approve par check), App.jsx mein #/analytics aur #/settings; purane endpoints /analytics*, /settings/app; backend nahi badla; Gemini key panel abhi sirf Streamlit mein; tests/test_frontend_ops_pages.py
- Baqi (Task 114): Shayari Studio aur Long-form pages

### Step 114e: React frontend: Long-form page
- frontend/src/pages/Long.jsx: nayi long video aur series, long videos ki list, 5 second polling wala progress bar aur 8 stages, Resume/Approve/Reject/Publish (publish par confirm), quality issues, YouTube package (title, chapters, description), thumbnail aur player; App.jsx mein #/long; purane endpoints /long*, /series, /videos/{id}/long*; backend nahi badla; test STAGES ko long_pipeline.STAGES se milata hai; tests/test_frontend_long.py
- Baqi (Task 114): Shayari Studio page

### Step 114f: React frontend: Shayari Studio page
- frontend/src/pages/Shayari.jsx: Naya Video (shayari, zaban, andaaz, rights original/public domain/licensed/permission/translation, Check karein, Video banayen) aur Meri Videos (list, player, thumbnail, Approve, manual checklist ticks); app/api/shayari_routes.py mein naya GET /shayari/videos (sirf shayari_poem.json wali runs; flag band ho to 403), baqi routes nahi badle; App.jsx mein #/shayari, Jaldi aa raha hai list hata di; AI Draft tab, Multi-Topic, Documentary aur News abhi sirf Streamlit mein; tests/test_frontend_shayari.py, test_shayari_videos_route.py

### Step 114: React frontend
- Backend sirf CORS aur GET /shayari/videos; Multi-Topic, Documentary, News aur AI Draft abhi sirf Streamlit mein; Gemini key panel Streamlit mein; YouTube connect ke baad Google Streamlit par wapas bhejta hai (DASHBOARD_URL); 1217 tests
- Total 1217 tests.

### Step 115a: Premium UI: design system aur shell (React)
- frontend/src/styles.css naya design system (light-only: #F7F8FC, #7655E9, #16A6C5, Inter; cards, shadows, hover lift, thumbnail zoom, animated progress bar, skeleton, button press, page transition, prefers-reduced-motion), App.jsx (Lucide icons, collapse hone wali sidebar jo yaad rehti hai, har module ka accent), ui.jsx (CountUp, naye badge rang), pages/Dashboard.jsx (welcome header, health, 5 asli metric cards count-up ke saath, thumbnails wali recent list); lucide-react dependency; page ki logic nahi badli; tests/test_frontend_design.py
- Master upgrade plan (Content Calendar, Production Monitor, Approval Center, Cost Intelligence, Repurposing, Notification Center, Asset Manager, System Health, Documentary/News/Multi-Topic/AI Draft/Gemini key React mein) abhi baqi hai; Phase 1 audit ke liye backend files chahiye

### Step 115b: Premium UI: Approval Center, Production, Cost, System Health (React)
- Naye pages: Approvals.jsx (pending videos, player, thumbnail, SEO, quality, fact-check, originality report, script review, approve/reject; long video par /long/approve; publishing safeguards nahi badle), Production.jsx (chal rahi jobs, long progress, CPU/memory/disk, cancel, resume chain multi/news/long/redo, error diagnostics), Cost.jsx (sirf requests ki ginti aur YouTube units ka andaza; asli bill nahi; spending alert sirf browser mein), Health.jsx (API, database, FFmpeg, ffprobe, Telegram, resources, Gemini status, recent errors, diagnostic report download jis mein key/token/secret nahi); Dashboard mein pending approvals, upcoming publishing, AI usage, channels count
- Backend: sirf naya GET /system/health (app/api/system_routes.py); api.js errors par status; ui.jsx mein Meter; tests/test_system_routes.py, test_frontend_modules.py
- Baqi: Content Calendar, Asset Manager (asset index ka API route chahiye), Notification Center (notification store nahi), Repurposing Studio, Multi-Topic/Documentary/News/AI Draft/Gemini key React mein; public publishing audit

### Step 115c: React dashboard text in English
- Saare React pages (Dashboard, Videos, Create, Shayari, Long-form, Channels, Analytics, Settings, Approvals, Production, Cost, Health), ui.jsx aur App.jsx ke labels, messages, hints aur confirm dialogs English mein (jaise Create video); logic aur endpoints nahi badle; test_frontend_modules.py ke text checks English par; Streamlit dashboard abhi Roman Urdu mein hai

### Step 115d: Premium UI: Content Calendar (React)
- frontend/src/pages/Calendar.jsx: Month aur Week view, drag-and-drop reschedule (sirf approved video, sirf din badalta hai, purana waqt wahi; pehli baar 10:00), guzre din par drop nahi, overdue aur publish_failed indicators, Retry (retry-publish), Remove schedule (confirm), channel filter, AUTO_PUBLISH ON/OFF ka saaf note; purane endpoints /videos, /videos/{id}/schedule, unschedule, retry-publish, /publishing; backend nahi badla; channel-wise publishing schedule nahi (backend mein sirf production schedule hai); tests/test_frontend_calendar.py
- Baqi: Asset Manager (asset index ka API route), Notification Center (notification store), Repurposing Studio, Multi-Topic/Documentary/News/AI Draft/Gemini key React mein; Streamlit text English; public publishing audit

### Step 115e: Premium UI: Asset Manager (React)
- Backend (sirf padhta hai): app/api/asset_routes.py (GET /assets search/filter/usage asset_index se, GET /assets/file preview sirf output, assets/music aur library folder ke andar ki media files, baqi 403/404, GET /assets/duplicates), app/services/asset_dupes.py (size se candidates, SHA-256 se confirm, ek scan mein 300 files tak); main.py mein register
- Frontend: pages/Assets.jsx (search, type/source/license filter, storage usage, image/audio/video preview, license aur attribution jo record mein likha hai, duplicate report, safe cleanup purane /jobs/cleanup se: pehle dry-run, phir confirm, sirf .tmp/.part files aur tmp folders; library asset hatana purane DELETE /library/assets/{id} se); api.js fileUrl ab pehle se maujood ? ke saath & lagata hai
- Duplicates sirf report hote hain, delete nahi (run folders ki clips.json inhe refer karti hai); tests/test_asset_routes.py, test_frontend_assets.py
- Baqi: Notification Center (store chahiye), Repurposing Studio, Multi-Topic/Documentary/News/AI Draft/Gemini key React mein; Streamlit text English; public publishing audit

### Step 115f: Premium UI: Notification Center (React)
- app/services/notifications.py (table notifications CREATE IF NOT EXISTS, dedupe_key se ek event ek dafa, sync_from_videos: failed, publish_failed, needs_review, ready), app/api/notification_routes.py (GET /notifications, /notifications/unread-count, POST /notifications/{id}/read, /read-all, /clear-read), frontend/src/pages/Notifications.jsx (unread filter, mark read, mark all, clear read, 15 second refresh), App.jsx mein #/notifications; notify.py (Telegram) nahi badla; tests/test_notifications.py, test_frontend_notifications.py
- Baqi: Repurposing Studio, Gemini key panel, Multi-Topic/Documentary/News/AI Draft React mein; Streamlit text English; public publishing audit

### Step 115g: Premium UI: Repurposing Studio (React)
- app/services/repurpose.py (Long video se 9:16 Short: crop ya blur-background mode, 15-90 second, evenly spaced suggestions, clips run_dir/repurpose/short_NN.mp4 mein, original video nahi badalti), app/api/repurpose_routes.py (GET/POST /videos/{id}/repurpose, GET /videos/{id}/repurpose/file/{name}), frontend/src/pages/Repurpose.jsx, App.jsx mein #/repurpose; clips videos table mein register nahi hoti (approval/compliance flow nahi), review ke baad khud upload karein; captions nahi lagti; suggestions content ki samajh se nahi; tests/test_repurpose.py, test_frontend_repurpose.py
- Baqi: Gemini key panel, Multi-Topic/Documentary/News/AI Draft React mein; Streamlit text English; public publishing audit

### Step 115h: Premium UI: Gemini key panel (React)
- frontend/src/pages/GeminiKey.jsx: key ki halat (working, quota, invalid, not set), masked key, nayi key save (pehle test hoti hai, invalid ho to purani rehti hai); key sirf password box mein, browser storage mein save nahi hoti aur dobara dikhai nahi jati; backend nahi badla (purane GET/POST /settings/gemini); App.jsx mein #/gemini; admin access chahiye; tests/test_frontend_gemini_key.py
- Baqi: Multi-Topic/Documentary/News/AI Draft React mein; Streamlit text English; public publishing audit

### Step 115i: Premium UI: Multi-Topic Builder (React)
- frontend/src/pages/Multi.jsx: 10/15/20 minute, main topic, language, channel, 1-8 subtopics (add, edit, remove, up/down, AI suggest), topic-wise waqt (equal ya AI split, manual seconds, total hamesha barabar, kam az kam 60s), outline generate, title/hook/summary/key points edit, Approve, approve ke baad hi start, 5 second polling progress, failed topic Retry (/multi/resume); job id browser mein yaad rehti hai; App.jsx mein #/multi (sidebar), Create.jsx ka note update
- Backend: sirf naya POST /multi/edit (app/api/multi_routes.py ke andar; state ki copy par update_plan, edit_outline, edit_outline_topic, approve lagata hai; galat input par 422); /multi/start ka approve ke baghair 409 wala guard nahi badla; pehle approve sirf Streamlit mein Python se hota tha
- tests/test_frontend_multi.py
- Baqi: Documentary aur News React mein, AI Draft tab, live acceptance runs, public publishing audit

### Step 115j: Premium UI: Documentary aur News & Talk Show (React)
- frontend/src/pages/Documentary.jsx: template chunein (history, science, tech, biography), topic, language, 3-20 minute, channel, documentary banayen; 5 second polling progress, Resume, Sources (sirf http/https links clickable, publishers, warnings), purani documentary video id se kholna; job id browser mein yaad rehti hai
- frontend/src/pages/News.jsx: News bulletin ya Talk show, Fictional (tasdeeq checkbox zaroori) ya Factual (apne sources, format: title, URL, text, '---'), script generate, title/ticker/lines edit ('speaker: text'), review checkbox ke baghair start nahi (API par bhi 409), FACTUAL/FICTIONAL label, progress aur Resume
- App.jsx mein #/documentary aur #/news; sidebar ka legacy note ab sirf AI Draft ka zikr karta hai; backend nahi badla (purane /documentary/* aur /news/* routes); asli live run (Gemini + Edge TTS) abhi baqi
- tests/test_frontend_docnews.py
- Baqi: Shayari AI Draft tab (React), live acceptance runs, public publishing audit

### Step 115k: Premium UI: Shayari AI Draft (React)
- app/api/shayari_routes.py: POST /shayari/draft (1 Gemini request), POST /shayari/rhyme, POST/GET /shayari/drafts, GET /shayari/drafts/{name}, POST /shayari/pronounce, /shayari/pronounce/audio (audio base64 JSON mein, token ya file link nahi chahiye), /shayari/pronounce/rule; sab SHAYARI_ENABLED ke peeche (band ho to 403)
- Save par server khud origin=ai_generated aur original_declared=False likhta hai (browser se badla nahi ja sakta); draft ka naam sirf YYYYMMDD_HHMMSS_NN.json, drafts folder se bahar nahi
- frontend/src/pages/Shayari.jsx: AI Draft tab (topic, zaban, sher, radeef/qafiya, jazba, edit, rhyme jaanch, save/open, apni shayari ki jaanch, pronunciation preview, sunna aur rule); 'Use in New Video' text Naya Video mein bhejta hai, rights khud chunne hote hain; legacy dashboard wala note hata diya
- tests/test_shayari_draft_routes.py, tests/test_frontend_shayari_draft.py
- Baqi: live acceptance runs (Documentary, News), Task 54 public publishing

### Step 116: README safai aur backlog
- Koi code nahi badla; 13.3 Backlog table bhari
- Total 1279 tests.

### Step 117: README env scanner fix
- scripts/readme_tool.py: scan_env aur env_example_rows; secret variables ki value hamesha (secret) dikhti hai
- tests/test_readme_env_scan.py; backlog se README env table row hata di
- Total 1279 tests.

### Step 118: Scene edit API aur React panel
- app/api/scene_routes.py: GET /videos/{id}/scenes, POST move/duplicate/delete/swap/settings/replace-clip/render; edit ke baad render chalte waqt 409; render background thread mein, halat scene_rerender.json mein
- Clip replace: file base64 mein (100 MB tak), license aur owner_confirmed zaroori; frontend/src/pages/SceneEdit.jsx, sidebar mein Scene Editor (#/scenes)
- Sirf Short runs (storyboard.json); manual scene duration nahi (voiceover se aati hai); custom music/voice file aur branding re-apply abhi baqi; tests/test_scene_routes.py, test_frontend_scene_edit.py
- Total 1288 tests.

### Step 119: Documentary live acceptance
- scripts/accept_documentary.py: asli documentary run (long pipeline + template style + sources report), checks: 1920x1080, QA 0 error, sources, SEO, chapters; report documentary_acceptance.json; --run se resume
- tests/test_step119_121.py

### Step 120: News aur Talk Show live acceptance
- scripts/accept_news.py: fictional script (1 Gemini request), voice, render, quality, package; label, disclosure, thumbnail jaanch; report news_acceptance.json; purani script ho to dobara request nahi
- tests/test_step119_121.py

### Step 121: Public publishing readiness report
- scripts/public_readiness.py: preflight_public, compliance_check, legal docs, token file aur live acceptance reports ek jagah; output/public_readiness.json; manual audit ki list; kuch badalta nahi (Task 54 ka code wala hissa)
- Total 1293 tests.

### Step 122: Documentary sources check sakht
- accept_documentary.py: has_source_links check (0 sources par FAIL); live run mein 5 min documentary pass, lekin Sources: 0 aaya (grounding quota ka shak); News fictional aur Talk Show live run pass
- Total 1293 tests.

### Step 123: React/Streamlit parity batch 1
- frontend/src/generic.jsx, 6 naye pages, App.jsx routes, tests/test_step123_parity.py; backend nahi badla; pages read-only/generic, rename/duplicate/profile create abhi Streamlit mein
- Total 1299 tests.

### Step 124: Smart Render Queue
- app/services/render_queue.py, app/api/queue_routes.py, frontend/src/pages/Queue.jsx, tests/test_render_queue.py; env QUEUE_CONCURRENCY (default 1), QUEUE_MAX_RETRIES (default 2); chalti render ko pause nahi kar sakte (sirf cancel); queue sirf Short aur Redo chalati hai, Long jobs abhi Long-form page se; purana /generate flow nahi badla
- Total 1315 tests.

### Step 125: Video QA score aur review UI
- app/services/qa_score.py, app/api/qa_routes.py (GET /qa, GET /videos/{id}/qa, POST /videos/{id}/qa/review), frontend/src/pages/QA.jsx, table qa_reviews; audio clipping sirf ?deep=true par (FFmpeg volumedetect); quality.py nahi badla; Long report quality.json jaisi structure maan kar parse hoti hai, na mile to unavailable; review score nahi badalta, sirf unreviewed errors ginti
- Total 1326 tests.

### Step 126: Script and Storyboard Intelligence
- app/services/story_intel.py, app/api/story_intel_routes.py (GET /videos/{id}/storyboard/analysis, POST /videos/{id}/storyboard/annotate), frontend/src/pages/Storyboard.jsx, tests/test_story_intel.py; annotation storyboard_intel.json mein (1 Gemini request, storyboard.json nahi badalta); edit purane /videos/{id}/redo se; sirf Short runs (storyboard.json); Long aur Shayari ke liye abhi nahi
- Total 1336 tests.

### Step 127: Voice and Audio Intelligence Lab
- app/services/audio_lab.py, app/api/audio_lab_routes.py (POST /videos/{id}/audio-lab/run, GET /videos/{id}/audio-lab, POST /audio-lab/validate-upload), frontend/src/pages/AudioLab.jsx, tests/test_audio_lab.py; sirf FFmpeg, koi Gemini nahi; result audio_lab.json; music balance sirf source files ka farq (final ducking nahi); consistency loudness ki hai, asal awaaz ki pehchan nahi; upload 25 MB tak aur store nahi hota; voice presets purane /library/profiles par; Sindhi ke liye Edge TTS awaaz nahi, sirf apni recording ki validation
- Total 1350 tests.

### Step 128: Backup and Recovery Center
- app/services/backup_center.py, app/api/backup_routes.py (GET /backups, POST /backups/database, /config, /restore, /recover), frontend/src/pages/Backups.jsx, tests/test_backup_center.py; env BACKUP_KEEP (default 7); backups data/backups mein; .env, tokens, client_secret.json, *.key/*.pem kabhi shamil nahi (test se verify); restore ke baad API server restart karein; restore job chalte waqt block; sirf admin; maintenance.py nahi badla
- Total 1361 tests.

### Step 129: Trend Research and Thumbnail Intelligence
- app/services/topic_intel.py, app/services/thumb_check.py, app/api/intel_routes.py (POST /research/run, GET /research, POST /research/titles, GET /videos/{id}/thumbnail/check, GET /videos/{id}/thumbnail/ab), frontend/src/pages/Research.jsx, table research_items; research run 1 Gemini request; score heuristic hai, views forecast nahi; trends sirf public YouTube trending chart (scraping nahi), na mile to bina trends ke; thumbnail check Pillow se, OCR nahi; A/B purane thumb_ab se, naya A/B nahi
- Total 1369 tests.

### Step 130: Content Performance Intelligence
- app/services/perf_intel.py, app/api/perf_routes.py (GET /performance, GET /performance/compare), frontend/src/pages/Performance.jsx, tests/test_perf_intel.py; jin videos ke stats nahi aaye unhe 0 nahi maana jata; retention, CTR aur subscriber growth unavailable (YouTube Analytics API ka alag scope, abhi connect nahi); AI insights purane POST /analytics/insights se (1 Gemini request)
- Total 1382 tests.

### Step 131: Dashboard live activity and KPIs
- frontend/src/pages/DashboardExtras.jsx, Dashboard.jsx me ek component add (purane cards nahi badle), tests/test_frontend_dashboard_extras.py; backend nahi badla (purane /queue, /qa, /backups); queue busy ho to 8 second refresh; /backups admin-only hai, 403 par card unavailable; /qa har baar 50 videos tak ki reports padhta hai
- Total 1384 tests.

### Step 132: Queue Long/Multi jobs, queue failure notifications, cost breakdown
- app/api/queue_routes.py (make_handler rewrite, multi approved state zaroori), app/services/queue_notify.py, app/services/cost_breakdown.py, app/api/cost_routes.py (GET /cost/breakdown), frontend CostBreakdown.jsx, Queue.jsx me Long option; cost sirf ESTIMATE (Short ~3, Long ~14 Gemini requests, upload 1600 units), asli paisa nahi, Veo track nahi; Multi-Topic queue sirf API se (React me Multi page se banta hai); purane Short retry par naya video banta hai, purani failed row rehti hai; Long retry usi video se resume
- Total 1390 tests.

### Step 133: Sources and Licenses view
- frontend/src/pages/Sources.jsx, tests/test_frontend_sources.py; backend nahi badla (purane /videos/{id}/documentary aur /assets); sirf http/https links clickable; non-documentary videos par 404 chup-chap; license sirf wahi jo record me likha hai
- Total 1391 tests.

### Step 134: UTF-8 console fix, delete buttons, Content Hub, aqua border
- main.py me stdout/stderr UTF-8, frontend DeleteButton.jsx (purana DELETE /videos/{id}, confirm, force option), ContentHub.jsx, styles.css .view border; Videos aur Approvals pages me delete abhi baqi
- Total 1396 tests.

### Step 135: Delete buttons on Videos and Approvals
- frontend DeleteButton.jsx ka reuse; purana DELETE /videos/{id}; published video YouTube par rehti hai; backend nahi badla
- Total 1401 tests.

### Step 136: Create Studio
- app/services/create_studio.py, app/api/create_routes.py (POST /create/image, /create/content, /create/thumbnail, GET /create/file/{name}), frontend CreateStudio.jsx, tests/test_step135_136.py; files output/create me; image 1 Gemini image request, content 1 request, thumbnail free; thumbnail video par khud apply nahi hota; Urdu text libass se, fail ho to simple fallback; image requests ka din ka usage counter abhi update nahi hota
- Total 1401 tests.

### Step 137: ChatGPT-style Chat Assistant
- frontend/src/pages/Chat.jsx rewrite, tests/test_step137_chat.py; backend nahi badla (purane /chat, /create/content, /create/image); options prompt-level style note hain; chat history sirf browser me; streaming jawab nahi (poora jawab ek saath aata hai)
- Total 1404 tests.

### Step 138: MCP server for video control
- publish needs confirm=True; YouTube OAuth still required
- Total 1404 tests.

### Step 139: Publish button on Videos page
- needs connected channel; uses /approve, /publish, /retry-publish
- Total 1404 tests.

### Step 140: English API and publish messages
- tests re-run after message changes
- Total 1412 tests.

### Step 141: English API error messages
- services PublishError messages still pending
- Total 1412 tests.

### Step 142: English publisher messages
- api messages re-applied after accidental restore
- Total 1412 tests.

### Step 143: GitHub push
- node_modules and secrets excluded; history reset to single commit
- Total 1412 tests.

### Step 144: README English cleanup
- auto-generated tables and steps log pending
- Total 1412 tests.

<!-- STEPS-LOG-END -->

## Shayari Studio (Urdu, English; Sindhi only with your own recording)

Poetry to a 9:16 Short: emotion analysis, voice, original music, a separate visual for each couplet, couplet-by-couplet captions, SEO, thumbnail, quality check and similarity check. Everything is behind `SHAYARI_ENABLED=true` (.env). When the flag is off, all `/shayari` routes return 403 and the sidebar page explains what to do.

**Ways to run**
- Dashboard: Shayari Studio in the sidebar (tabs: New Video, My Videos, Checklist, Help).
- Terminal: `python -m scripts.try_shayari poem.txt --original --language English`
- Acceptance: `python -m scripts.accept_shayari samples\poem_urdu.txt --language Urdu --original` (`--resume <run folder>`, `--stop-after voice`, `--recording file.mp3 --i-own-recording`)
- Web check: `python -m scripts.check_shayari_grounded <run folder>` (1 Gemini request)
- Sindhi voice check: `python -m scripts.check_sindhi_voice`

**Rights (required)**: original (your own, with confirmation), public domain (the poet has died, with a source), licensed, or written permission. No step runs without rights. This is not legal advice, only a reminder.

**Before publishing**: `shayari_checklist.py` checks rights, similarity (text, thumbnail, clips, music seed/chords, audio fingerprint), ledger, originality and the Gemini grounded web check, and asks for 6 manual ticks. `compliance.check_compliance` runs it for Shayari runs. The provenance of every run is in `shayari_ledger.json`.

**Known limits**
- The Edge TTS license is recorded as UNVERIFIED. Check Microsoft's terms or official Azure Speech before monetization.
- Edge TTS has no Sindhi voice (0 of 318). Sindhi needs your own recording. In recording mode the timing is estimated.
- Gemini TTS code exists for Sindhi (Task 97) but is not live-verified; Gemini TTS quota and long audio can be a problem.
- Tarannum-style recitation is available (Task 98); it is not real singing, the delivery is spoken or tarannum.
- The Gemini grounded check needs Search grounding quota. It returned 429 on the free key, so it is not live-verified. If it fails, the checklist shows only a warning.
- The similarity check is not against famous songs, only against your own library, and it does not guarantee monetization.
- Sindhi emotion analysis can be less reliable; read and verify it yourself.

## 15. Known limits

- Videos are currently uploaded only as private (before the audit), so analytics numbers are low.
- AI sometimes writes wrong facts. Fact-check reduces them but does not remove them. Review before you approve.
- Gemini and Pixabay have free limits. Limits apply per project, and the daily Gemini limit resets at midnight Pacific time.
- Under Pixabay's terms, search results must not be cached for more than 24 hours.
- Put your own royalty-free tracks in the music folder (`assets/music`), after checking the license.
- If file extensions are hidden in Windows, a downloaded JSON may be named `.json.json`.
- Edge TTS (especially Urdu) sometimes returns "No audio was received". In Shorts, tts.py tries 6 times; in Long, one failed scene can fail the whole video. Do not delete a failed video; use Resume (Task 82).

## 16. How to update this README

This is the only README. After every step:
- `python -m scripts.readme_tool complete <number> --title "..." --summary "..." --detail "..."` moves a task from "Remaining" to "Completed", adds a steps-log entry and updates the counts automatically.
- `python -m scripts.readme_tool sync` regenerates API routes, dashboard pages, scripts, `.env` variables and folder structure from the code.
- `python -m scripts.readme_tool status` shows progress and remaining tasks.

<!-- ROADMAP-START -->
## 17. Roadmap: AI Creator Studio expansion (Steps 123+)

Rules: do not break existing work, no duplicate modules, tests and README after every step. New React pages work after an API restart.

### 17.1 Completed

| Step | Kaam | Note |
|---|---|---|
| 123 | React/Streamlit parity batch 1 | Chat, My Projects, Variations, Thumbnail Studio, Voice Library, Usage (React); pages generic/read-only, rename/duplicate abhi Streamlit mein |
| 124 | Smart Render Queue | SQLite queue, pause/resume (sirf queued jobs), cancel, auto-retry, logs, resource gating; QUEUE_CONCURRENCY (default 1), QUEUE_MAX_RETRIES (default 2); sirf Short aur Redo |
| 125 | Video QA score aur review | quality reports par 0-100 score, aspect ratio, duplicate scenes, review accept/needs_fix; publish ko block nahi karta |
| 126 | Script and Storyboard Intelligence | local jaanch (khali, numbering, duplicate, pace) + optional Gemini notes (1 request); sirf Short runs |
| 127 | Voice and Audio Lab | FFmpeg se audio validation, music balance (source files), caption sync, loudness consistency, upload validation, voice presets |
| 128 | Backup and Recovery Center | DB aur config backup, history, restore (pehle safety backup), retention BACKUP_KEEP, interrupted jobs recovery; secrets kabhi shamil nahi |
| 129 | Trend Research and Thumbnail Intelligence | topic score, research history, title suggestions, thumbnail readability (Pillow, OCR nahi) |
| 130 | Content Performance Intelligence | overview, best topics, comparison, AI insights; retention/CTR unavailable (alag YouTube Analytics scope) |
| 131 | Dashboard live activity aur KPIs | render queue summary, running jobs, unreviewed QA errors, last database backup; har card alag se unavailable ho sakta hai |
| 124b | Queue me Long aur Multi-Topic | Render Queue ab Short, Long, Multi-Topic, Redo chalati hai (JOB_LOCK ke saath); fail par video failed mark, retry usi video se resume |
| 132 | Queue failure notifications aur cost breakdown | queue failures Notification Center me; Cost page par per-channel/per-video ESTIMATE (asli paisa nahi) |
| 133 | Sources and Licenses view | documentary sources (links, publishers, grounded flag) aur unknown-license assets; sirf http/https links clickable |
| 134 | UTF-8 console fix, delete in Thumbnails, Content Hub, aqua border | Windows charmap error fix; har page par aqua border |
| 135 | Delete buttons | Videos aur Approvals pages me delete (confirm, force option) |
| 136 | Create Studio | image, content, thumbnail ek page par; thumbnail video par khud apply nahi hota |
| 137 | ChatGPT-style Chat Assistant | multiple chats (browser me), modes Chat/Write content/Create image, tone/length/language options, Copy aur Regenerate; streaming nahi |

### 17.2 Remaining

| Step | Kaam | Details |
|---|---|---|
| 125b | QA publish gate (optional) | unreviewed errors par publish rokna, compliance.py ke saath |
| 54 | Public publishing | YouTube compliance audit, LONG_AUTO_APPROVE=false, preflight saaf, phir DEFAULT_PRIVACY=public |

### 17.3 Known limitations (naye steps)

- A running render cannot be paused, only cancelled.
- Audio balance is only the difference between source files; ducking in the final mix is not measured.
- The thumbnail check does not use OCR; it does not check where the text is placed.
- The topic score is a heuristic, not a views prediction.
- Edge TTS has no Sindhi voice; only validation of your own recording.
- The API server must be restarted after a restore.
<!-- ROADMAP-END -->

- Topic score heuristic hai, views ki prediction nahi.
- Sindhi ke liye Edge TTS awaaz nahi; sirf apni recording ki validation.
- Restore ke baad API server restart zaroori hai.
<!-- ROADMAP-END -->
