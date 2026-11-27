import { useEffect, useRef, useState } from "react";

const COLORS = {
  ready: "#16A36A", approved: "#16A36A", published: "#7655E9", needs_review: "#E9A23B",
  queued: "#718096", generating: "#16A6C5", scheduled: "#16A6C5", publishing: "#16A6C5",
  failed: "#E45467", publish_failed: "#E45467", rejected: "#E45467",
};

export function Badge({ status }) {
  const c = COLORS[status] || "#718096";
  return <span className="badge" style={{ color: c, borderColor: c + "55", background: c + "14" }}>{status}</span>;
}

export function Loading() {
  return <div className="skeleton"><div /><div /><div /></div>;
}

export function ErrorBox({ message, hint }) {
  return (
    <div className="error-box">
      <strong>Something went wrong:</strong> {message}
      {hint && <div className="muted">{hint}</div>}
    </div>
  );
}

export function reducedMotion() {
  try { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; }
}

export function CountUp({ value, duration = 700 }) {
  const target = Number(value) || 0;
  const [shown, setShown] = useState(reducedMotion() ? target : 0);
  const from = useRef(0);
  useEffect(() => {
    if (reducedMotion()) { setShown(target); return undefined; }
    const start = performance.now();
    const base = from.current;
    let raf;
    const step = (now) => {
      const t = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      setShown(Math.round(base + (target - base) * eased));
      if (t < 1) raf = requestAnimationFrame(step); else from.current = target;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return <>{shown}</>;
}
export function Meter({ label, value, unit = "%", warnAt = 85 }) {
  const known = value !== null && value !== undefined;
  const pct = known ? Math.min(Math.max(Number(value), 0), 100) : 0;
  const hot = known && pct >= warnAt;
  return (
    <div className="meter">
      <div className="row"><span className="muted grow">{label}</span><strong>{known ? Math.round(pct) + unit : "\u2014"}</strong></div>
      <div className="bar"><div style={{ width: pct + "%", background: hot ? "var(--err)" : undefined }} /></div>
    </div>
  );
}
