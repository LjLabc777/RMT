const http = require("http");
const { WebSocket, WebSocketServer } = require("ws");
const { MockRosSource } = require("./sources/mockRosSource");
const { uiTopicCatalog } = require("./topics");

const port = Number(process.env.ROS_BRIDGE_PORT || 5180);
const host = process.env.ROS_BRIDGE_HOST || "127.0.0.1";
const path = process.env.ROS_BRIDGE_PATH || "/ros-bridge";
const mode = process.env.ROS_BRIDGE_MODE || "mock";

class RosBridgeServer {
  constructor({ source, catalog = uiTopicCatalog }) {
    this.catalog = catalog;
    this.clients = new Map();
    this.latestMessages = new Map();
    this.nextClientId = 1;
    this.source = source;

    this.httpServer = http.createServer((req, res) => {
      this.handleHttp(req, res);
    });
    this.wss = new WebSocketServer({ server: this.httpServer, path });

    this.wss.on("connection", (socket) => {
      this.handleConnection(socket);
    });
    this.source.on("topic", (message) => {
      this.publish(message);
    });
  }

  listen() {
    this.source.start();
    this.httpServer.listen(port, host, () => {
      console.log(`RMT ROS Bridge running at ws://${host}:${port}${path}`);
      console.log(`RMT ROS Bridge mode: ${mode}`);
    });
  }

  close(callback) {
    this.source.stop();
    this.wss.close(() => {
      this.httpServer.close(callback);
    });
  }

  handleHttp(req, res) {
    if (req.url === "/health") {
      this.sendJson(res, 200, {
        ok: true,
        mode,
        path,
        topics: this.catalog.map((item) => item.name),
        clients: this.clients.size
      });
      return;
    }

    if (req.url === "/catalog") {
      this.sendJson(res, 200, { topics: this.topicCatalogWithTimestamps() });
      return;
    }

    this.sendJson(res, 404, { message: "ROS bridge endpoint not found" });
  }

  sendJson(res, status, data) {
    res.writeHead(status, {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store"
    });
    res.end(JSON.stringify(data, null, 2));
  }

  handleConnection(socket) {
    const client = {
      id: this.nextClientId,
      socket,
      subscriptions: new Set()
    };
    this.nextClientId += 1;
    this.clients.set(client.id, client);

    socket.on("message", (data) => {
      this.handleClientMessage(client, data);
    });
    socket.on("close", () => {
      this.clients.delete(client.id);
    });
    socket.on("error", () => {
      this.clients.delete(client.id);
    });

    this.send(client, {
      type: "catalog",
      mode,
      topics: this.topicCatalogWithTimestamps()
    });
  }

  handleClientMessage(client, data) {
    let payload;
    try {
      payload = JSON.parse(data.toString("utf8"));
    } catch (error) {
      this.send(client, { type: "error", message: "Invalid JSON frame" });
      return;
    }

    if (payload.type === "subscribe" && Array.isArray(payload.topics)) {
      this.subscribe(client, payload.topics);
      return;
    }

    if (payload.type === "unsubscribe" && Array.isArray(payload.topics)) {
      payload.topics.forEach((topic) => client.subscriptions.delete(topic));
      this.send(client, { type: "unsubscribed", topics: payload.topics });
      return;
    }

    this.send(client, { type: "error", message: `Unsupported message type: ${payload.type || "unknown"}` });
  }

  subscribe(client, topics) {
    topics.forEach((topic) => client.subscriptions.add(topic));
    this.send(client, { type: "subscribed", topics: [...client.subscriptions] });
    client.subscriptions.forEach((topic) => {
      const message = this.latestMessages.get(topic);
      if (message) this.send(client, message);
    });
  }

  publish(message) {
    this.latestMessages.set(message.topic, message);
    this.clients.forEach((client) => {
      if (client.subscriptions.has(message.topic)) {
        this.send(client, message);
      }
    });
  }

  send(client, data) {
    if (client.socket.readyState !== WebSocket.OPEN) {
      this.clients.delete(client.id);
      return;
    }
    client.socket.send(JSON.stringify(data));
  }

  topicCatalogWithTimestamps() {
    return this.catalog.map((item) => ({
      ...item,
      lastMessageAt: this.latestMessages.get(item.name)?.timestamp || null
    }));
  }
}

if (require.main === module) {
  if (mode !== "mock") {
    console.error(`Unsupported ROS_BRIDGE_MODE=${mode}. Current implementation supports mock mode only.`);
    process.exit(1);
  }

  const bridge = new RosBridgeServer({ source: new MockRosSource() });
  bridge.listen();

  function shutdown() {
    bridge.close(() => process.exit(0));
  }

  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}

module.exports = {
  RosBridgeServer
};
