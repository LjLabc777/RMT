# RMT 独立 ROS Bridge 中间层设计

本文档说明 RMT 项目中的独立 ROS Bridge 中间层设计、当前 mock 实现、与 Web 后端的解耦边界，以及后续接入真实 ROS2 节点时的替换方式。

## 1. 设计背景

ROS2 官方和开源社区中常见的 Web 可视化接入方式，是在 ROS 系统和浏览器之间增加一个 bridge 层。

典型例子包括：

- `rosbridge_suite`：把 ROS topic、service、action 等能力转换为 JSON over WebSocket / TCP 接口，供非 ROS 客户端访问。
- Foxglove Bridge：作为独立 WebSocket bridge，把 ROS 数据、参数、服务、图谱等暴露给 Foxglove 等可视化客户端。

RMT 项目采用同样的核心思想：不要让浏览器或普通 Web 后端直接耦合 ROS2 节点、DDS、算法进程、文件路径和终端输出，而是增加一个专门的桥接层，把底层 ROS/算法数据转换成前端稳定消费的 UI 聚合 topic。

## 2. 当前实现目标

当前阶段仍是本地 mock 系统，但已经把桥接层拆成独立进程。

目标是：

- ROS Bridge 独立运行，不内嵌在 Express Web 后端里。
- Web 后端只通过 WebSocket 订阅 ROS Bridge 的聚合 topic。
- 前端仍然只连接 Web 后端，不直接连接 ROS Bridge。
- mock 数据和真实 ROS2 数据共用同一套桥协议。
- 后续部署到服务器时，只替换 ROS Bridge 的 source 层，不改前端页面协议。

## 3. 当前进程结构

```text
Mock ROS Source
    ↓
Independent ROS Bridge Process
ws://127.0.0.1:5180/ros-bridge
    ↓
Web Backend RosBridgeClient
    ↓
Web Backend TopicStore
    ↓
REST API + Frontend WebSocket
    ↓
Vue UI
```

开发模式下由 `npm run dev` 同时启动三个进程：

```text
ros-bridge  -> backend/ros-bridge/server.js
backend     -> backend/server.js
frontend    -> Vite dev server
```

生产预览由 `npm run preview` 同时启动：

```text
ros-bridge  -> backend/ros-bridge/server.js
backend     -> backend/server.js
```

## 4. 模块说明

### 4.1 ROS Bridge 服务

文件：

```text
backend/ros-bridge/server.js
```

职责：

- 独立监听 WebSocket。
- 管理客户端订阅。
- 保存每个 topic 的最新消息。
- 新客户端订阅后立即补发最新快照。
- 暴露 `/health` 和 `/catalog` HTTP 端点。
- 从 source 接收底层数据，并转成 bridge topic 消息。

默认地址：

```text
ws://127.0.0.1:5180/ros-bridge
```

健康检查：

```text
http://127.0.0.1:5180/health
```

topic catalog：

```text
http://127.0.0.1:5180/catalog
```

### 4.2 Mock ROS Source

文件：

```text
backend/ros-bridge/sources/mockRosSource.js
```

职责：

- 模拟 ROS2 / 文件 / 进程状态。
- 每 2 秒发布一次 UI 聚合数据。
- 当前发布三个 topic：

```text
/rmt/ui/overview
/rmt/ui/business
/rmt/ui/logs
```

后续接入真实 ROS2 时，应新增真实 source，例如：

```text
backend/ros-bridge/sources/ros2CliSource.js
backend/ros-bridge/sources/rclpySource.py
backend/ros-bridge/sources/rclnodejsSource.js
```

### 4.3 Web 后端 RosBridgeClient

文件：

```text
backend/ros-bridge/client.js
```

职责：

- 作为 Web 后端中的 bridge 客户端。
- 连接独立 ROS Bridge 服务。
- 订阅 `/rmt/ui/*` 聚合 topic。
- 收到 topic 后写入 Web 后端 `TopicStore`。
- 断线后自动重连。

Web 后端现在不再直接启动 mock ROS adapter。

### 4.4 Web 后端 TopicStore

文件：

```text
backend/topics/topicStore.js
```

职责：

- 保存 Web 后端侧最新 UI 快照。
- 给 REST API 提供数据。
- 给前端 WebSocket bridge 提供广播来源。

注意：`TopicStore` 不是 ROS Bridge 本身，它只是 Web 后端内部的数据缓存。

### 4.5 前端 WebSocket Bridge

文件：

```text
backend/bridge/topicWebSocketBridge.js
```

职责：

- 给浏览器提供 `/ws/topics`。
- 处理前端订阅。
- 把 Web 后端 `TopicStore` 中的数据推给浏览器。

它和 ROS Bridge 是两层不同的 bridge：

```text
ROS Bridge：ROS/算法数据 -> Web 后端
Frontend WebSocket Bridge：Web 后端 -> 浏览器
```

## 5. Bridge 协议

### 5.1 客户端订阅

Web 后端连接 ROS Bridge 后发送：

```json
{
  "type": "subscribe",
  "topics": ["/rmt/ui/overview", "/rmt/ui/business", "/rmt/ui/logs"]
}
```

### 5.2 服务端确认订阅

```json
{
  "type": "subscribed",
  "topics": ["/rmt/ui/overview", "/rmt/ui/business", "/rmt/ui/logs"]
}
```

### 5.3 topic 消息

```json
{
  "type": "topic",
  "topic": "/rmt/ui/overview",
  "timestamp": "2026-07-08T12:00:00.000Z",
  "source": "mock-ros-bridge",
  "data": {}
}
```

### 5.4 topic catalog

连接后 ROS Bridge 会发送：

```json
{
  "type": "catalog",
  "mode": "mock",
  "topics": [
    {
      "name": "/rmt/ui/overview",
      "type": "rmt_msgs/Sam6dUrOverview",
      "description": "SAM-6D/UR7e 总控台聚合快照",
      "lastMessageAt": "2026-07-08T12:00:00.000Z"
    }
  ]
}
```

## 6. 为什么不让前端直接连 ROS Bridge

当前设计中，浏览器仍只连接 Web 后端。

原因：

- Web 后端可以做登录、权限、审计和操作保护。
- Web 后端可以提供 REST 快照，兼容页面首次加载。
- 前端不需要知道 ROS Bridge 部署在哪里。
- ROS Bridge 可以部署在机器人工作站内网，Web 后端再做受控转发。
- 后续如果底层从 mock 改成 rclpy、rosbridge_suite 或 Foxglove Bridge，前端不用改。

## 7. 后续真实 ROS2 接入方案

当前 `MockRosSource` 后续可以替换为真实 source。

推荐分两阶段。

### 7.1 第一阶段：ROS2 CLI Source

用 `child_process` 调用：

```bash
ros2 topic list
ros2 service list
ros2 action list
ros2 topic echo /joint_states
```

优点：

- 实现快。
- 不需要 Node 进程直接加入 ROS2 DDS。
- 适合先做健康检查。

缺点：

- 性能一般。
- 不适合高频数据。
- 解析 CLI 输出不如原生 API 稳定。

适合接入：

- ROS2 环境是否 source 成功。
- `/joint_states` 是否存在。
- `/compute_cartesian_path` service 是否存在。
- `/execute_trajectory` action 是否存在。
- controller action 是否存在。

### 7.2 第二阶段：原生 ROS2 Source

使用 Python `rclpy` 或 Node 的 ROS2 客户端实现真实订阅。

推荐用 Python `rclpy`，因为项目后续会运行在 ROS2 / Ubuntu / 机器人工作站环境中，Python ROS2 生态更自然。

可实现：

- 订阅 `/joint_states`。
- 查询 service/action。
- 读取 MoveIt 状态。
- 读取或触发 workflow service。
- 聚合视觉 JSON 和文件状态。
- 发布 `/rmt/ui/*` 聚合消息。

### 7.3 第三阶段：对接现成 Bridge

如果部署环境已经运行 `rosbridge_suite` 或 Foxglove Bridge，也可以让 RMT ROS Bridge 作为一个上层 adapter：

```text
ROS2
  ↓
rosbridge_suite / Foxglove Bridge
  ↓
RMT RosBridgeSource
  ↓
/rmt/ui/* 聚合 topic
  ↓
Web 后端
```

这样 RMT 仍然保持自己的 UI 聚合协议，不把前端直接绑死在某个通用 bridge 协议上。

## 8. 配置项

ROS Bridge 服务：

```text
ROS_BRIDGE_HOST=127.0.0.1
ROS_BRIDGE_PORT=5180
ROS_BRIDGE_PATH=/ros-bridge
ROS_BRIDGE_MODE=mock
```

Web 后端连接 ROS Bridge：

```text
ROS_BRIDGE_URL=ws://127.0.0.1:5180/ros-bridge
```

Web 后端：

```text
HOST=127.0.0.1
PORT=5177
```

前端：

```text
VITE_HOST=127.0.0.1
```

## 9. 本地运行

同时启动 ROS Bridge、Web 后端和前端：

```bash
npm run dev
```

只启动 ROS Bridge：

```bash
npm run dev:ros-bridge
```

只启动 Web 后端：

```bash
npm run dev:backend
```

只启动前端：

```bash
npm run dev:frontend
```

生产预览：

```bash
npm run build
npm run preview
```

## 10. 当前实现状态

已实现：

- 独立 ROS Bridge 进程。
- mock ROS source。
- topic catalog。
- topic subscribe / unsubscribe。
- 最新消息缓存和订阅补发。
- Web 后端 RosBridgeClient。
- Web 后端自动重连。
- 前端协议保持不变。

尚未实现：

- 真实 ROS2 topic 订阅。
- 真实 ROS2 service/action 调用。
- 真实进程管理。
- 真实日志流。
- 真实相机图像或点云流。
- 权限控制和控制指令审计。

## 11. 设计结论

当前项目已经从“Web 后端内嵌 mock adapter”升级为“独立 ROS Bridge 中间层 + Web 后端订阅”的结构。

这和 rosbridge_suite、Foxglove Bridge 的核心思想一致：通过独立桥接服务把 ROS 世界和 Web 世界隔开。但 RMT 没有直接暴露所有 ROS 原始 topic，而是先聚合成面向机械臂抓取 UI 的 `/rmt/ui/*` topic。这样可以降低前端复杂度，也方便以后把 mock 数据源替换成真实 ROS2 节点。

## 12. 参考项目

- rosbridge_suite: https://github.com/RobotWebTools/rosbridge_suite
- Foxglove ROS Bridge: https://github.com/foxglove/ros-foxglove-bridge

RMT 当前实现借鉴的是“独立 bridge 进程 + WebSocket 订阅 + ROS/Web 解耦”的架构边界。协议没有直接照搬 rosbridge_suite 或 Foxglove Bridge，而是针对本项目收敛为 `/rmt/ui/*` 聚合 topic。
