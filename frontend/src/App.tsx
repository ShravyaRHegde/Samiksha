import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Cpu,
  Database,
  FileJson,
  FlaskConical,
  History,
  RefreshCw,
  Settings,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import {
  getHealth,
  getSystemStatus,
  type HealthResponse,
  type SystemStatusResponse,
} from "./lib/api";
import AnalysisPage from "./pages/AnalysisPage";
import HistoryPage from "./pages/HistoryPage";
import ModelsPage from "./pages/ModelsPage";
import PlaygroundPage from "./pages/PlaygroundPage";
import RemediationPage from "./pages/RemediationPage";
import SettingsPage from "./pages/SettingsPage";
import VerificationPage from "./pages/VerificationPage";

type PageId =
  | "overview"
  | "models"
  | "playground"
  | "verification"
  | "analysis"
  | "history"
  | "remediation"
  | "settings";

const SECTIONS: Array<{
  id: PageId;
  name: string;
  icon: typeof Activity;
  stage: string;
}> = [
  { id: "overview", name: "Overview", icon: Activity, stage: "Live" },
  { id: "models", name: "Model Management", icon: Cpu, stage: "Live" },
  { id: "playground", name: "Adversarial Playground", icon: FlaskConical, stage: "Live" },
  { id: "verification", name: "Verification Centre", icon: ShieldCheck, stage: "Live" },
  { id: "analysis", name: "Failure Analysis", icon: BarChart3, stage: "Live" },
  { id: "history", name: "Audit History", icon: History, stage: "Live" },
  { id: "remediation", name: "Remediation Centre", icon: Wrench, stage: "Live" },
  { id: "settings", name: "Settings", icon: Settings, stage: "Live" },
];

export default function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, s] = await Promise.all([getHealth(), getSystemStatus()]);
      setHealth(h);
      setStatus(s);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : "Unable to reach the Samiksha backend API.";
      setError(msg);
      setHealth(null);
      setStatus(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-slate-800 bg-slate-900/60 p-5 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-3 mb-8">
            <div className="h-9 w-9 rounded-lg bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center">
              <ShieldCheck className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight">Samiksha</h1>
              <p className="text-[11px] text-slate-400">Stage 9 Console</p>
            </div>
          </div>

          <nav className="space-y-1">
            {SECTIONS.map((item) => {
              const Icon = item.icon;
              const active = activePage === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActivePage(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm transition-colors cursor-pointer ${
                    active
                      ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30"
                      : "text-slate-200 hover:bg-slate-800/80"
                  }`}
                >
                  <span className="flex items-center gap-2.5 truncate">
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.name}</span>
                  </span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800 pt-4 text-xs text-slate-500 space-y-1">
          <div className="flex items-center gap-1.5">
            <FileJson className="h-3.5 w-3.5" />
            <span>No mock metrics enabled</span>
          </div>
          <p>All status values come live from FastAPI.</p>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-8 max-w-6xl">
        {activePage === "models" && <ModelsPage />}
        {activePage === "playground" && <PlaygroundPage />}
        {activePage === "verification" && <VerificationPage />}
        {activePage === "analysis" && <AnalysisPage />}
        {activePage === "history" && <HistoryPage />}
        {activePage === "remediation" && <RemediationPage />}
        {activePage === "settings" && <SettingsPage />}
        {activePage === "overview" && (
          <>
            <header className="flex flex-wrap items-center justify-between gap-4 mb-8">
              <div>
                <h2 className="text-2xl font-semibold tracking-tight">
                  System Foundation Status
                </h2>
                <p className="text-sm text-slate-400 mt-1">
                  Reproducible Adversarial Stress-Testing and Grounded Verification for Equitable GenAI
                </p>
              </div>
              <button
                onClick={() => void loadStatus()}
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-sm font-medium transition-colors cursor-pointer"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
                {loading ? "Checking..." : "Refresh Status"}
              </button>
            </header>

            {error && (
              <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-rose-300">
                    Backend API unreachable
                  </p>
                  <p className="text-xs text-rose-200/80 mt-1">{error}</p>
                  <p className="text-xs text-slate-400 mt-2">
                    Start the backend with:{" "}
                    <code className="bg-slate-900 px-1.5 py-0.5 rounded">
                      uvicorn samiksha.main:app --host 127.0.0.1 --port 8000
                    </code>
                  </p>
                </div>
              </div>
            )}

            {/* Primary Cards */}
            <section className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                    Backend API
                  </span>
                  {health?.status === "ok" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                  )}
                </div>
                <p className="text-xl font-semibold">
                  {loading
                    ? "Checking..."
                    : health
                      ? `Connected (${health.status.toUpperCase()})`
                      : "Offline"}
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  {health
                    ? `v${health.version} · ${health.environment}`
                    : "Awaiting /api/v1/health response"}
                </p>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                    Database
                  </span>
                  <Database className="h-4 w-4 text-indigo-400" />
                </div>
                <p className="text-xl font-semibold">
                  {loading
                    ? "Checking..."
                    : health?.database.connected
                      ? `Connected (${health.database.dialect})`
                      : "Disconnected"}
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  {health?.database.error ?? "Verified via live SELECT 1"}
                </p>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                    System Memory
                  </span>
                  <Cpu className="h-4 w-4 text-cyan-400" />
                </div>
                <p className="text-xl font-semibold">
                  {status
                    ? `${Math.round(status.resources.ram_free_mb)} MB free`
                    : "—"}
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  {status
                    ? `${Math.round(status.resources.ram_total_mb)} MB total (${status.resources.ram_percent_used}% used)`
                    : "No live snapshot yet"}
                </p>
              </div>
            </section>

            {/* Honest Provider & Guardrail Panels */}
            <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <h3 className="text-sm font-semibold mb-4">
                  Model Providers (Honest Status)
                </h3>
                <div className="space-y-3 text-sm">
                  <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">Ollama (Local)</span>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">
                        {status ? status.providers.ollama.status : "unknown"}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      Target: {status?.config.ollama_default_model ?? "—"} · Embed:{" "}
                      {status?.config.ollama_embed_model ?? "—"}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-1">
                      {status?.providers.ollama.note ??
                        "Live connection check scheduled for Stage 3."}
                    </p>
                  </div>

                  <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">Gemini API (Cloud)</span>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">
                        {status ? status.providers.gemini.status : "unknown"}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      API key configured:{" "}
                      {status
                        ? status.providers.gemini.configured
                          ? "Yes (hidden)"
                          : "No"
                        : "—"}
                    </p>
                    <p className="text-[11px] text-slate-500 mt-1">
                      {status?.providers.gemini.note ??
                        "Live connection check scheduled for Stage 3."}
                    </p>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                <h3 className="text-sm font-semibold mb-4">
                  Active Resource Safety Guardrails
                </h3>
                {status ? (
                  <dl className="grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-lg bg-slate-950/60 border border-slate-800 p-3">
                      <dt className="text-slate-400">Max tests / run</dt>
                      <dd className="text-base font-semibold mt-0.5">
                        {status.config.limits.max_tests_per_run}
                      </dd>
                    </div>
                    <div className="rounded-lg bg-slate-950/60 border border-slate-800 p-3">
                      <dt className="text-slate-400">Max response tokens</dt>
                      <dd className="text-base font-semibold mt-0.5">
                        {status.config.limits.max_response_tokens}
                      </dd>
                    </div>
                    <div className="rounded-lg bg-slate-950/60 border border-slate-800 p-3">
                      <dt className="text-slate-400">Request timeout</dt>
                      <dd className="text-base font-semibold mt-0.5">
                        {status.config.limits.request_timeout_seconds}s
                      </dd>
                    </div>
                    <div className="rounded-lg bg-slate-950/60 border border-slate-800 p-3">
                      <dt className="text-slate-400">Concurrent requests</dt>
                      <dd className="text-base font-semibold mt-0.5">
                        {status.config.limits.max_concurrent_requests} (sequential)
                      </dd>
                    </div>
                  </dl>
                ) : (
                  <p className="text-xs text-slate-500">
                    Not enough data — backend API is not reachable.
                  </p>
                )}
                <p className="text-[11px] text-slate-500 mt-4">
                  Last checked: {lastUpdated ?? "Never"} · Python:{" "}
                  {status?.python_version ?? "—"}
                </p>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}