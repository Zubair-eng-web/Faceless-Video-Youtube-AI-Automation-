import { useState } from "react";
import { apiGet, useApi } from "../api.js";
import { ErrorBox, Loading, Meter } from "../ui.jsx";

export function safeEntries(obj) {
  return Object.entries(obj || {}).filter(([k]) => !/key|token|secret|password/i.test(k));
}

export function buildReport(parts) {
  return JSON.stringify({ generated_at: new Date().toISOString(), ...parts }, null, 2);
}

function download(text) {
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "diagnostic_report.json";
  a.click();
  URL.revokeObjectURL(url);
}

function Check({ label, ok, detail }) {
  return (
    <div className="panel check-card">
      <span className={"dot " + (ok ? "ok" : "bad")} />
      <div className="grow"><div className="title">{label}</div><div className="muted">{detail}</div></div>
    </div>
  );
}

export default function Health() {
  const api = useApi("/health");
  const sys = useApi("/system/health");
  const gem = useApi("/settings/gemini");
  const pub = useApi("/publishing");
  const [live, setLive] = useState(null);
  const [msg, setMsg] = useState("");
  if (sys.error) return <ErrorBox message={sys.error} hint="Is the API server running? Restart the API to load the new route." />;
  if (sys.loading && !sys.data) return <Loading />;
  const s = sys.data;
  const jobs = s.jobs || {};
  const gemData = live || gem.data;

  async function testGemini() {
    setMsg("Checking Gemini...");
    try { setLive(await apiGet("/settings/gemini?force=true")); setMsg(""); }
    catch (e) { setMsg(e.message); }
  }
  function report() {
    download(buildReport({
      api: api.data || null, ffmpeg: s.ffmpeg, ffprobe: s.ffprobe, database: s.database, telegram: s.telegram,
      jobs, recent_errors: s.recent_errors, publishing: pub.data || null,
      gemini: Object.fromEntries(safeEntries(gemData)),
    }));
  }
  return (
    <div className="stack">
      <div className="row">
        <button className="btn" onClick={() => { api.reload(); sys.reload(); gem.reload(); pub.reload(); }}>Refresh</button>
        <button className="btn" onClick={testGemini}>Gemini connection test</button>
        <button className="btn primary" onClick={report}>Diagnostic report download</button>
        {msg && <span className="muted">{msg}</span>}
      </div>
      <div className="checks">
        <Check label="FastAPI" ok={!!api.data} detail={api.data ? "online" : "no response"} />
        <Check label="Database" ok={s.database.ok} detail={s.database.detail} />
        <Check label="FFmpeg" ok={s.ffmpeg.ok} detail={s.ffmpeg.detail} />
        <Check label="ffprobe" ok={s.ffprobe.ok} detail={s.ffprobe.detail} />
        <Check label="Telegram alerts" ok={s.telegram.configured} detail={s.telegram.configured ? "configured" : "not configured (optional)"} />
      </div>
      <div className="cols">
        <section className="panel stack">
          <h2>Resources</h2>
          <Meter label="CPU" value={jobs.cpu_percent} />
          <Meter label="Memory" value={jobs.memory_percent} />
          <div className="muted">Disk free: {jobs.disk_free_gb ?? "-"} GB (minimum {jobs.min_free_disk_gb ?? "-"} GB required)</div>
          {jobs.psutil === false && <div className="muted">psutil is not installed, so CPU and memory are unavailable.</div>}
          {(jobs.problems || []).map((p, i) => <div key={i} className="err-text">{p}</div>)}
          <div className="muted">AI job: {jobs.busy ? "running (video #" + jobs.active_video_id + ")" : "none"}</div>
        </section>
        <section className="panel stack">
          <h2>Gemini and publishing</h2>
          {gemData ? safeEntries(gemData).map(([k, v]) => (
            <div key={k} className="row"><span className="muted grow">{k}</span><span>{typeof v === "object" ? JSON.stringify(v) : String(v)}</span></div>
          )) : <div className="muted">Gemini status not found.</div>}
          {pub.data && <div className="muted">Auto publish: {pub.data.auto_publish ? "ON" : "OFF"} | privacy: {pub.data.privacy} | today: {pub.data.published_today}/{pub.data.daily_limit}</div>}
        </section>
      </div>
      <section className="panel stack">
        <h2>Recent errors (failed videos)</h2>
        {s.recent_errors.length === 0 ? <div className="muted">No failed videos.</div> : (
          <ul className="list">
            {s.recent_errors.map((e) => (
              <li key={e.id}><div className="grow"><div className="title">#{e.id} {e.title || ""}</div>
                <div className="err-text">{(e.error || "").slice(0, 220)}</div></div>
                <span className="muted">{(e.updated_at || "").slice(0, 16)}</span></li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}