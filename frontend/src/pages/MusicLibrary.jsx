import { useEffect, useRef, useState } from "react";
import { apiGet, fileUrl } from "../api.js";
import {
  musicPreferenceLabel,
  readMusicPreferences,
  saveMusicPreferences,
} from "../musicPrefs.js";

function duration(seconds) {
  if (!Number.isFinite(Number(seconds))) return "—";
  const total = Math.round(Number(seconds));
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

function TrackCard({ track, selected, onSelect, previewRef }) {
  const playable = track.license_status === "verified";
  return (
    <article className={"music-card" + (selected ? " selected" : "")}>
      <div className="music-card-top">
        <div className="music-icon">♫</div>
        <div className="grow">
          <div className="music-track-title">{track.title}</div>
          <div className="muted">{track.artist || "Unknown artist"} · {duration(track.duration_seconds)}</div>
        </div>
        {selected && <span className="music-selected">Selected</span>}
      </div>
      <p className="muted music-description">{track.description}</p>
      <div className="music-tags">
        {(track.categories || []).map((id) => <span className="music-tag" key={id}>{id.replace(/-/g, " ")}</span>)}
      </div>
      {playable ? (
        <audio
          className="music-player"
          controls
          preload="none"
          src={fileUrl("/music/file?id=" + encodeURIComponent(track.id))}
          onPlay={(event) => {
            if (previewRef.current && previewRef.current !== event.currentTarget) previewRef.current.pause();
            previewRef.current = event.currentTarget;
          }}
        />
      ) : <div className="callout">This local track has no verified license record, so it cannot be previewed or selected for rendering.</div>}
      <div className="music-card-footer">
        <span className={playable ? "music-license" : "muted"}>
          {playable ? "License verified" : "License unverified"}
        </span>
        <div className="row">
          {track.source_url && <a className="btn" href={track.source_url} target="_blank" rel="noreferrer">Track source</a>}
          {track.license_url && <a className="btn" href={track.license_url} target="_blank" rel="noreferrer">License</a>}
          <button className={"btn" + (selected ? " primary" : "")} disabled={!playable} onClick={() => onSelect(track)}>
            {selected ? "Selected" : "Use this track"}
          </button>
        </div>
      </div>
    </article>
  );
}

export default function MusicLibrary() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [library, setLibrary] = useState({ items: [], categories: [], total: 0 });
  const [error, setError] = useState("");
  const [preferences, setPreferences] = useState(readMusicPreferences);
  const [recommendText, setRecommendText] = useState("");
  const [recommendation, setRecommendation] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const previewRef = useRef(null);

  useEffect(() => {
    const timer = setTimeout(() => setSearch(query.trim()), 250);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams();
    if (search) params.set("q", search);
    if (category) params.set("category", category);
    apiGet("/music/library" + (params.size ? "?" + params.toString() : ""))
      .then((data) => { if (active) { setLibrary(data); setError(""); } })
      .catch((e) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [search, category]);

  function updatePreferences(next) {
    setPreferences(next);
    setNotice(saveMusicPreferences(next) ? "" : "Could not save music preferences in this browser.");
  }

  function selectTrack(track) {
    updatePreferences({ ...preferences, mode: "manual", trackId: track.id, trackTitle: track.title });
  }

  async function recommend() {
    if (!recommendText.trim()) return;
    setBusy(true);
    setNotice("");
    try {
      const result = await apiGet("/music/recommend?text=" + encodeURIComponent(recommendText.trim()));
      setRecommendation(result);
    } catch (e) {
      setNotice(e.message);
    } finally {
      setBusy(false);
    }
  }

  const selectedLabel = musicPreferenceLabel(preferences, library.items);
  const baseMusicVolume = preferences.volume ?? (preferences.duck ? 0.25 : 0.12);
  return (
    <div className="stack music-library">
      <section className="music-hero">
        <div className="music-eyebrow">CREATOR STUDIO · AUDIO LIBRARY</div>
        <h2>Make every story sound intentional.</h2>
        <p>Browse licensed, locally stored tracks, preview the full audio, or let mood matching select music from your script.</p>
        <div className="music-hero-stats">
          <span><strong>{library.total}</strong> library tracks</span>
          <span><strong>{library.categories.length}</strong> mood categories</span>
          <span className="music-active-choice"><strong>Current:</strong> {selectedLabel}</span>
        </div>
      </section>

      <section className="panel stack">
        <div className="row">
          <div className="grow">
            <h2>Selection & mix</h2>
            <div className="muted">Automatic selection reads the topic and narration. Music loops or trims to the video length, fades smoothly, and ducks under voice-over.</div>
          </div>
          <button className={"btn" + (preferences.mode === "auto" ? " primary" : "")}
            onClick={() => updatePreferences({ ...preferences, mode: "auto", trackId: null, trackTitle: null })}>
            Use AI mood matching
          </button>
        </div>
        <div className="form">
          <label className="field">Background music volume ({Math.round(baseMusicVolume * 100)}%)
            <input type="range" min="0" max="0.5" step="0.01" value={baseMusicVolume}
              onChange={(e) => updatePreferences({ ...preferences, volume: Number(e.target.value) })} />
          </label>
          <label className="field check">
            <input type="checkbox" checked={preferences.duck}
              onChange={(e) => updatePreferences({ ...preferences, duck: e.target.checked })} />
            Lower music while narration is speaking
          </label>
        </div>
        {notice && <div className="err-text">{notice}</div>}
        <div className="muted">Volume is a linear mix control. When enabled, voice-over ducking further reduces music during speech.</div>
      </section>

      <section className="panel stack">
        <h2>Find a mood match</h2>
        <div className="row">
          <input className="grow" value={recommendText} onChange={(e) => setRecommendText(e.target.value)}
            placeholder="Describe the video topic or paste a short script excerpt" />
          <button className="btn primary" disabled={busy || !recommendText.trim()} onClick={recommend}>
            {busy ? "Matching..." : "Suggest a track"}
          </button>
        </div>
        {recommendation && (
          <div className="row music-recommendation">
            <div className="grow"><strong>{recommendation.title}</strong> · {recommendation.artist}
              <span className="muted"> — mood match: {recommendation.matched_mood}</span></div>
            <button className="btn" onClick={() => selectTrack(recommendation)}>Use suggested track</button>
          </div>
        )}
      </section>

      <section className="panel stack">
        <div className="row">
          <input className="grow" type="search" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search title, artist, mood, or description" />
          <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter tracks by mood">
            <option value="">All categories</option>
            {library.categories.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
          </select>
        </div>
        {error && <div className="error-box">{error}</div>}
        {!error && <div className="muted">{library.items.length} track{library.items.length === 1 ? "" : "s"} shown. Licensed tracks can be previewed and selected; source/license details are recorded per track.</div>}
        <div className="music-grid">
          {library.items.map((track) => (
            <TrackCard key={track.id} track={track} selected={preferences.mode === "manual" && preferences.trackId === track.id}
              onSelect={selectTrack} previewRef={previewRef} />
          ))}
        </div>
        {!error && library.items.length === 0 && <div className="empty">No tracks match these filters.</div>}
      </section>
    </div>
  );
}
