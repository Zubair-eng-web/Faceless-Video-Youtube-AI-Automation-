import { useState } from "react";
import { KeyRound } from "lucide-react";
import { apiPost, useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";

const STATE_TEXT = {
  ok: "Working", limited: "Quota or rate limit reached", invalid: "Expired or invalid",
  missing: "Not set", error: "Could not be checked",
};
const STATE_COLOR = { ok: "#16A36A", limited: "#E9A23B", invalid: "#E45467", missing: "#E45467", error: "#718096" };

export default function GeminiKey() {
  const { data, error, loading, reload } = useApi("/settings/gemini");
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [fail, setFail] = useState(false);

  async function save() {
    setBusy(true);
    setMsg("");
    setFail(false);
    try {
      const r = await apiPost("/settings/gemini", { key: value });
      setMsg(r.message || "Key saved");
      setValue("");
      reload();
    } catch (e) {
      setFail(true);
      setMsg(e.message);
    }
    setBusy(false);
  }

  if (error) return <ErrorBox message={error} hint="Check that the API is running on port 8001. This page needs admin access." />;
  if (loading && !data) return <Loading />;
  const state = (data && data.state) || "error";
  return (
    <div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row" style={{ gap: 12, alignItems: "center" }}>
          <KeyRound size={18} />
          <strong>Gemini API key</strong>
          <span className="grow" />
          <span style={{ color: STATE_COLOR[state] || "#718096", fontWeight: 600 }}>{STATE_TEXT[state] || state}</span>
        </div>
        <div className="muted" style={{ marginTop: 8 }}>{data.message}</div>
        <div style={{ marginTop: 8 }}>Current key: <code>{data.masked || "not set"}</code></div>
        <div style={{ marginTop: 12 }}>
          <button className="btn" disabled={busy} onClick={() => { setMsg(""); reload(); }}>Refresh status</button>
        </div>
      </div>
      <div className="card">
        <strong>Change key</strong>
        <div className="muted" style={{ margin: "6px 0 10px" }}>
          The new key is tested first. If it is expired or wrong, the old key stays. Get a key at https://aistudio.google.com/apikey
        </div>
        <div className="row" style={{ gap: 12, alignItems: "center", flexWrap: "wrap" }}>
          <input type="password" autoComplete="off" placeholder="AIza..." value={value}
                 onChange={(e) => setValue(e.target.value)} style={{ minWidth: 320 }} />
          <button className="btn" disabled={busy || !value.trim()} onClick={save}>{busy ? "Saving..." : "Save key"}</button>
        </div>
        {msg && <div style={{ marginTop: 10, color: fail ? "#E45467" : undefined }}>{msg}</div>}
      </div>
    </div>
  );
}