import { useEffect, useState } from "react";
import { Bell, CheckCheck, Trash2 } from "lucide-react";
import { apiPost, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

const LEVEL_COLORS = { error: "#E45467", warning: "#E9A23B", info: "#16A6C5" };

export default function Notifications() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, error, loading, reload } = useApi("/notifications?unread_only=" + unreadOnly);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const timer = setInterval(reload, 15000);
    return () => clearInterval(timer);
  }, [reload]);

  async function act(path) {
    setBusy(true);
    try { await apiPost(path, {}); } catch (e) { /* list reload par error dikh jayega */ }
    setBusy(false);
    reload();
  }

  if (error) return <ErrorBox message={error} hint="Check that the API is running on port 8001." />;
  if (loading && !data) return <Loading />;
  const items = (data && data.items) || [];
  return (
    <div>
      <div className="row" style={{ gap: 12, marginBottom: 16, alignItems: "center" }}>
        <Bell size={18} />
        <strong>{data.unread} unread</strong>
        <span className="grow" />
        <label className="muted">
          <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} /> Unread only
        </label>
        <button className="btn" disabled={busy || !data.unread} onClick={() => act("/notifications/read-all")}>
          <CheckCheck size={15} /> Mark all read
        </button>
        <button className="btn" disabled={busy} onClick={() => window.confirm("Delete all read notifications?") && act("/notifications/clear-read")}>
          <Trash2 size={15} /> Clear read
        </button>
      </div>
      {items.length === 0 && <div className="card muted">No notifications. Failed videos, failed publishes and pending approvals will show up here.</div>}
      {items.map((n) => (
        <div key={n.id} className="card" style={{ marginBottom: 10, opacity: n.is_read ? 0.6 : 1, borderLeft: "4px solid " + (LEVEL_COLORS[n.level] || "#718096") }}>
          <div className="row" style={{ gap: 12, alignItems: "center" }}>
            <strong className="grow">{n.title}</strong>
            <span className="muted">{n.created_at.replace("T", " ").slice(0, 16)}</span>
          </div>
          {n.message && <div className="muted" style={{ marginTop: 6 }}>{n.message}</div>}
          <div className="row" style={{ gap: 12, marginTop: 8 }}>
            {n.link && <a href={n.link}>Open</a>}
            {!n.is_read && <button className="btn" disabled={busy} onClick={() => act("/notifications/" + n.id + "/read")}>Mark read</button>}
          </div>
        </div>
      ))}
    </div>
  );
}