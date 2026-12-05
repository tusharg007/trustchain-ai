import { useEffect, useState } from "react";
import {
  CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../api";
import { Panel, Spinner, Stat, num, pct } from "./ui";

// Dark-mode categorical slots, fixed order (validated reference palette): identity follows the source, never its rank.
const SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"];
const AXIS = { stroke: "#474747", tick: { fill: "#9c9c9c", fontSize: 11 } };
const GRID = <CartesianGrid stroke="#303030" vertical={false} />;
const TIP = { contentStyle: { background: "#191919", border: "1px solid #303030", borderRadius: 8, color: "#efefef", fontSize: 12 },
  labelStyle: { color: "#9c9c9c" }, cursor: { stroke: "#474747" } };
const LEGEND = { wrapperStyle: { fontSize: 12, color: "#9c9c9c" } };

export default function LearningLab() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.learning().then(setD); }, []);
  if (!d) return <Spinner text="Opening the lab notebooks…" />;

  const epochs = d.epochs;
  const latest = epochs.at(-1);
  const trustSeries = epochs.length
    ? [{ epoch: "start", ...epochs[0].trust_before }, ...epochs.map((e: any) => ({ epoch: `E${e.epoch}`, ...e.trust_after }))]
    : [];
  const perf = epochs.map((e: any) => ({ epoch: `E${e.epoch}`, auto: e.auto_decision_accuracy, verdict: e.verdict_accuracy, brier: e.brier, ece: e.ece }));
  const calib = d.calibration.bins.map((b: any) => ({ x: b.mean_confidence, y: b.accuracy, n: b.count }));
  const oc = Object.entries(d.overconfidence) as [string, any][];
  const ar = d.agent_record;
  const totalAr = ar.prosecutor + ar.defender;

  return (
    <div className="fade-up space-y-5">
      <div>
        <div className="text-[11px] uppercase tracking-[0.25em] text-brass">Learning Lab</div>
        <h1 className="font-display text-4xl font-extrabold">The court reviews itself.</h1>
        <p className="mt-1 max-w-3xl text-muted">Every revealed outcome rescores the evidence sources (Beta posteriors on log-loss gain),
          recalibrates confidence and audits the judge's honesty. Assumptions get replaced by evidence.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <Stat label="Prior model CV-AUC" value={num(d.prior_model.cv_auc, 3)} hint="logistic regression, 700 loans" />
        <Stat label="Learning epochs" value={epochs.length} hint={`${d.calibration.n} outcomes learned`} />
        <Stat label="Calibration error (ECE)" value={d.calibration.ece === null ? "—" : num(d.calibration.ece)} hint="0 = perfectly honest confidence" />
        <Stat label="Auto accuracy (latest)" value={pct(latest?.auto_decision_accuracy, 1)} hint="approve/deny decisions" />
        <Stat label="Advocate scoreboard" value={totalAr ? <span><span className="text-pros">{ar.prosecutor}</span> : <span className="text-def">{ar.defender}</span></span> : "—"}
          hint="Prosecution : Defence wins" />
      </div>

      {!epochs.length && (
        <Panel><p className="text-muted">No outcomes yet. Decide some cases on the Docket, then pull the <span className="text-brass">Time Machine</span>.</p></Panel>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel kicker="Source trust" title="Assumed vs. learned reliability">
          <div className="space-y-3">
            {d.sources.map((s: any, i: number) => (
              <div key={s.id} title={`declared ${pct(s.declared_reliability)} · learned ${pct(s.trust, 1)} · evidence weight ×${s.weight}`}>
                <div className="flex justify-between text-sm">
                  <span className="flex items-center gap-2"><span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: SERIES[i] }} />{s.name}</span>
                  <span className="tabular text-muted">learned {pct(s.trust, 1)} · weight ×{s.weight.toFixed(2)}</span>
                </div>
                <div className="relative mt-1 h-2.5 rounded-full bg-line/60">
                  <div className="h-2.5 rounded-full transition-all duration-700" style={{ width: `${s.trust * 100}%`, background: SERIES[i] }} />
                  <div className="absolute -top-1 h-4.5 w-0.5 bg-ink" style={{ left: `${s.declared_reliability * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-3 flex gap-4 text-xs text-muted">
            <span><span className="inline-block h-2 w-4 rounded align-middle" style={{ background: `linear-gradient(90deg, ${SERIES.join(",")})` }} /> learned trust (bar)</span>
            <span><span className="inline-block h-3 w-0.5 bg-ink align-middle" /> declared (assumed) reliability</span>
          </div>
        </Panel>

        <Panel kicker="Honesty audit" title="Judge overconfidence index">
          {oc.length ? (
            <div className="space-y-3">
              {oc.map(([fam, v]) => (
                <div key={fam} className="rounded-lg bg-panel2 p-3">
                  <div className="flex justify-between">
                    <span className="font-mono text-sm text-brass">{fam} judge</span>
                    <span className={`tabular font-semibold ${v.overconfidence_index > 0.05 ? "text-warn" : "text-goodtext"}`}>
                      {v.overconfidence_index > 0 ? "+" : ""}{pct(v.overconfidence_index, 1)} {v.overconfidence_index > 0.05 ? "⚠ overconfident" : "✓ honest"}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-muted">claims {pct(v.mean_self_confidence, 1)} confidence · actually right {pct(v.accuracy, 1)} of {v.n} times</div>
                </div>
              ))}
              <p className="text-xs text-muted">Index = mean self-reported confidence − real accuracy. LLM judges are audited against reality, not trusted on their word.</p>
            </div>
          ) : <p className="text-sm text-muted">Awaiting outcomes.</p>}
        </Panel>

        <Panel kicker="Calibration" title="Reliability diagram">
          <div className="h-64">
            <ResponsiveContainer>
              <ComposedChart margin={{ top: 8, right: 16, bottom: 18, left: 0 }}>
                {GRID}
                <XAxis type="number" dataKey="x" domain={[0.4, 1]} {...AXIS} tickFormatter={(v) => pct(v)}
                  label={{ value: "stated confidence", position: "insideBottom", offset: -10, fill: "#9c9c9c", fontSize: 11 }} />
                <YAxis type="number" dataKey="y" domain={[0, 1]} {...AXIS} tickFormatter={(v) => pct(v)} />
                <ReferenceLine segment={[{ x: 0.4, y: 0.4 }, { x: 1, y: 1 }]} stroke="#9c9c9c" strokeDasharray="4 4"
                  label={{ value: "perfect calibration", fill: "#9c9c9c", fontSize: 10, position: "insideTopLeft" }} />
                <Tooltip {...TIP} formatter={(v: any, k: any) => [pct(v, 1), k === "y" ? "actual accuracy" : "stated confidence"]} />
                <Scatter data={calib} fill="#338ced" stroke="#191919" strokeWidth={2} name="bins" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-muted">Each dot is a confidence bin. Below the diagonal means the court was overconfident there; calibration corrects future confidence.</p>
        </Panel>

        <Panel kicker="Source trust over time" title="Trust by epoch">
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={trustSeries} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                {GRID}
                <XAxis dataKey="epoch" {...AXIS} />
                <YAxis domain={["auto", "auto"]} {...AXIS} tickFormatter={(v) => pct(v)} />
                <Tooltip {...TIP} formatter={(v: any) => pct(v, 1)} />
                <Legend {...LEGEND} />
                {d.sources.map((s: any, i: number) => (
                  <Line key={s.id} dataKey={s.id} name={s.name.replace(" (self-declared)", "*")} stroke={SERIES[i]} strokeWidth={2}
                    dot={{ r: 4, strokeWidth: 2, stroke: "#191919", fill: SERIES[i] }} activeDot={{ r: 5 }} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel kicker="Performance" title="Accuracy by epoch">
          <div className="h-56">
            <ResponsiveContainer>
              <LineChart data={perf} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                {GRID}
                <XAxis dataKey="epoch" {...AXIS} />
                <YAxis domain={[0.5, 1]} {...AXIS} tickFormatter={(v) => pct(v)} />
                <Tooltip {...TIP} formatter={(v: any) => pct(v, 1)} />
                <Legend {...LEGEND} />
                <Line dataKey="auto" name="Auto-decision accuracy" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, fill: SERIES[0], stroke: "#191919", strokeWidth: 2 }} />
                <Line dataKey="verdict" name="Judge verdict accuracy" stroke={SERIES[1]} strokeWidth={2} dot={{ r: 4, fill: SERIES[1], stroke: "#191919", strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel kicker="Performance" title="Error by epoch (lower is better)">
          <div className="h-56">
            <ResponsiveContainer>
              <LineChart data={perf} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
                {GRID}
                <XAxis dataKey="epoch" {...AXIS} />
                <YAxis domain={[0, "auto"]} {...AXIS} />
                <Tooltip {...TIP} formatter={(v: any) => num(v)} />
                <Legend {...LEGEND} />
                <Line dataKey="brier" name="Brier score" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, fill: SERIES[0], stroke: "#191919", strokeWidth: 2 }} />
                <Line dataKey="ece" name="Calibration error (ECE)" stroke={SERIES[1]} strokeWidth={2} dot={{ r: 4, fill: SERIES[1], stroke: "#191919", strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>
    </div>
  );
}
