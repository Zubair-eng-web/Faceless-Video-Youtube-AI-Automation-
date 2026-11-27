import { useState } from "react";
import { apiPost, fileUrl, useApi } from "../api.js";

export default function CreateStudio() {
  const vids = useApi("/videos?limit=200");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState("");
  const [prompt, setPrompt] = useState("");
  const [img, setImg] = useState(null);
  const [kind, setKind] = useState("description");
  const [topic, setTopic] = useState("");
  const [lang, setLang] = useState("English");
  const [text, setText] = useState(null);
  const [vid, setVid] = useState("");
  const [tt, setTt] = useState("");
  const [at, setAt] = useState(2);
  const [wide, setWide] = useState(true);
  const [thumb, setThumb] = useState(null);
  const videos = (vids.data || []).filter((v) => v.video_path || ["ready", "needs_review", "approved", "published", "scheduled"].includes(v.status));

  async function run(name, fn) {
    setBusy(name); setMsg(null);
    try { await fn(); } catch (e) { setMsg(e.message); }
    setBusy("");
  }
  return (
    <div className="stack">
      {msg && <div className="err-text">{msg}</div>}
      <section className="panel stack">
        <h2>Create image</h2>
        <textarea rows={2} placeholder="Describe the image" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
        <div className="row"><button className="btn primary" disabled={busy !== "" || prompt.trim().length < 3}
          onClick={() => run("img", async () => setImg(await apiPost("/create/image", { prompt })))}>{busy === "img" ? "Creating..." : "Create image (1 Gemini image request)"}</button></div>
        {img && <div className="stack"><img alt="" style={{ maxWidth: 420, borderRadius: 8 }} src={fileUrl("/create/file/" + img.name)} />
          <a className="btn" href={fileUrl("/create/file/" + img.name)} download={img.name}>Download</a>
          <div className="muted">{img.license}. Check Gemini terms before commercial use.</div></div>}
      </section>
      <section className="panel stack">
        <h2>Create content</h2>
        <div className="row">
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="description">YouTube description</option><option value="post">Social post</option><option value="script">Short script</option>
          </select>
          <input placeholder="Language" value={lang} onChange={(e) => setLang(e.target.value)} />
          <input className="grow" placeholder="Topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
          <button className="btn primary" disabled={busy !== "" || topic.trim().length < 3}
            onClick={() => run("txt", async () => setText(await apiPost("/create/content", { kind, topic, language: lang })))}>{busy === "txt" ? "Writing..." : "Write (1 Gemini request)"}</button>
        </div>
        {text && <><textarea rows={10} readOnly value={text.text} />
          <div className="row"><button className="btn" onClick={() => navigator.clipboard && navigator.clipboard.writeText(text.text)}>Copy</button>
            <span className="muted">AI text can contain errors. Read it before publishing.</span></div></>}
      </section>
      <section className="panel stack">
        <h2>Create thumbnail</h2>
        <div className="row">
          <select value={vid} onChange={(e) => setVid(e.target.value)}>
            <option value="">Pick a video</option>
            {videos.map((v) => <option key={v.id} value={v.id}>#{v.id} {v.title || v.topic}</option>)}
          </select>
          <input className="grow" placeholder="Thumbnail text (up to 8 words)" value={tt} onChange={(e) => setTt(e.target.value)} />
          <input type="number" min="0" step="0.5" style={{ width: 90 }} value={at} onChange={(e) => setAt(e.target.value)} title="Frame at second" />
          <label className="muted"><input type="checkbox" checked={wide} onChange={(e) => setWide(e.target.checked)} /> 16:9</label>
          <button className="btn primary" disabled={busy !== "" || !vid || !tt.trim()}
            onClick={() => run("th", async () => setThumb(await apiPost("/create/thumbnail", { video_id: Number(vid), text: tt, at_seconds: Number(at), wide })))}>{busy === "th" ? "Creating..." : "Create thumbnail (free)"}</button>
        </div>
        {thumb && <div className="stack"><img alt="" style={{ maxWidth: 480, borderRadius: 8 }} src={fileUrl("/create/file/" + thumb.name)} />
          <a className="btn" href={fileUrl("/create/file/" + thumb.name)} download={thumb.name}>Download</a>
          <div className="muted">{thumb.size[0]}x{thumb.size[1]} | {thumb.size_kb} KB | {thumb.method}</div></div>}
        <div className="muted">The file is saved in output/create. It is not applied to the video automatically; upload it from YouTube Studio or use Thumbnail A/B.</div>
      </section>
    </div>
  );
}