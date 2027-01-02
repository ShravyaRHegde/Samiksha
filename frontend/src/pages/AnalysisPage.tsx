import { useState } from "react";
import { BarChart3 } from "lucide-react";

export default function AnalysisPage() {
  const [executionId, setExecutionId] = useState<string>("");

  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-semibold tracking-tight">Failure Analysis</h2>
        <p className="text-sm text-slate-400 mt-1">
          Slice failures by attack family, language, and counterfactual fairness gaps.
        </p>
      </header>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-56">
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Execution ID
            </label>
            <input
              type="text"
              value={executionId}
              onChange={(e) => setExecutionId(e.target.value)}
              placeholder="e.g. 1 (once executions exist)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
          <span className="text-xs text-slate-500 pb-2">
            No mock metrics enabled
          </span>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-6 text-center text-sm text-slate-400 flex flex-col items-center gap-2">
          <BarChart3 className="h-5 w-5 text-indigo-400" />
          <p>Ready to bind to your backend failure-breakdown endpoint once runs are present.</p>
        </div>
      </section>
    </div>
  );
}