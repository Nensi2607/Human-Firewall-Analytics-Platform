const AIPrediction = require("../models/AIPrediction");
const aiService = require("./aiService");

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

const generatePredictionForUser = async (userId) => {
  const features = await aiService.buildFeaturesForUser(userId);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  let predictionResponse;

  try {
    predictionResponse = await fetch(`${AI_SERVICE_URL}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(features),
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timeout);
  }

  const predictionBody = await predictionResponse.json().catch(() => ({}));
  if (!predictionResponse.ok) {
    const error = new Error(
      predictionBody.message || "The ML service did not return a valid prediction."
    );
    error.statusCode = predictionResponse.status;
    error.code = predictionBody.error || "ml_prediction_failed";
    throw error;
  }

  const { predicted_risk_score: predictedRiskScore, model_version: modelVersion } = predictionBody;
  if (
    typeof predictedRiskScore !== "number" ||
    !Number.isFinite(predictedRiskScore) ||
    predictedRiskScore < 0 ||
    predictedRiskScore > 100 ||
    typeof modelVersion !== "string" ||
    !modelVersion.trim()
  ) {
    const error = new Error("The ML service returned an invalid prediction payload.");
    error.statusCode = 502;
    error.code = "invalid_prediction_payload";
    throw error;
  }

  const predictedRisk =
    predictedRiskScore <= 30 ? "Low" : predictedRiskScore <= 60 ? "Medium" : "High";

  return AIPrediction.create({
    userId,
    predictedRisk,
    predictedRiskScore,
    modelVersion,
    generatedAt: new Date(),
  });
};

module.exports = { generatePredictionForUser };
