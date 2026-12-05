const RiskAssessment = require("../models/RiskAssessment");
const AIPrediction = require("../models/AIPrediction");
const { calculateRiskAssessment } = require("../services/riskAssessmentService");
const { getEmployeeRecommendations } = require("../services/recommendationService");
const { createUserNotification } = require("../services/notificationService");

exports.getRiskAssessment = async (req, res, next) => {
	try {
		const [assessment, prediction] = await Promise.all([
			RiskAssessment.findOne({ userId: req.user._id })
				.select(
					"trainingScore quizScore phishingScore securityAwarenessScore finalRiskScore riskLevel assessedAt"
				)
				.lean(),
			AIPrediction.findOne({ userId: req.user._id })
				.select("predictedRisk predictedRiskScore modelVersion generatedAt")
				.sort({ generatedAt: -1 })
				.lean(),
		]);

		res.status(200).json({
			success: true,
			data: assessment,
			prediction,
		});
	} catch (err) {
		next(err);
	}
};

exports.calculateCurrentRiskAssessment = async (req, res, next) => {
	try {
		const previousAssessment = await RiskAssessment.findOne({
			userId: req.user._id,
		}).select("riskLevel").lean();
		const { assessment, prediction } = await calculateRiskAssessment(req.user._id);
		if (
			previousAssessment?.riskLevel &&
			assessment?.riskLevel &&
			previousAssessment.riskLevel !== assessment.riskLevel
		) {
			await createUserNotification({
				userId: req.user._id,
				title: "Risk status changed",
				message: `Your Human Risk status changed from ${previousAssessment.riskLevel} to ${assessment.riskLevel}.`,
				type: assessment.riskLevel === "High" ? "alert" : "info",
			});
		}
		const recommendations = assessment
			? await getEmployeeRecommendations(req.user)
			: [];

		res.status(200).json({
			success: true,
			data: assessment,
			recommendations,
			prediction,
		});
	} catch (err) {
		next(err);
	}
};
