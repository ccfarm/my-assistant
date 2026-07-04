import type { Skill } from "../api/client";

interface Props {
  skill: Skill;
  onToggle: (name: string, enabled: boolean) => void;
  onDelete: (name: string) => void;
  onOpen: (name: string) => void;
  busy?: boolean;
}

const SOURCE_STYLE: Record<Skill["source"], string> = {
  builtin: "bg-slate-800 text-slate-100 dark:bg-slate-200 dark:text-slate-900",
  url: "bg-emerald-600 text-white",
  agent: "bg-indigo-600 text-white",
};

const SOURCE_LABEL: Record<Skill["source"], string> = {
  builtin: "builtin",
  url: "url",
  agent: "agent",
};

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function SkillCard({ skill, onToggle, onDelete, onOpen, busy }: Props) {
  const isBuiltin = skill.source === "builtin";
  return (
    <div
      className="flex h-full flex-col rounded-lg border border-slate-200 bg-white p-4 shadow-sm transition hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
    >
      <button
        type="button"
        onClick={() => onOpen(skill.name)}
        className="flex-1 text-left"
      >
        <div className="mb-2 flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate font-mono text-sm font-semibold text-slate-900 dark:text-slate-100">
              {skill.name}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">
              updated {formatDate(skill.updated_at)}
            </div>
          </div>
          <span
            className={`shrink-0 rounded px-2 py-0.5 text-xs ${SOURCE_STYLE[skill.source]}`}
          >
            {SOURCE_LABEL[skill.source]}
          </span>
        </div>
        <p className="line-clamp-2 text-sm text-slate-600 dark:text-slate-300">
          {skill.description}
        </p>
      </button>
      <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
        <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
          <input
            type="checkbox"
            checked={skill.enabled}
            disabled={busy}
            onChange={(e) => onToggle(skill.name, e.target.checked)}
            className="h-4 w-4 accent-slate-900 dark:accent-slate-100"
          />
          {skill.enabled ? "启用" : "禁用"}
        </label>
        <button
          type="button"
          disabled={isBuiltin || busy}
          onClick={() => {
            if (confirm(`卸载 skill "${skill.name}"？`)) onDelete(skill.name);
          }}
          className={`rounded px-2 py-1 text-xs transition ${
            isBuiltin
              ? "cursor-not-allowed text-slate-300 dark:text-slate-600"
              : "text-slate-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950"
          }`}
          title={isBuiltin ? "内置 skill 不可卸载" : "卸载"}
        >
          卸载
        </button>
      </div>
    </div>
  );
}
