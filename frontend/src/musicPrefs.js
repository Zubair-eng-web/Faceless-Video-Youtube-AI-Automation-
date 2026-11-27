const KEY = "creator-studio-music";

export function readMusicPreferences() {
  const defaults = { mode: "auto", trackId: null, trackTitle: null, volume: null, duck: true };
  try {
    const saved = JSON.parse(window.localStorage.getItem(KEY) || "{}");
    if (!saved || typeof saved !== "object") return defaults;
    const volume = saved.volume === null || saved.volume === undefined ? NaN : Number(saved.volume);
    return {
      mode: saved.mode === "manual" ? "manual" : "auto",
      trackId: typeof saved.trackId === "string" ? saved.trackId : null,
      trackTitle: typeof saved.trackTitle === "string" ? saved.trackTitle : null,
      volume: Number.isFinite(volume) && volume >= 0 && volume <= 1 ? volume : null,
      duck: saved.duck !== false,
    };
  } catch (e) {
    return defaults;
  }
}

export function saveMusicPreferences(preferences) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(preferences));
  } catch (e) {
    return false;
  }
  return true;
}

export function musicRequestOptions() {
  const preferences = readMusicPreferences();
  return {
    music_mode: preferences.mode,
    music_track_id: preferences.mode === "manual" ? preferences.trackId : null,
    music_volume: preferences.volume,
    music_duck: preferences.duck,
  };
}

export function musicPreferenceLabel(preferences, tracks = []) {
  if (preferences.mode !== "manual") return "Automatic mood matching";
  const track = tracks.find((item) => item.id === preferences.trackId);
  return track ? `${track.title} — ${track.artist}` :
    preferences.trackTitle || "Manual track (choose a library track)";
}
