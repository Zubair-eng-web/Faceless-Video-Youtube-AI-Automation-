import { useEffect, useState } from "react";
import { apiPost, apiSend, useApi } from "../api.js";
import { Badge, ErrorBox, Loading, Meter } from "../ui.jsx";

const STATUS_NOTE = { queued: "waiting", paused: "paused", running: "running", done: "finished", failed: "failed", cancelled: "cancelled" };

export default function Queue() {
  const q = useApi("/queue");
  const ch = useApi("/channels");
  const [msg, setMsg] = useState(null);
  const [form, setForm] = useState({ kind: "short", topic: "", channel_id: "", language: "English", seconds: 40, minutes: 10 });
  const [logs, setLogs] = useState(null);
  const jobs = (q.data && q.data.jobs) || [];
  const busy = jobs.some((j) => ["queued", "running"].includes(j.status));
  useEffect(() => {
    const t = setInterval(q.reload, busy ? 4000 : 20000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busy]);
  if (q.error) return <ErrorBox message={q.error} hint="Is the API server running? Restart it after this update (port 8001)" />;
  if (q.loading && !q.data) return <Loading />;
  const sum = q.data.summary || {};
  const res = q.data.resources || {};
  async function act(id, action) {
    try { await apiSend("POST", "/queue/" + id + "/" + action, {}); setMsg({ ok: true, text: "Job #" + id + ": " + action }); q.reload(); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function add() {
    try {
      await apiPost("/queue", { kind: form.kind, topic: form.topic, channel_id: form.channel_id ? Number(form.channel_id) : null,
        language: form.language, seconds: Number(form.seconds), minutes: Number(form.minutes || 10) });
      setMsg({ ok: true, text: "Job added to the queue." }); setForm({ ...form, topic: "" }); q.reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function showLogs(id) {
    try { const r = await apiSend("GET", "/queue/" + id + "/logs"); setLogs({ id, rows: r.logs }); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="row">
        <button className="btn" onClick={q.reload}>Refresh</button>
        <span className="muted">Concurrency: {q.data.concurrency} | Auto-retries: {q.data.max_retries}</span>
        {Object.keys(sum).map((k) => <span key={k} className="muted">{STATUS_NOTE[k] || k}: {sum[k]}</span>)}
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Add job</h2>
          <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
            <option value="short">Short video</option><option value="long">Long video</option>
          </select>
          <input placeholder="Topic (optional if a channel is chosen)" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} />
          <select value={form.channel_id} onChange={(e) => setForm({ ...form, channel_id: e.target.value })}>
            <option value="">(no channel)</option>
            {((ch.data) || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          {form.kind === "long" ? <input type="number" min="3" max="20" step="0.5" value={form.minutes} onChange={(e) => setForm({ ...form, minutes: e.target.value })} /> : <input type="number" min="15" max="90" value={form.seconds} onChange={(e) => setForm({ ...form, seconds: e.target.value })} />}
          <div className="row"><button className="btn primary" disabled={form.kind === "long" ? form.topic.trim().length < 3 : (!form.topic.trim() && !form.channel_id)} onClick={add}>Add to queue</button></div>
          <p className="muted">Only one heavy render runs at a time. Pause works on waiting jobs; a running render can only be cancelled.</p>
        </section>
        <section className="panel stack">
          <h2>Resources</h2>
          <Meter label="CPU" value={res.cpu_percent} />
          <Meter label="Memory" value={res.memory_percent} />
          <div className="muted">Disk free: {res.disk_free_gb ?? "-"} GB</div>
          {(res.problems || []).map((p, i) => <div key={i} className="err-text">{p}</div>)}
        </section>
      </div>
      <section className="panel stack">
        <h2>Jobs ({jobs.length})</h2>
        {jobs.length === 0 ? <div className="muted">Queue is empty.</div> : (
          <ul className="list">
            {jobs.map((j) => (
              <li key={j.id}>
                <div className="grow">
                  <div className="title">#{j.id} {j.kind}: {j.topic || "(auto topic)"}</div>
                  <div className="muted">attempt {j.attempts}/{j.max_retries + 1}{j.error ? " | " + j.error : ""}</div>
                  <div className="bar"><div style={{ width: (j.progress || 0) + "%" }} /></div>
                </div>
                <Badge status={j.status} />
                {j.status === "queued" && <button className="btn" onClick={() => act(j.id, "pause")}>Pause</button>}
                {j.status === "paused" && <button className="btn" onClick={() => act(j.id, "resume")}>Resume</button>}
                {["queued", "paused", "running"].includes(j.status) && <button className="btn" onClick={() => act(j.id, "cancel")}>Cancel</button>}
                {["failed", "cancelled"].includes(j.status) && <button className="btn primary" onClick={() => act(j.id, "retry")}>Retry</button>}
                <button className="btn" onClick={() => showLogs(j.id)}>Logs</button>
              </li>
            ))}
          </ul>
        )}
      </section>
      {logs && (
        <section className="panel stack">
          <h2>Logs for job #{logs.id}</h2>
          <pre className="small">{logs.rows.map((r) => r.ts + " [" + r.level + "] " + r.message).join("\n") || "No logs."}</pre>
          <div className="row"><button className="btn" onClick={() => setLogs(null)}>Close</button></div>
        </section>
      )}
    </div>
  );
}