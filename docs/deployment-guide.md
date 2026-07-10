# RMT 前后端分离系统部署与真实数据接入指南

本文按 0 基础视角说明：这个项目现在怎么运行、怎样部署到真实服务器、mock 数据在哪里、后续怎样替换成真实 ROS2/算法/设备数据。

## 1. 先理解当前项目

当前项目由三部分组成：

```text
浏览器
  -> Nginx 反向代理
  -> Node Web Backend: backend/server.js
  -> Independent ROS Bridge: backend/ros-bridge/server.js
  -> MockRosSource: backend/ros-bridge/sources/mockRosSource.js
```

本地开发时有三个服务：

```text
前端 Vite 开发服务: http://127.0.0.1:5173
Web 后端/API 服务:   http://127.0.0.1:5177
ROS Bridge 服务:    ws://127.0.0.1:5180/ros-bridge
```

生产部署时不需要单独运行 Vite 前端服务。执行 `npm run build` 后，前端会生成到 `frontend/dist`，再由 `backend/server.js` 直接托管页面、API 和浏览器 WebSocket。

生产访问链路建议变成：

```text
用户浏览器访问 http://你的域名或服务器IP
  -> Nginx 监听 80/443
  -> 转发到 127.0.0.1:5177
  -> backend/server.js 提供页面、/api、/ws/topics
  -> backend/server.js 连接 127.0.0.1:5180/ros-bridge
  -> ros-bridge/server.js 当前读取 mock 数据，后续替换真实 source
```

## 2. 服务器准备

下面以 Ubuntu 22.04/24.04 服务器为例。

先登录服务器：

```bash
ssh 用户名@服务器IP
```

安装基础软件：

```bash
sudo apt update
sudo apt install -y git curl nginx
```

安装 Node.js。建议用 Node 20 LTS 或更高版本：

```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
node -v
npm -v
```

如果服务器同时要连接 ROS2、相机、机械臂，还需要另外安装 ROS2、设备 SDK、算法环境。Web 部署本身只要求 Node.js 和 Nginx。

## 3. 上传代码到服务器

推荐把项目放在一个固定目录，例如：

```bash
cd /home/server
git clone <你的仓库地址> RMT
cd /home/server/RMT
```

如果还没有 Git 仓库，也可以用 `scp` 或压缩包上传，但后续更新会麻烦一些。

如果你的服务器不接入公网，只在本地局域网或服务器本机运行，也完全可以用 Git 部署，不需要 GitHub/GitLab。关键是让服务器能访问一个 Git remote。

推荐做法是在本地服务器上建一个 bare 仓库，部署目录从这个 bare 仓库拉取：

```text
开发机或当前工作目录
  -> git push 到本地服务器 bare 仓库
  -> 服务器部署目录 git pull
```

在服务器上创建 bare 仓库：

```bash
sudo mkdir -p /srv/git
sudo chown -R $USER:$USER /srv/git
cd /srv/git
git init --bare rmt.git
```

在开发机或当前项目目录添加这个本地服务器 remote：

```bash
git remote add local-server 用户名@服务器IP:/srv/git/rmt.git
git push -u local-server main
```

然后在服务器上创建真正运行的部署目录：

```bash
cd /home/server
git clone /srv/git/rmt.git RMT
cd /home/server/RMT
```

以后开发机更新代码后：

```bash
git add .
git commit -m "说明本次修改"
git push local-server main
```

服务器部署目录更新：

```bash
cd /home/server/RMT
git pull
```

如果你的开发目录和服务器就是同一台机器，也可以直接本机克隆：

```bash
cd /home/server
git clone /home/lijialin/RMT RMT
```

但更推荐 bare 仓库方式，因为部署目录和开发目录互不干扰。

安装依赖：

```bash
npm install
```

构建前端：

```bash
npm run build
```

构建成功后应该出现：

```text
frontend/dist/index.html
frontend/dist/assets/...
```

## 4. 先在服务器上手动试运行

先开第一个终端，启动 ROS Bridge：

```bash
cd /home/server/RMT
ROS_BRIDGE_HOST=127.0.0.1 ROS_BRIDGE_PORT=5180 ROS_BRIDGE_MODE=mock node backend/ros-bridge/server.js
```

再开第二个终端，启动 Web 后端：

```bash
cd /home/server/RMT
HOST=127.0.0.1 PORT=5177 ROS_BRIDGE_URL=ws://127.0.0.1:5180/ros-bridge node backend/server.js
```

在服务器本机测试：

```bash
curl http://127.0.0.1:5177/api/overview
curl http://127.0.0.1:5180/health
```

能返回 JSON 就说明 Node 服务正常。

## 5. 用 systemd 长期运行服务

手动运行的进程关闭终端后会退出。生产服务器应该交给 systemd 管理，让服务开机自启、崩溃自动重启。

仓库里提供了模板：

```text
deploy/rmt-ros-bridge.service
deploy/rmt-api.service
```

复制到系统目录：

```bash
sudo cp /home/server/RMT/deploy/rmt-ros-bridge.service /etc/systemd/system/rmt-ros-bridge.service
sudo cp /home/server/RMT/deploy/rmt-api.service /etc/systemd/system/rmt-api.service
```

如果你的项目路径或 Linux 用户名不是 `/home/server/RMT` 和 `server`，先编辑这两个文件：

```bash
sudo nano /etc/systemd/system/rmt-ros-bridge.service
sudo nano /etc/systemd/system/rmt-api.service
```

启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now rmt-ros-bridge
sudo systemctl enable --now rmt-api
```

查看状态：

```bash
systemctl status rmt-ros-bridge
systemctl status rmt-api
```

查看日志：

```bash
journalctl -u rmt-ros-bridge -f
journalctl -u rmt-api -f
```

## 6. 配置 Nginx 让外部浏览器访问

仓库里提供了模板：

```text
deploy/nginx-rmt.conf
```

复制到 Nginx 配置目录：

```bash
sudo cp /home/server/RMT/deploy/nginx-rmt.conf /etc/nginx/sites-available/rmt.conf
```

编辑配置：

```bash
sudo nano /etc/nginx/sites-available/rmt.conf
```

把这一行：

```nginx
server_name _;
```

改成你的域名或服务器 IP。例如：

```nginx
server_name 192.168.1.50;
```

或者：

```nginx
server_name rmt.example.com;
```

启用站点：

```bash
sudo ln -s /etc/nginx/sites-available/rmt.conf /etc/nginx/sites-enabled/rmt.conf
sudo nginx -t
sudo systemctl reload nginx
```

浏览器打开：

```text
http://服务器IP
```

如果你配置了域名：

```text
http://你的域名
```

## 7. 防火墙和端口

对外只建议开放 Nginx 的 80/443 端口。

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
sudo ufw status
```

不要直接把 `5177` 和 `5180` 暴露到公网。它们只监听 `127.0.0.1`，只允许服务器本机访问，这样更安全。

## 8. 这个项目的 mock 数据在哪里

当前 mock 入口有两层：

```text
backend/ros-bridge/sources/mockRosSource.js
backend/topics/mockData.js
```

`mockRosSource.js` 每 2 秒生成一次 UI topic：

```text
/rmt/ui/overview
/rmt/ui/business
/rmt/ui/logs
```

真正的 mock 内容在：

```text
backend/topics/mockData.js
```

前端只关心这 3 个 UI 聚合 topic，不直接关心内部 ROS2 topic、算法目录、相机 SDK 或进程实现。

这是一种合理架构：真实接入时优先替换 source 层，不要让前端直接读取 ROS2 或本机文件。

## 9. 如何替换成真实使用场景

推荐按“先读取真实状态，再接控制命令”的顺序做，不要一上来就让页面按钮能控制机械臂。

### 第一步：确定真实数据清单

先列出页面每个区域需要的数据来自哪里：

```text
系统状态       -> 进程管理器/systemd/脚本状态
6 个进程状态   -> ps、systemd、supervisor、日志文件
相机状态       -> Photoneo SDK、采集目录、响应 JSON
视觉结果       -> /tmp/grasp_target.json、/tmp/grasp_target_finetune.json
ROS2 健康      -> ros2 topic list/info、rclpy/rclnodejs 订阅
机械臂状态     -> /joint_states、UR driver 状态、MoveIt 状态
运行历史       -> JSONL/CSV/数据库
实时日志       -> 进程 stdout/stderr、日志文件 tail
控制命令       -> 启停脚本、stdin g/r/s/q、ROS2 service/action
```

### 第二步：保持前端数据格式不变

前端现在已经写好了字段读取逻辑。真实数据接入时，尽量继续输出同样结构：

```js
{
  type: "topic",
  topic: "/rmt/ui/overview",
  timestamp: new Date().toISOString(),
  source: "real-ros-bridge",
  data: {
    mode: "production",
    system: {},
    processes: [],
    trend: {}
  }
}
```

也就是说，真实 source 要做的是：

```text
真实 ROS2/算法/设备数据 -> 整理成 overview/business/logs -> emit("topic", message)
```

而不是重写整个前端。

### 第三步：新增真实 source

当前 `backend/ros-bridge/server.js` 只支持 `ROS_BRIDGE_MODE=mock`。要接真实数据，建议新增一个 source，例如：

```text
backend/ros-bridge/sources/realRosSource.js
```

它的基本形状应和 `MockRosSource` 一样：

```js
const { EventEmitter } = require("events");
const { uiTopics } = require("../topics");

class RealRosSource extends EventEmitter {
  start() {
    // 1. 连接 ROS2、读取 JSON 文件、订阅日志、检查进程
    // 2. 定时或按事件生成 /rmt/ui/overview、/rmt/ui/business、/rmt/ui/logs
  }

  stop() {
    // 关闭定时器、连接、文件监听等资源
  }

  publish(topic, data) {
    this.emit("topic", {
      type: "topic",
      topic,
      timestamp: new Date().toISOString(),
      source: "real-ros-bridge",
      data
    });
  }
}

module.exports = { RealRosSource };
```

然后修改 `backend/ros-bridge/server.js`，让它支持：

```bash
ROS_BRIDGE_MODE=real
```

### 第四步：先接只读数据

优先接这些低风险数据：

```text
GET /api/overview
GET /api/business
GET /api/logs
WebSocket /ws/topics
```

验证页面能看到真实状态后，再接：

```text
POST /api/system/start
POST /api/system/stop
POST /api/processes/:processId/start
POST /api/processes/:processId/stop
POST /api/workflow/run-once
POST /api/workflow/start-loop
POST /api/workflow/stop-loop
POST /api/workflow/quit
```

控制类接口必须做权限、白名单、互锁和危险动作确认，不能直接把任意前端输入传给 shell。

## 10. mock 接口到真实接口的修改位置

这些接口现在直接返回 mock 接受结果：

```text
backend/server.js
  POST /api/login
  POST /api/system/start
  POST /api/system/stop
  POST /api/processes/start-all
  POST /api/processes/stop-all
  POST /api/processes/:processId/:action
  POST /api/processes/:processId/stdin
  POST /api/workflow/:command
```

实际使用时建议拆出服务层，例如：

```text
backend/services/authService.js
backend/services/processService.js
backend/services/workflowService.js
```

让 `server.js` 只负责 HTTP 路由，真实逻辑放到 service 里。

## 11. 登录和安全

当前登录是 mock：

```text
任意用户名/密码 -> mock-rmt-token
```

真实部署必须至少做这几件事：

```text
1. 用户名密码不能写死在前端
2. 密码要哈希存储，例如 bcrypt
3. token 要有过期时间，例如 JWT 或服务端 session
4. 控制接口要校验 token
5. Nginx 建议开启 HTTPS
6. 机械臂控制接口只允许内网访问或 VPN 访问
```

如果只是实验室局域网演示，最低限度也要在 Nginx 加 Basic Auth 或只允许固定 IP 段访问。

## 12. 每次更新代码后的发布流程

以后改完代码，服务器上按这个流程更新：

```bash
cd /home/server/RMT
git pull
npm install
npm run build
sudo systemctl restart rmt-ros-bridge
sudo systemctl restart rmt-api
```

检查服务：

```bash
systemctl status rmt-ros-bridge
systemctl status rmt-api
curl http://127.0.0.1:5177/api/overview
```

浏览器强制刷新页面。

## 13. 常见问题

### 页面能打开，但 WS 显示 offline

检查：

```bash
journalctl -u rmt-api -f
curl http://127.0.0.1:5180/health
```

常见原因：

```text
1. rmt-ros-bridge 没启动
2. ROS_BRIDGE_URL 写错
3. Nginx 没配置 WebSocket Upgrade
```

### 浏览器访问不到页面

检查：

```bash
sudo nginx -t
systemctl status nginx
systemctl status rmt-api
curl http://127.0.0.1:5177
```

常见原因：

```text
1. Nginx 没 reload
2. 防火墙没开放 80/443
3. server_name 不匹配
4. rmt-api 没启动
```

### 页面还是 mock 数据

这是当前正常行为。因为 `rmt-ros-bridge.service` 里配置的是：

```text
ROS_BRIDGE_MODE=mock
```

需要实现真实 source 后再改成：

```text
ROS_BRIDGE_MODE=real
```

### API 返回空对象

后端的 `TopicStore` 需要 ROS Bridge 推送数据后才有内容。先确认：

```bash
curl http://127.0.0.1:5180/health
journalctl -u rmt-api -f
```

如果 ROS Bridge 没连上，`/api/overview` 可能返回空数据。
