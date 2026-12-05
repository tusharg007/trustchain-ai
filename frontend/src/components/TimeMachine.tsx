import { useEffect, useState } from "react";
import { api } from "../api";
import { Bar, Btn, Stat, num, pct } from "./ui";

const SOURCE_NAMES: Record<string, string> = {
  bureau: "Credit Bureau", bank: "Bank Statement", employment: "Employment", assets: "Assets & Collateral",
  application: "Application Form*", kyc: "KYC Record",
};
const ERROR_LABELS: Record<string, string> = {
  correct: "Correct", evidence_misled: "Evidence misled", reasoning_error: "Reasoning error",
  policy_forced: "Policy forced", missing_info: "Missing info",
};

export default function TimeMachine({ onClose, onDone, onOpenCase }: {
  onClose: () => void; onDone: () => void; onOpenCase: (id: string) => void;
}) {
  const [months, setMonths] = useState(6);
  const [phase, setPhase] = useState<"idle" | "travel" | "done">("idle");
  const [res, setRes] = useState<any>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const pull = async () => {
    setPhase("travel");
    const [r] = await Promise.all([api.timeMachine(months), new Promise((ok) => setTimeout(ok, 1800))]);
    setRes(r); setPhase("done"); onDone();
  };

  const errMax = res?.error_types ? Math.max(...Object.values(res.error_types as Record<string, number>)) : 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-6 backdrop-blur-sm" onClick={onClose}>
      <div className="fade-up max-h-[90vh] w-full max-w-4xl overflow-auto scroll-thin rounded-2xl border border-brass/50 bg-panel p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-[0.25em] text-brass">The Time Machine</div>
            <h2 className="font-display text-3xl font-extrabold">Let the future judge the court.</h2>
            <p className="mt-1 text-sm text-muted">Fast-forward and unseal real repayment outcomes for every decided case. Each mistake gets a post-mortem, and source trust updates.</p>
          </div>
          <button onClick={onClose} className="text-2xl text-muted hover:text-ink" aria-label="Close">×</button>
        </div>

        {phase === "idle" && (
          <div className="mt-8 flex flex-col items-center gap-6">
            <div className="flex gap-2">
              {[3, 6, 12].map((m) => (
                <button key={m} onClick={() => setMonths(m)}
                  className={`rounded-lg border px-5 py-3 font-display text-xl ${months === m ? "border-brass bg-brass/15 text-brass" : "border-line text-muted"}`}>
                  +{m} mo
                </button>
              ))}
            </div>
            <Btn onClick={pull} className="px-10 py-4 text-lg">⏳ Pull the lever</Btn>
          </div>
        )}

        {phase === "travel" && (
          <div className="flex flex-col items-center py-14">
            <div className="spin-clock text-7xl">🕰️</div>
            <div className="mt-4 font-display text-xl text-brass">Travelling {months} months forward…</div>
            <div className="text-sm text-muted">Loans maturing · ledgers closing · outcomes unsealed</div>
          </div>
        )}

        {phase === "done" && res && (res.revealed === 0 ? (
          <div className="py-10 text-center text-muted">{res.message}</div>
        ) : (
          <div className="mt-6 space-y-6">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label="Outcomes revealed" value={res.revealed} hint={`${res.learned_from} learned from`} />
              <Stat label="Auto-decision accuracy" value={pct(res.auto_decision_accuracy, 1)} hint="APPROVE/DENY only" />
              <Stat label="Brier score" value={num(res.brier)} hint="lower is better · 0.25 = coin flip" />
              <Stat label="Referrals that saved us" value={`${res.referrals_that_saved_us}/${res.referrals}`} hint="auto-verdict would have been wrong" />
            </div>

            <div className="grid gap-6 md:grid-cols-2">
              <div>
                <h3 className="mb-2 font-display text-lg">Error attribution</h3>
                {Object.entries(res.error_types).sort((a: any, b: any) => b[1] - a[1]).map(([k, v]: any) => (
                  <div key={k} className="mb-2" title={`${v} case(s)`}>
                    <div className="flex justify-between text-xs"><span>{ERROR_LABELS[k] ?? k}</span><span className="tabular text-muted">{v}</span></div>
                    <Bar value={v} max={errMax} color={k === "correct" ? "var(--color-good)" : "var(--color-def)"} />
                  </div>
                ))}
              </div>
              <div>
                <h3 className="mb-2 font-display text-lg">Source trust: before → after</h3>
                {Object.keys(res.trust_after).map((sid) => {
                  const b = res.trust_before[sid], a = res.trust_after[sid], d = a - b;
                  return (
                    <div key={sid} className="mb-2" title={`${pct(b, 1)} → ${pct(a, 1)}`}>
                      <div className="flex justify-between text-xs">
                        <span>{SOURCE_NAMES[sid] ?? sid}</span>
                        <span className="tabular">
                          {pct(b, 1)} → {pct(a, 1)}{" "}
                          <span className={d >= 0 ? "text-goodtext" : "text-crit"}>{d >= 0 ? "▲" : "▼"}{Math.abs(d * 100).toFixed(1)}</span>
                        </span>
                      </div>
                      <Bar value={a} color="var(--color-def)" />
                    </div>
                  );
                })}
              </div>
            </div>

            {res.postmortems?.length > 0 && (
              <div>
                <h3 className="mb-2 font-display text-lg">Most instructive mistakes</h3>
                <div className="space-y-2">
                  {res.postmortems.map((p: any) => (
                    <button key={p.trace_id} onClick={() => onOpenCase(p.case_id)}
                      className="w-full rounded-lg border border-line bg-panel2 p-3 text-left text-sm transition hover:border-brass">
                      <div className="flex justify-between">
                        <span className="font-mono text-xs text-brass">{p.case_id} · decided {p.decision} · actually {p.actual}</span>
                        <span className="font-mono text-[11px] text-muted">{p.error_type.replaceAll("_", " ")}</span>
                      </div>
                      <div>{p.summary}</div>
                      {p.misleading_exhibits.length > 0 && (
                        <div className="mt-1 text-xs text-muted">Misled by: {p.misleading_exhibits.slice(0, 3).join(" · ")}</div>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
