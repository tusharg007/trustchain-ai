"""The machine-readable Decision Trace and everything inside it.

Schema version is embedded in every trace so downstream auditors can parse old traces safely.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Decision = Literal["APPROVE", "DENY", "REFER"]
Verdict = Literal["APPROVE", "DENY"]
Dimension = Literal["capacity", "character", "collateral", "stability"]


class Provenance(BaseModel):
    document: str
    source_id: str
    field: str
    raw_value: str
    extraction_method: str = "structured-field-v1"
    record_sha256: str = Field(description="SHA-256 of the applicant's raw record this exhibit came from")
    extracted_at: str


class Exhibit(BaseModel):
    id: str
    source_id: str
    source_name: str
    field: str
    label: str
    raw_value: str
    claim: str
    dimension: Dimension
    contribution: float = Field(description="Log-odds of repayment vs. an average applicant (actuarial prior model)")
    trust_weight: float = Field(description="Relative trust in the source at decision time (1.0 = prior)")
    weighted_contribution: float
    polarity: Literal[-1, 0, 1] = Field(description="+1 supports repayment, -1 supports default")
    strength: Literal["weak", "moderate", "strong"]
    provenance: Provenance


class MissingInfo(BaseModel):
    id: str
    what: str
    source_id: str
    severity: Literal["critical", "moderate", "low"]
    impact: str
    remedy: str


class Conflict(BaseModel):
    id: str
    kind: Literal["cross_source", "model_vs_intuition"]
    dimension: Optional[str] = None
    exhibit_ids: list[str]
    severity: float
    description: str


class Argument(BaseModel):
    text: str
    cites: list[str] = []


class AgentBrief(BaseModel):
    role: Literal["prosecutor", "defender"]
    stance: Verdict
    arguments: list[Argument]
    summary: str
    engine: str
    error: Optional[str] = None


class Judgment(BaseModel):
    verdict: Verdict
    rationale: str
    reasoning_path: list[str]
    cited_exhibits: list[str]
    dismissed_arguments: list[str] = []
    missing_info_noted: list[str] = []
    self_confidence: float = Field(ge=0, le=1, description="Confidence the judge *claims*; audited against reality")
    engine: str
    error: Optional[str] = None


class ConfidenceReport(BaseModel):
    base_logit: float
    logit_model: float
    logit_trust: float
    p_repay_model: float
    p_repay: float = Field(description="Trust-weighted probability of repayment; this is the prediction")
    p_decision: float = Field(description="Probability the judge's verdict is right, before penalties")
    conflict_score: float
    missing_score: float
    debate_margin: float
    combined: float
    calibrated: float
    llm_self_confidence: float
    overconfidence_gap: float


class PolicyCheck(BaseModel):
    id: str
    name: str
    passed: bool
    effect: Optional[str] = None
    detail: str


class SelfAudit(BaseModel):
    hallucinated_citations: list[str] = []
    uncited_arguments: int = 0
    schema_valid: bool = True
    protected_fields_excluded: list[str] = []
    engines: dict[str, str] = {}
    warnings: list[str] = []


class Outcome(BaseModel):
    actual: Literal["REPAID", "DEFAULTED"]
    revealed_at: str
    horizon_months: int
    verdict_correct: bool
    final_correct: Optional[bool] = Field(None, description="None when the case was referred to a human")
    brier: float
    referral_saved: Optional[bool] = Field(None, description="For REFER: would the auto-verdict have been wrong?")


class Attribution(BaseModel):
    error_type: Literal["correct", "evidence_misled", "reasoning_error", "policy_forced", "missing_info"]
    summary: str
    source_blame: dict[str, float]
    source_credit: dict[str, float]
    misleading_exhibits: list[str]
    trust_deltas: dict[str, float]
    winning_agent: Literal["prosecutor", "defender"]
    learned: bool


class DecisionTrace(BaseModel):
    schema_version: str = "trustchain.trace/1.0"
    trace_id: str
    case_id: str
    created_at: str
    applicant_summary: dict
    exhibits: list[Exhibit]
    excluded_fields: list[dict]
    missing_info: list[MissingInfo]
    conflicts: list[Conflict]
    evidence_graph: dict
    prosecution: AgentBrief
    defense: AgentBrief
    judgment: Judgment
    confidence: ConfidenceReport
    policy_checks: list[PolicyCheck]
    verdict: Verdict
    final_decision: Decision
    overridden_by: list[str]
    predicted: dict
    self_audit: SelfAudit
    content_hash: str = ""
    outcome: Optional[Outcome] = None
    attribution: Optional[Attribution] = None
