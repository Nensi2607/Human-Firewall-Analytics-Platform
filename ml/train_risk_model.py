"""Train and evaluate a regression baseline for employee risk scores."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = (
    ROOT
    / "ml"
    / "data"
    / "processed"
    / "employee_cybersecurity_synthetic_3000_with_risk_score.csv"
)
DEFAULT_REPORT = ROOT / "ml" / "data" / "processed" / "training_report.json"
DEFAULT_MODEL = ROOT / "ml" / "data" / "processed" / "risk_model.joblib"
TARGET_COLUMN = "risk_score"
MIN_SAMPLES = 30
TEST_SIZE = 0.2
SCORE_MIN = 0.0
SCORE_MAX = 100.0

NON_FEATURE_COLUMNS = {
    "employee_id",
    "risk_label",
    TARGET_COLUMN,
    "heuristic_risk_assessment_available",
    "heuristic_final_risk_score",
    "heuristic_risk_level",
}


def feature_columns(dataframe: pd.DataFrame) -> list[str]:
    """Return model inputs without identifiers, targets, or heuristic outputs."""
    return [column for column in dataframe.columns if column not in NON_FEATURE_COLUMNS]


def choose_regressor() -> RandomForestRegressor:
    """Return the replaceable baseline risk-score regressor."""
    return RandomForestRegressor(
        n_estimators=200,
        random_state=42,
        n_jobs=-1,
    )


def validate_training_data(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Validate numeric risk scores and regression prerequisites."""
    reasons: list[str] = []
    if TARGET_COLUMN not in dataframe.columns:
        return dataframe.iloc[0:0], [f"Required target column {TARGET_COLUMN!r} is missing."]

    labelled = dataframe.copy()
    scores = pd.to_numeric(labelled[TARGET_COLUMN], errors="coerce")
    valid_scores = scores.map(lambda value: math.isfinite(value) if pd.notna(value) else False)
    valid_scores &= scores.between(SCORE_MIN, SCORE_MAX)
    if not valid_scores.all():
        reasons.append("Rows with missing, non-numeric, or out-of-range risk_score values were excluded.")
    labelled = labelled.loc[valid_scores].copy()
    labelled[TARGET_COLUMN] = scores.loc[valid_scores].astype(float)

    if len(labelled) < MIN_SAMPLES:
        reasons.append(
            f"Only {len(labelled)} valid labelled employees are available; "
            f"at least {MIN_SAMPLES} are required for regression."
        )
    if not feature_columns(labelled):
        reasons.append("No usable input features remain after excluding leakage columns.")
    return labelled, reasons


def build_preprocessor(features: pd.DataFrame) -> ColumnTransformer:
    features = features.copy()
    for column in features.select_dtypes(include="bool").columns:
        features[column] = features[column].astype("int8")

    numeric_columns = features.select_dtypes(include="number").columns.tolist()
    categorical_columns = features.select_dtypes(exclude="number").columns.tolist()
    transformers: list[tuple[str, Any, list[str]]] = []
    if numeric_columns:
        transformers.append(
            (
                "numeric",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_columns,
            )
        )
    if categorical_columns:
        transformers.append(
            (
                "categorical",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_columns,
            )
        )
    return ColumnTransformer(transformers=transformers)


def train_and_evaluate(dataframe: pd.DataFrame) -> tuple[Pipeline, dict[str, Any]]:
    labelled, reasons = validate_training_data(dataframe)
    if reasons:
        raise ValueError("Training skipped: " + " ".join(reasons))

    input_columns = feature_columns(labelled)
    features = labelled[input_columns]
    scores = labelled[TARGET_COLUMN]
    x_train, x_test, y_train, y_test = train_test_split(
        features,
        scores,
        test_size=TEST_SIZE,
        random_state=42,
    )
    model = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor(features)),
            ("regressor", choose_regressor()),
        ]
    )
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    mse = mean_squared_error(y_test, predictions)
    return model, {
        "training_performed": True,
        "employee_samples_available": len(dataframe),
        "valid_risk_scores_available": len(labelled),
        "samples_used": len(labelled),
        "test_samples": len(y_test),
        "target_column": TARGET_COLUMN,
        "feature_columns": input_columns,
        "excluded_feature_columns": sorted(NON_FEATURE_COLUMNS),
        "mae": float(mean_absolute_error(y_test, predictions)),
        "rmse": float(math.sqrt(mse)),
        "r2": float(r2_score(y_test, predictions)),
        "reasons": [],
    }


def skip_report(dataframe: pd.DataFrame, reasons: list[str]) -> dict[str, Any]:
    valid_count = 0
    if TARGET_COLUMN in dataframe.columns:
        scores = pd.to_numeric(dataframe[TARGET_COLUMN], errors="coerce")
        valid = scores.map(lambda value: math.isfinite(value) if pd.notna(value) else False)
        valid &= scores.between(SCORE_MIN, SCORE_MAX)
        valid_count = int(valid.sum())
    return {
        "training_performed": False,
        "employee_samples_available": len(dataframe),
        "valid_risk_scores_available": valid_count,
        "samples_used": 0,
        "target_column": TARGET_COLUMN,
        "feature_columns": feature_columns(dataframe),
        "excluded_feature_columns": sorted(NON_FEATURE_COLUMNS),
        "mae": None,
        "rmse": None,
        "r2": None,
        "reasons": reasons,
    }


def run(dataset_path: Path, report_path: Path, model_path: Path) -> dict[str, Any]:
    if not dataset_path.exists():
        report = {
            "training_performed": False,
            "dataset_path": str(dataset_path),
            "reasons": [f"Dataset not found at {dataset_path}."],
            "model_path": str(model_path),
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    dataframe = pd.read_csv(dataset_path)
    model = None
    try:
        model, report = train_and_evaluate(dataframe)
    except ValueError as error:
        report = skip_report(dataframe, [str(error)])

    report["dataset_path"] = str(dataset_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if model is not None:
        import joblib

        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, model_path)
        report["model_path"] = str(model_path)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = parser.parse_args()
    report = run(args.dataset, args.report, args.model)
    if report.get("training_performed"):
        print(f"MAE: {report['mae']:.4f}")
        print(f"RMSE: {report['rmse']:.4f}")
        print(f"R²: {report['r2']:.4f}")
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
