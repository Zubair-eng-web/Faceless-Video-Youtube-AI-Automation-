const ITEMS = [
  ["#/create", "Short or single Long video", "Topic, duration, language and channel in one form."],
  ["#/long", "Long-form and series", "10-20 minute 16:9 episodes with chapters."],
  ["#/multi", "Multi-Topic video", "Several subtopics in one long video."],
  ["#/documentary", "Documentary", "History, science, tech or biography with a sources report."],
  ["#/news", "News and Talk Show", "Multi-speaker script, lower-thirds and ticker."],
  ["#/shayari", "Shayari Studio", "Poetry videos with recitation, music and captions."],
  ["#/research", "Research and titles", "Find topics, score them, get title ideas."],
  ["#/queue", "Render Queue", "Queue jobs so one heavy render runs at a time."],
];

export default function ContentHub() {
  return (
    <div className="stack">
      <div className="muted">Choose what you want to create. Each card opens the full page for it.</div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))", gap: 16 }}>
        {ITEMS.map(([href, title, text]) => (
          <a key={href} href={href} className="panel stack" style={{ textDecoration: "none", color: "inherit" }}>
            <h2>{title}</h2><div className="muted">{text}</div>
          </a>
        ))}
      </div>
    </div>
  );
}