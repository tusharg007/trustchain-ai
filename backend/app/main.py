"""TrustChain AI HTTP API."""
from __future__ import annotations

from collections import Counter
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app import config
from app.agents import courtroom, gemini
from app.evidence import conflicts as conflict_mod
from app.evidence import extractor
from app.evidence.catalog import SOURCES
from app.learning import time_machine
from app.state import get_state


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_state()  # load data + train prior at boot, not on first request
    yield


app = FastAPI(title="TrustChain AI", version="1.0", lifespan=lifespan,
              description="Self-auditing loan decision engine: evidence, debate, doubt, policy, outcome.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


class DecideRequest(BaseModel):
    use_llm: bool = True


class BatchRequest(BaseModel):
    n: int = Field(50, ge=1, le=300)


class TimeMachineRequest(BaseModel):
    months: int = Field(6, ge=1, le=36)


def _decide(case_id: str, use_llm: bool):
    s = get_state()
    if case_id not in s.rows:
        raise HTTPException(404, f"Unknown case {case_id}")
    trace = courtroom.decide(s.rows[case_id], s.prior, s.trust.relative(), s.calibrator, use_llm=use_llm)
    s.store.save_trace(trace)
    if case_id in s.revealed:  # outcome already public: show it, but never learn twice from one case
        trace = time_machine.reveal(s, trace, months=0, learn=False)
    return trace


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/api/health")
def health():
    s = get_state()
    return {"ok": True, "llm": gemini.engine_name() if gemini.available() else None,
            "prior_model": s.prior.info(), "docket_size": len(s.rows)}


@app.get("/api/cases")
def list_cases(status: Optional[str] = None, limit: int = 300):
    s = get_state()
    latest = s.store.latest_per_case()
    out = []
    for cid, row in s.rows.items():
        t = latest.get(cid)
        st = "revealed" if cid in s.revealed else ("decided" if t else "pending")
        if status and st != status:
            continue
        out.append({"case_id": cid, "status": st, **extractor.applicant_summary(row),
                    "missing_docs": len(extractor.missing_sources(cid)),
                    "latest": None if not t else {"trace_id": t.trace_id, "decision": t.final_decision,
                                                  "confidence": t.confidence.calibrated,
                                                  "actual": t.outcome.actual if t.outcome else None}})
    return out[:limit]


@app.get("/api/cases/{case_id}")
def get_case(case_id: str):
    s = get_state()
    if case_id not in s.rows:
        raise HTTPException(404, f"Unknown case {case_id}")
    row = s.rows[case_id]
    exhibits, missing = extractor.extract(row, s.prior, s.trust.relative())
    return {"summary": extractor.applicant_summary(row), "exhibits": exhibits, "missing_info": missing,
            "conflicts": conflict_mod.detect(exhibits), "excluded_fields": extractor.excluded_fields(row),
            "traces": [{"trace_id": t.trace_id, "created_at": t.created_at, "decision": t.final_decision,
                        "confidence": t.confidence.calibrated} for t in s.store.traces_for_case(case_id)]}


@app.post("/api/cases/{case_id}/decide")
async def decide(case_id: str, req: DecideRequest = DecideRequest()):
    return await run_in_threadpool(_decide, case_id, req.use_llm)


@app.get("/api/traces/{trace_id}")
def get_trace(trace_id: str):
    t = get_state().store.get_trace(trace_id)
    if not t:
        raise HTTPException(404, "Trace not found")
    return {"trace": t, "hash_valid": courtroom.content_hash(t) == t.content_hash}


@app.post("/api/batch")
async def batch(req: BatchRequest = BatchRequest()):
    """Decide the next N pending cases with offline agents (fast, no LLM quota)."""
    s = get_state()
    latest = s.store.latest_per_case()
    pending = [cid for cid in s.rows if cid not in latest][: req.n]
    traces = [await run_in_threadpool(_decide, cid, False) for cid in pending]
    return {"decided": len(traces), "decisions": dict(Counter(t.final_decision for t in traces))}


@app.post("/api/time-machine")
def run_time_machine(req: TimeMachineRequest = TimeMachineRequest()):
    return time_machine.run(get_state(), req.months)


@app.get("/api/learning")
def learning():
    s = get_state()
    snap = s.trust.snapshot()
    return {
        "sources": [{"id": sid, "name": m["name"], "declared_reliability": m["reliability"], "trust": snap[sid],
                     "weight": round(s.trust.relative()[sid], 4)} for sid, m in SOURCES.items()],
        "epochs": s.epochs,
        "calibration": s.calibrator.curve(),
        "agent_record": s.agent_record,
        "overconfidence": time_machine.overconfidence(s),
        "prior_model": s.prior.info(),
        "llm": gemini.engine_name() if gemini.available() else None,
    }


@app.post("/api/reset")
def reset():
    get_state().reset()
    return {"ok": True}
