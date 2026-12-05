# TrustChain AI — Self-Auditing Loan Decision Engine

> SNH'26 · Track 1 (AI) · Problem **SNH-AI-05**
> "Don't just say APPROVE. Show the evidence, the argument, the doubt, the rules, and then own the outcome."

## 1. The pitch (30 seconds)

Every loan application goes on **trial**. Each document becomes a numbered **exhibit** with its source recorded.
A **Prosecutor** agent argues for denial and a **Defender** agent argues for approval. A **Judge** agent weighs both and
must cite exhibits for every claim. A deterministic **Confidence Engine** prices the doubt, and a **Policy Clerk** enforces hard rules.
Everything is written to a machine-readable **Decision Trace**.

Then we pull the **Time Machine** lever: six months pass and the *real* repayment outcome is revealed (UCI German
Credit ground truth). TrustChain does a **post-mortem**: which exhibits misled it, which agent was right, whether the
Judge was over-confident. It then updates its trust in each evidence source, so **the next decision is different**.

## 2. How the six deliverables map to components

| Deliverable (problem statement) | Component | Where |
|---|---|---|
| Decision engine | Courtroom orchestrator (Prosecutor → Defender → Judge → Policy Clerk) | `backend/app/agents/courtroom.py` |
| Evidence graph | Sources → Exhibits → Dimensions → Arguments → Verdict | `backend/app/evidence/graph.py` |
| Confidence mechanism | Trust-weighted logit, conflict & missing-info penalties, outcome-calibrated | `backend/app/confidence/` |
| Audit trail | Pydantic `DecisionTrace`, content-hashed, stored in SQLite | `backend/app/audit/` |
| Outcome feedback | Time Machine reveals ground truth → Brier, calibration curve | `backend/app/learning/time_machine.py` |
| Error attribution | Blames sources / reasoning / policy / missing info; Beta trust update | `backend/app/learning/attribution.py` |

Challenge bullets → features:
- **Evidence used**: every exhibit has an id; the Judge must cite ids, and uncited claims are stripped.
- **Source provenance**: each exhibit records source document, field, raw value, extraction method and SHA-256 of the raw record.
- **Conflicting evidence**: opposing strong exhibits within the same credit dimension (capacity, character, collateral), plus *model-vs-domain-intuition* conflicts.
- **Confidence**: engine confidence vs. the LLM's self-reported confidence, both stored.
- **Missing information**: unsubmitted documents and "no visibility" values (e.g. *no checking account*, *no known savings*).
- **Machine-readable trace**: `GET /api/traces/{id}` returns JSON with a fixed schema.
- **Predicted vs. actual**: `predicted.p_repay` is compared with the revealed outcome, giving Brier score and correctness.
- **Update confidence for the future**: source trust (Beta posteriors) and the calibration map shift after each reveal.

## 3. Data

**UCI Statlog German Credit** (`credit-g` on OpenML, 1000 applicants, label `good`/`bad`).

- 700 rows form the **history**, used to train the prior model (logistic regression).
- 300 rows form the **docket**: live applicants whose outcome is hidden until the Time Machine runs.
- **Fairness guard:** `personal_status` (encodes sex), `age` and `foreign_worker` are excluded from the evidence,
  and the trace lists them under `excluded_fields` with the reason.

### Evidence sources (provenance)

| Source | Fields | Prior reliability |
|---|---|---|
| Credit Bureau Report | credit_history, existing_credits, other_payment_plans | 0.90 |
| Bank Statement | checking_status, savings_status | 0.85 |
| Employment Verification | employment, job | 0.75 |
| Asset & Collateral Registry | property_magnitude, housing, other_parties | 0.70 |
| Loan Application Form (self-declared) | purpose, credit_amount, duration, installment_commitment, num_dependents | 0.60 |
| KYC Record | residence_since, own_telephone | 0.60 |

To simulate real-world gaps, some cases deterministically lack a document (seeded per case). A missing document
becomes missing information instead of an exhibit.

## 4. Decision pipeline

```
applicant row
  └─► Evidence Extractor ─► Exhibits (with provenance + log-odds contribution)
        └─► Conflict Detector ─► conflicts[]      └─► Missing-Info Detector ─► missing[]
              └─► Evidence Graph
                    └─► Prosecutor (Gemini | fallback) ─► arguments citing exhibits
                    └─► Defender   (Gemini | fallback) ─► arguments citing exhibits
                          └─► Judge (Gemini | fallback) ─► verdict, reasoning path, self-confidence
                                └─► Citation Auditor (strip hallucinated exhibit ids)
                                      └─► Confidence Engine ─► p_repay, confidence
                                            └─► Policy Clerk ─► final decision (APPROVE | DENY | REFER)
                                                  └─► DecisionTrace (hashed) ─► SQLite
```

**Decisions:** `APPROVE`, `DENY`, or `REFER` (send to a human). The system may abstain when it is unsure.

### Confidence engine
1. `logit_trust = intercept + Σ trust(source) × contribution(exhibit)`, so learned trust changes future decisions.
2. `p_repay = σ(logit_trust)`.
3. The decision's base probability is `p_repay` for APPROVE and `1 − p_repay` for DENY.
4. Penalties shrink confidence toward 0.5 (a coin flip), never below it:
   `0.5 + (p − 0.5) × (1 − 0.35·conflict) × (1 − 0.30·missing) × (0.85 + 0.15·max(0, margin))`.
   In testing, auto-decision accuracy rose from 80% to 84%, and referrals that prevented a wrong verdict doubled.
5. Calibration uses histogram binning learned from revealed outcomes (identity until there is enough data).

### Policy rules (hard constraints)
| ID | Rule | Effect |
|---|---|---|
| POL-01 | installment_commitment = 4 and duration > 36 months | cannot auto-APPROVE, so REFER |
| POL-02 | credit_amount > 10 000 without collateral or guarantor | DENY or REFER |
| POL-03 | unemployed, amount > 2 000, no guarantor | DENY |
| POL-04 | Protected attributes excluded | always logged |
| POL-05 | Confidence < 0.60 | REFER |
| POL-06 | ≥ 2 critical documents missing | REFER |

## 5. Learning loop (Time Machine)

`POST /api/time-machine {"months": 6}` does the following:
1. Reveals ground truth for every decided, unresolved case.
2. Scores each prediction: correct or not, and Brier `(p_repay − y)²`.
3. Attributes errors as one of four types:
   - **evidence_misled**: high-trust exhibits pointed the wrong way.
   - **reasoning_error**: the evidence pointed the right way but the Judge went against it.
   - **policy_forced**: a policy rule overrode a correct verdict.
   - **missing_info**: a decision was made despite gaps that would have mattered.
4. Updates source trust with a **proper scoring rule**. Each exhibit's credit is its *log-loss gain*,
   `loss(without exhibit) − loss(with exhibit)` on the real outcome: `α += gain` if positive, else `β += |gain|`.
   (Simple sign-matching is a base-rate trap: with 70% repayers, genuine warning signs are "usually wrong".)
   All sources start from the same neutral Beta(12, 8) prior, and declared reliabilities are shown only as
   assumptions to compare against.
5. Updates agent track records (Prosecutor vs. Defender win rate) and the **LLM overconfidence index**
   (mean self-confidence minus mean accuracy).
6. Refits calibration bins and returns the before→after deltas for the UI animation.

## 6. API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/cases` | Docket list (status filter) |
| GET | `/api/cases/{id}` | Case details + exhibits preview |
| POST | `/api/cases/{id}/decide` | Run the courtroom, returns DecisionTrace |
| GET | `/api/traces/{trace_id}` | Machine-readable trace (+ hash verify) |
| POST | `/api/batch` | Decide N docket cases (fallback agents, fast) |
| POST | `/api/time-machine` | Reveal outcomes, attribute, learn |
| GET | `/api/learning` | Trust weights history, calibration curve, Brier, overconfidence |
| POST | `/api/reset` | Reset demo state |

## 7. Frontend: "Courtroom Noir" (React + Vite + Tailwind)

- **Docket:** cards of pending applicants, styled as case files.
- **Courtroom:** exhibits panel; live debate transcript (Prosecutor in crimson, Defender in cobalt); the Judge's
  verdict card with a gavel animation; confidence gauge; policy stamps.
- **Evidence Board:** React Flow graph in a red-string conspiracy-board style.
- **Trace viewer:** collapsible JSON with a copy button and a hash badge.
- **Time Machine:** a dial animation, then a post-mortem showing which exhibits lied.
- **Learning Lab:** source trust bars moving between runs, a reliability diagram, a Brier trend, and the overconfidence index.

## 8. Judging criteria → what we show

| Criterion (weight) | Evidence in demo |
|---|---|
| Technical Implementation (25%) | Grounded log-odds evidence, Beta trust, calibration, schema-validated traces, citation auditor |
| Innovation (20%) | Adversarial courtroom, overconfidence index, model-vs-intuition conflict detection |
| Problem Solving & Impact (20%) | Fair, explainable credit for thin-file borrowers; REFER instead of a blind DENY |
| UX (15%) | Courtroom noir narrative, evidence board, animated learning |
| Scalability (10%) | Stateless API, pluggable LLM, offline fallback, batch mode, SQLite → Postgres swap |
| Presentation (10%) | Scripted 3-minute demo (§9) |

## 9. Demo script (3 min)
1. Docket: open an applicant with a conflict (bank says broke, bureau says spotless).
2. Courtroom: watch the debate, see the Judge cite exhibits, the policy clerk stamp, and the confidence engine price the doubt.
3. Open the JSON trace and show the hash.
4. Batch-decide 60 cases, then pull the Time Machine lever.
5. Post-mortem: "Self-declared Application Form misled us in 9 cases, trust 0.60 → 0.48."
6. Re-run the first case: the confidence changed and here is why. The system learned.

## 10. Third-party disclosure
UCI German Credit dataset (CC BY 4.0), Google Gemini API, FastAPI, scikit-learn, pandas, React, React Flow, Recharts, Tailwind.
