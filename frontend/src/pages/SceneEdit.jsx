import { useEffect, useRef, useState } from "react";
import { apiGet, apiPost, fileUrl } from "../api.js";

function sceneText(s) {
  return s.narration || s.text || s.voiceover || s.script || s.description || "";
}

function toBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(",")[1]);
    r.onerror = () => reject(new Error("File read nahi hui"));
    r.readAsDataURL(file);
  });
}

export default function SceneEdit() {
  const [videos, setVideos] = useState([]);
  const [vid, setVid] = useState("");
  const [data, setData] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [rep, setRep] = useState({ number: 1, license: "", author: "", owner: false, file: null });
  const timer = useRef(null);

  useEffect(() => {
    apiGet("/videos").then((r) => {
      const list = Array.isArray(r) ? r : r.videos || [];
      setVideos(list.filter((v) => v.run_dir || v.status));
    }).catch((e) => setErr(e.message));
    return () => clearInterval(timer.current);
  }, []);

  function show(e) { setErr(e.message || String(e)); setMsg(""); }

  async function load(id = vid) {
    if (!id) return;
    setErr("");
    try { setData(await apiGet("/videos/" + id + "/scenes")); } catch (e) { setData(null); show(e); }
  }

  useEffect(() => { setData(null); setMsg(""); if (vid) load(vid); /* eslint-disable-next-line */ }, [vid]);

  useEffect(() => {
    clearInterval(timer.current);
    if (data && data.job && data.job.state === "running") {
      timer.current = setInterval(() => load(), 4000);
    }
    return () => clearInterval(timer.current);
    // eslint-disable-next-line
  }, [data && data.job && data.job.state]);

  async function act(path, body, okMsg) {
    setBusy(true); setErr(""); setMsg("");
    try {
      const r = await apiPost("/videos/" + vid + "/scenes/" + path, body);
      if (r.scenes) setData(r);
      setMsg(r.warning ? okMsg + " Warning: " + r.warning : okMsg);
      if (path === "render") await load();
    } catch (e) { show(e); }
    setBusy(false);
  }

  async function replaceClip() {
    if (!rep.file) { setErr("Pehle file chunein"); return; }
    setBusy(true); setErr(""); setMsg("");
    try {
      const data_base64 = await toBase64(rep.file);
      const r = await apiPost("/videos/" + vid + "/scenes/replace-clip", {
        number: Number(rep.number), filename: rep.file.name, data_base64,
        license: rep.license, owner_confirmed: rep.owner, author: rep.author,
      });
      setData(r);
      setMsg(r.warning ? "Clip replaced. Warning: " + r.warning : "Clip replaced.");
    } catch (e) { show(e); }
    setBusy(false);
  }

  const running = data && data.job && data.job.state === "running";
  const s = data ? data.settings : null;

  return (
    <div>
      <div className="card" style={{ padding: 16, marginBottom: 16 }}>
        <label>Short video{" "}
          <select value={vid} onChange={(e) => setVid(e.target.value)}>
            <option value="">Choose a video</option>
            {videos.map((v) => <option key={v.id} value={v.id}>#{v.id} {v.title || v.topic || "Untitled"} ({v.status})</option>)}
          </select>
        </label>
        <p style={{ opacity: 0.7, marginTop: 8 }}>
          Only Short runs with storyboard.json can be edited. Every edit makes a backup and removes the voiceover so it is regenerated on render. Scene length comes from the voiceover; change the narration text to change it.
        </p>
        {err && <p style={{ color: "#C0392B" }}>{err}</p>}
        {msg && <p style={{ color: "#16A36A" }}>{msg}</p>}
      </div>

      {data && (
        <>
          <div className="card" style={{ padding: 16, marginBottom: 16 }}>
            <h3>Scenes ({data.scenes.length})</h3>
            {data.scenes.map((sc, i) => {
              const clip = data.clips.find((c) => c.scene_number === sc.number);
              return (
                <div key={i} style={{ display: "flex", gap: 8, alignItems: "center", padding: "8px 0", borderBottom: "1px solid #eee" }}>
                  <b style={{ width: 28 }}>{sc.number}</b>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{sceneText(sc)}</div>
                    <small style={{ opacity: 0.65 }}>{clip ? clip.provider + " | " + (clip.license || "no license") + " | " + clip.path : "no clip"}</small>
                  </div>
                  <button disabled={busy || running || i === 0} onClick={() => act("move", { number: sc.number, position: sc.number - 1 }, "Moved up.")}>Up</button>
                  <button disabled={busy || running || i === data.scenes.length - 1} onClick={() => act("move", { number: sc.number, position: sc.number + 1 }, "Moved down.")}>Down</button>
                  <button disabled={busy || running} onClick={() => act("duplicate", { number: sc.number }, "Scene duplicated.")}>Duplicate</button>
                  <button disabled={busy || running || data.scenes.length <= 1}
                    onClick={() => { if (window.confirm("Delete scene " + sc.number + "?")) act("delete", { number: sc.number }, "Scene deleted."); }}>Delete</button>
                </div>
              );
            })}
          </div>

          <div className="card" style={{ padding: 16, marginBottom: 16 }}>
            <h3>Replace a clip with your own file</h3>
            <p style={{ opacity: 0.7 }}>Video (mp4, mov, webm, mkv) or image (jpg, png, webp), up to 100 MB.</p>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              <label>Scene <input type="number" min="1" style={{ width: 60 }} value={rep.number} onChange={(e) => setRep({ ...rep, number: e.target.value })} /></label>
              <input type="file" accept=".mp4,.mov,.webm,.mkv,.jpg,.jpeg,.png,.webp" onChange={(e) => setRep({ ...rep, file: e.target.files[0] || null })} />
              <input placeholder="License (e.g. own work, CC0)" value={rep.license} onChange={(e) => setRep({ ...rep, license: e.target.value })} />
              <input placeholder="Author (optional)" value={rep.author} onChange={(e) => setRep({ ...rep, author: e.target.value })} />
              <label><input type="checkbox" checked={rep.owner} onChange={(e) => setRep({ ...rep, owner: e.target.checked })} /> I own this file or have written permission</label>
              <button disabled={busy || running || !rep.owner} onClick={replaceClip}>Replace clip</button>
            </div>
            <div style={{ marginTop: 12 }}>
              Swap clips of scenes{" "}
              <SwapRow max={data.scenes.length} disabled={busy || running} onSwap={(a, b) => act("swap", { a, b }, "Clips swapped.")} />
            </div>
          </div>

          <div className="card" style={{ padding: 16, marginBottom: 16 }}>
            <h3>Render settings</h3>
            <div style={{ display: "flex", gap: 16, flexWrap: "wrap", alignItems: "center" }}>
              <label>Transition type{" "}
                <select value={s.transition_type} disabled={busy || running} onChange={(e) => act("settings", { transition_type: e.target.value }, "Saved.")}>
                  {data.transition_types.map((t) => <option key={t}>{t}</option>)}
                </select>
              </label>
              <label>Transition seconds (0.1-1.0){" "}
                <input type="number" step="0.1" min="0.1" max="1" style={{ width: 70 }} defaultValue={s.transition} key={"t" + s.transition}
                  onBlur={(e) => Number(e.target.value) !== s.transition && act("settings", { transition: Number(e.target.value) }, "Saved.")} />
              </label>
              <label>Music volume (0-1, empty = default){" "}
                <input type="number" step="0.05" min="0" max="1" style={{ width: 70 }} defaultValue={s.music_volume === null ? "" : s.music_volume} key={"m" + s.music_volume}
                  onBlur={(e) => act("settings", { music_volume: e.target.value === "" ? null : Number(e.target.value) }, "Saved.")} />
              </label>
              <label><input type="checkbox" checked={s.duck} disabled={busy || running} onChange={(e) => act("settings", { duck: e.target.checked }, "Saved.")} /> Duck music under voice</label>
              <label><input type="checkbox" checked={s.sfx} disabled={busy || running} onChange={(e) => act("settings", { sfx: e.target.checked }, "Saved.")} /> Sound effects</label>
            </div>
          </div>

          <div className="card" style={{ padding: 16 }}>
            <h3>Render</h3>
            <p>Status: <b>{data.job.state}</b> {data.job.message}</p>
            <button disabled={busy || running}
              onClick={() => { if (window.confirm("Re-render this video? The voiceover is regenerated (uses Edge TTS).")) act("render", {}, "Render started."); }}>
              {running ? "Rendering..." : "Re-render video"}
            </button>
            {data.job.state === "done" && (
              <video controls style={{ display: "block", marginTop: 12, maxHeight: 420 }} src={fileUrl("/videos/" + vid + "/file?t=" + Date.now())} />
            )}
          </div>
        </>
      )}
    </div>
  );
}

function SwapRow({ max, disabled, onSwap }) {
  const [a, setA] = useState(1);
  const [b, setB] = useState(2);
  return (
    <span>
      <input type="number" min="1" max={max} style={{ width: 55 }} value={a} onChange={(e) => setA(Number(e.target.value))} /> and{" "}
      <input type="number" min="1" max={max} style={{ width: 55 }} value={b} onChange={(e) => setB(Number(e.target.value))} />{" "}
      <button disabled={disabled || a === b} onClick={() => onSwap(a, b)}>Swap</button>
    </span>
  );
}
