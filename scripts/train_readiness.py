#!/usr/bin/env python3
"""Train and validate the readiness model.

    python scripts/train_readiness.py
    python scripts/train_readiness.py --quick     # smaller org, faster
    python scripts/train_readiness.py --no-save   # evaluate only

Validation design:

  * **Split by person, not by row.** Several snapshots describe the same
    employee six months apart; a random row split would put the same career in
    both halves and the score would be meaningless.
  * **A held-out organisation.** The final model is also scored against a
    second simulated bank it has never seen, which is the closest thing here to
    deploying it somewhere new.
  * **Against a baseline that already works.** The transparent weighted score
    in `config.READINESS_WEIGHTS` is evaluated on the same rows. A model that
    cannot beat it should not be shipped.

Writes models/readiness.json (loaded at start-up) and models/metrics.json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.generator import generate                                  # noqa: E402
from backend.ml import features as feat                                 # noqa: E402
from backend.ml.gbm import HistGBM                                      # noqa: E402
from backend.ml.readiness import (                                      # noqa: E402
    DEFAULT_MODEL_PATH, ReadinessModel, evaluate, heuristic_readiness,
)


def rows_from(org) -> tuple[list[list[float]], list[int], list[str], list[dict]]:
    X = [feat.vector(s.features) for s in org.snapshots]
    y = [int(s.promoted_within_12m) for s in org.snapshots]
    groups = [s.employee_id for s in org.snapshots]
    raw = [s.features for s in org.snapshots]
    return X, y, groups, raw


def split_by_person(groups: list[str], holdout: float, seed: int) -> tuple[set[int], set[int]]:
    people = sorted(set(groups))
    rng = random.Random(seed)
    rng.shuffle(people)
    cut = int(len(people) * (1 - holdout))
    train_people = set(people[:cut])
    train_idx = {i for i, g in enumerate(groups) if g in train_people}
    test_idx = set(range(len(groups))) - train_idx
    return train_idx, test_idx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=20261121)
    parser.add_argument("--headcount", type=int, default=420)
    parser.add_argument("--years", type=int, default=5)
    parser.add_argument("--trees", type=int, default=140)
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--learning-rate", type=float, default=0.06)
    parser.add_argument("--holdout", type=float, default=0.25)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--no-save", action="store_true")
    parser.add_argument("--out", type=Path, default=DEFAULT_MODEL_PATH)
    args = parser.parse_args()

    if args.quick:
        args.headcount, args.years, args.trees = 160, 4, 80

    started = time.perf_counter()
    print(f"Simulating an organisation of {args.headcount} over {args.years} years…")
    org = generate(seed=args.seed, headcount=args.headcount, years=args.years)
    X, y, groups, raw = rows_from(org)
    print(f"  {len(X)} snapshots from {len(set(groups))} people, "
          f"{sum(y)} positive ({sum(y) / len(y):.1%})")

    train_idx, test_idx = split_by_person(groups, args.holdout, args.seed)
    X_tr = [X[i] for i in sorted(train_idx)]
    y_tr = [y[i] for i in sorted(train_idx)]
    X_te = [X[i] for i in sorted(test_idx)]
    y_te = [y[i] for i in sorted(test_idx)]
    raw_te = [raw[i] for i in sorted(test_idx)]
    print(f"  split by person: {len(X_tr)} train / {len(X_te)} test rows")

    params = dict(
        n_estimators=args.trees, max_depth=args.depth,
        learning_rate=args.learning_rate, min_child_weight=6.0,
        reg_lambda=1.5, max_bins=32, seed=11,
    )
    t0 = time.perf_counter()
    gbm = HistGBM(**params).fit(X_tr, y_tr)
    train_seconds = time.perf_counter() - t0

    model_test = evaluate(y_te, gbm.predict_proba(X_te))
    baseline_test = evaluate(y_te, [heuristic_readiness(f) for f in raw_te])
    model_train = evaluate(y_tr, gbm.predict_proba(X_tr))

    print(f"\nTrained {len(gbm.trees)} trees in {train_seconds:.1f}s")
    print(f"  {'':<22}{'AUC':>7}{'PR-AUC':>9}{'Brier':>8}{'F1':>7}{'P':>7}{'R':>7}")
    for name, m in (("held-out people", model_test),
                    ("  baseline (rules)", baseline_test),
                    ("in-sample", model_train)):
        print(f"  {name:<22}{m['roc_auc']:>7.3f}{m['pr_auc']:>9.3f}{m['brier']:>8.3f}"
              f"{m['f1']:>7.3f}{m['precision']:>7.3f}{m['recall']:>7.3f}")
    print(f"  base rate in the test split: {model_test['base_rate']:.1%}")

    # a second organisation the model has never seen
    print("\nSimulating a second, unseen organisation…")
    other = generate(seed=args.seed + 7_777, headcount=max(120, args.headcount // 2),
                     years=args.years)
    X_o, y_o, _, raw_o = rows_from(other)
    model_other = evaluate(y_o, gbm.predict_proba(X_o))
    baseline_other = evaluate(y_o, [heuristic_readiness(f) for f in raw_o])
    print(f"  model    AUC {model_other['roc_auc']:.3f} · PR-AUC {model_other['pr_auc']:.3f} "
          f"· Brier {model_other['brier']:.3f}")
    print(f"  baseline AUC {baseline_other['roc_auc']:.3f} · "
          f"PR-AUC {baseline_other['pr_auc']:.3f}")

    print("\nCalibration on held-out people (predicted → observed)")
    for row in model_test["calibration"]:
        print(f"  {row['bin_low']:.1f}-{row['bin_high']:.1f}  n={row['count']:>4}  "
              f"predicted {row['mean_predicted']:.2f}  observed {row['observed_rate']:.2f}")

    model = ReadinessModel(
        gbm=gbm,
        trained_at=datetime.now().isoformat(timespec="seconds"),
        training={
            "samples": len(X_tr), "positives": sum(y_tr),
            "positive_rate": round(sum(y_tr) / len(y_tr), 4),
            "people": len(set(groups)), "organisation_seed": args.seed,
            "params": params, "train_seconds": round(train_seconds, 2),
        },
        metrics={
            "holdout_people": model_test,
            "holdout_people_baseline": baseline_test,
            "in_sample": model_train,
            "unseen_organisation": model_other,
            "unseen_organisation_baseline": baseline_other,
            "note": (
                "Promotions in the simulation are sampled from a latent score plus "
                "noise, so perfect prediction is impossible by construction. Treat "
                "these numbers as evidence the pipeline works and beats its own "
                "baseline, not as an estimate of performance on a real HR system."
            ),
        },
    )

    print("\nTop features by split gain")
    for row in model.importance_table(10):
        print(f"  {row['importance'] * 100:5.1f}%  {row['label']}")

    if not args.no_save:
        path = model.save(args.out)
        (args.out.parent / "metrics.json").write_text(
            json.dumps(model.metrics, indent=2), encoding="utf-8"
        )
        print(f"\nSaved {path} ({path.stat().st_size / 1024:.0f} KB)")
    print(f"Total {time.perf_counter() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
