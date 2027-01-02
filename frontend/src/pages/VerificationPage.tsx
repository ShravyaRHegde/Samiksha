import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldCheck } from "lucide-react";
import {
  getAuditVerifications,
  listAudits,
  type AuditRecord,
} from "../lib/api";

export default function VerificationPage() {
  const [audits, setAudits] = useState<AuditRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [payload, setPayload] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAudits = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await listAudits();
      const list = Array.isArray(rows) ? rows : [];
      setAudits(list);
      if (list.length > 0 && !selectedId) {
        setSelectedId(String(list[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load audits.");
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void loadAudits();
  }, [loadAudits]);

  async function handleInspect() {
    if (!selectedId) return;
    setChecking(true);
    setError(null);
    try {
      const data = await getAuditVerifications(selectedId);
      setPayload(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load audit verifications.",
      );
    } finally {
      setChecking(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">
            Verification Centre
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Inspect grounded verification results per audit via /api/v1/audits/&#123;id&#125;/verifications.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAudits()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 px-3.5 py-2 text-sm cursor-pointer"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh Audits
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-56">
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Audit Run
          </label>
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          >
            {audits.length === 0 ? (
              <option value="">No audits yet</option>
            ) : (
              audits.map((a) => (
                <option key={String(a.id)} value={String(a.id)}>
                  Audit #{String(a.id)} {a.title ?? a.name ?? ""} ({a.status ?? "record"})
                </option>
              ))
            )}
          </select>
        </div>
        <button
          type="button"
          onClick={() => void handleInspect()}
          disabled={!selectedId || checking}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-sm font-medium cursor-pointer"
        >
          <ShieldCheck className="h-4 w-4" />
          {checking ? "Loading..." : "Load Verifications"}
        </button>
      </section>

      {payload !== null && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold mb-3">Verification Payload</h3>
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-xs text-slate-200 overflow-auto max-h-96">
            {JSON.stringify(payload, null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}