import { useState } from "react";
import { apiSend, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

export function formatCount(n) {
  if (n === null || n === undefined) return "-";
  if (n >= 1000000) return (n / 1000000).toFixed(1) + "M";
  if (n >= 1000) return (n / 1000).toFixed(1) + "K";
  return String(n);
}

export function engagementText(rate) {
  return ((rate || 0) * 100).toFixed(1) + "%";
}

export function rowEngagement(v) {
  if (!v.views) return "-";
  return engagementText(((v.likes || 0) + (v.comments || 0)) / v.views);
}

export function refreshMessage(r) {
  const parts = [r.updated + " videos' stats updated"];
  (r.needs_reconnect || []).forEach((id) => parts.push("Channel " + id + " needs to be reconnected (new permission required)"));
  (r.errors || []).forEach((e) => parts.push(String(e)));
  return parts.join(" | ");
}

const BLOCKS = [["what_works", "What is working"], ["what_to_improve", "What to improve"], ["next_topics", "Next topics"]];

export default function Analytics() {
  const { data, error, loading, reload } = useApi("/analytics");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState("");
  const [insights, setInsights] = useState(null);

  async function refresh() {
    setBusy("refresh");
    try {
      setMsg({ ok: true, text: refreshMessage(await apiSend("POST", "/analytics/refresh", {})) });
      reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy("");
  }

  async function ask() {
    setBusy("insights");
    try {
      setInsights(await apiSend("POST", "/analytics/insights", {}));
      setMsg(null);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy("");
  }

  if (error) return <ErrorBox message={error} hint="Is the API server running? (port 8001)" />;
  if (loading && !data) return <Loading />;
  const sum = data.summary || {};
  const rows = data.videos || [];
  return (
    <div className="stack">
      <div className="muted">Views, likes and comments come from YouTube. Numbers for private videos are often 0.</div>
      <div className="row">
        <button className="btn primary" disabled={!!busy} onClick={refresh}>{busy === "refresh" ? "Refreshing..." : "Refresh stats"}</button>
        <button className="btn" disabled={!!busy} onClick={ask}>{busy === "insights" ? "AI is thinking..." : "AI recommendations (1 Gemini request)"}</button>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="metrics">
        <div className="metric"><div className="metric-value">{sum.videos ?? 0}</div><div className="metric-label">Videos (with stats)</div></div>
        <div className="metric"><div className="metric-value">{formatCount(sum.total_views)}</div><div className="metric-label">Total views</div></div>
        <div className="metric"><div className="metric-value">{engagementText(sum.engagement)}</div><div className="metric-label">Engagement</div></div>
      </div>
      {sum.best && <div className="muted">Top views: #{sum.best.id} {sum.best.title} ({formatCount(sum.best.views)})</div>}
      {rows.length === 0 ? <div className="empty">No published videos yet.</div> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>ID</th><th>Title</th><th>Views</th><th>Likes</th><th>Comments</th><th>Engagement</th><th>Updated</th></tr></thead>
            <tbody>
              {rows.map((v) => (
                <tr key={v.id}>
                  <td>{v.id}</td><td>{v.title || v.topic || "-"}</td><td>{formatCount(v.views)}</td>
                  <td>{formatCount(v.likes)}</td><td>{formatCount(v.comments)}</td><td>{rowEngagement(v)}</td>
                  <td>{(v.stats_at || "-").replace("T", " ").slice(0, 16)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {insights && (
        <section className="panel stack">
          <h2>Recommendations</h2>
          <div>{insights.summary}</div>
          {BLOCKS.map(([key, label]) => (
            <div key={key}>
              <strong>{label}</strong>
              <ul>{(insights[key] || []).map((item, i) => <li key={i}>{item}</li>)}</ul>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}