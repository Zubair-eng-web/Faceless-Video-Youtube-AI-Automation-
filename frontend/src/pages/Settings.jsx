import { useState } from "react";
import { apiSend, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

const PRIVACY = ["private", "unlisted", "public"];

export function settingsProblem(v) {
  if (v.DEFAULT_PRIVACY === "public" && v.LONG_AUTO_APPROVE) {
    return "Long-form auto approve must be off when privacy is public";
  }
  const n = Number(v.DAILY_UPLOAD_LIMIT);
  if (!Number.isInteger(n) || n < 1 || n > 50) return "Daily limit must be between 1 and 50";
  return null;
}

export function riskyChanges(cur, next) {
  const out = [];
  if (next.DEFAULT_PRIVACY === "public" && cur.DEFAULT_PRIVACY !== "public") out.push("Default privacy will become PUBLIC: videos will be visible to everyone.");
  if (next.AUTO_PUBLISH && !cur.AUTO_PUBLISH) out.push("Auto publish will be ON: approved and scheduled videos will upload automatically.");
  if (next.AUTO_PRODUCE && !cur.AUTO_PRODUCE) out.push("Auto produce will be ON: this uses Gemini quota.");
  return out;
}

function Check({ label, checked, onChange }) {
  return (
    <label className="check"><input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />{label}</label>
  );
}

export default function Settings() {
  const { data, error, loading, reload } = useApi("/settings/app");
  const [f, setF] = useState(null);
  const [msg, setMsg] = useState(null);
  if (error) return <ErrorBox message={error} hint="Is the API server running? (port 8001)" />;
  if (loading && !data) return <Loading />;
  const cur = data.values;
  const v = f || cur;
  const set = (k, val) => setF({ ...v, [k]: val });
  const problem = settingsProblem(v);
  const dirty = f !== null && JSON.stringify(f) !== JSON.stringify(cur);

  async function save() {
    const risks = riskyChanges(cur, v);
    if (risks.length && !window.confirm(risks.join("\n") + "\n\nSave changes?")) return;
    try {
      const r = await apiSend("POST", "/settings/app", {
        AUTO_PUBLISH: v.AUTO_PUBLISH, AUTO_PRODUCE: v.AUTO_PRODUCE, LONG_AUTO_APPROVE: v.LONG_AUTO_APPROVE,
        DEFAULT_PRIVACY: v.DEFAULT_PRIVACY, DAILY_UPLOAD_LIMIT: Number(v.DAILY_UPLOAD_LIMIT),
      });
      setMsg({ ok: true, text: r.message });
      setF(null);
      reload();
    } catch (e) { setMsg({ ok: false, text: e.message }); }
  }

  return (
    <div className="stack">
      <div className="muted">Only these 5 settings can be changed here. The Gemini API key is still managed from the legacy dashboard sidebar.</div>
      <section className="panel stack">
        <Check label="Auto publish (approved and scheduled videos upload automatically)" checked={!!v.AUTO_PUBLISH} onChange={(x) => set("AUTO_PUBLISH", x)} />
        <Check label="Auto produce (Shorts are created on the channel schedule, uses Gemini quota)" checked={!!v.AUTO_PRODUCE} onChange={(x) => set("AUTO_PRODUCE", x)} />
        <Check label="Long-form auto approve (ready videos only)" checked={!!v.LONG_AUTO_APPROVE} onChange={(x) => set("LONG_AUTO_APPROVE", x)} />
        <div className="form">
          <label className="field">Default privacy
            <select value={v.DEFAULT_PRIVACY} onChange={(e) => set("DEFAULT_PRIVACY", e.target.value)}>
              {PRIVACY.map((p) => <option key={p}>{p}</option>)}</select></label>
          <label className="field">Daily upload limit (1-50)
            <input type="number" min="1" max="50" value={v.DAILY_UPLOAD_LIMIT} onChange={(e) => set("DAILY_UPLOAD_LIMIT", e.target.value)} /></label>
        </div>
        <div className="row">
          <button className="btn primary" disabled={!dirty || !!problem} onClick={save}>Save</button>
          {problem && <span className="err-text">{problem}</span>}
        </div>
        {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      </section>
      <div className="muted">Restart required: {data.restart_needed_for.join(", ")}. Stop the uvicorn terminal and start it again.</div>
    </div>
  );
}