const http = require("http");
const fs = require("fs");
const path = require("path");
const express = require("express");
const { TopicWebSocketBridge } = require("./bridge/topicWebSocketBridge");
const { RosBridgeClient } = require("./ros-bridge/client");
const { uiTopics } = require("./ros-bridge/topics");
const { TopicStore, topicCatalog } = require("./topics/topicStore");

const rootDir = path.resolve(__dirname, "..");
const frontendDistDir = path.join(rootDir, "frontend", "dist");
const frontendSourceDir = path.join(rootDir, "frontend");
const port = Number(process.env.PORT || 5177);
const host = process.env.HOST || "127.0.0.1";
const topicStore = new TopicStore(topicCatalog);
const app = express();

app.use(express.json({ limit: "1mb" }));
app.use((req, res, next) => {
  res.set({
    "cache-control": "no-store",
    "access-control-allow-origin": "*",
    "access-control-allow-methods": "GET,POST,OPTIONS",
    "access-control-allow-headers": "content-type"
  });
  if (req.method === "OPTIONS") {
    res.status(204).end();
    return;
  }
  next();
});

function getOverviewData() {
  return topicStore.getData(uiTopics.overview, {});
}

function getBusinessData() {
  return topicStore.getData(uiTopics.business, {});
}

function workflowCommandPayload(command, state = "RUNNING") {
  const commandMap = {
    "run-once": "g",
    "start-loop": "r",
    "stop-loop": "s",
    quit: "q"
  };
  return {
    accepted: true,
    mode: "mock",
    command: commandMap[command],
    state
  };
}

app.post("/api/login", (req, res) => {
  res.json({
    token: "mock-rmt-token",
    user: {
      name: req.body?.username || "operator",
      role: "机械臂抓取操作员"
    }
  });
});

app.get("/api/overview", (req, res) => {
  res.json(getOverviewData());
});

app.get("/api/business", (req, res) => {
  res.json(getBusinessData());
});

app.get("/api/logs", (req, res) => {
  res.json(topicStore.getData(uiTopics.logs, {}));
});

app.get("/api/topics", (req, res) => {
  res.json({ topics: topicStore.list() });
});

app.get("/api/system/status", (req, res) => {
  const overview = getOverviewData();
  res.json({
    state: overview.system?.state || "STOPPED",
    ready: Boolean(overview.system?.ready),
    message: overview.system?.message || "",
    started_at: overview.system?.startedAt || null,
    process_summary: overview.processSummary || {},
    vision_summary: overview.visionSummary || {},
    robot_summary: overview.robotSummary || {}
  });
});

app.post("/api/system/start", (req, res) => {
  const overview = getOverviewData();
  res.json({
    accepted: true,
    mode: "mock",
    state: "STARTING",
    start_order: (overview.processes || [])
      .slice()
      .sort((a, b) => a.startOrder - b.startOrder)
      .map((item) => item.id)
  });
});

app.post("/api/system/stop", (req, res) => {
  const overview = getOverviewData();
  res.json({
    accepted: true,
    mode: "mock",
    state: "STOPPING",
    stop_order: (overview.processes || [])
      .slice()
      .sort((a, b) => a.stopOrder - b.stopOrder)
      .map((item) => item.id)
  });
});

app.get("/api/processes", (req, res) => {
  res.json({ items: getOverviewData().processes || [] });
});

app.post("/api/processes/start-all", (req, res) => {
  res.json({ ok: true, mode: "mock", action: "start-all", order: [1, 2, 3, 4, 5, 6] });
});

app.post("/api/processes/stop-all", (req, res) => {
  res.json({ ok: true, mode: "mock", action: "stop-all", order: [6, 5, 4, 3, 2, 1] });
});

app.post("/api/processes/:processId/:action", (req, res, next) => {
  if (!["start", "stop", "restart"].includes(req.params.action)) {
    next();
    return;
  }
  res.json({
    ok: true,
    mode: "mock",
    processId: req.params.processId,
    action: req.params.action
  });
});

app.get("/api/processes/:processId", (req, res) => {
  const process = (getOverviewData().processes || []).find((item) => item.id === req.params.processId);
  res.status(process ? 200 : 404).json(process || { message: "Process not found" });
});

app.post("/api/processes/:processId/stdin", (req, res) => {
  const text = String(req.body?.text || "");
  const accepted = req.params.processId === "pick_place" && ["g", "r", "s", "q"].includes(text);
  res.status(accepted ? 200 : 400).json({
    accepted,
    ok: accepted,
    mode: "mock",
    process_id: req.params.processId,
    text
  });
});

app.get("/api/workflow/status", (req, res) => {
  res.json(getBusinessData().workflow || {});
});

app.post("/api/workflow/:command", (req, res, next) => {
  if (!["run-once", "start-loop", "stop-loop", "quit"].includes(req.params.command)) {
    next();
    return;
  }
  const state = req.params.command === "stop-loop" || req.params.command === "quit" ? "READY" : "RUNNING";
  res.json(workflowCommandPayload(req.params.command, state));
});

app.get("/api/vision/main", (req, res) => {
  res.json(getBusinessData().vision?.main || {});
});

app.get("/api/vision/finetune", (req, res) => {
  res.json(getBusinessData().vision?.finetune || {});
});

app.get("/api/photoneo/status", (req, res) => {
  res.json(getBusinessData().photoneo || {});
});

app.get("/api/robot/status", (req, res) => {
  const robot = getBusinessData().robot || {};
  res.json({
    ur: robot.ur || {},
    moveit: robot.moveit || {},
    controller: {
      follow_joint_trajectory: Boolean((robot.ros2?.checks || []).find((item) => item.name.includes("follow_joint_trajectory") && item.status === "ok"))
    },
    motion_config: robot.motionConfig || {}
  });
});

app.get("/api/ros2/health", (req, res) => {
  const ros2 = getBusinessData().robot?.ros2 || {};
  res.json(ros2);
});

app.get("/api/history/runs", (req, res) => {
  res.json({ items: getBusinessData().history?.runs || [] });
});

app.get("/api/history/runs/:runId", (req, res) => {
  const run = (getBusinessData().history?.runs || []).find((item) => item.runId === req.params.runId);
  res.status(run ? 200 : 404).json(run || { message: "Run not found" });
});

app.get("/api/files/records", (req, res) => {
  res.json({ items: getBusinessData().history?.files || [] });
});

app.use("/api", (req, res) => {
  res.status(404).json({ message: "API not found" });
});

const staticRoot = fs.existsSync(frontendDistDir) ? frontendDistDir : frontendSourceDir;
app.use(express.static(staticRoot));
app.use((req, res) => {
  res.sendFile(path.join(staticRoot, "index.html"));
});

app.use((error, req, res, next) => {
  if (res.headersSent) {
    next(error);
    return;
  }
  res.status(error.status || 500).json({ message: error.message });
});

const server = http.createServer(app);
new TopicWebSocketBridge({ server, topicStore });
const rosBridgeClient = new RosBridgeClient({ topicStore });
rosBridgeClient.start();

server.listen(port, host, () => {
  console.log(`RMT API running at http://${host}:${port}`);
  console.log(`RMT topic bridge running at ws://${host}:${port}/ws/topics`);
});

function shutdown() {
  rosBridgeClient.stop();
  server.close(() => process.exit(0));
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
