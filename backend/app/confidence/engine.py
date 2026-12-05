"""Confidence Engine: prices the doubt in a decision. LLMs argue; this module does the maths."""
from __future__ import annotations

from app.model.prior import sigmoid
from app.schemas import ConfidenceReport, Exhibit


def p_repay(exhibits: list[Exhibit], base_logit: float) -> tuple[float, float, float, float]:
    """Returns (logit_model, logit_trust, p_model, p_trust). Missing documents contribute 0."""
    logit_model = base_logit + sum(e.contribution for e in exhibits)
    logit_trust = base_logit + sum(e.weighted_contribution for e in exhibits)
    return logit_model, logit_trust, sigmoid(logit_model), sigmoid(logit_trust)


def debate_margin(exhibits: list[Exhibit], verdict: str) -> float:
    """How one-sided the evidence is *in favour of the verdict*, in [-1, 1].

    +1: every piece of weighted evidence backs the verdict. 0: dead heat. Negative: the judge
    went against the weight of evidence.
    """
    pos = sum(e.weighted_contribution for e in exhibits if e.weighted_contribution > 0)
    neg = -sum(e.weighted_contribution for e in exhibits if e.weighted_contribution < 0)
    if pos + neg == 0:
        return 0.0
    margin = (pos - neg) / (pos + neg)
    return margin if verdict == "APPROVE" else -margin


def combine_confidence(p_decision: float, conflict_score: float, missing_score: float,
                       debate_margin: float) -> float:
    """Turn the raw probability that the verdict is right into an honest confidence in [0, 1].

    Inputs (all already computed for you):
      p_decision     P(verdict is correct) from the trust-weighted model, in [0, 1].
                     For DENY this is 1 - p_repay, so it can be < 0.5 if the judge defied the evidence.
      conflict_score 0 = sources agree, 1 = severe cross-source contradictions.
      missing_score  0 = full file, 1 = several critical documents absent.
      debate_margin  -1..1, how lopsided the evidence is in favour of the verdict.

    The result feeds POL-05 (confidence < 0.60 means REFER to a human) and is later calibrated
    against real outcomes, so penalties that are too harsh push everything to REFER, and penalties
    that are too soft let over-confident mistakes through.
    """
    # Doubt shrinks confidence towards a coin-flip (0.5), never below it: penalties mean "less sure",
    # not "probably wrong". A verdict that defies the evidence (p_decision < 0.5) stays below 0.5.
    conflict_factor = 1.0 - 0.35 * conflict_score          # contradictions cost up to 35% of certainty
    missing_factor = 1.0 - 0.30 * missing_score            # gaps cost up to 30%
    debate_factor = 0.85 + 0.15 * max(0.0, debate_margin)  # a dead-heat debate costs 15%
    return 0.5 + (p_decision - 0.5) * conflict_factor * missing_factor * debate_factor


def report(exhibits: list[Exhibit], base_logit: float, verdict: str, conflict: float, missing: float,
           llm_self_confidence: float, calibrate) -> ConfidenceReport:
    lm, lt, pm, pt = p_repay(exhibits, base_logit)
    p_dec = pt if verdict == "APPROVE" else 1 - pt
    margin = debate_margin(exhibits, verdict)
    combined = max(0.0, min(1.0, combine_confidence(p_dec, conflict, missing, margin)))
    calibrated = calibrate(combined)
    return ConfidenceReport(
        base_logit=round(base_logit, 4), logit_model=round(lm, 4), logit_trust=round(lt, 4),
        p_repay_model=round(pm, 4), p_repay=round(pt, 4), p_decision=round(p_dec, 4),
        conflict_score=conflict, missing_score=missing, debate_margin=round(margin, 4),
        combined=round(combined, 4), calibrated=round(calibrated, 4),
        llm_self_confidence=round(llm_self_confidence, 4),
        overconfidence_gap=round(llm_self_confidence - calibrated, 4))
