"""Process-wide engine state: dataset, prior model, trust, calibration and the trace store."""
from __future__ import annotations

from app import config
from app.audit.store import Store
from app.confidence.calibration import Calibrator
from app.data.loader import load_credit_g, split
from app.learning.trust import TrustStore
from app.model.prior import PriorModel


class AppState:
    def __init__(self):
        df = load_credit_g()
        self.history, self.docket = split(df)
        self.rows = {r["case_id"]: r for _, r in self.docket.iterrows()}
        self.prior = PriorModel(self.history)
        self.store = Store(config.DB_PATH)
        self._load_learning()

    def _load_learning(self):
        self.trust = TrustStore(self.store.get("trust"))
        self.calibrator = Calibrator([tuple(p) for p in self.store.get("calibration_pairs", [])])
        self.revealed: set[str] = set(self.store.get("revealed_cases", []))
        self.epochs: list[dict] = self.store.get("epochs", [])
        self.agent_record: dict = self.store.get("agent_record", {"prosecutor": 0, "defender": 0})
        # judge engine family -> list of [self_confidence, verdict_correct]
        self.judge_log: dict[str, list] = self.store.get("judge_log", {})

    def save_learning(self):
        self.store.put("trust", self.trust.to_dict())
        self.store.put("calibration_pairs", self.calibrator.pairs)
        self.store.put("revealed_cases", sorted(self.revealed))
        self.store.put("epochs", self.epochs)
        self.store.put("agent_record", self.agent_record)
        self.store.put("judge_log", self.judge_log)

    def reset(self):
        self.store.wipe()
        self._load_learning()

    def outcome_of(self, case_id: str) -> bool:
        return self.rows[case_id]["class"] == "good"


_state: AppState | None = None


def get_state() -> AppState:
    global _state
    if _state is None:
        _state = AppState()
    return _state
