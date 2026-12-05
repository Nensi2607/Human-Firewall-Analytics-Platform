const test = require("node:test");
const assert = require("node:assert/strict");
const User = require("../src/models/User");
const Department = require("../src/models/Department");
const Training = require("../src/models/Training");
const TrainingProgress = require("../src/models/TrainingProgress");
const PhishingCampaign = require("../src/models/PhishingCampaign");
const AIPrediction = require("../src/models/AIPrediction");
const { getAdminDashboard } = require("../src/controllers/dashboardController");

test("admin dashboard summarizes latest regression scores and their risk categories", async () => {
  const original = {
    userCountDocuments: User.countDocuments,
    departmentCountDocuments: Department.countDocuments,
    trainingCountDocuments: Training.countDocuments,
    trainingProgressCountDocuments: TrainingProgress.countDocuments,
    campaignCountDocuments: PhishingCampaign.countDocuments,
    predictionAggregate: AIPrediction.aggregate,
  };
  User.countDocuments = async ({ role, status }) => {
    if (role === "admin") return 2;
    if (status === "active") return 8;
    if (status === "inactive") return 2;
    return 10;
  };
  Department.countDocuments = async () => 3;
  Training.countDocuments = async () => 4;
  TrainingProgress.countDocuments = async () => 12;
  PhishingCampaign.countDocuments = async () => 5;
  AIPrediction.aggregate = async (pipeline) => {
    assert.deepEqual(pipeline[0].$match, {
      predictedRiskScore: { $gte: 0, $lte: 100 },
    });
    assert.equal(pipeline[2].$group.riskScore.$first, "$predictedRiskScore");
    return [{
      averageRiskScore: 51.6,
      scoredEmployees: 4,
      lowRiskEmployees: 1,
      mediumRiskEmployees: 2,
      highRiskEmployees: 1,
    }];
  };

  const response = {
    statusCode: null,
    body: null,
    status(code) { this.statusCode = code; return this; },
    json(body) { this.body = body; return this; },
  };
  try {
    await getAdminDashboard({}, response, (error) => { throw error; });
    assert.equal(response.statusCode, 200);
    assert.equal(response.body.data.averageRiskScore, 52);
    assert.equal(response.body.data.averageRiskLevel, "Medium");
    assert.equal(response.body.data.scoredEmployees, 4);
    assert.equal(response.body.data.lowRiskEmployees, 1);
    assert.equal(response.body.data.mediumRiskEmployees, 2);
    assert.equal(response.body.data.highRiskEmployees, 1);
  } finally {
    User.countDocuments = original.userCountDocuments;
    Department.countDocuments = original.departmentCountDocuments;
    Training.countDocuments = original.trainingCountDocuments;
    TrainingProgress.countDocuments = original.trainingProgressCountDocuments;
    PhishingCampaign.countDocuments = original.campaignCountDocuments;
    AIPrediction.aggregate = original.predictionAggregate;
  }
});
