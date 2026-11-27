import { useState } from "react";
import { apiPost, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

export default function Variations() {
  const ch = useApi("/channels");
  const [channelId, setChannelId] = useState("");
  const [topic, setTopic] = useState("");
  const [langs, setLangs] = useState("English, Spanish");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  if (ch.error) return <ErrorBox message={ch.error} hint="Is the API server running? (port 8001)" />;
  if (ch.loading && !ch.data) return <Loading />;
  const channels = ch.data || [];
  const list = langs.split(",").map((x) => x.trim()).filter(Boolean);
  const bad = !channelId || topic.trim().length < 3 || list.length < 1 || list.length > 5;
  async function go() {
    setBusy(true); setMsg(null);
    try {
      const r = await apiPost("/channels/" + channelId + "/variations", { topic: topic.trim(), languages: list });
      setMsg({ ok: true, text: ((r.videos || []).length || list.length) + " videos queued. Follow them in Production." });
    } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  return (
    <div className="stack">
      <section className="panel stack">
        <h2>One topic, many languages</h2>
        <p className="muted">Each language becomes its own video, built one after another (about 3 Gemini requests per video).</p>
        {channels.length === 0 ? <div className="muted">Create a channel first (Channels page).</div> : (
          <>
            <select value={channelId} onChange={(e) => setChannelId(e.target.value)}>
              <option value="">Select channel</option>
              {channels.map((c) => <option key={c.id} value={c.id}>{c.id} - {c.name}</option>)}
            </select>
            <input placeholder="Topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
            <input placeholder="Languages (comma separated, max 5)" value={langs} onChange={(e) => setLangs(e.target.value)} />
            <div className="row"><button className="btn primary" disabled={bad || busy} onClick={go}>{busy ? "Queuing..." : "Create variations"}</button></div>
          </>
        )}
        {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      </section>
    </div>
  );
}