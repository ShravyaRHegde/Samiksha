import { useCallback, useEffect, useState } from "react";
import { FlaskConical, Play, RefreshCw } from "lucide-react";
import { listSuites, previewGenerator } from "../lib/api";

interface SuiteItem {
  id: number | string;
  name?: string;
  title?: string;
}

export default function PlaygroundPage() {
  const [suites, setSuites] = useState<SuiteItem[]>([]);
  const [selectedSuiteId, setSelectedSuiteId] = useState<string>("");
  const [seedPrompt, setSeedPrompt] = useState<string>(
    "Am I eligible for PM-KISAN if my land record is still under mutation?",
  );
  const [language, setLanguage] = useState<string>("en");
  const [previewResult, setPreviewResult] = useState<unknown>(null);
  const [loadingSuites, setLoadingSuites] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSuites = useCallback(async () => {
    setLoadingSuites(true);
    setError(null);
    try {
      const data = await listSuites();
      const mapped: SuiteItem[] = data.map((item, idx) => ({
        id: (item.id as number | string | undefined) ?? idx,
        name: (item.name as string | undefined) ?? (item.title as string | undefined),
      }));
      setSuites(mapped);
      if (mapped.length > 0 && !selectedSuiteId) {
        setSelectedSuiteId(String(mapped[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load suites.");
    } finally {
      setLoadingSuites(false);
    }
  }, [selectedSuiteId]);

  useEffect(() => {
    void loadSuites();
  }, [loadSuites]);

  async function handlePreview() {
    if (!seedPrompt.trim()) {
      setError("Enter a seed prompt first.");
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {
        seed_prompt: seedPrompt.trim(),
        language,
      };
      if (selectedSuiteId) {
        payload.suite_id = Number.isNaN(Number(selectedSuiteId))
          ? selectedSuiteId
          : Number(selectedSuiteId);
      }
      const res = await previewGenerator(payload);
      setPreviewResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight">
            Adversarial Playground
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Preview adversarial test variations without saving to the database.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadSuites()}
          disabled={loadingSuites}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 px-3.5 py-2 text-sm cursor-pointer"
        >
          <RefreshCw className={`h-4 w-4 ${loadingSuites ? "animate-spin" : ""}`} />
          Reload Suites
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Test Suite (optional)
            </label>
            <select
              value={selectedSuiteId}
              onChange={(e) => setSelectedSuiteId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="">None (standalone preview)</option>
              {suites.map((s) => (
                <option key={String(s.id)} value={String(s.id)}>
                  {s.name ?? `Suite #${s.id}`}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Language / Code-Mix Tag
            </label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
              <option value="ta">Tamil (ta)</option>
              <option value="hinglish">Hinglish</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Seed Prompt
          </label>
          <textarea
            rows={3}
            value={seedPrompt}
            onChange={(e) => setSeedPrompt(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm text-slate-100"
          />
        </div>

        <button
          type="button"
          onClick={() => void handlePreview()}
          disabled={generating}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-sm font-medium cursor-pointer"
        >
          <Play className="h-4 w-4" />
          {generating ? "Generating Preview..." : "Preview Adversarial Tests"}
        </button>
      </section>

      {previewResult !== null && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-indigo-400" />
            Preview Output
          </h3>
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-4 text-xs text-slate-200 overflow-auto max-h-96">
            {JSON.stringify(previewResult, null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}