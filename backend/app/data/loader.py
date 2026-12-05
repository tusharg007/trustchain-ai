"""Loads UCI Statlog German Credit (OpenML `credit-g`) and splits it into history vs. live docket."""
from __future__ import annotations

import pandas as pd

from app.config import DATASET_CSV, HISTORY_SIZE, SEED

PROTECTED_FIELDS = {
    "personal_status": "Encodes sex and marital status: excluded to prevent gender/marital discrimination",
    "age": "Age is a protected attribute: excluded from evidence",
    "foreign_worker": "Nationality/origin proxy: excluded to prevent origin-based discrimination",
}
LABEL = "class"


UCI_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data"
UCI_COLUMNS = ["checking_status", "duration", "credit_history", "purpose", "credit_amount", "savings_status",
               "employment", "installment_commitment", "personal_status", "other_parties", "residence_since",
               "property_magnitude", "age", "other_payment_plans", "housing", "existing_credits", "job",
               "num_dependents", "own_telephone", "foreign_worker", "class"]
# UCI's raw file uses codes (A11, A12, ...); decode them to OpenML credit-g's readable labels.
UCI_CODES = {
    "checking_status": {"A11": "<0", "A12": "0<=X<200", "A13": ">=200", "A14": "no checking"},
    "credit_history": {"A30": "no credits/all paid", "A31": "all paid", "A32": "existing paid",
                       "A33": "delayed previously", "A34": "critical/other existing credit"},
    "purpose": {"A40": "new car", "A41": "used car", "A42": "furniture/equipment", "A43": "radio/tv",
                "A44": "domestic appliance", "A45": "repairs", "A46": "education", "A47": "vacation",
                "A48": "retraining", "A49": "business", "A410": "other"},
    "savings_status": {"A61": "<100", "A62": "100<=X<500", "A63": "500<=X<1000", "A64": ">=1000",
                       "A65": "no known savings"},
    "employment": {"A71": "unemployed", "A72": "<1", "A73": "1<=X<4", "A74": "4<=X<7", "A75": ">=7"},
    "personal_status": {"A91": "male div/sep", "A92": "female div/dep/mar", "A93": "male single",
                        "A94": "male mar/wid", "A95": "female single"},
    "other_parties": {"A101": "none", "A102": "co applicant", "A103": "guarantor"},
    "property_magnitude": {"A121": "real estate", "A122": "life insurance", "A123": "car",
                           "A124": "no known property"},
    "other_payment_plans": {"A141": "bank", "A142": "stores", "A143": "none"},
    "housing": {"A151": "rent", "A152": "own", "A153": "for free"},
    "job": {"A171": "unemp/unskilled non res", "A172": "unskilled resident", "A173": "skilled",
            "A174": "high qualif/self emp/mgmt"},
    "own_telephone": {"A191": "none", "A192": "yes"},
    "foreign_worker": {"A201": "yes", "A202": "no"},
    "class": {1: "good", 2: "bad"},
}


def _from_openml() -> pd.DataFrame:
    from sklearn.datasets import fetch_openml

    return fetch_openml("credit-g", version=1, as_frame=True, parser="auto").frame.copy()


def _from_uci() -> pd.DataFrame:
    # Verify against certifi's CA bundle: some Windows machines carry stale roots in the system store.
    import io
    import ssl
    import urllib.request

    import certifi

    ctx = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(UCI_URL, context=ctx, timeout=30) as resp:
        text = resp.read().decode()
    df = pd.read_csv(io.StringIO(text), sep=r"\s+", header=None, names=UCI_COLUMNS)
    for col, codes in UCI_CODES.items():
        df[col] = df[col].map(codes)
    return df


def load_credit_g() -> pd.DataFrame:
    """Return the 1000-row dataset, downloading once (UCI original, else OpenML mirror) and caching it as CSV."""
    if DATASET_CSV.exists():
        df = pd.read_csv(DATASET_CSV)
    else:
        try:
            df = _from_uci()
        except Exception:  # noqa: BLE001: fall back to the OpenML mirror of the same data
            df = _from_openml()
        df.to_csv(DATASET_CSV, index=False)

    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype) == "category":
            df[col] = df[col].astype(str).str.strip().str.strip("'")
    df.insert(0, "case_id", [f"TC-{i:04d}" for i in range(len(df))])
    return df


def split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    shuffled = df.sample(frac=1.0, random_state=SEED)
    history = shuffled.iloc[:HISTORY_SIZE].reset_index(drop=True)
    docket = shuffled.iloc[HISTORY_SIZE:].reset_index(drop=True)
    return history, docket
