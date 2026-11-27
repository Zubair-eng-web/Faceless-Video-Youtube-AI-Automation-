import { useState } from "react";
import { useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";
import { Table, listOf } from "../generic.jsx";

export default function Projects() {
  const p = useApi("/projects");
  const [q, setQ] = useState("");
  if (p.error) return <ErrorBox message={p.error} hint="Is the API server running? (port 8001)" />;
  if (p.loading && !p.data) return <Loading />;
  const all = listOf(p.data);
  const rows = q.trim() ? all.filter((r) => JSON.stringify(r).toLowerCase().includes(q.trim().toLowerCase())) : all;
  return (
    <div className="stack">
      <div className="row">
        <input className="grow" placeholder="Search projects" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn" onClick={p.reload}>Refresh</button>
      </div>
      <section className="panel stack">
        <h2>My Projects ({rows.length})</h2>
        <Table rows={rows} />
        <p className="muted">Read-only view. Rename, duplicate and drafts are still in the legacy dashboard (port 8501).</p>
      </section>
    </div>
  );
}