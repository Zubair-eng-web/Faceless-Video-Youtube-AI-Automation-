import { useEffect, useRef, useState } from "react";
import { apiPost, fileUrl } from "../api.js";

const KEY = "chat_sessions_v1";
const TONES = ["Neutral", "Friendly", "Professional", "Creative", "Concise"];
const LENGTHS = ["Short", "Medium", "Detailed"];
const KINDS = [["description", "YouTube description"], ["post", "Social post"], ["script", "Short script"]];
const IDEAS = [
  "Give me 10 video topic ideas for a space facts channel",
  "How do I get more people to finish watching my Shorts?",
  "Write a hook for a video about why the Moon has no atmosphere",
  "Suggest a weekly posting plan for 2 channels",
];

export function replyText(r) {
  if (!r) return "";
  for (const k of ["reply", "answer", "message", "text", "response"]) if (typeof r[k] === "string") return r[k];
  return JSON.stringify(r);
}

function load() {
  try { const v = JSON.parse(window.localStorage.getItem(KEY) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; }
}
function save(list) {
  try { window.localStorage.setItem(KEY, JSON.stringify(list.slice(0, 40))); } catch (e) { /* storage band ho sakti hai */ }
}
const newChat = () => ({ id: String(Date.now()) + Math.random().toString(36).slice(2, 6), title: "New chat", messages: [] });

function Rich({ text }) {
  const parts = String(text || "").split(/```/);
  return parts.map((p, i) => i % 2 === 1
    ? <pre key={i} className="small" style={{ overflowX: "auto", background: "#F3F6FA", padding: 10, borderRadius: 8 }}>{p.replace(/^\w*\n/, "")}</pre>
    : <div key={i} style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>
        {p.split(/(\*\*[^*]+\*\*)/g).map((s, k) => s.startsWith("**") && s.endsWith("**") && s.length > 4 ? <strong key={k}>{s.slice(2, -2)}</strong> : s)}
      </div>);
}

export default function Chat() {
  const [chats, setChats] = useState(() => { const l = load(); return l.length ? l : [newChat()]; });
  const [cur, setCur] = useState(() => (chats[0] || {}).id);
  const [mode, setMode] = useState("chat");
  const [kind, setKind] = useState("description");
  const [tone, setTone] = useState("Neutral");
  const [length, setLength] = useState("Medium");
  const [lang, setLang] = useState("English");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const endRef = useRef(null);
  const chat = chats.find((c) => c.id === cur) || chats[0];

  useEffect(() => { save(chats); }, [chats]);
  useEffect(() => { if (endRef.current && endRef.current.scrollIntoView) endRef.current.scrollIntoView({ behavior: "smooth" }); }, [chat && chat.messages.length, busy]);

  function patch(id, fn) { setChats((cs) => cs.map((c) => (c.id === id ? fn(c) : c))); }
  function addChat() { const c = newChat(); setChats((cs) => [c, ...cs]); setCur(c.id); setErr(null); }
  function removeChat(id) {
    if (!window.confirm("Delete this chat?")) return;
    const rest = chats.filter((c) => c.id !== id);
    const next = rest.length ? rest : [newChat()];
    setChats(next);
    if (id === cur) setCur(next[0].id);
  }

  async function ask(message, history) {
    if (mode === "image") {
      const r = await apiPost("/create/image", { prompt: message });
      return { role: "assistant", text: "Image ready. " + r.license + ".", image: r.name };
    }
    if (mode === "content") {
      const r = await apiPost("/create/content", { kind, topic: message, language: lang });
      return { role: "assistant", text: r.text };
    }
    const style = "[Reply style: tone=" + tone + ", length=" + length + ", language=" + lang + "] ";
    const r = await apiPost("/chat", { message: style + message, history });
    return { role: "assistant", text: replyText(r) };
  }

  async function send(raw, replaceLast = false) {
    const message = (raw || "").trim();
    if (!message || busy || !chat) return;
    setBusy(true); setErr(null);
    const base = replaceLast ? chat.messages.slice(0, -1) : chat.messages;
    const history = base.filter((m) => !m.image).map((m) => ({ role: m.role, content: m.text }));
    patch(chat.id, (c) => ({ ...c, title: c.title === "New chat" ? message.slice(0, 40) : c.title,
      messages: replaceLast ? c.messages.slice(0, -1) : [...c.messages, { role: "user", text: message }] }));
    if (replaceLast) patch(chat.id, (c) => ({ ...c, messages: c.messages.filter((m, i) => !(i === c.messages.length - 1 && m.role === "assistant")) }));
    setText("");
    try {
      const reply = await ask(message, history);
      patch(chat.id, (c) => ({ ...c, messages: [...c.messages, reply] }));
    } catch (e) { setErr(e.message); }
    setBusy(false);
  }

  function regenerate() {
    const last = [...chat.messages].reverse().find((m) => m.role === "user");
    if (last) send(last.text, true);
  }
  const lastIsAssistant = chat && chat.messages.length > 0 && chat.messages[chat.messages.length - 1].role === "assistant";

  return (
    <div style={{ display: "grid", gridTemplateColumns: "240px 1fr", gap: 16, minHeight: 560 }}>
      <aside className="panel stack" style={{ alignContent: "start" }}>
        <button className="btn primary" onClick={addChat}>+ New chat</button>
        {chats.map((c) => (
          <div key={c.id} className="row" style={{ background: c.id === cur ? "#E6FAFB" : "transparent", borderRadius: 8, padding: "4px 6px" }}>
            <a href="#/chat" className="grow title" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
               onClick={(e) => { e.preventDefault(); setCur(c.id); setErr(null); }}>{c.title}</a>
            <button className="btn" aria-label="Delete chat" onClick={() => removeChat(c.id)}>x</button>
          </div>
        ))}
        <div className="muted">Chats are saved in this browser only.</div>
      </aside>
      <section className="panel stack" style={{ alignContent: "start" }}>
        <div className="row" style={{ flexWrap: "wrap" }}>
          {[["chat", "Chat"], ["content", "Write content"], ["image", "Create image"]].map(([k, l]) => (
            <button key={k} className={"btn" + (mode === k ? " primary" : "")} onClick={() => setMode(k)}>{l}</button>))}
          <span className="grow" />
          {mode === "content" && <select value={kind} onChange={(e) => setKind(e.target.value)}>{KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>}
          {mode !== "image" && <input style={{ width: 110 }} value={lang} onChange={(e) => setLang(e.target.value)} placeholder="Language" />}
          {mode === "chat" && <>
            <select value={tone} onChange={(e) => setTone(e.target.value)}>{TONES.map((t) => <option key={t}>{t}</option>)}</select>
            <select value={length} onChange={(e) => setLength(e.target.value)}>{LENGTHS.map((t) => <option key={t}>{t}</option>)}</select></>}
        </div>
        <div className="muted">
          {mode === "chat" ? "Each message uses 1 Gemini request. Tone, length and language are sent as a style note."
            : mode === "content" ? "Writes text with the Create Studio writer (1 Gemini request). Check facts before publishing."
            : "Creates an image (1 Gemini image request). Check Gemini terms before commercial use."}
        </div>
        <div className="stack" style={{ maxHeight: 460, overflowY: "auto" }}>
          {chat && chat.messages.length === 0 && (
            <div className="stack"><strong>How can I help?</strong>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 10 }}>
                {IDEAS.map((i) => <button key={i} className="btn" style={{ textAlign: "left" }} onClick={() => { setMode("chat"); setText(i); }}>{i}</button>)}
              </div></div>)}
          {chat && chat.messages.map((m, i) => (
            <div key={i} className="stack" style={{ background: m.role === "user" ? "#F3F6FA" : "#FFFFFF", border: "1px solid #E3EAF2", borderRadius: 10, padding: 12 }}>
              <div className="muted">{m.role === "user" ? "You" : "Assistant"}</div>
              <Rich text={m.text} />
              {m.image && <img alt="" style={{ maxWidth: 420, borderRadius: 8 }} src={fileUrl("/create/file/" + m.image)} />}
              {m.role === "assistant" && <div className="row">
                <button className="btn" onClick={() => navigator.clipboard && navigator.clipboard.writeText(m.text)}>Copy</button>
                {m.image && <a className="btn" href={fileUrl("/create/file/" + m.image)} download={m.image}>Download</a>}
              </div>}
            </div>))}
          {busy && <div className="muted">Thinking...</div>}
          <div ref={endRef} />
        </div>
        {err && <div className="err-text">{err}</div>}
        <div className="row">
          <textarea className="grow" rows={2} value={text} placeholder={mode === "image" ? "Describe the image" : mode === "content" ? "Topic" : "Message the assistant"}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(text); } }} />
          <button className="btn primary" disabled={busy || !text.trim()} onClick={() => send(text)}>Send</button>
          <button className="btn" disabled={busy || !lastIsAssistant} onClick={regenerate}>Regenerate</button>
        </div>
      </section>
    </div>
  );
}