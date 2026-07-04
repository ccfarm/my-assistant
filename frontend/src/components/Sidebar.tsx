import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useSessionStore } from "../store/session";

function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function Sidebar() {
  const {
    sessions,
    currentId,
    loadingSessions,
    refreshSessions,
    createSession,
    selectSession,
    deleteSession,
  } = useSessionStore();

  const [enabledSkillCount, setEnabledSkillCount] = useState<number | null>(null);

  useEffect(() => {
    refreshSessions();
  }, [refreshSessions]);

  useEffect(() => {
    let cancelled = false;
    api
      .listSkills()
      .then((list) => {
        if (!cancelled) setEnabledSkillCount(list.filter((s) => s.enabled).length);
      })
      .catch(() => {
        if (!cancelled) setEnabledSkillCount(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <aside className="flex h-full w-64 flex-shrink-0 flex-col border-r border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2 dark:border-slate-800">
        <span className="text-sm font-semibold text-slate-700 dark:text-slate-200">Sessions</span>
        <button
          type="button"
          onClick={() => createSession()}
          className="rounded bg-slate-900 px-2 py-1 text-xs text-white hover:bg-slate-700 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
        >
          + New
        </button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {loadingSessions && sessions.length === 0 ? (
          <div className="p-3 text-xs text-slate-400">Loading…</div>
        ) : sessions.length === 0 ? (
          <div className="p-3 text-xs text-slate-400">
            No sessions yet. Click <span className="font-semibold">+ New</span> to start.
          </div>
        ) : (
          <ul>
            {sessions.map((s) => {
              const active = s.id === currentId;
              return (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => selectSession(s.id)}
                    className={`group flex w-full items-start gap-2 border-l-2 px-3 py-2 text-left text-sm transition ${
                      active
                        ? "border-slate-900 bg-white dark:border-slate-100 dark:bg-slate-800"
                        : "border-transparent hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-slate-800 dark:text-slate-100">
                        {s.title || <span className="text-slate-400">Untitled</span>}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-400">{formatDate(s.updated_at)}</div>
                    </div>
                    <span
                      role="button"
                      tabIndex={-1}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (confirm("Delete this session?")) deleteSession(s.id);
                      }}
                      className="invisible mt-0.5 rounded px-1 text-xs text-slate-400 hover:bg-slate-200 hover:text-red-500 group-hover:visible dark:hover:bg-slate-700"
                    >
                      ×
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <Link
        to="/skills"
        className="flex items-center justify-between border-t border-slate-200 px-3 py-2 text-xs text-slate-500 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-400 dark:hover:bg-slate-800"
      >
        <span>Skills</span>
        <span className="rounded-full bg-slate-200 px-2 py-0.5 font-mono text-[10px] text-slate-700 dark:bg-slate-700 dark:text-slate-100">
          {enabledSkillCount ?? "—"} active
        </span>
      </Link>
    </aside>
  );
}
