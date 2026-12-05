import type { ReactNode } from "react";

export const pct = (x: number | null | undefined, d = 0) =>
  x === null || x === undefined ? "—" : `${(x * 100).toFixed(d)}%`;
export const num = (x: number | null | undefined, d = 3) =>
  x === null || x === undefined ? "—" : x.toFixed(d);
export const dm = (x: number) => `${Math.round(x).toLocaleString("en-IN")} DM`;

export const DECISION_STYLE: Record<string, { color: string; label: string; icon: string }> = {
  APPROVE: { color: "text-good", label: "APPROVED", icon: "✓" },
  DENY: { color: "text-crit", label: "DENIED", icon: "✕" },
  REFER: { color: "text-warn", label: "REFERRED", icon: "⚑" },
};

export function Stamp({ decision, size = "text-3xl", animate = false }: { decision: string; size?: string; animate?: boolean }) {
  const s = DECISION_STYLE[decision] ?? { color: "text-muted", label: decision, icon: "" };
  return <span className={`stamp ${s.color} ${size} ${animate ? "slam" : ""}`}>{s.label}</span>;
}

export function MiniDecision({ decision }: { decision: string }) {
  const s = DECISION_STYLE[decision];
  if (!s) return null;
  return (
    <span className={`inline-flex items-center gap-1 rounded border border-current px-1.5 py-0.5 text-[11px] font-semibold tracking-wider ${s.color}`}>
      {s.icon} {decision}
    </span>
  );
}

export function Panel({ title, kicker, children, className = "", right }: {
  title?: ReactNode; kicker?: string; children: ReactNode; className?: string; right?: ReactNode;
}) {
  return (
    <section className={`rounded-xl border border-line bg-panel/90 p-4 shadow-[0_8px_30px_rgba(0,0,0,0.35)] ${className}`}>
      {(title || kicker) && (
        <header className="mb-3 flex items-end justify-between gap-2">
          <div>
            {kicker && <div className="text-[10px] uppercase tracking-[0.2em] text-brass">{kicker}</div>}
            {title && <h3 className="font-display text-lg font-semibold">{title}</h3>}
          </div>
          {right}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="rounded-lg border border-line bg-panel2/60 px-4 py-3">
      <div className="text-[11px] uppercase tracking-wider text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
    </div>
  );
}

export function Bar({ value, max = 1, color = "var(--color-def)", label }: { value: number; max?: number; color?: string; label?: string }) {
  const w = Math.max(0, Math.min(1, Math.abs(value) / max)) * 100;
  return (
    <div className="h-2 w-full rounded-full bg-line/60" title={label}>
      <div className="h-2 rounded-full transition-all duration-700" style={{ width: `${w}%`, background: color }} />
    </div>
  );
}

export function Spinner({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-3 text-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brass border-t-transparent" />
      {text}
    </div>
  );
}

export function Btn({ children, onClick, variant = "brass", disabled, className = "" }: {
  children: ReactNode; onClick?: () => void; variant?: "brass" | "ghost"; disabled?: boolean; className?: string;
}) {
  const v = variant === "brass"
    ? "bg-brass text-black hover:brightness-110"
    : "border border-line text-ink hover:border-brass hover:text-brass";
  return (
    <button onClick={onClick} disabled={disabled}
      className={`rounded-lg px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40 ${v} ${className}`}>
      {children}
    </button>
  );
}
