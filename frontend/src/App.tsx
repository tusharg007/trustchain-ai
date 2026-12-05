import { useEffect, useState } from "react";
import { api } from "./api";
import Docket from "./components/Docket";
import Courtroom from "./components/Courtroom";
import LearningLab from "./components/LearningLab";
import TimeMachine from "./components/TimeMachine";

type View = "docket" | "courtroom" | "lab";

export default function App() {
  const [view, setView] = useState<View>("docket");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [health, setHealth] = useState<any>(null);
  const [tmOpen, setTmOpen] = useState(false);
  const [epoch, setEpoch] = useState(0); // bumps after Time Machine / reset so views refetch

  useEffect(() => { api.health().then(setHealth).catch(() => setHealth({ ok: false })); }, []);

  const openCase = (id: string) => { setCaseId(id); setView("courtroom"); };

  const tab = (v: View, label: string, disabled = false) => (
    <button disabled={disabled} onClick={() => setView(v)}
      className={`px-3 py-1.5 text-sm transition disabled:opacity-30 ${view === v ? "border-b-2 border-brass text-ink" : "text-muted hover:text-ink"}`}>
      {label}
    </button>
  );

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-0 z-30 border-b border-line bg-page/85 backdrop-blur">
        <div className="mx-auto flex max-w-[1500px] items-center gap-6 px-6 py-3">
          <button onClick={() => setView("docket")} className="flex items-center gap-2">
            <span className="text-2xl">⚖️</span>
            <span className="font-display text-xl font-extrabold tracking-wide">
              Trust<span className="text-brass">Chain</span> <span className="text-muted">AI</span>
            </span>
          </button>
          <nav className="flex gap-1">
            {tab("docket", "Docket")}
            {tab("courtroom", caseId ? `Courtroom · ${caseId}` : "Courtroom", !caseId)}
            {tab("lab", "Learning Lab")}
          </nav>
          <div className="ml-auto flex items-center gap-3">
            {health && (
              <span className={`rounded-full border px-3 py-1 text-xs ${health.llm ? "border-def/50 text-def" : "border-line text-muted"}`}
                title={health.llm ? "LLM agents active; offline agents stand by" : "No GEMINI_API_KEY: offline rule-based agents"}>
                {health.ok === false ? "● backend offline" : health.llm ? `● ${health.llm}` : "● offline agents"}
              </span>
            )}
            <button onClick={() => setTmOpen(true)}
              className="group flex items-center gap-2 rounded-lg border border-brass/60 bg-brass/10 px-4 py-2 text-sm font-semibold text-brass transition hover:bg-brass hover:text-black">
              <span className="transition group-hover:-rotate-90">⏳</span> Time Machine
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1500px] flex-1 px-6 py-6">
        {view === "docket" && <Docket key={epoch} onOpen={openCase} onReset={() => setEpoch((e) => e + 1)} />}
        {view === "courtroom" && caseId && <Courtroom key={`${caseId}-${epoch}`} caseId={caseId} llm={!!health?.llm} />}
        {view === "lab" && <LearningLab key={epoch} />}
      </main>

      <footer className="border-t border-line py-3 text-center text-xs text-muted">
        TrustChain AI · SNH-AI-05 · Data: UCI Statlog German Credit (CC BY 4.0) · Protected attributes never reach the court.
      </footer>

      {tmOpen && (
        <TimeMachine onClose={() => setTmOpen(false)} onDone={() => setEpoch((e) => e + 1)}
          onOpenCase={(id) => { setTmOpen(false); openCase(id); }} />
      )}
    </div>
  );
}
