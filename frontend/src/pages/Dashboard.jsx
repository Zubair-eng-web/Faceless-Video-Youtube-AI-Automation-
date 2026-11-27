import { AlertTriangle, CheckCircle2, ClipboardCheck, Film, Loader, Send } from "lucide-react";
import { useApi, fileUrl } from "../api.js";
import { Badge, CountUp, ErrorBox, Loading, Meter } from "../ui.jsx";
import DashboardExtras from "./DashboardExtras.jsx";

const NO_THUMB = ["queued", "generating", "failed"];

export function inProduction(stats) {
  return (stats.queued || 0) + (stats.generating || 0);
}

export function pending(stats) {
  return (stats.ready || 0) + (stats.needs_review || 0);
}

export function greeting(hour) {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function pct(n, max) {
  return max > 0 ? Math.min(100, Math.round((n / max) * 100)) : 0;
}

export default function Dashboard() {
  const stats = useApi("/stats");
  const videos = useApi("/videos?limit=6");
  const health = useApi("/health");
  const sched = useApi("/videos?status=scheduled&limit=5");
  const usage = useApi("/usage");
  const chans = useApi("/channels");
  if (stats.error) return <ErrorBox message={stats.error} hint="Is the API server running? (port 8001)" />;
  const s = stats.data || {};
  const u = usage.data;
  const cards = [
    ["Total videos", s.total || 0, Film, "#7655E9"],
    ["Pending approval", pending(s), ClipboardCheck, "#E9A23B"],
    ["Published", s.published || 0, Send, "#16A6C5"],
    ["In production", inProduction(s), Loader, "#7655E9"],
    ["Failed", s.failed || 0, AlertTriangle, "#E45467"],
    ["Channels", (chans.data || []).length, CheckCircle2, "#16A36A"],
  ];
  const upcoming = (sched.data || []).slice().sort((a, b) => String(a.scheduled_at).localeCompare(String(b.scheduled_at)));
  return (
    <div className="stack">
      <section className="panel welcome">
        <div className="row">
          <div className="grow">
            <h2>{greeting(new Date().getHours())}</h2>
            <div className="muted">All numbers come directly from the database and API.</div>
          </div>
          <span className={"dot " + (health.data ? "ok" : "bad")} />
          <span className="muted">{health.data ? "API online" : health.loading ? "Checking API..." : "API offline"}</span>
          <button className="btn" onClick={() => { stats.reload(); videos.reload(); health.reload(); sched.reload(); usage.reload(); chans.reload(); }}>Refresh</button>
        </div>
      </section>
      {stats.loading && !stats.data ? <Loading /> : (
        <div className="metrics">
          {cards.map(([label, value, Icon, tone]) => (
            <div className="metric" key={label} style={{ "--tone": tone }}>
              <div className="metric-icon"><Icon size={19} /></div>
              <div className="metric-value"><CountUp value={value} /></div>
              <div className="metric-label">{label}</div>
            </div>
          ))}
        </div>
      )}
      <div className="cols">
        <section className="panel stack">
          <h2>Upcoming publishing</h2>
          {sched.loading && !sched.data ? <Loading /> : upcoming.length === 0 ? <div className="muted">No videos scheduled.</div> : (
            <ul className="list">
              {upcoming.map((v) => (
                <li key={v.id}><div className="grow"><div className="title">{v.title || v.topic || "Untitled"}</div>
                  <div className="muted">#{v.id}</div></div><span className="muted">{String(v.scheduled_at || "").replace("T", " ").slice(0, 16)}</span></li>
              ))}
            </ul>
          )}
        </section>
        <section className="panel stack">
          <h2>AI usage and quota</h2>
          {!u ? <Loading /> : <>
            <div className="muted">Gemini requests today: <strong>{u.gemini_today}</strong>{u.gemini_limit > 0 ? " / " + u.gemini_limit : " (no limit set)"}</div>
            {u.gemini_limit > 0 && <Meter label="Gemini limit" value={pct(u.gemini_today, u.gemini_limit)} />}
            <Meter label={"Uploads (" + u.uploads_today + "/" + u.upload_limit + ")"} value={pct(u.uploads_today, u.upload_limit)} />
            <a className="btn" href="#/cost">Cost Intelligence</a>
          </>}
        </section>
      </div>
      <DashboardExtras />
      <section className="panel">
        <div className="row"><h2 className="grow">Recent videos</h2>
          {pending(s) > 0 && <a className="btn primary" href="#/approvals">{pending(s)} pending approvals</a>}</div>
        {videos.loading && !videos.data ? <Loading /> : videos.data && videos.data.length ? (
          <ul className="list">
            {videos.data.map((v) => (
              <li key={v.id}>
                {NO_THUMB.includes(v.status) ? <div className="mini" /> :
                  <img className="mini" alt="" loading="lazy" src={fileUrl("/videos/" + v.id + "/thumbnail")} onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} />}
                <div className="grow">
                  <div className="title">{v.title || v.topic || "Untitled"}</div>
                  <div className="muted">#{v.id} | {v.language} | {(v.created_at || "").slice(0, 16)}</div>
                </div>
                <Badge status={v.status} />
              </li>
            ))}
          </ul>
        ) : <div className="empty">No videos yet. Create one from Create Video.</div>}
      </section>
    </div>
  );
}