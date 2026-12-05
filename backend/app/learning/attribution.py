"""Post-mortem: who or what is to blame (or to credit) once the real outcome is known."""
from __future__ import annotations

import math

from app.evidence.catalog import SOURCES
from app.learning.trust import TrustStore
from app.schemas import Attribution, DecisionTrace


def _log_loss(logit: float, repaid: bool) -> float:
    p = 1.0 / (1.0 + math.exp(-logit))
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if repaid else 1 - p)


def attribute(trace: DecisionTrace, repaid: bool, trust: TrustStore, learn: bool) -> Attribution:
    """Credit/blame each source by how much its evidence reduced log-loss on the real outcome.

    Naive "did the exhibit's sign match the outcome" is a base-rate trap: with 70% repayers, a genuinely
    useful warning sign is usually "wrong". Log-loss rewards moving the forecast towards the truth in
    proportion to how surprising that truth was.
    """
    logit = trace.confidence.logit_trust
    loss = _log_loss(logit, repaid)

    blame: dict[str, float] = {}
    credit: dict[str, float] = {}
    misleading: list[str] = []
    before = trust.snapshot()
    for e in trace.exhibits:
        if e.polarity == 0:
            continue
        gain = _log_loss(logit - e.weighted_contribution, repaid) - loss  # >0: this exhibit helped
        helpful = gain > 0
        bucket = credit if helpful else blame
        bucket[e.source_id] = round(bucket.get(e.source_id, 0) + abs(gain), 4)
        if not helpful and e.strength != "weak":
            misleading.append(e.id)
        if learn:
            trust.update(e.source_id, helpful, abs(gain))
    after = trust.snapshot()

    verdict_ok = (trace.verdict == "APPROVE") == repaid
    evidence_ok = (trace.confidence.p_repay >= 0.5) == repaid
    final = trace.final_decision
    final_ok = None if final == "REFER" else (final == "APPROVE") == repaid

    if final_ok or (final == "REFER" and not verdict_ok):
        kind, why = "correct", ("Decision matched the outcome." if final_ok else
                                "Referral was right: the automatic verdict would have been wrong.")
    elif trace.overridden_by and verdict_ok:
        kind, why = "policy_forced", f"The judge was right, but policy {', '.join(trace.overridden_by)} overrode it."
    elif evidence_ok and not verdict_ok:
        kind, why = "reasoning_error", "Trusted evidence pointed the right way; the judge reasoned against it."
    elif any(m.severity == "critical" for m in trace.missing_info):
        kind, why = "missing_info", "Decided despite missing critical documents that might have changed the call."
    else:
        top = max(blame, key=blame.get) if blame else None
        kind = "evidence_misled"
        why = (f"Evidence misled the court, chiefly the {SOURCES[top]['name']}." if top
               else "Evidence misled the court.")
    if final == "REFER" and verdict_ok:
        why = "Referred to a human; the automatic verdict would have been right (a cautious miss)."

    return Attribution(
        error_type=kind, summary=why, source_blame=blame, source_credit=credit, misleading_exhibits=misleading,
        trust_deltas={sid: round(after[sid] - before[sid], 4) for sid in after if after[sid] != before[sid]},
        winning_agent="defender" if repaid else "prosecutor", learned=learn)
