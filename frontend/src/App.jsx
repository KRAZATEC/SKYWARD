import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bell,
  BrainCircuit,
  CheckCircle2,
  Clock3,
  Eye,
  Images,
  LayoutDashboard,
  MapPin,
  Menu,
  MessageSquare,
  Plus,
  Radio,
  RefreshCw,
  Search,
  Send,
  Settings,
  Shield,
  Siren,
  Square,
  Wifi,
  X,
  Zap,
} from "lucide-react";

const TelemetryChart = lazy(() => import("./components/TelemetryChart.jsx"));

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";
const SCENARIOS = [
  { value: "normal", label: "Normal patrol" },
  { value: "person_passing", label: "Person passing through" },
  { value: "loitering", label: "Person loitering" },
  { value: "repeated_vehicle", label: "Repeated vehicle" },
  { value: "restricted_entry", label: "Restricted entry" },
  { value: "telemetry_anomaly", label: "Telemetry anomaly" },
];

const NAV_ITEMS = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Live Monitoring", icon: Radio },
  { label: "Intelligence", icon: BrainCircuit },
  { label: "Incident Center", icon: Siren },
  { label: "Frame Explorer", icon: Images },
  { label: "AI Copilot", icon: MessageSquare },
];

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE}/api/v1${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.error?.message || body?.detail || `Request failed (${response.status})`);
  }
  return response.status === 204 ? null : response.json();
}

function formatTime(value) {
  if (!value) return "—";
  return new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function SeverityBadge({ severity = "info" }) {
  const styles = {
    critical: "border-red-500/30 bg-red-500/10 text-red-300",
    high: "border-orange-400/30 bg-orange-400/10 text-orange-300",
    medium: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    low: "border-sky-400/30 bg-sky-400/10 text-sky-200",
  };
  return (
    <span className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider ${styles[severity] || styles.low}`}>
      {severity}
    </span>
  );
}

function MetricCard({ label, value, detail, icon: Icon, tone = "green" }) {
  const tones = {
    green: "bg-emerald-400/10 text-emerald-300",
    amber: "bg-amber-400/10 text-amber-200",
    red: "bg-red-400/10 text-red-300",
    blue: "bg-blue-400/10 text-blue-300",
  };
  return (
    <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5">
      <div className="flex items-start justify-between">
        <p className="text-xs font-medium text-slate-400">{label}</p>
        <span className={`rounded-xl p-2 ${tones[tone]}`}><Icon size={16} /></span>
      </div>
      <p className="mt-4 text-3xl font-semibold tracking-tight text-slate-50">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{detail}</p>
    </article>
  );
}

function EmptyState({ icon: Icon, title, detail }) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 px-6 text-center">
      <Icon className="mb-3 text-slate-600" size={22} />
      <p className="text-sm font-medium text-slate-300">{title}</p>
      <p className="mt-1 max-w-xs text-xs leading-5 text-slate-500">{detail}</p>
    </div>
  );
}

function App() {
  const [section, setSection] = useState("Overview");
  const [overview, setOverview] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [frames, setFrames] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [telemetry, setTelemetry] = useState([]);
  const [selectedSession, setSelectedSession] = useState("");
  const [scenario, setScenario] = useState("normal");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [connection, setConnection] = useState("connecting");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [newSessionOpen, setNewSessionOpen] = useState(false);
  const [sessionName, setSessionName] = useState("");
  const [propertyName, setPropertyName] = useState("");
  const [creating, setCreating] = useState(false);
  const [question, setQuestion] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [messages, setMessages] = useState([]);

  const activeSession = sessions.find((session) => session.status === "active");
  const currentSession = sessions.find((session) => session.id === selectedSession);
  const monitorSessionId = activeSession?.id || selectedSession;

  const refresh = useCallback(async (background = false) => {
    if (background) setRefreshing(true);
    else setLoading(true);
    setError("");
    try {
      const results = await Promise.allSettled([
        apiRequest("/sessions"),
        apiRequest("/analytics/overview"),
        apiRequest("/frames?limit=12"),
        apiRequest("/alerts?limit=12"),
        apiRequest("/telemetry?limit=24"),
      ]);
      const [sessionResult, overviewResult, frameResult, alertResult, telemetryResult] = results;
      if (sessionResult.status === "rejected") throw sessionResult.reason;
      const sessionData = sessionResult.value;
      const overviewData = overviewResult.status === "fulfilled" ? overviewResult.value : null;
      const frameData = frameResult.status === "fulfilled" ? frameResult.value : [];
      const alertData = alertResult.status === "fulfilled" ? alertResult.value : [];
      const telemetryData = telemetryResult.status === "fulfilled" ? telemetryResult.value : [];
      setSessions(sessionData);
      setOverview(overviewData);
      setFrames(frameData);
      setAlerts(alertData);
      setTelemetry(telemetryData);
      setSelectedSession((current) => current || sessionData.find((item) => item.status === "active")?.id || sessionData[0]?.id || "");
      if (results.some((result) => result.status === "rejected")) {
        setError("Some monitoring endpoints are unavailable. Session management remains available.");
      }
    } catch (requestError) {
      setError(requestError.message || "Unable to load monitoring data.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(() => refresh(true), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    if (!monitorSessionId) {
      setConnection("offline");
      return undefined;
    }
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    const base = API_BASE ? new URL(API_BASE, window.location.origin) : window.location;
    const socket = new WebSocket(`${scheme}//${base.host}/api/v1/ws/monitoring?session_id=${encodeURIComponent(monitorSessionId)}`);
    socket.onopen = () => setConnection("live");
    socket.onclose = () => setConnection("offline");
    socket.onerror = () => setConnection("offline");
    socket.onmessage = () => refresh(true);
    return () => socket.close();
  }, [monitorSessionId, refresh]);

  const chartData = useMemo(
    () => [...telemetry].reverse().map((item) => ({
      time: formatTime(item.timestamp),
      altitude: item.altitude_m ?? 0,
      speed: item.speed_mps ?? 0,
    })),
    [telemetry],
  );

  async function createSession(event) {
    event.preventDefault();
    setCreating(true);
    setActionError("");
    try {
      const created = await apiRequest("/sessions", {
        method: "POST",
        body: JSON.stringify({
          name: sessionName.trim(),
          property_name: propertyName.trim() || "Main Property",
        }),
      });
      setSessions((current) => [created, ...current]);
      setSelectedSession(created.id);
      setNewSessionOpen(false);
      setSessionName("");
      setPropertyName("");
      await refresh(true);
    } catch (requestError) {
      setActionError(requestError.message);
    } finally {
      setCreating(false);
    }
  }

  async function controlSimulation(action) {
    setActionError("");
    if (!selectedSession) {
      setActionError("Create or select a monitoring session first.");
      return;
    }
    try {
      await apiRequest(`/simulation/${action}`, {
        method: "POST",
        body: JSON.stringify(
          action === "start"
            ? { session_id: selectedSession, scenario, tick_limit: 100, interval_seconds: 2 }
            : { session_id: activeSession?.id || selectedSession },
        ),
      });
      await refresh(true);
    } catch (requestError) {
      setActionError(requestError.message);
    }
  }

  async function sendQuestion(event) {
    event.preventDefault();
    const prompt = question.trim();
    if (!prompt || chatBusy) return;
    setMessages((current) => [...current, { role: "user", text: prompt }]);
    setQuestion("");
    setChatBusy(true);
    try {
      const answer = await apiRequest("/chat", {
        method: "POST",
        body: JSON.stringify({ question: prompt, session_id: selectedSession || null }),
      });
      setMessages((current) => [...current, { role: "assistant", ...answer }]);
    } catch (requestError) {
      setMessages((current) => [...current, { role: "error", text: requestError.message }]);
    } finally {
      setChatBusy(false);
    }
  }

  const nav = (
    <>
      <div className="mb-9 flex items-center gap-3 px-1">
        <div className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-400 text-[#0c1712]">
          <Shield size={21} strokeWidth={2.5} />
        </div>
        <div>
          <p className="text-sm font-bold tracking-[0.2em] text-white">SKYWARD</p>
          <p className="mt-0.5 text-[10px] uppercase tracking-[0.16em] text-slate-500">Security intelligence</p>
        </div>
      </div>
      <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">Workspace</p>
      <nav className="space-y-1">
        {NAV_ITEMS.map(({ label, icon: Icon }) => (
          <button
            key={label}
            onClick={() => { setSection(label); setMobileNavOpen(false); }}
            className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition ${section === label ? "bg-emerald-400/10 font-medium text-emerald-300" : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-100"}`}
          >
            <Icon size={17} />
            <span>{label}</span>
            {label === "Incident Center" && alerts.filter((alert) => alert.status === "open").length > 0 && (
              <span className="ml-auto rounded-full bg-red-400/15 px-2 py-0.5 text-[10px] text-red-300">
                {alerts.filter((alert) => alert.status === "open").length}
              </span>
            )}
          </button>
        ))}
      </nav>
      <div className="my-7 border-t border-white/[0.07]" />
      <button
        onClick={() => setSection("Settings")}
        className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm ${section === "Settings" ? "bg-white/[0.06] text-white" : "text-slate-400 hover:bg-white/[0.04]"}`}
      >
        <Settings size={17} /> Settings
      </button>
      <div className="mt-auto rounded-2xl border border-white/[0.07] bg-[#151d19] p-4">
        <div className="flex items-center gap-2 text-xs font-medium text-slate-200">
          <span className="h-2 w-2 rounded-full bg-emerald-400" /> Simulation environment
        </div>
        <p className="mt-2 text-[11px] leading-5 text-slate-500">Observations are generated locally. No physical drone connection.</p>
      </div>
    </>
  );

  const overviewTitle = section === "Overview" ? "Operations overview" : section;
  const overviewDescription = section === "Overview"
    ? "Live security posture and monitoring activity across your property."
    : `Explore ${section.toLowerCase()} data from persisted monitoring sessions.`;

  return (
    <div className="min-h-screen bg-[#0e1411] text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-white/[0.06] bg-[#111815] px-5 py-6 lg:flex">
        {nav}
      </aside>
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 bg-black/70 lg:hidden" onClick={() => setMobileNavOpen(false)}>
          <aside className="flex h-full w-72 flex-col bg-[#111815] px-5 py-6" onClick={(event) => event.stopPropagation()}>
            <button className="mb-4 self-end text-slate-400" onClick={() => setMobileNavOpen(false)} aria-label="Close navigation"><X size={20} /></button>
            {nav}
          </aside>
        </div>
      )}
      <div className="min-h-screen lg:pl-64">
        <header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-white/[0.06] bg-[#0e1411]/90 px-4 backdrop-blur-xl sm:px-7">
          <div className="flex items-center gap-3">
            <button className="text-slate-400 lg:hidden" onClick={() => setMobileNavOpen(true)} aria-label="Open navigation"><Menu size={21} /></button>
            <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex"><span>Workspace</span><span>/</span><span className="text-slate-200">{section}</span></div>
            <span className="text-sm font-semibold sm:hidden">{section}</span>
          </div>
          <div className="flex items-center gap-3">
            <div className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-[11px] ${connection === "live" ? "border-emerald-400/20 bg-emerald-400/[0.07] text-emerald-300" : "border-white/10 bg-white/[0.03] text-slate-500"}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${connection === "live" ? "animate-pulse bg-emerald-400" : "bg-slate-600"}`} />
              {connection === "live" ? "Live feed" : "Feed offline"}
            </div>
            <button onClick={() => refresh(true)} className="rounded-lg p-2 text-slate-400 hover:bg-white/[0.05] hover:text-white" aria-label="Refresh data">
              <RefreshCw size={16} className={refreshing ? "animate-spin" : ""} />
            </button>
            <div className="hidden h-8 w-px bg-white/[0.08] sm:block" />
            <div className="hidden h-8 w-8 place-items-center rounded-full bg-[#24352b] text-xs font-semibold text-emerald-200 sm:grid">OP</div>
          </div>
        </header>

        <main className="mx-auto max-w-[1500px] px-4 py-7 sm:px-7 sm:py-9">
          <div className="mb-7 flex flex-col justify-between gap-5 xl:flex-row xl:items-end">
            <div>
              <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-emerald-300">
                <Activity size={13} /> Command center
              </div>
              <h1 className="text-2xl font-semibold tracking-tight text-white sm:text-[28px]">{overviewTitle}</h1>
              <p className="mt-2 text-sm text-slate-500">{overviewDescription}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={selectedSession}
                onChange={(event) => setSelectedSession(event.target.value)}
                className="min-w-44 rounded-xl border border-white/10 bg-[#151d19] px-3 py-2.5 text-xs text-slate-200 outline-none focus:border-emerald-400/50"
                aria-label="Monitoring session"
              >
                <option value="">All sessions</option>
                {sessions.map((session) => <option key={session.id} value={session.id}>{session.name}</option>)}
              </select>
              <button onClick={() => { setActionError(""); setNewSessionOpen(true); }} className="inline-flex items-center gap-2 rounded-xl border border-white/10 px-3.5 py-2.5 text-xs font-medium text-slate-200 hover:bg-white/[0.05]">
                <Plus size={15} /> New session
              </button>
            </div>
          </div>

          {(error || actionError) && (
            <div className="mb-5 flex items-start gap-3 rounded-xl border border-amber-400/20 bg-amber-400/[0.06] px-4 py-3 text-sm text-amber-100">
              <AlertTriangle className="mt-0.5 shrink-0 text-amber-300" size={16} />
              <div className="flex-1"><p>{actionError || error}</p><p className="mt-1 text-xs text-amber-100/60">Check that the SKYWARD API is reachable, then refresh.</p></div>
              <button onClick={() => { setError(""); setActionError(""); }} aria-label="Dismiss error"><X size={15} /></button>
            </div>
          )}

          {newSessionOpen && (
            <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4">
              <form onSubmit={createSession} className="w-full max-w-md rounded-2xl border border-white/10 bg-[#151d19] p-6 shadow-2xl">
                <div className="flex items-center justify-between"><h2 className="font-semibold">Create monitoring session</h2><button type="button" onClick={() => setNewSessionOpen(false)} aria-label="Close"><X size={18} /></button></div>
                <label className="mt-5 block text-xs text-slate-400">Session name<input required maxLength={120} value={sessionName} onChange={(event) => setSessionName(event.target.value)} placeholder="Evening perimeter watch" className="mt-2 w-full rounded-xl border border-white/10 bg-[#0e1411] px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-400/50" /></label>
                <label className="mt-4 block text-xs text-slate-400">Property name<input maxLength={160} value={propertyName} onChange={(event) => setPropertyName(event.target.value)} placeholder="Main Property" className="mt-2 w-full rounded-xl border border-white/10 bg-[#0e1411] px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-400/50" /></label>
                <button disabled={creating} className="mt-6 w-full rounded-xl bg-emerald-400 py-2.5 text-sm font-semibold text-[#0c1712] disabled:opacity-50">{creating ? "Creating…" : "Create session"}</button>
              </form>
            </div>
          )}

          {loading ? (
            <div className="grid min-h-64 place-items-center text-sm text-slate-500"><span className="flex items-center gap-2"><RefreshCw className="animate-spin" size={16} /> Loading monitoring data…</span></div>
          ) : (
            <>
              {(section === "Overview" || section === "Intelligence" || section === "Settings") && (
                <>
                  <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    <MetricCard label="Active sessions" value={overview?.active_sessions ?? 0} detail={activeSession ? activeSession.name : "No active patrol"} icon={Radio} />
                    <MetricCard label="Frames indexed" value={overview?.total_frames ?? 0} detail="Structured observations stored" icon={Images} tone="blue" />
                    <MetricCard label="Open alerts" value={overview?.open_alerts ?? 0} detail={`${overview?.severity_counts?.critical || 0} critical · ${overview?.severity_counts?.high || 0} high`} icon={Bell} tone={overview?.severity_counts?.critical ? "red" : "amber"} />
                    <MetricCard label="Monitoring sessions" value={overview?.total_sessions ?? sessions.length} detail="Property coverage history" icon={Shield} />
                  </section>

                  <section className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1.65fr)_minmax(320px,0.9fr)]">
                    <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5 sm:p-6">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div><h2 className="text-sm font-semibold text-slate-100">Telemetry profile</h2><p className="mt-1 text-xs text-slate-500">Recent altitude and speed observations</p></div>
                        <span className="flex items-center gap-1.5 rounded-full bg-white/[0.04] px-2.5 py-1 text-[10px] text-slate-400"><Clock3 size={12} /> Latest samples</span>
                      </div>
                      {chartData.length ? (
                        <Suspense fallback={<div className="mt-5 grid h-56 place-items-center text-xs text-slate-500">Loading telemetry chart…</div>}>
                          <TelemetryChart data={chartData} />
                        </Suspense>
                      ) : <div className="mt-5"><EmptyState icon={Activity} title="Telemetry will appear here" detail="Start a simulation to populate flight telemetry and trend charts." /></div>}
                    </article>

                    <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5 sm:p-6">
                      <div className="flex items-start justify-between">
                        <div><h2 className="text-sm font-semibold text-slate-100">Simulation controls</h2><p className="mt-1 text-xs text-slate-500">Run reproducible monitoring scenarios</p></div>
                        <span className={`rounded-full px-2.5 py-1 text-[10px] font-medium ${activeSession ? "bg-emerald-400/10 text-emerald-300" : "bg-white/[0.05] text-slate-500"}`}>{activeSession ? "ACTIVE" : "STANDBY"}</span>
                      </div>
                      <label className="mt-5 block text-[11px] text-slate-400">Scenario
                        <select value={scenario} onChange={(event) => setScenario(event.target.value)} disabled={Boolean(activeSession)} className="mt-2 w-full rounded-xl border border-white/10 bg-[#0e1411] px-3 py-2.5 text-xs text-slate-200 outline-none disabled:opacity-60">
                          {SCENARIOS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                        </select>
                      </label>
                      <div className="mt-3 flex items-center gap-2 rounded-xl bg-[#0e1411] px-3 py-2.5 text-xs text-slate-400"><MapPin size={14} className="text-emerald-300" /> {currentSession?.property_name || activeSession?.property_name || "Choose a session"}</div>
                      {activeSession ? (
                        <button onClick={() => controlSimulation("stop")} className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border border-red-400/20 bg-red-400/[0.08] py-2.5 text-xs font-semibold text-red-300 hover:bg-red-400/[0.14]"><Square size={13} fill="currentColor" /> Stop simulation</button>
                      ) : (
                        <button onClick={() => controlSimulation("start")} disabled={!selectedSession} className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-400 py-2.5 text-xs font-semibold text-[#0c1712] hover:bg-emerald-300 disabled:cursor-not-allowed disabled:opacity-40"><Zap size={14} /> Start simulation</button>
                      )}
                      <p className="mt-3 text-[10px] leading-4 text-slate-600">Generated observations are simulated and do not control a physical aircraft.</p>
                    </article>
                  </section>
                </>
              )}

              {(section === "Overview" || section === "Live Monitoring") && (
                <section className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(360px,0.9fr)]">
                  <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5">
                    <div className="mb-4 flex items-center justify-between"><div><h2 className="text-sm font-semibold">Recent observations</h2><p className="mt-1 text-xs text-slate-500">Latest indexed frames</p></div><button onClick={() => setSection("Frame Explorer")} className="flex items-center gap-1 text-xs text-emerald-300 hover:text-emerald-200">Explore frames <ArrowUpRight size={13} /></button></div>
                    {frames.length ? <div className="space-y-1">{frames.slice(0, 6).map((frame) => <div key={frame.id} className="flex items-start gap-3 rounded-xl px-2 py-3 hover:bg-white/[0.025]"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-emerald-400/80" /><div className="min-w-0 flex-1"><p className="truncate text-xs text-slate-200">{frame.description}</p><p className="mt-1 flex items-center gap-2 text-[10px] text-slate-500"><span>{formatTime(frame.timestamp)}</span><span>·</span><span>{frame.zone || "Unknown zone"}</span></p></div><span className="text-[10px] text-slate-600">{frame.detected_objects?.length || 0} objects</span></div>)}</div> : <EmptyState icon={Eye} title="No frames indexed yet" detail="Create a session and start a monitoring simulation to see frame observations." />}
                  </article>
                  <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5">
                    <div className="mb-4 flex items-center justify-between"><div><h2 className="text-sm font-semibold">Security alerts</h2><p className="mt-1 text-xs text-slate-500">Explainable rule-based detections</p></div><button onClick={() => setSection("Incident Center")} className="flex items-center gap-1 text-xs text-emerald-300">View all <ArrowUpRight size={13} /></button></div>
                    {alerts.length ? <div className="space-y-3">{alerts.slice(0, 5).map((alert) => <div key={alert.id} className="flex items-start gap-3 border-b border-white/[0.05] pb-3 last:border-0"><span className={`mt-0.5 rounded-lg p-2 ${alert.severity === "critical" ? "bg-red-400/10 text-red-300" : "bg-amber-400/10 text-amber-200"}`}><Siren size={14} /></span><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><p className="text-xs font-medium text-slate-200">{alert.rule_triggered.replaceAll("_", " ")}</p><SeverityBadge severity={alert.severity} /></div><p className="mt-1 line-clamp-2 text-[11px] leading-5 text-slate-500">{alert.recommended_action}</p></div><span className="text-[10px] text-slate-600">{formatTime(alert.timestamp)}</span></div>)}</div> : <EmptyState icon={CheckCircle2} title="No active alerts" detail="Alerts appear when the deterministic rules gather enough supporting evidence." />}
                  </article>
                </section>
              )}

              {section === "Incident Center" && (
                <section className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5">
                  <div className="mb-5"><h2 className="text-sm font-semibold">Incident timeline</h2><p className="mt-1 text-xs text-slate-500">Alert evidence and recommended review actions</p></div>
                  {alerts.length ? <div className="space-y-3">{alerts.map((alert) => <article key={alert.id} className="rounded-xl border border-white/[0.06] bg-[#111815] p-4"><div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-2"><Siren size={15} className="text-amber-200" /><h3 className="text-sm font-medium capitalize text-slate-100">{alert.rule_triggered.replaceAll("_", " ")}</h3><SeverityBadge severity={alert.severity} /></div><span className="text-xs text-slate-500">{new Date(alert.timestamp).toLocaleString()}</span></div><p className="mt-3 text-xs leading-5 text-slate-400">{alert.recommended_action}</p><p className="mt-2 text-[10px] text-slate-600">Evidence quality: {Math.round((alert.confidence || 0) * 100)}% · {alert.related_frame_ids?.length || 0} linked frames</p></article>)}</div> : <EmptyState icon={CheckCircle2} title="Incident center is clear" detail="No persisted alerts are available for this filter." />}
                </section>
              )}

              {section === "Frame Explorer" && (
                <section className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5">
                  <div className="mb-5 flex items-center justify-between"><div><h2 className="text-sm font-semibold">Frame explorer</h2><p className="mt-1 text-xs text-slate-500">Structured observations with telemetry snapshots and object evidence</p></div><Search size={16} className="text-slate-500" /></div>
                  {frames.length ? <div className="overflow-x-auto"><table className="w-full min-w-[620px] text-left text-xs"><thead className="text-[10px] uppercase tracking-wider text-slate-600"><tr><th className="pb-3">Timestamp</th><th className="pb-3">Observation</th><th className="pb-3">Zone</th><th className="pb-3">Objects</th><th className="pb-3">Telemetry</th></tr></thead><tbody>{frames.map((frame) => <tr key={frame.id} className="border-t border-white/[0.05]"><td className="py-3 pr-4 text-slate-400">{new Date(frame.timestamp).toLocaleString()}</td><td className="max-w-sm py-3 pr-4 text-slate-200">{frame.description}</td><td className="py-3 pr-4 text-slate-400">{frame.zone || "—"}</td><td className="py-3 pr-4 text-slate-400">{frame.detected_objects?.map((object) => object.object_type).join(", ") || "None"}</td><td className="py-3 text-slate-400">{frame.telemetry_snapshot?.altitude_m ?? "—"} m</td></tr>)}</tbody></table></div> : <EmptyState icon={Images} title="No frames to explore" detail="Start a scenario to populate the frame index." />}
                </section>
              )}

              {section === "AI Copilot" && (
                <section className="mx-auto flex min-h-[65vh] max-w-4xl flex-col rounded-2xl border border-white/[0.07] bg-[#151d19]">
                  <div className="border-b border-white/[0.06] p-5"><div className="flex items-center gap-3"><span className="rounded-xl bg-emerald-400/10 p-2.5 text-emerald-300"><BrainCircuit size={18} /></span><div><h2 className="text-sm font-semibold">Security analyst</h2><p className="mt-1 text-[11px] text-slate-500">Answers use indexed monitoring records · {overview?.ai_mode === "groq" ? "Groq" : "Deterministic demo mode"}</p></div></div></div>
                  <div className="flex-1 space-y-4 overflow-y-auto p-5">
                    {!messages.length && <div className="grid min-h-64 place-items-center"><div className="max-w-sm text-center"><MessageSquare className="mx-auto mb-4 text-emerald-300/70" size={26} /><h3 className="text-sm font-medium">Ask about monitoring history</h3><p className="mt-2 text-xs leading-5 text-slate-500">Try “Were there any restricted-zone events?” or “Summarize recent vehicle observations.”</p></div></div>}
                    {messages.map((message, index) => <div key={`${message.role}-${index}`} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}><div className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-6 ${message.role === "user" ? "bg-emerald-400/10 text-emerald-50" : message.role === "error" ? "border border-red-400/20 bg-red-400/[0.06] text-red-200" : "bg-[#0e1411] text-slate-300"}`}><p>{message.text || message.answer}</p>{message.role === "assistant" && <p className="mt-2 text-[10px] text-slate-600">Sources: {(message.source_frame_ids || []).length} frames · {(message.source_alert_ids || []).length} alerts · {message.ai_mode}</p>}</div></div>)}
                    {chatBusy && <p className="text-xs text-slate-500">Reviewing indexed evidence…</p>}
                  </div>
                  <form onSubmit={sendQuestion} className="m-4 flex items-center gap-2 rounded-xl border border-white/10 bg-[#0e1411] p-2"><input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a question about monitoring history…" className="min-w-0 flex-1 bg-transparent px-2 text-xs text-slate-200 outline-none placeholder:text-slate-600" /><button disabled={!question.trim() || chatBusy} className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-emerald-400 text-[#0c1712] disabled:opacity-40" aria-label="Send question"><Send size={15} /></button></form>
                </section>
              )}

              {section === "Settings" && (
                <section className="grid gap-4 lg:grid-cols-2">
                  <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5"><h2 className="text-sm font-semibold">Platform mode</h2><p className="mt-2 text-xs leading-5 text-slate-500">SKYWARD is a simulation-first prototype. It does not integrate with or control physical drones.</p><div className="mt-4 flex items-center gap-2 text-xs text-emerald-300"><CheckCircle2 size={14} /> {overview?.ai_mode === "groq" ? "Groq provider configured" : "Deterministic demo mode"}</div></article>
                  <article className="rounded-2xl border border-white/[0.07] bg-[#151d19] p-5"><h2 className="text-sm font-semibold">Connection</h2><p className="mt-2 text-xs leading-5 text-slate-500">Monitoring API and update stream status for the selected session.</p><div className="mt-4 flex items-center gap-2 text-xs text-slate-300"><Wifi size={14} className={connection === "live" ? "text-emerald-300" : "text-slate-500"} /> {connection === "live" ? "WebSocket connected" : "Waiting for session feed"}</div></article>
                </section>
              )}

              {section === "Live Monitoring" && !frames.length && (
                <div className="mt-5 rounded-2xl border border-white/[0.07] bg-[#151d19] p-5"><EmptyState icon={Radio} title="Live observation feed is waiting" detail="Select a session and start a simulation. New observations will stream here as they are persisted." /></div>
              )}
              {section === "Overview" && !telemetry.length && (
                <div className="mt-5 flex items-center gap-2 text-[10px] text-slate-600"><Activity size={12} /> No telemetry samples yet</div>
              )}
            </>
          )}
          <footer className="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.05] pt-5 text-[10px] text-slate-600">
            <span>SKYWARD · Simulation-first security intelligence</span>
            <span>{connection === "live" ? "Updates stream over WebSocket" : "Waiting for monitoring updates"}</span>
          </footer>
        </main>
      </div>
    </div>
  );
}

export default App;
