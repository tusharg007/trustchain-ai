"""Turns an applicant record into numbered exhibits with full provenance, plus missing-info items."""
from __future__ import annotations

import hashlib
import json
import zlib
from datetime import datetime, timezone

import pandas as pd

from app.data.loader import PROTECTED_FIELDS
from app.evidence.catalog import FIELDS, SOURCES, VISIBILITY_GAPS, describe, fmt_value
from app.model.prior import PriorModel
from app.schemas import Exhibit, MissingInfo, Provenance

MISSING_DOC_RATE = 0.15  # chance an optional document was never submitted (deterministic per case)


def record_hash(row: pd.Series) -> str:
    payload = json.dumps({k: str(v) for k, v in row.items() if k != "class"}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def missing_sources(case_id: str) -> list[str]:
    out = []
    for sid, meta in SOURCES.items():
        if meta["can_be_missing"] and (zlib.crc32(f"{case_id}:{sid}".encode()) % 1000) / 1000 < MISSING_DOC_RATE:
            out.append(sid)
    return out


def _strength(c: float) -> str:
    a = abs(c)
    return "strong" if a >= 0.4 else "moderate" if a >= 0.15 else "weak"


def extract(row: pd.Series, prior: PriorModel, trust_rel: dict[str, float]) -> tuple[list[Exhibit], list[MissingInfo]]:
    case_id = row["case_id"]
    sha = record_hash(row)
    now = datetime.now(timezone.utc).isoformat()
    absent = set(missing_sources(case_id))
    contrib = prior.contributions(row)

    exhibits: list[Exhibit] = []
    missing: list[MissingInfo] = []

    for sid in absent:
        meta = SOURCES[sid]
        fields = [FIELDS[f][0].lower() for f, (_, s, _) in FIELDS.items() if s == sid]
        missing.append(MissingInfo(
            id=f"MI-{len(missing) + 1}", what=f"{meta['name']} not submitted", source_id=sid,
            severity="critical" if meta["critical"] else "moderate",
            impact=f"Cannot assess: {', '.join(fields)}", remedy=meta["remedy"]))

    for field, (label, sid, dim) in FIELDS.items():
        if sid in absent:
            continue
        raw = fmt_value(field, row[field])
        c = contrib[field]
        w = trust_rel.get(sid, 1.0)
        exhibits.append(Exhibit(
            id=f"EX-{len(exhibits) + 1:02d}", source_id=sid, source_name=SOURCES[sid]["name"], field=field,
            label=label, raw_value=raw, claim=describe(field, row[field]), dimension=dim,
            contribution=round(c, 4), trust_weight=round(w, 4), weighted_contribution=round(c * w, 4),
            polarity=0 if abs(c) < 0.05 else (1 if c > 0 else -1), strength=_strength(c),
            provenance=Provenance(document=SOURCES[sid]["name"], source_id=sid, field=field, raw_value=raw,
                                  record_sha256=sha, extracted_at=now)))
        gap = VISIBILITY_GAPS.get((field, raw))
        if gap:
            missing.append(MissingInfo(id=f"MI-{len(missing) + 1}", what=gap[0], source_id=sid, severity=gap[1],
                                       impact=f"{label} reported but uninformative",
                                       remedy=SOURCES[sid]["remedy"]))
    return exhibits, missing


def excluded_fields(row: pd.Series) -> list[dict]:
    """Protected attributes are recorded as *excluded*; their values never enter the trace."""
    return [{"field": f, "reason": reason, "policy": "POL-04"} for f, reason in PROTECTED_FIELDS.items()
            if f in row.index]


def applicant_summary(row: pd.Series) -> dict:
    return {
        "case_id": row["case_id"],
        "purpose": str(row["purpose"]),
        "credit_amount": float(row["credit_amount"]),
        "duration_months": int(row["duration"]),
        "currency": "DM",
    }
