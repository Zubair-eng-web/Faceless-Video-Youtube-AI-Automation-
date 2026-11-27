import { useEffect, useState } from "react";
import { apiSend, useApi } from "../api.js";
import { Badge, ErrorBox, Loading, Meter } from "../ui.jsx";

const ACTIVE = ["queued", "generating", "publishing"];
const RETRYABLE = ["failed", "needs_review"];

export function resumeChain(id, isLong) {
  const chain = [["/videos/" + id + "/multi/resume", {}], ["/videos/" + id + "/news/resume", {}]];
  if (isLong) chain.push(["/videos/" + id + "/long/resume", {}]);
  chain.push(["/videos/" + id + "/redo", { edits: [] }]);
  return chain;
}

export async function resumeVideo(id, isLong) {
  let last = null;
  for (const [path, body] of resumeChain(id, isLong)) {
    try { return await apiSend("POST", path, body); }
    catch (e) { last = e; if (e.status !== 404) throw e; }
  }
  throw last;
}

export default function Production() {
  const vids = useApi("/videos?limit=200");
  const longs = useApi("/long");
  const sys = useApi("/system/health");
  const [msg, setMsg] = useState(null);
  const rows = vids.data || [];
  const active = rows.filter((v) => ACTIVE.includes(v.status));
  const hasActive = active.length > 0;
  useEffect(() => {
    const t = setInterval(() => { vids.reload(); longs.reload(); sys.reload(); }, hasActive ? 5000 : 30000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasActive]);
  if (vids.error) return <ErrorBox message={vids.error} hint="Is the API server running? (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;
  const prog = {};
  (longs.data || []).forEach((r) => { prog[r.id] = r; });
  const jobs = (sys.data && sys.data.jobs) || {};
  const retry = rows.filter((v) => RETRYABLE.includes(v.status));

  function refresh() { vids.reload(); longs.reload(); sys.reload(); }
  async function cancel(id) {
    if (!window.confirm("Video #" + id + " will be cancelled. Continue?")) return;
    try {
      const r = await apiSend("POST", "/jobs/" + id + "/cancel", {});
      setMsg({ ok: true, text: r.note || "Cancelled." });
      refresh();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function resume(id) {
    try { await resumeVideo(id, !!prog[id]); setMsg({ ok: true, text: "Video #" + id + " queued again." }); refresh(); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="row"><button className="btn" onClick={refresh}>Refresh</button>
        <span className="muted">{hasActive ? "Auto-refreshes every 5 seconds" : "Nothing is running"}</span></div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Resources</h2>
          <Meter label="CPU" value={jobs.cpu_percent} />
          <Meter label="Memory" value={jobs.memory_percent} />
          <div className="muted">Disk free: {jobs.disk_free_gb ?? "-"} GB | AI job: {jobs.busy ? "video #" + jobs.active_video_id : "idle"}</div>
          {(jobs.problems || []).map((p, i) => <div key={i} className="err-text">{p}</div>)}
        </section>
        <section className="panel stack">
          <h2>Running jobs ({active.length})</h2>
          {active.length === 0 ? <div className="muted">No jobs right now.</div> : active.map((v) => {
            const p = prog[v.id];
            return (
              <div key={v.id} className="stack">
                <div className="row"><span className="grow title">#{v.id} {v.title || v.topic || ""}</span><Badge status={v.status} />
                  {["queued", "generating"].includes(v.status) && <button className="btn" onClick={() => cancel(v.id)}>Cancel</button>}</div>
                {p ? <><div className="bar"><div style={{ width: Math.min(p.pct || 0, 100) + "%" }} /></div>
                  <div className="muted">stage: {p.stage || "-"} | {p.pct || 0}%</div></>
                  : <div className="muted">Short video: no stage-wise progress, status only.</div>}
              </div>
            );
          })}
        </section>
      </div>
      <section className="panel stack">
        <h2>Ready to retry ({retry.length})</h2>
        {retry.length === 0 ? <div className="muted">No failed or needs_review videos.</div> : (
          <ul className="list">
            {retry.map((v) => (
              <li key={v.id}>
                <div className="grow"><div className="title">#{v.id} {v.title || v.topic || ""}</div>
                  <details><summary className="muted">Error / diagnostic</summary>
                    <pre className="small">{v.error || "No error message"}</pre></details></div>
                <Badge status={v.status} />
                <button className="btn primary" onClick={() => resume(v.id)}>Resume</button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}