"""Download and anonymize the openly licensed dairy datasets used for training."""

import urllib.request
from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
HEALTH_SOURCE = DATA_DIR / "dairy_health_2024.xlsx"

SOURCES = {
    HEALTH_SOURCE: (
        "https://zenodo.org/api/records/18462150/files/"
        "Physiological_and_behavioral_data_2024.xlsx/content"
    ),
}

MOBILITY_FEATURES = {
    "Laktáció száma": "lactation_number",
    "Tejtermelés (kg) vizsgálat idején": "milk_yield_kg",
    "Kondíció": "body_condition_score",
    "Mean HR (1/min)": "mean_heart_rate_bpm",
    "RMSSD (ms)": "rmssd_ms",
    "pNN50 (%)": "pnn50_percent",
    "LF/HF ratio": "lf_hf_ratio",
}
MOBILITY_TARGET = "Mozgáskép pont (1 =nem sánta, 5 = nagyon sánta)"


def download_sources():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for path, url in SOURCES.items():
        if path.exists():
            continue
        print(f"Downloading {path.name}")
        urllib.request.urlretrieve(url, path)


def prepare_mobility():
    frame = pd.read_excel(HEALTH_SOURCE, sheet_name="Munka1", engine="openpyxl")
    required = list(MOBILITY_FEATURES) + [MOBILITY_TARGET, "Fülszám"]
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"Mobility dataset is missing columns: {missing}")

    clean = frame[["Fülszám", *MOBILITY_FEATURES, MOBILITY_TARGET]].copy()
    clean = clean.rename(columns={**MOBILITY_FEATURES, MOBILITY_TARGET: "mobility_score"})
    clean["cow_group"] = pd.factorize(clean["Fülszám"])[0]
    clean = clean.drop(columns=["Fülszám"])

    feature_columns = list(MOBILITY_FEATURES.values())
    for column in [*feature_columns, "mobility_score"]:
        clean[column] = pd.to_numeric(clean[column], errors="coerce")
    clean = clean.replace([float("inf"), float("-inf")], pd.NA).dropna()
    clean = clean[
        clean["mobility_score"].between(1, 4)
        & clean["lactation_number"].between(1, 9)
        & clean["body_condition_score"].between(1, 5)
        & (clean["milk_yield_kg"] >= 0)
        & (clean["mean_heart_rate_bpm"] > 0)
        & (clean["rmssd_ms"] >= 0)
        & (clean["pnn50_percent"].between(0, 100))
        & (clean["lf_hf_ratio"] >= 0)
    ]
    clean["cow_group"] = clean["cow_group"].astype(int)
    clean.to_csv(DATA_DIR / "mobility_training.csv", index=False)
    print(
        f"Prepared mobility data: {len(clean):,} records, "
        f"{clean['cow_group'].nunique():,} animals"
    )


def main():
    download_sources()
    prepare_mobility()


if __name__ == "__main__":
    main()
