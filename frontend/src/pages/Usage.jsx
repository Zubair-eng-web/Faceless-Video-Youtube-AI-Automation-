import { useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";
import { Kv } from "../generic.jsx";

export default function Usage() {
  const u = useApi("/usage");
  if (u.error) return <ErrorBox message={u.error} hint="Is the API server running? (port 8001)" />;
  if (u.loading && !u.data) return <Loading />;
  return (
    <div className="stack">
      <div className="row"><button className="btn" onClick={u.reload}>Refresh</button></div>
      <section className="panel stack">
        <h2>Gemini requests and YouTube quota</h2>
        <Kv obj={u.data} />
        <p className="muted">These are request counts and quota estimates, not a real bill.</p>
      </section>
    </div>
  );
}