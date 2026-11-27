import { useEffect, useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox } from "../ui.jsx";

const LANGS = ["English", "Urdu", "Hindi", "Arabic", "Spanish", "French"];
const FALLBACK = [
  { key: "history", label: "History", description: "" },
  { key: "science", label: "Science", description: "" },
  { key: "tech", label: "Technology", description: "" },
  { key: "biography", label: "Biography", description: "" },
];
const DONE = ["ready", "needs_review", "approved", "scheduled", "published", "failed", "rejected", "publish_failed"];
const JOB_KEY = "docJob";

export function canStart(topic) {
  return String(topic || "").trim().length >= 3;
}

export function linkText(x) {
  if (typeof x === "string") return x;
  return (x && (x.url || x.title)) || JSON.stringify(x);
}

export function safeHref(x) {
  const t = linkText(x);
  return /^https?:\/\//i.test(t) ? t : null;
}

function savedJob() {
  try { const v = window.localStorage.getItem(JOB_KEY); return v ? Number(v) : null; } catch (e) { return null; }
}

function saveJob(id) {
  try {
    if (id === null) window.localStorage.removeItem(JOB_KEY); else window.localStorage.setItem(JOB_KEY, String(id));
  } catch (e) { /* storage band ho sakti hai */ }
}

function JobView({ id, onReset }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    let timer;
    const poll = async () => {
      try {
        const x = await apiGet("/videos/" + id + "/documentary");
        if (!live) return;
        setD(x);
        setErr("");
        if (!DONE.includes(x.status)) timer = setTimeout(poll, 5000);
      } catch (e) {
        if (live) { setErr(e.message); timer = setTimeout(poll, 8000); }
      }
    };
    poll();
    return () => { live = false; clearTimeout(timer); };
  }, [id, tick]);

  async function resume() {
    try {
      await apiPost("/videos/" + id + "/documentary/resume", {});
      setMsg({ ok: true, text: "Queued again" });
      setTick((t) => t + 1);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  const status = d ? d.status : "queued";
  const pr = (d && d.progress) || {};
  const pct = Math.min(Math.max(Number(pr.pct) || 0, 0), 100);
  const src = d && d.sources;
  return (
    <section className="panel stack">
      <div className="row"><h2 className="grow">Documentary #{id}{d && d.template ? " (" + d.template + ")" : ""}</h2><Badge status={status} /></div>
      <div className="bar"><div style={{ width: pct + "%" }} /></div>
      <div className="muted">{pct}% | stage: {pr.stage || "-"} {pr.message ? "| " + pr.message : ""}</div>
      {err && <div className="err-text">{err}</div>}
      {d && d.error && <div className="error-box">{d.error}</div>}
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="row">
        <button className="btn" disabled={!["failed", "needs_review"].includes(status)} onClick={resume}>Resume / retry</button>
        <button className="btn" onClick={() => setTick((t) => t + 1)}>Refresh</button>
        {["ready", "needs_review"].includes(status) && <a className="btn primary" href="#/videos">Open Videos page</a>}
        <button className="btn" onClick={onReset}>New documentary</button>
      </div>
      {["ready", "needs_review"].includes(status) && (
        <div className="muted">Video is ready. Review it on the Videos page, check the sources below, then approve and publish.</div>
      )}
      {src && (
        <div className="stack">
          <h2>Sources</h2>
          {!src.available && <div className="muted">No research file for this video yet.</div>}
          <ul className="list">
            {(src.links || []).map((x, i) => {
              const href = safeHref(x);
              return <li key={i}>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{linkText(x)}</a> : linkText(x)}</li>;
            })}
          </ul>
          {src.publishers && src.publishers.length > 0 && <div className="muted">Publishers: {src.publishers.join(", ")}</div>}
          {(src.warnings || []).map((w, i) => <div key={i} className="err-text">{w}</div>)}
        </div>
      )}
    </section>
  );
}

export default function Documentary() {
  const channels = useApi("/channels");
  const templates = useApi("/documentary/templates");
  const [tpl, setTpl] = useState("science");
  const [topic, setTopic] = useState("");
  const [language, setLanguage] = useState("English");
  const [minutes, setMinutes] = useState(8);
  const [channelId, setChannelId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [job, setJob] = useState(savedJob());
  const [openId, setOpenId] = useState("");

  async function submit() {
    setBusy(true);
    setError("");
    try {
      const r = await apiPost("/documentary/generate", {
        topic: topic.trim(), template: tpl, language, minutes: Number(minutes),
        channel_id: channelId === "" ? null : Number(channelId),
      });
      saveJob(r.id);
      setJob(r.id);
    } catch (e) { setError(e.message); }
    setBusy(false);
  }

  function reset() { saveJob(null); setJob(null); setTopic(""); }
  function openExisting() {
    const n = Number(openId);
    if (n > 0) { saveJob(n); setJob(n); }
  }

  if (job) return <JobView id={job} onReset={reset} />;
  if (channels.error) return <ErrorBox message={channels.error} hint="Is the API server running? (port 8001)" />;

  const list = channels.data || [];
  const tplList = Array.isArray(templates.data) && templates.data.length ? templates.data : FALLBACK;
  const current = tplList.find((t) => t.key === tpl);
  return (
    <div className="stack">
      <section className="panel stack">
        <h2>1. Template</h2>
        <div className="seg">
          {tplList.map((t) => (
            <button key={t.key} className={"btn" + (tpl === t.key ? " primary" : "")} onClick={() => setTpl(t.key)}>{t.label}</button>
          ))}
        </div>
        {current && current.description && <div className="muted">{current.description}</div>}
        <div className="muted">Uses the long-form pipeline with fact-check. Review the video and its sources yourself before approving.</div>
      </section>

      <section className="panel stack">
        <h2>2. Topic</h2>
        <input className="wide" placeholder="e.g. The fall of the Roman Empire" value={topic} onChange={(e) => setTopic(e.target.value)} />
      </section>

      <section className="panel stack">
        <h2>3. Language, length and channel</h2>
        <div className="form">
          <label className="field">Language
            <select value={language} onChange={(e) => setLanguage(e.target.value)}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field">Minutes ({minutes})
            <input type="range" min="3" max="20" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></label>
          <label className="field">Channel
            <select value={channelId} onChange={(e) => setChannelId(e.target.value)}>
              <option value="">(no channel)</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        </div>
        <div className="muted">Takes about {Math.round(minutes * 1.5)}-{Math.round(minutes * 2.5)} minutes.</div>
      </section>

      <div className="row">
        <button className="btn primary" disabled={busy || !canStart(topic)} onClick={submit}>{busy ? "Sending..." : "Create documentary"}</button>
        {topic && !canStart(topic) && <span className="muted">Topic needs at least 3 characters</span>}
      </div>
      {error && <ErrorBox message={error} />}

      <details className="panel">
        <summary>Open an existing documentary by video id</summary>
        <div className="row" style={{ marginTop: 12 }}>
          <input type="number" min="1" placeholder="Video id" value={openId} onChange={(e) => setOpenId(e.target.value)} />
          <button className="btn" disabled={!(Number(openId) > 0)} onClick={openExisting}>Open</button>
        </div>
      </details>
    </div>
  );
}