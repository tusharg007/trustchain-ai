"""Courtroom orchestrator: evidence → debate → judgment → citation audit → confidence → policy → trace."""
from __future__ import annotations

import hashlib
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Callable

from app.agents import fallback, gemini
from app.agents.context import CaseContext
from app.confidence import engine as conf_engine
from app.evidence import conflicts as conflict_mod
from app.evidence import extractor, graph
from app.policy import rules
from app.schemas import AgentBrief, DecisionTrace, Judgment, SelfAudit

_pool = ThreadPoolExecutor(max_workers=4)


def _run(role: str, llm_fn: Callable, fb_fn: Callable, use_llm: bool, *args):
    """Try Gemini; on any failure fall back silently but *record* it in the trace."""
    if use_llm and gemini.available():
        try:
            return llm_fn(*args), None
        except Exception as exc:  # noqa: BLE001: any LLM failure must not break a decision
            result = fb_fn(*args)
            result.error = f"{type(exc).__name__}: {str(exc)[:200]}"
            return result, result.error
    return fb_fn(*args), None


def _audit_citations(ctx: CaseContext, briefs: list[AgentBrief], judgment: Judgment, audit: SelfAudit) -> None:
    valid = ctx.valid_ids
    for brief in briefs:
        for arg in brief.arguments:
            bad = [c for c in arg.cites if c not in valid]
            audit.hallucinated_citations += [f"{brief.role}:{c}" for c in bad]
            arg.cites = [c for c in arg.cites if c in valid]
            if not arg.cites:
                audit.uncited_arguments += 1
    bad = [c for c in judgment.cited_exhibits if c not in valid]
    audit.hallucinated_citations += [f"judge:{c}" for c in bad]
    judgment.cited_exhibits = [c for c in judgment.cited_exhibits if c in valid]
    if audit.hallucinated_citations:
        audit.warnings.append(f"Stripped {len(audit.hallucinated_citations)} citation(s) to non-existent evidence.")
    if audit.uncited_arguments:
        audit.warnings.append(f"{audit.uncited_arguments} argument(s) cite no evidence and carry no weight.")


def content_hash(trace: DecisionTrace) -> str:
    body = trace.model_dump(mode="json", exclude={"content_hash", "outcome", "attribution"})
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def decide(row, prior, trust_rel: dict[str, float], calibrate, use_llm: bool = True) -> DecisionTrace:
    exhibits, missing = extractor.extract(row, prior, trust_rel)
    conflicts = conflict_mod.detect(exhibits)
    _, _, _, p_trust = conf_engine.p_repay(exhibits, prior.base_logit)
    summary = extractor.applicant_summary(row)
    ctx = CaseContext(case_id=row["case_id"], summary=summary, exhibits=exhibits, missing=missing,
                      conflicts=conflicts, p_repay=p_trust)

    audit = SelfAudit(protected_fields_excluded=[f["field"] for f in extractor.excluded_fields(row)])

    # Prosecutor and Defender argue in parallel; neither sees the other's brief.
    f_pros = _pool.submit(_run, "prosecutor", gemini.prosecute, fallback.prosecute, use_llm, ctx)
    f_def = _pool.submit(_run, "defender", gemini.defend, fallback.defend, use_llm, ctx)
    (pros, e1), (defn, e2) = f_pros.result(), f_def.result()
    judgment, e3 = _run("judge", gemini.judge, fallback.judge, use_llm, ctx, pros, defn)
    for role, err in (("prosecutor", e1), ("defender", e2), ("judge", e3)):
        if err:
            audit.warnings.append(f"{role} LLM failed, offline agent stood in ({err[:80]})")
    audit.engines = {"prosecutor": pros.engine, "defender": defn.engine, "judge": judgment.engine}

    _audit_citations(ctx, [pros, defn], judgment, audit)

    c_score, m_score = conflict_mod.conflict_score(conflicts), conflict_mod.missing_score(missing)
    conf = conf_engine.report(exhibits, prior.base_logit, judgment.verdict, c_score, m_score,
                              judgment.self_confidence, calibrate)
    if conf.p_decision < 0.5:
        audit.warnings.append("Judge ruled against the weight of trusted evidence.")

    final, checks, overridden = rules.evaluate(exhibits, missing, judgment.verdict, conf.p_repay, conf.calibrated)

    trace = DecisionTrace(
        trace_id=f"TR-{uuid.uuid4().hex[:12]}", case_id=row["case_id"],
        created_at=datetime.now(timezone.utc).isoformat(), applicant_summary=summary,
        exhibits=exhibits, excluded_fields=extractor.excluded_fields(row), missing_info=missing,
        conflicts=conflicts,
        evidence_graph=graph.build(exhibits, missing, conflicts, pros, defn, judgment, final),
        prosecution=pros, defense=defn, judgment=judgment, confidence=conf, policy_checks=checks,
        verdict=judgment.verdict, final_decision=final, overridden_by=overridden,
        predicted={"p_repay": conf.p_repay, "expected_outcome": "REPAID" if conf.p_repay >= 0.5 else "DEFAULTED",
                   "confidence": conf.calibrated},
        self_audit=audit)
    trace.content_hash = content_hash(trace)
    return trace
