import { useState } from "react";
import { Scissors } from "lucide-react";
import { apiPost, fileUrl, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

export default function Repurpose() {
  const vids = useApi("/videos?limit=200");
  const [vid, setVid] = useState("");
  const info = useApi(vid ? "/videos/" + vid + "/repurpose" : "/health", [vid]);
  const [start, setStart] = useState("0");
  const [end, setEnd] = useState("45");
  const [mode, setMode] = useState("blur");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  if (vids.error) return <ErrorBox message={vids.error} hint="Check that the API is running on port 8001." />;
  if (vids.loading && !vids.data) return <Loading />;
  const longs = (vids.data || []).filter((v) => (v.duration || 0) >= 120 && v.status !== "failed");

  async function cut() {
    setBusy(true);
    setMsg("");
    try {
      const r = await apiPost("/videos/" + vid + "/repurpose", { start: Number(start), end: Number(end), mode });
      setMsg("Created " + r.name + " (" + r.size_mb + " MB)");
      info.reload();
    } catch (e) { setMsg("Error: " + e.message); }
    setBusy(false);
  }

  const d = vid && info.data && info.data.suggestions ? info.data : null;
  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row" style={{ gap: 12, alignItems: "center" }}>
          <Scissors size={18} />
          <select value={vid} onChange={(e) => { setVid(e.target.value); setMsg(""); }}>
            <option value="">Select a long video (2+ minutes)</option>
            {longs.map((v) => <option key={v.id} value={v.id}>#{v.id} {v.title || v.topic} ({Math.round(v.duration / 60)} min)</option>)}
          </select>
        </div>
        <div className="muted" style={{ marginTop: 8 }}>
          Clips are cut into 1080x1920 files inside the run folder. They are not added to the Videos list,
          so review each one and upload it yourself.
        </div>
      </div>
      {vid && info.error && <ErrorBox message={info.error} />}
      {vid && info.loading && !d && <Loading />}
      {d && (
        <>
          <div className="card" style={{ marginBottom: 16 }}>
            <strong>New Short</strong>
            <div className="muted">Video length {d.duration}s. Clip must be {d.min_seconds}-{d.max_seconds}s.</div>
            <div className="row" style={{ gap: 8, margin: "10px 0", flexWrap: "wrap" }}>
              {d.suggestions.map((s, i) => (
                <button key={i} className="btn" onClick={() => { setStart(String(s.start)); setEnd(String(s.end)); }}>
                  Suggestion {i + 1}: {s.start}s - {s.end}s
                </button>
              ))}
            </div>
            <div className="row" style={{ gap: 12, alignItems: "center", flexWrap: "wrap" }}>
              <label>Start (s) <input type="number" min="0" value={start} onChange={(e) => setStart(e.target.value)} /></label>
              <label>End (s) <input type="number" min="0" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
              <select value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="blur">Blur background (full frame)</option>
                <option value="crop">Center crop</option>
              </select>
              <button className="btn" disabled={busy} onClick={cut}>{busy ? "Cutting..." : "Cut Short"}</button>
            </div>
            {msg && <div style={{ marginTop: 8 }}>{msg}</div>}
            <div className="muted" style={{ marginTop: 8 }}>Suggestions are evenly spaced windows, not picked by content. Choose the best moments yourself.</div>
          </div>
          <div className="card">
            <strong>Clips ({d.clips.length})</strong>
            {d.clips.length === 0 && <div className="muted">No clips yet.</div>}
            <div className="row" style={{ gap: 16, flexWrap: "wrap", marginTop: 10 }}>
              {d.clips.map((c) => (
                <div key={c.name} style={{ width: 200 }}>
                  <video controls src={fileUrl("/videos/" + vid + "/repurpose/file/" + c.name)} style={{ width: "100%", borderRadius: 8 }} />
                  <div className="muted">{c.name}: {c.start}s-{c.end}s, {c.mode}, {c.size_mb} MB</div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}