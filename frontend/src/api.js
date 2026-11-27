import { useCallback, useEffect, useState } from "react";

export const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8001";
const TOKEN = import.meta.env.VITE_API_TOKEN || "";

async function failure(res) {
  let detail = "HTTP " + res.status;
  try {
    const body = await res.json();
    if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
  } catch (e) { /* jawab JSON nahi */ }
  const e = new Error(detail);
  e.status = res.status;
  return e;
}

export async function apiGet(path) {
  const res = await fetch(BASE + path, { headers: TOKEN ? { "X-API-Key": TOKEN } : {} });
  if (!res.ok) throw await failure(res);
  return res.json();
}

export async function apiPost(path, body) {
  const headers = { "Content-Type": "application/json" };
  if (TOKEN) headers["X-API-Key"] = TOKEN;
  const res = await fetch(BASE + path, { method: "POST", headers, body: JSON.stringify(body || {}) });
  if (!res.ok) throw await failure(res);
  return res.json();
}

export function fileUrl(path) {
  return BASE + path + (TOKEN ? (path.includes("?") ? "&token=" : "?token=") + encodeURIComponent(TOKEN) : "");
}

export function useApi(path, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    setState((s) => ({ ...s, loading: true }));
    apiGet(path)
      .then((data) => live && setState({ data, error: null, loading: false }))
      .catch((error) => live && setState({ data: null, error: error.message, loading: false }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, tick, ...deps]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
export async function apiSend(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  if (TOKEN) headers["X-API-Key"] = TOKEN;
  const res = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) throw await failure(res);
  return res.json();
}
