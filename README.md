# Robotic Manipulation Terminal

机械臂抓取零件的前后端分离可视化系统原型。当前版本先按“机械臂相机、环境相机、运动规划算法、六个终端状态、机械臂控制、任务规划、日志监控”的业务假设搭建独立 ROS Bridge mock source，后续可以把 ROS Bridge source 替换成真实 ROS2 topic/service/action 适配层。

## 技术栈

- 前端：Vue 3 + Vite
- 图表：ECharts，用于算法延迟、FPS、成功率、规划代价等趋势监控
- 后端：Express + Node HTTP 服务，提供 REST 快照、前端 WebSocket bridge 和生产构建后的静态文件托管
- ROS Bridge：独立 Node WebSocket 中间层，当前使用 mock source，后续替换为真实 ROS2 source

## 数据架构

当前实现把算法/ROS 数据先在独立 ROS Bridge 中 topic 化，再由 Web 后端转发给 UI：

```text
算法/ROS2 节点或 mock source
  -> Independent ROS Bridge
  -> Web Backend RosBridgeClient
  -> TopicStore
  -> REST API + Frontend WebSocket Bridge
  -> 前端订阅r
```

- `backend/ros-bridge/server.js`：独立 ROS Bridge 服务，默认监听 `ws://127.0.0.1:5180/ros-bridge`。
- `backend/ros-bridge/sources/mockRosSource.js`：当前 mock ROS source，模拟 ROS2/算法/进程数据发布 UI 聚合 topic。
- `backend/ros-bridge/client.js`：Web 后端中的 ROS Bridge 客户端，订阅独立 bridge 并写入 `TopicStore`。
- `backend/topics/topicStore.js`：内存 topic 仓库，负责发布、读取和 catalog 管理。
- `backend/bridge/topicWebSocketBridge.js`：Web 后端到浏览器的 WebSocket bridge，只做订阅和转发。
- 前端只订阅 `/rmt/ui/*` 这类 UI 聚合 topic，不直接耦合算法内部 topic 或算法实现。

真实 ROS2 接入时，替换 ROS Bridge 的 source 层即可；UI、REST API 和浏览器 WebSocket 协议可以保持稳定。

## 页面

- 登录界面：机械臂抓取系统操作员登录
- 首页总览：六个终端状态、三个算法状态、机械臂状态、当前任务状态、趋势图
- 业务界面：机械臂相机、环境相机、机械臂控制、任务规划、算法监控、ROS Topic 草案
- 日志界面：系统日志列表和级别过滤

## 本地开发

首次运行先安装依赖：

```bash
npm install
```

同时启动 ROS Bridge、后端和前端：

```bash
npm run dev
```

打开：

```text
http://127.0.0.1:5173
```

开发模式下：

- 前端 Vite 服务：`http://127.0.0.1:5173`
- 后端 API：`http://127.0.0.1:5177`
- 独立 ROS Bridge：`ws://127.0.0.1:5180/ros-bridge`
- 浏览器 WebSocket bridge：`ws://127.0.0.1:5177/ws/topics`
- Vite 会把 `/api` 和 `/ws` 代理到后端

也可以分别启动：

```bash
npm run dev:ros-bridge
npm run dev:backend
npm run dev:frontend
```

## 生产预览

```bash
npm run build
npm run preview
```

然后打开：

```text
http://127.0.0.1:5177
```

## API 草案

- `POST /api/login`
- `GET /api/overview`
- `GET /api/business`
- `GET /api/logs`
- `GET /api/topics`

## ROS Bridge 协议

独立 ROS Bridge 地址：

```text
ws://127.0.0.1:5180/ros-bridge
```

Web 后端会订阅：

```json
{
  "type": "subscribe",
  "topics": ["/rmt/ui/overview", "/rmt/ui/business", "/rmt/ui/logs"]
}
```

ROS Bridge 推送消息：

```json
{
  "type": "topic",
  "topic": "/rmt/ui/overview",
  "timestamp": "2026-07-06T06:08:14.000Z",
  "source": "mock-ros-bridge",
  "data": {}
}
```

## WebSocket Topic 协议

浏览器连接 Web 后端地址：

```text
ws://127.0.0.1:5177/ws/topics
```

订阅：

```json
{
  "type": "subscribe",
  "topics": ["/rmt/ui/overview", "/rmt/ui/business", "/rmt/ui/logs"]
}
```

推送消息：

```json
{
  "type": "topic",
  "topic": "/rmt/ui/overview",
  "timestamp": "2026-07-06T06:08:14.000Z",
  "source": "mock-ros-bridge",
  "data": {}
}
```
