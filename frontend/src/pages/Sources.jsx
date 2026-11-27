import { useState } from "react";
import { apiGet, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

export function safeLink(u) {
  return /^https?:\/\//i.test(String(u || ""));
}

export default function Sources() {
  const vids = useApi("/videos?limit=200");
  const lic = useApi("/assets?licensed=false&limit=100");
  const [doc, setDoc] = useState(null);
  const [msg, setMsg] = useState(null);
  if (vids.error) return <ErrorBox message={vids.error} hint="Is the API server running? (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;
  const rows = (vids.data || []).filter((v) => v.run_dir);

  async function open(id) {
    setMsg(null); setDoc(null);
    try { setDoc({ id, ...(await apiGet("/videos/" + id + "/documentary")) }); }
    catch (e) { setMsg(e.status === 404 ? "Video #" + id + " is not a documentary, so it has no sources report." : e.message); }
  }
  const s = doc && doc.sources;
  return (
    <div className="stack">
      {msg && <div className="muted">{msg}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Videos ({rows.length})</h2>
          <ul className="list">{rows.map((v) => (
            <li key={v.id}><div className="grow title">#{v.id} {v.title || v.topic || ""}</div><Badge status={v.status} />
              <button className="btn" onClick={() => open(v.id)}>Sources</button></li>))}</ul>
        </section>
        <section className="panel stack">
          <h2>{doc ? "Sources for #" + doc.id : "Documentary sources"}</h2>
          {!s ? <div className="muted">Pick a documentary video. Other videos have no sources report.</div> : !s.available ? (
            <div className="muted">No research file found. {(s.warnings || []).join(" ")}</div>
          ) : (
            <>
              <div className="muted">Template: {doc.template} | Grounded in web search: {s.grounded ? "yes" : "no"}</div>
              {!s.grounded && <div className="err-text">Facts were not verified against web sources. Check them manually before publishing.</div>}
              <strong>Links ({s.links.length})</strong>
              {s.links.length === 0 ? <div className="err-text">No source links were recorded.</div> : s.links.map((u, i) => (
                <div key={i}>{safeLink(u) ? <a href={u} target="_blank" rel="noreferrer noopener">{u}</a> : <span>{String(u)}</span>}</div>))}
              <strong>Publishers</strong>
              <div className="muted">{s.publishers.join(", ") || "none recorded"}</div>
              {(s.warnings || []).map((w, i) => <div key={i} className="muted">{w}</div>)}
            </>
          )}
        </section>
      </div>
      <section className="panel stack">
        <h2>Assets without a known license</h2>
        {lic.error ? <div className="muted">Asset list unavailable.</div> : !lic.data ? <div className="muted">Loading...</div> : (
          <>
            <div className="muted">{lic.data.usage ? lic.data.usage.unlicensed : 0} of {lic.data.total} assets have an unknown or unverified license. Showing {lic.data.shown}.</div>
            <ul className="list">{lic.data.items.map((a, i) => (
              <li key={i}><div className="grow"><div className="title">{a.name}</div><div className="muted">{a.kind} | {a.source} | {a.human}</div></div>
                <span className="muted">{a.license}</span></li>))}</ul>
            <div className="muted">Check these before monetizing. Edge TTS audio shows as UNVERIFIED by design.</div>
          </>
        )}
      </section>
    </div>
  );
}