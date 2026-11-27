import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { apiSend, useApi } from "../api.js";
import { Badge, ErrorBox, Loading } from "../ui.jsx";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const DEFAULT_TIME = "10:00";

export function pad(n) { return String(n).padStart(2, "0"); }
export function dayKey(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }

export function startOfWeek(d) {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
  return x;
}

export function monthGrid(year, month) {
  const first = new Date(year, month, 1);
  const start = startOfWeek(first);
  const weeks = Math.ceil(((first.getDay() + 6) % 7 + new Date(year, month + 1, 0).getDate()) / 7);
  const out = [];
  for (let i = 0; i < weeks * 7; i++) out.push(new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
  return out;
}

export function weekGrid(d) {
  const s = startOfWeek(d);
  return Array.from({ length: 7 }, (_, i) => new Date(s.getFullYear(), s.getMonth(), s.getDate() + i));
}

export function newWhen(video, targetDay) {
  const time = video.scheduled_at ? String(video.scheduled_at).slice(11, 16) : DEFAULT_TIME;
  return targetDay + "T" + (time || DEFAULT_TIME);
}

export function isOverdue(v, now = new Date()) {
  return v.status === "approved" && !!v.scheduled_at && new Date(v.scheduled_at) < now;
}

export function canDrop(day, today = new Date()) {
  return day >= dayKey(today);
}

function Chip({ v, now }) {
  const failed = v.status === "publish_failed";
  const late = isOverdue(v, now);
  const draggable = v.status === "approved";
  return (
    <div className={"chip" + (failed ? " bad" : late ? " late" : "")} draggable={draggable}
         onDragStart={(e) => e.dataTransfer.setData("text/plain", String(v.id))}
         title={(v.title || v.topic || "") + (late ? " (overdue)" : failed ? " (publish failed)" : "")}>
      <span className="chip-time">{v.scheduled_at ? String(v.scheduled_at).slice(11, 16) : ""}</span>
      <span className="chip-title">{v.title || v.topic || "#" + v.id}</span>
    </div>
  );
}

export default function Calendar() {
  const vids = useApi("/videos?limit=200");
  const chans = useApi("/channels");
  const pub = useApi("/publishing");
  const [view, setView] = useState("month");
  const [cursor, setCursor] = useState(new Date());
  const [channel, setChannel] = useState("");
  const [msg, setMsg] = useState(null);
  const now = new Date();
  const today = dayKey(now);

  const rows = useMemo(() => (vids.data || []).filter((v) => channel === "" || String(v.channel_id) === channel), [vids.data, channel]);
  const byDay = useMemo(() => {
    const m = {};
    rows.forEach((v) => {
      if (v.scheduled_at && ["approved", "publish_failed", "publishing", "published"].includes(v.status)) {
        const k = String(v.scheduled_at).slice(0, 10);
        (m[k] = m[k] || []).push(v);
      }
    });
    Object.values(m).forEach((a) => a.sort((x, y) => String(x.scheduled_at).localeCompare(String(y.scheduled_at))));
    return m;
  }, [rows]);
  const unscheduled = rows.filter((v) => v.status === "approved" && !v.scheduled_at);
  const overdue = rows.filter((v) => isOverdue(v, now));
  const failed = rows.filter((v) => v.status === "publish_failed");

  if (vids.error) return <ErrorBox message={vids.error} hint="Is the API server running? (port 8001)" />;
  if (vids.loading && !vids.data) return <Loading />;

  const days = view === "month" ? monthGrid(cursor.getFullYear(), cursor.getMonth()) : weekGrid(cursor);
  const title = view === "month"
    ? cursor.toLocaleString("en", { month: "long", year: "numeric" })
    : "Week of " + dayKey(days[0]);

  function move(step) {
    const c = new Date(cursor);
    if (view === "month") c.setMonth(c.getMonth() + step, 1); else c.setDate(c.getDate() + step * 7);
    setCursor(c);
  }

  async function drop(e, day) {
    e.preventDefault();
    const id = Number(e.dataTransfer.getData("text/plain"));
    const v = rows.find((r) => r.id === id);
    if (!v) return;
    if (!canDrop(day, now)) { setMsg({ ok: false, text: "You cannot schedule a video in the past." }); return; }
    try {
      await apiSend("POST", "/videos/" + id + "/schedule", { when: newWhen(v, day) });
      setMsg({ ok: true, text: "Video #" + id + " scheduled for " + day + "." });
      vids.reload();
    } catch (err) { setMsg({ ok: false, text: err.message }); }
  }

  async function unschedule(id) {
    if (!window.confirm("Remove the schedule for video #" + id + "?")) return;
    try { await apiSend("POST", "/videos/" + id + "/unschedule", {}); setMsg({ ok: true, text: "Schedule removed." }); vids.reload(); }
    catch (err) { setMsg({ ok: false, text: err.message }); }
  }

  async function retry(id) {
    try { await apiSend("POST", "/videos/" + id + "/retry-publish", {}); setMsg({ ok: true, text: "Video #" + id + " is approved again. Schedule it to retry." }); vids.reload(); }
    catch (err) { setMsg({ ok: false, text: err.message }); }
  }

  return (
    <div className="stack">
      <div className={pub.data && pub.data.auto_publish ? "ok-text" : "callout"}>
        {pub.data && pub.data.auto_publish
          ? "Auto publish is ON: scheduled videos upload automatically at their time (privacy: " + pub.data.privacy + ")."
          : "Auto publish is OFF: a schedule is only a reminder, videos will not upload by themselves. Publish them manually from the Videos page."}
      </div>
      <div className="row">
        <button className="btn" onClick={() => move(-1)} aria-label="Previous"><ChevronLeft size={16} /></button>
        <button className="btn" onClick={() => setCursor(new Date())}>Today</button>
        <button className="btn" onClick={() => move(1)} aria-label="Next"><ChevronRight size={16} /></button>
        <strong className="grow">{title}</strong>
        <select value={channel} onChange={(e) => setChannel(e.target.value)}>
          <option value="">All channels</option>
          {(chans.data || []).map((c) => <option key={c.id} value={String(c.id)}>{c.name}</option>)}
        </select>
        <div className="seg">
          <button className={"btn" + (view === "month" ? " primary" : "")} onClick={() => setView("month")}>Month</button>
          <button className={"btn" + (view === "week" ? " primary" : "")} onClick={() => setView("week")}>Week</button>
        </div>
      </div>
      {msg && <div className={msg.ok ? "ok-text" : "err-text"}>{msg.text}</div>}
      <div className="row">
        <span className="badge" style={{ color: "#E9A23B", borderColor: "#E9A23B55", background: "#E9A23B14" }}>{overdue.length} overdue</span>
        <span className="badge" style={{ color: "#E45467", borderColor: "#E4546755", background: "#E4546714" }}>{failed.length} publish failed</span>
        <span className="muted">Drag an approved video onto a day to schedule or reschedule it.</span>
      </div>
      <div className="cal">
        {DAYS.map((d) => <div key={d} className="cal-head">{d}</div>)}
        {days.map((d) => {
          const k = dayKey(d);
          const dim = view === "month" && d.getMonth() !== cursor.getMonth();
          return (
            <div key={k} className={"cal-day" + (k === today ? " today" : "") + (dim ? " dim" : "") + (view === "week" ? " tall" : "")}
                 onDragOver={(e) => e.preventDefault()} onDrop={(e) => drop(e, k)}>
              <div className="cal-num">{d.getDate()}</div>
              {(byDay[k] || []).map((v) => <Chip key={v.id} v={v} now={now} />)}
            </div>
          );
        })}
      </div>
      <div className="cols">
        <section className="panel stack">
          <h2>Approved, not scheduled ({unscheduled.length})</h2>
          {unscheduled.length === 0 ? <div className="muted">Nothing waiting.</div> : unscheduled.map((v) => <Chip key={v.id} v={v} now={now} />)}
        </section>
        <section className="panel stack">
          <h2>Needs attention</h2>
          {overdue.length + failed.length === 0 ? <div className="muted">No overdue or failed items.</div> : (
            <ul className="list">
              {overdue.map((v) => (
                <li key={v.id}><div className="grow"><div className="title">#{v.id} {v.title || v.topic}</div>
                  <div className="muted">Overdue since {String(v.scheduled_at).replace("T", " ").slice(0, 16)}</div></div>
                  <button className="btn" onClick={() => unschedule(v.id)}>Remove schedule</button></li>
              ))}
              {failed.map((v) => (
                <li key={v.id}><div className="grow"><div className="title">#{v.id} {v.title || v.topic}</div>
                  <div className="err-text">{(v.publish_error || "Publish failed").slice(0, 140)}</div></div>
                  <Badge status="publish_failed" />
                  <button className="btn primary" onClick={() => retry(v.id)}>Retry</button></li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}