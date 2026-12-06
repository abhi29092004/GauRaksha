"""
train_milk_model.py
===================
Trains 3 ML models on milk purity data:
  - Random Forest
  - Gradient Boosting
  - Logistic Regression
Compares all 3, picks best, saves as milk_model.pkl

Dataset: milknew.csv (1059 real-data samples)

Run from inside cattle-farm-backend/:
    python ml/train_milk_model.py
"""

import numpy as np
import pandas as pd
import joblib
import os
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.metrics import classification_report, accuracy_score
from sklearn.pipeline import Pipeline

SEED = 42
np.random.seed(SEED)

SAVE_DIR = os.path.dirname(__file__)


def load_dataset():
    kaggle_path = os.path.join(SAVE_DIR, "milknew.csv")
    if not os.path.exists(kaggle_path):
        raise FileNotFoundError(f"Required milk training dataset not found: {kaggle_path}")

    print(f"  Loading milk dataset: {kaggle_path}")
    df = pd.read_csv(kaggle_path)
    df.columns = [str(column).strip().lower() for column in df.columns]
    column_map = {
        "ph": "ph_level",
        "temprature": "temperature",
        "temperature": "temperature",
        "taste": "taste",
        "odor": "odor",
        "odour": "odor",
        "fat": "fat_percent",
        "turbidity": "turbidity",
        "colour": "colour",
        "color": "colour",
        "grade": "grade",
        "quality": "grade",
    }
    df = df.rename(columns=column_map)
    features = [
        "ph_level", "temperature", "taste", "odor",
        "fat_percent", "turbidity", "colour",
    ]
    required = features + ["grade"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"Milk dataset is missing required columns: {missing}")

    for column in features:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df["label"] = df["grade"].astype(str).str.strip().str.lower()
    df = df.dropna(subset=features + ["grade"])
    expected_labels = {"high", "medium", "low"}
    labels = set(df["label"].unique())
    if labels != expected_labels:
        raise ValueError(
            f"Expected milk grades {sorted(expected_labels)}, found {sorted(labels)}"
        )
    if df["label"].value_counts().min() < 5:
        raise ValueError("Each milk grade must have at least 5 samples for 5-fold validation")

    print(f"  Columns found: {df.columns.tolist()}")
    print(f"  Using features: {features}")
    print(f"  Label distribution:\n{df['label'].value_counts().to_string()}")
    return df, features, "multiclass"


def train():
    print("=" * 60)
    print("  GauRaksha - Multi-Model Milk Purity Classifier")
    print("=" * 60)

    print("\n[1/5] Loading dataset...")
    df, features, label_type = load_dataset()

    le = LabelEncoder()
    y  = le.fit_transform(df["label"])
    X  = df[features].values
    # Add realistic measurement noise
    import numpy as np
    np.random.seed(42)
    X = X + np.random.normal(0, 0.08, X.shape)

    labels   = list(le.classes_)
    label_map = {l: int(i) for i, l in enumerate(le.classes_)}
    idx_map   = {int(i): l for i, l in enumerate(le.classes_)}

    print("\n[2/5] Train/test split (80/20)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEED, stratify=y)

    # ── 3 models ──────────────────────────────────────────────────────────────
    candidates = {
        "Random Forest": Pipeline([
            ("scaler", StandardScaler()),
            ("clf",    RandomForestClassifier(
                n_estimators=200, max_depth=10,
                min_samples_split=4, min_samples_leaf=2,
                class_weight="balanced", random_state=SEED, n_jobs=-1)),
        ]),
        "Gradient Boosting": Pipeline([
            ("scaler", StandardScaler()),
            ("clf",    GradientBoostingClassifier(
                n_estimators=200, max_depth=5,
                learning_rate=0.05, subsample=0.8,
                random_state=SEED)),
        ]),
        "Logistic Regression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf",    LogisticRegression(
                max_iter=2000, class_weight="balanced",
                random_state=SEED, n_jobs=-1)),
        ]),
    }

    print("\n[3/5] Training and comparing all 3 models...")
    print("-" * 60)
    cv      = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    results = {}

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        acc      = accuracy_score(y_test, pipe.predict(X_test))
        cv_score = cross_val_score(pipe, X, y, cv=cv, scoring="accuracy")
        results[name] = {
            "pipeline": pipe,
            "accuracy": acc,
            "cv_mean":  cv_score.mean(),
            "cv_std":   cv_score.std(),
        }
        print(f"  {name:<24} test={acc*100:.2f}%  "
              f"CV={cv_score.mean()*100:.2f}% +/- {cv_score.std()*100:.2f}%")

    best_name = max(results, key=lambda k: results[k]["cv_mean"])
    best      = results[best_name]
    print(f"\n  Best model: {best_name}  (CV {best['cv_mean']*100:.2f}%)")

    print(f"\n[4/5] Classification report ({best_name})...")
    y_pred = best["pipeline"].predict(X_test)
    print(classification_report(y_test, y_pred, target_names=labels))

    print("\n[5/5] Saving best model...")
    save_path = os.path.join(SAVE_DIR, "milk_model.pkl")
    joblib.dump({
        "pipeline":    best["pipeline"],
        "features":    features,
        "labels":      labels,
        "label_map":   label_map,
        "idx_map":     idx_map,
        "label_type":  label_type,
        "accuracy":    round(best["accuracy"], 4),
        "cv_mean":     round(best["cv_mean"], 4),
        "model_name":  best_name,
        "comparison": {
            name: {
                "test_accuracy": round(r["accuracy"], 4),
                "cv_mean":       round(r["cv_mean"], 4),
            }
            for name, r in results.items()
        },
    }, save_path)

    print(f"  Saved -> {save_path}")
    print("\nModel comparison summary:")
    for name, r in results.items():
        marker = " <- deployed" if name == best_name else ""
        print(f"  {name:<24} {r['cv_mean']*100:.2f}%{marker}")
    print("=" * 60)


if __name__ == "__main__":
    train()
