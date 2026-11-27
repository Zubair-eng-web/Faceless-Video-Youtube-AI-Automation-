import { useMemo, useState } from "react";
import { useApi, fileUrl } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import DeleteButton from "../DeleteButton.jsx";
import PublishButton from "../PublishButton.jsx";

const NO_THUMB = ["queued", "generating", "failed"];
const NO_PLAY = ["queued", "generating", "failed", "publishing"];
const STATUSES = ["ready", "needs_review", "approved", "scheduled", "published", "failed", "rejected"];

const kind = (v) => ((v.duration || 0) <= 90 ? "Short" : "Long");
const mins = (v) => ((v.duration || 0) / 60).toFixed(1) + " min";

export default function Videos() {
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(null);
  const { data, error, loading, reload } = useApi("/videos?limit=200" + (status ? "&status=" + status : ""));
  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (data || []).filter((v) => !needle || ((v.title || "") + " " + (v.topic || "")).toLowerCase().includes(needle));
  }, [data, q]);
  if (error) return <ErrorBox message={error} hint="Is the API server running? (port 8001)" />;
  return (
    <div className="stack">
      <div className="row">
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <input placeholder="Search title or topic" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn" onClick={reload}>Refresh</button>
        <span className="muted">{shown.length} videos</span>
      </div>
      {loading ? <Loading /> : shown.length === 0 ? (
        <div className="empty">No videos found.</div>
      ) : (
        <div className="grid">
          {shown.map((v) => (
            <article className="card" key={v.id}>
              <div className="thumb">
                {NO_THUMB.includes(v.status) ? <span className="muted">No thumbnail yet</span>
                  : <img loading="lazy" alt="" src={fileUrl("/videos/" + v.id + "/thumbnail")} />}
              </div>
              <div className="card-body">
                <div className="title">{v.title || v.topic || "Untitled"}</div>
                <div className="row"><Badge status={v.status} /><span className="muted">{kind(v)} | {mins(v)}</span></div>
                {v.error && <div className="err-text">{v.error.slice(0, 120)}</div>}
                <div className="row">
                  <button className="btn primary" disabled={NO_PLAY.includes(v.status)} onClick={() => setOpen(v)}>Watch</button>
                  <a className={"btn" + (NO_PLAY.includes(v.status) ? " disabled" : "")} href={fileUrl("/videos/" + v.id + "/download")}>Download</a> <PublishButton video={v} onDone={reload} /> <DeleteButton id={v.id} onDone={reload} />
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
      {open && (
        <div className="modal" onClick={() => setOpen(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="row"><strong className="grow">{open.title || open.topic}</strong>
              <button className="btn" onClick={() => setOpen(null)}>Close</button></div>
            <video controls autoPlay src={fileUrl("/videos/" + open.id + "/file")} />
          </div>
        </div>
      )}
    </div>
  );
}