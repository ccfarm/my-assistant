import { useState } from "react";
import type { ToolCallEntry } from "../store/session";

function summarize(text: string, max = 200): string {
  if (!text) return "(empty)";
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > max ? flat.slice(0, max) + "…" : flat;
}

function formatArgs(args: unknown): string {
  try {
    return JSON.stringify(args, null, 2);
  } catch {
    return String(args);
  }
}

export function ToolCallCard({ tool }: { tool: ToolCallEntry }) {
  const [open, setOpen] = useState(false);
  const status =
    tool.result === undefined ? (
      <span className="text-amber-600 dark:text-amber-400">running…</span>
    ) : (
      <span className="text-emerald-600 dark:text-emerald-400">done</span>
    );

  return (
    <div className="mt-2 overflow-hidden rounded border border-slate-200 bg-slate-50 text-xs dark:border-slate-700 dark:bg-slate-900">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 px-2 py-1 text-left hover:bg-slate-100 dark:hover:bg-slate-800"
      >
        <span className="flex items-center gap-2">
          <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-700 dark:bg-slate-700 dark:text-slate-200">
            tool
          </span>
          <span className="font-mono text-slate-700 dark:text-slate-200">{tool.name}</span>
          {status}
        </span>
        <span className="text-slate-400">{open ? "▾" : "▸"}</span>
      </button>
      {open && (
        <div className="border-t border-slate-200 px-2 py-2 dark:border-slate-700">
          <div className="mb-2">
            <div className="mb-0.5 text-[10px] uppercase text-slate-400">args</div>
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words rounded bg-white p-2 font-mono text-[11px] text-slate-700 dark:bg-slate-950 dark:text-slate-200">
              {formatArgs(tool.args)}
            </pre>
          </div>
          <div>
            <div className="mb-0.5 text-[10px] uppercase text-slate-400">result</div>
            <pre className="max-h-60 overflow-auto whitespace-pre-wrap break-words rounded bg-white p-2 font-mono text-[11px] text-slate-700 dark:bg-slate-950 dark:text-slate-200">
              {tool.result === undefined ? "(pending)" : summarize(tool.result, 4000)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
