import { useState } from "react";
import { apiSend, fileUrl, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

export function humanSize(n) {
  let v = Number(n) || 0;
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (v >= 1024 && i < 3) { v /= 1024; i++; }
  return (i === 0 ? String(Math.round(v)) : v.toFixed(1)) + " " + units[i];
}

export function previewKind(item) {
  return item && ["image", "audio", "video"].includes(item.kind) ? item.kind : "none";
}

export function assetUrl(path) {
  return fileUrl("/assets/file?path=" + encodeURIComponent(path));
}

export function buildQuery(f, nonce) {
  const p = new URLSearchParams();
  if (f.q.trim()) p.set("q", f.q.trim());
  if (f.kind) p.set("kind", f.kind);
  if (f.source) p.set("source", f.source);
  if (f.lic) p.set("licensed", f.lic);
  p.set("limit", "100");
  if (nonce > 0) { p.set("refresh", "true"); p.set("n", String(nonce)); }
  return "/assets?" + p.toString();
}

function Preview({ item, loadVideo, onLoadVideo }) {
  const kind = previewKind(item);
  if (kind === "image") return <img className="preview" alt="" src={assetUrl(item.path)} />;
  if (kind === "audio") return <audio controls src={assetUrl(item.path)} />;
  if (kind === "video") {
    return loadVideo
      ? <video className="player" controls src={assetUrl(item.path)} />
      : <button className="btn" onClick={onLoadVideo}>Load video preview (can be large)</button>;
  }
  return <div className="muted">No preview for this file type.</div>;
}

export default function Assets() {
  const [f, setF] = useState({ q: "", kind: "", source: "", lic: "" });
  const [applied, setApplied] = useState({ q: "", kind: "", source: "", lic: "" });
  const [nonce, setNonce] = useState(0);
  const [sel, setSel] = useState(null);
  const [vid, setVid] = useState("");
  const [dupes, setDupes] = useState(null);
  const [clean, setClean] = useState(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState(null);
  const { data, error, loading, reload } = useApi(buildQuery(applied, nonce));
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const search = () => setApplied({ ...f });

  async function scan() {
    setBusy("dupes");
    try { setDupes(await apiSend("GET", "/assets/duplicates")); setMsg(null); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy("");
  }
  async function previewClean() {
    try { setClean(await apiSend("POST", "/jobs/cleanup?dry_run=true", {})); setMsg(null); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function runClean() {
    if (!window.confirm("Delete " + clean.files + " temp files and " + clean.dirs + " temp folders (" + clean.mb + " MB)? This cannot be undone.")) return;
    try {
      const r = await apiSend("POST", "/jobs/cleanup?dry_run=false", {});
      setMsg({ ok: true, text: "Deleted " + r.files + " files and " + r.dirs + " folders (" + r.mb + " MB)." });
      setClean(null); setNonce((n) => n + 1);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function removeLibrary() {
    if (!window.confirm("Remove '" + sel.name + "' from the library? The file is deleted too.")) return;
    try {
      await apiSend("DELETE", "/library/assets/" + sel.ref);
      setMsg({ ok: true, text: "Removed from library." });
      setSel(null); setNonce((n) => n + 1);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  if (error) return <ErrorBox message={error} hint="Is the API server running? Restart it to load the new /assets routes." />;
  const u = data && data.usage;
  const items = (data && data.items) || [];
  return (
    <div className="stack">
      {u && (
        <div className="metrics">
          <div className="metric"><div className="metric-value">{u.count}</div><div className="metric-label">Total assets</div></div>
          <div className="metric"><div className="metric-value">{u.human}</div><div className="metric-label">Storage used</div></div>
          <div className="metric"><div className="metric-value">{u.unlicensed}</div><div className="metric-label">Unknown / unverified license</div></div>
        </div>
      )}
      <section className="panel stack">
        <div className="form">
          <label className="field">Search<input value={f.q} onChange={set("q")} onKeyDown={(e) => e.key === "Enter" && search()} placeholder="name, path or license" /></label>
          <label className="field">Type<select value={f.kind} onChange={set("kind")}>
            <option value="">All</option><option>video</option><option>image</option><option>audio</option></select></label>
          <label className="field">Source<select value={f.source} onChange={set("source")}>
            <option value="">All</option><option>library</option><option>run</option><option>music</option></select></label>
          <label className="field">License<select value={f.lic} onChange={set("lic")}>
            <option value="">All</option><option value="true">Licensed</option><option value="false">Unknown / unverified</option></select></label>
        </div>
        <div className="row">
          <button className="btn primary" onClick={search}>Search</button>
          <button className="btn" onClick={() => setNonce((n) => n + 1)}>Rescan</button>
          <span className="muted">{data ? "Showing " + data.shown + " of " + data.total + " indexed assets" : ""}</span>
        </div>
      </section>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      {loading && !data ? <Loading /> : items.length === 0 ? <div className="empty">No assets found.</div> : (
        <div className="cols">
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Name</th><th>Type</th><th>Source</th><th>Size</th><th>License</th></tr></thead>
              <tbody>
                {items.map((it) => (
                  <tr key={it.path} className={sel && sel.path === it.path ? "sel" : ""} onClick={() => { setSel(it); setVid(""); }} style={{ cursor: "pointer" }}>
                    <td>{it.name}</td><td>{it.kind}</td><td>{it.source}</td><td>{it.human}</td>
                    <td>{it.licensed ? "ok" : "unknown"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <section className="panel stack">
            <h2>Preview and license</h2>
            {!sel ? <div className="muted">Select an asset to preview it.</div> : (
              <>
                <div className="title">{sel.name}</div>
                <div className="muted">{sel.source} / {sel.kind} | {sel.human}</div>
                <Preview item={sel} loadVideo={vid === sel.path} onLoadVideo={() => setVid(sel.path)} />
                <div><strong>License / attribution:</strong> {sel.license}</div>
                {sel.ref && <div className="muted">Reference: {String(sel.ref)}</div>}
                <pre className="small">{sel.path}</pre>
                {sel.source === "library" && sel.ref != null && <button className="btn" onClick={removeLibrary}>Remove from library</button>}
              </>
            )}
          </section>
        </div>
      )}
      <div className="cols">
        <section className="panel stack">
          <h2>Duplicate detection</h2>
          <div className="muted">Report only. Files are matched by size, then confirmed by SHA-256 (up to 300 files per scan). Nothing is deleted, because run folders reference their clips.</div>
          <div className="row"><button className="btn" disabled={busy === "dupes"} onClick={scan}>{busy === "dupes" ? "Scanning..." : "Scan for duplicates"}</button></div>
          {dupes && (dupes.groups.length === 0 ? <div className="ok-text">No duplicates found ({dupes.checked} files checked).</div> : (
            <div className="stack">
              <div className="muted">{dupes.groups.length} groups, {humanSize(dupes.wasted)} duplicated{dupes.truncated ? " (scan limit reached, more may exist)" : ""}</div>
              {dupes.groups.slice(0, 20).map((g) => (
                <details key={g.hash}><summary>{humanSize(g.size)} x {g.paths.length}</summary><pre className="small">{g.paths.join("\n")}</pre></details>
              ))}
            </div>
          ))}
        </section>
        <section className="panel stack">
          <h2>Safe cleanup</h2>
          <div className="muted">Removes only old temporary files (.tmp, .part, .partial) and tmp folders inside output and cache. Real assets, library files and music are never touched. Preview first.</div>
          <div className="row"><button className="btn" onClick={previewClean}>Preview cleanup</button>
            {clean && clean.files + clean.dirs > 0 && <button className="btn primary" onClick={runClean}>Delete these files</button>}</div>
          {clean && (clean.files + clean.dirs === 0 ? <div className="ok-text">Nothing to clean.</div> : (
            <div className="stack"><div className="muted">{clean.files} files, {clean.dirs} folders, {clean.mb} MB</div>
              <pre className="small">{(clean.paths || []).join("\n")}</pre></div>
          ))}
        </section>
      </div>
    </div>
  );
}