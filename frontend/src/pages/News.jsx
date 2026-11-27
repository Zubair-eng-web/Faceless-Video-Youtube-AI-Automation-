import { useEffect, useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox } from "../ui.jsx";

export const FORMATS = [{ key: "news", label: "News bulletin" }, { key: "talk_show", label: "Talk show" }];
export const MODES = [
  { key: "fictional", label: "Fictional (everything is made up)" },
  { key: "factual", label: "Factual (from your own sources)" },
];
const LANGS = ["English", "Urdu", "Hindi"];
const DONE = ["ready", "needs_review", "approved", "scheduled", "published", "failed", "rejected", "publish_failed"];
const JOB_KEY = "newsJob";

export function linesToText(lines) {
  return (lines || []).map((l) => l.speaker + ": " + l.text).join("\n");
}

export function parseLines(text, ids) {
  const out = [];
  String(text || "").split(/\r?\n/).forEach((raw, i) => {
    if (!raw.trim()) return;
    const k = raw.indexOf(":");
    const sid = k < 0 ? "" : raw.slice(0, k).trim();
    const body = k < 0 ? "" : raw.slice(k + 1).trim();
    if (k < 0 || !body) throw new Error("Line " + (i + 1) + ": format must be 'speaker: text'");
    if (!ids.includes(sid)) throw new Error("Line " + (i + 1) + ": unknown speaker '" + sid + "'");
    out.push({ speaker: sid, text: body.replace(/\s+/g, " "), source_ids: [], is_claim: false });
  });
  return out;
}

export function mergeLines(old, text, ids) {
  const next = parseLines(text, ids);
  return next.map((d, i) => {
    if (i < old.length && old[i].speaker === d.speaker) {
      return { ...d, source_ids: [...(old[i].source_ids || [])], is_claim: !!old[i].is_claim };
    }
    return d;
  });
}

export function parseSources(text) {
  const out = [];
  let block = [];
  const lines = String(text || "").split(/\r?\n/).concat(["---"]);
  for (const raw of lines) {
    if (raw.trim() === "---") {
      const ls = block.filter((l) => l.trim());
      block = [];
      if (!ls.length) continue;
      const title = ls[0].trim();
      let rest = ls.slice(1);
      let url = "";
      if (rest.length && rest[0].trim().startsWith("http")) { url = rest[0].trim(); rest = rest.slice(1); }
      out.push({ title, url, text: rest.join(" ").replace(/\s+/g, " ").trim() });
    } else {
      block.push(raw);
    }
  }
  return out;
}

export function fmtSeconds(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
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
        const x = await apiGet("/videos/" + id + "/news");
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
      await apiPost("/videos/" + id + "/news/resume", {});
      setMsg({ ok: true, text: "Queued again" });
      setTick((t) => t + 1);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  const status = d ? d.status : "queued";
  const pr = (d && d.progress) || {};
  const pct = Math.min(Math.max(Number(pr.pct) || 0, 0), 100);
  const mode = d && d.script ? d.script.mode : null;
  return (
    <section className="panel stack">
      <div className="row"><h2 className="grow">News / Talk Show video #{id}{d && d.script ? " - " + d.script.title : ""}</h2><Badge status={status} /></div>
      <div className="bar"><div style={{ width: pct + "%" }} /></div>
      <div className="muted">{pct}% | stage: {pr.stage || "-"} {pr.message ? "| " + pr.message : ""}</div>
      {mode && <div className="muted">Label: {String(mode).toUpperCase()}</div>}
      {err && <div className="err-text">{err}</div>}
      {d && d.error && <div className="error-box">{d.error}</div>}
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="row">
        <button className="btn" disabled={!["failed", "needs_review"].includes(status)} onClick={resume}>Resume / retry</button>
        <button className="btn" onClick={() => setTick((t) => t + 1)}>Refresh</button>
        {["ready", "needs_review"].includes(status) && <a className="btn primary" href="#/videos">Open Videos page</a>}
        <button className="btn" onClick={onReset}>New video</button>
      </div>
      {["ready", "needs_review"].includes(status) && (
        <div className="muted">Video is ready. Review it on the Videos page, then approve and publish. Factual videos always need review.</div>
      )}
    </section>
  );
}

export default function News() {
  const channels = useApi("/channels");
  const [topic, setTopic] = useState("");
  const [format, setFormat] = useState("news");
  const [mode, setMode] = useState("fictional");
  const [language, setLanguage] = useState("English");
  const [minutes, setMinutes] = useState(3);
  const [speakers, setSpeakers] = useState(2);
  const [srcText, setSrcText] = useState("");
  const [ack, setAck] = useState(false);
  const [channelId, setChannelId] = useState("");
  const [data, setData] = useState(null);
  const [title, setTitle] = useState("");
  const [ticker, setTicker] = useState("");
  const [lineText, setLineText] = useState("");
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [job, setJob] = useState(savedJob());

  async function run(name, fn) {
    setBusy(name);
    setError("");
    try { await fn(); } catch (e) { setError(e.message); }
    setBusy("");
  }

  const factual = mode === "factual";
  const sources = factual ? parseSources(srcText) : [];
  const ready = topic.trim().length > 0 && (factual ? sources.length > 0 : ack);

  const makeScript = () => run("script", async () => {
    const r = await apiPost("/news/script", {
      topic: topic.trim(), format, mode, language, minutes: Number(minutes), speakers: Number(speakers),
      sources, fictional_ack: ack,
    });
    setData(r);
    setTitle(r.script.title);
    setTicker((r.script.ticker || []).join("\n"));
    setLineText(linesToText(r.script.lines));
    setApproved(false);
  });

  const start = () => run("start", async () => {
    const script = data.script;
    const ids = script.speakers.map((s) => s.id);
    const payload = {
      ...script,
      title,
      ticker: ticker.split(/\r?\n/).map((t) => t.trim()).filter(Boolean),
      lines: mergeLines(script.lines, lineText, ids),
    };
    const r = await apiPost("/news/start", {
      script: payload, channel_id: channelId === "" ? null : Number(channelId), approved: true,
    });
    saveJob(r.id);
    setJob(r.id);
  });

  function resetJob() { saveJob(null); setJob(null); setData(null); setApproved(false); }

  if (job) return <JobView id={job} onReset={resetJob} />;
  if (channels.error) return <ErrorBox message={channels.error} hint="Is the API server running? (port 8001)" />;

  const list = channels.data || [];
  let lineError = null;
  if (data) {
    try { parseLines(lineText, data.script.speakers.map((s) => s.id)); } catch (e) { lineError = e.message; }
  }
  return (
    <div className="stack">
      <section className="panel stack">
        <h2>1. Script settings</h2>
        <input className="wide" placeholder="e.g. A fictional city runs out of coffee" value={topic}
               onChange={(e) => { setTopic(e.target.value); setData(null); }} />
        <div className="form">
          <label className="field">Format
            <select value={format} onChange={(e) => setFormat(e.target.value)}>
              {FORMATS.map((f) => <option key={f.key} value={f.key}>{f.label}</option>)}</select></label>
          <label className="field">Mode
            <select value={mode} onChange={(e) => { setMode(e.target.value); setData(null); }}>
              {MODES.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}</select></label>
          <label className="field">Language
            <select value={language} onChange={(e) => setLanguage(e.target.value)}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field">Minutes ({minutes})
            <input type="range" min="1" max="10" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></label>
          <label className="field">Speakers ({speakers})
            <input type="range" min="1" max="5" value={speakers} onChange={(e) => setSpeakers(e.target.value)} /></label>
          <label className="field">Channel
            <select value={channelId} onChange={(e) => setChannelId(e.target.value)}>
              <option value="">(no channel)</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        </div>
        {factual ? (
          <div className="stack">
            <div className="muted">Each source: first line title, second line URL (optional), then text. Separate sources with a line containing ---. The AI uses only this text.</div>
            <textarea className="wide" rows={8} value={srcText} onChange={(e) => setSrcText(e.target.value)} />
            <div className="muted">{sources.length} source(s) found</div>
          </div>
        ) : (
          <label className="row">
            <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} />
            <span>I confirm that all people, organisations and events are made up. No real person is imitated.</span>
          </label>
        )}
        <div className="row">
          <button className="btn primary" disabled={!ready || busy !== ""} onClick={makeScript}>
            {busy === "script" ? "Writing script..." : data ? "Regenerate script" : "Generate script"}</button>
        </div>
      </section>

      {data && (
        <section className="panel stack">
          <h2>2. Script review and approval</h2>
          <div className="muted">About {fmtSeconds(data.seconds)} long. Speakers: {data.script.speakers.map((s) => s.id + " = " + s.name + " (" + s.voice + ")").join(", ")}</div>
          {data.errors && data.errors.length > 0 && <div className="err-text">{data.errors.join("; ")}</div>}
          <label className="field">Title
            <input className="wide" value={title} onChange={(e) => { setTitle(e.target.value); setApproved(false); }} /></label>
          <label className="field">Ticker (one headline per line)
            <textarea className="wide" rows={4} value={ticker} onChange={(e) => { setTicker(e.target.value); setApproved(false); }} /></label>
          <label className="field">Lines (format: speaker: text)
            <textarea className="wide" rows={14} value={lineText} onChange={(e) => { setLineText(e.target.value); setApproved(false); }} /></label>
          {lineError && <div className="err-text">{lineError}</div>}
          <label className="row">
            <input type="checkbox" checked={approved} onChange={(e) => setApproved(e.target.checked)} />
            <span>I reviewed the script. Create the video.</span>
          </label>
          <div className="row">
            <button className="btn primary" disabled={!approved || lineError !== null || busy !== ""} onClick={start}>
              {busy === "start" ? "Starting..." : "Create video"}</button>
          </div>
        </section>
      )}
      {error && <ErrorBox message={error} />}
    </div>
  );
}