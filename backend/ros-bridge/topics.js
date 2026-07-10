const uiTopics = {
  overview: "/rmt/ui/overview",
  business: "/rmt/ui/business",
  logs: "/rmt/ui/logs"
};

const uiTopicCatalog = [
  { name: uiTopics.overview, type: "rmt_msgs/Sam6dUrOverview", description: "SAM-6D/UR7e 总控台聚合快照" },
  { name: uiTopics.business, type: "rmt_msgs/Sam6dUrBusiness", description: "视觉、机械臂、路径与迁移配置聚合快照" },
  { name: uiTopics.logs, type: "rmt_msgs/Sam6dUrLogs", description: "六进程日志聚合快照" }
];

module.exports = {
  uiTopics,
  uiTopicCatalog
};
