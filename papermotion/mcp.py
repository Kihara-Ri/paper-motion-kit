"""MCP over standard input and output, so an AI can put a finished setup on the studio page."""
import base64
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import __version__, plans
from .optics import CARDS, MIXES, PRESET, motions

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
PORT = int(os.environ.get("PAPER_MOTION_PORT") or 4175)
SITE = f"http://127.0.0.1:{PORT}"
INSTRUCTIONS = """纸上动画：把几张画切成细条交织印在卡片上，盖一张竖缝膜，拉膜就会动。这里能把一整套方案（参数加画面）直接放到用户的网页上看。
- 用户想看某个动画卡的点子、参数或改法时，先读 guide，再用 show_plan 送上网页。不要只用文字描述参数。
- 默认用用户手里现成的膜（mode fixed，参数固定）。只有用户想自己印膜或要旋转、视差、换组时才用别的模式。
- show_plan 会返回预览图和检查结果。先自己看图：动作接不接得上、盖上膜还认不认得出来。有明显问题就改好，用 replace 更新同一套，不要堆很多版本。
- 用户说「现在这套」「我刚调的」时用 on_screen 看网页上的实际参数。
- 告诉用户时附上网页地址，用平常的话说这套是什么、怎么拉。数值是计算结果，没有实际打印验证过，不要说成已经验证。"""

GUIDE = {
    "现成的膜": {"mode": "fixed", "卡片": "145 × 105 mm", "张数": 3, "条纹周期": f"{PRESET['pitch']} mm",
             "透明缝": f"约 {PRESET['opening']} mm，照片估算，没有实测", "动作": "膜往右推 0.59 mm 换一张，推 1.77 mm 回到第一张",
             "可调": "只有 artShift，整组画左右平移，-0.6 到 0.6 mm"},
    "自己印膜的模式": {"slide": "平移", "rotate": "旋转，剪成圆盘，画面要按圆形构图", "view": "视差，两层隔开，移动眼睛看",
                "nested": "两层平移，第二层换另一组画", "两种混合": list(MIXES), "写法": "前一个切帧，后一个换组，需要两组画"},
    "参数范围和默认值": {
        "width": "40–180 mm，默认 145", "height": "40–115 mm，默认 105", "count": "2–8 张，默认 3；用 frames 或 svg 时可省略",
        "pitch": "条纹周期 0.6–20 mm，默认 3", "opening": "透明缝 0.1–10 mm，默认 0.7，不能超过 pitch ÷ count",
        "angle": "移动方向 -180–180 度，0 往右，90 往下", "phase": "起点偏移 -10–10 mm", "cycles": "旋转一圈的周期数 3–120，默认 24",
        "gap": "视差两层间距 0.5–50 mm，默认 6", "distance": "眼睛离膜 100–3000 mm，默认 400", "fov": "水平视场 5–100 度，默认 24",
        "formula": "条纹形状，x 从 0 到 1，默认 \"0\" 是直条。例：3*sin(4*pi*x)、16*(x-0.5)^2、floor(5*x)；旋转常用 2*x",
        "secondPitch": "第二层周期 1–24 mm，默认 5", "secondOpening": "第二层缝 0.1–12 mm，默认 2，不能超过周期一半",
        "secondAngle": "第二层方向，默认 90 度", "secondFormula": "第二层条纹形状"},
    "怎么画每一帧": [
        "同一画布 145 × 105（SVG 写 viewBox=\"0 0 145 105\"，单位就是 mm），四周留 3 mm 白边，圆角 4 mm 左右",
        "背景每一张完全相同，只动主角。动作要能从最后一张接回第一张：三张适合循环（转、跑、眨眼、吃豆），不适合一去不回",
        "大块平涂颜色，明暗差拉开。盖上膜只剩约五分之一的光",
        "线条至少 1.2 mm，重要的竖线 1.8 mm 以上；字高至少 7 mm；不要细碎纹理和密集竖条",
        "相邻两张主角位移 3 到 12 mm 最清楚，太小看不出，太大会散"],
    "现有的卡": [f"{c['no']} {c['title']}"+("（膜要斜着贴）" if c["tilt"] else "") for c in CARDS],
}

TEXTS = {"type": "array", "items": {"type": "string"}}


def tool(name, title, description, properties, required=(), **hints):
    return {"name": name, "title": title, "description": description,
            "inputSchema": {"type": "object", "properties": properties, "required": list(required),
                            "additionalProperties": False},
            "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False, **hints}}


TOOLS = [
    tool("guide", "看材料和规则", "用户的膜的规格、每种模式的参数范围、画帧的规则、现有 28 张卡的编号。做方案前先读一次。", {}, readOnlyHint=True),
    tool("show_plan", "把方案放到网页上",
         "保存一整套方案并立刻显示在用户的网页上（工作室没开会自动打开）。画面从 cards、frames、svg 里选一种。"
         "两层膜的模式要两组画：cards 给两张，或 frames、svg 先列完 A 组再列 B 组。"
         "返回网页地址、每张画的检查结果和一张预览图（上排原画，下排隔着膜的样子）。",
         {"title": {"type": "string", "description": "给人看的名字，24 字以内"},
          "note": {"type": "string", "description": "一两句话：这套是什么、怎么拉、想让用户看什么。显示在网页上，400 字以内"},
          "settings": {"type": "object", "description": "参数，见 guide。省略就是用现成的膜 {\"mode\":\"fixed\"}。不认识的参数会报错"},
          "cards": {**TEXTS, "description": "现有卡的编号或名字，例如 [\"13\"]"},
          "frames": {**TEXTS, "description": "本机图片的完整路径，PNG、JPEG 或 SVG，按顺序"},
          "svg": {**TEXTS, "description": "每张画一段完整 SVG，按顺序。不能引用外部文件"},
          "view": {"type": "string", "enum": [*plans.VIEWS], "description": "打开时的看法：clean 动画（默认）、half 盖一半膜、full 盖上膜、ink 底图、mask 膜"},
          "replace": {"type": "string", "description": "要更新的方案 id。旧版本会移到一旁，不会删掉"}}, ["title"]),
    tool("plans", "看存过的方案", "不带 id 时列出全部方案，新的在前。带 id 返回那一套的完整参数；再加 show 就重新显示在网页上。",
         {"id": {"type": "string"}, "show": {"type": "boolean"}}),
    tool("on_screen", "看用户现在的画面", "返回网页上此刻的卡、参数和看法，包括用户自己刚调过的数值。网页没开时会说明。", {}, readOnlyHint=True),
]
KINDS = {"string": str, "array": list, "object": dict, "boolean": bool}


def check(name, args):
    spec = next((t["inputSchema"] for t in TOOLS if t["name"] == name), None)
    if spec is None:
        raise ValueError(f"没有这个工具：{name}")
    if not isinstance(args, dict):
        raise ValueError("参数格式不对")
    for key in spec["required"]:
        if key not in args:
            raise ValueError(f"缺少 {key}")
    for key, value in args.items():
        rule = spec["properties"].get(key)
        if rule is None:
            raise ValueError(f"没有这个参数：{key}")
        if not isinstance(value, KINDS[rule["type"]]) or (rule["type"] == "array" and not all(isinstance(v, str) for v in value)):
            raise ValueError(f"{key} 的格式不对")
        if "enum" in rule and value not in rule["enum"]:
            raise ValueError(f"{key} 只能是：{'、'.join(rule['enum'])}")


def ask(path):
    """The studio's answer, None when nothing listens there."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(SITE+path, timeout=3) as res:
            return json.load(res)
    except urllib.error.HTTPError as error:
        raise ValueError(f"{PORT} 端口上开着旧版工作室或别的程序，请用户关掉后重新启动") from error
    except ValueError:
        raise ValueError(f"{PORT} 端口被别的程序占用") from None
    except OSError:
        return None


def studio():
    """Make sure the page can be opened; start the studio when it is not running."""
    state = ask("/plans.json")
    if state is not None:
        return state, False
    subprocess.Popen([sys.executable, "-m", "papermotion", "studio", "--port", str(PORT)], cwd=Path(__file__).resolve().parents[1],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        time.sleep(.25)
        state = ask("/plans.json")
        if state is not None:
            return state, True
    raise ValueError("工作室没有启动成功")


def present(ident):
    """An open page switches by itself; otherwise open one."""
    url = f"{SITE}/?plan={ident}"
    state, started = studio()
    if state["watching"]:
        where = "用户开着的网页会在两秒内切换到这套"
    elif os.environ.get("PAPER_MOTION_NO_BROWSER"):
        where = "请用户打开这个地址"
    else:
        import webbrowser
        where = "已在浏览器打开" if webbrowser.open(url) else "请用户打开这个地址"
    return dict(url=url, page=where, studio="刚刚启动" if started else "已在运行")


def brief(plan):
    return dict(id=plan["id"], title=plan["title"], note=plan["note"], mode=plan["settings"]["mode"],
                frames=len(plan["frames"]), created=time.strftime("%Y-%m-%d %H:%M", time.localtime(plan["created"])))


def call(name, args):
    """The reply for the AI, and optionally one picture."""
    check(name, args)
    if name == "guide":
        return GUIDE, None
    if name == "plans":
        if "id" not in args:
            return dict(plans=[brief(p) for p in plans.every()]), None
        plan = plans.read(args["id"])
        out = dict(brief(plan), settings=plan["settings"], view=plan["view"], folder=str(plans.ROOT/plan["id"]))
        if args.get("show"):
            plans.show(plan["id"])
            out.update(present(plan["id"]))
        return out, None
    if name == "on_screen":
        state = ask("/on-screen.json")
        if not state:
            return dict(open=False, message="网页没有开，或还没有画面"), None
        return state, None
    s, images, tilt, names = plans.gather(args.get("settings", {}), args.get("cards"), args.get("frames"), args.get("svg"))
    rows, sheet = plans.quick_check(s, images)
    plan = plans.save(args["title"], args.get("note", ""), s, images, tilt, args.get("view", "clean"), names, args.get("replace"))
    out = dict(id=plan["id"], settings={k: v for k, v in s.items() if k not in ("id", "origin", "motion", "dpi")}, check=rows)
    if any(im.width*s["height"] != im.height*s["width"] and abs(im.width/im.height*s["height"]/s["width"]-1) > .01 for im in images):
        out["warning"] = "画的长宽比和卡片不同，两边会补白"
    if "rotate" in motions(s["mode"]):
        out["shape"] = "只有中间的圆形会动，圆心附近看不清"
    try:
        out.update(present(plan["id"]))
    except ValueError as error:                          # the plan itself is safe
        out["page"] = f"方案已保存，但网页没有打开：{error}"
    return out, sheet


def answer(message):
    """One JSON-RPC message in, the reply out, or None for a notification."""
    if not isinstance(message, dict) or not isinstance(message.get("method"), str):
        if isinstance(message, dict) and ("result" in message or "error" in message):
            return None
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    if "id" not in message:
        return None
    method, params = message["method"], message.get("params") or {}
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    if not isinstance(params, dict):
        return {**reply, "error": {"code": -32602, "message": "Invalid params"}}
    if method == "initialize":
        asked = params.get("protocolVersion")
        return {**reply, "result": {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
                                    "capabilities": {"tools": {}}, "instructions": INSTRUCTIONS,
                                    "serverInfo": {"name": "paper-motion", "title": "纸上动画", "version": __version__}}}
    if method == "ping":
        return {**reply, "result": {}}
    if method == "tools/list":
        return {**reply, "result": {"tools": TOOLS}}
    if method != "tools/call":
        return {**reply, "error": {"code": -32601, "message": "Method not found"}}
    failed, picture = True, None
    try:
        out, picture = call(params.get("name"), params.get("arguments") or {})
        text = json.dumps(out, ensure_ascii=False)
        failed = False
    except ValueError as error:
        text = f"{error}。没有保存。" if params.get("name") == "show_plan" else str(error)
    except Exception as error:  # keep serving; details go to the log, not to the model
        print(f"{type(error).__name__}: {error}", file=sys.stderr, flush=True)
        text = "工作室出错了，没有完成"
    content = [{"type": "text", "text": text}]
    if picture:
        buf = io.BytesIO()
        picture.save(buf, "JPEG", quality=85)
        content.append({"type": "image", "data": base64.b64encode(buf.getvalue()).decode(), "mimeType": "image/jpeg"})
    return {**reply, "result": {"content": content, "isError": failed}}


def run():
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = answer(json.loads(line))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if reply is not None:
            print(json.dumps(reply, ensure_ascii=False), flush=True)
