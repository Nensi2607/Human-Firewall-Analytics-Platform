const test = require("node:test");
const assert = require("node:assert/strict");
const AIPrediction = require("../src/models/AIPrediction");
const aiService = require("../src/services/aiService");
const { generatePredictionForUser } = require("../src/services/predictionService");

test("prediction service persists the regressor score and derives the legacy risk category", async () => {
  const original = {
    buildFeaturesForUser: aiService.buildFeaturesForUser,
    createPrediction: AIPrediction.create,
    fetch: global.fetch,
  };
  const featureVector = { quiz_avg_percentage: 50 };
  const userId = "employee-1";
  let savedPrediction;

  aiService.buildFeaturesForUser = async (requestedUserId) => {
    assert.equal(requestedUserId, userId);
    return featureVector;
  };
  AIPrediction.create = async (prediction) => {
    savedPrediction = prediction;
    return prediction;
  };
  global.fetch = async (_url, options) => {
    assert.deepEqual(JSON.parse(options.body), featureVector);
    return {
      ok: true,
      json: async () => ({
        predicted_risk_score: 82.4,
        model_version: "baseline-random-forest-regression-v1",
      }),
    };
  };

  try {
    const prediction = await generatePredictionForUser(userId);
    assert.equal(prediction.predictedRiskScore, 82.4);
    assert.equal(prediction.predictedRisk, "High");
    assert.equal(prediction.modelVersion, "baseline-random-forest-regression-v1");
    assert.equal(savedPrediction.confidence, undefined);
  } finally {
    aiService.buildFeaturesForUser = original.buildFeaturesForUser;
    AIPrediction.create = original.createPrediction;
    global.fetch = original.fetch;
  }
});
