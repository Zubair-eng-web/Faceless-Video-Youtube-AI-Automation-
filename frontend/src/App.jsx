import { useEffect, useState } from "react";
import { SlidersHorizontal, Activity, BarChart3, Bell, KeyRound, Scissors, CalendarDays, ClipboardCheck, Feather, Film, FolderOpen, Gauge, HeartPulse, LayoutDashboard, PanelLeftClose, PanelLeftOpen, BookOpen, Layers, Newspaper, Plus, Settings as Cog, Tv, Video, Wallet, Music2 } from "lucide-react";
import Dashboard from "./pages/Dashboard.jsx";
import Videos from "./pages/Videos.jsx";
import Create from "./pages/Create.jsx";
import Shayari from "./pages/Shayari.jsx";
import Long from "./pages/Long.jsx";
import Channels from "./pages/Channels.jsx";
import Analytics from "./pages/Analytics.jsx";
import Settings from "./pages/Settings.jsx";
import Approvals from "./pages/Approvals.jsx";
import Production from "./pages/Production.jsx";
import Cost from "./pages/Cost.jsx";
import Health from "./pages/Health.jsx";
import Calendar from "./pages/Calendar.jsx";
import Assets from "./pages/Assets.jsx";
import Notifications from "./pages/Notifications.jsx";
import Repurpose from "./pages/Repurpose.jsx";
import GeminiKey from "./pages/GeminiKey.jsx";
import Multi from "./pages/Multi.jsx";
import Documentary from "./pages/Documentary.jsx";
import News from "./pages/News.jsx";
import SceneEdit from "./pages/SceneEdit.jsx";
import { MessageSquare, Image as ImageIcon, Mic, Languages, PieChart, ListChecks } from "lucide-react";
import Chat from "./pages/Chat.jsx";
import Projects from "./pages/Projects.jsx";
import Variations from "./pages/Variations.jsx";
import Thumbnails from "./pages/Thumbnails.jsx";
import VoiceLibrary from "./pages/VoiceLibrary.jsx";
import Usage from "./pages/Usage.jsx";
import Queue from "./pages/Queue.jsx";
import QA from "./pages/QA.jsx";
import Storyboard from "./pages/Storyboard.jsx";
import AudioLab from "./pages/AudioLab.jsx";
import Backups from "./pages/Backups.jsx";
import Research from "./pages/Research.jsx";
import Sources from "./pages/Sources.jsx";
import ContentHub from "./pages/ContentHub.jsx";
import CreateStudio from "./pages/CreateStudio.jsx";
import Performance from "./pages/Performance.jsx";
import { TrendingUp } from "lucide-react";
import { DatabaseBackup } from "lucide-react";
import { ShieldCheck } from "lucide-react";
import MusicLibrary from "./pages/MusicLibrary.jsx";

const PAGES = [
  { id: "dashboard", label: "Dashboard", accent: "#7655E9", icon: LayoutDashboard, view: Dashboard },
  { id: "hub", label: "Content Hub", accent: "#00A8B5", icon: Layers, view: ContentHub },
  { id: "studio", label: "Create Studio", accent: "#00A8B5", icon: ImageIcon, view: CreateStudio },
  { id: "music", label: "Music Library", accent: "#9B51E0", icon: Music2, view: MusicLibrary },
  { id: "create", label: "Create Video", accent: "#16A6C5", icon: Plus, view: Create },
  { id: "videos", label: "Videos", accent: "#0F9D8A", icon: Video, view: Videos },
  { id: "shayari", label: "Shayari Studio", accent: "#9B51E0", icon: Feather, view: Shayari },
  { id: "long", label: "Long-form", accent: "#D9822B", icon: Film, view: Long },
  { id: "multi", label: "Multi-Topic", accent: "#D9822B", icon: Layers, view: Multi },
  { id: "documentary", label: "Documentary", accent: "#0F9D8A", icon: BookOpen, view: Documentary },
  { id: "news", label: "News & Talk Show", accent: "#E4572E", icon: Newspaper, view: News },
  { id: "calendar", label: "Content Calendar", accent: "#7655E9", icon: CalendarDays, view: Calendar },
  { id: "approvals", label: "Approval Center", accent: "#E9A23B", icon: ClipboardCheck, view: Approvals },
  { id: "production", label: "Production", accent: "#16A6C5", icon: Gauge, view: Production },
  { id: "queue", label: "Render Queue", accent: "#16A6C5", icon: ListChecks, view: Queue },
  { id: "qa", label: "Quality Check", accent: "#0F9D8A", icon: ShieldCheck, view: QA },
  { id: "storyboard", label: "Storyboard", accent: "#D9822B", icon: Film, view: Storyboard },
  { id: "audiolab", label: "Audio Lab", accent: "#9B51E0", icon: Mic, view: AudioLab },
  { id: "research", label: "Research & Thumbnails", accent: "#D6458A", icon: TrendingUp, view: Research },
  { id: "performance", label: "Performance", accent: "#D6458A", icon: BarChart3, view: Performance },
  { id: "sources", label: "Sources & Licenses", accent: "#0F9D8A", icon: BookOpen, view: Sources },
  { id: "channels", label: "Channels", accent: "#E4572E", icon: Tv, view: Channels },
  { id: "analytics", label: "Analytics", accent: "#D6458A", icon: BarChart3, view: Analytics },
  { id: "assets", label: "Asset Manager", accent: "#0F9D8A", icon: FolderOpen, view: Assets },
  { id: "cost", label: "Cost Intelligence", accent: "#16A36A", icon: Wallet, view: Cost },
  { id: "health", label: "System Health", accent: "#E45467", icon: HeartPulse, view: Health },
  { id: "scenes", label: "Scene Editor", accent: "#16A6C5", icon: SlidersHorizontal, view: SceneEdit },
  { id: "repurpose", label: "Repurposing Studio", accent: "#D6458A", icon: Scissors, view: Repurpose },
  { id: "notifications", label: "Notifications", accent: "#E9A23B", icon: Bell, view: Notifications },
  { id: "gemini", label: "Gemini Key", accent: "#7655E9", icon: KeyRound, view: GeminiKey },
  { id: "chat", label: "Chat Assistant", accent: "#7655E9", icon: MessageSquare, view: Chat },
  { id: "projects", label: "My Projects", accent: "#16A6C5", icon: ListChecks, view: Projects },
  { id: "variations", label: "Variations", accent: "#D9822B", icon: Languages, view: Variations },
  { id: "thumbnails", label: "Thumbnail Studio", accent: "#D6458A", icon: ImageIcon, view: Thumbnails },
  { id: "voices", label: "Voice Library", accent: "#9B51E0", icon: Mic, view: VoiceLibrary },
  { id: "usage", label: "Usage", accent: "#16A36A", icon: PieChart, view: Usage },
  { id: "backups", label: "Backup & Recovery", accent: "#5B6B85", icon: DatabaseBackup, view: Backups },
  { id: "settings", label: "Settings", accent: "#5B6B85", icon: Cog, view: Settings },
];

function currentId() {
  const id = window.location.hash.replace("#/", "");
  return PAGES.some((p) => p.id === id) ? id : "dashboard";
}

function savedCollapsed() {
  try { return window.localStorage.getItem("sidebar") === "collapsed"; } catch (e) { return false; }
}

export default function App() {
  const [id, setId] = useState(currentId());
  const [collapsed, setCollapsed] = useState(savedCollapsed());
  useEffect(() => {
    const on = () => setId(currentId());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  function toggle() {
    const next = !collapsed;
    setCollapsed(next);
    try { window.localStorage.setItem("sidebar", next ? "collapsed" : "open"); } catch (e) { /* storage band ho sakti hai */ }
  }
  const page = PAGES.find((p) => p.id === id);
  const View = page.view;
  return (
    <div className={"shell" + (collapsed ? " collapsed" : "")} style={{ "--accent": page.accent }}>
      <aside className="sidebar">
        <div className="brand-row">
          <div className="logo"><Activity size={20} /></div>
          <div className="brand">AI Creator Studio</div>
          <button className="toggle" onClick={toggle} title={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-label="Sidebar toggle">
            {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>
        </div>
        <nav>
          {PAGES.map((p) => {
            const Icon = p.icon;
            return (
              <a key={p.id} href={"#/" + p.id} title={p.label} className={"nav" + (p.id === id ? " active" : "")}
                 style={{ "--item": p.accent }}>
                <span className="icon"><Icon size={19} /></span><span className="label">{p.label}</span>
              </a>
            );
          })}
        </nav>
        <div className="foot">Legacy dashboard (port 8501): AI Draft is still there.</div>
      </aside>
      <main className="main">
        <header className="page-head">
          <h1>{page.label}</h1>
        </header>
        <div className="view" key={id}><View /></div>
      </main>
    </div>
  );
}