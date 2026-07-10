import math
import os
import textwrap
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "weekly-ui-report-20260707"
SLIDE_DIR = OUT / "slides"
PPTX_PATH = OUT / "SAM6D_UR7e_UI_Weekly_Report_20260707.pptx"
MD_PATH = OUT / "SAM6D_UR7e_UI_Weekly_Report_20260707.md"

W, H = 1920, 1080
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MED = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

BG = (239, 243, 245)
TEXT = (31, 42, 53)
MUTED = (93, 109, 124)
TEAL = (23, 107, 125)
GREEN = (47, 143, 85)
YELLOW = (212, 147, 36)
RED = (179, 58, 58)
VIOLET = (123, 81, 149)
STEEL = (79, 103, 119)
WHITE = (255, 255, 255)
LINE = (207, 216, 222)
SOFT = (247, 250, 251)


def font(size, weight="reg"):
    path = {"reg": FONT_REG, "med": FONT_MED, "bold": FONT_BOLD}[weight]
    return ImageFont.truetype(path, size)


def rounded(draw, xy, r, fill, outline=None, width=1):
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)


def text(draw, xy, content, size=32, fill=TEXT, weight="reg", anchor=None):
    draw.text(xy, content, font=font(size, weight), fill=fill, anchor=anchor)


def wrap_lines(content, size, width_chars):
    lines = []
    for para in content.split("\n"):
        if not para:
            lines.append("")
        else:
            lines.extend(textwrap.wrap(para, width=width_chars, break_long_words=False))
    return lines


def paragraph(draw, x, y, content, size=30, fill=TEXT, weight="reg", width_chars=34, line_gap=12):
    line_h = size + line_gap
    for line in wrap_lines(content, size, width_chars):
        text(draw, (x, y), line, size=size, fill=fill, weight=weight)
        y += line_h
    return y


def bullet_list(draw, x, y, items, size=30, fill=TEXT, accent=TEAL, width_chars=42, gap=14):
    for item in items:
        rounded(draw, (x, y + 10, x + 10, y + 20), 5, accent)
        y = paragraph(draw, x + 28, y, item, size=size, fill=fill, width_chars=width_chars, line_gap=9)
        y += gap
    return y


def base_slide(title, subtitle="", section="本周工作汇报"):
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 104), fill=WHITE)
    draw.line((0, 104, W, 104), fill=LINE, width=2)
    text(draw, (70, 34), section, size=26, fill=TEAL, weight="bold")
    text(draw, (70, 142), title, size=48, fill=TEXT, weight="bold")
    if subtitle:
        text(draw, (72, 205), subtitle, size=24, fill=MUTED, weight="reg")
    text(draw, (W - 70, 48), "SAM-6D + Photoneo + UR7e UI", size=22, fill=MUTED, weight="med", anchor="ra")
    return img, draw


def card(draw, x, y, w, h, title, body=None, accent=TEAL):
    rounded(draw, (x, y, x + w, y + h), 14, WHITE, LINE, 2)
    draw.rectangle((x, y, x + 10, y + h), fill=accent)
    text(draw, (x + 28, y + 24), title, size=28, fill=TEXT, weight="bold")
    if body:
        paragraph(draw, x + 28, y + 72, body, size=22, fill=MUTED, width_chars=max(18, w // 24), line_gap=8)


def arrow(draw, x1, y1, x2, y2, color=STEEL, width=5):
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    length = 18
    a1 = ang + math.pi * 0.82
    a2 = ang - math.pi * 0.82
    p1 = (x2 + length * math.cos(a1), y2 + length * math.sin(a1))
    p2 = (x2 + length * math.cos(a2), y2 + length * math.sin(a2))
    draw.polygon([(x2, y2), p1, p2], fill=color)


def slide_1():
    img, draw = base_slide("SAM-6D + Photoneo + UR7e 可视化控制台", "本周工作汇报 | 运行控制台 UI 架构与本机 mock 原型")
    text(draw, (74, 286), "工作定位", size=30, fill=TEAL, weight="bold")
    paragraph(
        draw,
        74,
        332,
        "把原本需要人工打开和观察的 6 个终端，收敛为一个可操作、可监控、可追溯的机器人运行控制台。",
        size=34,
        width_chars=34,
        line_gap=14,
    )
    stats = [
        ("4 个页面", "运行总控 / 视觉与位姿 / 机器人状态 / 日志与历史", TEAL),
        ("6 个进程", "Photoneo、主视觉、微调视觉、UR Driver、MoveIt、Pick-place", GREEN),
        ("前后端分离", "Vue + Node Topic Bridge + mock API，后续替换真实 adapter", VIOLET),
    ]
    x = 74
    for title, body, color in stats:
        card(draw, x, 610, 550, 190, title, body, color)
        x += 592
    text(draw, (74, 950), "当前阶段：本机 mock 数据标记和 UI 设计完成，等待服务器侧进程/文件/ROS2 适配。", size=26, fill=MUTED, weight="med")
    return img


def slide_2():
    img, draw = base_slide("本周完成内容", "从业务梳理到可运行 UI 原型")
    left = [
        "读懂 SAM-6D + Photoneo + UR7e 抓取/装配业务流程，明确 6 个终端职责。",
        "根据 SYSTEM_UI_ARCHITECTURE.md 收敛页面信息架构，避免普通教程式 UI。",
        "完成前后端 mock 数据模型：system / processes / photoneo / vision / robot / workflow / history。",
        "补齐 REST mock API 和 WebSocket topic bridge，为后续服务器移植固定协议。",
    ]
    right = [
        "优化视觉与位姿页面：区分 2 个物理相机与 2 个算法位姿结果。",
        "增加两个最新帧/视频预览窗口：全景相机 / Photoneo、微调相机。",
        "优化登录页和控制台布局：全屏背景、字号层级、按钮 hover/focus/active 反馈。",
        "保存 v1/v2/v3 快照，支持后续不满意时回退。",
    ]
    card(draw, 70, 270, 840, 650, "业务与架构", accent=TEAL)
    bullet_list(draw, 115, 350, left, size=27, width_chars=35)
    card(draw, 1010, 270, 840, 650, "界面与交互", accent=GREEN)
    bullet_list(draw, 1055, 350, right, size=27, width_chars=35, accent=GREEN)
    return img


def slide_3():
    img, draw = base_slide("前后端分离总体架构", "UI 不直接耦合算法代码，后续通过 adapter 替换数据来源")
    boxes = [
        (90, 300, 330, 150, "前端 Vue 3", "4 个页面\nWebSocket 订阅\nREST 操作", TEAL),
        (560, 300, 360, 150, "Node UI 后端", "HTTP API\nTopicStore\nWebSocket Bridge", VIOLET),
        (1050, 220, 330, 130, "ProcessManager", "启动/停止/重启\nstdin g/r/s/q", GREEN),
        (1050, 400, 330, 130, "FileStateReader", "/tmp/*.json\n/dev/shm 图像目录", YELLOW),
        (1050, 580, 330, 130, "Ros2HealthChecker", "topic/service/action\n/joint_states", STEEL),
        (1490, 400, 320, 160, "6 个业务进程", "Photoneo\nSAM-6D\nMoveIt\nPick-place", RED),
    ]
    for x, y, w, h, title, body, color in boxes:
        card(draw, x, y, w, h, title, body, color)
    arrow(draw, 420, 375, 560, 375, TEAL)
    arrow(draw, 920, 375, 1050, 285, VIOLET)
    arrow(draw, 920, 375, 1050, 465, VIOLET)
    arrow(draw, 920, 375, 1050, 645, VIOLET)
    arrow(draw, 1380, 285, 1490, 420, GREEN)
    arrow(draw, 1380, 465, 1490, 465, YELLOW)
    arrow(draw, 1380, 645, 1490, 520, STEEL)
    text(draw, (90, 840), "设计原则", size=30, fill=TEAL, weight="bold")
    bullet_list(
        draw,
        90,
        890,
        [
            "前端只消费稳定 UI 聚合数据，不直接解析算法内部细节。",
            "本机阶段用 mock adapter，服务器阶段替换为 manifest + 进程 + 文件 + ROS2 adapter。",
            "运行控制通过后端统一校验，避免前端直接操作机器人流程。",
        ],
        size=24,
        width_chars=78,
    )
    return img


def slide_4():
    img, draw = base_slide("业务技术流程图", "采集、识别、规划、执行、追溯")
    steps = [
        ("全景相机 / Photoneo", "采集 DepthMap / Texture\n/dev/shm/photoneo_data", TEAL),
        ("主视觉 SAM-6D", "分割 + 6D 位姿估计\n/tmp/grasp_target.json", GREEN),
        ("Pick-place 主流程", "读取目标位姿\n触发 g/r/s/q 控制", VIOLET),
        ("UR Driver + MoveIt", "笛卡尔路径规划\n轨迹执行 action", STEEL),
        ("抓取 / 装配", "S0-S10 阶段执行\nYOLO/Seg 伺服可选", RED),
    ]
    x, y = 90, 310
    prev = None
    for idx, (title, body, color) in enumerate(steps):
        card(draw, x, y, 300, 170, title, body, color)
        if prev:
            arrow(draw, prev + 300, y + 85, x, y + 85, STEEL)
        prev = x
        x += 360
    y2 = 620
    card(draw, 260, y2, 360, 150, "微调相机", "抓取后到微调位\n/dev/shm/photoneo_data_finetune", YELLOW)
    card(draw, 780, y2, 420, 150, "微调视觉 + TEASER++", "输出 refined pose\n/tmp/grasp_target_finetune.json", GREEN)
    card(draw, 1360, y2, 360, 150, "位姿修正", "计算装配补偿\n写入 JSONL/CSV 记录", VIOLET)
    arrow(draw, 620, y2 + 75, 780, y2 + 75, STEEL)
    arrow(draw, 1200, y2 + 75, 1360, y2 + 75, STEEL)
    arrow(draw, 1540, y2, 1450, 480, STEEL)
    text(draw, (90, 900), "UI 关注点：每一步是否在线、是否新鲜、是否 selected、失败原因是什么、日志如何追溯。", size=28, fill=MUTED, weight="med")
    return img


def slide_5():
    img, draw = base_slide("页面规划与交互设计", "一页主控，三页辅助")
    pages = [
        ("运行总控", "系统 ready 判断\n6 进程状态\n启动/停止/g/r/s/q\n核心日志摘要", TEAL),
        ("视觉与位姿", "两个物理相机最新帧\n相机采集状态\n主视觉位姿结果\n微调位姿结果", GREEN),
        ("机器人状态", "UR7e 连接\nROS2 健康检查\nMoveIt 状态\n运动配置 YAML", STEEL),
        ("日志与历史", "实时日志筛选\n运行历史\nCSV/JSONL 文件记录\n失败追溯", VIOLET),
    ]
    x = 90
    for title, body, color in pages:
        card(draw, x, 300, 390, 420, title, body, color)
        x += 455
    text(draw, (90, 790), "本周优化重点", size=30, fill=TEAL, weight="bold")
    bullet_list(
        draw,
        90,
        840,
        [
            "明确“两个物理相机”和“两个算法结果”的区别，避免把 Photoneo、主视觉、微调视觉误解为三台相机。",
            "登录页全屏化，保留机器人工作站背景图，增强现场系统识别度。",
            "按钮和卡片增加 hover / active / focus 反馈，提升操作可感知性。",
        ],
        size=25,
        width_chars=76,
    )
    return img


def slide_6():
    img, draw = base_slide("接口与数据模型", "先 mock 数据，后替换服务器适配层")
    api_items = [
        "/api/system/status",
        "/api/system/start / stop",
        "/api/processes / {id}/start|stop|restart",
        "/api/workflow/run-once|start-loop|stop-loop|quit",
        "/api/vision/main / finetune",
        "/api/photoneo/status",
        "/api/robot/status / api/ros2/health",
        "/api/history/runs / api/files/records",
    ]
    card(draw, 80, 260, 820, 680, "REST API", accent=TEAL)
    y = 340
    for item in api_items:
        text(draw, (125, y), item, size=27, fill=TEXT, weight="med")
        y += 64
    data_items = [
        ("system", "状态机 READY / RUNNING / DEGRADED / ERROR"),
        ("processes", "6 个脚本进程、PID、健康检查、日志摘要"),
        ("photoneo", "两个相机/目录最新帧、scan、response JSON"),
        ("vision", "主视觉/微调位姿、selected、score、coverage、TEASER++"),
        ("robot", "UR、ROS2、MoveIt、关节状态、运动配置"),
        ("history", "run_id、结果、失败阶段、文件记录"),
    ]
    card(draw, 1020, 260, 820, 680, "UI 聚合数据模型", accent=VIOLET)
    y = 340
    for key, desc in data_items:
        text(draw, (1060, y), key, size=28, fill=VIOLET, weight="bold")
        paragraph(draw, 1215, y, desc, size=24, fill=TEXT, width_chars=28, line_gap=6)
        y += 92
    return img


def slide_7():
    img, draw = base_slide("本周交付物与验证", "代码、快照、构建结果")
    deliverables = [
        ("前端页面", "Vue 单页应用，4 个业务页面，登录页和交互样式完成", TEAL),
        ("独立 ROS Bridge", "Node WebSocket Bridge + mock source + Web 后端订阅", GREEN),
        ("架构文档对齐", "页面、接口、数据来源与 SYSTEM_UI_ARCHITECTURE.md 对齐", VIOLET),
        ("版本快照", "v1 mock、v2 architecture、v3 layout 均已保存", YELLOW),
    ]
    x, y = 90, 270
    for i, (title, body, color) in enumerate(deliverables):
        card(draw, x, y, 820, 170, title, body, color)
        if i % 2 == 0:
            x = 1010
        else:
            x = 90
            y += 220
    card(draw, 90, 770, 1760, 170, "验证结果", "npm run build 通过；本地预览 http://127.0.0.1:5173/；新增 photoneo preview mock 字段可返回。", GREEN)
    return img


def slide_8():
    img, draw = base_slide("下周计划与风险", "从本机 mock 走向服务器可运行")
    plan = [
        "实现 ManifestLoader：读取 process_manifest.yaml，生成真实进程卡片。",
        "实现 ProcessManager：spawn 6 个脚本、捕获 stdout/stderr、保留 pick_place stdin。",
        "实现 FileStateReader：读取 /tmp/*.json、扫描 /dev/shm/photoneo_data* 最新帧。",
        "实现 Ros2HealthChecker：先用 ros2 CLI 检查 topic/service/action。",
        "将相机最新帧接口接到真实 Texture 图片，补 depth 伪彩色预览。",
    ]
    risks = [
        "服务器依赖强：ROS2 Humble、Conda、SAM-6D、Photoneo SDK、UR driver 路径需统一。",
        "真实机器人安全边界：UI 只能做流程控制，不能替代硬件急停和示教器安全链路。",
        "视频/图片刷新性能：Photoneo 目录文件较大，需做缩略图和缓存。",
    ]
    card(draw, 90, 260, 850, 670, "下周开发计划", accent=TEAL)
    bullet_list(draw, 135, 340, plan, size=27, width_chars=36)
    card(draw, 1030, 260, 800, 670, "风险与注意事项", accent=RED)
    bullet_list(draw, 1075, 350, risks, size=28, width_chars=32, accent=RED)
    return img


def save_slides():
    OUT.mkdir(parents=True, exist_ok=True)
    SLIDE_DIR.mkdir(parents=True, exist_ok=True)
    slides = [slide_1(), slide_2(), slide_3(), slide_4(), slide_5(), slide_6(), slide_7(), slide_8()]
    paths = []
    for idx, img in enumerate(slides, 1):
        path = SLIDE_DIR / f"slide_{idx:02d}.png"
        img.save(path, "PNG")
        paths.append(path)
    return paths


def write_markdown():
    content = """# SAM-6D + Photoneo + UR7e 可视化控制台本周工作汇报

## 1. 本周目标

把当前依赖 6 个终端手工操作的机器人抓取/装配流程，整理为一个前后端分离的运行控制台原型。当前阶段先在本机使用 mock 数据标记业务，后续移植到服务器时替换真实进程、文件和 ROS2 适配层。

## 2. 本周完成

- 梳理 6 个业务进程：Photoneo、主视觉、微调视觉、UR Driver、MoveIt、Pick-place。
- 按 `SYSTEM_UI_ARCHITECTURE.md` 收敛为 4 个页面：运行总控、视觉与位姿、机器人状态、日志与历史。
- 完成前端 Vue 原型、Node mock API、WebSocket Topic Bridge。
- 明确两个物理相机和两个算法位姿结果的关系，避免 UI 误解。
- 增加相机最新帧/视频预览窗口。
- 优化登录页、页面布局、字号层级、按钮 hover/active/focus 反馈。
- 保存 v1/v2/v3 快照，支持回滚。

## 3. 前后端分离架构

前端只消费 UI 聚合数据，不直接调用机器人、ROS2 或算法脚本。后端负责进程管理、共享文件读取、ROS2 健康检查、日志捕获和历史记录。

后续服务器迁移时，替换 mock adapter 为：

- ManifestLoader
- ProcessManager
- FileStateReader
- Ros2HealthChecker
- WorkflowController
- LogStreamer
- HistoryRecorder

## 4. 下周计划

- 接入 `process_manifest.yaml`。
- 实现真实进程启动/停止/日志捕获。
- 读取 `/tmp/grasp_target.json`、`/tmp/grasp_target_finetune.json`、`/tmp/photoneo_trigger_response.json`。
- 扫描 `/dev/shm/photoneo_data*` 最新帧。
- 用 ROS2 CLI 做第一版健康检查。
"""
    MD_PATH.write_text(content, encoding="utf-8")


def pptx_xml_escape(s):
    return escape(str(s))


def create_pptx(slide_paths):
    tmp = OUT / "pptx_tmp"
    if tmp.exists():
        for p in sorted(tmp.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            else:
                p.rmdir()
    (tmp / "_rels").mkdir(parents=True)
    (tmp / "docProps").mkdir()
    (tmp / "ppt" / "_rels").mkdir(parents=True)
    (tmp / "ppt" / "slides" / "_rels").mkdir(parents=True)
    (tmp / "ppt" / "media").mkdir(parents=True)

    for idx, path in enumerate(slide_paths, 1):
        (tmp / "ppt" / "media" / f"image{idx}.png").write_bytes(path.read_bytes())

    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                     '<Default Extension="xml" ContentType="application/xml"/>',
                     '<Default Extension="png" ContentType="image/png"/>',
                     '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
                     '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
                     '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>']
    for idx in range(1, len(slide_paths) + 1):
        content_types.append(f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
    content_types.append("</Types>")
    (tmp / "[Content_Types].xml").write_text("\n".join(content_types), encoding="utf-8")

    (tmp / "_rels" / ".rels").write_text("""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>""", encoding="utf-8")

    now = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    (tmp / "docProps" / "core.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>SAM-6D UR7e UI Weekly Report</dc:title>
  <dc:creator>Codex</dc:creator>
  <cp:lastModifiedBy>Codex</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>
</cp:coreProperties>""", encoding="utf-8")

    (tmp / "docProps" / "app.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Codex Generated PPTX</Application>
  <Slides>{len(slide_paths)}</Slides>
</Properties>""", encoding="utf-8")

    slide_ids = []
    pres_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    for idx in range(1, len(slide_paths) + 1):
        slide_ids.append(f'<p:sldId id="{255 + idx}" r:id="rId{idx}"/>')
        pres_rels.append(f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>')
    pres_rels.append("</Relationships>")
    (tmp / "ppt" / "_rels" / "presentation.xml.rels").write_text("\n".join(pres_rels), encoding="utf-8")

    (tmp / "ppt" / "presentation.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldIdLst>
    {' '.join(slide_ids)}
  </p:sldIdLst>
  <p:sldSz cx="12192000" cy="6858000" type="wide"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>""", encoding="utf-8")

    for idx in range(1, len(slide_paths) + 1):
        (tmp / "ppt" / "slides" / f"slide{idx}.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      <p:pic>
        <p:nvPicPr><p:cNvPr id="2" name="slide_{idx:02d}.png"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>
        <p:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
        <p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>
      </p:pic>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>""", encoding="utf-8")
        (tmp / "ppt" / "slides" / "_rels" / f"slide{idx}.xml.rels").write_text(f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image{idx}.png"/>
</Relationships>""", encoding="utf-8")

    if PPTX_PATH.exists():
        PPTX_PATH.unlink()
    with zipfile.ZipFile(PPTX_PATH, "w", zipfile.ZIP_DEFLATED) as z:
        for p in tmp.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(tmp))


def main():
    slide_paths = save_slides()
    write_markdown()
    create_pptx(slide_paths)
    print(PPTX_PATH)
    print(SLIDE_DIR)
    print(MD_PATH)


if __name__ == "__main__":
    main()
