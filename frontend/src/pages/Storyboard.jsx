import { useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

const EDITABLE = ["ready", "needs_review", "failed"];

export default function Storyboard() {
  const vids = useApi("/videos?limit=200");
  const [sel, setSel] = useState(null);
  const [data, setData] = useState(null);
  const [edits, setEdits] = useState({});
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  if (vids.error) return <ErrorBox message={vids.error} hint="Is the API server running? (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;
  const rows = (vids.data || []).filter((v) => v.run_dir);

  async function open(id) {
    setSel(id); setMsg(null); setEdits({}); setData(null);
    try { setData(await apiGet("/videos/" + id + "/storyboard/analysis")); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function annotate() {
    setBusy(true); setMsg(null);
    try { await apiPost("/videos/" + sel + "/storyboard/annotate", {}); await open(sel); setMsg({ ok: true, text: "Annotations saved (1 Gemini request)." }); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  function setField(n, key, val) { setEdits({ ...edits, [n]: { ...(edits[n] || {}), [key]: val } }); }
  async function apply() {
    const list = [];
    (data.scenes || []).forEach((s) => {
      const e = edits[s.number] || {};
      const item = { scene: s.number };
      if (e.narration !== undefined && e.narration.trim() !== (s.narration || "").trim()) item.narration = e.narration;
      if (e.search_query !== undefined && e.search_query.trim() !== (s.search_query || "").trim()) item.search_query = e.search_query;
      if (Object.keys(item).length > 1) list.push(item);
    });
    if (!list.length) { setMsg({ ok: false, text: "No changes to apply." }); return; }
    if (!window.confirm(list.length + " scene(s) changed. The video will be rebuilt. Continue?")) return;
    try { await apiPost("/videos/" + sel + "/redo", { edits: list }); setMsg({ ok: true, text: "Video queued for rebuild. Follow it in Production." }); setEdits({}); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  const notes = {};
  ((data && data.annotations && data.annotations.scenes) || []).forEach((n) => { notes[n.number] = n; });
  const issuesFor = (n) => (data.issues || []).filter((i) => i.scene === n);

  return (
    <div className="stack">
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Short videos ({rows.length})</h2>
          {rows.length === 0 ? <div className="muted">No videos yet.</div> : (
            <ul className="list">{rows.map((v) => (
              <li key={v.id}><div className="grow title">#{v.id} {v.title || v.topic || ""}</div><Badge status={v.status} />
                <button className="btn" onClick={() => open(v.id)}>Open</button></li>
            ))}</ul>
          )}
        </section>
        <section className="panel stack">
          <h2>{sel ? "Storyboard #" + sel : "Select a video"}</h2>
          {!data ? <div className="muted">Choose a video. Long and Shayari runs may have no storyboard.</div> : (
            <>
              <div className="row"><strong>Script score {data.score}/100</strong>
                <span className="muted">{data.errors} error(s), {data.warnings} warning(s)</span>
                <button className="btn" disabled={busy} onClick={annotate}>{busy ? "Working..." : "Add AI notes (1 Gemini request)"}</button></div>
              {data.annotations && (data.annotations.continuity_notes || []).length > 0 && (
                <div className="stack"><strong>Continuity notes</strong>
                  {data.annotations.continuity_notes.map((c, i) => <div key={i} className="muted">{c}</div>)}</div>
              )}
              {(data.scenes || []).map((s) => {
                const n = notes[s.number]; const iss = issuesFor(s.number); const e = edits[s.number] || {};
                return (
                  <div key={s.number} className="stack">
                    <div className="row"><strong>Scene {s.number}</strong><span className="muted">{s.duration}s</span>
                      {n && <span className="muted">{n.character} | {n.emotion} | {n.camera}</span>}</div>
                    <textarea rows={2} value={e.narration !== undefined ? e.narration : s.narration} disabled={!EDITABLE.includes(data.status)}
                              onChange={(ev) => setField(s.number, "narration", ev.target.value)} />
                    <input value={e.search_query !== undefined ? e.search_query : s.search_query || ""} disabled={!EDITABLE.includes(data.status)}
                           onChange={(ev) => setField(s.number, "search_query", ev.target.value)} />
                    <div className="muted">Visual: {s.visual_description}</div>
                    {iss.map((i, k) => <div key={k} className={i.level === "error" ? "err-text" : "muted"}>{i.message}</div>)}
                  </div>
                );
              })}
              {(data.issues || []).filter((i) => i.scene === null).map((i, k) => <div key={k} className="err-text">{i.message}</div>)}
              <div className="row">
                <button className="btn primary" disabled={!EDITABLE.includes(data.status)} onClick={apply}>Apply edits and rebuild</button>
                {!EDITABLE.includes(data.status) && <span className="muted">Editing is allowed only for ready, needs_review or failed videos.</span>}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}