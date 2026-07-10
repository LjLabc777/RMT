const { WebSocket } = require("ws");
const { uiTopics } = require("./topics");

class RosBridgeClient {
  constructor({
    url = process.env.ROS_BRIDGE_URL || "ws://127.0.0.1:5180/ros-bridge",
    topicStore,
    topics = Object.values(uiTopics),
    reconnectMs = 2000
  }) {
    this.url = url;
    this.topicStore = topicStore;
    this.topics = topics;
    this.reconnectMs = reconnectMs;
    this.socket = null;
    this.reconnectTimer = null;
    this.closedByClient = false;
  }

  start() {
    this.closedByClient = false;
    this.connect();
  }

  stop() {
    this.closedByClient = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.socket) {
      this.socket.close();
      this.socket = null;
    }
  }

  connect() {
    if (this.socket || this.closedByClient) return;
    this.socket = new WebSocket(this.url);

    this.socket.on("open", () => {
      console.log(`RMT web backend connected to ROS Bridge at ${this.url}`);
      this.socket.send(JSON.stringify({ type: "subscribe", topics: this.topics }));
    });

    this.socket.on("message", (data) => {
      this.handleMessage(data);
    });

    this.socket.on("close", () => {
      this.socket = null;
      this.scheduleReconnect();
    });

    this.socket.on("error", (error) => {
      console.error(`RMT ROS Bridge client error: ${error.message}`);
      this.socket?.close();
    });
  }

  scheduleReconnect() {
    if (this.closedByClient || this.reconnectTimer) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, this.reconnectMs);
  }

  handleMessage(data) {
    let message;
    try {
      message = JSON.parse(data.toString("utf8"));
    } catch (error) {
      return;
    }

    if (message.type === "topic" && this.topics.includes(message.topic)) {
      this.topicStore.publish(message.topic, message.data, {
        source: message.source || "ros-bridge",
        timestamp: message.timestamp
      });
    }
  }
}

module.exports = {
  RosBridgeClient
};
