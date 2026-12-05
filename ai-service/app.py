"""HFAP employee risk-score regression API.

This service only serves a model produced by ml/train_risk_model.py. It does
not train models, create fake predictions, access MongoDB, or save predictions
back to AIPrediction.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from flask import Flask, jsonify, request


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(
    os.getenv(
        "HFAP_MODEL_PATH",
        ROOT / "ml" / "data" / "processed" / "risk_model.joblib",
    )
)
MODEL_VERSION = "baseline-random-forest-regression-v1"

# This order matches the feature DataFrame used by train_risk_model.py.
MODEL_FEATURES = [
    "quiz_attempt_count",
    "quiz_valid_percentage_count",
    "quiz_avg_percentage",
    "quiz_best_percentage",
    "quiz_latest_percentage",
    "quiz_avg_time_taken",
    "training_record_count",
    "training_completed_count",
    "training_completion_rate",
    "training_avg_progress",
    "phishing_data_available",
    "phishing_attempt_count",
    "phishing_click_count",
    "phishing_click_rate",
    "phishing_credentials_entered_count",
    "phishing_reported_count",
]

COUNT_FEATURES = {
    "quiz_attempt_count",
    "quiz_valid_percentage_count",
    "training_record_count",
    "training_completed_count",
    "phishing_attempt_count",
    "phishing_click_count",
    "phishing_credentials_entered_count",
    "phishing_reported_count",
}
PERCENTAGE_FEATURES = {
    "quiz_avg_percentage",
    "quiz_best_percentage",
    "quiz_latest_percentage",
    "training_avg_progress",
}
RATE_FEATURES = {"training_completion_rate", "phishing_click_rate"}
BOOLEAN_FEATURES = {"phishing_data_available"}

app = Flask(__name__)


def model_available() -> bool:
    return MODEL_PATH.is_file()


def validate_features(payload: Any) -> tuple[dict[str, Any] | None, list[str]]:
    if not isinstance(payload, dict):
        return None, ["Request body must be a JSON object."]

    missing = [feature for feature in MODEL_FEATURES if feature not in payload]
    unknown = sorted(set(payload) - set(MODEL_FEATURES))
    errors: list[str] = []
    if missing:
        errors.append(f"Missing feature fields: {', '.join(missing)}.")
    if unknown:
        errors.append(f"Unknown feature fields: {', '.join(unknown)}.")

    cleaned: dict[str, Any] = {}

    for feature in MODEL_FEATURES:
        value = payload.get(feature)
        if value is None:
            cleaned[feature] = None
            continue
        if feature in BOOLEAN_FEATURES:
            if not isinstance(value, bool):
                errors.append(f"{feature} must be a boolean or null.")
            else:
                cleaned[feature] = value
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{feature} must be a number or null.")
            continue
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            errors.append(f"{feature} must be finite.")
            continue
        if feature in COUNT_FEATURES and (numeric_value < 0 or not numeric_value.is_integer()):
            errors.append(f"{feature} must be a non-negative integer.")
        elif feature in PERCENTAGE_FEATURES and not 0 <= numeric_value <= 100:
            errors.append(f"{feature} must be between 0 and 100.")
        elif feature in RATE_FEATURES and not 0 <= numeric_value <= 1:
            errors.append(f"{feature} must be between 0 and 1.")
        else:
            cleaned[feature] = numeric_value

    return (cleaned if not errors else None), errors


def load_model() -> Any:
    return joblib.load(MODEL_PATH)


@app.get("/health")
def health() -> Any:
    """Return service readiness and whether the trained model file is present.

    Response example:
    {
      "status": "ok",
      "service": "hfap-risk-prediction",
      "model_available": true,
      "model_version": "baseline-random-forest-regression-v1"
    }
    """
    available = model_available()
    return jsonify(
        {
            "status": "ok",
            "service": "hfap-risk-prediction",
            "model_available": available,
            "model_version": MODEL_VERSION if available else None,
        }
    )


@app.post("/predict")
def predict() -> Any:
    """Predict a numeric employee risk score from the cleaned feature vector.

    Request body example:
    {
      "quiz_attempt_count": 5,
      "quiz_valid_percentage_count": 5,
      "quiz_avg_percentage": 82.5,
      "quiz_best_percentage": 93,
      "quiz_latest_percentage": 88,
      "quiz_avg_time_taken": 212.5,
      "training_record_count": 3,
      "training_completed_count": 2,
      "training_completion_rate": 0.67,
      "training_avg_progress": 74,
      "phishing_data_available": false,
      "phishing_attempt_count": 0,
      "phishing_click_count": 0,
      "phishing_click_rate": 0,
      "phishing_credentials_entered_count": 0,
      "phishing_reported_count": 0
    }

    Success response example:
    {
      "predicted_risk_score": 42.7,
      "model_version": "baseline-random-forest-regression-v1"
    }
    """
    features, errors = validate_features(request.get_json(silent=True))
    if errors:
        return jsonify({"error": "invalid_features", "details": errors}), 400

    if not model_available():
        return (
            jsonify(
                {
                    "error": "model_unavailable",
                    "message": (
                        "Risk-score prediction is unavailable because the regression model has not "
                        "been trained on data with valid risk_score targets."
                    ),
                    "model_available": False,
                }
            ),
            503,
        )

    try:
        model = load_model()
        frame = pd.DataFrame([features], columns=MODEL_FEATURES)
        predicted_risk_score = float(model.predict(frame)[0])
    except Exception as error:
        app.logger.exception("Risk prediction failed")
        return jsonify({"error": "prediction_failed", "message": str(error)}), 500

    if not math.isfinite(predicted_risk_score):
        return jsonify({"error": "prediction_failed", "message": "Model returned a non-finite risk score."}), 500
    predicted_risk_score = round(min(100.0, max(0.0, predicted_risk_score)), 2)

    return jsonify(
        {
            "predicted_risk_score": predicted_risk_score,
            "model_version": MODEL_VERSION,
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("AI_SERVICE_PORT", "8000")))
