import { useCallback, useEffect, useState } from "react";
import { ApiError, api, type Skill, type SkillDetail } from "../api/client";
import { SkillCard } from "../components/SkillCard";
import { SkillInstallForm } from "../components/SkillInstallForm";

export function Skills() {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [rescanning, setRescanning] = useState(false);
  const [busyName, setBusyName] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [detail, setDetail] = useState<SkillDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.listSkills();
      setSkills(list);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    if (!selectedName) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    api
      .getSkill(selectedName)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedName]);

  async function rescan() {
    setRescanning(true);
    setNotice(null);
    try {
      const stats = await api.rescanSkills();
      setNotice(
        `扫描完成：新增 ${stats.added} · 刷新 ${stats.refreshed} · 已消失 ${stats.missing} · 跳过 ${stats.skipped}`,
      );
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRescanning(false);
    }
  }

  async function toggle(name: string, enabled: boolean) {
    setBusyName(name);
    try {
      const updated = await api.patchSkill(name, { enabled });
      setSkills((prev) => prev.map((s) => (s.name === name ? updated : s)));
      if (detail?.name === name) setDetail(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyName(null);
    }
  }

  async function remove(name: string) {
    setBusyName(name);
    try {
      await api.deleteSkill(name);
      setSkills((prev) => prev.filter((s) => s.name !== name));
      if (selectedName === name) {
        setSelectedName(null);
        setDetail(null);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyName(null);
    }
  }

  return (
    <div className="mx-auto flex h-full min-h-0 w-full max-w-5xl flex-col gap-4 overflow-y-auto p-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">Skills</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            已安装的技能会自动注入到 agent 的 system prompt 中。
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={rescan}
            className="rounded border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            disabled={rescanning}
            title="扫描 data/skills 目录，将手动拷贝的 skill 录入 DB"
          >
            {rescanning ? "扫描中…" : "扫描本地"}
          </button>
          <button
            type="button"
            onClick={refresh}
            className="rounded border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            disabled={loading}
          >
            {loading ? "刷新中…" : "刷新"}
          </button>
        </div>
      </header>

      <SkillInstallForm
        onInstalled={(skill) => {
          setSkills((prev) => {
            const idx = prev.findIndex((s) => s.name === skill.name);
            if (idx === -1) return [...prev, skill];
            const copy = prev.slice();
            copy[idx] = skill;
            return copy;
          });
        }}
      />

      {notice && (
        <div className="flex items-center justify-between rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="rounded px-2 py-0.5 text-xs hover:bg-emerald-100 dark:hover:bg-emerald-900"
          >
            dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="flex items-center justify-between rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError(null)}
            className="rounded px-2 py-0.5 text-xs hover:bg-red-100 dark:hover:bg-red-900"
          >
            dismiss
          </button>
        </div>
      )}

      {skills.length === 0 && !loading ? (
        <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700 dark:text-slate-400">
          还没有任何 skill。在 Chat 里说"帮我装 &lt;URL&gt;"，或在上方输入框安装。
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {skills.map((s) => (
            <SkillCard
              key={s.name}
              skill={s}
              onToggle={toggle}
              onDelete={remove}
              onOpen={setSelectedName}
              busy={busyName === s.name}
            />
          ))}
        </div>
      )}

      {selectedName && (
        <SkillDetailDrawer
          name={selectedName}
          detail={detail}
          loading={detailLoading}
          onClose={() => setSelectedName(null)}
          onSaved={(updated) => {
            setSkills((prev) => prev.map((s) => (s.name === updated.name ? updated : s)));
            setDetail(updated);
          }}
          onError={(msg) => setError(msg)}
        />
      )}
    </div>
  );
}

interface DrawerProps {
  name: string;
  detail: SkillDetail | null;
  loading: boolean;
  onClose: () => void;
  onSaved: (skill: SkillDetail) => void;
  onError: (msg: string) => void;
}

function SkillDetailDrawer({ name, detail, loading, onClose, onSaved, onError }: DrawerProps) {
  const [description, setDescription] = useState("");
  const [prompt, setPrompt] = useState("");
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (detail) {
      setDescription(detail.description);
      setPrompt(detail.prompt);
      setDirty(false);
    }
  }, [detail]);

  const isBuiltin = detail?.source === "builtin";

  async function save() {
    if (!detail) return;
    setSaving(true);
    try {
      const updated = await api.patchSkill(detail.name, {
        description: description !== detail.description ? description : undefined,
        prompt: prompt !== detail.prompt ? prompt : undefined,
      });
      onSaved(updated);
    } catch (e) {
      if (e instanceof ApiError) onError(e.message);
      else onError(String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40" onClick={onClose}>
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-950"
      >
        <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 dark:border-slate-800 dark:bg-slate-950">
          <div className="min-w-0">
            <div className="truncate font-mono font-semibold text-slate-900 dark:text-slate-100">
              {name}
            </div>
            {detail && (
              <div className="text-xs text-slate-400">
                source: {detail.source}
                {detail.source_url && (
                  <>
                    {" · "}
                    <a
                      href={detail.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-slate-500 underline hover:text-slate-800 dark:hover:text-slate-200"
                    >
                      source_url
                    </a>
                  </>
                )}
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded px-2 py-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            ×
          </button>
        </div>

        {loading || !detail ? (
          <div className="p-6 text-sm text-slate-400">Loading…</div>
        ) : (
          <div className="flex flex-1 flex-col gap-4 p-4">
            <section>
              <label className="mb-1 block text-xs uppercase tracking-wide text-slate-400">
                description
              </label>
              <textarea
                value={description}
                onChange={(e) => {
                  setDescription(e.target.value);
                  setDirty(true);
                }}
                rows={3}
                disabled={isBuiltin}
                className="w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-slate-500 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:disabled:bg-slate-900/50"
              />
            </section>
            <section className="flex-1">
              <label className="mb-1 flex items-center justify-between text-xs uppercase tracking-wide text-slate-400">
                <span>prompt</span>
                <span>{prompt.length} chars</span>
              </label>
              <textarea
                value={prompt}
                onChange={(e) => {
                  setPrompt(e.target.value);
                  setDirty(true);
                }}
                rows={16}
                disabled={isBuiltin}
                className="min-h-[240px] w-full rounded border border-slate-300 bg-white px-3 py-2 font-mono text-xs leading-relaxed outline-none focus:border-slate-500 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:disabled:bg-slate-900/50"
              />
            </section>
            <section>
              <label className="mb-1 block text-xs uppercase tracking-wide text-slate-400">
                manifest
              </label>
              <pre className="max-h-40 overflow-auto rounded bg-slate-900 p-3 text-xs text-slate-200">
                {JSON.stringify(detail.manifest, null, 2)}
              </pre>
            </section>
            <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
              {isBuiltin && (
                <span className="mr-auto text-xs text-slate-400">内置 skill 只读</span>
              )}
              <button
                type="button"
                onClick={onClose}
                className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                关闭
              </button>
              <button
                type="button"
                disabled={isBuiltin || !dirty || saving}
                onClick={save}
                className="rounded bg-slate-900 px-3 py-1 text-sm text-white hover:bg-slate-700 disabled:bg-slate-400 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-slate-300"
              >
                {saving ? "保存中…" : "保存"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
