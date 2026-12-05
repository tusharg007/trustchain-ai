"""Builds the evidence graph: sources → exhibits → dimensions, arguments citing exhibits, verdict."""
from __future__ import annotations

from app.evidence.catalog import SOURCES
from app.schemas import AgentBrief, Conflict, Exhibit, Judgment, MissingInfo


def build(exhibits: list[Exhibit], missing: list[MissingInfo], conflicts: list[Conflict],
          prosecution: AgentBrief, defense: AgentBrief, judgment: Judgment, final_decision: str) -> dict:
    nodes: list[dict] = []
    edges: list[dict] = []

    used_sources = {e.source_id for e in exhibits} | {m.source_id for m in missing}
    for sid in used_sources:
        nodes.append({"id": f"src:{sid}", "type": "source", "label": SOURCES[sid]["name"]})

    for dim in sorted({e.dimension for e in exhibits}):
        nodes.append({"id": f"dim:{dim}", "type": "dimension", "label": dim.title()})

    for e in exhibits:
        nodes.append({"id": e.id, "type": "exhibit", "label": e.claim,
                      "data": {"polarity": e.polarity, "strength": e.strength, "weight": e.weighted_contribution}})
        edges.append({"source": f"src:{e.source_id}", "target": e.id, "type": "provides"})
        if e.polarity:
            edges.append({"source": e.id, "target": f"dim:{e.dimension}",
                          "type": "supports" if e.polarity > 0 else "undermines"})

    for m in missing:
        nodes.append({"id": m.id, "type": "missing", "label": m.what, "data": {"severity": m.severity}})
        edges.append({"source": f"src:{m.source_id}", "target": m.id, "type": "gap"})

    for c in conflicts:
        if c.kind == "cross_source" and len(c.exhibit_ids) == 2:
            edges.append({"source": c.exhibit_ids[0], "target": c.exhibit_ids[1], "type": "contradicts",
                          "data": {"conflict": c.id, "severity": c.severity}})

    for brief in (prosecution, defense):
        for i, arg in enumerate(brief.arguments, 1):
            aid = f"arg:{brief.role}:{i}"
            nodes.append({"id": aid, "type": "argument", "label": arg.text, "data": {"role": brief.role}})
            for ex_id in arg.cites:
                edges.append({"source": aid, "target": ex_id, "type": "cites"})

    nodes.append({"id": "verdict", "type": "verdict", "label": final_decision,
                  "data": {"judge_verdict": judgment.verdict}})
    for ex_id in judgment.cited_exhibits:
        edges.append({"source": "verdict", "target": ex_id, "type": "relies_on"})

    return {"nodes": nodes, "edges": edges}
