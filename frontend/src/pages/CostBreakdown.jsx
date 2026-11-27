import { useApi } from "../api.js";
import { Table } from "../generic.jsx";

export default function CostBreakdown() {
  const c = useApi("/cost/breakdown");
  return (
    <section className="panel stack">
      <h2>Estimate by channel and video</h2>
      {c.error ? <div className="muted">Breakdown unavailable right now.</div> : !c.data ? <div className="muted">Loading...</div> : (
        <>
          <Table rows={c.data.channels} />
          <h3>Recent videos</h3>
          <Table rows={c.data.videos} />
          <div className="muted">{c.data.note}</div>
        </>
      )}
    </section>
  );
}