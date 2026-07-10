const timelineLabels = ["09:20", "09:21", "09:22", "09:23", "09:24", "09:25", "09:26"];

const sharedPaths = {
  manifestDevPath: "/home/lijialin/RMT-UI-guide/sam6d_ur_ui_bundle/process_manifest.yaml",
  bundleServerPath: "/home/server/sam6d_ur_ui_bundle",
  sam6dServerPath: "/home/server/zzj/RMT/SAM-6D",
  rosWorkspaceServerPath: "/home/server/ros2_ws",
  photoneoRequestJson: "/tmp/photoneo_trigger_request.json",
  photoneoResponseJson: "/tmp/photoneo_trigger_response.json",
  mainTargetJson: "/tmp/grasp_target.json",
  finetuneTargetJson: "/tmp/grasp_target_finetune.json",
  mainPhotoneoDir: "/dev/shm/photoneo_data",
  finetunePhotoneoDir: "/dev/shm/photoneo_data_finetune",
  poseYaml: "/home/server/ros2_ws/src/sam6d_ur_ros2_pick_place/sam6d_ur_ros2_pick_place/start_end_pose_finetune_example.yaml",
  visionCorrectionLog: "/home/server/ros2_ws/src/sam6d_ur_ros2_pick_place/sam6d_ur_ros2_pick_place/vision_correction_log.jsonl",
  finetuneObservationCsv: "/home/server/ros2_ws/src/sam6d_ur_ros2_pick_place/sam6d_ur_ros2_pick_place/finetune_expected_pose_observations.csv"
};

const processTemplate = [
  {
    id: "photoneo_bridge",
    title: "Photoneo trigger bridge",
    displayName: "Photoneo 触发桥",
    script: "scripts/01_photoneo_trigger_bridge.sh",
    cwd: "$HOME/zzj/RMT/SAM-6D",
    startOrder: 1,
    stopOrder: 6,
    role: "连接 PhoXi/Photoneo 相机，响应采集请求，写入 scan 文件",
    state: "running",
    health: "ok",
    pid: 31842,
    exitCode: null,
    allowStdin: false,
    healthChecks: ["response_json", "main_scan_dir", "finetune_scan_dir"],
    lastLogLines: ["[PhoXi] connected device=DHV-105", "[PhoXi] free run on start: status=ok", "[PhoXi] saved request=mock-main total=96.4ms"]
  },
  {
    id: "main_vision",
    title: "Main SAM-6D vision",
    displayName: "主视觉 SAM-6D",
    script: "scripts/02_main_vision_sam6d.sh",
    cwd: "$HOME/zzj/RMT/SAM-6D",
    startOrder: 2,
    stopOrder: 5,
    role: "读取主相机图像，生成 /tmp/grasp_target.json",
    state: "running",
    health: "ok",
    pid: 31906,
    exitCode: null,
    allowStdin: false,
    healthChecks: ["target_json_mtime", "selected_true", "pose_base_valid"],
    lastLogLines: ["[POSE_DEBUG] selected by auto coverage", "target_idx=0 base_z=0.0528m", "wrote /tmp/grasp_target.json"]
  },
  {
    id: "finetune_vision",
    title: "Fine-tune SAM-6D + TEASER++",
    displayName: "微调视觉",
    script: "scripts/03_finetune_vision_sam6d_teaserpp.sh",
    cwd: "$HOME/zzj/RMT/SAM-6D",
    startOrder: 3,
    stopOrder: 4,
    role: "读取微调图像，输出 TEASER++ refined pose",
    state: "running",
    health: "degraded",
    pid: 31972,
    exitCode: null,
    allowStdin: false,
    healthChecks: ["finetune_json_mtime", "teaserpp.accepted", "refined_pose"],
    lastLogLines: ["waiting for /dev/shm/photoneo_data_finetune scan", "[POSE_DEBUG] pem_not_run_this_frame", "degraded: current workflow may skip S5F"]
  },
  {
    id: "ur_driver",
    title: "UR ROS2 driver",
    displayName: "UR7e Driver",
    script: "scripts/04_ur_robot_driver.sh",
    cwd: "$HOME",
    startOrder: 4,
    stopOrder: 3,
    role: "连接 UR7e 10.1.60.69，启动 ros2_control",
    state: "running",
    health: "ok",
    pid: 32024,
    exitCode: null,
    allowStdin: false,
    healthChecks: ["/joint_states", "/scaled_joint_trajectory_controller/follow_joint_trajectory"],
    lastLogLines: ["robot_ip=10.1.60.69", "controller active", "/joint_states publishing"]
  },
  {
    id: "ur_moveit",
    title: "UR MoveIt",
    displayName: "MoveIt",
    script: "scripts/05_ur_moveit.sh",
    cwd: "$HOME",
    startOrder: 5,
    stopOrder: 2,
    role: "启动 MoveIt 规划和执行能力",
    state: "running",
    health: "ok",
    pid: 32131,
    exitCode: null,
    allowStdin: false,
    healthChecks: ["/compute_cartesian_path", "/execute_trajectory"],
    lastLogLines: ["move_group ready", "/compute_cartesian_path available", "/execute_trajectory available"]
  },
  {
    id: "pick_place",
    title: "Pick-place workflow",
    displayName: "抓取装配主流程",
    script: "scripts/06_pick_place_cartesian.sh",
    cwd: "$HOME/ros2_ws/src/sam6d_ur_ros2_pick_place/sam6d_ur_ros2_pick_place",
    startOrder: 6,
    stopOrder: 1,
    role: "读取视觉 JSON，触发相机，规划并执行抓取/装配",
    state: "running",
    health: "ok",
    pid: 32204,
    exitCode: null,
    allowStdin: true,
    stdinWhitelist: ["g", "r", "s", "q"],
    healthChecks: ["process_running", "pose_yaml_exists", "waiting_for_keyboard"],
    lastLogLines: ["[DONE] pick&place finished", "waiting input: g run once, r loop, s stop, q quit", "[WORKFLOW] mode=main_only_realsense_yolo_seg_servo_gate"]
  }
];

function isoAt(secondsAgo) {
  return new Date(Date.now() - secondsAgo * 1000).toISOString();
}

function uptime(baseSeconds, tick) {
  const total = baseSeconds + tick * 2;
  const h = String(Math.floor(total / 3600)).padStart(2, "0");
  const m = String(Math.floor((total % 3600) / 60)).padStart(2, "0");
  const s = String(total % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

function buildProcesses(tick = 1) {
  return processTemplate.map((item) => ({
    ...item,
    uptime: uptime(4300 - item.startOrder * 90, tick),
    uptimeS: 4300 - item.startOrder * 90 + tick * 2,
    cpu: Math.round(14 + ((tick + item.startOrder * 9) % 36)),
    memory: Math.round(30 + ((tick + item.startOrder * 6) % 30))
  }));
}

function buildVision(tick = 1) {
  const mainFrame = 1842 + tick;
  return {
    main: {
      kind: "main",
      title: "主视觉目标",
      processId: "main_vision",
      path: sharedPaths.mainTargetJson,
      exists: true,
      parseOk: true,
      mtime: isoAt(1.4 + (tick % 3) * 0.4),
      ageS: Number((1.4 + (tick % 3) * 0.4).toFixed(1)),
      fresh: true,
      selected: true,
      selectionSource: "auto",
      frameId: mainFrame,
      objectId: "bearing_cover_mock",
      score: 0.87,
      scoreDet: 0.91,
      coverage: 0.64,
      failureReason: "",
      pose: {
        frame: "base",
        position: { x: 0.4182, y: -0.1264, z: 0.0528 },
        quaternion: { x: 0.015, y: 0.024, z: 0.718, w: 0.695 }
      },
      diagnostics: ["coverage 0.64 >= auto_cov_min 0.50", "object_z filter accepted", "pose_base valid"]
    },
    finetune: {
      kind: "finetune",
      title: "微调视觉目标",
      processId: "finetune_vision",
      path: sharedPaths.finetuneTargetJson,
      exists: true,
      parseOk: true,
      mtime: isoAt(42.8),
      ageS: 42.8,
      fresh: false,
      selected: false,
      selectionSource: "auto",
      frameId: 319,
      objectId: "bearing_cover_mock",
      score: 0,
      scoreDet: 0,
      coverage: 0,
      poseSource: "sam6d_teaserpp",
      teaserpp: { enabled: true, accepted: false, inliers: 0, reason: "not triggered in current workflow" },
      translationDeltaM: 0,
      rotationDeltaDeg: 0,
      failureReason: "当前 workflow 为 main_only_realsense_yolo_seg_servo_gate，S5F 微调位姿不参与 ready 判定",
      pose: {
        frame: "base",
        position: { x: 0, y: 0, z: 0 },
        quaternion: { x: 0, y: 0, z: 0, w: 1 }
      },
      poseBeforeTeaserpp: null,
      diagnostics: ["finetune process running", "JSON stale but non-critical for current workflow", "switch workflow to enable S5F"]
    }
  };
}

function buildPhotoneo(tick = 1) {
  const frame = 1842 + tick;
  return {
    deviceId: "DHV-105",
    bridgeProcessId: "photoneo_bridge",
    requestJson: sharedPaths.photoneoRequestJson,
    responseJson: sharedPaths.photoneoResponseJson,
    lastResponse: {
      ok: true,
      status: "ok",
      action: "start_freerun",
      stage: "main_vision",
      outputStage: "main",
      requestId: `mock-main-${frame}`,
      scanIndex: frame,
      time: isoAt(1.2)
    },
    timingMs: { total: 96.4, triggerWait: 18.1, getFrame: 42.7, saveFiles: 26.3, cleanup: 3.2 },
    mainDir: {
      path: sharedPaths.mainPhotoneoDir,
      exists: true,
      latestScan: frame,
      scanCount: 30,
      latestTexture: `scan_${String(frame).padStart(4, "0")}_IMG_Texture_8Bit.png`,
      latestDepth: `scan_${String(frame).padStart(4, "0")}_IMG_DepthMap.tif`,
      mtime: isoAt(1.2),
      cacheMb: 428.7,
      preview: {
        title: "全景相机 / Photoneo",
        mode: "latest_frame_mock",
        textureUrl: "",
        depthUrl: "",
        refreshMs: 1500,
        overlay: "Panoramic capture for main grasp localization",
        exposure: "Texture 8Bit",
        resolution: "1032x772"
      }
    },
    finetuneDir: {
      path: sharedPaths.finetunePhotoneoDir,
      exists: true,
      latestScan: 319,
      scanCount: 12,
      latestTexture: "scan_0319_IMG_Texture_8Bit.png",
      latestDepth: "scan_0319_IMG_DepthMap.tif",
      mtime: isoAt(42.8),
      cacheMb: 176.3,
      preview: {
        title: "微调相机",
        mode: "latest_frame_mock",
        textureUrl: "",
        depthUrl: "",
        refreshMs: 1500,
        overlay: "Fine-tune capture for in-hand pose check",
        exposure: "Texture 8Bit",
        resolution: "1032x772"
      }
    },
    recentError: ""
  };
}

function buildRobot(tick = 1) {
  return {
    ur: {
      type: "ur7e",
      ip: "10.1.60.69",
      driverRunning: true,
      calibrationFile: "~/ur7e_calibration.yaml",
      jointStates: true,
      lastJointStateAt: isoAt(0.2),
      speedPercent: 68 + (tick % 5),
      gripper: "holding",
      joints: [
        { name: "shoulder_pan_joint", deg: 12.4 },
        { name: "shoulder_lift_joint", deg: -68.2 },
        { name: "elbow_joint", deg: 93.7 },
        { name: "wrist_1_joint", deg: -115.1 },
        { name: "wrist_2_joint", deg: -88.9 },
        { name: "wrist_3_joint", deg: 34.5 }
      ],
      tcp: { x: 0.2415, y: 0.0191, z: 0.2256, rx: 179.2, ry: 2.1, rz: -91.4 }
    },
    ros2: {
      available: true,
      distro: "humble",
      domainId: "0",
      environmentSourced: true,
      checks: [
        { name: "ros2 topic list", type: "cli", status: "ok", ageMs: 18 },
        { name: "/joint_states", type: "topic", status: "ok", ageMs: 8 },
        { name: "/compute_cartesian_path", type: "service", status: "ok", ageMs: 12 },
        { name: "/execute_trajectory", type: "action", status: "ok", ageMs: 18 },
        { name: "/scaled_joint_trajectory_controller/follow_joint_trajectory", type: "action", status: "ok", ageMs: 20 }
      ]
    },
    moveit: {
      running: true,
      computeCartesianPath: true,
      executeTrajectory: true,
      group: "ur_manipulator",
      planningFrame: "base",
      eefLink: "tool0",
      rviz: true,
      lastPlan: "success fraction=1.00",
      lastExecute: "success"
    },
    motionConfig: {
      poseYaml: sharedPaths.poseYaml,
      workflowMode: "main_only_realsense_yolo_seg_servo_gate",
      endPoseMode: "tool",
      finetuneEnabled: true,
      antiFlip: true,
      planOnly: false,
      pregraspClearanceM: 0.05,
      liftClearanceM: 0.1,
      placeClearanceM: 0.012,
      visualServo: "YOLO y/n + white-circle seg, max 80 iterations, eps 3px"
    }
  };
}

function buildWorkflow(tick = 1) {
  return {
    mode: "main_only_realsense_yolo_seg_servo_gate",
    running: false,
    loop: false,
    state: "READY",
    currentStage: "等待 g/r/s/q",
    controlProcessId: "pick_place",
    lastRun: { runId: "RUN-20260707-092431", status: "success", durationS: 18.6, finishedAt: "2026-07-07 09:24:31" },
    controls: [
      { id: "run_once", label: "单次运行", command: "g", endpoint: "/api/workflow/run-once", enabled: true },
      { id: "start_loop", label: "循环运行", command: "r", endpoint: "/api/workflow/start-loop", enabled: true },
      { id: "stop_loop", label: "停止循环", command: "s", endpoint: "/api/workflow/stop-loop", enabled: true },
      { id: "quit", label: "退出流程", command: "q", endpoint: "/api/workflow/quit", enabled: true }
    ],
    stages: [
      { key: "S0", label: "回起点", status: "done", durationS: 2.1 },
      { key: "S1S2", label: "到抓取上方", status: "done", durationS: 3.4 },
      { key: "S4", label: "下探抓取", status: "done", durationS: 1.8 },
      { key: "S5", label: "抬升", status: "done", durationS: 1.2 },
      { key: "S5F", label: "视觉微调", status: "skipped", durationS: 0 },
      { key: "S6S7", label: "到装配上方", status: "done", durationS: 4.6 },
      { key: "SERVO", label: "YOLO/Seg 伺服", status: "done", durationS: 2.7 },
      { key: "S8", label: "下插放置", status: "done", durationS: 1.5 },
      { key: "S9S10", label: "撤退回起点", status: tick % 2 === 0 ? "done" : "active", durationS: 1.1 }
    ]
  };
}

function buildHistory() {
  return {
    runs: [
      {
        runId: "RUN-20260707-092431",
        startedAt: "2026-07-07 09:24:12",
        endedAt: "2026-07-07 09:24:31",
        mode: "single",
        result: "success",
        failedStage: "",
        mainSelected: true,
        finetuneSelected: false,
        teaserppAccepted: false,
        durationS: 18.6,
        errorSummary: ""
      },
      {
        runId: "RUN-20260707-091906",
        startedAt: "2026-07-07 09:18:47",
        endedAt: "2026-07-07 09:19:06",
        mode: "single",
        result: "success",
        failedStage: "",
        mainSelected: true,
        finetuneSelected: false,
        teaserppAccepted: false,
        durationS: 19.1,
        errorSummary: ""
      },
      {
        runId: "RUN-20260707-091202",
        startedAt: "2026-07-07 09:11:51",
        endedAt: "2026-07-07 09:12:02",
        mode: "single",
        result: "fail",
        failedStage: "main vision",
        mainSelected: false,
        finetuneSelected: false,
        teaserppAccepted: false,
        durationS: 11.4,
        errorSummary: "target_json selected=false; skip"
      }
    ],
    files: [
      { name: "vision_correction_log.jsonl", path: sharedPaths.visionCorrectionLog, type: "jsonl", exists: true, sizeKb: 284, updatedAt: "2026-07-07 09:24:31" },
      { name: "finetune_expected_pose_observations.csv", path: sharedPaths.finetuneObservationCsv, type: "csv", exists: true, sizeKb: 46, updatedAt: "2026-07-07 09:18:12" },
      { name: "grasp_target.json snapshot", path: sharedPaths.mainTargetJson, type: "json", exists: true, sizeKb: 6, updatedAt: "2026-07-07 09:26:12" },
      { name: "grasp_target_finetune.json snapshot", path: sharedPaths.finetuneTargetJson, type: "json", exists: true, sizeKb: 4, updatedAt: "2026-07-07 09:25:31" }
    ]
  };
}

function buildLogs(tick = 1) {
  return {
    filters: ["all", "info", "warn", "error"],
    processFilters: ["all", "photoneo_bridge", "main_vision", "finetune_vision", "ur_driver", "ur_moveit", "pick_place", "system"],
    logs: [
      { time: "2026-07-07 09:26:12", level: "info", processId: "pick_place", source: "pick_place", message: "[S10] return to start" },
      { time: "2026-07-07 09:26:09", level: "info", processId: "ur_moveit", source: "moveit", message: "/execute_trajectory accepted" },
      { time: "2026-07-07 09:26:05", level: "info", processId: "photoneo_bridge", source: "photoneo_bridge", message: `[PhoXi] saved request=mock-main-${1842 + tick} total=96.4ms cache=428.7MB` },
      { time: "2026-07-07 09:25:58", level: "warn", processId: "finetune_vision", source: "finetune_vision", message: "workflow 当前跳过 S5F，微调 JSON freshness 不参与 ready 判定" },
      { time: "2026-07-07 09:25:43", level: "info", processId: "main_vision", source: "main_vision", message: "selected=true score_pose=0.87 coverage=0.64 frame_id=1842" },
      { time: "2026-07-07 09:25:41", level: "info", processId: "ur_driver", source: "ur_driver", message: "/joint_states online, controller action available" },
      { time: "2026-07-07 09:12:02", level: "error", processId: "pick_place", source: "pick_place", message: "target_json selected=false; skip" },
      { time: "2026-07-07 09:25:36", level: "info", processId: "system", source: "system", message: "local mock adapter published architecture-v2 snapshot" }
    ]
  };
}

function buildOverview(tick = 1) {
  const processes = buildProcesses(tick);
  const vision = buildVision(tick);
  const robot = buildRobot(tick);
  const workflow = buildWorkflow(tick);
  const running = processes.filter((item) => item.state === "running").length;
  const error = processes.filter((item) => item.health === "error" || item.state === "error").length;
  const ready = running === 6 && robot.ur.jointStates && robot.moveit.computeCartesianPath && robot.moveit.executeTrajectory;

  return {
    timestamp: new Date().toISOString(),
    mode: "local_mock_architecture_v2",
    system: {
      state: ready ? "READY" : error ? "ERROR" : "DEGRADED",
      ready,
      message: ready ? "System ready; robot motion waits for g/r command" : "Check degraded modules",
      startedAt: "2026-07-07T09:00:00+08:00",
      currentTime: new Date().toISOString(),
      robotIp: robot.ur.ip,
      cameraDeviceId: "DHV-105",
      workflowMode: workflow.mode,
      loop: workflow.loop,
      recentError: "09:12 target_json selected=false; skip"
    },
    processSummary: { total: 6, running, error, degraded: processes.filter((item) => item.health === "degraded").length },
    visionSummary: { mainSelected: vision.main.selected, finetuneSelected: vision.finetune.selected, mainAgeS: vision.main.ageS, finetuneAgeS: vision.finetune.ageS },
    robotSummary: { jointStates: robot.ur.jointStates, moveit: robot.moveit.running, executeTrajectory: robot.moveit.executeTrajectory },
    workflow,
    processes,
    keyLogs: buildLogs(tick).logs.slice(0, 5),
    trend: {
      labels: timelineLabels,
      visionLatencyMs: [820, 790, 810, 845, 802, 776, 790 + (tick % 5) * 8],
      finetuneLatencyMs: [1410, 1380, 0, 0, 0, 0, 0],
      moveitPlanMs: [118, 124, 109, 132, 121, 116, 118 + (tick % 3) * 6],
      cycleSec: [18.2, 18.6, 18.4, 18.9, 18.3, 18.5, 18.4 + (tick % 4) * 0.2]
    }
  };
}

function buildBusiness(tick = 1) {
  return {
    sharedPaths,
    photoneo: buildPhotoneo(tick),
    vision: buildVision(tick),
    robot: buildRobot(tick),
    workflow: buildWorkflow(tick),
    history: buildHistory(),
    migration: {
      backendModules: ["ManifestLoader", "ProcessManager", "FileStateReader", "Ros2HealthChecker", "WorkflowController", "LogStreamer", "HistoryRecorder"],
      configKeys: ["SAM6D_BUNDLE_DIR", "SAM6D_PROJECT_DIR", "ROS2_WS_DIR", "UR_ROBOT_IP", "PHOTONEO_DEVICE_ID", "PICK_PLACE_POSE_YAML"],
      strategy: "当前为本机 mock；服务器部署时替换 adapter，不改前端页面协议"
    }
  };
}

module.exports = {
  buildBusiness,
  buildLogs,
  buildOverview
};
