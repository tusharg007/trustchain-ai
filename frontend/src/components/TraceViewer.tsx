import { useState } from "react";
import { Btn } from "./ui";

export default function TraceViewer({ trace, hashValid }: { trace: any; hashValid: boolean | null }) {
  const [copied, setCopied] = useState(false);
  const json = JSON.stringify(trace, null, 2);

  const copy = async () => { await navigator.clipboard.writeText(json); setCopied(true); setTimeout(() => setCopied(false), 1500); };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    a.download = `${trace.trace_id}.json`;
    a.click();
  };

  return (
    <div className="rounded-xl border border-line bg-panel p-4">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <span className="font-mono text-sm text-brass">{trace.trace_id}</span>
        <span className="rounded bg-panel2 px-2 py-0.5 font-mono text-[11px] text-muted">{trace.schema_version}</span>
        <span className={`rounded px-2 py-0.5 text-[11px] ${hashValid ? "bg-good/15 text-goodtext" : "bg-crit/15 text-crit"}`}
          title={`sha256 ${trace.content_hash}`}>
          {hashValid ? "✓" : "✕"} sha256 {trace.content_hash.slice(0, 16)}…
        </span>
        <div className="ml-auto flex gap-2">
          <Btn variant="ghost" onClick={copy}>{copied ? "Copied ✓" : "Copy JSON"}</Btn>
          <Btn variant="ghost" onClick={download}>Download</Btn>
        </div>
      </div>
      <div className="max-h-[560px] space-y-1 overflow-auto scroll-thin font-mono text-xs">
        {Object.entries(trace).map(([k, v]) => {
          const simple = v === null || typeof v !== "object";
          return simple ? (
            <div key={k}><span className="text-def">{k}</span>: <span className="text-ink/80">{JSON.stringify(v)}</span></div>
          ) : (
            <details key={k} className="group">
              <summary className="cursor-pointer select-none">
                <span className="text-def">{k}</span>{" "}
                <span className="text-muted">{Array.isArray(v) ? `[${v.length}]` : `{${Object.keys(v as object).length}}`}</span>
              </summary>
              <pre className="ml-4 whitespace-pre-wrap border-l border-line pl-3 text-ink/80">{JSON.stringify(v, null, 2)}</pre>
            </details>
          );
        })}
      </div>
    </div>
  );
}
