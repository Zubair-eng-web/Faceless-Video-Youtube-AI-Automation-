import { useApi } from "../api.js";
import { ErrorBox, Loading } from "../ui.jsx";
import { Table, listOf } from "../generic.jsx";

function Block({ title, path, note }) {
  const r = useApi(path);
  return (
    <section className="panel stack">
      <h2>{title}</h2>
      {r.error ? <ErrorBox message={r.error} hint={note} /> : (r.loading && !r.data ? <Loading /> : <Table rows={listOf(r.data)} />)}
    </section>
  );
}

export default function VoiceLibrary() {
  return (
    <div className="stack">
      <Block title="Character and narrator profiles" path="/library/profiles" note="Profiles API not reachable." />
      <Block title="Available voices" path="/library/voices" note="Voices API not reachable." />
      <Block title="Pronunciation rules" path="/library/pronunciations" note="Pronunciation API not reachable." />
      <p className="muted">Read-only view. Creating profiles and testing pronunciation is still in the legacy dashboard (AI Voiceover page).</p>
    </div>
  );
}