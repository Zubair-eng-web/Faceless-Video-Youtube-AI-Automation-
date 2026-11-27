import { useEffect, useState } from "react";
import { apiGet, apiSend, fileUrl, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

const LANGS = ["Auto", "Urdu", "Sindhi", "English", "Roman Urdu"];
const RIGHTS = [["original", "My own (original) poetry"], ["public_domain", "Public domain"],
  ["licensed", "Licensed"], ["permission", "Written permission"]];
const STYLES = [["tarannum", "Tarannum (melodic recitation)"], ["spoken", "Plain recitation"]];
const NO_PLAY = ["queued", "generating", "failed"];
const ACTIVE = ["queued", "generating"];
const DRAFT_LANGS = ["Urdu", "English"];
const RHYME_MODES = [["ghazal", "Ghazal (first line + every second line)"], ["all", "All lines"]];
const AI_NOTICE = "This is an AI draft, not your own original poetry. Read it yourself before publishing and change anything that resembles existing poetry. You declare the rights yourself in the New Video tab.";

export function buildRights(kind, o) {
  const r = { type: kind };
  if (kind === "original") r.confirmed_original = !!o.confirmed;
  if ((o.poet || "").trim()) r.poet = o.poet.trim();
  if (kind === "public_domain") {
    if (Number(o.death)) r.death_year = Number(o.death);
    if ((o.source || "").trim()) r.source = o.source.trim();
  }
  if ((kind === "licensed" || kind === "permission") && (o.note || "").trim()) r.license_note = o.note.trim();
  if (o.isTr) {
    r.is_translation = true;
    if ((o.translator || "").trim()) r.translator = o.translator.trim();
  }
  return r;
}

export function buildPayload(f) {
  const body = { text: f.text, title: f.title, gender: f.gender, style: f.style, rights: buildRights(f.kind, f) };
  if (f.lang !== "Auto") body.language = f.lang;
  if (f.channelId !== "") body.channel_id = Number(f.channelId);
  return body;
}

function NewVideo({ channels, onCreated, seed }) {
  const fromDraft = !!(seed && seed.text);
  const [f, setF] = useState({ text: fromDraft ? seed.text : "", title: fromDraft ? seed.title || "" : "", lang: "Auto", gender: "male", style: "tarannum", channelId: "",
    kind: "original", poet: "", confirmed: false, death: "", source: "", note: "", isTr: false, translator: "" });
  const [info, setInfo] = useState(null);
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  const empty = !f.text.trim();

  async function check() {
    try { setInfo(await apiSend("POST", "/shayari/analyze", buildPayload(f))); setMsg(null); }
    catch (e) { setInfo(null); setMsg({ ok: false, text: e.message }); }
  }
  async function go() {
    try {
      const r = await apiSend("POST", "/shayari/generate", buildPayload(f));
      setMsg({ ok: true, text: "Video #" + r.id + " is queued. Track its progress in the 'My Videos' tab." });
      onCreated();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <section className="panel stack">
        <h2>Poetry</h2>
        {fromDraft && <div className="muted">This text came from an AI draft. It is not declared as your original work: choose the rights option below yourself.</div>}
        <textarea className="wide" rows={8} dir="auto" placeholder="One line per verse line, blank line between couplets" value={f.text} onChange={set("text")} />
        <div className="form">
          <label className="field">Language<select value={f.lang} onChange={set("lang")}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field">Title (optional)<input value={f.title} onChange={set("title")} /></label>
          <label className="field">Voice<select value={f.gender} onChange={set("gender")}><option>male</option><option>female</option></select></label>
          <label className="field">Style<select value={f.style} onChange={set("style")}>{STYLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="field">Channel<select value={f.channelId} onChange={set("channelId")}>
            <option value="">(no channel)</option>{channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        </div>
      </section>
      <section className="panel stack">
        <h2>Rights</h2>
        <div className="form">
          <label className="field">Whose poetry is this?<select value={f.kind} onChange={set("kind")}>{RIGHTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="field">Poet's name<input value={f.poet} onChange={set("poet")} /></label>
          {f.kind === "public_domain" && <>
            <label className="field">Year of death<input type="number" value={f.death} onChange={set("death")} /></label>
            <label className="field">Source/edition<input value={f.source} onChange={set("source")} /></label></>}
          {(f.kind === "licensed" || f.kind === "permission") &&
            <label className="field">License or permission reference<input value={f.note} onChange={set("note")} /></label>}
        </div>
        {f.kind === "original" && <label className="check"><input type="checkbox" checked={f.confirmed} onChange={set("confirmed")} />
          I confirm this is my own original writing</label>}
        <label className="check"><input type="checkbox" checked={f.isTr} onChange={set("isTr")} />This is a translation</label>
        {f.isTr && <label className="field">Translator<input value={f.translator} onChange={set("translator")} /></label>}
        <div className="muted">A video cannot be created without rights. This is a reminder, not legal advice.</div>
      </section>
      <div className="row">
        <button className="btn" disabled={empty} onClick={check}>Check</button>
        <button className="btn primary" disabled={empty} onClick={go}>Create video</button>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      {info && (
        <section className="panel stack">
          <div>Language: {info.language} | units: {info.units} | estimate: {Math.round(info.stats.est_seconds)} seconds</div>
          {[...info.warnings, ...info.rights_check.warnings].map((w, i) => <div key={i} className="muted">Note: {w}</div>)}
          {info.rights_check.blocking.map((b, i) => <div key={i} className="err-text">{b}</div>)}
          {info.rights_check.ok && <div className="ok-text">Rights look fine, you can create the video</div>}
        </section>
      )}
    </div>
  );
}

function Checklist({ id }) {
  const [rep, setRep] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    let live = true;
    apiGet("/shayari/" + id + "/checklist").then((r) => live && setRep(r)).catch((e) => live && setErr(e.message));
    return () => { live = false; };
  }, [id]);
  async function tick(key, done) {
    try { setRep(await apiSend("POST", "/shayari/" + id + "/checklist/" + key, { done })); setErr(""); }
    catch (e) { setErr(e.message); }
  }
  if (err && !rep) return <div className="err-text">{err}</div>;
  if (!rep) return <Loading />;
  const done = rep.manual.filter((m) => m.done).length;
  const auto = rep.blocking.filter((b) => !b.startsWith("manual tick"));
  return (
    <div className="stack">
      <h2>Checklist ({done}/{rep.manual.length})</h2>
      {rep.manual.map((m) => (
        <label key={m.key} className="check"><input type="checkbox" checked={m.done} onChange={(e) => tick(m.key, e.target.checked)} />{m.label}</label>
      ))}
      {auto.map((b, i) => <div key={i} className="err-text">{b}</div>)}
      {rep.warnings.map((w, i) => <div key={i} className="muted">Note: {w}</div>)}
      {rep.ok ? <div className="ok-text">Checklist complete. The video is ready to publish.</div>
        : <div className="muted">Cannot publish yet: fix the issues above or finish the remaining ticks.</div>}
      {err && <div className="err-text">{err}</div>}
    </div>
  );
}

function Mine({ list }) {
  const rows = list.data || [];
  const [pick, setPick] = useState(null);
  const [msg, setMsg] = useState(null);
  const active = rows.some((r) => ACTIVE.includes(r.status));
  useEffect(() => {
    if (!active) return undefined;
    const t = setTimeout(list.reload, 6000);
    return () => clearTimeout(t);
  }, [active, list.data]);
  if (list.loading && !list.data) return <Loading />;
  if (rows.length === 0) return <div className="empty">No Shayari videos yet. Create one from the 'New Video' tab.</div>;
  const cur = rows.find((r) => r.id === pick) || rows[0];
  const playable = !NO_PLAY.includes(cur.status);
  async function approve() {
    try { await apiSend("POST", "/videos/" + cur.id + "/approve", {}); setMsg({ ok: true, text: "Approved. Publish or schedule it from the Videos page." }); list.reload(); }
    catch (e) { setMsg({ ok: false, text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="row">
        <select value={cur.id} onChange={(e) => { setPick(Number(e.target.value)); setMsg(null); }}>
          {rows.map((r) => <option key={r.id} value={r.id}>#{r.id} | {r.status} | {(r.title || "Untitled").slice(0, 40)}</option>)}
        </select>
        <button className="btn" onClick={list.reload}>Refresh</button>
      </div>
      <section className="panel stack" key={cur.id}>
        <div className="row"><h2 className="grow">{cur.title || "Untitled"}</h2><Badge status={cur.status} /></div>
        {cur.error && <div className="error-box">{cur.error}</div>}
        {playable ? <>
          <img className="preview" alt="" src={fileUrl("/videos/" + cur.id + "/thumbnail")} onError={(e) => { e.currentTarget.style.display = "none"; }} />
          <video className="player" controls src={fileUrl("/videos/" + cur.id + "/file")} />
        </> : <div className="muted">Video not ready yet (status: {cur.status})</div>}
        {["ready", "needs_review"].includes(cur.status) && (
          <div className="row"><button className="btn primary" onClick={approve}>Approve</button>
            <span className="muted">Watch the full video and finish the checklist before approving.</span></div>
        )}
        {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
        {playable && <Checklist id={cur.id} />}
      </section>
    </div>
  );
}

function RhymeReport({ rep }) {
  if (!rep) return null;
  const rows = [...(rep.issues || []), ...(rep.balance || [])];
  return (
    <div className="stack">
      <div className={rep.ok ? "ok-text" : "muted"}>{rep.summary}</div>
      {rows.map((i, n) => <div key={n} className="muted">Line {i.line}: {i.message}</div>)}
      <div className="muted">This check looks at the last letters of the spelling, not the sound. It is only an estimate.</div>
    </div>
  );
}

function PronounceTest() {
  const [t, setT] = useState("");
  const [lang, setLang] = useState("Urdu");
  const [prev, setPrev] = useState(null);
  const [audio, setAudio] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [rule, setRule] = useState({ word: "", spelling: "" });
  const empty = !t.trim();
  const fail = (e) => setMsg({ ok: false, text: e.message });

  async function preview() {
    try { setPrev(await apiSend("POST", "/shayari/pronounce", { text: t, language: lang })); setMsg(null); }
    catch (e) { fail(e); }
  }
  async function listen() {
    setBusy(true);
    try {
      const r = await apiSend("POST", "/shayari/pronounce/audio", { text: t, language: lang });
      setAudio("data:" + r.format + ";base64," + r.audio_b64);
      setMsg(null);
    } catch (e) { fail(e); } finally { setBusy(false); }
  }
  async function addRule() {
    try {
      await apiSend("POST", "/shayari/pronounce/rule", rule);
      setMsg({ ok: true, text: "Rule added." });
      setRule({ word: "", spelling: "" });
    } catch (e) { fail(e); }
  }
  return (
    <section className="panel stack">
      <h2>Pronunciation test</h2>
      <div className="muted">Edge TTS license is UNVERIFIED: this audio is only for listening, not for publishing.</div>
      <div className="form">
        <label className="field">Word or short phrase (max 300 characters)
          <input dir="auto" maxLength={300} value={t} onChange={(e) => { setT(e.target.value); setPrev(null); setAudio(""); }} /></label>
        <label className="field">Language<select value={lang} onChange={(e) => { setLang(e.target.value); setPrev(null); setAudio(""); }}>
          {DRAFT_LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
      </div>
      <div className="row">
        <button className="btn" disabled={empty} onClick={preview}>Preview spoken text</button>
        <button className="btn primary" disabled={empty || busy} onClick={listen}>{busy ? "Making audio..." : "Listen (Edge TTS)"}</button>
      </div>
      {prev && <div className="muted">{prev.changed ? "Spoken text: " + prev.spoken_text : "No pronunciation rule applied."}</div>}
      {audio && <audio controls src={audio} />}
      <div className="form">
        <label className="field">New rule: word<input dir="auto" maxLength={60} value={rule.word} onChange={(e) => setRule((r) => ({ ...r, word: e.target.value }))} /></label>
        <label className="field">Spell it as<input dir="auto" maxLength={60} value={rule.spelling} onChange={(e) => setRule((r) => ({ ...r, spelling: e.target.value }))} /></label>
      </div>
      <div className="row"><button className="btn" disabled={!rule.word.trim() || !rule.spelling.trim()} onClick={addRule}>Add rule</button></div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
    </section>
  );
}

function DraftTab({ onUse }) {
  const [f, setF] = useState({ topic: "", language: "Urdu", couplets: 4, radeef: "", qafiya: "", emotion: "" });
  const [draft, setDraft] = useState(null);
  const [text, setText] = useState("");
  const [mode, setMode] = useState("ghazal");
  const [rep, setRep] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [saved, setSaved] = useState([]);
  const [own, setOwn] = useState({ text: "", mode: "ghazal" });
  const [ownRep, setOwnRep] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const fail = (e) => setMsg({ ok: false, text: e.message });

  async function loadList() {
    try { setSaved(await apiGet("/shayari/drafts")); } catch (e) { fail(e); }
  }
  useEffect(() => { loadList(); }, []);

  async function generate() {
    setBusy(true); setMsg(null);
    try {
      const d = await apiSend("POST", "/shayari/draft", { ...f, couplets: Number(f.couplets) });
      setDraft(d); setText(d.text); setRep(d.rhyme); setMode("ghazal");
    } catch (e) { fail(e); } finally { setBusy(false); }
  }
  async function rhyme(t, m) {
    if (!t.trim()) return null;
    return apiSend("POST", "/shayari/rhyme", { text: t, mode: m });
  }
  async function checkDraft(m) {
    try { setRep(await rhyme(text, m || mode)); } catch (e) { fail(e); }
  }
  async function checkOwn() {
    try { setOwnRep(await rhyme(own.text, own.mode)); } catch (e) { fail(e); }
  }
  async function save() {
    try {
      const r = await apiSend("POST", "/shayari/drafts", { draft, text });
      setMsg({ ok: true, text: "Saved as " + r.name + (r.edited ? " (edited)" : "") });
      loadList();
    } catch (e) { fail(e); }
  }
  async function open(name) {
    try {
      const d = await apiGet("/shayari/drafts/" + encodeURIComponent(name));
      setDraft(d); setText(d.text || ""); setRep(d.rhyme || null); setMode("ghazal"); setMsg(null);
    } catch (e) { fail(e); }
  }
  return (
    <div className="stack">
      <div className="muted">{AI_NOTICE}</div>
      <section className="panel stack">
        <h2>AI Draft</h2>
        <div className="form">
          <label className="field">Topic<input value={f.topic} maxLength={200} onChange={set("topic")} /></label>
          <label className="field">Language<select value={f.language} onChange={set("language")}>{DRAFT_LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field">Couplets<input type="number" min={1} max={8} value={f.couplets} onChange={set("couplets")} /></label>
          <label className="field">Radeef (optional)<input dir="auto" maxLength={60} value={f.radeef} onChange={set("radeef")} /></label>
          <label className="field">Qafiya hint (optional)<input dir="auto" maxLength={60} value={f.qafiya} onChange={set("qafiya")} /></label>
          <label className="field">Mood (optional)<input maxLength={60} value={f.emotion} onChange={set("emotion")} /></label>
        </div>
        <div className="row">
          <button className="btn primary" disabled={busy || !f.topic.trim()} onClick={generate}>{busy ? "Generating..." : "Generate draft (1 Gemini request)"}</button>
        </div>
      </section>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      {draft && (
        <section className="panel stack">
          <h2>{draft.title || "Draft"}</h2>
          <textarea className="wide" rows={10} dir="auto" value={text} onChange={(e) => setText(e.target.value)} />
          <div className="row">
            <select value={mode} onChange={(e) => { setMode(e.target.value); checkDraft(e.target.value); }}>
              {RHYME_MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
            <button className="btn" disabled={!text.trim()} onClick={() => checkDraft()}>Check rhyme</button>
            <button className="btn" disabled={!text.trim()} onClick={save}>Save draft</button>
            <button className="btn primary" disabled={!text.trim()} onClick={() => onUse(text, draft.title || "")}>Use in New Video</button>
          </div>
          {(draft.warnings || []).map((w, i) => <div key={i} className="muted">Note: {w}</div>)}
          <RhymeReport rep={rep} />
        </section>
      )}
      <section className="panel stack">
        <div className="row"><h2 className="grow">Saved drafts</h2><button className="btn" onClick={loadList}>Refresh</button></div>
        {saved.length === 0 ? <div className="muted">No saved drafts yet.</div> : saved.map((d) => (
          <div key={d.name} className="row">
            <span className="grow">{d.title || "Untitled"} | {d.language} | {d.generated_at}</span>
            <button className="btn" onClick={() => open(d.name)}>Open</button>
          </div>
        ))}
      </section>
      <section className="panel stack">
        <h2>Check your own poetry</h2>
        <textarea className="wide" rows={6} dir="auto" placeholder="One verse line per line" value={own.text}
          onChange={(e) => setOwn((o) => ({ ...o, text: e.target.value }))} />
        <div className="row">
          <select value={own.mode} onChange={(e) => setOwn((o) => ({ ...o, mode: e.target.value }))}>
            {RHYME_MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <button className="btn" disabled={!own.text.trim()} onClick={checkOwn}>Check rhyme</button>
        </div>
        <RhymeReport rep={ownRep} />
      </section>
      <PronounceTest />
    </div>
  );
}

export default function Shayari() {
  const ch = useApi("/channels");
  const list = useApi("/shayari/videos");
  const [tab, setTab] = useState("new");
  const [seed, setSeed] = useState({ key: 0, text: "", title: "" });
  function takeDraft(text, title) { setSeed((s) => ({ key: s.key + 1, text, title })); setTab("new"); }
  if (list.error) {
    return (
      <div className="stack">
        <ErrorBox message={list.error} hint="If it says disabled: set SHAYARI_ENABLED=true in .env, then restart the API." />
      </div>
    );
  }
  return (
    <div className="stack">
      <div className="seg">
        <button className={"btn" + (tab === "new" ? " primary" : "")} onClick={() => setTab("new")}>New Video</button>
        <button className={"btn" + (tab === "mine" ? " primary" : "")} onClick={() => setTab("mine")}>My Videos</button>
        <button className={"btn" + (tab === "draft" ? " primary" : "")} onClick={() => setTab("draft")}>AI Draft</button>
      </div>
      <div className="muted">Voice is AI-generated (Edge TTS, license UNVERIFIED): check the terms before monetizing.</div>
      {tab === "new" && <NewVideo key={seed.key} seed={seed} channels={ch.data || []} onCreated={list.reload} />}
      {tab === "mine" && <Mine list={list} />}
      <div style={{ display: tab === "draft" ? "" : "none" }}><DraftTab onUse={takeDraft} /></div>
    </div>
  );
}