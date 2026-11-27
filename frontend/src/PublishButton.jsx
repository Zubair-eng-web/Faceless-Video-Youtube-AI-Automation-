import { useState } from "react";
import { apiPost } from "./api.js";

function friendly(m) {
  if (/channel/i.test(m)) return "This video has no YouTube channel. Connect a channel on the Channels page first.";
  if (/compliance|license|duplicate|gap/i.test(m)) return "Blocked by the compliance check. Open the video and review the originality and license report.";
  if (/limit|quota|429/i.test(m)) return "Daily upload limit reached. Try again tomorrow.";
  return "Publish failed. Please check the video status and try again.";
}

export default function PublishButton({ video, onDone }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const status = video.status;
  const isLong = (video.kind || video.type) === "long";
  const canApprove = status === "ready" || status === "needs_review";
  const canPublish = status === "approved" || status === "publish_failed";

  if (status === "published") return <span className="badge">Published</span>;
  if (!canApprove && !canPublish) return null;

  async function run() {
    setMsg("");
    if (canApprove) {
      if (!window.confirm("Have you reviewed this video (facts, visuals, audio)? Approve it now?")) return;
      setBusy(true);
      try {
        await apiPost(isLong ? `/videos/${video.id}/long/approve` : `/videos/${video.id}/approve`, {});
        setMsg("Approved. Click Publish to upload.");
        if (onDone) onDone();
      } catch (e) {
        setMsg("Approve failed. Please try again.");
      }
      setBusy(false);
      return;
    }
    if (!window.confirm("Upload this video to YouTube now? It needs a connected channel.")) return;
    setBusy(true);
    try {
      const path = status === "publish_failed" ? "retry-publish" : "publish";
      await apiPost(`/videos/${video.id}/${path}`, {});
      setMsg("Sent to YouTube.");
      if (onDone) onDone();
    } catch (e) {
      setMsg(friendly(String(e.message || e)));
    }
    setBusy(false);
  }

  return (
    <span>
      <button className="btn" disabled={busy} onClick={run}>
        {busy ? "Working..." : canApprove ? "Approve" : "Publish to YouTube"}
      </button>
      {msg && <div style={{ fontSize: 12, marginTop: 4 }}>{msg}</div>}
    </span>
  );
}