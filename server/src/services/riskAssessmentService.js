const RiskAssessment = require("../models/RiskAssessment");
const predictionService = require("./predictionService");

const calculateRiskAssessment = async (userId) => {
  const prediction = await predictionService.generatePredictionForUser(userId);
  const assessment = await RiskAssessment.findOneAndUpdate(
    { userId },
    {
      $set: {
        userId,
        trainingScore: null,
        quizScore: null,
        phishingScore: null,
        securityAwarenessScore: null,
        finalRiskScore: prediction.predictedRiskScore,
        riskLevel: prediction.predictedRisk,
        assessedAt: new Date(),
      },
    },
    {
      new: true,
      upsert: true,
      runValidators: true,
      setDefaultsOnInsert: true,
    }
  )
    .select(
      "userId trainingScore quizScore phishingScore securityAwarenessScore finalRiskScore riskLevel assessedAt"
    )
    .lean();

  return { assessment, prediction };
};

module.exports = { calculateRiskAssessment };
