export interface SessionSummary {
  id: string;
  title: string | null;
  created_date: string;
  updated_at: string;
}

export interface SessionCreated {
  id: string;
  created_date: string;
}

export interface MessageOut {
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls?: { name: string; args: unknown }[] | null;
  tool_name?: string | null;
}

export interface SettingsStatus {
  deepseek: "configured" | "missing";
  tavily: "configured" | "missing";
  deepseek_model: string;
  data_dir: string;
}

export interface TestResult {
  ok: boolean;
  message: string;
}

export interface SettingsTest {
  deepseek: TestResult;
  tavily: TestResult;
}

export interface Skill {
  name: string;
  description: string;
  source: "builtin" | "url" | "agent";
  source_url: string | null;
  enabled: boolean;
  status: string;
  installed_at: string;
  updated_at: string;
}

export interface SkillDetail extends Skill {
  prompt: string;
  manifest: Record<string, unknown>;
}

export interface SkillInstallOptions {
  overwrite?: boolean;
  rename_to?: string;
}

export interface Soul {
  content: string;
  updated_at: string | null;
  bytes: number;
  max_bytes: number;
}

export class ApiError extends Error {
  status: number;
  code?: string;
  payload?: unknown;
  constructor(status: number, message: string, code?: string, payload?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.payload = payload;
  }
}

async function jsonFetch<T>(input: string, init?: RequestInit): Promise<T> {
  const res = await fetch(input, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let payload: unknown = null;
    let text = "";
    try {
      text = await res.text();
      payload = text ? JSON.parse(text) : null;
    } catch {
      payload = text;
    }
    const detail =
      (payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail: unknown }).detail
        : payload) ?? null;
    const codeFromDetail =
      detail && typeof detail === "object" && "error" in detail
        ? String((detail as { error: unknown }).error)
        : undefined;
    const message =
      (detail && typeof detail === "object" && "message" in detail
        ? String((detail as { message: unknown }).message)
        : typeof detail === "string"
          ? detail
          : text) || `${res.status} ${res.statusText}`;
    throw new ApiError(res.status, message, codeFromDetail, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  listSessions: () => jsonFetch<SessionSummary[]>("/api/sessions"),
  createSession: () => jsonFetch<SessionCreated>("/api/sessions", { method: "POST" }),
  deleteSession: (id: string) =>
    jsonFetch<{ status: string }>(`/api/sessions/${id}`, { method: "DELETE" }),
  getMessages: (id: string) => jsonFetch<MessageOut[]>(`/api/sessions/${id}/messages`),

  getSettings: () => jsonFetch<SettingsStatus>("/api/settings"),
  testSettings: () => jsonFetch<SettingsTest>("/api/settings/test", { method: "POST" }),

  listSkills: () => jsonFetch<Skill[]>("/api/skills"),
  getSkill: (name: string) => jsonFetch<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`),
  rescanSkills: () =>
    jsonFetch<{ status: string; added: number; refreshed: number; missing: number; skipped: number }>(
      "/api/skills/rescan",
      { method: "POST" },
    ),
  installSkill: (url: string, opts: SkillInstallOptions = {}) =>
    jsonFetch<SkillDetail>("/api/skills/install", {
      method: "POST",
      body: JSON.stringify({ url, ...opts }),
    }),
  patchSkill: (
    name: string,
    patch: { enabled?: boolean; description?: string; prompt?: string },
  ) =>
    jsonFetch<SkillDetail>(`/api/skills/${encodeURIComponent(name)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  deleteSkill: (name: string) =>
    jsonFetch<{ status: string }>(`/api/skills/${encodeURIComponent(name)}`, { method: "DELETE" }),

  getSoul: () => jsonFetch<Soul>("/api/soul"),
  putSoul: (content: string) =>
    jsonFetch<Soul>("/api/soul", { method: "PUT", body: JSON.stringify({ content }) }),
};

export type SseEvent =
  | { type: "start"; data: { session_id: string } }
  | { type: "token"; data: { content: string } }
  | { type: "tool_call"; data: { id: string; name: string; args: unknown } }
  | { type: "tool_result"; data: { id: string; name: string; content: string } }
  | { type: "end"; data: { session_id: string } }
  | { type: "error"; data: { message: string } };

export interface StreamHandlers {
  onEvent: (evt: SseEvent) => void;
  signal?: AbortSignal;
}

function parseSseChunk(buffer: string): { events: SseEvent[]; rest: string } {
  const events: SseEvent[] = [];
  let rest = buffer;
  while (true) {
    const idx = rest.indexOf("\n\n");
    if (idx === -1) break;
    const block = rest.slice(0, idx);
    rest = rest.slice(idx + 2);
    let eventType = "message";
    const dataLines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) eventType = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (dataLines.length === 0) continue;
    const payload = dataLines.join("\n");
    try {
      const data = JSON.parse(payload);
      events.push({ type: eventType, data } as SseEvent);
    } catch {
      // ignore malformed frame
    }
  }
  return { events, rest };
}

export async function streamChat(
  session_id: string,
  message: string,
  { onEvent, signal }: StreamHandlers,
): Promise<void> {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id, message }),
    signal,
  });
  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `chat stream failed: ${res.status}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parsed = parseSseChunk(buffer);
    buffer = parsed.rest;
    for (const evt of parsed.events) onEvent(evt);
  }
  if (buffer.trim()) {
    const parsed = parseSseChunk(buffer + "\n\n");
    for (const evt of parsed.events) onEvent(evt);
  }
}
