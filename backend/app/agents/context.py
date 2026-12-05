"""The case dossier every agent receives. Protected attributes are never in here."""
from __future__ import annotations

import json
from dataclasses import dataclass

from app.schemas import Conflict, Exhibit, MissingInfo


@dataclass
class CaseContext:
    case_id: str
    summary: dict
    exhibits: list[Exhibit]
    missing: list[MissingInfo]
    conflicts: list[Conflict]
    p_repay: float  # actuarial (trust-weighted) estimate, offered to the judge as evidence

    @property
    def valid_ids(self) -> set[str]:
        return {e.id for e in self.exhibits} | {m.id for m in self.missing} | {c.id for c in self.conflicts}

    def exhibit(self, ex_id: str) -> Exhibit | None:
        return next((e for e in self.exhibits if e.id == ex_id), None)

    def dossier(self, include_estimate: bool = False) -> str:
        def effect(e: Exhibit) -> str:
            return "neutral" if e.polarity == 0 else ("favours repayment" if e.polarity > 0 else "favours default")

        d = {
            "case": self.summary,
            "exhibits": [{"id": e.id, "source": e.source_name, "claim": e.claim, "dimension": e.dimension,
                          "effect": effect(e), "strength": e.strength,
                          "weight": e.weighted_contribution} for e in self.exhibits],
            "missing_information": [{"id": m.id, "what": m.what, "severity": m.severity} for m in self.missing],
            "conflicts": [{"id": c.id, "kind": c.kind, "description": c.description} for c in self.conflicts],
        }
        if include_estimate:
            d["actuarial_estimate"] = {"p_repay": round(self.p_repay, 3),
                                       "note": "Statistical estimate from 700 past loans; evidence, not an order."}
        return json.dumps(d, indent=1, ensure_ascii=False)
