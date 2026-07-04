import { useEffect } from "react";
import { useSessionStore } from "../store/session";
import { Sidebar } from "../components/Sidebar";
import { MessageList } from "../components/MessageList";
import { Composer, COMPOSER_ID } from "../components/Composer";

export function Chat() {
  const {
    messages,
    currentId,
    sending,
    loadingMessages,
    error,
    sendMessage,
    clearError,
    createSession,
  } = useSessionStore();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey)) return;
      const key = e.key.toLowerCase();
      if (key === "k") {
        e.preventDefault();
        createSession();
      } else if (key === "/") {
        e.preventDefault();
        const el = document.getElementById(COMPOSER_ID) as HTMLTextAreaElement | null;
        el?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [createSession]);

  return (
    <div className="flex h-full min-h-0">
      <Sidebar />
      <main className="flex min-h-0 flex-1 flex-col">
        {error && (
          <div className="flex items-center justify-between border-b border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700 dark:border-red-800 dark:bg-red-950 dark:text-red-200">
            <span className="truncate">{error}</span>
            <button
              type="button"
              onClick={clearError}
              className="ml-2 rounded px-2 py-0.5 text-xs hover:bg-red-100 dark:hover:bg-red-900"
            >
              dismiss
            </button>
          </div>
        )}
        <MessageList messages={messages} loading={loadingMessages} />
        <Composer
          onSend={(text) => sendMessage(text)}
          disabled={sending || (!currentId && messages.length > 0)}
        />
      </main>
    </div>
  );
}
