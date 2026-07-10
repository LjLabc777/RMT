<template>
  <main v-if="!session.token" class="login-page">
    <section class="login-hero">
      <div class="login-copy">
        <p class="eyebrow">Robotic Manipulation Terminal</p>
        <h1>基于机器视觉的自动化生产线智能码垛系统(SAM6D-Photoneo-UR7e运行控制台)</h1>
        <p>v1:先按系统架构文档标记数据与交互，后续移植到Linux工作站时替换真实进程、文件和 ROS2 适配层。</p>
      </div>
      <form class="login-panel" @submit.prevent="login">
        <div>
          <h2>操作员登录</h2>
          <span>LOCAL MOCK ARCHITECTURE</span>
        </div>
        <label>
          <span>账号</span>
          <input v-model="loginForm.username" autocomplete="username" placeholder="operator" />
        </label>
        <label>
          <span>密码</span>
          <input v-model="loginForm.password" type="password" autocomplete="current-password" placeholder="任意 mock 密码" />
        </label>
        <p v-if="loginError" class="form-error">{{ loginError }}</p>
        <button class="primary-button wide" type="submit" :disabled="loading.login">
          {{ loading.login ? "登录中" : "进入控制台" }}
        </button>
      </form>
    </section>
  </main>

  <main v-else class="app-layout">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-mark">RMT</span>
        <div>
          <strong>抓取装配控制台</strong>
          <small>{{ session.user.role }}</small>
        </div>
      </div>
      <nav class="nav-list">
        <button
          v-for="item in navItems"
          :key="item.key"
          type="button"
          :class="{ active: activePage === item.key }"
          @click="activePage = item.key"
        >
          <span>{{ item.icon }}</span>
          {{ item.label }}
        </button>
      </nav>
      <button class="ghost-button" type="button" @click="logout">退出登录</button>
    </aside>

    <section class="workspace">
      <header class="topbar">
        <div>
          <p class="eyebrow">RMT / {{ currentPageTitle }}</p>
          <h1>{{ currentPageTitle }}</h1>
        </div>
        <div class="topbar-actions">
          <span :class="['status-chip', systemStateClass]">{{ overview.system.state }}</span>
          <span :class="['status-chip', bridgeStatusClass]">WS {{ bridgeState }}</span>
          <span class="status-chip active">{{ overview.mode }}</span>
          <button class="icon-button" type="button" title="刷新数据" @click="refreshAll">R</button>
        </div>
      </header>

      <section v-if="activePage === 'control'" class="page-grid control-grid-page">
        <article class="panel status-band">
          <div class="status-card">
            <span>系统总状态</span>
            <strong>{{ overview.system.state }}</strong>
            <small>{{ overview.system.message }}</small>
          </div>
          <div class="status-card">
            <span>机器人 IP</span>
            <strong>{{ overview.system.robotIp }}</strong>
            <small>UR7e / ROS2 Humble</small>
          </div>
          <div class="status-card">
            <span>相机设备</span>
            <strong>{{ overview.system.cameraDeviceId }}</strong>
            <small>Photoneo / PhoXi</small>
          </div>
          <div class="status-card">
            <span>Workflow</span>
            <strong>{{ overview.system.workflowMode }}</strong>
            <small>loop={{ overview.system.loop }}</small>
          </div>
          <div class="status-card">
            <span>最近错误</span>
            <strong>{{ overview.system.recentError || "无" }}</strong>
            <small>{{ formatTime(overview.system.currentTime) }}</small>
          </div>
        </article>

        <article class="panel process-overview-panel">
          <div class="panel-heading">
            <h2>6 个进程状态</h2>
            <span class="muted">start 01-06 / stop 06-01</span>
          </div>
          <div class="process-grid-inline">
            <div v-for="process in sortedProcesses" :key="process.id" class="process-card compact">
              <div class="process-title">
                <i :class="['state-dot', process.health]"></i>
                <strong>{{ process.startOrder }}. {{ process.displayName }}</strong>
                <span>{{ process.state }}</span>
              </div>
              <div class="mini-metrics">
                <span>PID {{ process.pid }}</span>
                <span>{{ process.uptime }}</span>
                <span>exit {{ process.exitCode ?? "null" }}</span>
              </div>
              <p>{{ process.lastLogLines?.[0] }}</p>
              <div class="card-actions">
                <button type="button" @click="sendProcessAction(process.id, 'start')">启动</button>
                <button type="button" @click="sendProcessAction(process.id, 'restart')">重启</button>
                <button type="button" @click="sendProcessAction(process.id, 'stop')">停止</button>
              </div>
            </div>
          </div>
        </article>

        <article class="panel run-panel">
          <div class="panel-heading">
            <h2>运行控制</h2>
            <span class="muted">启动系统不等于机器人运动</span>
          </div>
          <div class="workflow-summary">
            <span>当前阶段</span>
            <strong>{{ business.workflow.currentStage }}</strong>
            <small>第 6 进程 stdin: g/r/s/q</small>
          </div>
          <div class="command-grid">
            <button class="primary-button" type="button" @click="postAction('/api/system/start')">启动系统</button>
            <button class="secondary-button" type="button" @click="postAction('/api/system/stop')">停止系统</button>
            <button
              v-for="control in business.workflow.controls"
              :key="control.id"
              type="button"
              :disabled="!control.enabled"
              :class="control.id === 'quit' ? 'danger-button' : 'secondary-button'"
              @click="postAction(control.endpoint)"
            >
              {{ control.label }} {{ control.command }}
            </button>
          </div>
          <p v-if="commandNotice" class="command-notice">{{ commandNotice }}</p>
        </article>

        <article class="panel vision-summary-panel">
          <div class="panel-heading">
            <h2>核心视觉摘要</h2>
            <span class="muted">共享 JSON</span>
          </div>
          <SummaryTarget title="主视觉" :target="business.vision.main" />
          <SummaryTarget title="微调视觉" :target="business.vision.finetune" />
        </article>

        <article class="panel log-summary-panel">
          <div class="panel-heading">
            <h2>关键日志摘要</h2>
            <span class="muted">最近 5 行</span>
          </div>
          <div class="log-stack">
            <div v-for="log in overview.keyLogs" :key="`${log.time}-${log.message}`" class="log-mini-row">
              <span :class="['level', log.level]">{{ log.level }}</span>
              <strong>{{ log.source }}</strong>
              <em>{{ log.message }}</em>
            </div>
          </div>
        </article>

        <article class="panel chart-panel">
          <div class="panel-heading">
            <h2>耗时趋势</h2>
            <span class="muted">mock topic / 后续接日志解析</span>
          </div>
          <BaseChart :option="overviewChartOption" />
        </article>
      </section>

      <section v-else-if="activePage === 'vision'" class="page-grid vision-grid">
        <article class="panel camera-preview-panel">
          <div class="panel-heading">
            <h2>两个物理相机最新帧</h2>
            <span class="muted">上方是相机画面；下方是算法位姿结果</span>
          </div>
          <div class="preview-grid">
            <FramePreview stage="main" :dir="business.photoneo.mainDir" />
            <FramePreview stage="finetune" :dir="business.photoneo.finetuneDir" />
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>相机采集状态</h2>
            <span class="status-chip ok">2 cameras</span>
          </div>
          <div class="kv-grid">
            <div><span>采集桥</span><strong>{{ business.photoneo.bridgeProcessId }}</strong></div>
            <div><span>最近动作</span><strong>{{ business.photoneo.lastResponse.action }}</strong></div>
            <div><span>请求 ID</span><strong>{{ business.photoneo.lastResponse.requestId }}</strong></div>
            <div><span>最新 scan</span><strong>{{ business.photoneo.lastResponse.scanIndex }}</strong></div>
          </div>
          <div class="directory-grid">
            <DirectoryCard title="全景相机采集目录" :dir="business.photoneo.mainDir" />
            <DirectoryCard title="微调相机采集目录" :dir="business.photoneo.finetuneDir" />
          </div>
          <div class="path-list compact-paths">
            <div><span>request JSON</span><strong>{{ business.photoneo.requestJson }}</strong></div>
            <div><span>response JSON</span><strong>{{ business.photoneo.responseJson }}</strong></div>
          </div>
        </article>

        <VisionPosePanel title="主视觉位姿结果（算法输出）" :target="business.vision.main" />
        <VisionPosePanel title="微调位姿结果（算法输出）" :target="business.vision.finetune" />

        <article class="panel paths-panel">
          <div class="panel-heading">
            <h2>共享文件与图像接口标记</h2>
            <span class="muted">相机采集文件和算法 JSON 分开管理</span>
          </div>
          <div class="path-list">
            <div v-for="(value, key) in business.sharedPaths" :key="key">
              <span>{{ key }}</span>
              <strong>{{ value }}</strong>
            </div>
          </div>
        </article>
      </section>

      <section v-else-if="activePage === 'robot'" class="page-grid robot-grid">
        <article class="panel robot-panel">
          <div class="panel-heading">
            <h2>UR 连接状态</h2>
            <span class="status-chip ok">{{ business.robot.ur.ip }}</span>
          </div>
          <div class="robot-visual">
            <div class="robot-base"></div>
            <div class="robot-arm arm-one"></div>
            <div class="robot-arm arm-two"></div>
            <div class="robot-gripper"></div>
          </div>
          <div class="kv-grid">
            <div><span>型号</span><strong>{{ business.robot.ur.type }}</strong></div>
            <div><span>driver</span><strong>{{ yesNo(business.robot.ur.driverRunning) }}</strong></div>
            <div><span>joint_states</span><strong>{{ yesNo(business.robot.ur.jointStates) }}</strong></div>
            <div><span>标定文件</span><strong>{{ business.robot.ur.calibrationFile }}</strong></div>
          </div>
          <div class="joint-row">
            <span v-for="joint in business.robot.ur.joints" :key="joint.name">{{ joint.name }} {{ joint.deg }}deg</span>
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>ROS2 健康检查</h2>
            <span class="muted">CLI mock / 后续可换 rclpy</span>
          </div>
          <div class="topic-list">
            <div v-for="check in business.robot.ros2.checks" :key="check.name" class="topic-row">
              <span>{{ check.name }}</span>
              <strong>{{ check.type }}</strong>
              <small>{{ check.ageMs }}ms</small>
            </div>
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>MoveIt 状态</h2>
            <span :class="['status-chip', statusChipClass(business.robot.moveit.running ? 'ok' : 'error')]">
              {{ business.robot.moveit.running ? "online" : "offline" }}
            </span>
          </div>
          <div class="kv-grid">
            <div><span>group</span><strong>{{ business.robot.moveit.group }}</strong></div>
            <div><span>planning frame</span><strong>{{ business.robot.moveit.planningFrame }}</strong></div>
            <div><span>eef link</span><strong>{{ business.robot.moveit.eefLink }}</strong></div>
            <div><span>RViz</span><strong>{{ yesNo(business.robot.moveit.rviz) }}</strong></div>
          </div>
          <div class="tag-list large">
            <span>{{ business.robot.moveit.lastPlan }}</span>
            <span>execute: {{ business.robot.moveit.lastExecute }}</span>
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>当前运动配置</h2>
            <span class="muted">来自 YAML/启动参数</span>
          </div>
          <div class="path-list">
            <div v-for="(value, key) in business.robot.motionConfig" :key="key">
              <span>{{ key }}</span>
              <strong>{{ value }}</strong>
            </div>
          </div>
        </article>
      </section>

      <section v-else class="page-grid logs-history-grid">
        <article class="panel log-panel">
          <div class="panel-heading">
            <h2>实时日志</h2>
            <div class="filter-bar">
              <div class="segmented-control">
                <button
                  v-for="level in logs.filters"
                  :key="level"
                  type="button"
                  :class="{ active: logFilter === level }"
                  @click="logFilter = level"
                >
                  {{ level }}
                </button>
              </div>
              <select v-model="processFilter">
                <option v-for="process in logs.processFilters" :key="process" :value="process">{{ process }}</option>
              </select>
              <input v-model="logQuery" placeholder="关键词" />
            </div>
          </div>
          <div class="log-table">
            <div class="log-row header">
              <span>时间</span>
              <span>级别</span>
              <span>进程</span>
              <span>消息</span>
            </div>
            <div v-for="log in filteredLogs" :key="`${log.time}-${log.source}-${log.message}`" class="log-row">
              <span>{{ log.time }}</span>
              <span :class="['level', log.level]">{{ log.level }}</span>
              <span>{{ log.source }}</span>
              <span>{{ log.message }}</span>
            </div>
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>运行历史</h2>
            <span class="muted">HistoryRecorder mock</span>
          </div>
          <div class="history-list">
            <div v-for="run in business.history.runs" :key="run.runId" class="history-row">
              <div>
                <strong>{{ run.runId }}</strong>
                <span>{{ run.startedAt }} -> {{ run.endedAt }}</span>
              </div>
              <span :class="['status-chip', statusChipClass(run.result === 'success' ? 'ok' : 'error')]">{{ run.result }}</span>
              <small>{{ run.failedStage || `${run.durationS}s` }}</small>
              <em>{{ run.errorSummary || "main selected, execution completed" }}</em>
            </div>
          </div>
        </article>

        <article class="panel">
          <div class="panel-heading">
            <h2>文件记录</h2>
            <span class="muted">CSV / JSONL / JSON snapshot</span>
          </div>
          <div class="file-list">
            <div v-for="file in business.history.files" :key="file.path" class="file-row">
              <div>
                <strong>{{ file.name }}</strong>
                <span>{{ file.path }}</span>
              </div>
              <small>{{ file.type }}</small>
              <small>{{ file.sizeKb }}KB</small>
              <small>{{ file.updatedAt }}</small>
            </div>
          </div>
        </article>
      </section>
    </section>
  </main>
</template>

<script setup>
import { computed, defineComponent, h, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import BaseChart from "./components/BaseChart.vue";

const uiTopics = {
  overview: "/rmt/ui/overview",
  business: "/rmt/ui/business",
  logs: "/rmt/ui/logs"
};

const navItems = [
  { key: "control", label: "运行总控", icon: "01" },
  { key: "vision", label: "视觉与位姿", icon: "02" },
  { key: "robot", label: "机械臂状态", icon: "03" },
  { key: "logs", label: "日志与历史", icon: "04" }
];

const emptyOverview = {
  mode: "local_mock_architecture_v2",
  system: {},
  processSummary: {},
  visionSummary: {},
  robotSummary: {},
  workflow: {},
  processes: [],
  keyLogs: [],
  trend: { labels: [], visionLatencyMs: [], finetuneLatencyMs: [], moveitPlanMs: [], cycleSec: [] }
};

const emptyBusiness = {
  sharedPaths: {},
  photoneo: {
    lastResponse: {},
    timingMs: {},
    mainDir: {},
    finetuneDir: {}
  },
  vision: {
    main: { pose: { position: {}, quaternion: {} }, diagnostics: [], teaserpp: {} },
    finetune: { pose: { position: {}, quaternion: {} }, diagnostics: [], teaserpp: {} }
  },
  robot: {
    ur: { joints: [], tcp: {} },
    ros2: { checks: [] },
    moveit: {},
    motionConfig: {}
  },
  workflow: { controls: [], stages: [] },
  history: { runs: [], files: [] },
  migration: { configKeys: [], backendModules: [] }
};

const session = reactive({
  token: localStorage.getItem("rmt-token") || "",
  user: JSON.parse(localStorage.getItem("rmt-user") || "{\"role\":\"机械臂抓取操作员\"}")
});
const loginForm = reactive({ username: "operator", password: "" });
const loading = reactive({ login: false, data: false });
const loginError = ref("");
const activePage = ref("control");
const logFilter = ref("all");
const processFilter = ref("all");
const logQuery = ref("");
const bridgeState = ref("offline");
const commandNotice = ref("");
const overview = reactive(cloneData(emptyOverview));
const business = reactive(cloneData(emptyBusiness));
const logs = reactive({ filters: ["all", "info", "warn", "error"], processFilters: ["all"], logs: [] });
let topicSocket = null;
let reconnectTimer = null;
let bridgeClosedByClient = false;

const currentPageTitle = computed(() => navItems.find((item) => item.key === activePage.value)?.label || "运行总控");
const sortedProcesses = computed(() => [...overview.processes].sort((a, b) => Number(a.startOrder) - Number(b.startOrder)));
const systemStateClass = computed(() => statusChipClass(overview.system.state));
const bridgeStatusClass = computed(() => {
  if (bridgeState.value === "online") return "ok";
  if (bridgeState.value === "connecting") return "active";
  return "warning";
});
const filteredLogs = computed(() => {
  const query = logQuery.value.trim().toLowerCase();
  return logs.logs.filter((log) => {
    const levelOk = logFilter.value === "all" || log.level === logFilter.value;
    const processOk = processFilter.value === "all" || log.processId === processFilter.value;
    const queryOk = !query || `${log.source} ${log.message}`.toLowerCase().includes(query);
    return levelOk && processOk && queryOk;
  });
});

const overviewChartOption = computed(() => ({
  animation: false,
  color: ["#176b7d", "#5a7d38", "#d49324", "#8a4c9e"],
  tooltip: { trigger: "axis" },
  legend: { top: 0, textStyle: { color: "#52616f" } },
  grid: { left: 42, right: 26, top: 44, bottom: 30 },
  xAxis: { type: "category", data: overview.trend.labels },
  yAxis: [
    { type: "value", name: "ms" },
    { type: "value", name: "s" }
  ],
  series: [
    { name: "主视觉", type: "line", smooth: true, data: overview.trend.visionLatencyMs },
    { name: "微调视觉", type: "line", smooth: true, data: overview.trend.finetuneLatencyMs },
    { name: "MoveIt", type: "line", smooth: true, data: overview.trend.moveitPlanMs },
    { name: "节拍", type: "bar", yAxisIndex: 1, data: overview.trend.cycleSec }
  ]
}));

const SummaryTarget = defineComponent({
  props: {
    title: { type: String, required: true },
    target: { type: Object, required: true }
  },
  setup(props) {
    return () =>
      h("div", { class: "summary-target" }, [
        h("div", [h("strong", props.title), h("span", props.target.path || "")]),
        h("span", { class: ["status-chip", props.target.selected ? "ok" : "active"] }, props.target.selected ? "selected" : "not selected"),
        h("small", `age ${props.target.ageS || 0}s / frame ${props.target.frameId || "--"}`),
        h("em", props.target.failureReason || `score ${props.target.score} / coverage ${props.target.coverage}`)
      ]);
  }
});

const DirectoryCard = defineComponent({
  props: {
    title: { type: String, required: true },
    dir: { type: Object, required: true }
  },
  setup(props) {
    return () =>
      h("div", { class: "directory-card" }, [
        h("strong", props.title),
        h("span", props.dir.path || ""),
        h("div", { class: "mini-metrics" }, [
          h("span", `scan ${props.dir.latestScan || "--"}`),
          h("span", `${props.dir.scanCount || 0} frames`),
          h("span", `${props.dir.cacheMb || 0}MB`)
        ]),
        h("small", props.dir.latestTexture || ""),
        h("small", props.dir.latestDepth || "")
      ]);
  }
});

const FramePreview = defineComponent({
  props: {
    stage: { type: String, required: true },
    dir: { type: Object, required: true }
  },
  setup(props) {
    return () =>
      h("div", { class: ["frame-preview", props.stage] }, [
        h("div", { class: "frame-toolbar" }, [
          h("div", [h("strong", props.dir.preview?.title || "相机预览"), h("span", props.dir.preview?.mode || "latest_frame")]),
          h("span", { class: ["status-chip", props.dir.exists ? "ok" : "warning"] }, props.dir.exists ? "online" : "missing")
        ]),
        h("div", { class: "frame-canvas" }, [
          props.dir.preview?.textureUrl
            ? h("img", { src: props.dir.preview.textureUrl, alt: props.dir.latestTexture || "" })
            : h("div", { class: "mock-frame" }, [
                h("div", { class: "mock-object" }),
                h("div", { class: "mock-depth-ruler" }),
                h("span", props.stage === "main" ? "MAIN" : "FINETUNE")
              ]),
          h("div", { class: "frame-overlay" }, props.dir.preview?.overlay || "")
        ]),
        h("div", { class: "frame-meta" }, [
          h("span", `scan ${props.dir.latestScan || "--"}`),
          h("span", props.dir.latestTexture || "no texture"),
          h("span", props.dir.latestDepth || "no depth"),
          h("span", props.dir.preview?.resolution || "--")
        ])
      ]);
  }
});

const VisionPosePanel = defineComponent({
  props: {
    title: { type: String, required: true },
    target: { type: Object, required: true }
  },
  setup(props) {
    const poseText = (pose) => {
      const p = pose?.position || {};
      const q = pose?.quaternion || {};
      return `p=[${num(p.x)}, ${num(p.y)}, ${num(p.z)}] q=[${num(q.x)}, ${num(q.y)}, ${num(q.z)}, ${num(q.w)}]`;
    };
    return () =>
      h("article", { class: "panel target-panel" }, [
        h("div", { class: "panel-heading" }, [
          h("div", [h("h2", props.title), h("span", { class: "muted" }, props.target.path || "")]),
          h("span", { class: ["status-chip", props.target.selected ? "ok" : "active"] }, props.target.selected ? "selected" : "not selected")
        ]),
        h("div", { class: "kv-grid" }, [
          h("div", [h("span", "exists"), h("strong", yesNo(props.target.exists))]),
          h("div", [h("span", "fresh"), h("strong", yesNo(props.target.fresh))]),
          h("div", [h("span", "score"), h("strong", props.target.score ?? 0)]),
          h("div", [h("span", "coverage"), h("strong", props.target.coverage ?? 0)])
        ]),
        h("div", { class: "pose-box" }, [h("span", "pose_base"), h("strong", poseText(props.target.pose))]),
        props.target.teaserpp
          ? h("div", { class: "tag-list" }, [
              h("span", `TEASER++ ${props.target.teaserpp.accepted ? "accepted" : "not accepted"}`),
              h("span", `inliers ${props.target.teaserpp.inliers ?? 0}`),
              h("span", `dt ${props.target.translationDeltaM ?? 0}m`),
              h("span", `rot ${props.target.rotationDeltaDeg ?? 0}deg`)
            ])
          : null,
        h("p", { class: "reason-line" }, props.target.failureReason || "pose_base valid"),
        h("div", { class: "tag-list" }, (props.target.diagnostics || []).map((item) => h("span", { key: item }, item)))
      ]);
  }
});

async function apiFetch(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "content-type": "application/json", ...(options.headers || {}) }
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function cloneData(data) {
  return JSON.parse(JSON.stringify(data));
}

function assignReactive(target, source) {
  Object.keys(target).forEach((key) => delete target[key]);
  Object.assign(target, source);
}

function statusChipClass(status) {
  const normalized = String(status || "").toLowerCase();
  if (["ok", "healthy", "running", "online", "ready", "success"].includes(normalized)) return "ok";
  if (["warn", "warning", "degraded", "active", "skipped", "starting", "stopping"].includes(normalized)) return "active";
  return "warning";
}

function yesNo(value) {
  return value ? "yes" : "no";
}

function num(value) {
  return Number(value || 0).toFixed(4);
}

function formatTime(value) {
  if (!value) return "--";
  return String(value).replace("T", " ").slice(0, 19);
}

function topicBridgeUrl() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/topics`;
}

function connectTopicBridge() {
  if (!session.token || topicSocket) return;
  bridgeClosedByClient = false;
  bridgeState.value = "connecting";
  topicSocket = new WebSocket(topicBridgeUrl());
  topicSocket.addEventListener("open", () => {
    bridgeState.value = "online";
    topicSocket.send(JSON.stringify({ type: "subscribe", topics: Object.values(uiTopics) }));
  });
  topicSocket.addEventListener("message", (event) => {
    let message;
    try {
      message = JSON.parse(event.data);
    } catch (error) {
      return;
    }
    applyTopicMessage(message);
  });
  topicSocket.addEventListener("close", () => {
    topicSocket = null;
    bridgeState.value = "offline";
    if (!bridgeClosedByClient) scheduleBridgeReconnect();
  });
  topicSocket.addEventListener("error", () => {
    bridgeState.value = "offline";
    topicSocket?.close();
  });
}

function scheduleBridgeReconnect() {
  if (!session.token || reconnectTimer) return;
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = null;
    connectTopicBridge();
  }, 2000);
}

function disconnectTopicBridge() {
  if (reconnectTimer) {
    window.clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (topicSocket) {
    const socket = topicSocket;
    topicSocket = null;
    bridgeClosedByClient = true;
    socket.close();
  }
  bridgeState.value = "offline";
}

function applyTopicMessage(message) {
  if (message.type !== "topic") return;
  if (message.topic === uiTopics.overview) {
    assignReactive(overview, message.data);
  } else if (message.topic === uiTopics.business) {
    assignReactive(business, message.data);
  } else if (message.topic === uiTopics.logs) {
    assignReactive(logs, message.data);
  }
}

async function login() {
  loginError.value = "";
  loading.login = true;
  try {
    const result = await apiFetch("/api/login", { method: "POST", body: JSON.stringify(loginForm) });
    session.token = result.token;
    session.user = result.user;
    localStorage.setItem("rmt-token", result.token);
    localStorage.setItem("rmt-user", JSON.stringify(result.user));
    await refreshAll();
    connectTopicBridge();
  } catch (error) {
    loginError.value = "登录失败，请检查后端服务是否启动";
  } finally {
    loading.login = false;
  }
}

function logout() {
  session.token = "";
  disconnectTopicBridge();
  localStorage.removeItem("rmt-token");
  localStorage.removeItem("rmt-user");
}

async function refreshAll() {
  loading.data = true;
  try {
    const [overviewData, businessData, logData] = await Promise.all([
      apiFetch("/api/overview"),
      apiFetch("/api/business"),
      apiFetch("/api/logs")
    ]);
    assignReactive(overview, overviewData);
    assignReactive(business, businessData);
    assignReactive(logs, logData);
  } finally {
    loading.data = false;
  }
}

async function postAction(path) {
  const result = await apiFetch(path, { method: "POST", body: "{}" });
  commandNotice.value = `mock accepted: ${result.command || result.state || result.action || path}`;
}

async function sendProcessAction(processId, action) {
  const result = await apiFetch(`/api/processes/${processId}/${action}`, { method: "POST", body: "{}" });
  commandNotice.value = `mock accepted: ${result.processId} ${result.action}`;
}

onMounted(() => {
  if (session.token) {
    refreshAll().finally(connectTopicBridge);
  }
});

onBeforeUnmount(() => {
  disconnectTopicBridge();
});
</script>
