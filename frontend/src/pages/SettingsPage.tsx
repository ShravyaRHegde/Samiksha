import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Settings } from "lucide-react";
import { getSystemStatus, type SystemStatusResponse } from "../lib/api";

export default function SettingsPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const s = await getSystemStatus();
      setStatus(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load runtime settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">Settings</h2>
          <p className="text-sm text-slate-400 mt-1">
            Read-only snapshot of active FastAPI runtime configuration and safety limits.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadSettings()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 px-3.5 py-2 text-sm cursor-pointer"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
          <Settings className="h-4 w-4 text-indigo-400" />
          Runtime Config
        </h3>
        {loading ? (
          <p className="text-xs text-slate-400">Loading...</p>
        ) : status ? (
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-xs text-slate-200 overflow-auto max-h-96">
            {JSON.stringify(status.config, null, 2)}
          </pre>
        ) : (
          <p className="text-xs text-slate-500">No configuration snapshot available.</p>
        )}
      </section>
    </div>
  );
}