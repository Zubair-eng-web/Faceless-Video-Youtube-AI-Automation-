import { useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

const CATS = ["video", "audio", "captions", "scenes", "duration"];

export default function QA() {
  const list = useApi("/qa");
  const [sel, setSel] = useState(null);
  const [detail, setDetail] = useState(null);
  const [msg, setMsg] = useState(null);
  const [notes, setNotes] = useState({});
  if (list.error) return <ErrorBox message={list.error} hint="Restart the API server after this update (port 8001)" />;
  if (list.loading && !list.data) return <Loading />;
  const rows = list.data.videos || [];

  async function open(id, deep) {
    setSel(id); setMsg(null);
    try { setDetail(await apiGet("/videos/" + id + "/qa" + (deep ? "?deep=true" : ""))); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function review(code, status) {
    try {
      await apiPost("/videos/" + sel + "/qa/review", { code, status, note: notes[code] || "" });
      setMsg({ ok: true, text: "Review saved." });
      await open(sel, detail && detail.deep); list.reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="row"><button className="btn" onClick={list.reload}>Refresh</button>
        <span className="muted">Score = 100 minus 15 per error and 4 per warning, from the existing quality report.</span></div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Videos ({rows.length})</h2>
          {rows.length === 0 ? <div className="muted">No finished videos yet.</div> : (
            <ul className="list">
              {rows.map((r) => (
                <li key={r.id}>
                  <div className="grow">
                    <div className="title">#{r.id} {r.title}</div>
                    <div className="muted">{r.available ? "errors " + r.errors + " | warnings " + r.warnings + " | unreviewed errors " + r.unreviewed_errors : "No QA report"}</div>
                  </div>
                  <Badge status={r.status} />
                  <strong>{r.available ? r.score + " (" + r.grade + ")" : "-"}</strong>
                  <button className="btn" onClick={() => open(r.id, false)}>Review</button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="panel stack">
          <h2>{sel ? "Video #" + sel : "Select a video"}</h2>
          {!detail ? <div className="muted">Choose a video to see its checks.</div> : !detail.available ? <div className="muted">{detail.reason}</div> : (
            <>
              <div className="row"><strong>Score {detail.score} / 100 ({detail.grade})</strong>
                <span className="muted">{detail.passed ? "No blocking errors" : detail.errors + " error(s)"}</span>
                <button className="btn" onClick={() => open(sel, true)}>Run deep audio check</button></div>
              {CATS.map((c) => (
                <div key={c} className="stack"><div className="row"><span className="grow">{c}</span><span>{detail.categories[c]}</span></div>
                  <div className="bar"><div style={{ width: detail.categories[c] + "%" }} /></div></div>
              ))}
              <h3>Checks to review ({detail.issues.length})</h3>
              {detail.issues.length === 0 ? <div className="ok-text">All checks passed.</div> : detail.issues.map((i, k) => (
                <div key={k} className="stack">
                  <div className="row"><Badge status={i.level === "error" ? "failed" : "needs_review"} />
                    <span className="grow">{i.message}</span><span className="muted">{i.code}</span></div>
                  {i.review && <div className="muted">Reviewed: {i.review.status}{i.review.note ? " | " + i.review.note : ""}</div>}
                  <div className="row">
                    <input className="grow" placeholder="Note (optional)" value={notes[i.code] || ""} onChange={(e) => setNotes({ ...notes, [i.code]: e.target.value })} />
                    <button className="btn" onClick={() => review(i.code, "accepted")}>Accept</button>
                    <button className="btn" onClick={() => review(i.code, "needs_fix")}>Needs fix</button>
                  </div>
                </div>
              ))}
            </>
          )}
        </section>
      </div>
    </div>
  );
}