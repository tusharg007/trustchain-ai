"""Outcome-driven calibration via smoothed histogram binning, plus reliability-curve stats."""
from __future__ import annotations

N_BINS = 10
PRIOR_STRENGTH = 5.0  # pseudo-observations pulling each bin towards identity until data arrives


class Calibrator:
    def __init__(self, pairs: list[tuple[float, bool]] | None = None):
        self.pairs: list[tuple[float, bool]] = list(pairs or [])

    @staticmethod
    def _bin(c: float) -> int:
        return min(N_BINS - 1, max(0, int(c * N_BINS)))

    def __call__(self, conf: float) -> float:
        b = self._bin(conf)
        in_bin = [ok for c, ok in self.pairs if self._bin(c) == b]
        return (sum(in_bin) + PRIOR_STRENGTH * conf) / (len(in_bin) + PRIOR_STRENGTH)

    def add(self, conf: float, correct: bool) -> None:
        self.pairs.append((conf, bool(correct)))

    def curve(self) -> dict:
        bins = []
        for b in range(N_BINS):
            pts = [(c, ok) for c, ok in self.pairs if self._bin(c) == b]
            if pts:
                bins.append({"bin": b, "lo": b / N_BINS, "hi": (b + 1) / N_BINS, "count": len(pts),
                             "mean_confidence": round(sum(c for c, _ in pts) / len(pts), 4),
                             "accuracy": round(sum(ok for _, ok in pts) / len(pts), 4)})
        n = len(self.pairs)
        ece = sum(x["count"] / n * abs(x["mean_confidence"] - x["accuracy"]) for x in bins) if n else None
        return {"bins": bins, "n": n, "ece": round(ece, 4) if ece is not None else None}
