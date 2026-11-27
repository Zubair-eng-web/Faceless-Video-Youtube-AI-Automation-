import { useState } from "react";
import { apiSend } from "./api.js";

export default function DeleteButton({ id, label = "Delete", onDone, onError }) {
  const [busy, setBusy] = useState(false);
  async function remove() {
    if (!window.confirm("Delete video #" + id + "? Files of this video are removed. A video already on YouTube stays there.")) return;
    setBusy(true);
    try {
      await apiSend("DELETE", "/videos/" + id + "?force=false");
      if (onDone) onDone(id);
    } catch (e) {
      if (window.confirm("The server refused: " + e.message + "\n\nForce delete anyway?")) {
        try { await apiSend("DELETE", "/videos/" + id + "?force=true"); if (onDone) onDone(id); }
        catch (e2) { if (onError) onError(e2.message); }
      }
    }
    setBusy(false);
  }
  return <button className="btn" disabled={busy} onClick={remove} style={{ color: "#E45467" }}>{busy ? "Deleting..." : label}</button>;
}