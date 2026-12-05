const test = require("node:test");
const assert = require("node:assert/strict");
const RiskAssessment = require("../src/models/RiskAssessment");
const predictionService = require("../src/services/predictionService");
const { calculateRiskAssessment } = require("../src/services/riskAssessmentService");

test("risk assessment stores the regression score instead of recomputing a weighted formula", async () => {
  const original = {
    findOneAndUpdate: RiskAssessment.findOneAndUpdate,
    generatePredictionForUser: predictionService.generatePredictionForUser,
  };
  const userId = "employee-1";
  const prediction = {
    predictedRisk: "High",
    predictedRiskScore: 82.4,
    modelVersion: "risk-score-rf-v1",
  };
  let savedFields;

  predictionService.generatePredictionForUser = async (requestedUserId) => {
    assert.equal(requestedUserId, userId);
    return prediction;
  };
  RiskAssessment.findOneAndUpdate = (_filter, update) => {
    savedFields = update.$set;
    return {
      select() { return this; },
      lean: async () => ({ ...savedFields }),
    };
  };

  try {
    const result = await calculateRiskAssessment(userId);
    assert.equal(result.assessment.finalRiskScore, 82.4);
    assert.equal(result.assessment.riskLevel, "High");
    assert.equal(result.prediction, prediction);
    assert.equal(savedFields.securityAwarenessScore, null);
    assert.equal(savedFields.finalRiskScore, prediction.predictedRiskScore);
  } finally {
    RiskAssessment.findOneAndUpdate = original.findOneAndUpdate;
    predictionService.generatePredictionForUser = original.generatePredictionForUser;
  }
});
