import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileCode2,
  GitCommitHorizontal,
  History,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "./api";

export default function App() {
  const [repoPath, setRepoPath] = useState("src");
  const [model, setModel] = useState("qwen2.5-coder:3b");
  const [limit, setLimit] = useState(3);
  const [writeToDisk, setWriteToDisk] = useState(false);

  const [metrics, setMetrics] = useState(null);
  const [runs, setRuns] = useState([]);
  const [selectedRun, setSelectedRun] = useState(null);
  const [changelog, setChangelog] = useState({ commits: [], markdown: "" });

  const [activeTab, setActiveTab] = useState("drift");
  const [loadingAction, setLoadingAction] = useState("");
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  async function loadDashboard(targetRunId = null) {
    try {
      setError("");
      const [m, r, c] = await Promise.all([
        api.getMetrics(),
        api.getRuns(),
        api.getChangelog(repoPath),
      ]);
      setMetrics(m);
      setRuns(r);
      setChangelog(c);

      const idToLoad = targetRunId ?? r[0]?.id ?? null;
      if (idToLoad) {
        const details = await api.getRunDetails(idToLoad);
        setSelectedRun(details);
      } else {
        setSelectedRun(null);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  async function handleScan() {
    setLoadingAction("scan");
    setError("");
    setStatusMsg("");
    try {
      const res = await api.runScan(repoPath);
      setStatusMsg(
        `Scanned ${res.total_functions} functions — found ${res.drifted_count} drift issue(s).`
      );
      await loadDashboard(res.run_id);
      setActiveTab("drift");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingAction("");
    }
  }

  async function handleGenerate() {
    setLoadingAction("generate");
    setError("");
    setStatusMsg("");
    try {
      const res = await api.runGenerate({
        path: repoPath,
        model,
        limit,
        write: writeToDisk,
      });
      setStatusMsg(
        `Processed ${res.processed} function(s) with ${model}` +
          (writeToDisk ? ` — patched ${res.patched_files} file(s).` : " (preview mode).")
      );
      await loadDashboard(res.run_id);
      setActiveTab("diffs");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingAction("");
    }
  }

  async function handleSelectRun(runId) {
    try {
      const details = await api.getRunDetails(runId);
      setSelectedRun(details);
    } catch (err) {
      setError(err.message);
    }
  }

  const chartData = [
    {
      name: "Attempt 1 Hallucination",
      rate: metrics?.attempt_1_hallucination_pct ?? 0,
      color: "#f59e0b",
    },
    {
      name: "After Retry (Final)",
      rate: metrics?.final_hallucination_pct ?? 0,
      color: "#10b981",
    },
  ];

  const driftIssues = selectedRun?.drift_issues ?? [];
  const genLogs = selectedRun?.generation_logs ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">DocWarden</h1>
              <p className="text-xs text-slate-400">
                Local-First Python Documentation & Drift Dashboard
              </p>
            </div>
          </div>
          <button
            onClick={() => loadDashboard(selectedRun?.run?.id)}
            className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {/* Controls Bar */}
        <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
          <div className="grid gap-3 md:grid-cols-12 md:items-end">
            <div className="md:col-span-4">
              <label className="mb-1 block text-xs font-medium text-slate-400">
                Target Path (file or directory)
              </label>
              <input
                value={repoPath}
                onChange={(e) => setRepoPath(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
                placeholder="src or C:\path\to\repo"
              />
            </div>

            <div className="md:col-span-3">
              <label className="mb-1 block text-xs font-medium text-slate-400">
                Local Ollama Model
              </label>
              <input
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="md:col-span-1">
              <label className="mb-1 block text-xs font-medium text-slate-400">
                Limit
              </label>
              <input
                type="number"
                min={0}
                value={limit}
                onChange={(e) => setLimit(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none"
              />
            </div>

            <div className="flex items-center gap-2 md:col-span-4 md:justify-end">
              <label className="flex cursor-pointer items-center gap-1.5 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={writeToDisk}
                  onChange={(e) => setWriteToDisk(e.target.checked)}
                  className="rounded border-slate-600 bg-slate-950"
                />
                Write files
              </label>

              <button
                onClick={handleScan}
                disabled={Boolean(loadingAction)}
                className="flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 text-sm font-medium text-cyan-300 hover:bg-cyan-500/25 disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                {loadingAction === "scan" ? "Scanning..." : "Scan Drift"}
              </button>

              <button
                onClick={handleGenerate}
                disabled={Boolean(loadingAction)}
                className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4" />
                {loadingAction === "generate" ? "Generating..." : "Generate"}
              </button>
            </div>
          </div>

          {statusMsg && (
            <p className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              {statusMsg}
            </p>
          )}
          {error && (
            <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {error}
            </p>
          )}
        </section>

        {/* Metrics & Chart Row */}
        <section className="grid gap-4 lg:grid-cols-12">
          <div className="grid grid-cols-2 gap-4 lg:col-span-7">
            <StatCard
              label="Total Generated"
              value={metrics?.total_generated ?? 0}
              sub="Functions processed by Ollama"
            />
            <StatCard
              label="Passed 1st Try"
              value={metrics?.passed_attempt_1 ?? 0}
              sub="Zero hallucinated params"
              accent="text-emerald-400"
            />
            <StatCard
              label="Fixed on Retry"
              value={metrics?.fixed_on_retry ?? 0}
              sub="Caught & corrected by validator"
              accent="text-amber-400"
            />
            <StatCard
              label="Hallucination Drop"
              value={`${metrics?.attempt_1_hallucination_pct ?? 0}% → ${
                metrics?.final_hallucination_pct ?? 0
              }%`}
              sub="Attempt 1 vs. Post-Retry"
              accent="text-cyan-400"
            />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 lg:col-span-5">
            <h2 className="mb-2 text-sm font-medium text-slate-300">
              Hallucinated Parameter Rate (%)
            </h2>
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                  <XAxis type="number" domain={[0, 100]} stroke="#64748b" fontSize={12} />
                  <YAxis type="category" dataKey="name" width={145} stroke="#94a3b8" fontSize={12} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "8px",
                    }}
                    formatter={(val) => [`${val}%`, "Hallucination Rate"]}
                  />
                  <Bar dataKey="rate" radius={[0, 6, 6, 0]} barSize={24}>
                    {chartData.map((entry, idx) => (
                      <Cell key={idx} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </section>

        {/* Tabs */}
        <section className="rounded-xl border border-slate-800 bg-slate-900">
          <div className="flex flex-wrap items-center justify-between border-b border-slate-800 px-4">
            <div className="flex gap-1">
              <TabButton
                active={activeTab === "drift"}
                onClick={() => setActiveTab("drift")}
                icon={<AlertTriangle className="h-4 w-4" />}
                label={`Drift Report (${driftIssues.length})`}
              />
              <TabButton
                active={activeTab === "diffs"}
                onClick={() => setActiveTab("diffs")}
                icon={<FileCode2 className="h-4 w-4" />}
                label={`Docstring Diffs (${genLogs.length})`}
              />
              <TabButton
                active={activeTab === "changelog"}
                onClick={() => setActiveTab("changelog")}
                icon={<GitCommitHorizontal className="h-4 w-4" />}
                label={`Changelog (${changelog.commits.length})`}
              />
              <TabButton
                active={activeTab === "history"}
                onClick={() => setActiveTab("history")}
                icon={<History className="h-4 w-4" />}
                label={`Run History (${runs.length})`}
              />
            </div>

            {selectedRun?.run && (
              <span className="py-2 text-xs text-slate-400">
                Viewing Run #{selectedRun.run.id} — {selectedRun.run.repo_path}
              </span>
            )}
          </div>

          <div className="p-4">
            {activeTab === "drift" && (
              <DriftTable issues={driftIssues} />
            )}

            {activeTab === "diffs" && (
              <DiffList logs={genLogs} />
            )}

            {activeTab === "changelog" && (
              <pre className="max-h-96 overflow-auto rounded-lg bg-slate-950 p-4 text-xs leading-relaxed text-slate-300">
                {changelog.markdown || "No Git commits found."}
              </pre>
            )}

            {activeTab === "history" && (
              <div className="space-y-2">
                {runs.length === 0 ? (
                  <p className="text-sm text-slate-400">No runs recorded yet. Click Scan Drift above.</p>
                ) : (
                  runs.map((run) => (
                    <button
                      key={run.id}
                      onClick={() => {
                        handleSelectRun(run.id);
                        setActiveTab("drift");
                      }}
                      className={`flex w-full items-center justify-between rounded-lg border px-4 py-3 text-left transition ${
                        selectedRun?.run?.id === run.id
                          ? "border-cyan-500/60 bg-cyan-500/10"
                          : "border-slate-800 bg-slate-950 hover:border-slate-700"
                      }`}
                    >
                      <div>
                        <p className="text-sm font-medium text-slate-200">
                          Run #{run.id} — {run.repo_path}
                        </p>
                        <p className="text-xs text-slate-400">
                          {new Date(run.timestamp).toLocaleString()}
                          {run.model_name ? ` • Model: ${run.model_name}` : " • Scan only"}
                        </p>
                      </div>
                      <div className="text-right text-xs">
                        <span className="font-medium text-slate-200">
                          {run.total_functions} funcs
                        </span>
                        <span className="ml-3 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-amber-300">
                          {run.drifted_count} issues
                        </span>
                      </div>
                    </button>
                  ))
                )}
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

function StatCard({ label, value, sub, accent = "text-slate-100" }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
      <p className="text-xs font-medium text-slate-400">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${accent}`}>{value}</p>
      <p className="mt-1 text-xs text-slate-500">{sub}</p>
    </div>
  );
}

function TabButton({ active, onClick, icon, label }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium transition ${
        active
          ? "border-cyan-400 text-cyan-300"
          : "border-transparent text-slate-400 hover:text-slate-200"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

function DriftTable({ issues }) {
  if (issues.length === 0) {
    return (
      <p className="text-sm text-slate-400">
        No drift issues in this run. Click <strong>Scan Drift</strong> to analyze a path.
      </p>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
          <tr>
            <th className="pb-2 pr-4">File:Line</th>
            <th className="pb-2 pr-4">Function</th>
            <th className="pb-2 pr-4">Issue</th>
            <th className="pb-2">Details</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/70 text-xs">
          {issues.map((issue) => (
            <tr key={issue.id} className="hover:bg-slate-800/30">
              <td className="py-2.5 pr-4 font-mono text-cyan-300">
                {issue.file_path}:{issue.lineno}
              </td>
              <td className="py-2.5 pr-4 font-mono text-fuchsia-300">
                {issue.function_name}
              </td>
              <td className="py-2.5 pr-4">
                <span className="rounded bg-amber-500/15 px-2 py-0.5 text-amber-300">
                  {issue.issue_type}
                </span>
              </td>
              <td className="py-2.5 text-slate-300">{issue.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DiffList({ logs }) {
  if (logs.length === 0) {
    return (
      <p className="text-sm text-slate-400">
        No LLM generations in this run yet. Click <strong>Generate</strong> above to run local Ollama.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      {logs.map((log) => (
        <div key={log.id} className="rounded-lg border border-slate-800 bg-slate-950 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="font-mono text-sm text-slate-200">
              {log.function_name}{" "}
              <span className="text-xs text-slate-500">
                ({log.file_path}:{log.lineno})
              </span>
            </div>
            <div className="flex items-center gap-2 text-xs">
              {log.attempt_1_valid ? (
                <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Passed 1st Try
                </span>
              ) : log.accepted ? (
                <span className="flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-amber-300">
                  <AlertTriangle className="h-3.5 w-3.5" /> Fixed on Retry (caught{" "}
                  {log.hallucinated_params_attempt_1.join(", ")})
                </span>
              ) : (
                <span className="flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-rose-300">
                  <XCircle className="h-3.5 w-3.5" /> Rejected (hallucinated{" "}
                  {log.hallucinated_params_attempt_2.join(", ")})
                </span>
              )}
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <p className="mb-1 text-xs font-medium text-slate-400">Old Docstring</p>
              <pre className="min-h-20 whitespace-pre-wrap rounded border border-slate-800 bg-slate-900/70 p-3 text-xs text-slate-400">
                {log.old_docstring || "(none)"}
              </pre>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium text-emerald-400">
                AI-Generated Docstring ({log.model_name})
              </p>
              <pre className="min-h-20 whitespace-pre-wrap rounded border border-emerald-500/20 bg-emerald-950/20 p-3 text-xs text-slate-200">
                {log.new_docstring || "(rejected — no docstring applied)"}
              </pre>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}