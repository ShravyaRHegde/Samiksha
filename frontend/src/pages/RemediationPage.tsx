import { useState } from "react";
import { Wrench } from "lucide-react";
import { getAuditMetrics } from "../lib/api";

export default function RemediationPage() {
  const [auditId, setAuditId] = useState("1");
  const [metrics, setMetrics] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleLoad() {
    if (!auditId.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getAuditMetrics(auditId.trim());
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audit metrics.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-semibold tracking-tight">Remediation Centre</h2>
        <p className="text-sm text-slate-400 mt-1">
          Inspect /api/v1/audits/&#123;id&#125;/metrics to prioritize targeted fixes.
        </p>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-56">
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Audit ID
          </label>
          <input
            type="text"
            value={auditId}
            onChange={(e) => setAuditId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
        </div>
        <button
          type="button"
          onClick={() => void handleLoad()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-sm font-medium cursor-pointer"
        >
          <Wrench className="h-4 w-4" />
          {loading ? "Loading..." : "Load Audit Metrics"}
        </button>
      </section>

      {metrics !== null && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold mb-3">Metrics Payload</h3>
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-xs text-slate-200 overflow-auto max-h-96">
            {JSON.stringify(metrics, null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}