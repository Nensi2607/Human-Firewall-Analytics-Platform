import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "ml" / "train_risk_model.py"

spec = importlib.util.spec_from_file_location("train_risk_model", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TrainRiskModelBaselineTests(unittest.TestCase):
    def test_default_dataset_uses_risk_score_csv(self):
        self.assertEqual(
            module.DEFAULT_DATASET,
            ROOT
            / "ml"
            / "data"
            / "processed"
            / "employee_cybersecurity_synthetic_3000_with_risk_score.csv",
        )

    def test_model_path_matches_ai_service_default(self):
        self.assertEqual(module.DEFAULT_MODEL, ROOT / "ml" / "data" / "processed" / "risk_model.joblib")

    def test_leakage_columns_are_excluded_from_features(self):
        frame = module.pd.DataFrame(
            columns=[
                "employee_id",
                "risk_label",
                "heuristic_final_risk_score",
                "heuristic_risk_level",
                "heuristic_risk_assessment_available",
                "risk_score",
                "quiz_avg_percentage",
            ]
        )
        self.assertEqual(module.feature_columns(frame), ["quiz_avg_percentage"])

    def test_build_preprocessor_accepts_boolean_features(self):
        frame = module.pd.DataFrame({
            'quiz_avg_percentage': [80, 50, 25],
            'phishing_data_available': [True, False, True],
            'risk_score': [20.0, 50.0, 80.0],
        })
        preprocessor = module.build_preprocessor(frame.drop(columns=['risk_score']))
        self.assertIsNotNone(preprocessor)

    def test_training_reports_regression_metrics_and_score_target(self):
        frame = module.pd.DataFrame(
            {
                "employee_id": [f"employee-{index}" for index in range(50)],
                "risk_label": ["Low"] * 50,
                "heuristic_final_risk_score": [float(index) for index in range(50)],
                "heuristic_risk_level": ["Low"] * 50,
                "quiz_avg_percentage": [float(index * 2) for index in range(50)],
                "risk_score": [float(index * 2) for index in range(50)],
            }
        )
        _, report = module.train_and_evaluate(frame)

        self.assertEqual(report["target_column"], "risk_score")
        self.assertEqual(report["feature_columns"], ["quiz_avg_percentage"])
        self.assertIsInstance(report["mae"], float)
        self.assertIsInstance(report["rmse"], float)


if __name__ == "__main__":
    unittest.main()
