import { useEffect, useState } from "react";
import { apiGet, apiSend, fileUrl, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import { musicRequestOptions, readMusicPreferences } from "../musicPrefs.js";

const LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"];
export const STAGES = ["script", "validate", "factcheck", "narration", "clips", "render", "quality", "package"];
const ACTIVE = ["queued", "generating"];
const SHOW_VIDEO = ["ready", "needs_review", "approved", "published"];

export function stageState(stage, name) {
  const cur = STAGES.indexOf(stage);
  const i = STAGES.indexOf(name);
  if (cur < 0) return "todo";
  return i < cur ? "done" : i === cur ? "now" : "todo";
}

export function actions(status) {
  return {
    resume: ["failed", "needs_review", "ready"].includes(status),
    approve: ["ready", "needs_review"].includes(status),
    reject: ["ready", "needs_review", "approved"].includes(status),
    publish: status === "approved",
  };
}

export function issueCounts(q) {
  const issues = (q && q.issues) || [];
  const errors = issues.filter((i) => i.level === "error").length;
  return { errors, warnings: issues.length - errors };
}

function NewVideo({ channels, series, onDone }) {
  const [f, setF] = useState({ topic: "", language: "English", minutes: 10, channelId: "", seriesId: "" });
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const musicPreferences = readMusicPreferences();
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  async function go() {
    setBusy(true);
    try {
      const r = await apiSend("POST", "/long/generate", {
        topic: f.topic.trim(), language: f.language, minutes: Number(f.minutes),
        channel_id: f.channelId === "" ? null : Number(f.channelId),
        series_id: f.seriesId === "" ? null : Number(f.seriesId),
        ...musicRequestOptions(),
      });
      setMsg({ ok: true, text: "Video #" + r.id + " queued (episode: " + (r.episode || "-") + ")" });
      setF((x) => ({ ...x, topic: "" }));
      onDone(r.id);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  return (
    <section className="panel stack">
      <h2>New long video</h2>
      <input className="wide" placeholder="Topic (at least 3 characters)" value={f.topic} onChange={set("topic")} />
      <div className="form">
        <label className="field">Language
          <select value={f.language} onChange={set("language")}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
        <label className="field">Minutes ({f.minutes})
          <input type="range" min="3" max="20" value={f.minutes} onChange={set("minutes")} /></label>
        <label className="field">Channel
          <select value={f.channelId} onChange={set("channelId")}>
            <option value="">(none)</option>
            {channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label className="field">Series
          <select value={f.seriesId} onChange={set("seriesId")}>
            <option value="">(none)</option>
            {series.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
      </div>
      <div className="row">
        <div className="grow muted">
          Background music: {musicPreferences.mode === "manual"
            ? "manual track " + (musicPreferences.trackTitle || musicPreferences.trackId || "(choose one)")
            : "automatic mood matching"} · {musicPreferences.duck ? "voice ducking on" : "voice ducking off"}
        </div>
        <a className="btn" href="#/music">Music Library</a>
      </div>
      <div className="row">
        <button className="btn primary" disabled={busy || f.topic.trim().length < 3} onClick={go}>Generate long video</button>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
    </section>
  );
}

function NewSeries({ onDone }) {
  const [f, setF] = useState({ name: "", narrator: "", tone: "", audience: "" });
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  async function go() {
    try {
      await apiSend("POST", "/series", f);
      setF({ name: "", narrator: "", tone: "", audience: "" });
      setMsg({ ok: true, text: "Series created" });
      onDone();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <details className="panel">
      <summary>New series</summary>
      <div className="stack" style={{ marginTop: 12 }}>
        <div className="form">
          <label className="field">Series name<input value={f.name} onChange={set("name")} /></label>
          <label className="field">Narrator style (empty = default)<input value={f.narrator} onChange={set("narrator")} /></label>
          <label className="field">Tone (empty = default)<input value={f.tone} onChange={set("tone")} /></label>
          <label className="field">Audience (empty = default)<input value={f.audience} onChange={set("audience")} /></label>
        </div>
        <div className="row"><button className="btn primary" disabled={!f.name.trim()} onClick={go}>Create series</button></div>
        {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      </div>
    </details>
  );
}

function Detail({ id, onChange }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    let timer;
    const poll = async () => {
      try {
        const x = await apiGet("/videos/" + id + "/long");
        if (!live) return;
        setD(x);
        setErr("");
        if (ACTIVE.includes(x.status)) timer = setTimeout(poll, 5000);
      } catch (e) {
        if (live) { setErr(e.message); timer = setTimeout(poll, 8000); }
      }
    };
    poll();
    return () => { live = false; clearTimeout(timer); };
  }, [id, tick]);

  async function act(path, text) {
    try {
      await apiSend("POST", path, {});
      setMsg({ ok: true, text });
      setTick((t) => t + 1);
      onChange();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  if (!d) return err ? <ErrorBox message={err} /> : <Loading />;
  const pr = d.progress || {};
  const pct = Math.min(Math.max(pr.pct || 0, 0), 100);
  const a = actions(d.status);
  const q = d.quality;
  const c = issueCounts(q);
  const p = d.package;
  return (
    <section className="panel stack">
      <div className="row"><h2 className="grow">Video #{id}</h2><Badge status={d.status} /></div>
      <div className="bar"><div style={{ width: pct + "%" }} /></div>
      <div className="muted">{pct}% | stage: {pr.stage || "-"} {pr.message ? "| " + pr.message : ""}</div>
      <div className="stages">
        {STAGES.map((s) => <span key={s} className={"stage " + stageState(pr.stage, s)}>{s}</span>)}
      </div>
      {d.error && <div className="error-box">{d.error}</div>}
      {err && <div className="err-text">{err}</div>}
      <div className="row">
        <button className="btn" disabled={!a.resume} onClick={() => act("/videos/" + id + "/long/resume", "Queued again")}>Resume / retry</button>
        <button className="btn primary" disabled={!a.approve} onClick={() => act("/videos/" + id + "/long/approve", "Approved")}>Approve</button>
        <button className="btn" disabled={!a.reject} onClick={() => act("/videos/" + id + "/reject", "Rejected")}>Reject</button>
        <button className="btn primary" disabled={!a.publish} onClick={() => {
          if (window.confirm("Video #" + id + " will be published to YouTube. Continue?")) act("/videos/" + id + "/publish", "Publishing started");
        }}>Publish</button>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      {q && (
        <div className="stack">
          <h2>Quality</h2>
          <div className={c.errors ? "err-text" : "ok-text"}>{c.errors} error, {c.warnings} warning</div>
          <ul className="list">
            {(q.issues || []).map((i, k) => (
              <li key={k}><span className={i.level === "error" ? "err-text" : "muted"}>
                {i.area}: {i.msg}{i.fix ? " -> " + i.fix : ""}</span></li>
            ))}
          </ul>
        </div>
      )}
      {p && (
        <div className="stack">
          <h2>{p.title}</h2>
          <ul className="list">{(p.chapters || []).map((ch, k) => <li key={k}>{ch.time} {ch.title}</li>)}</ul>
          <textarea className="wide" readOnly rows={8} value={p.description || ""} />
        </div>
      )}
      {SHOW_VIDEO.includes(d.status) && (
        <div className="stack">
          <img className="preview" alt="" src={fileUrl("/videos/" + id + "/thumbnail")} onError={(e) => { e.currentTarget.style.display = "none"; }} />
          <video className="player" controls src={fileUrl("/videos/" + id + "/file")} />
        </div>
      )}
    </section>
  );
}

export default function Long() {
  const ch = useApi("/channels");
  const sr = useApi("/series");
  const list = useApi("/long");
  const [pick, setPick] = useState(null);
  if (list.error) return <ErrorBox message={list.error} hint="Is the API server running? (port 8001)" />;
  const rows = list.data || [];
  const current = pick !== null ? pick : rows.length ? rows[0].id : null;
  return (
    <div className="stack">
      <NewVideo channels={ch.data || []} series={sr.data || []} onDone={(id) => { setPick(id); list.reload(); }} />
      <NewSeries onDone={sr.reload} />
      {list.loading && !list.data ? <Loading /> : rows.length === 0 ? (
        <div className="empty">No long videos yet.</div>
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>ID</th><th>Title</th><th>Status</th><th>Stage</th><th>%</th><th /></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} className={r.id === current ? "sel" : ""}>
                    <td>{r.id}</td><td>{r.title || "-"}</td><td><Badge status={r.status} /></td>
                    <td>{r.stage || "-"}</td><td>{r.pct || 0}</td>
                    <td><button className="btn" onClick={() => setPick(r.id)}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row"><button className="btn" onClick={list.reload}>Refresh list</button></div>
          {current !== null && <Detail key={current} id={current} onChange={list.reload} />}
        </>
      )}
    </div>
  );
}