"""Detects conflicting evidence and summarises how much doubt it creates."""
from __future__ import annotations

from itertools import product

from app.evidence.catalog import INTUITION
from app.schemas import Conflict, Exhibit, MissingInfo

STRONG = 0.25           # |log-odds| for an exhibit to count in a cross-source conflict
INTUITION_MIN = 0.05    # any non-neutral counter-intuitive weight is flagged (matches polarity threshold)
MISSING_WEIGHTS = {"critical": 0.35, "moderate": 0.15, "low": 0.05}


def detect(exhibits: list[Exhibit]) -> list[Conflict]:
    conflicts: list[Conflict] = []

    by_dim: dict[str, list[Exhibit]] = {}
    for ex in exhibits:
        by_dim.setdefault(ex.dimension, []).append(ex)

    for dim, exs in by_dim.items():
        pos = [e for e in exs if e.weighted_contribution >= STRONG]
        neg = [e for e in exs if e.weighted_contribution <= -STRONG]
        pairs = [(p, n) for p, n in product(pos, neg) if p.source_id != n.source_id]
        pairs.sort(key=lambda pn: -min(abs(pn[0].weighted_contribution), abs(pn[1].weighted_contribution)))
        for p, n in pairs[:2]:
            sev = min(abs(p.weighted_contribution), abs(n.weighted_contribution))
            conflicts.append(Conflict(
                id=f"CF-{len(conflicts) + 1}", kind="cross_source", dimension=dim, exhibit_ids=[p.id, n.id],
                severity=round(sev, 4),
                description=f"{p.source_name} says “{p.claim}” but {n.source_name} says “{n.claim}” ({dim})."))

    for ex in exhibits:
        expected = INTUITION.get((ex.field, ex.raw_value))
        if expected and ex.polarity and ex.polarity != expected and abs(ex.contribution) >= INTUITION_MIN:
            conflicts.append(Conflict(
                id=f"CF-{len(conflicts) + 1}", kind="model_vs_intuition", dimension=ex.dimension,
                exhibit_ids=[ex.id], severity=round(abs(ex.contribution), 4),
                description=(f"Statistical model treats “{ex.claim}” as "
                             f"{'favourable' if ex.polarity > 0 else 'unfavourable'}, contrary to credit-officer "
                             f"intuition. Possible selection bias in historical data.")))
    return conflicts


def conflict_score(conflicts: list[Conflict]) -> float:
    total = sum(c.severity * (1.0 if c.kind == "cross_source" else 0.5) for c in conflicts)
    return round(min(1.0, total / 2.0), 4)


def missing_score(missing: list[MissingInfo]) -> float:
    return round(min(1.0, sum(MISSING_WEIGHTS[m.severity] for m in missing)), 4)
