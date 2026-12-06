"""Compare and train a mobility-score regressor on real dairy measurements."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score


HERE = Path(__file__).resolve().parent
DATA_PATH = HERE / "data" / "mobility_training.csv"
MODEL_PATH = HERE / "mobility_model.pkl"
METRICS_PATH = HERE / "mobility_metrics.json"
FEATURES = [
    "lactation_number", "milk_yield_kg", "body_condition_score",
    "mean_heart_rate_bpm", "rmssd_ms", "pnn50_percent", "lf_hf_ratio",
]
TARGET = "mobility_score"


def evaluate(y_true, prediction):
    return {
        "mae_score": round(float(mean_absolute_error(y_true, prediction)), 3),
        "rmse_score": round(float(np.sqrt(mean_squared_error(y_true, prediction))), 3),
        "r2": round(float(r2_score(y_true, prediction)), 4),
    }


def candidates():
    return {
        "random_forest": RandomForestRegressor(
            n_estimators=160, max_depth=10, min_samples_leaf=3,
            random_state=42, n_jobs=-1,
        ),
        "extra_trees": ExtraTreesRegressor(
            n_estimators=160, max_depth=10, min_samples_leaf=3,
            random_state=42, n_jobs=-1,
        ),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            max_iter=160, max_leaf_nodes=16, l2_regularization=1.0,
            random_state=42,
        ),
    }


def train():
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"{DATA_PATH.name} is missing; run python ml/prepare_public_datasets.py first."
        )
    frame = pd.read_csv(DATA_PATH)
    required = {"cow_group", *FEATURES, TARGET}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Mobility training data is missing columns: {missing}")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=list(required))
    if frame["cow_group"].nunique() < 5:
        raise ValueError("At least five distinct animals are required for grouped validation.")

    X = frame[FEATURES].astype(float)
    y = frame[TARGET].astype(float)
    groups = frame["cow_group"]
    train_idx, test_idx = next(
        GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(X, y, groups)
    )
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
    train_groups, test_groups = groups.iloc[train_idx], groups.iloc[test_idx]
    folds = GroupKFold(n_splits=min(5, train_groups.nunique()))

    baseline = DummyRegressor(strategy="median")
    baseline.fit(X_train, y_train)
    baseline_metrics = evaluate(y_test, baseline.predict(X_test))

    cv_scores = {}
    for name, model in candidates().items():
        scores = cross_val_score(
            model, X_train, y_train, groups=train_groups,
            cv=folds, scoring="neg_mean_absolute_error", n_jobs=1,
        )
        cv_scores[name] = round(float(-scores.mean()), 3)

    selected_name = min(cv_scores, key=cv_scores.get)
    selected = candidates()[selected_name]
    selected.fit(X_train, y_train)
    predictions = selected.predict(X_test)
    validation_metrics = evaluate(y_test, predictions)
    deployable = validation_metrics["mae_score"] < baseline_metrics["mae_score"]

    selected.fit(X, y)
    metrics = {
        "source": "Production, physiological and behavioral data of dairy cows, Zenodo 18462150",
        "license": "CC BY 4.0",
        "target": "Expert-assigned locomotion score (1–4)",
        "model": selected_name,
        "records": int(len(frame)),
        "animals": int(groups.nunique()),
        "holdout_animals": int(test_groups.nunique()),
        "cross_validation_mae_score": cv_scores,
        "validation": validation_metrics,
        "baseline": baseline_metrics,
        "deployable": deployable,
        "validation_method": "Animal-grouped holdout; no animal identifiers used as features",
    }
    joblib.dump({
        "pipeline": selected,
        "features": FEATURES,
        "metrics": metrics,
        "interval_abs_error_score": round(float(np.quantile(np.abs(y_test - predictions), 0.9)), 2),
    }, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    train()
