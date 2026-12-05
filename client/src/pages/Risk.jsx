import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  calculateRiskAssessment,
  getRiskAssessment,
} from "../services/riskAssessmentService";

const Risk = () => {
  const [assessment, setAssessment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [error, setError] = useState("");

  const loadRisk = async () => {
    try {
      const response = await getRiskAssessment();
      setAssessment(response.data);
    } catch (requestError) {
      setError(requestError.response?.data?.message || "Unable to load your risk assessment.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void Promise.resolve().then(loadRisk);
  }, []);

  const handleCalculate = async () => {
    setCalculating(true);
    setError("");
    try {
      const response = await calculateRiskAssessment();
      setAssessment(response.data);
    } catch (requestError) {
      setError(requestError.response?.data?.message || "Unable to calculate your risk assessment.");
    } finally {
      setCalculating(false);
    }
  };

  return (
    <section className="employee-dashboard-shell risk-page-shell">
      <header className="employee-dashboard-intro risk-page-header">
        <div>
          <p className="section-kicker">Personal security</p>
          <h1 className="risk-page-title">My Risk</h1>
        </div>
      </header>

      <p className="employee-dashboard-copy">
        This score is predicted from employee activity by the trained regression model.
      </p>

      {error && <p role="alert" className="mb-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {loading ? (
        <div className="state-card">
          <p className="dashboard-state">Loading risk assessment...</p>
        </div>
      ) : (
        <>
          <section className="state-card risk-overview-card">
            <div className="risk-summary-row">
              <div>
                <p className="risk-score-label">Model-predicted risk score</p>
                <p className="risk-score-value">{assessment?.finalRiskScore == null ? "N/A" : `${assessment.finalRiskScore}%`}</p>
              </div>
              <span className="security-status-pill risk-level-pill">{assessment?.riskLevel || "Awaiting activity"}</span>
            </div>

            {!assessment && (
              <p className="risk-note">No model score is available yet. Check that the regression model is trained and the AI service is running.</p>
            )}

            <button
              type="button"
              onClick={handleCalculate}
              disabled={calculating}
              className="retry-button risk-action-button"
            >
              {calculating ? "Calculating..." : "Recalculate assessment"}
            </button>
          </section>

          <p className="risk-footer-copy">
            Review your <Link to="/my/recommendations" className="auth-link">personal recommendations</Link> for suggested next steps.
          </p>
        </>
      )}
    </section>
  );
};

export default Risk;
