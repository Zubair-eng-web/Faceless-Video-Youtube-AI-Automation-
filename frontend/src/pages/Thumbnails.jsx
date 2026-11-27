import { useState } from "react";
import { useApi, fileUrl } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import DeleteButton from "../DeleteButton.jsx";

const HAS = ["ready", "needs_review", "approved", "scheduled", "publishing", "published"];

export default function Thumbnails() {
  const v = useApi("/videos?limit=200");
  const [msg, setMsg] = useState(null);
  if (v.error) return <ErrorBox message={v.error} hint="Is the API server running? (port 8001)" />;
  if (v.loading && !v.data) return <Loading />;
  const rows = (v.data || []).filter((x) => HAS.includes(x.status));
  return (
    <div className="stack">
      <div className="row"><button className="btn" onClick={v.reload}>Refresh</button><span className="muted">{rows.length} thumbnails</span></div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      {rows.length === 0 ? <div className="muted">No videos with thumbnails yet.</div> : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 16 }}>
          {rows.map((x) => {
            const src = fileUrl("/videos/" + x.id + "/thumbnail");
            return (
              <section key={x.id} className="panel stack">
                <img src={src} alt={"Thumbnail " + x.id} style={{ width: "100%", borderRadius: 8 }} loading="lazy" />
                <div className="title">#{x.id} {x.title || x.topic || ""}</div>
                <div className="row"><Badge status={x.status} />
                  <a className="btn" href={src} download={"thumbnail_" + x.id + ".jpg"}>Download</a>
                  <DeleteButton id={x.id} label="Delete video" onDone={(id) => { setMsg({ ok: true, text: "Video #" + id + " deleted." }); v.reload(); }}
                                onError={(t) => setMsg({ ok: false, text: t })} /></div>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}