export function cell(v) {
  if (v === null || v === undefined) return "-";
  if (typeof v === "object") return JSON.stringify(v).slice(0, 80);
  return String(v);
}
export function listOf(d) {
  if (Array.isArray(d)) return d;
  if (d && typeof d === "object") {
    for (const k of Object.keys(d)) if (Array.isArray(d[k])) return d[k];
  }
  return [];
}
export function Table({ rows }) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return <div className="muted">Nothing to show yet.</div>;
  const cols = [];
  list.forEach((r) => Object.keys(r || {}).forEach((k) => { if (!cols.includes(k) && cols.length < 8) cols.push(k); }));
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="table" style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead><tr>{cols.map((c) => <th key={c} style={{ textAlign: "left", padding: "6px 8px" }}>{c}</th>)}</tr></thead>
        <tbody>{list.map((r, i) => (
          <tr key={i}>{cols.map((c) => <td key={c} style={{ padding: "6px 8px" }}>{cell((r || {})[c])}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}
export function Kv({ obj, prefix = "" }) {
  const rows = [];
  const walk = (o, p) => Object.keys(o || {}).forEach((k) => {
    const v = o[k];
    if (v && typeof v === "object" && !Array.isArray(v)) walk(v, p + k + ".");
    else rows.push([p + k, cell(v)]);
  });
  walk(obj, prefix);
  if (!rows.length) return <div className="muted">No data.</div>;
  return <ul className="list">{rows.map(([k, v]) => <li key={k}><span className="grow title">{k}</span><span>{v}</span></li>)}</ul>;
}