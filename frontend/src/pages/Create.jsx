import { useEffect, useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox } from "../ui.jsx";
import { musicRequestOptions, readMusicPreferences } from "../musicPrefs.js";

const LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"];
const SHORT_SECONDS = [30, 45, 60, 90];
const LONG_MINUTES = [3, 5, 8, 10, 12, 15, 18, 20];
const DONE = ["ready", "needs_review", "approved", "scheduled", "published", "failed", "rejected", "publish_failed"];

export function validate(kind, topic, niche, hasChannel) {
  const t = (topic || "").trim();
  const n = (niche || "").trim();
  if (kind === "long" && t.length < 3) return "Enter a topic for a long video (at least 3 characters)";
  if (kind === "short" && !t && !n && !hasChannel) return "Enter a topic or a niche, or choose a channel that has a niche";
  return null;
}

export function buildRequest(kind, f) {
  const channel_id = f.channelId === "" ? null : Number(f.channelId);
  if (kind === "long") {
    return ["/long/generate", { topic: f.topic.trim(), language: f.language, minutes: Number(f.minutes), channel_id, series_id: null }];
  }
  const body = { seconds: Number(f.seconds), language: f.language };
  if (f.topic.trim()) body.topic = f.topic.trim();
  if (f.niche.trim()) body.niche = f.niche.trim();
  if (channel_id !== null) body.channel_id = channel_id;
  return ["/generate", body];
}

function JobTracker({ id, onReset }) {
  const [video, setVideo] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    let live = true;
    let timer;
    const poll = async () => {
      try {
        const d = await apiGet("/videos/" + id);
        if (!live) return;
        setVideo(d);
        setErr("");
        if (DONE.includes(d.status)) return;
      } catch (e) {
        if (live) setErr(e.message);
      }
      if (live) timer = setTimeout(poll, 4000);
    };
    poll();
    return () => { live = false; clearTimeout(timer); };
  }, [id]);
  const status = video ? video.status : "queued";
  const finished = DONE.includes(status);
  return (
    <section className="panel stack">
      <h2>Video #{id}</h2>
      <div className="row"><Badge status={status} />
        {!finished && <span className="muted">In progress, checking every 4 seconds...</span>}</div>
      {err && <div className="err-text">{err}</div>}
      {video && video.error && <div className="error-box">{video.error}</div>}
      {finished && status !== "failed" && (
        <div className="row"><span className="muted">Ready. Review it on the Videos page, then approve.</span>
          <a className="btn primary" href="#/videos">Videos page</a></div>
      )}
      <div className="row"><button className="btn" onClick={onReset}>Create another video</button></div>
    </section>
  );
}

export default function Create() {
  const channels = useApi("/channels");
  const [kind, setKind] = useState("short");
  const [f, setF] = useState({ topic: "", niche: "", language: "English", seconds: 60, minutes: 10, channelId: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [job, setJob] = useState(null);
  const musicPreferences = readMusicPreferences();
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));

  if (job) return <JobTracker id={job} onReset={() => { setJob(null); setError(""); }} />;
  if (channels.error) return <ErrorBox message={channels.error} hint="Is the API server running? (port 8001)" />;

  const list = channels.data || [];
  const problem = validate(kind, f.topic, f.niche, f.channelId !== "");
  const showNiche = kind === "short" && !f.topic.trim() && f.channelId === "";

  async function submit() {
    setBusy(true);
    setError("");
    try {
      const [path, body] = buildRequest(kind, f);
      const r = await apiPost(path, { ...body, ...musicRequestOptions() });
      setJob(r.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <section className="panel stack">
        <h2>1. Format</h2>
        <div className="seg">
          <button className={"btn" + (kind === "short" ? " primary" : "")} onClick={() => setKind("short")}>Short (9:16)</button>
          <button className={"btn" + (kind === "long" ? " primary" : "")} onClick={() => setKind("long")}>Long (16:9)</button>
        </div>
        <div className="muted">
          {kind === "short" ? "Vertical, for YouTube Shorts. You can leave the topic empty and AI will pick one from the niche."
            : "Horizontal 1920x1080 with chapters. For a first try, use 5-8 minutes."}
          {" "}Multi-Topic, Documentary and News have their own pages.
        </div>
      </section>

      <section className="panel stack">
        <h2>2. Topic</h2>
        <input className="wide" placeholder="e.g. Why does the Moon have no atmosphere?" value={f.topic} onChange={set("topic")} />
        {showNiche && <input className="wide" placeholder="Niche (when topic is empty and no channel is chosen)" value={f.niche} onChange={set("niche")} />}
      </section>

      <section className="panel stack">
        <h2>3. Duration, language and channel</h2>
        <div className="form">
          <label className="field">Duration
            {kind === "short" ? (
              <select value={f.seconds} onChange={set("seconds")}>
                {SHORT_SECONDS.map((s) => <option key={s} value={s}>{s < 60 ? s + " second" : s / 60 + " minute"}</option>)}
              </select>
            ) : (
              <select value={f.minutes} onChange={set("minutes")}>
                {LONG_MINUTES.map((m) => <option key={m} value={m}>{m} minute</option>)}
              </select>
            )}
          </label>
          <label className="field">Language
            <select value={f.language} onChange={set("language")}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select>
          </label>
          <label className="field">Channel
            <select value={f.channelId} onChange={set("channelId")}>
              <option value="">(no channel)</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        </div>
        <div className="muted">{kind === "short" ? "Takes about 2-4 minutes."
          : "Takes about " + Math.round(f.minutes * 1.5) + "-" + Math.round(f.minutes * 2.5) + " minutes."}</div>
      </section>

      <section className="panel stack">
        <div className="row">
          <div className="grow">
            <h2>4. Background music</h2>
            <div className="muted">
              {musicPreferences.mode === "manual"
                ? "Manual track: " + (musicPreferences.trackTitle || musicPreferences.trackId || "choose one in the library")
                : "Automatic mood matching from the topic and narration"}
              {" · "}{musicPreferences.volume === null ? "balanced default volume" : Math.round(musicPreferences.volume * 100) + "%"}
              {" · "}{musicPreferences.duck ? "voice ducking on" : "voice ducking off"}
            </div>
          </div>
          <a className="btn" href="#/music">Open Music Library</a>
        </div>
      </section>

      <div className="row">
        <button className="btn primary" disabled={busy || problem !== null} onClick={submit}>{busy ? "Sending..." : "Create video"}</button>
        {problem && (f.topic || f.niche) && <span className="muted">{problem}</span>}
      </div>
      {error && <ErrorBox message={error} />}
    </div>
  );
}