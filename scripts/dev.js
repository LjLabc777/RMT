const { spawn } = require("child_process");

const processes = [
  {
    name: "ros-bridge",
    command: process.execPath,
    args: ["backend/ros-bridge/server.js"],
    env: {
      ROS_BRIDGE_PORT: process.env.ROS_BRIDGE_PORT || "5180",
      ROS_BRIDGE_HOST: process.env.ROS_BRIDGE_HOST || "127.0.0.1",
      ROS_BRIDGE_MODE: process.env.ROS_BRIDGE_MODE || "mock"
    }
  },
  {
    name: "backend",
    command: process.execPath,
    args: ["backend/server.js"],
    env: {
      PORT: process.env.API_PORT || "5177",
      HOST: process.env.API_HOST || "127.0.0.1",
      ROS_BRIDGE_URL: process.env.ROS_BRIDGE_URL || `ws://${process.env.ROS_BRIDGE_HOST || "127.0.0.1"}:${process.env.ROS_BRIDGE_PORT || 5180}/ros-bridge`
    }
  },
  {
    name: "frontend",
    command: process.platform === "win32" ? "npx.cmd" : "npx",
    args: ["vite", "--config", "frontend/vite.config.mjs", "--host", process.env.VITE_HOST || "127.0.0.1"]
  }
];

const children = processes.map((item) => {
  const child = spawn(item.command, item.args, {
    cwd: process.cwd(),
    env: { ...process.env, ...item.env },
    stdio: ["inherit", "pipe", "pipe"]
  });

  child.stdout.on("data", (chunk) => {
    process.stdout.write(`[${item.name}] ${chunk}`);
  });

  child.stderr.on("data", (chunk) => {
    process.stderr.write(`[${item.name}] ${chunk}`);
  });

  child.on("exit", (code) => {
    if (code !== 0 && !shuttingDown) {
      console.error(`[${item.name}] exited with code ${code}`);
      shutdown(code || 1);
    }
  });

  return child;
});

let shuttingDown = false;

function shutdown(code = 0) {
  shuttingDown = true;
  children.forEach((child) => {
    if (!child.killed) child.kill("SIGTERM");
  });
  setTimeout(() => process.exit(code), 200);
}

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));
