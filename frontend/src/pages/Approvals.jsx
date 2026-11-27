import { useEffect, useState } from "react";
import { apiGet, apiSend, fileUrl, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import DeleteButton from "../DeleteButton.jsx";

const PENDING = ["ready", "needs_review"];

export function badClaims(fc) {
  return ((fc && fc.claims) || []).filter((c) => c.verdict && c.verdict !== "ok");
}

export function issueText(i) {
  return (i.area ? i.area + ": " : "") + (i.msg || i.message || "");
}

function Review({ v, isLong, onDone }) {
  const [board, setBoard] = useState(null);
  const [orig, setOrig] = useState(null);
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    let live = true;
    setBoard(null); setOrig(null); setMsg(null);
    apiGet("/videos/" + v.id + "/storyboard").then((x) => live && setBoard(x)).catch(() => {});
    apiGet("/videos/" + v.id + "/originality").then((x) => live && setOrig(x)).catch(() => {});
    return () => { live = false; };
  }, [v.id]);

  async function act(kind) {
    if (kind === "reject" && !window.confirm("Video #" + v.id + " will be rejected. Continue?")) return;
    const path = kind === "approve" ? "/videos/" + v.id + (isLong ? "/long/approve" : "/approve") : "/videos/" + v.id + "/reject";
    try {
      await apiSend("POST", path, {});
      setMsg({ ok: true, text: kind === "approve" ? "Approved. Publishing is a separate step (Videos page)." : "Rejected." });
      onDone();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  const issues = (v.quality && v.quality.issues) || [];
  const bad = badClaims(v.fact_check);
  return (
    <section className="panel stack" key={v.id}>
      <div className="row"><h2 className="grow">#{v.id} {v.title || v.topic}</h2><Badge status={v.status} /></div>
      <div className="row">
        <button className="btn primary" onClick={() => act("approve")}>Approve</button>
        <button className="btn" onClick={() => act("reject")}>Reject</button> <DeleteButton id={v.id} onDone={onDone} onError={(t) => setMsg({ ok: false, text: t })} />
        <span className="muted">Approving does not remove the publishing safeguards (compliance, originality): they still run at publish time.</span>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <video className="player" controls src={fileUrl("/videos/" + v.id + "/file")} />
      <div className="cols">
        <div className="stack">
          <h2>Thumbnail and SEO</h2>
          <img className="preview" alt="" src={fileUrl("/videos/" + v.id + "/thumbnail")} onError={(e) => { e.currentTarget.style.display = "none"; }} />
          {v.seo && <><div className="title">{v.seo.title}</div><div className="muted">{(v.seo.tags || []).join(", ")}</div></>}
        </div>
        <div className="stack">
          <h2>Quality and fact-check</h2>
          {issues.length === 0 ? <div className="ok-text">Quality: no issues</div> :
            issues.map((i, k) => <div key={k} className={i.level === "error" ? "err-text" : "muted"}>{issueText(i)}</div>)}
          {v.fact_check && (v.fact_check.checked === false
            ? <div className="muted">Fact-check not run: {String(v.fact_check.error)}</div>
            : <div className={bad.length ? "err-text" : "ok-text"}>Fact-check: {(v.fact_check.claims || []).length} claims, {bad.length} flagged</div>)}
          {bad.map((c, k) => <div key={k} className="muted">Scene {c.scene_number}: {c.claim} | {c.reason}</div>)}
          {!v.fact_check && <div className="muted">No fact-check record.</div>}
        </div>
      </div>
      <div className="stack">
        <h2>Originality report</h2>
        {orig ? <pre className="small">{JSON.stringify(orig, null, 2).slice(0, 1500)}</pre>
          : <div className="muted">Not run yet (originality check runs separately: python -m scripts.originality_check {v.id}).</div>}
      </div>
      {board && board.scenes && (
        <details>
          <summary>Script review ({board.scenes.length} scenes)</summary>
          <ol>{board.scenes.map((s) => <li key={s.number}>{s.narration}</li>)}</ol>
        </details>
      )}
    </section>
  );
}

export default function Approvals() {
  const vids = useApi("/videos?limit=200");
  const longs = useApi("/long");
  const [pick, setPick] = useState(null);
  if (vids.error) return <ErrorBox message={vids.error} hint="Is the API server running? (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;
  const rows = (vids.data || []).filter((v) => PENDING.includes(v.status));
  const longIds = new Set((longs.data || []).map((r) => r.id));
  if (rows.length === 0) return <div className="empty">No videos are waiting for approval.</div>;
  const cur = rows.find((r) => r.id === pick) || rows[0];
  return (
    <div className="stack">
      <div className="muted">{rows.length} videos are waiting for review. Watch each video fully before approving.</div>
      <div className="table-wrap">
        <table className="table">
          <thead><tr><th>ID</th><th>Title</th><th>Status</th><th>Type</th><th /></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={r.id === cur.id ? "sel" : ""}>
                <td>{r.id}</td><td>{r.title || r.topic || "-"}</td><td><Badge status={r.status} /></td>
                <td>{longIds.has(r.id) ? "Long" : "Short"}</td>
                <td><button className="btn" onClick={() => setPick(r.id)}>Review</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Review v={cur} isLong={longIds.has(cur.id)} onDone={() => { vids.reload(); longs.reload(); }} />
    </div>
  );
}