const { EventEmitter } = require("events");
const { uiTopicCatalog: topicCatalog } = require("../ros-bridge/topics");

class TopicStore extends EventEmitter {
  constructor(topics = topicCatalog) {
    super();
    this.catalog = topics;
    this.messages = new Map();
  }

  publish(topic, data, meta = {}) {
    const message = {
      topic,
      timestamp: meta.timestamp || new Date().toISOString(),
      source: meta.source || "unknown",
      data
    };
    this.messages.set(topic, message);
    this.emit("message", message);
    this.emit(topic, message);
    return message;
  }

  get(topic) {
    return this.messages.get(topic);
  }

  getData(topic, fallback = null) {
    return this.messages.get(topic)?.data || fallback;
  }

  list() {
    return this.catalog.map((item) => ({
      ...item,
      lastMessageAt: this.messages.get(item.name)?.timestamp || null
    }));
  }
}

module.exports = {
  TopicStore,
  topicCatalog
};
