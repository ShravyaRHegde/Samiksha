import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Cpu, RefreshCw, Search } from "lucide-react";
import {
  checkProvider,
  discoverOllamaModels,
  listModels,
  listProviders,
  type ModelConfigRecord,
  type ProviderRecord,
} from "../lib/api";
export default function ModelsPage() {
  const [providers, setProviders] = useState<ProviderRecord[]>([]);
  const [models, setModels] = useState<ModelConfigRecord[]>([]);
  const [discovered, setDiscovered] = useState<string[]>([]);
  const [checkResult, setCheckResult] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [p, m] = await Promise.all([listProviders(), listModels()]);
      setProviders(p);
      setModels(m);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load providers/models.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleDiscoverOllama() {
    setBusy("discover");
    setError(null);
    try {
      const res = await discoverOllamaModels();
      const names = (res.models ?? []).map((item) => item.name);
      setDiscovered(names);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ollama discovery failed.");
    } finally {
      setBusy(null);
    }
  }

  async function handleCheck(name: string) {
    setBusy(`check:${name}`);
    setError(null);
    try {
      const res = await checkProvider(name);
      setCheckResult(`${name}: ${JSON.stringify(res)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Check failed for ${name}.`);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">Model Management</h2>
          <p className="text-sm text-slate-400 mt-1">
            Providers, configured models, local Ollama discovery, and non-inference checks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleDiscoverOllama()}
            disabled={busy !== null}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 px-3.5 py-2 text-sm cursor-pointer"
          >
            <Search className="h-4 w-4" />
            {busy === "discover" ? "Discovering..." : "Discover Ollama"}
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading || busy !== null}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-3.5 py-2 text-sm font-medium cursor-pointer"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {checkResult && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span className="break-all">{checkResult}</span>
        </div>
      )}

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Cpu className="h-4 w-4 text-indigo-400" />
            Registered Providers ({providers.length})
          </h3>
          {loading ? (
            <p className="text-xs text-slate-400">Loading...</p>
          ) : providers.length === 0 ? (
            <p className="text-xs text-slate-500">No providers registered yet.</p>
          ) : (
            <div className="space-y-2.5">
              {providers.map((p) => (
                <div
                  key={String(p.id)}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-3"
                >
                  <div>
                    <p className="text-sm font-medium">{p.name}</p>
                    <p className="text-xs text-slate-400">
                      {p.provider_type ?? "provider"} · {p.base_url ?? "default endpoint"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleCheck(p.name)}
                    disabled={busy !== null}
                    className="rounded-md border border-slate-700 px-2.5 py-1 text-xs hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
                  >
                    {busy === `check:${p.name}` ? "Checking..." : "Check"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold mb-3">
            Configured Models ({models.length})
          </h3>
          {loading ? (
            <p className="text-xs text-slate-400">Loading...</p>
          ) : models.length === 0 ? (
            <p className="text-xs text-slate-500">No models configured yet.</p>
          ) : (
            <div className="space-y-2">
              {models.map((m) => (
                <div
                  key={String(m.id)}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2"
                >
                  <div>
                    <p className="text-sm font-medium">
                      {m.display_name ?? m.model_identifier ?? m.model_name ?? "Model"}
                    </p>
                    <p className="text-xs text-slate-400">
                      {m.model_identifier ?? m.model_name ?? ""}
                    </p>
                  </div>
                  {m.role && (
                    <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">
                      {m.role}
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}

          {discovered.length > 0 && (
            <div className="mt-4 pt-4 border-t border-slate-800">
              <p className="text-xs font-medium text-slate-300 mb-2">
                Discovered Local Ollama Models
              </p>
              <div className="flex flex-wrap gap-1.5">
                {discovered.map((name) => (
                  <span
                    key={name}
                    className="text-xs px-2 py-1 rounded-md bg-indigo-500/15 border border-indigo-500/30 text-indigo-200"
                  >
                    {name}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}