const dns = require("dns");
dns.setServers(["8.8.8.8", "1.1.1.1"]);

require("dotenv").config();

const app = require("./app");
const connectDB = require("./config/database");
const logger = require("./utils/logger");
const initializeCollections = require("./utils/initializeCollections");
const { verifyTransporter } = require("./services/emailService");

const PORT = process.env.PORT || 5000;

// Connect Database
// Connect Database and initialize collections
const startServer = async () => {
  await connectDB();
  await initializeCollections();
  await verifyTransporter();

  // Start Server
  app.listen(PORT, "0.0.0.0", () => {
    logger.success(`Server running on port ${PORT}`);
  });
};

startServer();