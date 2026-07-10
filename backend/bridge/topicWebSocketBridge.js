const { WebSocket, WebSocketServer } = require("ws");

class TopicWebSocketBridge {
  constructor({ server, topicStore, path = "/ws/topics" }) {
    this.clients = new Map();
    this.nextClientId = 1;
    this.topicStore = topicStore;
    this.wss = new WebSocketServer({ server, path });

    this.wss.on("connection", (socket) => {
      this.handleConnection(socket);
    });

    topicStore.on("message", (message) => {
      this.broadcastTopic(message);
    });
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
      this.handleMessage(client, data);
    });
    socket.on("close", () => {
      this.clients.delete(client.id);
    });
    socket.on("error", () => {
      this.clients.delete(client.id);
    });

    this.send(client, {
      type: "catalog",
      topics: this.topicStore.list()
    });
  }

  handleMessage(client, data) {
    let payload;
    try {
      payload = JSON.parse(data.toString("utf8"));
    } catch (error) {
      this.send(client, { type: "error", message: "Invalid JSON frame" });
      return;
    }

    if (payload.type === "subscribe" && Array.isArray(payload.topics)) {
      client.subscriptions = new Set(payload.topics);
      this.send(client, { type: "subscribed", topics: [...client.subscriptions] });
      client.subscriptions.forEach((topic) => {
        const message = this.topicStore.get(topic);
        if (message) this.send(client, { type: "topic", ...message });
      });
    }
  }

  broadcastTopic(message) {
    this.clients.forEach((client) => {
      if (client.subscriptions.has(message.topic)) {
        this.send(client, { type: "topic", ...message });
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
}

module.exports = {
  TopicWebSocketBridge
};
