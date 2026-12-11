"""
The readiness model: how likely is this person to move into this role within a
year, what is driving that, and what would change it most.

Three things it provides, in order of usefulness to an employee:

  1. a calibrated probability, with the honest band it falls in;
  2. an attribution — which of their own facts push the number up or down;
  3. a counterfactual plan: the model is re-run with each candidate activity
     marked complete, so the platform can say "finishing the leadership
     assessment moves you from 34% to 51%" instead of "this is recommended".

(3) is the part that makes the plan feel like a game with rules rather than a
list of suggestions, and it falls out of having a model at all.
"""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path
from typing import Any, Iterable, Optional

from .. import catalog, config
from ..models import Completion
from . import features as feat
from .gbm import (
    HistGBM, average_precision, best_f1_threshold, brier_score,
    calibration_bins, roc_auc, sigmoid,
)

MODEL_VERSION = 1

#: Features held at their current value when simulating "what if this were
#: already done". The model legitimately learns that someone who finished a
#: course last month is usually mid-journey rather than about to move — which
#: is true of the data and useless as advice. Freezing the purely temporal
#: features isolates the effect of *having the capability*, which is the
#: question the employee is actually asking.
COUNTERFACTUAL_FROZEN = {
    "months_since_last_activity", "months_in_role", "months_in_role_ratio",
    "tenure_months",
}
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent.parent / "models" / "readiness.json"


def add_months(d: date, months: int) -> date:
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30,
                      31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


# ---------------------------------------------------------------------------
# Heuristic baseline (used when no model is trained, and as a comparator)
# ---------------------------------------------------------------------------


def heuristic_readiness(features: dict[str, float]) -> float:
    """A transparent weighted score over the same inputs.

    It is what the platform falls back on without a trained model, and what the
    model has to beat to justify its existence.
    """
    weights = config.READINESS_WEIGHTS
    tenure_fit = min(1.0, features.get("months_in_role_ratio", 0.0))
    performance = max(0.0, min(1.0, (features.get("performance", 3.0) - 2.5) / 2.0))
    score = (
        weights["skill_coverage"] * features.get("skill_coverage", 0.0)
        + weights["gates_passed"] * features.get("gates_ratio", 0.0)
        + weights["experience_breadth"] * features.get("cross_functional", 0.0)
        + weights["tenure_fit"] * tenure_fit
        + weights["performance"] * performance
        + weights["leadership_evidence"] * max(
            features.get("has_leadership_assessment", 0.0),
            features.get("has_leadership_course", 0.0) * 0.5,
        )
    )
    # a grade jump of more than one is materially harder
    if features.get("grade_delta", 1.0) > 1:
        score *= 0.7
    return max(0.0, min(1.0, score))


# ---------------------------------------------------------------------------
# Simulation of a completed activity (for counterfactuals)
# ---------------------------------------------------------------------------


def simulate_completion(employee: Any, activity_id: str, when: date) -> Any:
    """A copy of the employee as they would be with `activity_id` finished."""
    clone = copy.deepcopy(employee)
    if activity_id in clone.completed_ids():
        return clone
    meta = catalog.ACTIVITIES[activity_id]
    clone.completions.append(Completion(activity_id, completed_on=when, score=
                                        78.0 if meta["type"] == "assessment" else None))
    for skill, gain in meta["develops"].items():
        clone.skills[skill] = int(min(5, clone.skills.get(skill, 0) + gain))
    clone.xp_awarded += meta["xp"]
    return clone


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


class ReadinessModel:
    def __init__(
        self,
        gbm: Optional[HistGBM] = None,
        feature_names: Optional[list[str]] = None,
        metrics: Optional[dict[str, Any]] = None,
        training: Optional[dict[str, Any]] = None,
        trained_at: Optional[str] = None,
    ) -> None:
        self.gbm = gbm
        self.feature_names = feature_names or list(feat.FEATURE_NAMES)
        self.metrics = metrics or {}
        self.training = training or {}
        self.trained_at = trained_at

    @property
    def available(self) -> bool:
        return self.gbm is not None

    # -------------------------------------------------------------- training

    @classmethod
    def train(cls, snapshots: Iterable[Any], **params: Any) -> "ReadinessModel":
        rows = list(snapshots)
        if not rows:
            raise ValueError("no snapshots to train on")
        X = [feat.vector(s.features) for s in rows]
        y = [int(s.promoted_within_12m) for s in rows]
        if not any(y) or all(y):
            raise ValueError("snapshots contain only one class")
        gbm = HistGBM(**params).fit(X, y)
        return cls(
            gbm=gbm,
            training={
                "samples": len(rows),
                "positives": sum(y),
                "positive_rate": round(sum(y) / len(y), 4),
                "params": gbm.params,
            },
        )

    # --------------------------------------------------------------- scoring

    def probability(self, features: dict[str, float]) -> float:
        if self.gbm is None:
            return heuristic_readiness(features)
        return sigmoid(self.gbm.decision_function(feat.vector(features)))

    def assess(
        self, employee: Any, target_role_id: str, today: date, top_k: int = 6
    ) -> dict[str, Any]:
        """Two numbers, deliberately kept apart.

        **Role fit** is how much of what the role asks for this person already
        has: skills, gates, breadth, tenure, performance. It is transparent,
        it is the thing a development plan moves, and it is the headline.

        **Twelve-month likelihood** is the trained model's calibrated
        probability that the move actually happens in the next year. It is
        lower, because it also accounts for how rarely the role opens and how
        many people are in the queue. Showing it as the headline would tell a
        strong candidate for a scarce job that they are a 6%, which is true of
        the vacancy and false of them.
        """
        features = feat.snapshot_features(employee, target_role_id, today)
        fit = heuristic_readiness(features)
        likelihood = self.probability(features)
        fit_band, fit_label = config.readiness_band(fit)

        drivers: list[dict[str, Any]] = []
        if self.gbm is not None:
            contributions = self.gbm.contributions(feat.vector(features))
            ranked = sorted(contributions.items(), key=lambda kv: -abs(kv[1]))[:top_k]
            for index, value in ranked:
                if abs(value) < 1e-6:
                    continue
                name = self.feature_names[index]
                bucket = feat.FEATURE_BUCKETS.get(name, "role")
                drivers.append({
                    "feature": name,
                    "label": feat.FEATURE_LABELS.get(name, name),
                    "value": round(features.get(name, 0.0), 3),
                    "contribution": round(value, 4),
                    "direction": "up" if value > 0 else "down",
                    "bucket": bucket,
                    "bucket_label": feat.BUCKET_LABELS[bucket],
                    "actionable": bucket == "you",
                })

        openings = catalog.ROLES[target_role_id]["openings"]
        return {
            "percent": round(fit * 100, 1),
            "band": fit_band,
            "band_label": fit_label,
            "fit": round(fit, 4),
            "likelihood_percent": round(likelihood * 100, 1),
            "likelihood": round(likelihood, 4),
            "model_used": self.gbm is not None,
            "openings_per_year": openings,
            "likelihood_note": (
                f"Chance of actually moving into this role within 12 months, from a "
                f"model trained on {self.training.get('samples', 0)} career snapshots. "
                f"It is lower than role fit because roughly {openings} of these "
                f"positions open a year, and timing is part of the answer."
            ),
            "drivers": drivers,
            "drivers_by_bucket": {
                bucket: [d for d in drivers if d["bucket"] == bucket]
                for bucket in ("you", "manager", "role")
            },
            "features": features,
        }

    # -------------------------------------------------------- counterfactual

    def what_moves_the_needle(
        self,
        employee: Any,
        target_role_id: str,
        today: date,
        candidate_ids: Iterable[str],
        limit: int = config.TOP_ACTIONS,
    ) -> list[dict[str, Any]]:
        """Re-score the person as if each activity were already finished."""
        base_features = feat.snapshot_features(employee, target_role_id, today)
        base = self.probability(base_features)
        base_fit = heuristic_readiness(base_features)
        rows: list[dict[str, Any]] = []
        for activity_id in dict.fromkeys(candidate_ids):
            meta = catalog.ACTIVITIES.get(activity_id)
            if meta is None or employee.has_completed(activity_id):
                continue
            # Scored on the same date as the baseline: the question is what the
            # activity itself changes, not what the activity plus the passage of
            # time changes. Mixing the two makes short courses look magical and
            # long ones look useless.
            clone = simulate_completion(employee, activity_id, today)
            after_features = feat.snapshot_features(clone, target_role_id, today)
            for frozen in COUNTERFACTUAL_FROZEN:
                after_features[frozen] = base_features[frozen]
            after = self.probability(after_features)
            after_fit = heuristic_readiness(after_features)
            rows.append({
                "activity_id": activity_id,
                "title": meta["title"],
                "type": meta["type"],
                "type_label": catalog.ACTIVITY_TYPES[meta["type"]],
                "weeks": meta["weeks"],
                "hours": meta["hours"],
                "xp": meta["xp"],
                "before": round(base_fit * 100, 1),
                "after": round(after_fit * 100, 1),
                "delta": round((after_fit - base_fit) * 100, 1),
                "likelihood_before": round(base * 100, 1),
                "likelihood_after": round(after * 100, 1),
                "likelihood_delta": round((after - base) * 100, 1),
                "delta_per_week": round(
                    (after_fit - base_fit) * 100 / max(meta["weeks"], 1), 3
                ),
            })
        rows.sort(key=lambda r: (-r["delta"], -r["likelihood_delta"]))
        return rows[:limit]

    def time_projection(
        self, employee: Any, target_role_id: str, today: date, months: int = 12
    ) -> dict[str, Any]:
        """Readiness now versus readiness if nothing changes but the calendar."""
        now_features = feat.snapshot_features(employee, target_role_id, today)
        later_date = add_months(today, months)
        later_features = feat.snapshot_features(
            copy.deepcopy(employee), target_role_id, later_date
        )
        return {
            "months": months,
            "now": round(heuristic_readiness(now_features) * 100, 1),
            "if_nothing_changes": round(heuristic_readiness(later_features) * 100, 1),
            "delta": round(
                (heuristic_readiness(later_features) - heuristic_readiness(now_features)) * 100, 1
            ),
            "likelihood_now": round(self.probability(now_features) * 100, 1),
            "likelihood_later": round(self.probability(later_features) * 100, 1),
        }

    # ------------------------------------------------------------ reporting

    def importance_table(self, top_k: int = 12) -> list[dict[str, Any]]:
        if self.gbm is None:
            return []
        importance = self.gbm.feature_importance()
        rows = [
            {
                "feature": self.feature_names[index],
                "label": feat.FEATURE_LABELS.get(
                    self.feature_names[index], self.feature_names[index]
                ),
                "importance": round(value, 4),
            }
            for index, value in sorted(importance.items(), key=lambda kv: -kv[1])
        ]
        return rows[:top_k]

    def summary(self) -> dict[str, Any]:
        if self.gbm is None:
            return {
                "available": False,
                "fallback": "transparent weighted score (see config.READINESS_WEIGHTS)",
                "reason": "no trained model at models/readiness.json — run "
                          "python scripts/train_readiness.py",
            }
        return {
            "available": True,
            "version": MODEL_VERSION,
            "algorithm": "Gradient-boosted decision trees (histogram, logistic loss)",
            "trained_at": self.trained_at,
            "features": len(self.feature_names),
            "trees": len(self.gbm.trees),
            "params": self.gbm.params,
            "training": self.training,
            "metrics": self.metrics,
            "importance": self.importance_table(),
        }

    # ---------------------------------------------------------------- codec

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": MODEL_VERSION,
            "trained_at": self.trained_at,
            "feature_names": self.feature_names,
            "metrics": self.metrics,
            "training": self.training,
            "gbm": self.gbm.to_dict() if self.gbm else None,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ReadinessModel":
        if payload.get("version") != MODEL_VERSION:
            raise ValueError("model version mismatch; retrain with scripts/train_readiness.py")
        if payload["feature_names"] != list(feat.FEATURE_NAMES):
            raise ValueError("model was trained on a different feature set; retrain")
        return cls(
            gbm=HistGBM.from_dict(payload["gbm"]) if payload.get("gbm") else None,
            feature_names=payload["feature_names"],
            metrics=payload.get("metrics", {}),
            training=payload.get("training", {}),
            trained_at=payload.get("trained_at"),
        )

    def save(self, path: Path = DEFAULT_MODEL_PATH) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict()), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path = DEFAULT_MODEL_PATH) -> "ReadinessModel":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


# ---------------------------------------------------------------- evaluation


def evaluate(y: list[int], probabilities: list[float]) -> dict[str, Any]:
    threshold, scores = best_f1_threshold(y, probabilities)
    tp = sum(1 for t, p in zip(y, probabilities) if p >= threshold and t == 1)
    fp = sum(1 for t, p in zip(y, probabilities) if p >= threshold and t == 0)
    fn = sum(1 for t, p in zip(y, probabilities) if p < threshold and t == 1)
    return {
        "samples": len(y),
        "positives": sum(y),
        "base_rate": round(sum(y) / len(y), 4) if y else 0.0,
        "roc_auc": round(roc_auc(y, probabilities), 4),
        "pr_auc": round(average_precision(y, probabilities), 4),
        "brier": round(brier_score(y, probabilities), 4),
        "threshold": threshold,
        "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
        "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0,
        "f1": round(scores.get("f1", 0.0), 4),
        "calibration": calibration_bins(y, probabilities),
    }


_cache: dict[str, Any] = {"path": None, "mtime": None, "model": None}


def load_default(path: Path = DEFAULT_MODEL_PATH) -> ReadinessModel:
    """Load the trained model, or an un-trained instance that falls back to the
    transparent heuristic. The application works either way."""
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return ReadinessModel()
    if _cache["model"] is not None and _cache["path"] == path and _cache["mtime"] == mtime:
        return _cache["model"]
    try:
        model = ReadinessModel.load(path)
    except Exception:
        return ReadinessModel()
    _cache.update({"path": path, "mtime": mtime, "model": model})
    return model
