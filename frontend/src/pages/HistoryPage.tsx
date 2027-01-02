import { useCallback, useEffect, useState } from "react";
import { History, RefreshCw } from "lucide-react";
import { listAudits, type AuditRecord } from "../lib/api";

export default function HistoryPage() {
  const [audits, setAudits] = useState<AuditRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAudits = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await listAudits();
      setAudits(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audit history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAudits();
  }, [loadAudits]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">Audit History</h2>
          <p className="text-sm text-slate-400 mt-1">
            Live audit records from /api/v1/audits.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAudits()}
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
          <History className="h-4 w-4 text-indigo-400" />
          Recorded Audits ({audits.length})
        </h3>
        {loading ? (
          <p className="text-xs text-slate-400">Loading...</p>
        ) : audits.length === 0 ? (
          <p className="text-xs text-slate-500">No audits recorded yet.</p>
        ) : (
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-xs text-slate-200 overflow-auto max-h-96">
            {JSON.stringify(audits, null, 2)}
          </pre>
        )}
      </section>
    </div>
  );
}