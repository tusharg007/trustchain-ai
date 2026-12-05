import { useMemo } from "react";
import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";

// Column layout: sources & gaps → exhibits → dimensions & verdict → advocates' arguments
const COLUMN: Record<string, number> = { source: 0, missing: 0, exhibit: 330, dimension: 720, verdict: 720, argument: 1000 };

const EDGE_STYLE: Record<string, { stroke: string; dash?: string; animated?: boolean; label?: string }> = {
  provides: { stroke: "#474747" },
  gap: { stroke: "#fbb315", dash: "4 4" },
  supports: { stroke: "#0aac23" },
  undermines: { stroke: "#dc3c3d" },
  contradicts: { stroke: "#fbb315", dash: "6 4", animated: true, label: "contradicts" },
  relies_on: { stroke: "#c9a24a", dash: "2 3" },
  cites: { stroke: "#9c9c9c" },
};

function nodeStyle(n: any): React.CSSProperties {
  const base: React.CSSProperties = {
    background: "#191919", color: "#efefef", border: "1px solid #303030", borderRadius: 8,
    fontSize: 11, padding: 8, width: 240, fontFamily: "Inter, system-ui, sans-serif",
  };
  switch (n.type) {
    case "source": return { ...base, borderColor: "#c9a24a", fontWeight: 600, width: 220 };
    case "missing": return { ...base, borderColor: "#fbb315", borderStyle: "dashed", color: "#fbb315", width: 220 };
    case "exhibit": {
      const p = n.data?.polarity;
      return { ...base, borderLeft: `4px solid ${p > 0 ? "#0aac23" : p < 0 ? "#dc3c3d" : "#474747"}`, width: 300 };
    }
    case "dimension": return { ...base, background: "#222", fontSize: 13, fontWeight: 600, width: 160, textAlign: "center" };
    case "verdict": return { ...base, background: "#c9a24a", color: "#0b0b0b", fontWeight: 800, fontSize: 16, width: 160, textAlign: "center" };
    case "argument": {
      const pros = n.data?.role === "prosecutor";
      return { ...base, borderColor: pros ? "#eb6263" : "#338ced", width: 300 };
    }
    default: return base;
  }
}

export default function EvidenceBoard({ graph }: { graph: { nodes: any[]; edges: any[] } }) {
  const { nodes, edges } = useMemo(() => {
    const rowY: Record<number, number> = {};
    const order = ["source", "missing", "exhibit", "dimension", "verdict", "argument"];
    const sorted = [...graph.nodes].sort((a, b) => order.indexOf(a.type) - order.indexOf(b.type));
    const gap = (t: string) => (t === "exhibit" || t === "argument" ? 62 : t === "dimension" ? 90 : 70);

    const nodes: Node[] = sorted.map((n) => {
      const x = COLUMN[n.type] ?? 0;
      const y = (rowY[x] ??= n.type === "dimension" ? 120 : 0);
      rowY[x] = y + gap(n.type) + (n.type === "source" && x === 0 ? 0 : 0);
      const prefix = n.type === "exhibit" ? `${n.id} · ` : n.type === "missing" ? "⚠ " : n.type === "argument" ? (n.data?.role === "prosecutor" ? "🗡️ " : "🛡️ ") : "";
      const text = `${prefix}${n.label}`;
      return {
        id: n.id, position: { x, y },
        data: { label: text.length > 120 ? text.slice(0, 117) + "…" : text },
        style: nodeStyle(n), sourcePosition: "right" as any, targetPosition: "left" as any,
      };
    });
    const seen = new Set<string>();
    const edges: Edge[] = graph.edges.flatMap((e, i) => {
      const key = `${e.source}->${e.target}:${e.type}`;
      if (seen.has(key)) return [];
      seen.add(key);
      const st = EDGE_STYLE[e.type] ?? { stroke: "#474747" };
      return [{
        id: `e${i}`, source: e.source, target: e.target, animated: st.animated, label: st.label,
        labelStyle: { fill: "#fbb315", fontSize: 10 }, labelBgStyle: { fill: "#0b0b0b" },
        style: { stroke: st.stroke, strokeDasharray: st.dash, strokeWidth: e.type === "contradicts" ? 2 : 1.25, opacity: e.type === "cites" ? 0.55 : 0.9 },
        markerEnd: e.type === "supports" || e.type === "undermines" ? { type: MarkerType.ArrowClosed, color: st.stroke } : undefined,
      }];
    });
    return { nodes, edges };
  }, [graph]);

  return (
    <div className="h-[640px] overflow-hidden rounded-xl border border-line bg-[#0f0f0f]">
      <ReactFlow nodes={nodes} edges={edges} fitView forceColorMode="dark" minZoom={0.2} nodesConnectable={false} proOptions={{ hideAttribution: true }}>
        <Background color="#2a2a2a" gap={22} />
        <Controls showInteractive={false} position="top-right" />
      </ReactFlow>
      <div className="pointer-events-none relative -mt-9 flex gap-4 px-4 text-[11px] text-muted">
        <span><span className="text-good">━</span> supports repayment</span>
        <span><span className="text-crit">━</span> undermines</span>
        <span><span className="text-warn">╍</span> contradiction / gap</span>
        <span><span className="text-brass">┄</span> judge relies on</span>
        <span><span className="text-muted">━</span> advocate cites</span>
      </div>
    </div>
  );
}
