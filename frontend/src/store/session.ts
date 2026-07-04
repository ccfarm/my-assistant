import { create } from "zustand";
import { api, streamChat, type MessageOut, type SessionSummary, type SseEvent } from "../api/client";

export interface ToolCallEntry {
  id: string;
  name: string;
  args: unknown;
  result?: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolCallEntry[];
  pending?: boolean;
}

interface SessionState {
  sessions: SessionSummary[];
  currentId: string | null;
  messages: ChatMessage[];
  loadingSessions: boolean;
  loadingMessages: boolean;
  sending: boolean;
  error: string | null;

  refreshSessions: () => Promise<void>;
  createSession: () => Promise<string>;
  selectSession: (id: string) => Promise<void>;
  deleteSession: (id: string) => Promise<void>;
  sendMessage: (text: string) => Promise<void>;
  clearError: () => void;
}

function normalize(messages: MessageOut[]): ChatMessage[] {
  const out: ChatMessage[] = [];
  const toolMap = new Map<string, ToolCallEntry>();

  for (const m of messages) {
    if (m.role === "user") {
      out.push({ role: "user", content: m.content });
    } else if (m.role === "assistant") {
      const toolCalls: ToolCallEntry[] = [];
      for (const tc of m.tool_calls ?? []) {
        const entry: ToolCallEntry = {
          id: `${out.length}-${toolCalls.length}`,
          name: tc.name,
          args: tc.args,
        };
        toolCalls.push(entry);
        toolMap.set(`${tc.name}::${toolCalls.length - 1}`, entry);
      }
      out.push({
        role: "assistant",
        content: m.content,
        toolCalls: toolCalls.length ? toolCalls : undefined,
      });
    } else if (m.role === "tool") {
      // pair with last unresolved tool call of same name
      for (let i = out.length - 1; i >= 0; i--) {
        const prev = out[i];
        if (prev.role !== "assistant" || !prev.toolCalls) continue;
        const target = prev.toolCalls.find((t) => t.name === m.tool_name && t.result === undefined);
        if (target) {
          target.result = m.content;
          break;
        }
      }
    }
  }
  return out;
}

export const useSessionStore = create<SessionState>((set, get) => ({
  sessions: [],
  currentId: null,
  messages: [],
  loadingSessions: false,
  loadingMessages: false,
  sending: false,
  error: null,

  clearError: () => set({ error: null }),

  async refreshSessions() {
    set({ loadingSessions: true });
    try {
      const sessions = await api.listSessions();
      set({ sessions, loadingSessions: false });
    } catch (e) {
      set({ loadingSessions: false, error: (e as Error).message });
    }
  },

  async createSession() {
    try {
      const created = await api.createSession();
      const now = new Date().toISOString();
      set((s) => ({
        sessions: [
          { id: created.id, title: null, created_date: created.created_date, updated_at: now },
          ...s.sessions,
        ],
        currentId: created.id,
        messages: [],
      }));
      return created.id;
    } catch (e) {
      set({ error: (e as Error).message });
      throw e;
    }
  },

  async selectSession(id) {
    if (get().currentId === id) return;
    set({ currentId: id, messages: [], loadingMessages: true });
    try {
      const msgs = await api.getMessages(id);
      set({ messages: normalize(msgs), loadingMessages: false });
    } catch (e) {
      set({ loadingMessages: false, error: (e as Error).message });
    }
  },

  async deleteSession(id) {
    try {
      await api.deleteSession(id);
      set((s) => {
        const sessions = s.sessions.filter((x) => x.id !== id);
        const next = s.currentId === id ? sessions[0]?.id ?? null : s.currentId;
        return {
          sessions,
          currentId: next,
          messages: s.currentId === id ? [] : s.messages,
        };
      });
      const next = get().currentId;
      if (next) await get().selectSession(next);
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },

  async sendMessage(text) {
    let sid = get().currentId;
    if (!sid) sid = await get().createSession();

    const userMsg: ChatMessage = { role: "user", content: text };
    const assistantMsg: ChatMessage = {
      role: "assistant",
      content: "",
      pending: true,
      toolCalls: [],
    };
    set((s) => ({
      messages: [...s.messages, userMsg, assistantMsg],
      sending: true,
      error: null,
    }));

    const patchAssistant = (patch: (m: ChatMessage) => ChatMessage) => {
      set((s) => {
        const msgs = s.messages.slice();
        for (let i = msgs.length - 1; i >= 0; i--) {
          if (msgs[i].role === "assistant") {
            msgs[i] = patch(msgs[i]);
            break;
          }
        }
        return { messages: msgs };
      });
    };

    try {
      await streamChat(sid, text, {
        onEvent(evt: SseEvent) {
          if (evt.type === "token") {
            patchAssistant((m) => ({ ...m, content: m.content + evt.data.content }));
          } else if (evt.type === "tool_call") {
            patchAssistant((m) => ({
              ...m,
              toolCalls: [
                ...(m.toolCalls ?? []),
                { id: evt.data.id, name: evt.data.name, args: evt.data.args },
              ],
            }));
          } else if (evt.type === "tool_result") {
            patchAssistant((m) => ({
              ...m,
              toolCalls: (m.toolCalls ?? []).map((tc) =>
                tc.id === evt.data.id ? { ...tc, result: evt.data.content } : tc,
              ),
            }));
          } else if (evt.type === "error") {
            patchAssistant((m) => ({
              ...m,
              content: m.content + `\n\n**错误**: ${evt.data.message}`,
              pending: false,
            }));
          }
        },
      });
      patchAssistant((m) => ({ ...m, pending: false }));
    } catch (e) {
      patchAssistant((m) => ({
        ...m,
        content: m.content + `\n\n**请求失败**: ${(e as Error).message}`,
        pending: false,
      }));
      set({ error: (e as Error).message });
    } finally {
      set({ sending: false });
      // refresh sessions to pick up new title / updated_at
      get().refreshSessions();
    }
  },
}));
