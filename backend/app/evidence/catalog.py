"""Static knowledge: which document each field comes from, what it means, and domain intuition."""
from __future__ import annotations

SOURCES: dict[str, dict] = {
    "bureau": {"name": "Credit Bureau Report", "reliability": 0.90, "critical": True, "can_be_missing": False,
               "remedy": "Pull a fresh bureau report"},
    "bank": {"name": "Bank Statement", "reliability": 0.85, "critical": True, "can_be_missing": True,
             "remedy": "Request last 6 months of bank statements"},
    "employment": {"name": "Employment Verification", "reliability": 0.75, "critical": True, "can_be_missing": True,
                   "remedy": "Request employer letter / salary slips"},
    "assets": {"name": "Asset & Collateral Registry", "reliability": 0.70, "critical": False, "can_be_missing": True,
               "remedy": "Request property / collateral documents"},
    "application": {"name": "Loan Application Form (self-declared)", "reliability": 0.60, "critical": False,
                    "can_be_missing": False, "remedy": "Re-interview applicant"},
    "kyc": {"name": "KYC Record", "reliability": 0.60, "critical": False, "can_be_missing": True,
            "remedy": "Complete KYC verification"},
}

# field -> (human label, source id, credit dimension)
FIELDS: dict[str, tuple[str, str, str]] = {
    "credit_history": ("Repayment history", "bureau", "character"),
    "existing_credits": ("Existing credits", "bureau", "character"),
    "other_payment_plans": ("Other installment plans", "bureau", "character"),
    "checking_status": ("Checking account", "bank", "capacity"),
    "savings_status": ("Savings", "bank", "capacity"),
    "employment": ("Employment tenure", "employment", "stability"),
    "job": ("Occupation", "employment", "capacity"),
    "property_magnitude": ("Property", "assets", "collateral"),
    "housing": ("Housing", "assets", "collateral"),
    "other_parties": ("Co-applicant / guarantor", "assets", "collateral"),
    "purpose": ("Loan purpose", "application", "character"),
    "credit_amount": ("Requested amount", "application", "capacity"),
    "duration": ("Loan duration", "application", "capacity"),
    "installment_commitment": ("Installment burden", "application", "capacity"),
    "num_dependents": ("Dependents", "application", "capacity"),
    "residence_since": ("Residence tenure", "kyc", "stability"),
    "own_telephone": ("Registered telephone", "kyc", "stability"),
}

CATEGORICAL = [f for f in FIELDS if f not in {
    "existing_credits", "credit_amount", "duration", "installment_commitment", "num_dependents", "residence_since"}]
NUMERIC = [f for f in FIELDS if f not in CATEGORICAL]

_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "checking_status": {"<0": "Checking account is overdrawn (balance < 0 DM)",
                        "0<=X<200": "Checking balance is low (0–200 DM)",
                        ">=200": "Checking balance is healthy (≥ 200 DM)",
                        "no checking": "No checking account on record"},
    "savings_status": {"<100": "Savings below 100 DM", "100<=X<500": "Savings of 100–500 DM",
                       "500<=X<1000": "Savings of 500–1000 DM", ">=1000": "Savings of 1000 DM or more",
                       "no known savings": "No known savings"},
    "credit_history": {"no credits/all paid": "No credits taken, or all credits paid back duly",
                       "all paid": "All credits at this bank paid back duly",
                       "existing paid": "Existing credits paid back duly till now",
                       "delayed previously": "History of delayed payments",
                       "critical/other existing credit": "Critical account / credits running at other banks"},
    "other_payment_plans": {"bank": "Has other installment plans with banks",
                            "stores": "Has installment plans with stores", "none": "No other installment plans"},
    "employment": {"unemployed": "Currently unemployed", "<1": "Employed for less than 1 year",
                   "1<=X<4": "Employed for 1–4 years", "4<=X<7": "Employed for 4–7 years",
                   ">=7": "Employed for 7+ years"},
    "job": {"unemp/unskilled non res": "Unemployed / unskilled non-resident",
            "unskilled resident": "Unskilled resident worker", "skilled": "Skilled employee / official",
            "high qualif/self emp/mgmt": "Highly qualified, self-employed or management"},
    "property_magnitude": {"real estate": "Owns real estate",
                           "life insurance": "Holds building-society savings or life insurance",
                           "car": "Owns a car or other property", "no known property": "No known property"},
    "housing": {"rent": "Rents their home", "own": "Owns their home", "for free": "Lives rent-free"},
    "other_parties": {"none": "No co-applicant or guarantor", "co applicant": "Has a co-applicant",
                      "guarantor": "Has a guarantor"},
    "own_telephone": {"yes": "Registered telephone on file", "none": "No registered telephone"},
}

# Domain intuition: the polarity a seasoned credit officer would *expect*. When the statistical
# model disagrees, that's flagged as a model-vs-intuition conflict (a self-audit signal).
INTUITION: dict[tuple[str, str], int] = {
    ("checking_status", "<0"): -1, ("checking_status", ">=200"): 1,
    ("savings_status", "<100"): -1, ("savings_status", ">=1000"): 1, ("savings_status", "500<=X<1000"): 1,
    ("credit_history", "critical/other existing credit"): -1, ("credit_history", "delayed previously"): -1,
    ("credit_history", "existing paid"): 1, ("credit_history", "all paid"): 1,
    ("credit_history", "no credits/all paid"): 1,
    ("employment", "unemployed"): -1, ("employment", ">=7"): 1,
    ("property_magnitude", "real estate"): 1, ("property_magnitude", "no known property"): -1,
    ("other_parties", "guarantor"): 1,
}

# Values that are not negative per se, but mean we simply cannot see something.
VISIBILITY_GAPS: dict[tuple[str, str], tuple[str, str]] = {
    ("checking_status", "no checking"): ("No checking account: liquidity cannot be verified", "moderate"),
    ("savings_status", "no known savings"): ("Savings unknown: buffer against shocks unverified", "low"),
    ("property_magnitude", "no known property"): ("No known property: collateral cannot be assessed", "low"),
}


def fmt_value(field: str, value) -> str:
    if field in NUMERIC:
        v = float(value)
        return f"{v:,.0f}" if v.is_integer() or field == "credit_amount" else f"{v:g}"
    return str(value)


def describe(field: str, value) -> str:
    raw = fmt_value(field, value)
    if field in _DESCRIPTIONS:
        return _DESCRIPTIONS[field].get(raw, f"{FIELDS[field][0]}: {raw}")
    return {
        "credit_amount": f"Requested amount: {raw} DM",
        "duration": f"Loan duration: {raw} months",
        "installment_commitment": f"Installment takes {raw}/4 of disposable income",
        "num_dependents": f"Supports {raw} dependent(s)",
        "existing_credits": f"{raw} existing credit(s) at this bank",
        "residence_since": f"At current residence for {raw} (scale 1–4)",
        "purpose": f"Loan purpose: {raw}",
    }.get(field, f"{FIELDS[field][0]}: {raw}")
