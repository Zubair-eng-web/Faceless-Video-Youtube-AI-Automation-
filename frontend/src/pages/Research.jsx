import { useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import { Kv } from "../generic.jsx";

export default function Research() {
  const hist = useApi("/research");
  const vids = useApi("/videos?limit=200");
  const [niche, setNiche] = useState("");
  const [lang, setLang] = useState("English");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [titles, setTitles] = useState(null);
  const [check, setCheck] = useState(null);
  const [ab, setAb] = useState(null);
  if (hist.error) return <ErrorBox message={hist.error} hint="Restart the API server after this update (port 8001)" />;
  if (hist.loading && !hist.data) return <Loading />;
  const items = hist.data.items || [];
  const withThumb = (vids.data || []).filter((v) => v.run_dir);

  async function run() {
    setBusy(true); setMsg(null);
    try {
      const r = await apiPost("/research/run", { niche: niche.trim(), language: lang });
      setMsg({ ok: true, text: r.items.length + " topics scored (1 Gemini request). " + (r.trends_found ? r.trends_found + " trending titles used." : "No trend data was available, so scores are lower.") });
      hist.reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  async function suggest(topic) {
    setBusy(true); setMsg(null); setTitles(null);
    try { const r = await apiPost("/research/titles", { topic, language: lang }); setTitles({ topic, list: r.titles }); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  async function thumb(id) {
    setCheck(null); setAb(null); setMsg(null);
    try { setCheck({ id, ...(await apiGet("/videos/" + id + "/thumbnail/check")) }); } catch (e) { setMsg({ ok: false, text: e.message }); }
    try { setAb(await apiGet("/videos/" + id + "/thumbnail/ab")); } catch (e) { /* optional */ }
  }
  return (
    <div className="stack">
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <section className="panel stack">
        <h2>Topic research</h2>
        <div className="row">
          <input className="grow" placeholder="Niche, for example space facts" value={niche} onChange={(e) => setNiche(e.target.value)} />
          <input placeholder="Language" value={lang} onChange={(e) => setLang(e.target.value)} />
          <button className="btn primary" disabled={busy || niche.trim().length < 2} onClick={run}>{busy ? "Working..." : "Find topics (1 Gemini request)"}</button>
        </div>
        <p className="muted">Score = trend match + novelty versus your own videos + title length. It is a heuristic, not a views forecast. Trends come from the public YouTube trending chart; nothing is scraped.</p>
        {items.length === 0 ? <div className="muted">No research saved yet.</div> : (
          <ul className="list">{items.map((i) => (
            <li key={i.id}>
              <div className="grow"><div className="title">{i.topic}</div>
                <div className="muted">{i.niche} | {i.language} | trend match {i.trend_match} | duplicate risk {i.duplicate_risk}{i.trend_data ? "" : " | no trend data"}</div></div>
              <strong>{i.score}</strong>
              <button className="btn" disabled={busy} onClick={() => suggest(i.topic)}>Titles</button>
            </li>))}</ul>
        )}
        {titles && (
          <div className="stack"><strong>Title ideas for: {titles.topic}</strong>
            {titles.list.map((t, k) => <div key={k} className="row"><span className="grow">{t.title}</span>
              <span className="muted">{t.length} chars</span><Badge status={t.ok ? "ready" : "needs_review"} /></div>)}</div>
        )}
      </section>
      <section className="panel stack">
        <h2>Thumbnail check</h2>
        {withThumb.length === 0 ? <div className="muted">No videos yet.</div> : (
          <ul className="list">{withThumb.map((v) => (
            <li key={v.id}><div className="grow title">#{v.id} {v.title || v.topic || ""}</div><Badge status={v.status} />
              <button className="btn" onClick={() => thumb(v.id)}>Check</button></li>))}</ul>
        )}
        {check && (
          <div className="stack"><strong>Thumbnail #{check.id}: score {check.score} / 100 ({check.grade})</strong>
            {check.issues.length === 0 ? <div className="ok-text">No issues found.</div> : check.issues.map((i, k) =>
              <div key={k} className="row"><Badge status={i.level === "error" ? "failed" : "needs_review"} /><span className="grow">{i.message}</span></div>)}
            <div className="muted">{check.stats.width}x{check.stats.height} | {check.stats.size_mb} MB | contrast {check.stats.contrast}</div>
            <div className="muted">Text position is not checked (no OCR).</div>
          </div>
        )}
        {ab && (ab.available ? <div className="stack"><strong>A/B test report</strong><Kv obj={ab.report} /></div>
          : <div className="muted">A/B: {ab.reason}</div>)}
      </section>
    </div>
  );
}