import os
import subprocess
import sys
import time
from pathlib import Path

import uno
from com.sun.star.awt import Point, Size
from com.sun.star.beans import PropertyValue
from com.sun.star.connection import NoConnectException


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "weekly-ui-report-20260707" / "editable"
PPTX = OUT / "SAM6D_UR7e_UI_Weekly_Report_20260707_editable.pptx"
PDF = OUT / "SAM6D_UR7e_UI_Weekly_Report_20260707_editable.pdf"

PAGE_W = 33867
PAGE_H = 19050

COLORS = {
    "bg": 0xEFF3F5,
    "white": 0xFFFFFF,
    "text": 0x1F2A35,
    "muted": 0x657383,
    "line": 0xCFD8DE,
    "teal": 0x176B7D,
    "green": 0x2F8F55,
    "yellow": 0xD49324,
    "red": 0xB33A3A,
    "violet": 0x7B5195,
    "steel": 0x4F6777,
}


def prop(name, value):
    p = PropertyValue()
    p.Name = name
    p.Value = value
    return p


def file_url(path):
    return uno.systemPathToFileUrl(str(path))


def start_office():
    profile = OUT / "lo-profile"
    profile.mkdir(parents=True, exist_ok=True)
    cmd = [
        "libreoffice",
        "--headless",
        "--invisible",
        "--norestore",
        "--nodefault",
        f"-env:UserInstallation={file_url(profile)}",
        "--accept=socket,host=127.0.0.1,port=2002;urp;StarOffice.ComponentContext",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def connect_office():
    local_ctx = uno.getComponentContext()
    resolver = local_ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local_ctx
    )
    last_error = None
    for _ in range(60):
        try:
            ctx = resolver.resolve(
                "uno:socket,host=127.0.0.1,port=2002;urp;StarOffice.ComponentContext"
            )
            smgr = ctx.ServiceManager
            desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
            return ctx, desktop
        except NoConnectException as exc:
            last_error = exc
            time.sleep(0.2)
    raise RuntimeError(f"LibreOffice UNO connection failed: {last_error}")


def set_prop(obj, name, value):
    try:
        setattr(obj, name, value)
    except Exception:
        try:
            obj.setPropertyValue(name, value)
        except Exception:
            pass


class Deck:
    def __init__(self, doc):
        self.doc = doc
        self.pages = doc.getDrawPages()
        first = self.pages.getByIndex(0)
        self._clear(first)
        self.slides = [first]
        self._setup_page(first)

    def _setup_page(self, page):
        set_prop(page, "Width", PAGE_W)
        set_prop(page, "Height", PAGE_H)
        set_prop(page, "Background", True)
        set_prop(page, "FillColor", COLORS["bg"])

    def _clear(self, page):
        for idx in reversed(range(page.getCount())):
            page.remove(page.getByIndex(idx))

    def page(self):
        if len(self.slides) == 1 and self.slides[0].getCount() == 0:
            page = self.slides[0]
        else:
            page = self.pages.insertNewByIndex(self.pages.getCount())
            self.slides.append(page)
        self._setup_page(page)
        return page

    def add_shape(self, page, service, x, y, w, h):
        shape = self.doc.createInstance(service)
        shape.setPosition(Point(int(x), int(y)))
        shape.setSize(Size(int(w), int(h)))
        page.add(shape)
        return shape

    def rect(self, page, x, y, w, h, fill, line=None):
        s = self.add_shape(page, "com.sun.star.drawing.RectangleShape", x, y, w, h)
        set_prop(s, "FillColor", fill)
        set_prop(s, "FillStyle", 1)
        set_prop(s, "LineColor", line if line is not None else fill)
        set_prop(s, "LineWidth", 45 if line else 0)
        return s

    def text(self, page, x, y, w, h, content, size=24, color=None, bold=False, align=0):
        s = self.add_shape(page, "com.sun.star.drawing.TextShape", x, y, w, h)
        s.String = content
        set_prop(s, "FillStyle", 0)
        set_prop(s, "LineStyle", 0)
        set_prop(s, "CharFontName", "Noto Sans CJK SC")
        set_prop(s, "CharHeight", float(size))
        set_prop(s, "CharColor", color if color is not None else COLORS["text"])
        set_prop(s, "CharWeight", 150.0 if bold else 100.0)
        set_prop(s, "ParaAdjust", align)
        set_prop(s, "TextAutoGrowHeight", False)
        set_prop(s, "TextWordWrap", True)
        return s

    def line(self, page, x1, y1, x2, y2, color=None, width=80):
        s = self.add_shape(page, "com.sun.star.drawing.LineShape", x1, y1, x2 - x1, y2 - y1)
        set_prop(s, "LineColor", color if color is not None else COLORS["steel"])
        set_prop(s, "LineWidth", width)
        return s

    def header(self, page, title, subtitle=""):
        self.rect(page, 0, 0, PAGE_W, 1850, COLORS["white"], COLORS["line"])
        self.text(page, 1200, 520, 8000, 500, "本周工作汇报", 18, COLORS["teal"], True)
        self.text(page, PAGE_W - 11800, 520, 10600, 500, "SAM-6D + Photoneo + UR7e UI", 17, COLORS["muted"], False, 2)
        self.text(page, 1200, 2450, 24000, 850, title, 34, COLORS["text"], True)
        if subtitle:
            self.text(page, 1240, 3450, 25000, 600, subtitle, 18, COLORS["muted"])

    def card(self, page, x, y, w, h, title, body="", accent="teal"):
        self.rect(page, x, y, w, h, COLORS["white"], COLORS["line"])
        self.rect(page, x, y, 180, h, COLORS[accent])
        self.text(page, x + 420, y + 360, w - 660, 540, title, 22, COLORS["text"], True)
        if body:
            self.text(page, x + 420, y + 1050, w - 660, h - 1250, body, 16, COLORS["muted"])

    def bullets(self, page, x, y, items, size=19, accent="teal", width=12800, gap=820):
        for item in items:
            self.rect(page, x, y + 150, 150, 150, COLORS[accent])
            self.text(page, x + 360, y, width, 620, item, size, COLORS["text"])
            y += gap


def slide_title(deck):
    p = deck.page()
    deck.rect(p, 0, 0, PAGE_W, PAGE_H, 0xE9EEF1)
    deck.text(p, 1300, 1600, 5000, 500, "Robotic Manipulation Terminal", 20, COLORS["teal"], True)
    deck.text(p, 1300, 2700, 26000, 1900, "SAM-6D + Photoneo + UR7e\n可视化控制台", 46, COLORS["text"], True)
    deck.text(p, 1350, 5200, 21000, 800, "本周工作汇报 | 前后端分离架构与本机 mock 原型", 23, COLORS["muted"])
    deck.card(p, 1300, 11200, 9300, 3200, "本周定位", "把原本需要人工打开和观察的 6 个终端，收敛为一个可操作、可监控、可追溯的机器人运行控制台。", "teal")
    deck.card(p, 12100, 11200, 9300, 3200, "当前阶段", "本机 mock 数据标记和 UI 设计完成；后续移植到服务器时替换真实进程、文件和 ROS2 适配层。", "green")
    deck.card(p, 22900, 11200, 8600, 3200, "交付形式", "Vue 前端 + 独立 ROS Bridge mock source + WebSocket Topic Bridge + 可回滚快照。", "violet")


def slide_done(deck):
    p = deck.page()
    deck.header(p, "本周完成内容", "从业务梳理到可运行 UI 原型")
    deck.card(p, 1200, 5200, 14800, 10800, "业务与架构", accent="teal")
    deck.bullets(p, 1800, 6500, [
        "读懂 SAM-6D + Photoneo + UR7e 抓取/装配业务流程。",
        "明确 6 个终端职责和启动/停止顺序。",
        "根据 SYSTEM_UI_ARCHITECTURE.md 收敛页面信息架构。",
        "完成 system / processes / photoneo / vision / robot / workflow / history 数据模型。",
    ], width=12400)
    deck.card(p, 17800, 5200, 14800, 10800, "界面与交互", accent="green")
    deck.bullets(p, 18400, 6500, [
        "完成 4 个页面：运行总控、视觉与位姿、机器人状态、日志与历史。",
        "区分两个物理相机与两个算法位姿结果。",
        "增加最新帧/视频预览窗口。",
        "优化登录页、字号层级、按钮 hover / active / focus 反馈。",
    ], width=12400, accent="green")


def slide_arch(deck):
    p = deck.page()
    deck.header(p, "前后端分离总体架构", "UI 不直接耦合算法代码，后续通过 adapter 替换数据来源")
    deck.card(p, 1400, 6200, 5200, 3000, "前端 Vue 3", "4 个页面\nREST 操作\nWebSocket 订阅", "teal")
    deck.card(p, 8800, 6200, 5700, 3000, "Node UI 后端", "HTTP API\nTopicStore\nWebSocket Bridge", "violet")
    deck.card(p, 17000, 4200, 5600, 2300, "ProcessManager", "启动/停止/重启\nstdin g/r/s/q", "green")
    deck.card(p, 17000, 7200, 5600, 2300, "FileStateReader", "/tmp/*.json\n/dev/shm 图像目录", "yellow")
    deck.card(p, 17000, 10200, 5600, 2300, "Ros2HealthChecker", "topic / service / action\n/joint_states", "steel")
    deck.card(p, 25200, 7200, 5600, 3200, "6 个业务进程", "Photoneo\nSAM-6D\nMoveIt\nPick-place", "red")
    for x1, y1, x2, y2 in [(6600, 7700, 8800, 7700), (14500, 7700, 17000, 5350), (14500, 7700, 17000, 8350), (14500, 7700, 17000, 11350), (22600, 5350, 25200, 8000), (22600, 8350, 25200, 8500), (22600, 11350, 25200, 9200)]:
        deck.line(p, x1, y1, x2, y2, COLORS["steel"])
    deck.bullets(p, 1400, 15050, [
        "前端只消费稳定 UI 聚合数据，不解析算法内部细节。",
        "本机阶段用 mock adapter，服务器阶段替换为 manifest + 进程 + 文件 + ROS2 adapter。",
    ], size=18, width=27000)


def slide_flow(deck):
    p = deck.page()
    deck.header(p, "业务技术流程图", "采集、识别、规划、执行、追溯")
    labels = [
        ("全景相机 / Photoneo", "采集 DepthMap / Texture\n/dev/shm/photoneo_data", "teal"),
        ("主视觉 SAM-6D", "分割 + 6D 位姿估计\n/tmp/grasp_target.json", "green"),
        ("Pick-place 主流程", "读取目标位姿\n触发 g/r/s/q 控制", "violet"),
        ("UR Driver + MoveIt", "笛卡尔路径规划\n轨迹执行 action", "steel"),
        ("抓取 / 装配", "S0-S10 阶段执行\nYOLO/Seg 伺服可选", "red"),
    ]
    x = 1100
    prev = None
    for title, body, accent in labels:
        deck.card(p, x, 5600, 5600, 3000, title, body, accent)
        if prev is not None:
            deck.line(p, prev + 5600, 7100, x, 7100, COLORS["steel"])
        prev = x
        x += 6400
    deck.card(p, 5000, 11300, 6500, 2700, "微调相机", "抓取后到微调位\n/dev/shm/photoneo_data_finetune", "yellow")
    deck.card(p, 13600, 11300, 7600, 2700, "微调视觉 + TEASER++", "输出 refined pose\n/tmp/grasp_target_finetune.json", "green")
    deck.card(p, 23600, 11300, 6500, 2700, "位姿修正", "计算装配补偿\n写入 JSONL/CSV 记录", "violet")
    deck.line(p, 11500, 12650, 13600, 12650, COLORS["steel"])
    deck.line(p, 21200, 12650, 23600, 12650, COLORS["steel"])
    deck.text(p, 1300, 16200, 28500, 600, "UI 关注点：每一步是否在线、是否新鲜、是否 selected、失败原因是什么、日志如何追溯。", 20, COLORS["muted"], True)


def slide_pages(deck):
    p = deck.page()
    deck.header(p, "页面规划与交互设计", "一页主控，三页辅助")
    pages = [
        ("运行总控", "系统 ready 判断\n6 进程状态\n启动/停止/g/r/s/q\n核心日志摘要", "teal"),
        ("视觉与位姿", "两个物理相机最新帧\n相机采集状态\n主视觉位姿结果\n微调位姿结果", "green"),
        ("机器人状态", "UR7e 连接\nROS2 健康检查\nMoveIt 状态\n运动配置 YAML", "steel"),
        ("日志与历史", "实时日志筛选\n运行历史\nCSV/JSONL 文件记录\n失败追溯", "violet"),
    ]
    x = 1200
    for title, body, accent in pages:
        deck.card(p, x, 5300, 7200, 7200, title, body, accent)
        x += 8000
    deck.bullets(p, 1300, 14450, [
        "明确“两个物理相机”和“两个算法结果”的区别，避免误解。",
        "登录页全屏化，保留机器人工作站背景图，增强现场系统识别度。",
        "按钮和卡片增加 hover / active / focus 反馈，提升操作可感知性。",
    ], size=19, width=28000)


def slide_api(deck):
    p = deck.page()
    deck.header(p, "接口与数据模型", "先 mock 数据，后替换服务器适配层")
    deck.card(p, 1200, 5000, 14500, 11000, "REST API", accent="teal")
    apis = [
        "/api/system/status",
        "/api/system/start / stop",
        "/api/processes / {id}/start|stop|restart",
        "/api/workflow/run-once|start-loop|stop-loop|quit",
        "/api/vision/main / finetune",
        "/api/photoneo/status",
        "/api/robot/status / api/ros2/health",
        "/api/history/runs / api/files/records",
    ]
    y = 6200
    for api in apis:
        deck.text(p, 1900, y, 12500, 520, api, 20, COLORS["text"], True)
        y += 1050
    deck.card(p, 17800, 5000, 14500, 11000, "UI 聚合数据模型", accent="violet")
    items = [
        "system：状态机 READY / RUNNING / DEGRADED / ERROR",
        "processes：6 个脚本进程、PID、健康检查、日志摘要",
        "photoneo：两个相机/目录最新帧、scan、response JSON",
        "vision：主视觉/微调位姿、selected、score、coverage、TEASER++",
        "robot：UR、ROS2、MoveIt、关节状态、运动配置",
        "history：run_id、结果、失败阶段、文件记录",
    ]
    deck.bullets(p, 18450, 6200, items, size=19, accent="violet", width=12300, gap=1250)


def slide_delivery(deck):
    p = deck.page()
    deck.header(p, "本周交付物与验证", "代码、快照、构建结果")
    items = [
        ("前端页面", "Vue 单页应用，4 个业务页面，登录页和交互样式完成", "teal"),
        ("独立 ROS Bridge", "Node WebSocket Bridge + mock source + Web 后端订阅", "green"),
        ("架构文档对齐", "页面、接口、数据来源与 SYSTEM_UI_ARCHITECTURE.md 对齐", "violet"),
        ("版本快照", "v1 mock、v2 architecture、v3 layout 均已保存", "yellow"),
    ]
    coords = [(1300, 5200), (17600, 5200), (1300, 9000), (17600, 9000)]
    for (title, body, accent), (x, y) in zip(items, coords):
        deck.card(p, x, y, 14500, 2900, title, body, accent)
    deck.card(p, 1300, 13700, 30800, 2100, "验证结果", "npm run build 通过；本地预览 http://127.0.0.1:5173/；新增 photoneo preview mock 字段可返回。", "green")


def slide_next(deck):
    p = deck.page()
    deck.header(p, "下周计划与风险", "从本机 mock 走向服务器可运行")
    deck.card(p, 1200, 5000, 14800, 11000, "下周开发计划", accent="teal")
    deck.bullets(p, 1800, 6200, [
        "实现 ManifestLoader：读取 process_manifest.yaml，生成真实进程卡片。",
        "实现 ProcessManager：spawn 6 个脚本、捕获 stdout/stderr、保留 pick_place stdin。",
        "实现 FileStateReader：读取 /tmp/*.json、扫描 /dev/shm/photoneo_data* 最新帧。",
        "实现 Ros2HealthChecker：先用 ros2 CLI 检查 topic/service/action。",
        "将相机最新帧接口接到真实 Texture 图片，补 depth 伪彩色预览。",
    ], size=19, width=12400)
    deck.card(p, 17800, 5000, 14500, 11000, "风险与注意事项", accent="red")
    deck.bullets(p, 18400, 6500, [
        "服务器依赖强：ROS2 Humble、Conda、SAM-6D、Photoneo SDK、UR driver 路径需统一。",
        "真实机器人安全边界：UI 只做流程控制，不能替代硬件急停和示教器安全链路。",
        "视频/图片刷新性能：Photoneo 目录文件较大，需做缩略图和缓存。",
    ], size=21, width=12200, accent="red", gap=1500)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proc = start_office()
    try:
        _, desktop = connect_office()
        doc = desktop.loadComponentFromURL("private:factory/simpress", "_blank", 0, ())
        deck = Deck(doc)
        for fn in [slide_title, slide_done, slide_arch, slide_flow, slide_pages, slide_api, slide_delivery, slide_next]:
            fn(deck)
        doc.storeAsURL(file_url(PPTX), (prop("FilterName", "Impress MS PowerPoint 2007 XML"),))
        doc.storeToURL(file_url(PDF), (prop("FilterName", "impress_pdf_Export"),))
        doc.close(True)
        print(PPTX)
        print(PDF)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
