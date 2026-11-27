import { useEffect } from "react";
import { useApi } from "../api.js";
import { Badge } from "../ui.jsx";

export function unreviewedTotal(videos) {
  return (videos || []).reduce((n, v) => n + (v.unreviewed_errors || 0), 0);
}

export function lastDatabaseBackup(list) {
  return (list || []).find((b) => b.kind === "database") || null;
}

function Unavailable({ what }) {
  return <div className="muted">{what}: unavailable right now.</div>;
}

export default function DashboardExtras() {
  const q = useApi("/queue");
  const qa = useApi("/qa");
  const bk = useApi("/backups");
  const busy = !!(q.data && ((q.data.summary || {}).running > 0 || (q.data.summary || {}).queued > 0));
  useEffect(() => {
    if (!busy) return undefined;
    const t = setInterval(q.reload, 8000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busy]);

  const sum = (q.data && q.data.summary) || {};
  const running = ((q.data && q.data.jobs) || []).filter((j) => j.status === "running");
  const failed = ((qa.data && qa.data.videos) || []).filter((v) => v.available && v.errors > 0).length;
  const last = bk.data ? lastDatabaseBackup(bk.data.backups) : null;

  return (
    <div className="cols">
      <section className="panel stack">
        <h2>Render queue</h2>
        {q.error ? <Unavailable what="Queue" /> : !q.data ? <div className="muted">Loading...</div> : (
          <>
            <div className="row">
              <span>Running: <strong>{sum.running || 0}</strong></span>
              <span>Waiting: <strong>{sum.queued || 0}</strong></span>
              <span>Paused: <strong>{sum.paused || 0}</strong></span>
              <span>Failed: <strong>{sum.failed || 0}</strong></span>
            </div>
            {running.map((j) => <div key={j.id} className="row"><span className="grow title">#{j.id} {j.topic || j.kind}</span><Badge status="generating" /></div>)}
            <a className="btn" href="#/queue">Open queue</a>
          </>
        )}
      </section>
      <section className="panel stack">
        <h2>Quality and backups</h2>
        {qa.error ? <Unavailable what="Quality check" /> : !qa.data ? <div className="muted">Loading...</div> : (
          <div>Unreviewed QA errors: <strong>{unreviewedTotal(qa.data.videos)}</strong> ({failed} video(s) with errors)
            {" "}<a href="#/qa">Review</a></div>
        )}
        {bk.error ? <Unavailable what="Backups (admin only)" /> : !bk.data ? <div className="muted">Loading...</div> : (
          last ? <div>Last database backup: <strong>{last.created.replace("T", " ")}</strong> ({last.size_mb} MB)</div>
               : <div className="err-text">No database backup yet. <a href="#/backups">Create one</a></div>
        )}
      </section>
    </div>
  );
}