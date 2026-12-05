"""Gemini-powered Prosecutor, Defender and Judge with structured (JSON-schema) output."""
from __future__ import annotations

from pydantic import BaseModel

from app import config
from app.agents.context import CaseContext
from app.schemas import AgentBrief, Argument, Judgment

_client = None


def available() -> bool:
    return bool(config.GEMINI_API_KEY)


def engine_name() -> str:
    return f"gemini:{config.GEMINI_MODEL}"


def _get_client():
    global _client
    if _client is None:
        from google import genai
        from google.genai import types

        _client = genai.Client(api_key=config.GEMINI_API_KEY,
                               http_options=types.HttpOptions(timeout=int(config.GEMINI_TIMEOUT * 1000)))
    return _client


# --- LLM output shapes (kept free of defaults: Gemini's schema support is stricter than Pydantic's) ---
class _Arg(BaseModel):
    text: str
    cites: list[str]


class _Brief(BaseModel):
    arguments: list[_Arg]
    summary: str


class _Judge(BaseModel):
    verdict: str
    rationale: str
    reasoning_path: list[str]
    cited_exhibits: list[str]
    dismissed_arguments: list[str]
    missing_info_noted: list[str]
    self_confidence: float


COMMON_RULES = """Rules of this court:
- Use ONLY facts present in the dossier. Never invent numbers, documents or events.
- Every argument must cite the ids it relies on (EX-.., MI-.., CF-..) in `cites`.
- Never mention or infer age, sex, marital status, nationality or religion.
- Be crisp: each argument at most 40 words. Speak like a sharp but fair advocate."""


def _call(system: str, prompt: str, schema: type[BaseModel]) -> BaseModel:
    from google.genai import types

    resp = _get_client().models.generate_content(
        model=config.GEMINI_MODEL, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                           response_schema=schema, temperature=0.4))
    if resp.parsed is not None:
        return resp.parsed
    return schema.model_validate_json(resp.text)


def _brief(ctx: CaseContext, role: str) -> AgentBrief:
    stance = "DENY" if role == "prosecutor" else "APPROVE"
    persona = ("You are the PROSECUTOR at TrustChain, a credit tribunal. Argue this loan should be DENIED: "
               "expose risk, contradictions and gaps." if role == "prosecutor" else
               "You are the DEFENDER at TrustChain, a credit tribunal. Argue this loan should be APPROVED: "
               "highlight strengths, rebut weak evidence and flag where the system itself doubts its data.")
    out: _Brief = _call(f"{persona}\n{COMMON_RULES}",
                        f"Make 2-4 arguments.\n\nCASE DOSSIER:\n{ctx.dossier()}", _Brief)
    return AgentBrief(role=role, stance=stance, summary=out.summary, engine=engine_name(),
                      arguments=[Argument(text=a.text, cites=a.cites) for a in out.arguments])


def prosecute(ctx: CaseContext) -> AgentBrief:
    return _brief(ctx, "prosecutor")


def defend(ctx: CaseContext) -> AgentBrief:
    return _brief(ctx, "defender")


def judge(ctx: CaseContext, pros: AgentBrief, defn: AgentBrief) -> Judgment:
    system = ("You are the JUDGE at TrustChain, a credit tribunal. Weigh the prosecution and defence against the "
              "dossier and rule APPROVE or DENY (referral to humans is handled later by policy, not by you).\n"
              "- reasoning_path: 3-6 ordered steps showing how you got from evidence to verdict.\n"
              "- cited_exhibits: the EX-.. ids your verdict actually rests on.\n"
              "- dismissed_arguments: short notes on arguments you rejected and why.\n"
              "- missing_info_noted: information whose absence matters.\n"
              "- self_confidence: your honest probability (0-1) that the verdict is correct. You will be audited "
              "against real repayment outcomes, so overconfidence is punished.\n" + COMMON_RULES)
    prompt = (f"CASE DOSSIER:\n{ctx.dossier(include_estimate=True)}\n\n"
              f"PROSECUTION BRIEF:\n{pros.model_dump_json(include={'arguments', 'summary'})}\n\n"
              f"DEFENCE BRIEF:\n{defn.model_dump_json(include={'arguments', 'summary'})}")
    out: _Judge = _call(system, prompt, _Judge)
    verdict = out.verdict.strip().upper()
    if verdict not in ("APPROVE", "DENY"):
        raise ValueError(f"Judge returned invalid verdict {out.verdict!r}")
    return Judgment(verdict=verdict, rationale=out.rationale, reasoning_path=out.reasoning_path,
                    cited_exhibits=out.cited_exhibits, dismissed_arguments=out.dismissed_arguments,
                    missing_info_noted=out.missing_info_noted,
                    self_confidence=max(0.0, min(1.0, out.self_confidence)), engine=engine_name())
