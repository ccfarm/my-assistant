import { useState } from "react";
import { ApiError, api, type SkillDetail } from "../api/client";

interface Props {
  onInstalled: (skill: SkillDetail) => void;
}

interface ConflictState {
  url: string;
  existingName: string;
}

export function SkillInstallForm({ onInstalled }: Props) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<ConflictState | null>(null);

  async function install(opts: { overwrite?: boolean; rename_to?: string } = {}) {
    setBusy(true);
    setError(null);
    try {
      const skill = await api.installSkill(url.trim(), opts);
      setUrl("");
      setConflict(null);
      onInstalled(skill);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const existing =
          e.payload && typeof e.payload === "object" && "existing" in e.payload
            ? (e.payload as { existing: { name: string } }).existing
            : null;
        setConflict({ url: url.trim(), existingName: existing?.name ?? "" });
      } else {
        setError(e instanceof Error ? e.message : String(e));
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleRename() {
    const newName = prompt("重命名为：", conflict?.existingName ?? "");
    if (!newName) return;
    await install({ rename_to: newName.trim() });
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <input
          type="text"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/owner/repo/tree/main/skills/my-skill"
          className="flex-1 rounded border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-slate-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          disabled={busy}
          onKeyDown={(e) => {
            if (e.key === "Enter" && url.trim() && !busy) install();
          }}
        />
        <button
          type="button"
          onClick={() => url.trim() && install()}
          disabled={busy || !url.trim()}
          className="rounded bg-slate-900 px-4 py-2 text-sm text-white transition hover:bg-slate-700 disabled:bg-slate-400 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
        >
          {busy ? "Installing…" : "Install"}
        </button>
      </div>
      <p className="mt-2 text-xs text-slate-400">
        支持 GitHub tree / blob / raw URL。建议只安装可信来源。
      </p>
      {error && (
        <div className="mt-2 rounded border border-red-200 bg-red-50 p-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
          {error}
        </div>
      )}
      {conflict && (
        <div className="mt-2 flex flex-col gap-2 rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
          <span>
            同名 skill 已存在：<code className="font-mono">{conflict.existingName}</code>
          </span>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => install({ overwrite: true })}
              className="rounded bg-red-600 px-3 py-1 text-xs text-white hover:bg-red-700"
              disabled={busy}
            >
              覆盖
            </button>
            <button
              type="button"
              onClick={handleRename}
              className="rounded bg-slate-800 px-3 py-1 text-xs text-white hover:bg-slate-700 dark:bg-slate-200 dark:text-slate-900"
              disabled={busy}
            >
              重命名
            </button>
            <button
              type="button"
              onClick={() => setConflict(null)}
              className="rounded border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              disabled={busy}
            >
              取消
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
