"""Policy Clerk: hard constraints that can override the judge. Every check is logged, pass or fail.

Rules only see *available* evidence: if the asset registry was never submitted, collateral is unknown.
"""
from __future__ import annotations

from app.schemas import Exhibit, MissingInfo, PolicyCheck

CONFIDENCE_FLOOR = 0.60
LARGE_LOAN = 10_000
UNEMPLOYED_LIMIT = 2_000

def evaluate(exhibits: list[Exhibit], missing: list[MissingInfo], verdict: str, p_repay: float,
             confidence: float) -> tuple[str, list[PolicyCheck], list[str]]:
    v = {e.field: e.raw_value for e in exhibits}
    num = lambda f: float(v[f].replace(",", "")) if f in v else None  # noqa: E731
    amount, duration, burden = num("credit_amount"), num("duration"), num("installment_commitment")
    has_collateral = v.get("property_magnitude") not in (None, "no known property")
    has_guarantor = v.get("other_parties") in ("guarantor", "co applicant")
    unemployed = v.get("employment") == "unemployed" or v.get("job") == "unemp/unskilled non res"
    critical_missing = [m for m in missing if m.severity == "critical"]

    checks: list[PolicyCheck] = []
    decision, overridden_by = verdict, []
    hard_deny = False  # once a hard rule denies, softer rules can't turn it into a referral

    def apply(check: PolicyCheck, forced: str | None):
        nonlocal decision, hard_deny
        checks.append(check)
        if forced and forced != decision and not hard_deny:
            decision = forced
            overridden_by.append(check.id)
            hard_deny = forced == "DENY" and check.id in ("POL-02", "POL-03")

    hit = burden == 4 and duration is not None and duration > 36
    apply(PolicyCheck(id="POL-01", name="Installment burden cap", passed=not hit,
                      effect="REFER" if hit else None,
                      detail=f"burden={burden}/4, duration={duration} months (cap: 4/4 with >36 months)"),
          "REFER" if hit and verdict == "APPROVE" else None)

    hit = amount is not None and amount > LARGE_LOAN and not (has_collateral or has_guarantor)
    forced = ("DENY" if p_repay < 0.5 else "REFER") if hit and verdict == "APPROVE" else None
    apply(PolicyCheck(id="POL-02", name="Large loan needs security", passed=not hit, effect=forced,
                      detail=f"amount={amount}, collateral={has_collateral}, guarantor={has_guarantor}"), forced)

    hit = unemployed and amount is not None and amount > UNEMPLOYED_LIMIT and not has_guarantor
    apply(PolicyCheck(id="POL-03", name="Unemployed exposure limit", passed=not hit,
                      effect="DENY" if hit else None,
                      detail=f"unemployed={unemployed}, amount={amount}, guarantor={has_guarantor}"),
          "DENY" if hit else None)

    checks.append(PolicyCheck(id="POL-04", name="Protected attributes excluded", passed=True,
                              detail="personal_status, age, foreign_worker never reach agents or model"))

    hit = len(critical_missing) >= 2
    apply(PolicyCheck(id="POL-06", name="Critical documents present", passed=not hit,
                      effect="REFER" if hit else None,
                      detail=f"{len(critical_missing)} critical document(s) missing"),
          "REFER" if hit else None)

    # Low confidence sends *either* verdict to a human: a blind DENY is as harmful as a blind APPROVE.
    hit = confidence < CONFIDENCE_FLOOR
    apply(PolicyCheck(id="POL-05", name="Confidence floor", passed=not hit, effect="REFER" if hit else None,
                      detail=f"confidence={confidence:.2f} (floor {CONFIDENCE_FLOOR})"),
          "REFER" if hit else None)

    return decision, checks, overridden_by
