import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Chat } from "./pages/Chat";
import { Settings } from "./pages/Settings";
import { Skills } from "./pages/Skills";
import { SoulPage } from "./pages/Soul";

const NAV = [
  { to: "/chat", label: "Chat" },
  { to: "/skills", label: "Skills" },
  { to: "/soul", label: "Soul" },
  { to: "/settings", label: "Settings" },
];

function Nav() {
  const { pathname } = useLocation();
  return (
    <nav className="flex items-center gap-1 border-b border-slate-200 bg-white px-4 py-2 dark:border-slate-800 dark:bg-slate-900">
      <span className="mr-4 font-semibold">My Assistant</span>
      {NAV.map((item) => {
        const active = pathname.startsWith(item.to);
        return (
          <Link
            key={item.to}
            to={item.to}
            className={`rounded px-3 py-1 text-sm transition ${
              active
                ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

function App() {
  return (
    <BrowserRouter>
      <div className="flex h-full flex-col">
        <Nav />
        <div className="min-h-0 flex-1">
          <Routes>
            <Route path="/" element={<Navigate to="/chat" replace />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/skills" element={<Skills />} />
            <Route path="/soul" element={<SoulPage />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  );
}

export default App;
