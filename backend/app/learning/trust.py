"""Per-source trust as a Beta(α, β) posterior over "this source's evidence reduced our surprise".

Every source starts from the same neutral prior: the declared reliabilities in the catalog are what
we *assumed*, kept for display, while trust is what outcomes have *shown*.
"""
from __future__ import annotations

from app.evidence.catalog import SOURCES

PRIOR_MEAN = 0.6
PRIOR_N = 20.0          # pseudo-observations behind the neutral prior
MIN_REL, MAX_REL = 0.25, 1.75


class TrustStore:
    def __init__(self, params: dict[str, list[float]] | None = None):
        self.params = params or {sid: [PRIOR_MEAN * PRIOR_N, (1 - PRIOR_MEAN) * PRIOR_N] for sid in SOURCES}

    def trust(self, sid: str) -> float:
        a, b = self.params[sid]
        return a / (a + b)

    def snapshot(self) -> dict[str, float]:
        return {sid: round(self.trust(sid), 4) for sid in self.params}

    def relative(self) -> dict[str, float]:
        """Weight applied to each source's evidence: 1.0 for all at start. Only *relative* drift matters,
        so learning re-ranks sources without inflating or shrinking the overall evidence scale."""
        mean = sum(self.trust(s) for s in self.params) / len(self.params)
        return {sid: max(MIN_REL, min(MAX_REL, self.trust(sid) / mean)) for sid in self.params}

    def update(self, sid: str, helpful: bool, weight: float) -> None:
        self.params[sid][0 if helpful else 1] += weight

    def to_dict(self) -> dict:
        return self.params
