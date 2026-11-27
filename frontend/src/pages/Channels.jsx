import { useState } from "react";
import { apiGet, apiSend, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

const LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"];
const POSITIONS = ["top-left", "top-right", "bottom-left", "bottom-right", "center"];

export function validTime(v) {
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(String(v || ""));
}

export function scheduleSummary(s) {
  if (!s || !s.daily_videos) return "Auto production off";
  return "Daily " + s.daily_videos + " videos, " + s.produce_at + ", " + s.video_seconds + " seconds";
}

function Msg({ msg }) {
  if (!msg) return null;
  return <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>;
}

function Schedule({ channel, sched, onDone }) {
  const s = sched || { daily_videos: 0, produce_at: "09:00", video_seconds: 40, produced_today: 0, failed_today: 0 };
  const [f, setF] = useState({ daily: s.daily_videos, at: s.produce_at, secs: s.video_seconds });
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const bad = !validTime(f.at) ? "Enter time as HH:MM (e.g. 09:00)" : null;
  async function save() {
    try {
      await apiSend("PUT", "/channels/" + channel.id + "/schedule",
        { daily_videos: Number(f.daily), produce_at: f.at, video_seconds: Number(f.secs) });
      setMsg({ ok: true, text: "Schedule saved" });
      onDone();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="muted">{scheduleSummary(s)} | produced today: {s.produced_today} | failed: {s.failed_today}</div>
      <div className="form">
        <label className="field">Videos per day (0 = off)
          <input type="number" min="0" max="5" value={f.daily} onChange={set("daily")} /></label>
        <label className="field">Start time (HH:MM)
          <input value={f.at} onChange={set("at")} /></label>
        <label className="field">Length (seconds, 15-90)
          <input type="number" min="15" max="90" value={f.secs} onChange={set("secs")} /></label>
      </div>
      <div className="row">
        <button className="btn primary" disabled={!!bad} onClick={save}>Save schedule</button>
        {bad && <span className="muted">{bad}</span>}
      </div>
      <Msg msg={msg} />
      <div className="muted">Auto production runs only when AUTO_PRODUCE=true on the server.</div>
    </div>
  );
}

function Branding({ channel }) {
  const { data, error, loading } = useApi("/channels/" + channel.id + "/branding");
  const [f, setF] = useState(null);
  const [msg, setMsg] = useState(null);
  if (error) return <ErrorBox message={error} />;
  if (loading || !data) return <Loading />;
  const v = f || {
    highlight_color: data.highlight_color, text_color: data.text_color, font_scale: data.font_scale,
    logo_path: data.logo_path || "", logo_position: data.logo_position, logo_opacity: data.logo_opacity,
    logo_width: data.logo_width, intro_path: data.intro_path || "", outro_path: data.outro_path || "",
  };
  const set = (k) => (e) => setF({ ...v, [k]: e.target.value });
  async function save() {
    try {
      await apiSend("PUT", "/channels/" + channel.id + "/branding", {
        highlight_color: v.highlight_color, text_color: v.text_color, font_scale: Number(v.font_scale),
        logo_path: String(v.logo_path).trim() || null, logo_position: v.logo_position,
        logo_opacity: Number(v.logo_opacity), logo_width: Number(v.logo_width),
        intro_path: String(v.intro_path).trim() || null, outro_path: String(v.outro_path).trim() || null,
      });
      setMsg({ ok: true, text: "Branding saved" });
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="form">
        <label className="field">Spoken word color
          <input type="color" value={v.highlight_color} onChange={set("highlight_color")} /></label>
        <label className="field">Other captions color
          <input type="color" value={v.text_color} onChange={set("text_color")} /></label>
        <label className="field">Caption size ({v.font_scale})
          <input type="range" min="0.6" max="1.6" step="0.05" value={v.font_scale} onChange={set("font_scale")} /></label>
        <label className="field">Logo (e.g. logo.png, in assets/branding)
          <input value={v.logo_path} onChange={set("logo_path")} /></label>
        <label className="field">Logo position
          <select value={v.logo_position} onChange={set("logo_position")}>
            {POSITIONS.map((p) => <option key={p}>{p}</option>)}</select></label>
        <label className="field">Logo opacity ({v.logo_opacity})
          <input type="range" min="0.1" max="1" step="0.05" value={v.logo_opacity} onChange={set("logo_opacity")} /></label>
        <label className="field">Logo width ({v.logo_width})
          <input type="range" min="0.05" max="0.4" step="0.01" value={v.logo_width} onChange={set("logo_width")} /></label>
        <label className="field">Intro video (e.g. intro.mp4)
          <input value={v.intro_path} onChange={set("intro_path")} /></label>
        <label className="field">Outro video (e.g. outro.mp4)
          <input value={v.outro_path} onChange={set("outro_path")} /></label>
      </div>
      <div className="row"><button className="btn primary" onClick={save}>Save branding</button></div>
      <Msg msg={msg} />
    </div>
  );
}

function YouTube({ channel }) {
  const st = useApi("/channels/" + channel.id + "/youtube/status");
  const [url, setUrl] = useState("");
  const [err, setErr] = useState("");
  const connected = st.data ? !!st.data.connected : null;
  async function connect() {
    setErr("");
    try { setUrl((await apiSend("POST", "/channels/" + channel.id + "/youtube/connect", {})).url); }
    catch (e) { setErr(e.message); }
  }
  return (
    <div className="stack">
      <div className="row">
        <strong>{connected === null ? "YouTube: checking..." : connected ? "YouTube: CONNECTED" : "YouTube: not connected"}</strong>
        <button className="btn" onClick={st.reload}>Refresh</button>
      </div>
      <div className="row">
        <button className="btn primary" onClick={connect}>{connected ? "Reconnect" : "Connect YouTube"}</button>
        {url && <a className="btn" href={url} target="_blank" rel="noreferrer">Sign in with Google</a>}
      </div>
      {url && <div className="muted">Choose the YouTube channel you want to upload to. After login, Google redirects to the legacy dashboard (port 8501); come back here and press Refresh.</div>}
      {err && <div className="err-text">{err}</div>}
    </div>
  );
}

function ChannelCard({ channel, sched, onChange }) {
  const [tab, setTab] = useState("schedule");
  const [err, setErr] = useState("");
  async function remove() {
    if (!window.confirm("Delete channel '" + channel.name + "'? Its videos are kept.")) return;
    try { await apiSend("DELETE", "/channels/" + channel.id); onChange(); }
    catch (e) { setErr(e.message); }
  }
  const tabs = [["schedule", "Production"], ["branding", "Branding"], ["youtube", "YouTube"]];
  return (
    <section className="panel stack">
      <div className="row">
        <div className="grow">
          <div className="title">{channel.name} <span className="muted">(id {channel.id})</span></div>
          <div className="muted">Niche: {channel.niche || "-"} | Language: {channel.language}</div>
        </div>
        <button className="btn" onClick={remove}>Delete</button>
      </div>
      {err && <div className="err-text">{err}</div>}
      <div className="seg">
        {tabs.map(([id, label]) => (
          <button key={id} className={"btn" + (tab === id ? " primary" : "")} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      {tab === "schedule" && <Schedule channel={channel} sched={sched} onDone={onChange} />}
      {tab === "branding" && <Branding channel={channel} />}
      {tab === "youtube" && <YouTube channel={channel} />}
    </section>
  );
}

function NewChannel({ onDone }) {
  const [f, setF] = useState({ name: "", niche: "", language: "English" });
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  async function create() {
    try {
      await apiSend("POST", "/channels", { name: f.name.trim(), niche: f.niche.trim(), language: f.language });
      setF({ name: "", niche: "", language: "English" });
      setMsg({ ok: true, text: "Channel created" });
      onDone();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <section className="panel stack">
      <h2>New channel</h2>
      <div className="form">
        <label className="field">Channel name<input value={f.name} onChange={set("name")} maxLength={60} /></label>
        <label className="field">Niche (e.g. space facts)<input value={f.niche} onChange={set("niche")} /></label>
        <label className="field">Language
          <select value={f.language} onChange={set("language")}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
      </div>
      <div className="row">
        <button className="btn primary" disabled={!f.name.trim()} onClick={create}>Create channel</button>
      </div>
      <Msg msg={msg} />
    </section>
  );
}

export default function Channels() {
  const ch = useApi("/channels");
  const pr = useApi("/production");
  const reload = () => { ch.reload(); pr.reload(); };
  if (ch.error) return <ErrorBox message={ch.error} hint="Is the API server running? (port 8001)" />;
  const sched = {};
  ((pr.data && pr.data.channels) || []).forEach((c) => { sched[c.id] = c; });
  return (
    <div className="stack">
      <NewChannel onDone={reload} />
      {ch.loading && !ch.data ? <Loading /> : (ch.data || []).length === 0 ? (
        <div className="empty">No channels yet. Create your first channel above.</div>
      ) : (ch.data || []).map((c) => <ChannelCard key={c.id} channel={c} sched={sched[c.id]} onChange={reload} />)}
    </div>
  );
}