import { useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";
import { Table, listOf } from "../generic.jsx";

function Issues({ list }) {
  if (!list || list.length === 0) return <div className="ok-text">No issues found.</div>;
  return list.map((i, k) => (
    <div key={k} className="row"><Badge status={i.level === "error" ? "failed" : "needs_review"} />
      <span className="grow">{i.message}</span><span className="muted">{i.code}</span></div>
  ));
}

export default function AudioLab() {
  const vids = useApi("/videos?limit=200");
  const prof = useApi("/library/profiles");
  const [sel, setSel] = useState(null);
  const [res, setRes] = useState(null);
  const [up, setUp] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ kind: "narrator", name: "", language: "English", voice: "", rate_pct: 0, pitch_hz: 0, description: "" });
  if (vids.error) return <ErrorBox message={vids.error} hint="Restart the API server after this update (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;
  const rows = (vids.data || []).filter((v) => v.run_dir);

  async function open(id) {
    setSel(id); setMsg(null); setRes(null);
    try { setRes(await apiGet("/videos/" + id + "/audio-lab")); } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  async function run() {
    setBusy(true); setMsg(null);
    try { setRes(await apiPost("/videos/" + sel + "/audio-lab/run", {})); } catch (e) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
  }
  function pickFile(ev) {
    const f = ev.target.files && ev.target.files[0];
    if (!f) return;
    if (f.size > 25 * 1024 * 1024) { setMsg({ ok: false, text: "File is larger than 25 MB." }); return; }
    const rd = new FileReader();
    rd.onload = async () => {
      setBusy(true); setMsg(null); setUp(null);
      try { setUp(await apiPost("/audio-lab/validate-upload", { filename: f.name, data_base64: String(rd.result).split(",")[1] })); }
      catch (e) { setMsg({ ok: false, text: e.message }); }
      setBusy(false);
    };
    rd.readAsDataURL(f);
  }
  async function createProfile() {
    try {
      await apiPost("/library/profiles", { ...form, voice: form.voice || null, rate_pct: Number(form.rate_pct), pitch_hz: Number(form.pitch_hz) });
      setMsg({ ok: true, text: "Voice preset saved." }); setForm({ ...form, name: "" }); prof.reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <div className="stack">
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="cols">
        <section className="panel stack">
          <h2>Videos ({rows.length})</h2>
          {rows.length === 0 ? <div className="muted">No videos yet.</div> : (
            <ul className="list">{rows.map((v) => (
              <li key={v.id}><div className="grow title">#{v.id} {v.title || v.topic || ""}</div><Badge status={v.status} />
                <button className="btn" onClick={() => open(v.id)}>Open</button></li>))}</ul>
          )}
        </section>
        <section className="panel stack">
          <h2>{sel ? "Audio check #" + sel : "Select a video"}</h2>
          {sel && <div className="row"><button className="btn primary" disabled={busy} onClick={run}>{busy ? "Checking..." : "Run audio check"}</button>
            <span className="muted">Uses FFmpeg only. No Gemini requests.</span></div>}
          {res && !res.available && <div className="muted">{res.reason}</div>}
          {res && res.available && (
            <>
              <strong>Score {res.score} / 100 ({res.grade})</strong>
              <Issues list={res.issues} />
              {res.balance && <div className="muted">Music balance: {res.balance.available ? res.balance.status + " (voice louder by " + res.balance.difference_db + " dB)" : res.balance.reason}</div>}
              {res.consistency && <div className="muted">Loudness consistency: {res.consistency.available ? (res.consistency.ok ? "OK" : "uneven") + " (range " + res.consistency.range_db + " dB over " + res.consistency.scenes + " scenes)" : res.consistency.reason}</div>}
            </>
          )}
        </section>
      </div>
      <section className="panel stack">
        <h2>Validate an audio file (for example your own recording)</h2>
        <input type="file" accept="audio/*" onChange={pickFile} disabled={busy} />
        {up && (<><strong>Score {up.score} / 100 ({up.grade})</strong><Issues list={up.issues} />
          <div className="muted">Duration {up.stats.duration || "-"}s | mean {up.stats.mean_db ?? "-"} dB | peak {up.stats.peak_db ?? "-"} dB</div></>)}
        <p className="muted">The file is checked and then discarded; it is not stored. Works for Sindhi recordings too.</p>
      </section>
      <section className="panel stack">
        <h2>Voice presets</h2>
        <Table rows={listOf(prof.data)} />
        <div className="row">
          <select value={form.kind} onChange={set("kind")}><option value="narrator">narrator</option><option value="character">character</option><option value="host">host</option></select>
          <input placeholder="Name" value={form.name} onChange={set("name")} />
          <input placeholder="Language" value={form.language} onChange={set("language")} />
          <input placeholder="Voice (optional)" value={form.voice} onChange={set("voice")} />
        </div>
        <div className="row">
          <input type="number" placeholder="Rate %" value={form.rate_pct} onChange={set("rate_pct")} />
          <input type="number" placeholder="Pitch Hz" value={form.pitch_hz} onChange={set("pitch_hz")} />
          <input className="grow" placeholder="Description" value={form.description} onChange={set("description")} />
          <button className="btn primary" disabled={!form.name.trim()} onClick={createProfile}>Save preset</button>
        </div>
        <p className="muted">Pronunciation rules and tests: Shayari Studio and the legacy AI Voiceover page. Edge TTS has no Sindhi voice.</p>
      </section>
    </div>
  );
}