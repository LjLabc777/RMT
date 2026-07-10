const { EventEmitter } = require("events");
const { buildBusiness, buildLogs, buildOverview } = require("../../topics/mockData");
const { uiTopics } = require("../topics");

class MockRosSource extends EventEmitter {
  constructor({ intervalMs = 2000 } = {}) {
    super();
    this.intervalMs = intervalMs;
    this.tick = 0;
    this.timer = null;
  }

  start() {
    if (this.timer) return;
    this.publishSnapshot();
    this.timer = setInterval(() => {
      this.publishSnapshot();
    }, this.intervalMs);
  }

  stop() {
    if (!this.timer) return;
    clearInterval(this.timer);
    this.timer = null;
  }

  publishSnapshot() {
    this.tick += 1;
    this.emit("topic", this.createMessage(uiTopics.overview, buildOverview(this.tick)));
    this.emit("topic", this.createMessage(uiTopics.business, buildBusiness(this.tick)));
    this.emit("topic", this.createMessage(uiTopics.logs, buildLogs(this.tick)));
  }

  createMessage(topic, data) {
    return {
      type: "topic",
      topic,
      timestamp: new Date().toISOString(),
      source: "mock-ros-bridge",
      data
    };
  }
}

module.exports = {
  MockRosSource
};
