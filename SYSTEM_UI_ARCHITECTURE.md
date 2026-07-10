# SAM-6D + Photoneo + UR7e 可视化控制台系统设计

## 1. 文档目标

本文档描述 `SAM-6D + Photoneo + UR7e` 抓取装配系统的可视化界面设计、业务架构、接口设计、数据来源和页面规划。

该可视化系统的目标不是重写视觉算法、机器人控制算法或 ROS2 运动规划逻辑，而是把当前需要人工打开和观察的 6 个终端统一收敛为一个可操作、可监控、可追溯的运行控制台。

最终系统定位：

```text
SAM-6D + Photoneo + UR7e 抓取装配系统的运行控制台
```

它负责：

- 启动、停止、重启 6 个业务进程
- 显示系统是否 ready
- 展示 Photoneo 相机采集状态
- 展示主视觉和微调视觉识别结果
- 展示 UR7e、ROS2、MoveIt 状态
- 控制 pick-place 主流程单次运行、循环运行、停止循环、退出
- 实时显示日志
- 记录每次运行的关键结果和失败原因

第一版应优先保持业务代码不变，通过 UI 后端管理已有脚本和共享文件。

---

## 2. 现有业务系统概览

当前业务系统由 6 个终端进程组成，每个进程对应一个启动脚本。

| 序号 | 进程 ID | 脚本 | 作用 |
|---|---|---|---|
| 1 | `photoneo_bridge` | `scripts/01_photoneo_trigger_bridge.sh` | 连接 Photoneo/PhoXi 相机，响应采集请求，写入深度图和纹理图 |
| 2 | `main_vision` | `scripts/02_main_vision_sam6d.sh` | 主视觉 SAM-6D 识别目标，输出主抓取位姿 |
| 3 | `finetune_vision` | `scripts/03_finetune_vision_sam6d_teaserpp.sh` | 微调视觉 SAM-6D + TEASER++，输出二次修正位姿 |
| 4 | `ur_driver` | `scripts/04_ur_robot_driver.sh` | 启动 UR ROS2 driver，连接真实 UR7e |
| 5 | `ur_moveit` | `scripts/05_ur_moveit.sh` | 启动 MoveIt 规划和执行能力 |
| 6 | `pick_place` | `scripts/06_pick_place_cartesian.sh` | 主抓取、微调、装配流程 |

启动顺序：

```text
01 Photoneo trigger bridge
02 Main SAM-6D vision
03 Fine-tune SAM-6D + TEASER++
04 UR robot driver
05 UR MoveIt
06 Pick-place workflow
```

停止顺序应反过来：

```text
06 Pick-place workflow
05 UR MoveIt
04 UR robot driver
03 Fine-tune SAM-6D + TEASER++
02 Main SAM-6D vision
01 Photoneo trigger bridge
```

---

## 3. 总体系统架构

推荐架构：

```text
前端 UI
  |
  | HTTP / WebSocket
  v
UI 后端服务
  |
  | 进程启动 / 停止 / stdin / 日志捕获
  v
6 个业务进程 scripts/*.sh
  |
  |-------------------------------------------------
  | 文件通信
  | /tmp/photoneo_trigger_request.json
  | /tmp/photoneo_trigger_response.json
  | /tmp/grasp_target.json
  | /tmp/grasp_target_finetune.json
  | /dev/shm/photoneo_data/*
  | /dev/shm/photoneo_data_finetune/*
  |
  |-------------------------------------------------
  | ROS2 通信
  | /joint_states
  | /compute_cartesian_path
  | /execute_trajectory
  | /scaled_joint_trajectory_controller/follow_joint_trajectory
```

推荐后端技术：

- Python：`FastAPI + asyncio.create_subprocess_exec`
- 或 Node.js：`Express/NestJS + child_process.spawn`

推荐第一版使用 Python FastAPI，因为项目本身是 Python/ROS2 生态，后续接 ROS2 节点更自然。

---

## 4. 核心业务数据流

### 4.1 主抓取数据流

```text
Photoneo/PhoXi 相机
  -> photoneo_trigger_bridge.py
  -> /dev/shm/photoneo_data/*
  -> main_vision SAM-6D
  -> /tmp/grasp_target.json
  -> pick_place 主流程
  -> MoveIt / ROS2
  -> UR7e 执行抓取
```

说明：

1. 相机桥连接真实 Photoneo/PhoXi 相机。
2. 相机桥将 DepthMap 和 Texture 写入 `/dev/shm/photoneo_data`。
3. 主视觉进程读取该目录下最新图像。
4. 主视觉运行 SAM3/SAM-6D PEM 位姿估计。
5. 主视觉输出 `/tmp/grasp_target.json`。
6. Pick-place 主流程读取该 JSON。
7. Pick-place 通过 MoveIt 规划轨迹。
8. UR7e 执行抓取动作。

### 4.2 微调装配数据流

```text
抓取后到达微调拍照位
  -> pick_place 请求 Photoneo 再次采集
  -> photoneo_trigger_bridge.py
  -> /dev/shm/photoneo_data_finetune/*
  -> finetune_vision SAM-6D + TEASER++
  -> /tmp/grasp_target_finetune.json
  -> pick_place 计算修正量
  -> MoveIt / ROS2
  -> UR7e 执行装配/放置
```

说明：

1. 机器人抓起物体后移动到微调拍照位。
2. Pick-place 流程通过 `/tmp/photoneo_trigger_request.json` 请求相机采集。
3. 相机桥把微调阶段图像写入 `/dev/shm/photoneo_data_finetune`。
4. 微调视觉进程读取该目录。
5. 微调视觉运行 SAM-6D + TEASER++。
6. 输出 `/tmp/grasp_target_finetune.json`。
7. Pick-place 读取微调位姿，计算最终装配修正量。
8. MoveIt 规划并执行放置/装配动作。

### 4.3 UI 控制数据流

```text
用户点击按钮
  -> 前端发送 HTTP 请求
  -> UI 后端
  -> 对应动作：
       启动脚本
       停止进程
       写入 pick_place stdin
       读取共享文件
       查询 ROS2 状态
  -> 后端通过 WebSocket 推送状态和日志
  -> 前端实时刷新
```

---

## 5. 通信方式说明

本系统同时使用 4 类通信方式。

### 5.1 进程管理通信

由 UI 后端负责。

后端启动 6 个脚本，并保存：

- 进程 ID
- PID
- 启动时间
- 当前状态
- 退出码
- stdout 日志
- stderr 日志
- 是否允许 stdin 控制

典型数据来源：

```text
scripts/01_photoneo_trigger_bridge.sh
scripts/02_main_vision_sam6d.sh
scripts/03_finetune_vision_sam6d_teaserpp.sh
scripts/04_ur_robot_driver.sh
scripts/05_ur_moveit.sh
scripts/06_pick_place_cartesian.sh
```

### 5.2 共享文件通信

视觉结果、相机响应主要通过共享 JSON 文件传递。

| 文件 | 写入方 | 读取方 | 用途 |
|---|---|---|---|
| `/tmp/photoneo_trigger_request.json` | Pick-place 主流程 | Photoneo bridge | 请求相机采集 |
| `/tmp/photoneo_trigger_response.json` | Photoneo bridge | UI、Pick-place | 相机采集结果 |
| `/tmp/grasp_target.json` | 主视觉进程 | UI、Pick-place | 主抓取目标位姿 |
| `/tmp/grasp_target_finetune.json` | 微调视觉进程 | UI、Pick-place | 微调后的目标位姿 |

UI 后端应周期性读取这些文件，并判断：

- 文件是否存在
- 文件是否可解析为 JSON
- 文件更新时间
- 文件是否新鲜
- 关键字段是否存在
- 是否包含失败原因

### 5.3 共享目录通信

相机图像通过共享目录传递。

| 目录 | 写入方 | 读取方 | 用途 |
|---|---|---|---|
| `/dev/shm/photoneo_data` | Photoneo bridge | 主视觉进程、UI | 主视觉图像 |
| `/dev/shm/photoneo_data_finetune` | Photoneo bridge | 微调视觉进程、UI | 微调视觉图像 |

典型文件：

```text
scan_0027_IMG_DepthMap.tif
scan_0027_IMG_Texture_8Bit.png
scan_0027_IMG_Texture.tif
```

UI 可以展示：

- 最新 scan 编号
- 最新 DepthMap 文件名
- 最新 Texture 文件名
- 文件更新时间
- 缓存帧数量
- 最新 RGB 缩略图
- 最新深度图缩略图

### 5.4 ROS2 通信

机器人状态和运动能力主要通过 ROS2 获取。

| ROS2 对象 | 类型 | 用途 |
|---|---|---|
| `/joint_states` | topic | 当前机器人关节状态 |
| `/compute_cartesian_path` | service | MoveIt 笛卡尔路径规划服务 |
| `/execute_trajectory` | action | MoveIt 执行轨迹 action |
| `/scaled_joint_trajectory_controller/follow_joint_trajectory` | action | UR 控制器轨迹执行 action |

UI 后端可以通过两种方式检查 ROS2：

1. 调用命令行：

```text
ros2 topic list
ros2 service list
ros2 action list
ros2 topic echo /joint_states
```

2. 后端实现 ROS2 节点，直接订阅 topic、检查 service/action。

第一版可以先用命令行检查，后续再升级为原生 ROS2 节点。

---

## 6. 推荐页面设计

最终建议做 4 个页面：

```text
1. 运行总控
2. 视觉与位姿
3. 机器人状态
4. 日志与历史
```

如果必须压缩为 3 个页面，可以合并第 2 页和第 3 页为“诊断页”。

---

## 7. 页面一：运行总控

### 7.1 页面目标

运行总控是首页，也是日常操作的主页面。

目标：

- 一眼判断系统是否 ready
- 一键启动/停止系统
- 控制机器人单次运行或循环运行
- 查看核心视觉结果
- 查看核心日志

### 7.2 页面布局

推荐布局：

```text
顶部：系统状态栏
中部左：6 个进程状态
中部中：运行控制区
中部右：核心视觉摘要
底部：关键日志摘要
```

### 7.3 顶部系统状态栏

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| 系统总状态 | STOPPED/STARTING/READY/RUNNING/ERROR | 后端状态机 |
| 当前时间 | UI 后端时间 | 后端 |
| 机器人 IP | 默认 `10.1.60.69` | manifest 或脚本参数 |
| 相机设备 ID | 默认 `DHV-105` | 脚本参数 |
| workflow mode | 当前运行模式 | `start_end_pose_finetune_example.yaml` |
| 是否循环运行 | 当前是否 loop | pick_place 日志或后端控制状态 |
| 最近错误 | 最近关键错误 | 后端日志解析 |

### 7.4 6 个进程状态卡片

每个进程卡片显示：

| 字段 | 说明 |
|---|---|
| 进程名称 | 如 `Photoneo trigger bridge` |
| 当前状态 | stopped/running/exited/error |
| PID | 后端启动进程后获得 |
| 运行时长 | 当前时间 - 启动时间 |
| 启动顺序 | 来自 `process_manifest.yaml` |
| 最近退出码 | 进程退出后记录 |
| 健康状态 | 根据 health checks 判断 |
| 最近 3 行日志 | stdout/stderr 摘要 |

操作按钮：

| 按钮 | 实际动作 |
|---|---|
| 启动 | 启动该进程脚本 |
| 停止 | 给该进程组发送 SIGINT，超时后 SIGTERM |
| 重启 | 停止后重新启动 |
| 查看日志 | 跳转到日志页并筛选该进程 |

### 7.5 运行控制区

显示按钮：

| UI 按钮 | 后端动作 | 业务含义 |
|---|---|---|
| 启动系统 | 按 start_order 启动 01-06 | 准备系统 |
| 停止系统 | 按 stop_order 停止 06-01 | 停止所有后台进程 |
| 单次运行 | 向第 6 个进程 stdin 写 `g` | 执行一次抓取装配 |
| 循环运行 | 向第 6 个进程 stdin 写 `r` | 持续循环执行 |
| 停止循环 | 向第 6 个进程 stdin 写 `s` | 停止循环但不退出进程 |
| 退出流程 | 向第 6 个进程 stdin 写 `q` | 退出 pick_place 进程 |

重要安全规则：

- “启动系统”不等于“机器人开始运动”。
- 机器人动作必须由“单次运行”或“循环运行”触发。
- 当系统不处于 READY 时，应禁用“单次运行”和“循环运行”。
- 当 UR driver 或 MoveIt 不健康时，应禁用运动按钮。
- 当第 6 个进程未运行时，应禁用 `g/r/s/q` 控制按钮。

### 7.6 核心视觉摘要

显示主视觉：

| 字段 | 数据来源 |
|---|---|
| 文件是否存在 | `/tmp/grasp_target.json` |
| 更新时间 | 文件 mtime |
| 是否新鲜 | 当前时间 - mtime |
| selected | JSON 字段 |
| position x/y/z | JSON 中 pose 字段 |
| score | JSON 字段 |
| coverage | JSON 字段 |
| 失败原因 | JSON diagnostics 字段 |

显示微调视觉：

| 字段 | 数据来源 |
|---|---|
| 文件是否存在 | `/tmp/grasp_target_finetune.json` |
| 更新时间 | 文件 mtime |
| selected | JSON 字段 |
| TEASER++ accepted | JSON 中 teaserpp 字段 |
| 修正量 | 主流程日志或 JSON 字段 |
| 失败原因 | JSON diagnostics 字段 |

### 7.7 关键日志摘要

显示：

- 最近 20 行全局关键日志
- 最近 ERROR/WARN
- 当前 pick_place 阶段
- 最近一次运行是否完成

数据来源：

- 后端捕获的 stdout/stderr
- 第 6 个进程日志

---

## 8. 页面二：视觉与位姿

### 8.1 页面目标

用于判断视觉识别是否正常。

核心问题：

- 相机有没有采到图
- 主视觉有没有选中目标
- 微调视觉有没有输出 refined pose
- 失败时原因是什么

### 8.2 页面布局

推荐布局：

```text
左：Photoneo 相机数据
中：主视觉结果
右：微调视觉结果
底部：JSON 原文和图像预览
```

### 8.3 Photoneo 相机区域

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| 设备 ID | 默认 `DHV-105` | 启动参数 |
| bridge 进程状态 | 是否运行 | 后端进程管理 |
| request JSON 路径 | `/tmp/photoneo_trigger_request.json` | manifest |
| response JSON 路径 | `/tmp/photoneo_trigger_response.json` | manifest |
| 最近 action | trigger/start_freerun/stop_freerun | response JSON |
| 最近 request_id | 请求 ID | response JSON |
| 最近 scan_index | 最新帧编号 | response JSON 或目录扫描 |
| 主视觉目录 | `/dev/shm/photoneo_data` | manifest |
| 微调目录 | `/dev/shm/photoneo_data_finetune` | manifest |
| 主目录最新文件 | 最新 scan 文件 | 目录扫描 |
| 微调目录最新文件 | 最新 scan 文件 | 目录扫描 |
| 缓存帧数量 | scan 文件组数量 | 目录扫描 |
| 最近错误 | 相机异常 | response JSON 或日志 |

### 8.4 主视觉区域

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| 进程状态 | main_vision 是否运行 | 后端进程管理 |
| JSON 路径 | `/tmp/grasp_target.json` | manifest |
| JSON 是否存在 | 文件检查 | 文件系统 |
| JSON 更新时间 | 文件 mtime | 文件系统 |
| 是否新鲜 | mtime age 是否小于阈值 | 后端计算 |
| selected | 是否选中目标 | JSON |
| pose_base | 目标在 base 坐标系下的位姿 | JSON |
| position x/y/z | 平移 | JSON |
| quaternion x/y/z/w | 姿态四元数 | JSON |
| score | 姿态估计得分 | JSON |
| coverage | SAM 和 SAM-6D 投影覆盖率 | JSON |
| selection source | auto/manual/grasp | JSON |
| frame_id | 视觉帧 ID | JSON |
| object_id | 目标对象 ID | JSON |
| 失败原因 | 未选中原因 | JSON diagnostics |

状态判断：

```text
正常：
  文件存在
  文件新鲜
  selected = true
  pose_base 可解析

异常：
  文件不存在
  文件太旧
  selected = false
  pose_base 缺失
  JSON 解析失败
```

### 8.5 微调视觉区域

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| 进程状态 | finetune_vision 是否运行 | 后端进程管理 |
| JSON 路径 | `/tmp/grasp_target_finetune.json` | manifest |
| JSON 是否存在 | 文件检查 | 文件系统 |
| JSON 更新时间 | 文件 mtime | 文件系统 |
| selected | 是否选中微调目标 | JSON |
| refined pose | TEASER++ 修正后位姿 | JSON |
| pose_before_teaserpp | 修正前位姿 | JSON |
| teaserpp.accepted | 是否接受 TEASER++ 结果 | JSON |
| teaserpp.inliers | 内点数量 | JSON |
| 平移修正量 | refined - before | 后端计算 |
| 旋转修正量 | refined - before | 后端计算 |
| 失败原因 | 未输出 refined pose 原因 | JSON diagnostics |

### 8.6 图像预览

可选功能：

- 主视觉最新 Texture 图
- 主视觉最新 DepthMap 图
- 微调视觉最新 Texture 图
- 微调视觉最新 DepthMap 图
- overlay/debug 图，如果业务进程有输出

数据来源：

```text
/dev/shm/photoneo_data
/dev/shm/photoneo_data_finetune
```

第一版可以先只显示文件名和更新时间，不强制显示图像。

---

## 9. 页面三：机器人状态

### 9.1 页面目标

用于判断 UR7e、ROS2、MoveIt 是否可用。

核心问题：

- UR driver 是否在线
- `/joint_states` 是否有数据
- MoveIt 服务是否存在
- 轨迹执行 action 是否存在
- 当前运动参数是什么

### 9.2 页面布局

推荐布局：

```text
左上：UR 连接状态
右上：ROS2 健康检查
左下：MoveIt 状态
右下：当前运动配置
```

### 9.3 UR 连接状态

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| 机器人型号 | `ur7e` | 启动参数 |
| 机器人 IP | 默认 `10.1.60.69` | 启动参数 |
| driver 进程状态 | 是否运行 | 后端进程管理 |
| 标定文件 | `~/ur7e_calibration.yaml` | 启动参数 |
| `/joint_states` 状态 | 是否有数据 | ROS2 topic |
| 最近 joint_states 时间 | 最新消息时间 | ROS2 topic |
| 6 个关节角 | 当前关节状态 | `/joint_states` |
| 控制器 action | 是否存在 | ROS2 action list |

### 9.4 ROS2 健康检查

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| ROS2 环境 | 是否 source 成功 | 后端环境 |
| ROS_DOMAIN_ID | 当前 domain | 环境变量 |
| topic list | 是否可读取 | `ros2 topic list` |
| service list | 是否可读取 | `ros2 service list` |
| action list | 是否可读取 | `ros2 action list` |
| `/joint_states` | 是否存在 | ROS2 |
| `/compute_cartesian_path` | 是否存在 | ROS2 |
| `/execute_trajectory` | 是否存在 | ROS2 |
| controller action | 是否存在 | ROS2 |

### 9.5 MoveIt 状态

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| MoveIt 进程状态 | 是否运行 | 后端进程管理 |
| planning service | `/compute_cartesian_path` | ROS2 service |
| execute action | `/execute_trajectory` | ROS2 action |
| move group | `ur_manipulator` | 第 6 进程参数 |
| planning frame | `base` | 第 6 进程参数 |
| eef link | `tool0` | 第 6 进程参数 |
| RViz | 是否启动 | 第 5 进程参数 |
| 最近规划结果 | 成功/失败 | 第 6 进程日志 |
| 最近执行结果 | 成功/失败 | 第 6 进程日志 |

### 9.6 当前运动配置

显示字段：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| pose yaml 路径 | `start_end_pose_finetune_example.yaml` | 第 6 进程参数 |
| workflow mode | 当前流程模式 | YAML |
| end_pose_mode | tool/object | 启动参数 |
| finetune_enable | 是否启用微调 | YAML 或参数 |
| anti_flip | 是否启用防翻腕 | 第 6 进程参数 |
| plan_only | 是否只规划不执行 | 第 6 进程参数 |
| pregrasp_clearance | 抓取前安全距离 | YAML/参数 |
| lift_clearance | 抬升距离 | YAML/参数 |
| place_clearance | 放置安全距离 | YAML/参数 |
| visual_servo 参数 | 视觉伺服参数摘要 | YAML |

---

## 10. 页面四：日志与历史

### 10.1 页面目标

用于排错和追溯。

核心问题：

- 哪个进程报错
- 哪次运行失败
- 失败在哪个阶段
- 当时视觉和机器人状态是什么

### 10.2 页面布局

推荐布局：

```text
上：日志筛选器
中：实时日志
下左：运行历史
下右：文件记录
```

### 10.3 实时日志

功能：

- 按进程筛选
- 按级别筛选：INFO/WARN/ERROR
- 关键词搜索
- 自动滚动
- 暂停滚动
- 复制当前日志
- 下载日志

数据来源：

- 后端捕获 6 个进程 stdout/stderr
- 后端自身日志

### 10.4 运行历史

每次运行记录：

| 字段 | 说明 | 数据来源 |
|---|---|---|
| run_id | 后端生成或日志解析 | 后端 |
| 开始时间 | 收到 `g` 或循环单次开始 | 后端/日志 |
| 结束时间 | 流程完成或失败 | 后端/日志 |
| 运行模式 | 单次/循环 | 后端 |
| 结果 | success/fail/cancelled | 日志解析 |
| 失败阶段 | main vision / finetune / MoveIt / robot 等 | 日志解析 |
| 主视觉 selected | 是否成功 | `/tmp/grasp_target.json` 快照 |
| 微调 selected | 是否成功 | `/tmp/grasp_target_finetune.json` 快照 |
| TEASER++ accepted | 是否成功 | 微调 JSON |
| 总耗时 | end - start | 后端 |
| 错误摘要 | 最近 ERROR | 日志解析 |

### 10.5 文件记录

显示和查看：

| 文件 | 用途 |
|---|---|
| `finetune_expected_pose_observations.csv` | 微调观察位姿表 |
| `vision_correction_log.jsonl` | 视觉修正记录 |
| timing log CSV | 阶段耗时 |
| YOLO/RealSense 输出目录 | 如果启用视觉伺服或检测 gate |
| `/tmp/grasp_target.json` 快照 | 主视觉最新结果 |
| `/tmp/grasp_target_finetune.json` 快照 | 微调视觉最新结果 |

---

## 11. 后端模块设计

推荐后端模块：

```text
ManifestLoader
ProcessManager
FileStateReader
Ros2HealthChecker
WorkflowController
LogStreamer
HistoryRecorder
ApiServer
```

### 11.1 ManifestLoader

职责：

- 读取 `process_manifest.yaml`
- 提供进程列表
- 提供启动顺序
- 提供停止顺序
- 提供 health check 配置
- 提供 UI 输出路径

输入：

```text
process_manifest.yaml
```

输出：

```json
{
  "processes": [
    {
      "id": "photoneo_bridge",
      "title": "1. Photoneo trigger bridge",
      "script": "scripts/01_photoneo_trigger_bridge.sh",
      "start_order": 1,
      "stop_order": 6
    }
  ]
}
```

### 11.2 ProcessManager

职责：

- 启动进程
- 停止进程
- 重启进程
- 管理进程组
- 捕获 stdout/stderr
- 保存 PID、退出码、运行时长
- 给第 6 个进程写 stdin

进程状态：

```text
stopped
starting
running
stopping
exited
error
```

停止策略：

```text
1. 给整个进程组发送 SIGINT
2. 等待 graceful timeout
3. 如果仍未退出，发送 SIGTERM
4. 必要时发送 SIGKILL
```

### 11.3 FileStateReader

职责：

- 读取 `/tmp/*.json`
- 读取 `/dev/shm/photoneo_data*`
- 判断文件新鲜度
- 解析视觉位姿
- 解析 TEASER++ 结果
- 扫描最新 scan 文件
- 读取 CSV/JSONL 记录

关键路径：

```text
/tmp/photoneo_trigger_request.json
/tmp/photoneo_trigger_response.json
/tmp/grasp_target.json
/tmp/grasp_target_finetune.json
/dev/shm/photoneo_data
/dev/shm/photoneo_data_finetune
```

### 11.4 Ros2HealthChecker

职责：

- 检查 ROS2 是否可用
- 检查 `/joint_states`
- 检查 `/compute_cartesian_path`
- 检查 `/execute_trajectory`
- 检查 UR controller action
- 获取当前关节角

第一版实现方式：

```text
调用 ros2 CLI 命令并解析结果
```

后续增强：

```text
实现 rclpy 节点，直接订阅和查询 ROS2
```

### 11.5 WorkflowController

职责：

- 将 UI 操作转换为业务控制
- 判断当前状态是否允许操作
- 给 pick_place 写 `g/r/s/q`
- 维护当前运行模式

控制映射：

| 控制 | 写入 |
|---|---|
| run once | `g` |
| start loop | `r` |
| stop loop | `s` |
| quit | `q` |

### 11.6 LogStreamer

职责：

- 保存每个进程日志
- 推送实时日志到 WebSocket
- 提供历史日志查询
- 支持按进程筛选
- 支持按关键词搜索

### 11.7 HistoryRecorder

职责：

- 记录每次运行开始和结束
- 保存运行结果
- 保存关键 JSON 快照
- 保存失败摘要
- 关联日志片段

---

## 12. API 设计

### 12.1 系统状态 API

#### GET `/api/system/status`

返回系统总状态。

响应示例：

```json
{
  "state": "READY",
  "ready": true,
  "message": "System ready",
  "started_at": "2026-07-07T10:00:00+08:00",
  "process_summary": {
    "total": 6,
    "running": 6,
    "error": 0
  },
  "vision_summary": {
    "main_selected": true,
    "finetune_selected": true
  },
  "robot_summary": {
    "joint_states": true,
    "moveit": true,
    "execute_trajectory": true
  }
}
```

#### POST `/api/system/start`

按顺序启动所有进程。

请求：

```json
{
  "force": false
}
```

响应：

```json
{
  "accepted": true,
  "state": "STARTING",
  "start_order": [
    "photoneo_bridge",
    "main_vision",
    "finetune_vision",
    "ur_driver",
    "ur_moveit",
    "pick_place"
  ]
}
```

#### POST `/api/system/stop`

按反序停止所有进程。

请求：

```json
{
  "force": false
}
```

响应：

```json
{
  "accepted": true,
  "state": "STOPPING"
}
```

### 12.2 进程 API

#### GET `/api/processes`

返回 6 个进程状态。

响应示例：

```json
{
  "items": [
    {
      "id": "photoneo_bridge",
      "title": "1. Photoneo trigger bridge",
      "script": "scripts/01_photoneo_trigger_bridge.sh",
      "state": "running",
      "pid": 12345,
      "uptime_s": 3600,
      "exit_code": null,
      "start_order": 1,
      "stop_order": 6,
      "health": "ok",
      "last_log_lines": [
        "[PhoXi] connected device=DHV-105"
      ]
    }
  ]
}
```

#### GET `/api/processes/{id}`

返回单个进程详情。

#### POST `/api/processes/{id}/start`

启动单个进程。

#### POST `/api/processes/{id}/stop`

停止单个进程。

请求：

```json
{
  "force": false,
  "timeout_s": 10
}
```

#### POST `/api/processes/{id}/restart`

重启单个进程。

#### POST `/api/processes/{id}/stdin`

向指定进程写 stdin。

第 6 个进程使用该接口。

请求：

```json
{
  "text": "g"
}
```

响应：

```json
{
  "accepted": true,
  "process_id": "pick_place",
  "text": "g"
}
```

限制：

- 只有 `pick_place` 默认允许 stdin 控制
- 只允许 `g`、`r`、`s`、`q`
- 后端应做白名单校验

### 12.3 工作流控制 API

#### POST `/api/workflow/run-once`

等价于给 pick_place 写 `g`。

响应：

```json
{
  "accepted": true,
  "command": "g",
  "state": "RUNNING"
}
```

#### POST `/api/workflow/start-loop`

等价于写 `r`。

#### POST `/api/workflow/stop-loop`

等价于写 `s`。

#### POST `/api/workflow/quit`

等价于写 `q`。

#### GET `/api/workflow/status`

返回当前工作流状态。

响应：

```json
{
  "mode": "main_only_realsense_yolo_seg_servo_gate",
  "running": false,
  "loop": false,
  "last_run": {
    "run_id": "20260707-100000",
    "status": "success",
    "duration_s": 18.5
  }
}
```

### 12.4 视觉 API

#### GET `/api/vision/main`

返回主视觉状态。

响应示例：

```json
{
  "path": "/tmp/grasp_target.json",
  "exists": true,
  "mtime": "2026-07-07T10:00:00+08:00",
  "age_s": 2.3,
  "fresh": true,
  "selected": true,
  "pose": {
    "frame": "base",
    "position": {
      "x": 0.31,
      "y": -0.12,
      "z": 0.18
    },
    "quaternion": {
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "w": 1.0
    }
  },
  "score": 0.82,
  "coverage": 0.68,
  "selection_source": "auto",
  "frame_id": 27,
  "failure_reason": ""
}
```

#### GET `/api/vision/finetune`

返回微调视觉状态。

响应示例：

```json
{
  "path": "/tmp/grasp_target_finetune.json",
  "exists": true,
  "mtime": "2026-07-07T10:00:05+08:00",
  "age_s": 1.1,
  "fresh": true,
  "selected": true,
  "pose_source": "sam6d_teaserpp",
  "teaserpp": {
    "enabled": true,
    "accepted": true,
    "inliers": 180
  },
  "translation_delta_m": 0.004,
  "rotation_delta_deg": 2.1,
  "failure_reason": ""
}
```

#### GET `/api/photoneo/status`

返回相机状态。

响应示例：

```json
{
  "device_id": "DHV-105",
  "request_json": "/tmp/photoneo_trigger_request.json",
  "response_json": "/tmp/photoneo_trigger_response.json",
  "last_response": {
    "ok": true,
    "action": "trigger",
    "stage": "main",
    "scan_index": 27
  },
  "main_dir": {
    "path": "/dev/shm/photoneo_data",
    "exists": true,
    "latest_scan": 27,
    "scan_count": 30
  },
  "finetune_dir": {
    "path": "/dev/shm/photoneo_data_finetune",
    "exists": true,
    "latest_scan": 12,
    "scan_count": 12
  }
}
```

#### GET `/api/photoneo/latest-image?stage=main&type=texture`

返回最新图像文件或图像缩略图。

参数：

| 参数 | 可选值 |
|---|---|
| `stage` | `main` / `finetune` |
| `type` | `texture` / `depth` |

### 12.5 机器人 API

#### GET `/api/robot/status`

返回 UR 和 MoveIt 状态。

响应示例：

```json
{
  "ur": {
    "type": "ur7e",
    "ip": "10.1.60.69",
    "driver_running": true,
    "joint_states": true,
    "joints": [
      {
        "name": "shoulder_pan_joint",
        "position": 0.0
      }
    ]
  },
  "moveit": {
    "running": true,
    "compute_cartesian_path": true,
    "execute_trajectory": true,
    "group": "ur_manipulator",
    "planning_frame": "base",
    "eef_link": "tool0"
  },
  "controller": {
    "follow_joint_trajectory": true
  }
}
```

#### GET `/api/ros2/health`

返回 ROS2 健康检查。

响应示例：

```json
{
  "available": true,
  "ros_domain_id": "0",
  "topics": {
    "/joint_states": true
  },
  "services": {
    "/compute_cartesian_path": true
  },
  "actions": {
    "/execute_trajectory": true,
    "/scaled_joint_trajectory_controller/follow_joint_trajectory": true
  }
}
```

### 12.6 日志 API

#### GET `/api/logs`

查询日志。

参数：

| 参数 | 说明 |
|---|---|
| `process_id` | 可选，筛选进程 |
| `level` | 可选，INFO/WARN/ERROR |
| `q` | 可选，关键词 |
| `limit` | 返回行数 |

#### GET `/api/logs/{process_id}`

查询某个进程日志。

#### WS `/ws/logs`

实时推送日志。

消息示例：

```json
{
  "type": "log",
  "process_id": "pick_place",
  "timestamp": "2026-07-07T10:00:00+08:00",
  "stream": "stdout",
  "level": "INFO",
  "line": "[DONE] pick&place finished"
}
```

#### WS `/ws/status`

实时推送系统状态。

消息示例：

```json
{
  "type": "status",
  "state": "READY",
  "processes": {
    "photoneo_bridge": "running",
    "main_vision": "running",
    "finetune_vision": "running",
    "ur_driver": "running",
    "ur_moveit": "running",
    "pick_place": "running"
  }
}
```

### 12.7 历史 API

#### GET `/api/history/runs`

返回运行历史。

#### GET `/api/history/runs/{run_id}`

返回某次运行详情。

#### GET `/api/files/records`

返回 CSV/JSONL 文件列表。

---

## 13. 系统状态机

推荐状态：

```text
STOPPED
STARTING
READY
RUNNING
DEGRADED
ERROR
STOPPING
```

### 13.1 STOPPED

含义：

- 没有业务进程运行
- 或 UI 后端刚启动，还未启动系统

允许操作：

- 启动系统
- 启动单个进程

### 13.2 STARTING

含义：

- 后端正在按顺序启动 6 个进程

允许操作：

- 停止系统
- 查看日志

不允许：

- 单次运行
- 循环运行

### 13.3 READY

含义：

- 6 个进程运行
- ROS2 基础检查通过
- MoveIt 服务可用
- 第 6 个流程等待指令

最低条件：

```text
photoneo_bridge running
main_vision running
finetune_vision running
ur_driver running
ur_moveit running
pick_place running
/joint_states available
/compute_cartesian_path available
/execute_trajectory available
```

允许操作：

- 单次运行
- 循环运行
- 停止系统

### 13.4 RUNNING

含义：

- Pick-place 正在执行一次流程
- 或处于循环执行中

允许操作：

- 停止循环
- 查看日志
- 查看状态

谨慎操作：

- 停止系统，需要二次确认

### 13.5 DEGRADED

含义：

- 系统部分不健康，但不一定完全不可用

示例：

- 主视觉 JSON 暂时过旧
- 微调视觉 JSON 暂时未更新
- 相机响应文件不存在，但进程仍运行

允许操作：

- 查看诊断
- 重启异常进程

是否允许运行应根据故障类型决定。

### 13.6 ERROR

含义：

- 关键进程退出
- UR driver 不可用
- MoveIt 不可用
- ROS2 关键 service/action 缺失

不允许：

- 单次运行
- 循环运行

允许：

- 停止系统
- 重启异常模块
- 查看日志

### 13.7 STOPPING

含义：

- 后端正在反序停止进程

允许：

- 查看日志

不允许：

- 新启动流程

---

## 14. 数据来源总表

| 页面 | 数据 | 来源类型 | 来源 |
|---|---|---|---|
| 运行总控 | 系统状态 | 后端状态机 | UI 后端 |
| 运行总控 | 进程状态 | 进程管理 | ProcessManager |
| 运行总控 | 主视觉摘要 | 共享文件 | `/tmp/grasp_target.json` |
| 运行总控 | 微调视觉摘要 | 共享文件 | `/tmp/grasp_target_finetune.json` |
| 运行总控 | 相机状态 | 共享文件 | `/tmp/photoneo_trigger_response.json` |
| 运行总控 | UR 状态 | ROS2 | `/joint_states` |
| 运行总控 | MoveIt 状态 | ROS2 | `/compute_cartesian_path`, `/execute_trajectory` |
| 视觉与位姿 | 主视觉位姿 | 共享文件 | `/tmp/grasp_target.json` |
| 视觉与位姿 | 微调位姿 | 共享文件 | `/tmp/grasp_target_finetune.json` |
| 视觉与位姿 | 相机图像 | 共享目录 | `/dev/shm/photoneo_data*` |
| 视觉与位姿 | 相机响应 | 共享文件 | `/tmp/photoneo_trigger_response.json` |
| 机器人状态 | 关节状态 | ROS2 topic | `/joint_states` |
| 机器人状态 | 规划服务 | ROS2 service | `/compute_cartesian_path` |
| 机器人状态 | 执行 action | ROS2 action | `/execute_trajectory` |
| 机器人状态 | UR 控制器 | ROS2 action | `/scaled_joint_trajectory_controller/follow_joint_trajectory` |
| 机器人状态 | 运动配置 | YAML/参数 | `start_end_pose_finetune_example.yaml` |
| 日志与历史 | 实时日志 | stdout/stderr | 6 个业务进程 |
| 日志与历史 | 运行记录 | 后端记录 | HistoryRecorder |
| 日志与历史 | 修正记录 | JSONL | `vision_correction_log.jsonl` |
| 日志与历史 | 微调观测 | CSV | `finetune_expected_pose_observations.csv` |

---

## 15. 第一版实现范围

第一版建议只实现必须功能：

### 必须实现

- 读取 `process_manifest.yaml`
- 显示 6 个进程
- 启动/停止/重启单个进程
- 一键按顺序启动系统
- 一键按反序停止系统
- 捕获并显示实时日志
- 给第 6 个进程发送 `g/r/s/q`
- 读取并展示 `/tmp/grasp_target.json`
- 读取并展示 `/tmp/grasp_target_finetune.json`
- 读取并展示 `/tmp/photoneo_trigger_response.json`
- 检查 `/joint_states`
- 检查 `/compute_cartesian_path`
- 检查 `/execute_trajectory`
- 显示系统总状态

### 可以后置

- 图像预览
- 3D 位姿可视化
- 关节曲线
- 运行历史数据库
- 用户权限
- 参数在线编辑
- ROS2 原生后端节点
- 把 pick_place stdin 控制改成 ROS2 service

---

## 16. 后续演进方向

### 16.1 控制方式升级

当前第 6 个进程通过 stdin 接收：

```text
g: 单次运行
r: 循环运行
s: 停止循环
q: 退出
```

第一版 UI 可以直接保留这个机制。

后续建议将其升级为：

```text
/pick_place/run_once
/pick_place/start_loop
/pick_place/stop_loop
/pick_place/quit
```

可以是 ROS2 service，也可以是 HTTP API。

### 16.2 ROS2 状态获取升级

第一版可以调用命令行：

```text
ros2 topic list
ros2 service list
ros2 action list
```

后续建议实现一个后端 ROS2 节点：

- 订阅 `/joint_states`
- 检查 service/action availability
- 发布 UI 所需状态

### 16.3 历史记录升级

第一版可以用内存 + 文件。

后续可以使用 SQLite：

```text
runs
run_events
vision_snapshots
process_logs
errors
```

---

## 17. 最终结论

最终 UI 应采用：

```text
一页主控，三页辅助。
```

页面结构：

```text
1. 运行总控
   日常操作、系统 ready 判断、启动停止、单次/循环控制

2. 视觉与位姿
   Photoneo、主视觉、微调视觉、TEASER++ 结果

3. 机器人状态
   UR7e、ROS2、MoveIt、关节状态、运动配置

4. 日志与历史
   实时日志、运行记录、CSV/JSONL、失败追溯
```

数据来源分工：

```text
视觉结果：共享 JSON 文件
相机图像：共享目录
机器人状态：ROS2
进程状态：UI 后端
运行控制：第 6 进程 stdin
日志历史：stdout/stderr + CSV/JSONL
```

第一版的核心目标：

```text
把现在 6 个终端 + 人工看日志 + 手动输入 g/r/s/q 的流程，
变成一个稳定、清晰、可监控、可追溯的机器人运行控制台。
```
