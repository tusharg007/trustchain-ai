import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { Btn, MiniDecision, Spinner, dm, pct } from "./ui";

const FILTERS = ["all", "pending", "decided", "revealed"] as const;

export default function Docket({ onOpen, onReset }: { onOpen: (id: string) => void; onReset: () => void }) {
  const [cases, setCases] = useState<any[] | null>(null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const load = () => api.cases().then(setCases);
  useEffect(() => { load(); }, []);

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: cases?.length ?? 0 };
    cases?.forEach((x) => (c[x.status] = (c[x.status] ?? 0) + 1));
    return c;
  }, [cases]);

  const shown = (cases ?? []).filter((c) =>
    (filter === "all" || c.status === filter) &&
    (!query || `${c.case_id} ${c.purpose}`.toLowerCase().includes(query.toLowerCase())));

  const batch = async () => {
    setBusy("Clerks are deciding 50 cases with offline agents…");
    await api.batch(50);
    await load();
    setBusy(null);
  };
  const reset = async () => {
    if (!confirm("Wipe all decisions and learned trust?")) return;
    setBusy("Resetting the court…");
    await api.reset();
    setBusy(null);
    onReset();
  };

  return (
    <div className="fade-up">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[11px] uppercase tracking-[0.25em] text-brass">The Docket</div>
          <h1 className="font-display text-4xl font-extrabold">Every loan stands trial.</h1>
          <p className="mt-1 max-w-2xl text-muted">
            300 real applicants from the UCI German Credit records. Their repayment outcomes are sealed until you pull the Time Machine.
            Open a case to convene the court, or let the clerks decide in bulk.
          </p>
        </div>
        <div className="flex gap-2">
          <Btn variant="ghost" onClick={reset}>Reset court</Btn>
          <Btn onClick={batch} disabled={!!busy}>⚡ Decide next 50</Btn>
        </div>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        {FILTERS.map((f) => (
          <button key={f} onClick={() => setFilter(f)}
            className={`rounded-full border px-3 py-1 text-xs capitalize transition ${filter === f ? "border-brass bg-brass/15 text-brass" : "border-line text-muted hover:text-ink"}`}>
            {f} <span className="tabular opacity-70">{counts[f] ?? 0}</span>
          </button>
        ))}
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search case id or purpose…"
          className="ml-auto w-64 rounded-lg border border-line bg-panel px-3 py-1.5 text-sm outline-none focus:border-brass" />
      </div>

      {busy && <div className="mb-4"><Spinner text={busy} /></div>}
      {!cases && <Spinner text="Fetching case files…" />}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
        {shown.map((c) => (
          <button key={c.case_id} onClick={() => onOpen(c.case_id)}
            className="group relative overflow-hidden rounded-lg border border-line bg-panel p-4 text-left transition hover:-translate-y-0.5 hover:border-brass/70">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs text-brass">{c.case_id}</span>
              {c.latest ? <MiniDecision decision={c.latest.decision} /> : <span className="text-[11px] text-muted">awaiting trial</span>}
            </div>
            <div className="mt-2 font-display text-lg capitalize">{c.purpose}</div>
            <div className="tabular text-sm text-muted">{dm(c.credit_amount)} · {c.duration_months} mo</div>
            <div className="mt-3 flex items-center justify-between text-[11px]">
              {c.missing_docs ? <span className="text-warn">⚠ {c.missing_docs} doc missing</span> : <span className="text-muted">file complete</span>}
              {c.latest && <span className="tabular text-muted">conf {pct(c.latest.confidence)}</span>}
            </div>
            {c.latest?.actual && (
              <div className={`mt-2 border-t border-line pt-2 text-[11px] font-semibold ${c.latest.actual === "REPAID" ? "text-goodtext" : "text-crit"}`}>
                {c.latest.actual === "REPAID" ? "✓ Repaid" : "✕ Defaulted"} (revealed)
              </div>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
