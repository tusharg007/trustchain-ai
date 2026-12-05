"""Offline rule-based courtroom. Deterministic, instant, never fails: the demo safety net and batch engine."""
from __future__ import annotations

from app.agents.context import CaseContext
from app.schemas import AgentBrief, Argument, Judgment

ENGINE = "fallback:rules-v1"


def _brief(ctx: CaseContext, role: str) -> AgentBrief:
    sign = -1 if role == "prosecutor" else 1
    stance = "DENY" if role == "prosecutor" else "APPROVE"
    side = sorted((e for e in ctx.exhibits if e.weighted_contribution * sign > 0),
                  key=lambda e: -abs(e.weighted_contribution))[:3]
    args = [Argument(text=f"{e.claim} per the {e.source_name}, a {e.strength} signal on {e.dimension}.",
                     cites=[e.id]) for e in side]

    if role == "prosecutor":
        crit = [m for m in ctx.missing if m.severity in ("critical", "moderate")]
        if crit:
            args.append(Argument(text=f"The file is incomplete: {crit[0].what.lower()}. We cannot lend blind.",
                                 cites=[crit[0].id]))
    else:
        clean = [c for c in ctx.conflicts if c.kind == "model_vs_intuition"]
        if clean:
            args.append(Argument(text="Part of the case against the applicant rests on statistically shaky "
                                      "ground the system itself flagged.", cites=[clean[0].id]))
    if not args:
        args = [Argument(text="No strong evidence on this side; the record is largely neutral.", cites=[])]

    total = sum(abs(e.weighted_contribution) for e in side)
    summary = (f"The {'prosecution' if sign < 0 else 'defence'} rests on {len(side)} key exhibit(s) "
               f"with combined weight {total:.2f}.")
    return AgentBrief(role=role, stance=stance, arguments=args, summary=summary, engine=ENGINE)


def prosecute(ctx: CaseContext) -> AgentBrief:
    return _brief(ctx, "prosecutor")


def defend(ctx: CaseContext) -> AgentBrief:
    return _brief(ctx, "defender")


def judge(ctx: CaseContext, pros: AgentBrief, defn: AgentBrief) -> Judgment:
    p = ctx.p_repay
    verdict = "APPROVE" if p >= 0.5 else "DENY"
    winner, loser = (defn, pros) if verdict == "APPROVE" else (pros, defn)
    cited = [c for a in winner.arguments for c in a.cites if c.startswith("EX-")]
    cross = [c for c in ctx.conflicts if c.kind == "cross_source"]
    path = [
        f"Reviewed {len(ctx.exhibits)} exhibits from {len({e.source_id for e in ctx.exhibits})} sources.",
        f"Prosecution: {pros.summary}",
        f"Defence: {defn.summary}",
        (f"{len(cross)} cross-source conflict(s) noted; weighed by source trust." if cross
         else "No material cross-source conflicts."),
        (f"{len(ctx.missing)} information gap(s) reduce certainty." if ctx.missing else "File is complete."),
        f"Trust-weighted evidence puts repayment probability at {p:.0%}, so the verdict is {verdict}.",
    ]
    return Judgment(
        verdict=verdict,
        rationale=f"The weight of trusted evidence {'supports' if verdict == 'APPROVE' else 'does not support'} "
                  f"repayment (p={p:.2f}).",
        reasoning_path=path, cited_exhibits=cited,
        dismissed_arguments=[a.text for a in loser.arguments[:2]],
        missing_info_noted=[m.what for m in ctx.missing],
        self_confidence=round(max(p, 1 - p), 4), engine=ENGINE)
