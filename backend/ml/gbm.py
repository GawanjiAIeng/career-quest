"""
Gradient-boosted decision trees, implemented here rather than imported.

Histogram-based, with the second-order (XGBoost) split objective:

    gain = ½ · [ G_L²/(H_L+λ) + G_R²/(H_R+λ) − G²/(H+λ) ] − γ
    leaf = −G/(H+λ)

for the logistic loss, where g = p − y and h = p(1−p).

Why not scikit-learn? A model that tells an employee their promotion odds has
to be inspectable by the people whose careers it describes. This is a few
hundred lines of readable Python that serialises to JSON, trains a few thousand
snapshots in seconds, and needs no binary wheels to install. Swapping in
LightGBM later is a localised change behind `ReadinessModel`.

Per-prediction attribution uses the Saabas decomposition: each split's share is
the change in node value as the sample moves from parent to child, which sums
exactly to (prediction − bias) and needs no sampling.
"""

from __future__ import annotations

import math
import random
from typing import Any, Optional

Matrix = list[list[float]]


# ---------------------------------------------------------------- utilities


def sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def roc_auc(y: list[int], scores: list[float]) -> float:
    """Rank-based AUC with ties handled by average rank."""
    pos = sum(y)
    neg = len(y) - pos
    if pos == 0 or neg == 0:
        return float("nan")
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    rank_sum = sum(ranks[i] for i in range(len(y)) if y[i] == 1)
    return (rank_sum - pos * (pos + 1) / 2.0) / (pos * neg)


def average_precision(y: list[int], scores: list[float]) -> float:
    """Area under the precision-recall curve (step interpolation)."""
    pos = sum(y)
    if pos == 0:
        return float("nan")
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    tp = 0
    total = 0.0
    for seen, idx in enumerate(order, start=1):
        if y[idx] == 1:
            tp += 1
            total += tp / seen
    return total / pos


def brier_score(y: list[int], probabilities: list[float]) -> float:
    return sum((p - t) ** 2 for p, t in zip(probabilities, y)) / max(1, len(y))


def best_f1_threshold(y: list[int], probabilities: list[float]) -> tuple[float, dict[str, float]]:
    """Scan candidate cut-offs and return the one with the best F1."""
    best = (0.5, {"f1": -1.0, "precision": 0.0, "recall": 0.0})
    candidates = sorted({round(p, 3) for p in probabilities} | {0.5})
    for threshold in candidates:
        tp = sum(1 for t, p in zip(y, probabilities) if p >= threshold and t == 1)
        fp = sum(1 for t, p in zip(y, probabilities) if p >= threshold and t == 0)
        fn = sum(1 for t, p in zip(y, probabilities) if p < threshold and t == 1)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        if f1 > best[1]["f1"]:
            best = (threshold, {"f1": f1, "precision": precision, "recall": recall})
    return best


def calibration_bins(y: list[int], probabilities: list[float], bins: int = 5) -> list[dict[str, float]]:
    rows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(probabilities) if (p >= lo and (p < hi or b == bins - 1))]
        if not idx:
            continue
        rows.append({
            "bin_low": lo, "bin_high": hi, "count": len(idx),
            "mean_predicted": sum(probabilities[i] for i in idx) / len(idx),
            "observed_rate": sum(y[i] for i in idx) / len(idx),
        })
    return rows


# ------------------------------------------------------------------- trees


class _Node(dict):
    """Plain dict so the whole model serialises to JSON without a codec."""


class HistGBM:
    def __init__(
        self,
        n_estimators: int = 150,
        learning_rate: float = 0.08,
        max_depth: int = 3,
        min_child_weight: float = 4.0,
        reg_lambda: float = 1.0,
        gamma: float = 0.0,
        max_bins: int = 32,
        subsample: float = 1.0,
        seed: int = 7,
    ) -> None:
        self.params = {
            "n_estimators": n_estimators, "learning_rate": learning_rate,
            "max_depth": max_depth, "min_child_weight": min_child_weight,
            "reg_lambda": reg_lambda, "gamma": gamma, "max_bins": max_bins,
            "subsample": subsample, "seed": seed,
        }
        self.bin_edges: list[list[float]] = []
        self.trees: list[_Node] = []
        self.base_score: float = 0.0
        self.n_features: int = 0

    # ------------------------------------------------------------ binning

    def _fit_bins(self, X: Matrix) -> None:
        max_bins = self.params["max_bins"]
        self.bin_edges = []
        for f in range(self.n_features):
            column = sorted({row[f] for row in X})
            if len(column) <= max_bins:
                edges = column[1:]                       # split before each value
            else:
                step = len(column) / max_bins
                edges = [column[min(len(column) - 1, int(step * (i + 1)))]
                         for i in range(max_bins - 1)]
                edges = sorted(set(edges))
            self.bin_edges.append(edges)

    def _bin_row(self, row: list[float]) -> list[int]:
        out = []
        for f, value in enumerate(row):
            edges = self.bin_edges[f]
            lo, hi = 0, len(edges)
            while lo < hi:                               # bisect_left
                mid = (lo + hi) // 2
                if edges[mid] <= value:
                    lo = mid + 1
                else:
                    hi = mid
            out.append(lo)
        return out

    # --------------------------------------------------------------- fit

    def fit(self, X: Matrix, y: list[int]) -> "HistGBM":
        if not X:
            raise ValueError("no training rows")
        self.n_features = len(X[0])
        self._fit_bins(X)
        binned = [self._bin_row(row) for row in X]
        n = len(X)
        rng = random.Random(self.params["seed"])

        positive_rate = sum(y) / n
        self.base_score = logit(positive_rate)
        raw = [self.base_score] * n
        self.trees = []

        for _ in range(self.params["n_estimators"]):
            p = [sigmoid(r) for r in raw]
            grad = [p[i] - y[i] for i in range(n)]
            hess = [max(p[i] * (1 - p[i]), 1e-6) for i in range(n)]

            if self.params["subsample"] < 1.0:
                rows = [i for i in range(n) if rng.random() < self.params["subsample"]]
                if not rows:
                    rows = list(range(n))
            else:
                rows = list(range(n))

            tree = self._build_tree(binned, grad, hess, rows, depth=0)
            self.trees.append(tree)
            for i in range(n):
                raw[i] += self._tree_value(tree, binned[i])
        return self

    def _leaf_weight(self, g_sum: float, h_sum: float) -> float:
        return -g_sum / (h_sum + self.params["reg_lambda"])

    def _build_tree(self, binned, grad, hess, rows, depth: int) -> _Node:
        g_sum = sum(grad[i] for i in rows)
        h_sum = sum(hess[i] for i in rows)
        node_value = self._leaf_weight(g_sum, h_sum) * self.params["learning_rate"]

        if depth >= self.params["max_depth"] or len(rows) < 2:
            return _Node(leaf=node_value, value=node_value, n=len(rows))

        best = None
        lam = self.params["reg_lambda"]
        parent_score = (g_sum * g_sum) / (h_sum + lam)

        for f in range(self.n_features):
            n_bins = len(self.bin_edges[f]) + 1
            if n_bins < 2:
                continue
            hist_g = [0.0] * n_bins
            hist_h = [0.0] * n_bins
            hist_c = [0] * n_bins
            for i in rows:
                b = binned[i][f]
                hist_g[b] += grad[i]
                hist_h[b] += hess[i]
                hist_c[b] += 1
            gl = hl = 0.0
            cl = 0
            for b in range(n_bins - 1):
                gl += hist_g[b]
                hl += hist_h[b]
                cl += hist_c[b]
                if cl == 0 or cl == len(rows):
                    continue
                gr = g_sum - gl
                hr = h_sum - hl
                if hl < self.params["min_child_weight"] or hr < self.params["min_child_weight"]:
                    continue
                gain = 0.5 * ((gl * gl) / (hl + lam) + (gr * gr) / (hr + lam) - parent_score) \
                    - self.params["gamma"]
                if gain > 1e-9 and (best is None or gain > best[0]):
                    best = (gain, f, b)

        if best is None:
            return _Node(leaf=node_value, value=node_value, n=len(rows))

        _, feature, bin_index = best
        left_rows = [i for i in rows if binned[i][feature] <= bin_index]
        right_rows = [i for i in rows if binned[i][feature] > bin_index]
        if not left_rows or not right_rows:
            return _Node(leaf=node_value, value=node_value, n=len(rows))

        return _Node(
            feature=feature,
            bin=bin_index,
            threshold=self.bin_edges[feature][bin_index],
            value=node_value,
            n=len(rows),
            gain=best[0],
            left=self._build_tree(binned, grad, hess, left_rows, depth + 1),
            right=self._build_tree(binned, grad, hess, right_rows, depth + 1),
        )

    # ----------------------------------------------------------- predict

    @staticmethod
    def _tree_value(tree: dict, binned_row: list[int]) -> float:
        node = tree
        while "leaf" not in node:
            node = node["left"] if binned_row[node["feature"]] <= node["bin"] else node["right"]
        return node["leaf"]

    @staticmethod
    def _tree_value_raw(tree: dict, row: list[float]) -> float:
        node = tree
        while "leaf" not in node:
            node = node["left"] if row[node["feature"]] <= node["threshold"] else node["right"]
        return node["leaf"]

    def decision_function(self, row: list[float]) -> float:
        return self.base_score + sum(self._tree_value_raw(t, row) for t in self.trees)

    def predict_proba_one(self, row: list[float]) -> float:
        return sigmoid(self.decision_function(row))

    def predict_proba(self, X: Matrix) -> list[float]:
        return [self.predict_proba_one(row) for row in X]

    # -------------------------------------------------------- explanation

    def raw_bias(self) -> float:
        """The part of a prediction no feature is responsible for.

        Saabas attributions are measured from each tree's root value, so the
        bias is the base score plus every tree's root value; contributions plus
        this bias reproduce `decision_function` exactly.
        """
        return self.base_score + sum(t["value"] for t in self.trees)

    def contributions(self, row: list[float]) -> dict[int, float]:
        """Saabas attribution: feature -> log-odds contribution for this row.

        Sums with `raw_bias()` to the model's raw prediction, exactly.
        """
        out: dict[int, float] = {}
        for tree in self.trees:
            node = tree
            while "leaf" not in node:
                child = node["left"] if row[node["feature"]] <= node["threshold"] else node["right"]
                out[node["feature"]] = out.get(node["feature"], 0.0) \
                    + (child["value"] - node["value"])
                node = child
        return out

    def feature_importance(self) -> dict[int, float]:
        """Total split gain per feature, normalised to sum to 1."""
        totals: dict[int, float] = {}

        def walk(node: dict) -> None:
            if "leaf" in node:
                return
            totals[node["feature"]] = totals.get(node["feature"], 0.0) + node.get("gain", 0.0)
            walk(node["left"])
            walk(node["right"])

        for tree in self.trees:
            walk(tree)
        total = sum(totals.values()) or 1.0
        return {f: v / total for f, v in totals.items()}

    # ------------------------------------------------------------ codec

    def to_dict(self) -> dict[str, Any]:
        return {
            "params": self.params,
            "base_score": self.base_score,
            "n_features": self.n_features,
            "bin_edges": self.bin_edges,
            "trees": self.trees,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "HistGBM":
        model = cls(**payload["params"])
        model.base_score = payload["base_score"]
        model.n_features = payload["n_features"]
        model.bin_edges = payload["bin_edges"]
        model.trees = payload["trees"]
        return model
