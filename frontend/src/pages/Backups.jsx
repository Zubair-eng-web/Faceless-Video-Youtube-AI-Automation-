import { useState } from "react";
import { apiPost, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

export default function Backups() {
  const b = useApi("/backups");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  if (b.error) return <ErrorBox message={b.error} hint="Admin access needed. Restart the API server after this update (port 8001)" />;
  if (b.loading && !b.data) return <Loading />;
  const list = b.data.backups || [];
  const use = b.data.usage || {};
  async function call(path, body, okText, confirmText) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true); setMsg(null);
    try { const r = await apiPost(path, body); setMsg({ ok: true, text: okText(r) }); b.reload(); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  return (
    <div className="stack">
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <section className="panel stack">
        <h2>Create backup</h2>
        <div className="row">
          <button className="btn primary" disabled={busy} onClick={() => call("/backups/database", {}, (r) => "Database backup saved: " + r.name)}>Backup database</button>
          <button className="btn" disabled={busy} onClick={() => call("/backups/config", {}, (r) => "Config backup saved (" + r.files + " files): " + r.name)}>Backup config</button>
          <button className="btn" disabled={busy} onClick={() => call("/backups/recover", {}, (r) => r.recovered + " interrupted video(s) marked failed. Resume them from Production.", "Mark videos stuck in 'generating' as failed so they can be resumed?")}>Recover interrupted jobs</button>
        </div>
        <div className="muted">Backups use {use.backups_mb} MB | disk free {use.free_gb} GB | the newest {use.keep} of each type are kept (BACKUP_KEEP).</div>
        <p className="muted">API keys, tokens, .env and client_secret.json are never included in backups.</p>
      </section>
      <section className="panel stack">
        <h2>History ({list.length})</h2>
        {list.length === 0 ? <div className="muted">No backups yet.</div> : (
          <ul className="list">{list.map((x) => (
            <li key={x.name}>
              <div className="grow"><div className="title">{x.name}</div><div className="muted">{x.created} | {x.size_mb} MB</div></div>
              <Badge status={x.kind === "database" ? "ready" : "approved"} />
              {x.kind === "database" && !x.name.includes("pre-restore") && (
                <button className="btn" disabled={busy} onClick={() => call("/backups/restore", { name: x.name, confirm: true }, (r) => "Restored. A safety copy of the previous database was saved as " + r.safety_backup + ". Restart the API server.", "Restore " + x.name + "? Current data is replaced (a safety backup is made first).")}>Restore</button>
              )}
            </li>))}</ul>
        )}
      </section>
    </div>
  );
}