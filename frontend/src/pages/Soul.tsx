import { useEffect, useState } from "react";
import { api, type Soul } from "../api/client";

const PLACEHOLDER = `# 关于我
- 我是……
- 我在做的项目是……

# 我希望你如何回应
- 语气：直白 / 稍带幽默
- 语言：中文优先
- 代码：Python 首选，示例简短
- 决定不明时先给推荐，再列备选

# 需要避免
- 客套开场白
- 无根据的免责声明
`;

function formatUpdatedAt(iso: string | null): string {
  if (!iso) return "尚未保存";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function SoulPage() {
  const [soul, setSoul] = useState<Soul | null>(null);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<string | null>(null);

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      const s = await api.getSoul();
      setSoul(s);
      setDraft(s.content);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  const dirty = soul !== null && draft !== soul.content;
  const draftBytes = new TextEncoder().encode(draft).length;
  const overLimit = soul !== null && draftBytes > soul.max_bytes;

  async function save() {
    if (!dirty || overLimit) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.putSoul(draft);
      setSoul(updated);
      setDraft(updated.content);
      setSavedAt(new Date().toISOString());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  }

  function reset() {
    if (soul) setDraft(soul.content);
    setError(null);
  }

  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col gap-4 p-4">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Soul</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            关于你的持久指令。每次对话都会自动注入到系统提示，让助手记得你的偏好。
          </p>
        </div>
        <div className="text-xs text-slate-400">
          上次保存：{formatUpdatedAt(soul?.updated_at ?? null)}
        </div>
      </header>

      {error && (
        <div className="flex items-center justify-between rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
          <span className="truncate">{error}</span>
          <button
            type="button"
            onClick={() => setError(null)}
            className="ml-2 rounded px-2 py-0.5 text-xs hover:bg-red-100 dark:hover:bg-red-900"
          >
            dismiss
          </button>
        </div>
      )}

      <textarea
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        placeholder={PLACEHOLDER}
        spellCheck={false}
        disabled={loading}
        className="min-h-[420px] flex-1 rounded border border-slate-200 bg-white p-3 font-mono text-sm leading-6 text-slate-800 shadow-inner outline-none focus:border-slate-400 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
      />

      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
        <div>
          <span className={overLimit ? "text-red-600 dark:text-red-400" : ""}>
            {draftBytes} / {soul?.max_bytes ?? 20480} 字节
          </span>
          {dirty && <span className="ml-3 text-amber-600 dark:text-amber-400">未保存改动</span>}
          {savedAt && !dirty && (
            <span className="ml-3 text-emerald-600 dark:text-emerald-400">已保存</span>
          )}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={reset}
            disabled={!dirty || saving}
            className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            撤销
          </button>
          <button
            type="button"
            onClick={save}
            disabled={!dirty || saving || overLimit}
            className="rounded bg-slate-900 px-4 py-1 text-sm text-white hover:bg-slate-700 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
          >
            {saving ? "保存中…" : "保存"}
          </button>
        </div>
      </div>
    </div>
  );
}
