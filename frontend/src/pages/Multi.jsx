import { useEffect, useState } from "react";
import { apiGet, apiPost, useApi } from "../api.js";
import { Badge, ErrorBox } from "../ui.jsx";

const LANGS = ["English", "Hindi", "Urdu", "Arabic", "Spanish", "French"];
export const MINUTES = [10, 15, 20];
export const MAX_TOPICS = 8;
export const MIN_TOPIC_SECONDS = 60;
const DONE = ["ready", "needs_review", "approved", "scheduled", "published", "failed", "rejected", "publish_failed"];
const JOB_KEY = "multiJob";

export function fmt(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
}

export function cleanOne(t) {
  return String(t || "").trim().replace(/\s+/g, " ");
}

export function validatePlan(main, topics, minutes, durations) {
  if (!cleanOne(main)) return "Enter a main topic";
  if (topics.length < 1) return "Add at least 1 subtopic";
  if (topics.length > MAX_TOPICS) return "At most " + MAX_TOPICS + " subtopics";
  const c = topics.map(cleanOne);
  if (c.some((t) => !t)) return "A subtopic is empty";
  if (new Set(c.map((t) => t.toLowerCase())).size !== c.length) return "A subtopic is repeated";
  if (durations) {
    if (durations.length !== c.length) return "Time plan is out of date";
    if (durations.some((d) => !(Number(d) >= MIN_TOPIC_SECONDS))) return "Each topic needs at least " + MIN_TOPIC_SECONDS + " seconds";
    const sum = durations.reduce((a, b) => a + Number(b), 0);
    if (sum !== minutes * 60) return "Times add up to " + fmt(sum) + " but must be " + fmt(minutes * 60);
  }
  return null;
}

export function linesToPoints(text) {
  return String(text || "").split("\n").map(cleanOne).filter(Boolean);
}

export function pointsToLines(points) {
  return (points || []).join("\n");
}

function savedJob() {
  try { const v = window.localStorage.getItem(JOB_KEY); return v ? Number(v) : null; } catch (e) { return null; }
}

function saveJob(id) {
  try {
    if (id === null) window.localStorage.removeItem(JOB_KEY); else window.localStorage.setItem(JOB_KEY, String(id));
  } catch (e) { /* storage band ho sakti hai */ }
}

function JobView({ id, onReset }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    let timer;
    const poll = async () => {
      try {
        const x = await apiGet("/videos/" + id + "/multi");
        if (!live) return;
        setD(x);
        setErr("");
        if (!DONE.includes(x.status)) timer = setTimeout(poll, 5000);
      } catch (e) {
        if (live) { setErr(e.message); timer = setTimeout(poll, 8000); }
      }
    };
    poll();
    return () => { live = false; clearTimeout(timer); };
  }, [id, tick]);

  async function resume() {
    try {
      await apiPost("/videos/" + id + "/multi/resume", {});
      setMsg({ ok: true, text: "Queued again (finished topics are not rebuilt)" });
      setTick((t) => t + 1);
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  const pr = (d && d.progress) || {};
  const pct = Math.min(Math.max(Number(pr.pct) || 0, 0), 100);
  const status = d ? d.status : "queued";
  return (
    <section className="panel stack">
      <div className="row"><h2 className="grow">Multi-Topic video #{id}</h2><Badge status={status} /></div>
      <div className="bar"><div style={{ width: pct + "%" }} /></div>
      <div className="muted">{pct}% | stage: {pr.stage || "-"} {pr.message ? "| " + pr.message : ""}</div>
      {err && <div className="err-text">{err}</div>}
      {d && d.error && <div className="error-box">{d.error}</div>}
      {d && (
        <ul className="list">
          {(d.topics || []).map((t, i) => (
            <li key={i}>{t.done ? "Done" : "Waiting"}: {t.title} ({fmt(t.seconds)})</li>
          ))}
        </ul>
      )}
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="row">
        <button className="btn" disabled={status !== "failed"} onClick={resume}>Retry failed topic</button>
        <button className="btn" onClick={() => setTick((t) => t + 1)}>Refresh</button>
        {["ready", "needs_review"].includes(status) && <a className="btn primary" href="#/videos">Open Videos page</a>}
        <button className="btn" onClick={onReset}>New Multi-Topic video</button>
      </div>
      {["ready", "needs_review"].includes(status) && (
        <div className="muted">Video is ready. Review it on the Videos page, then approve and publish.</div>
      )}
    </section>
  );
}

export default function Multi() {
  const channels = useApi("/channels");
  const [main, setMain] = useState("");
  const [language, setLanguage] = useState("English");
  const [minutes, setMinutes] = useState(10);
  const [channelId, setChannelId] = useState("");
  const [topics, setTopics] = useState([]);
  const [newTopic, setNewTopic] = useState("");
  const [state, setState] = useState(null);
  const [durations, setDurations] = useState(null);
  const [draft, setDraft] = useState(null);
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [job, setJob] = useState(savedJob());

  function invalidate() { setState(null); setDurations(null); setDraft(null); setApproved(false); }
  function changeTopics(next) { setTopics(next); invalidate(); }
  function changeMain(v) { setMain(v); invalidate(); }
  function changeMinutes(v) { setMinutes(Number(v)); invalidate(); }
  function changeLanguage(v) { setLanguage(v); invalidate(); }

  async function run(name, fn) {
    setBusy(name);
    setError("");
    try { await fn(); } catch (e) { setError(e.message); }
    setBusy("");
  }

  function addTopic() {
    const c = cleanOne(newTopic);
    if (!c) return;
    if (topics.length >= MAX_TOPICS) { setError("At most " + MAX_TOPICS + " subtopics"); return; }
    if (topics.some((t) => cleanOne(t).toLowerCase() === c.toLowerCase())) { setError("This subtopic is already added"); return; }
    setError("");
    setNewTopic("");
    changeTopics([...topics, c]);
  }

  function moveTopic(i, d) {
    const j = i + d;
    if (j < 0 || j >= topics.length) return;
    const next = [...topics];
    [next[i], next[j]] = [next[j], next[i]];
    changeTopics(next);
  }

  const suggest = () => run("suggest", async () => {
    const r = await apiPost("/multi/suggest", {
      main_topic: cleanOne(main), n: Math.min(5, MAX_TOPICS - topics.length), existing: topics, language,
    });
    const cur = [...topics];
    for (const t of r.topics || []) {
      const c = cleanOne(t);
      if (c && cur.length < MAX_TOPICS && !cur.some((x) => cleanOne(x).toLowerCase() === c.toLowerCase())) cur.push(c);
    }
    changeTopics(cur);
  });

  const makePlan = (smart) => run(smart ? "smart" : "equal", async () => {
    const r = await apiPost("/multi/plan", {
      main_topic: cleanOne(main), topics, minutes, language, smart,
    });
    setState(r);
    setDurations(r.topics.map((t) => t.seconds));
    setDraft(null);
    setApproved(false);
  });

  function changeDuration(i, v) {
    const next = [...durations];
    next[i] = Number(v);
    setDurations(next);
    setDraft(null);
    setApproved(false);
  }

  function loadDraft(s) {
    const o = s.outline;
    setDraft({
      title: o.title,
      hook: o.hook || "",
      summaries: o.topics.map((t) => t.summary || ""),
      points: o.topics.map((t) => pointsToLines(t.key_points)),
    });
  }

  const makeOutline = () => run("outline", async () => {
    let s = state;
    const secs = s.topics.map((t) => t.seconds);
    if (durations.some((d, i) => Number(d) !== secs[i])) {
      const e = await apiPost("/multi/edit", { state: s, topics: s.topics.map((t) => t.title), durations });
      s = e.state;
    }
    const o = await apiPost("/multi/outline", { state: s, force: true });
    setState(o);
    loadDraft(o);
    setApproved(false);
  });

  function editDraft(patch) {
    setDraft((d) => ({ ...d, ...patch }));
    setApproved(false);
  }

  const saveOutline = (approve) => run(approve ? "approve" : "save", async () => {
    const e = await apiPost("/multi/edit", {
      state, title: draft.title, hook: draft.hook, summaries: draft.summaries,
      points: draft.points.map(linesToPoints), approve,
    });
    setState(e.state);
    setApproved(!!e.approved);
  });

  const start = () => run("start", async () => {
    const r = await apiPost("/multi/start", {
      state, channel_id: channelId === "" ? null : Number(channelId), voice: null,
    });
    saveJob(r.id);
    setJob(r.id);
  });

  function resetJob() { saveJob(null); setJob(null); invalidate(); }

  if (job) return <JobView id={job} onReset={resetJob} />;
  if (channels.error) return <ErrorBox message={channels.error} hint="Is the API server running? (port 8001)" />;

  const list = channels.data || [];
  const planProblem = validatePlan(main, topics, minutes, null);
  const outlineProblem = durations ? validatePlan(main, topics, minutes, durations) : "Make a time plan first";
  const total = durations ? durations.reduce((a, b) => a + Number(b), 0) : 0;

  return (
    <div className="stack">
      <section className="panel stack">
        <h2>1. Duration and main topic</h2>
        <div className="muted">One connected script, continuous voice, AI scenes per topic, automatic transitions, one final video.</div>
        <input className="wide" placeholder="Main topic, e.g. The Story of the Moon" value={main} onChange={(e) => changeMain(e.target.value)} />
        <div className="form">
          <label className="field">Duration
            <select value={minutes} onChange={(e) => changeMinutes(e.target.value)}>
              {MINUTES.map((m) => <option key={m} value={m}>{m} minutes</option>)}
            </select></label>
          <label className="field">Language
            <select value={language} onChange={(e) => changeLanguage(e.target.value)}>{LANGS.map((l) => <option key={l}>{l}</option>)}</select></label>
          <label className="field">Channel
            <select value={channelId} onChange={(e) => setChannelId(e.target.value)}>
              <option value="">(no channel)</option>
              {list.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        </div>
      </section>

      <section className="panel stack">
        <h2>2. Subtopics (1 to {MAX_TOPICS})</h2>
        {topics.length === 0 && <div className="muted">No subtopics yet. Add one below or let AI suggest.</div>}
        {topics.map((t, i) => (
          <div className="row" key={i}>
            <input className="wide grow" value={t} onChange={(e) => changeTopics(topics.map((x, k) => (k === i ? e.target.value : x)))} />
            <button className="btn" disabled={i === 0} onClick={() => moveTopic(i, -1)} title="Move up">Up</button>
            <button className="btn" disabled={i === topics.length - 1} onClick={() => moveTopic(i, 1)} title="Move down">Down</button>
            <button className="btn" disabled={topics.length <= 1} onClick={() => changeTopics(topics.filter((_, k) => k !== i))} title="Remove">Remove</button>
          </div>
        ))}
        <div className="row">
          <input className="wide grow" placeholder="New subtopic" value={newTopic} onChange={(e) => setNewTopic(e.target.value)}
                 onKeyDown={(e) => { if (e.key === "Enter") addTopic(); }} />
          <button className="btn" disabled={topics.length >= MAX_TOPICS || !newTopic.trim()} onClick={addTopic}>Add topic</button>
          <button className="btn" disabled={!cleanOne(main) || topics.length >= MAX_TOPICS || busy !== ""} onClick={suggest}>
            {busy === "suggest" ? "Asking AI..." : "AI suggest topics"}</button>
        </div>
      </section>

      <section className="panel stack">
        <h2>3. Time per topic</h2>
        <div className="row">
          <button className="btn" disabled={planProblem !== null || busy !== ""} onClick={() => makePlan(false)}>
            {busy === "equal" ? "Working..." : "Equal split"}</button>
          <button className="btn" disabled={planProblem !== null || busy !== "" || topics.length < 2} onClick={() => makePlan(true)}>
            {busy === "smart" ? "Asking AI..." : "AI split (by complexity)"}</button>
          {planProblem && (main || topics.length > 0) && <span className="muted">{planProblem}</span>}
        </div>
        {durations && (
          <div className="stack">
            <div className={total === minutes * 60 ? "ok-text" : "err-text"}>
              Total {fmt(total)} / {fmt(minutes * 60)} (must match exactly, minimum {MIN_TOPIC_SECONDS}s per topic)
            </div>
            {state.topics.map((t, i) => (
              <div className="row" key={i}>
                <span className="grow">{t.title}</span>
                <input type="number" min={MIN_TOPIC_SECONDS} step={15} value={durations[i]} onChange={(e) => changeDuration(i, e.target.value)} />
                <span className="muted">{fmt(durations[i])}</span>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="panel stack">
        <h2>4. Outline preview and approval</h2>
        <div className="row">
          <button className="btn primary" disabled={outlineProblem !== null || busy !== ""} onClick={makeOutline}>
            {busy === "outline" ? "Writing outline..." : draft ? "Regenerate outline" : "Generate outline"}</button>
          {outlineProblem && durations && <span className="muted">{outlineProblem}</span>}
        </div>
        {draft && (
          <div className="stack">
            <label className="field">Video title
              <input className="wide" value={draft.title} onChange={(e) => editDraft({ title: e.target.value })} /></label>
            <label className="field">Hook (first 1-2 sentences)
              <textarea className="wide" rows={3} value={draft.hook} onChange={(e) => editDraft({ hook: e.target.value })} /></label>
            {state.outline.topics.map((t, i) => (
              <details className="panel" key={i}>
                <summary>{i + 1}. {t.title} ({fmt(state.topics[i].seconds)})</summary>
                <div className="stack" style={{ marginTop: 12 }}>
                  <label className="field">Summary
                    <textarea className="wide" rows={3} value={draft.summaries[i]}
                              onChange={(e) => editDraft({ summaries: draft.summaries.map((x, k) => (k === i ? e.target.value : x)) })} /></label>
                  <label className="field">Key points (one per line)
                    <textarea className="wide" rows={5} value={draft.points[i]}
                              onChange={(e) => editDraft({ points: draft.points.map((x, k) => (k === i ? e.target.value : x)) })} /></label>
                </div>
              </details>
            ))}
            <div className="row">
              <button className="btn" disabled={busy !== ""} onClick={() => saveOutline(false)}>{busy === "save" ? "Saving..." : "Save edits"}</button>
              <button className="btn primary" disabled={busy !== ""} onClick={() => saveOutline(true)}>{busy === "approve" ? "Approving..." : "Approve outline"}</button>
            </div>
            {approved
              ? <div className="ok-text">Outline approved. You can start generation.</div>
              : <div className="muted">Generation starts only after approval. Any edit removes the approval.</div>}
          </div>
        )}
      </section>

      <div className="row">
        <button className="btn primary" disabled={!approved || busy !== ""} onClick={start}>
          {busy === "start" ? "Starting..." : "Create Multi-Topic video"}</button>
        <span className="muted">After it is built the video becomes ready. Approve and publish from the Videos page.</span>
      </div>
      {error && <ErrorBox message={error} />}
    </div>
  );
}