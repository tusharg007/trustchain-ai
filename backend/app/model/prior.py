"""Actuarial prior: a logistic regression whose per-field log-odds become exhibit strengths.

Because the model is linear, logit(x) = base_logit + Σ_field contribution_field exactly, where each
contribution is centred on the average historical applicant. A contribution of 0 therefore means
"no information", which is how we treat a document that was never submitted.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.data.loader import LABEL
from app.evidence.catalog import CATEGORICAL, NUMERIC


class PriorModel:
    def __init__(self, history: pd.DataFrame):
        X = history[CATEGORICAL + NUMERIC]
        y = (history[LABEL] == "good").astype(int).to_numpy()

        self.pipe = Pipeline([
            ("prep", ColumnTransformer([
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
                ("num", StandardScaler(), NUMERIC),
            ])),
            ("clf", LogisticRegression(C=0.5, max_iter=2000)),
        ])
        self.cv_auc = float(cross_val_score(self.pipe, X, y, cv=5, scoring="roc_auc").mean())
        self.pipe.fit(X, y)

        prep: ColumnTransformer = self.pipe.named_steps["prep"]
        clf: LogisticRegression = self.pipe.named_steps["clf"]
        self.coef = clf.coef_[0]
        self.mean_vec = prep.transform(X).mean(axis=0)
        self.base_logit = float(clf.intercept_[0] + self.coef @ self.mean_vec)

        # Map each original field to its columns in the transformed matrix.
        self.field_cols: dict[str, list[int]] = {}
        enc: OneHotEncoder = prep.named_transformers_["cat"]
        start = prep.output_indices_["cat"].start
        for field, cats in zip(CATEGORICAL, enc.categories_):
            self.field_cols[field] = list(range(start, start + len(cats)))
            start += len(cats)
        num_start = prep.output_indices_["num"].start
        for i, field in enumerate(NUMERIC):
            self.field_cols[field] = [num_start + i]

        self.base_rate = float(y.mean())

    def contributions(self, row: pd.Series) -> dict[str, float]:
        x = self.pipe.named_steps["prep"].transform(row[CATEGORICAL + NUMERIC].to_frame().T)[0]
        per_col = self.coef * (x - self.mean_vec)
        return {f: float(per_col[cols].sum()) for f, cols in self.field_cols.items()}

    def info(self) -> dict:
        return {"type": "logistic_regression", "cv_auc": round(self.cv_auc, 4),
                "base_logit": round(self.base_logit, 4), "history_repay_rate": round(self.base_rate, 4)}


def sigmoid(z: float) -> float:
    return float(1.0 / (1.0 + np.exp(-z)))
