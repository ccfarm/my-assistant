import { useEffect, useState } from "react";
import { api, type SettingsStatus, type SettingsTest, type TestResult } from "../api/client";

function StatusBadge({ status }: { status: "configured" | "missing" }) {
  return status === "configured" ? (
    <span className="inline-flex items-center rounded bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
      configured
    </span>
  ) : (
    <span className="inline-flex items-center rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700 dark:bg-amber-950 dark:text-amber-300">
      missing
    </span>
  );
}

function ResultBadge({ result }: { result: TestResult | null }) {
  if (!result) return null;
  return result.ok ? (
    <span className="inline-flex items-center rounded bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
      OK
    </span>
  ) : (
    <span className="inline-flex items-center rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700 dark:bg-red-950 dark:text-red-300">
      FAIL
    </span>
  );
}

function Spinner() {
  return (
    <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-slate-400 border-t-transparent" />
  );
}

interface CardProps {
  name: string;
  hint: string;
  status: "configured" | "missing";
  testing: boolean;
  result: TestResult | null;
  onTest: () => void;
}

function ProviderCard({ name, hint, status, testing, result, onTest }: CardProps) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-800 dark:text-slate-100">{name}</h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{hint}</p>
        </div>
        <StatusBadge status={status} />
      </div>
      <div className="mt-4 flex items-center gap-2">
        <button
          type="button"
          onClick={onTest}
          disabled={testing || status === "missing"}
          className="rounded bg-slate-900 px-3 py-1.5 text-sm text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
        >
          {testing ? "Testing…" : "Test"}
        </button>
        {testing && <Spinner />}
        <ResultBadge result={result} />
      </div>
      {result && (
        <div
          className={`mt-3 rounded p-2 text-xs ${
            result.ok
              ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
              : "bg-red-50 text-red-800 dark:bg-red-950 dark:text-red-200"
          }`}
        >
          {result.message}
        </div>
      )}
    </div>
  );
}

export function Settings() {
  const [status, setStatus] = useState<SettingsStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<SettingsTest | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    setError(null);
    try {
      setStatus(await api.getSettings());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const runTest = async () => {
    setTesting(true);
    setResult(null);
    setError(null);
    try {
      setResult(await api.testSettings());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="h-full min-h-0 overflow-y-auto bg-slate-50 dark:bg-slate-950">
      <div className="mx-auto max-w-3xl px-6 py-8">
        <div className="mb-6 flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-slate-800 dark:text-slate-100">Settings</h1>
          <button
            type="button"
            onClick={runTest}
            disabled={testing}
            className="rounded bg-slate-900 px-4 py-2 text-sm text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
          >
            {testing ? "Testing all…" : "Test all"}
          </button>
        </div>

        <div className="mb-6 rounded-lg border border-slate-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-slate-800 dark:bg-amber-950 dark:text-amber-200">
          修改 API Key 请编辑 <code className="font-mono">backend/.env</code> 后重启后端服务
          （<code className="font-mono">uvicorn</code>）。
        </div>

        {error && (
          <div className="mb-4 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
            {error}
          </div>
        )}

        {loading || !status ? (
          <div className="text-sm text-slate-400">Loading…</div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            <ProviderCard
              name="DeepSeek"
              hint={`chat 模型 · ${status.deepseek_model}`}
              status={status.deepseek}
              testing={testing}
              result={result?.deepseek ?? null}
              onTest={runTest}
            />
            <ProviderCard
              name="Tavily"
              hint="搜索工具 · web_search"
              status={status.tavily}
              testing={testing}
              result={result?.tavily ?? null}
              onTest={runTest}
            />
          </div>
        )}

        <div className="mt-8 rounded-lg border border-slate-200 bg-white p-4 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
          <div>
            <span className="font-semibold text-slate-700 dark:text-slate-200">Data dir:</span>{" "}
            <code className="font-mono">{status?.data_dir}</code>
          </div>
        </div>
      </div>
    </div>
  );
}
