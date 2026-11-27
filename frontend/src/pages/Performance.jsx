import { useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

const fmt = (v) => (v === null || v === undefined ? "no stats yet" : String(v));

export default function Performance() {
  const p = useApi("/performance");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [cmp, setCmp] = useState(null);
  const [ins, setIns] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  if (p.error) return <ErrorBox message={p.error} hint="Restart the API server after this update (port 8001)" />;
  if (p.loading && !p.data) return <Loading />;
  const d = p.data;

  async function compare() {
    setMsg(null);
    try { setCmp(await apiGet("/performance/compare?a=" + a + "&b=" + b)); } catch (e) { setMsg(e.message); }
  }
  async function insights() {
    setBusy(true); setMsg(null);
    try { setIns(await apiPost("/analytics/insights", {})); } catch (e) { setMsg(e.message); }
    setBusy(false);
  }
  return (
    <div className="stack">
      {msg && <div className="err-text">{msg}</div>}
      {(d.notes || []).map((n, i) => <div key={i} className="muted">{n}</div>)}
      <section className="panel stack">
        <h2>Overview</h2>
        <div className="row">
          <span>Videos: <strong>{d.videos}</strong> ({d.measured} with stats)</span>
          <span>Views: <strong>{d.views}</strong></span>
          <span>Likes: <strong>{d.likes}</strong></span>
          <span>Comments: <strong>{d.comments}</strong></span>
          <span>Engagement: <strong>{d.engagement === null ? "-" : d.engagement + "%"}</strong></span>
        </div>
        <div className="muted">Unavailable: {(d.unavailable || []).join(", ")}. {d.unavailable_reason}</div>
      </section>
      <div className="cols">
        <section className="panel stack">
          <h2>Best topics (average views)</h2>
          {d.by_topic.length === 0 ? <div className="muted">No measured videos yet.</div> : (
            <ul className="list">{d.by_topic.map((t) => (
              <li key={t.name}><span className="grow title">{t.name}</span><span className="muted">{t.videos} video(s)</span><strong>{t.avg_views}</strong></li>))}</ul>)}
        </section>
        <section className="panel stack">
          <h2>By language</h2>
          {d.by_language.length === 0 ? <div className="muted">No data.</div> : (
            <ul className="list">{d.by_language.map((t) => (
              <li key={t.name}><span className="grow title">{t.name}</span><span className="muted">{t.videos} video(s)</span><strong>{t.avg_views}</strong></li>))}</ul>)}
        </section>
      </div>
      <section className="panel stack">
        <h2>Compare two videos</h2>
        <div className="row">
          {[[a, setA], [b, setB]].map(([val, set], k) => (
            <select key={k} value={val} onChange={(e) => set(e.target.value)}>
              <option value="">Video {k === 0 ? "A" : "B"}</option>
              {d.rows.map((r) => <option key={r.id} value={r.id}>#{r.id} {r.title}</option>)}
            </select>))}
          <button className="btn primary" disabled={!a || !b || a === b} onClick={compare}>Compare</button>
        </div>
        {cmp && (
          <ul className="list">
            {["views", "likes", "comments", "engagement"].map((k) => (
              <li key={k}><span className="grow title">{k}</span><span>A: {fmt(cmp.a[k])}</span><span>B: {fmt(cmp.b[k])}</span>
                <strong>{cmp.diff_b_minus_a[k] === null ? "-" : (cmp.diff_b_minus_a[k] > 0 ? "+" : "") + cmp.diff_b_minus_a[k]}</strong></li>))}
          </ul>
        )}
        {cmp && !cmp.complete && <div className="muted">One video has no stats yet, so the difference is not calculated.</div>}
      </section>
      <section className="panel stack">
        <h2>AI insights</h2>
        <div className="row"><button className="btn" disabled={busy} onClick={insights}>{busy ? "Working..." : "Generate (1 Gemini request)"}</button></div>
        {ins && (
          <div className="stack">
            <div>{ins.summary}</div>
            {[["What works", "what_works"], ["What to improve", "what_to_improve"], ["Next topics", "next_topics"]].map(([t, k]) => (
              <div key={k}><strong>{t}</strong>{(ins[k] || []).map((x, i) => <div key={i} className="muted">- {x}</div>)}</div>))}
          </div>
        )}
      </section>
    </div>
  );
}