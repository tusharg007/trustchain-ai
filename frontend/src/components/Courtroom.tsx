import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import EvidenceBoard from "./EvidenceBoard";
import TraceViewer from "./TraceViewer";
import { Bar, Btn, MiniDecision, Panel, Spinner, Stamp, dm, num, pct } from "./ui";

// Stages of the staged replay: 0 idle, 1 exhibits, 2 prosecution, 3 defence, 4 judge, 5 verdict
const STAGE_LABELS = ["", "Exhibits entered into the record", "The Prosecution addresses the court",
  "The Defence responds", "The Judge deliberates", "Verdict"];

export default function Courtroom({ caseId, llm }: { caseId: string; llm: boolean }) {
  const [detail, setDetail] = useState<any>(null);
  const [trace, setTrace] = useState<any>(null);
  const [hashValid, setHashValid] = useState<boolean | null>(null);
  const [stage, setStage] = useState(0);
  const [running, setRunning] = useState(false);
  const [useLlm, setUseLlm] = useState(llm);
  const [hover, setHover] = useState<string[]>([]);
  const [tab, setTab] = useState<"board" | "trace">("board");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.caseDetail(caseId).then(async (d) => {
      setDetail(d);
      const last = d.traces.at(-1);
      if (last) {
        const r = await api.trace(last.trace_id);
        setTrace(r.trace); setHashValid(r.hash_valid); setStage(5);
      }
    });
  }, [caseId]);

  const convene = async () => {
    setRunning(true); setError(null); setTrace(null); setStage(1);
    try {
      const t = await api.decide(caseId, useLlm);
      const r = await api.trace(t.trace_id);
      setTrace(r.trace); setHashValid(r.hash_valid);
      for (const s of [2, 3, 4, 5]) {
        await new Promise((res) => setTimeout(res, s === 5 ? 1100 : 850));
        setStage(s);
      }
      api.caseDetail(caseId).then(setDetail);
    } catch (e: any) {
      setError(e.message); setStage(0);
    } finally {
      setRunning(false);
    }
  };

  const exhibits = trace?.exhibits ?? detail?.exhibits ?? [];
  const missing = trace?.missing_info ?? detail?.missing_info ?? [];
  const conflicts = trace?.conflicts ?? detail?.conflicts ?? [];
  const maxW = useMemo(() => Math.max(0.01, ...exhibits.map((e: any) => Math.abs(e.weighted_contribution))), [exhibits]);

  if (!detail) return <Spinner text={`Retrieving case file ${caseId}…`} />;
  const s = detail.summary;

  return (
    <div className="fade-up space-y-5">
      {/* Case header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="font-mono text-xs text-brass">{caseId} · {detail.traces.length} prior hearing(s)</div>
          <h1 className="font-display text-4xl font-extrabold capitalize">
            {s.purpose} loan · <span className="tabular">{dm(s.credit_amount)}</span>
          </h1>
          <p className="text-muted">{s.duration_months} months · {exhibits.length} exhibits from {new Set(exhibits.map((e: any) => e.source_id)).size} sources · {missing.length} gap(s) · {conflicts.length} conflict(s)</p>
        </div>
        <div className="flex items-center gap-3">
          <label className={`flex items-center gap-2 text-sm ${llm ? "" : "opacity-40"}`} title={llm ? "" : "Set GEMINI_API_KEY in backend/.env"}>
            <input type="checkbox" checked={useLlm && llm} disabled={!llm} onChange={(e) => setUseLlm(e.target.checked)} className="accent-[#c9a24a]" />
            Gemini advocates
          </label>
          <Btn onClick={convene} disabled={running}>
            {running ? "Court in session…" : trace ? "↻ Re-try this case" : "🔨 Convene the court"}
          </Btn>
        </div>
      </div>
      {error && <div className="rounded-lg border border-crit/50 bg-crit/10 p-3 text-sm text-crit">{error}</div>}
      {stage > 0 && stage < 5 && (
        <div className="flex items-center gap-3 rounded-lg border border-brass/40 bg-brass/5 px-4 py-2 text-sm text-brass">
          <span className="h-2 w-2 animate-ping rounded-full bg-brass" /> {STAGE_LABELS[stage]}…
        </div>
      )}

      <div className="grid grid-cols-12 gap-5">
        {/* Exhibits */}
        <Panel kicker="Evidence" title="Exhibits" className="col-span-12 lg:col-span-3 max-h-[760px] overflow-auto scroll-thin">
          <ul className="space-y-1.5">
            {exhibits.map((e: any) => {
              const lit = hover.includes(e.id);
              const color = e.polarity > 0 ? "var(--color-good)" : e.polarity < 0 ? "var(--color-crit)" : "var(--color-axis)";
              return (
                <li key={e.id} onMouseEnter={() => setHover([e.id])} onMouseLeave={() => setHover([])}
                  className={`rounded-md border p-2 transition ${lit ? "border-brass bg-brass/10" : "border-transparent hover:border-line"}`}>
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-mono text-brass">{e.id}</span>
                    <span className="text-muted">{e.source_name.replace(" (self-declared)", "*")}</span>
                  </div>
                  <div className="text-sm leading-snug">{e.claim}</div>
                  <div className="mt-1 flex items-center gap-2">
                    <Bar value={e.weighted_contribution} max={maxW} color={color} />
                    <span className="w-20 shrink-0 text-right text-[10px] text-muted">
                      {e.polarity > 0 ? "▲ repay" : e.polarity < 0 ? "▼ default" : "· neutral"}
                    </span>
                  </div>
                  {e.trust_weight !== 1 && <div className="text-[10px] text-muted">source trust ×{e.trust_weight.toFixed(2)}</div>}
                </li>
              );
            })}
          </ul>
          {missing.length > 0 && (
            <div className="mt-4">
              <div className="mb-1 text-[11px] uppercase tracking-wider text-warn">Missing information</div>
              {missing.map((m: any) => (
                <div key={m.id} onMouseEnter={() => setHover([m.id])} onMouseLeave={() => setHover([])}
                  className={`mb-1 rounded-md border p-2 text-sm ${hover.includes(m.id) ? "border-brass bg-brass/10" : "border-warn/30"}`}>
                  <span className="font-mono text-[11px] text-warn">{m.id} · {m.severity}</span>
                  <div>{m.what}</div>
                  <div className="text-[11px] text-muted">Remedy: {m.remedy}</div>
                </div>
              ))}
            </div>
          )}
          {conflicts.length > 0 && (
            <div className="mt-4">
              <div className="mb-1 text-[11px] uppercase tracking-wider text-pros">Conflicts detected</div>
              {conflicts.map((c: any) => (
                <div key={c.id} onMouseEnter={() => setHover([c.id, ...c.exhibit_ids])} onMouseLeave={() => setHover([])}
                  className={`mb-1 rounded-md border p-2 text-xs ${hover.includes(c.id) ? "border-brass bg-brass/10" : "border-pros/30"}`}>
                  <span className="font-mono text-pros">{c.id} · {c.kind.replaceAll("_", " ")}</span>
                  <div className="text-ink/90">{c.description}</div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        {/* Debate */}
        <div className="col-span-12 space-y-4 lg:col-span-5">
          {!trace && !running && (
            <Panel className="flex min-h-[300px] flex-col items-center justify-center text-center">
              <div className="text-6xl">⚖️</div>
              <p className="mt-3 max-w-sm text-muted">The court has not yet heard this case. Convene it: a Prosecutor will argue for denial,
                a Defender for approval, and a Judge must cite evidence for every claim.</p>
            </Panel>
          )}
          {running && stage < 2 && <Panel><Spinner text="Advocates are preparing their briefs…" /></Panel>}
          {trace && stage >= 2 && <Brief brief={trace.prosecution} setHover={setHover} />}
          {trace && stage >= 3 && <Brief brief={trace.defense} setHover={setHover} />}
          {trace && stage >= 4 && <JudgeCard j={trace.judgment} setHover={setHover} deliberating={stage === 4} />}
        </div>

        {/* Verdict & audit */}
        <div className="col-span-12 space-y-4 lg:col-span-4">
          {trace && stage >= 5 ? (
            <>
              <VerdictCard t={trace} animate={running || stage === 5} />
              <ConfidenceCard c={trace.confidence} />
              <PolicyCard checks={trace.policy_checks} overridden={trace.overridden_by} />
              <AuditCard a={trace.self_audit} hashValid={hashValid} excluded={trace.excluded_fields} />
              {trace.outcome && <OutcomeCard t={trace} />}
            </>
          ) : (
            <Panel kicker="Verdict" title="Awaiting judgment"><p className="text-sm text-muted">The bench is empty.</p></Panel>
          )}
        </div>
      </div>

      {trace && stage >= 5 && (
        <div>
          <div className="mb-2 flex gap-1">
            {(["board", "trace"] as const).map((k) => (
              <button key={k} onClick={() => setTab(k)}
                className={`rounded-t-lg px-4 py-2 text-sm ${tab === k ? "bg-panel text-brass" : "text-muted hover:text-ink"}`}>
                {k === "board" ? "🧷 Evidence Board" : "{ } Decision Trace"}
              </button>
            ))}
          </div>
          {tab === "board" ? <EvidenceBoard graph={trace.evidence_graph} /> : <TraceViewer trace={trace} hashValid={hashValid} />}
        </div>
      )}
    </div>
  );
}

function Cites({ ids, setHover }: { ids: string[]; setHover: (x: string[]) => void }) {
  return (
    <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">
      {ids.map((id) => (
        <span key={id} onMouseEnter={() => setHover([id])} onMouseLeave={() => setHover([])}
          className="cursor-help rounded bg-brass/15 px-1.5 font-mono text-[10px] text-brass hover:bg-brass hover:text-black">{id}</span>
      ))}
    </span>
  );
}

function Brief({ brief, setHover }: { brief: any; setHover: (x: string[]) => void }) {
  const pros = brief.role === "prosecutor";
  const accent = pros ? "border-pros text-pros" : "border-def text-def";
  return (
    <section className={`fade-up rounded-xl border-l-4 bg-panel p-4 ${pros ? "border-pros" : "border-def"}`}>
      <div className="mb-2 flex items-center justify-between">
        <div className={`font-display text-lg font-semibold ${accent.split(" ")[1]}`}>
          {pros ? "🗡️ The Prosecution" : "🛡️ The Defence"}
          <span className="ml-2 text-xs font-normal text-muted">moves to {brief.stance}</span>
        </div>
        <span className="font-mono text-[10px] text-muted">{brief.engine}{brief.error && " (fallback)"}</span>
      </div>
      <ol className="space-y-2">
        {brief.arguments.map((a: any, i: number) => (
          <li key={i} className="fade-up text-sm leading-relaxed" style={{ animationDelay: `${i * 120}ms` }}>
            <span className="text-muted">{i + 1}.</span> {a.text}
            {a.cites.length ? <Cites ids={a.cites} setHover={setHover} /> : <span className="ml-1 text-[10px] text-warn">(uncited: no weight)</span>}
          </li>
        ))}
      </ol>
      <p className="mt-2 border-t border-line pt-2 text-xs italic text-muted">{brief.summary}</p>
    </section>
  );
}

function JudgeCard({ j, setHover, deliberating }: { j: any; setHover: (x: string[]) => void; deliberating: boolean }) {
  return (
    <section className="fade-up rounded-xl border border-brass/40 bg-gradient-to-b from-brass/10 to-panel p-4">
      <div className="mb-2 flex items-center justify-between">
        <div className="font-display text-lg font-semibold text-brass"><span className={deliberating ? "gavel" : ""}>🔨</span> The Judge</div>
        <span className="font-mono text-[10px] text-muted">{j.engine}{j.error && " (fallback)"}</span>
      </div>
      {deliberating ? <Spinner text="Weighing the briefs against the record…" /> : (
        <>
          <p className="text-sm">{j.rationale}</p>
          <div className="mt-3 text-[11px] uppercase tracking-wider text-muted">Reasoning path</div>
          <ol className="mt-1 space-y-1 border-l border-brass/40 pl-3">
            {j.reasoning_path.map((step: string, i: number) => (
              <li key={i} className="text-sm"><span className="font-mono text-[10px] text-brass">{i + 1}</span> {step}</li>
            ))}
          </ol>
          {j.cited_exhibits.length > 0 && (
            <div className="mt-2 text-xs text-muted">Relies on <Cites ids={j.cited_exhibits} setHover={setHover} /></div>
          )}
          {j.dismissed_arguments.length > 0 && (
            <details className="mt-2 text-xs text-muted">
              <summary className="cursor-pointer">Dismissed arguments ({j.dismissed_arguments.length})</summary>
              <ul className="mt-1 list-disc pl-4">{j.dismissed_arguments.map((d: string, i: number) => <li key={i}>{d}</li>)}</ul>
            </details>
          )}
        </>
      )}
    </section>
  );
}

function VerdictCard({ t, animate }: { t: any; animate: boolean }) {
  return (
    <Panel kicker="Final decision" className="text-center">
      <div className="py-4"><Stamp decision={t.final_decision} size="text-4xl" animate={animate} /></div>
      <div className="text-sm text-muted">
        Judge ruled <MiniDecision decision={t.verdict} />
        {t.overridden_by.length > 0 && <> · overridden by <span className="font-mono text-warn">{t.overridden_by.join(", ")}</span></>}
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2 text-left">
        <div className="rounded-lg bg-panel2 p-2"><div className="text-[10px] uppercase text-muted">P(repay)</div><div className="tabular text-xl">{pct(t.confidence.p_repay, 1)}</div></div>
        <div className="rounded-lg bg-panel2 p-2"><div className="text-[10px] uppercase text-muted">Confidence</div><div className="tabular text-xl">{pct(t.confidence.calibrated, 1)}</div></div>
      </div>
    </Panel>
  );
}

function ConfidenceCard({ c }: { c: any }) {
  const rows: [string, number, string][] = [
    ["Actuarial model P(repay)", c.p_repay_model, "Logistic prior trained on 700 historical loans"],
    ["Trust-weighted P(repay)", c.p_repay, "Each source's evidence scaled by what outcomes taught us"],
    ["P(verdict correct)", c.p_decision, "Probability the judge's verdict is right"],
    ["After doubt penalties", c.combined, `conflicts ${num(c.conflict_score, 2)} · gaps ${num(c.missing_score, 2)} · debate margin ${num(c.debate_margin, 2)}`],
    ["Calibrated on outcomes", c.calibrated, "Corrected by past accuracy at this confidence level"],
  ];
  const gap = c.overconfidence_gap;
  return (
    <Panel kicker="Confidence engine" title="Pricing the doubt">
      <div className="space-y-2">
        {rows.map(([label, v, hint]) => (
          <div key={label} title={hint}>
            <div className="flex justify-between text-xs"><span className="text-muted">{label}</span><span className="tabular">{pct(v, 1)}</span></div>
            <Bar value={v} color="var(--color-def)" />
          </div>
        ))}
      </div>
      <div className={`mt-3 rounded-lg border p-2 text-xs ${gap > 0.1 ? "border-warn/50 text-warn" : "border-line text-muted"}`}>
        Judge claimed <b className="tabular">{pct(c.llm_self_confidence)}</b> vs engine <b className="tabular">{pct(c.calibrated)}</b>
        {gap > 0.1 ? ` ⚠ overconfident by ${pct(gap)}` : " · consistent"}
      </div>
    </Panel>
  );
}

function PolicyCard({ checks, overridden }: { checks: any[]; overridden: string[] }) {
  return (
    <Panel kicker="Policy clerk" title="Hard constraints">
      <ul className="space-y-1.5 text-sm">
        {checks.map((p) => (
          <li key={p.id} className="flex gap-2" title={p.detail}>
            <span className={p.passed ? "text-goodtext" : overridden.includes(p.id) ? "text-warn" : "text-muted"}>{p.passed ? "✓" : "✕"}</span>
            <span className="font-mono text-[11px] text-muted">{p.id}</span>
            <span className="flex-1">{p.name}</span>
            {overridden.includes(p.id) && <span className="text-[10px] font-semibold text-warn">→ {p.effect}</span>}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function AuditCard({ a, hashValid, excluded }: { a: any; hashValid: boolean | null; excluded: any[] }) {
  return (
    <Panel kicker="Self-audit" title="Did the court behave?">
      <ul className="space-y-1 text-sm">
        <li>{a.hallucinated_citations.length ? "⚠" : "✓"} {a.hallucinated_citations.length} hallucinated citation(s) stripped</li>
        <li>{a.uncited_arguments ? "⚠" : "✓"} {a.uncited_arguments} uncited argument(s)</li>
        <li>✓ Protected fields excluded: <span className="text-muted">{excluded.map((e) => e.field).join(", ")}</span></li>
        <li>{hashValid ? "✓ Trace hash verified: tamper-evident" : "⚠ Trace hash mismatch"}</li>
      </ul>
      {a.warnings.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs text-warn">{a.warnings.map((w: string, i: number) => <li key={i}>⚠ {w}</li>)}</ul>
      )}
      <div className="mt-2 flex flex-wrap gap-1">
        {Object.entries(a.engines).map(([role, eng]: any) => (
          <span key={role} className="rounded bg-panel2 px-2 py-0.5 font-mono text-[10px] text-muted">{role}: {eng}</span>
        ))}
      </div>
    </Panel>
  );
}

function OutcomeCard({ t }: { t: any }) {
  const o = t.outcome, at = t.attribution;
  const repaid = o.actual === "REPAID";
  return (
    <Panel kicker={`Post-mortem · ${o.horizon_months ? `${o.horizon_months} months later` : "outcome on record"}`} title="What actually happened" className="border-brass/50">
      <div className={`font-display text-2xl ${repaid ? "text-goodtext" : "text-crit"}`}>{repaid ? "✓ Repaid" : "✕ Defaulted"}</div>
      <div className="mt-1 text-sm">
        {o.final_correct === null ? (o.referral_saved ? "Referral saved us: the auto-verdict was wrong." : "Referred; the auto-verdict would have been right.")
          : o.final_correct ? "Decision was correct." : "Decision was wrong."}
        <span className="tabular text-muted"> · Brier {num(o.brier)}</span>
      </div>
      <div className="mt-2 rounded-lg bg-panel2 p-2 text-sm">
        <span className="font-mono text-[11px] text-brass">{at.error_type.replaceAll("_", " ")}</span>
        <div>{at.summary}</div>
        <div className="mt-1 text-xs text-muted">The {at.winning_agent} had it right.{!at.learned && " (Not re-learned: this case was already learned from.)"}</div>
      </div>
      {Object.keys(at.trust_deltas).length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1 text-[11px]">
          {Object.entries(at.trust_deltas).map(([sid, d]: any) => (
            <span key={sid} className={`rounded px-1.5 ${d > 0 ? "bg-good/15 text-goodtext" : "bg-crit/15 text-crit"}`}>
              {sid} {d > 0 ? "▲" : "▼"}{Math.abs(d * 100).toFixed(2)}pt
            </span>
          ))}
        </div>
      )}
    </Panel>
  );
}
