"""The Time Machine: fast-forward, reveal real repayment outcomes, run post-mortems, learn."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from app.learning.attribution import attribute
from app.schemas import DecisionTrace, Outcome
from app.state import AppState


def reveal(state: AppState, trace: DecisionTrace, months: int, learn: bool) -> DecisionTrace:
    repaid = state.outcome_of(trace.case_id)
    verdict_ok = (trace.verdict == "APPROVE") == repaid
    final = trace.final_decision
    trace.outcome = Outcome(
        actual="REPAID" if repaid else "DEFAULTED", revealed_at=datetime.now(timezone.utc).isoformat(),
        horizon_months=months, verdict_correct=verdict_ok,
        final_correct=None if final == "REFER" else (final == "APPROVE") == repaid,
        brier=round((trace.confidence.p_repay - (1.0 if repaid else 0.0)) ** 2, 4),
        referral_saved=(not verdict_ok) if final == "REFER" else None)
    trace.attribution = attribute(trace, repaid, state.trust, learn)

    if learn:
        state.calibrator.add(trace.confidence.combined, verdict_ok)
        state.agent_record[trace.attribution.winning_agent] += 1
        family = trace.judgment.engine.split(":")[0]
        state.judge_log.setdefault(family, []).append([trace.judgment.self_confidence, verdict_ok])
    state.store.save_trace(trace)
    return trace


def run(state: AppState, months: int = 6) -> dict:
    pending = state.store.unrevealed()
    if not pending:
        return {"revealed": 0, "message": "Nothing to reveal: decide some cases first."}

    trust_before = state.trust.snapshot()
    latest: dict[str, DecisionTrace] = {}
    for t in pending:
        latest[t.case_id] = t  # pending is ordered by created_at, so the last one wins

    done: list[DecisionTrace] = []
    for t in pending:
        learn = latest[t.case_id].trace_id == t.trace_id and t.case_id not in state.revealed
        done.append(reveal(state, t, months, learn))
    state.revealed |= {t.case_id for t in done}

    learned = [t for t in done if t.attribution.learned]
    auto = [t for t in learned if t.outcome.final_correct is not None]
    refers = [t for t in learned if t.final_decision == "REFER"]
    epoch = {
        "epoch": len(state.epochs) + 1,
        "at": datetime.now(timezone.utc).isoformat(),
        "horizon_months": months,
        "revealed": len(done),
        "learned_from": len(learned),
        "auto_decision_accuracy": round(sum(t.outcome.final_correct for t in auto) / len(auto), 4) if auto else None,
        "verdict_accuracy": round(sum(t.outcome.verdict_correct for t in learned) / len(learned), 4)
        if learned else None,
        "brier": round(sum(t.outcome.brier for t in learned) / len(learned), 4) if learned else None,
        "referrals": len(refers),
        "referrals_that_saved_us": sum(bool(t.outcome.referral_saved) for t in refers),
        "error_types": dict(Counter(t.attribution.error_type for t in learned)),
        "trust_before": trust_before,
        "trust_after": state.trust.snapshot(),
        "ece": state.calibrator.curve()["ece"],
    }
    state.epochs.append(epoch)
    state.save_learning()

    postmortems = sorted((t for t in learned if t.attribution.error_type != "correct"),
                         key=lambda t: -abs(t.confidence.p_repay - (t.outcome.actual == "REPAID")))[:5]
    return {**epoch, "postmortems": [
        {"trace_id": t.trace_id, "case_id": t.case_id, "decision": t.final_decision,
         "actual": t.outcome.actual, "p_repay": t.confidence.p_repay, "error_type": t.attribution.error_type,
         "summary": t.attribution.summary, "misleading_exhibits": [
             e.claim for e in t.exhibits if e.id in t.attribution.misleading_exhibits]} for t in postmortems]}


def overconfidence(state: AppState) -> dict:
    out = {}
    for family, rows in state.judge_log.items():
        if rows:
            mean_conf = sum(r[0] for r in rows) / len(rows)
            acc = sum(r[1] for r in rows) / len(rows)
            out[family] = {"n": len(rows), "mean_self_confidence": round(mean_conf, 4),
                           "accuracy": round(acc, 4), "overconfidence_index": round(mean_conf - acc, 4)}
    return out
