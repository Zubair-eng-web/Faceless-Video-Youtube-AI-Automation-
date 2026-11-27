import { useState } from "react";
import { useApi } from "../api.js";
import { CountUp, ErrorBox, Loading, Meter } from "../ui.jsx";
import CostBreakdown from "./CostBreakdown.jsx";

export function barPct(n, max) {
  return max > 0 ? Math.min(100, Math.round((n / max) * 100)) : 0;
}

export function loadAlert() {
  try { return Number(window.localStorage.getItem("gemini_alert") || 0); } catch (e) { return 0; }
}

export function overAlert(today, threshold) {
  return threshold > 0 && today >= threshold;
}

export default function Cost() {
  const { data, error, loading, reload } = useApi("/usage");
  const [alert, setAlert] = useState(loadAlert());
  const [draft, setDraft] = useState(String(loadAlert() || ""));
  if (error) return <ErrorBox message={error} hint="Is the API server running? (port 8001)" />;
  if (loading && !data) return <Loading />;
  const days = data.gemini_days || [];
  const peak = Math.max(1, ...days.map((d) => d.requests));
  const week = days.reduce((a, d) => a + d.requests, 0);
  function save() {
    const n = Math.max(0, Math.floor(Number(draft) || 0));
    try { window.localStorage.setItem("gemini_alert", String(n)); } catch (e) { /* storage band ho sakti hai */ }
    setAlert(n);
  }
  return (
    <div className="stack">
      <div className="callout">This page only shows the <strong>request count</strong> (this app's own record). Real Google billing and money amounts are not shown here: check Google AI Studio / Cloud Billing. YouTube units are only an <strong>estimate</strong>.</div>
      {overAlert(data.gemini_today, alert) && <div className="error-box">Alert: today's Gemini requests ({data.gemini_today}) reached your limit ({alert}).</div>}
      <div className="row"><button className="btn" onClick={reload}>Refresh</button></div>
      <div className="metrics">
        <div className="metric"><div className="metric-value"><CountUp value={data.gemini_today} /></div><div className="metric-label">Gemini requests today</div></div>
        <div className="metric"><div className="metric-value"><CountUp value={week} /></div><div className="metric-label">Last 7 days (requests)</div></div>
        <div className="metric"><div className="metric-value"><CountUp value={data.uploads_today} /></div><div className="metric-label">Uploads today</div></div>
        <div className="metric"><div className="metric-value"><CountUp value={data.youtube_uploads_left_estimate} /></div><div className="metric-label">Uploads left (estimate)</div></div>
      </div>
      <div className="cols">
        <section className="panel stack">
          <h2>Gemini requests (7 days)</h2>
          <div className="chart">
            {days.map((d) => (
              <div className="col" key={d.day} title={d.day + ": " + d.requests}>
                <span>{d.requests}</span><div style={{ height: barPct(d.requests, peak) + "%" }} /><span>{d.day.slice(5)}</span>
              </div>
            ))}
          </div>
          <div className="muted">Monthly totals are not available: the backend returns 7 days only.</div>
        </section>
        <section className="panel stack">
          <h2>Quota</h2>
          {data.gemini_limit > 0
            ? <Meter label={"Gemini daily limit (" + data.gemini_today + "/" + data.gemini_limit + ")"} value={barPct(data.gemini_today, data.gemini_limit)} />
            : <div className="muted">Gemini daily limit is not set (DAILY_GEMINI_LIMIT).</div>}
          <Meter label={"Uploads (" + data.uploads_today + "/" + data.upload_limit + ")"} value={barPct(data.uploads_today, data.upload_limit)} />
          <Meter label={"YouTube units estimate (" + data.youtube_units_estimate + "/" + data.youtube_units_quota + ")"} value={barPct(data.youtube_units_estimate, data.youtube_units_quota)} />
          <div className="muted">{data.note}</div>
        </section>
      </div>
      <CostBreakdown />
      <section className="panel stack">
        <h2>Spending alert</h2>
        <div className="muted">An alert appears above when daily Gemini requests reach this limit. It is saved in this browser only (not on the server). 0 = off.</div>
        <div className="row">
          <input type="number" min="0" value={draft} onChange={(e) => setDraft(e.target.value)} />
          <button className="btn primary" onClick={save}>Save</button>
        </div>
      </section>
    </div>
  );
}