import { useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import type { ChatMessage } from "../store/session";
import { ToolCallCard } from "./ToolCallCard";

function Bubble({ msg }: { msg: ChatMessage }) {
  const isUser = msg.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[min(680px,85%)] rounded-2xl px-4 py-3 text-sm shadow-sm ${
          isUser
            ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
            : "bg-white text-slate-800 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-100 dark:ring-slate-800"
        }`}
      >
        {msg.content ? (
          <div className="prose prose-sm max-w-none break-words dark:prose-invert">
            <ReactMarkdown>{msg.content}</ReactMarkdown>
          </div>
        ) : msg.pending ? (
          <span className="inline-flex gap-1 text-slate-400">
            <span className="animate-bounce">•</span>
            <span className="animate-bounce [animation-delay:120ms]">•</span>
            <span className="animate-bounce [animation-delay:240ms]">•</span>
          </span>
        ) : null}
        {msg.toolCalls?.map((tc) => (
          <ToolCallCard key={tc.id} tool={tc} />
        ))}
      </div>
    </div>
  );
}

export function MessageList({
  messages,
  loading,
}: {
  messages: ChatMessage[];
  loading: boolean;
}) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-400">Loading…</div>
    );
  }

  if (messages.length === 0) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-400">
        Start a conversation below.
      </div>
    );
  }

  return (
    <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-6 py-6">
      {messages.map((m, i) => (
        <Bubble key={i} msg={m} />
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
