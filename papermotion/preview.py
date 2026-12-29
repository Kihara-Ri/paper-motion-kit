"""Self-contained offline physical preview; it moves the compiled image."""
from __future__ import annotations

import base64
import html
import io
import json
import math
from pathlib import Path

from PIL import Image

from .sleeve import ExistingSleeve, existing_face, path_data, sleeve_pieces


def _data_url(image: Image.Image, format: str = "PNG") -> str:
    stream = io.BytesIO()
    options = {"JPEG": {"quality": 94, "subsampling": 0}, "WEBP": {"lossless": True}}.get(format, {})
    image.save(stream, format=format, **options)
    return f"data:image/{format.lower()};base64," + base64.b64encode(stream.getvalue()).decode("ascii")


def _phase_scale(profile, design, labels):
    left, _, width, _ = profile.window_mm
    return dict(labels=labels, slitMm=profile.slit_width_mm, lens=design.lens,
                gridEnd=left+width, sleeveWidth=profile.sleeve.width_mm)


def export_layer_view(path, profile, ink, design, *, labels=()):
    """Make the compact conversation view from the printed sheet and its actual cut apertures."""
    face = existing_face(profile) if isinstance(profile.sleeve, ExistingSleeve) else sleeve_pieces(profile)[0]
    w, h = profile.insert_width_mm, profile.insert_height_mm
    # Average exact 2 × 2 print samples, retaining the strip register and a small offline asset.
    small = ink.reduce(2)
    holes = "".join(f" M{x:g} {y:g}h{sw:g}v{sh:g}h{-sw:g}z" for x,y,sw,sh in face.holes)
    data = dict(width=w, height=h, sleeveWidth=face.width, sleeveHeight=face.height,
                inset=(face.height-h)/2, lens=design.lens,
                stroke=(len(labels)-1)*profile.slit_width_mm if labels else design.stroke)
    web = Path(__file__).with_name("web")
    template = (web / "printed-layers.html").read_text(encoding="utf-8")
    if labels:
        data["phaseScale"] = _phase_scale(profile, design, labels)
        template = template.replace("paper-shutter-layers", "four-frame-shutter").replace("psl-", "four-frame-")
    values = {"__INK__": _data_url(small, "WEBP"), "__GEOMETRY__": json.dumps(data),
              "__W__": str(w), "__H__": str(h), "__OUTER__": path_data(face.outline),
              "__HOLES__": holes, "__COLOR__": html.escape(profile.sleeve.color, quote=True),
              "__INK_W__": str(small.width*2*profile.pixel_mm), "__INK_H__": str(small.height*2*profile.pixel_mm),
              "__PHASE_SCRIPT__": (web / "grating.js").read_text(encoding="utf-8") if labels else ""}
    for token, value in values.items():
        template = template.replace(token, value)
    path.write_text(template, encoding="utf-8")
    return path


def web_template(name, title):
    web = Path(__file__).with_name("web")
    font = base64.b64encode((web / "instrument-sans.woff").read_bytes()).decode("ascii")
    styles = (web / f"{name}.css").read_text(encoding="utf-8").replace("__FONT_DATA__", font)
    script = (web / f"{name}.js").read_text(encoding="utf-8")
    if name == "sleeve":
        script = (web / "grating.js").read_text(encoding="utf-8") + "\n" + script
    if name == "camera":
        script = (web / "iris.js").read_text(encoding="utf-8") + "\n" + script
    license_text = (web / "InstrumentSans-OFL.txt").read_text(encoding="utf-8")
    return ((web / f"{name}.html").read_text(encoding="utf-8")
            .replace("__STYLES__", styles)
            .replace("__FONT_LICENSE__", html.escape(license_text))
            .replace("__SCRIPT__", script)
            .replace("__TITLE__", html.escape(title)))


def export_preview(path: Path, profile, interlaced: Image.Image, front: Image.Image | None, *,
                   back: Image.Image | None = None, title: str = "抽拉卡", frame_labels=(), focus_mm=None,
                   panels=(), radial=None, shutter=None) -> Path:
    data = {
        "width": interlaced.width,
        "height": interlaced.height,
        "pixelMm": profile.pixel_mm,
        "stripPx": profile.strip_px,
        "frameCount": profile.frame_count,
        "windowMm": list(profile.window_mm),
        "trimMm": [profile.insert_width_mm, profile.insert_height_mm],
        "maxPullMm": profile.max_pull_mm,
        "slitMm": profile.slit_width_mm,
        "dpi": profile.effective_dpi,
        "image": _data_url(interlaced),
        "front": _data_url(front) if front is not None else None,
    }
    template = _HTML
    if profile.sleeve:
        stock = isinstance(profile.sleeve, ExistingSleeve)
        face = existing_face(profile) if stock else sleeve_pieces(profile)[0]
        data["face"] = {"width": face.width, "height": face.height, "color": profile.sleeve.color,
                        "outline": path_data(face.outline), "holes": face.holes}
        # Once the trailing edge clears the sleeve, leave one pitch of desk
        # between the loose parts. The shorter optical stroke stays in the profile.
        data["releaseMm"] = face.width + profile.period_mm
        data["back"] = _data_url(back) if back is not None else None
        data["frameLabels"] = frame_labels
        data["existingSleeve"] = stock
        if focus_mm is not None:
            if (not isinstance(focus_mm, (list, tuple)) or len(focus_mm) != 4 or
                    not all(type(n) in (float, int) and math.isfinite(n) for n in focus_mm)):
                raise ValueError("preview_focus_mm must be a rectangle in millimetres")
            x, y, w, h = focus_mm
            if min(x, y) < 0 or min(w, h) <= 0 or x+w > profile.insert_width_mm or y+h > profile.insert_height_mm:
                raise ValueError("preview_focus_mm must lie inside the insert")
            data["focusMm"] = focus_mm
        template = web_template("sleeve", title)
        copy = {
            "__PRINT_HREF__": "print-kit.pdf",
            "__PRINT_TARGET__": "_blank",
            "__HIDE_TRAVEL__": "hidden" if radial or shutter else "",
            "__PRINT_LABEL__": "内卡打印稿" if stock else "打印稿",
            "__DETAIL_LABEL__": "封套换帧" if stock else "换帧近看",
            "__INSTRUCTION__": "竖栅在封套上。向右拖动内卡，看镜头透过栅缝换画。" if stock else "捏住右侧缺口，向右抽出，向左推回。",
            "__HELP__": (f"按商品图估算，内卡每移动 {profile.slit_width_mm:g} mm 换一帧，"
                         f"{profile.period_mm:g} mm 后重复。抽出整张可看交织印图。") if stock
                        else "抽出后可翻面，滑杆可用方向键逐帧微调。",
        }
        if panels:
            data["edgePanels"] = [
                {"label": panel.label, "box": panel.box_mm, "pull": panel.pull_range(face.width)}
                for panel in panels
            ]
            copy.update({
                "__DETAIL_LABEL__": "套口近看",
                "__INSTRUCTION__": "向右拖出内卡，看上沿的镜头图依次从红色套口露出。",
                "__HELP__": "实心红边遮住套内的图格。已经抽出的画面留在套外，推回时按相反顺序收起。",
            })
        if radial:
            x, y, rx, ry = radial.lens
            data["lensMm"] = radial.lens
            if "focusMm" not in data:
                data["focusMm"] = [x-rx-4, y-ry-4, 2*rx+8, 2*ry+8]
            data["releaseMm"] = face.width
            data["strokeMm"] = radial.stroke
            copy.update({
                "__PRINT_LABEL__": "内卡原尺寸打印稿",
                "__INSTRUCTION__": "向右拖动内卡，向左推回。选「镜头近看」可以慢慢挪动纸张，看花纹经过竖缝。",
                "__HELP__": (f"这张内卡只印一面交织图。按截图估算，抽出约 {radial.stroke:g} mm 时花纹最明显，"
                             f"每 {profile.period_mm:g} mm 重新对齐一次。镜头离开纸套后会直接露出交织印纹。"),
            })
        if shutter:
            data["phaseScale"] = _phase_scale(profile, shutter, frame_labels)
            data["lensMm"] = shutter.lens
            data["releaseMm"] = face.width
            data["strokeMm"] = (profile.frame_count-1)*profile.slit_width_mm
            if "focusMm" not in data:
                x, y, rx, ry = shutter.lens
                data["focusMm"] = [x-rx-8, y-ry-8, 2*rx+16, 2*ry+16]
            copy.update({
                "__PRINT_LABEL__": "封套与内卡打印稿",
                "__INSTRUCTION__": "慢慢向右拖镜头或下方滑杆，看快门从中心打开。松手即可停住。",
                "__HELP__": (f"镜头近看把一次打开的 {data['strokeMm']:.2f} mm 铺满滑杆。"
                             f"切到「整卡抽拉」可继续抽出，镜头经过竖栅时每 {profile.period_mm:g} mm 重复一次。"),
            })
        for token, label in copy.items():
            template = template.replace(token, label)
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    path.write_text(template.replace("__BUILD_DATA__", payload), encoding="utf-8")
    return path


_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>抽拉动画 · 数字样机</title>
<style>
:root { color-scheme: light dark; font-family: system-ui, sans-serif; }
body { margin: 0; color: light-dark(#252932,#eef1f5); background: light-dark(#f3f4f6,#171b22); }
main { max-width: 920px; padding: 24px 18px 40px; margin: auto; }
h1 { font-size: 24px; font-weight: 600; margin: 0 0 8px; }
p { line-height: 1.65; margin: 8px 0 18px; }
.stage { background: #e7e8eb; padding: 16px; border-radius: 8px; }
canvas { display: block; width: 100%; height: auto; background: white; }
.controls { display: grid; gap: 12px; margin-top: 20px; }
.row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
input[type=range] { width: 100%; min-height: 44px; }
input[type=checkbox] { width: 20px; height: 20px; }
output { font-variant-numeric: tabular-nums; }
.small { font-size: 14px; }
.notice { border-left: 3px solid #b37e36; padding-left: 12px; }
details { margin-top: 22px; }
summary { padding: 10px 0; }
a { color: light-dark(#1b55ad,#93bbff); }
</style>
</head>
<body>
<main>
<h1>抽拉动画 · 数字样机</h1>
<p>外面的栅格固定；下面印好条带的整张纸向右移动。此预览保留图案随内纸产生的位移。</p>
<div class="stage"><canvas id="view" role="img" aria-label="固定遮罩与移动插卡的真实合成预览"></canvas></div>
<div class="controls">
 <div class="row"><label for="pull">抽出距离</label><output id="distance" for="pull">0.00 mm</output></div>
 <input id="pull" type="range" value="0" min="0" step="0.02" aria-describedby="status">
 <label class="row"><input id="front" type="checkbox" checked>显示固定面板</label>
 <div id="status" class="small" aria-live="polite">正在加载图像</div>
</div>
<p id="geometry" class="small"></p>
<p class="notice small">这是未经过实物打印验证的数字样机。实体插卡沿 PDF/SVG 的轮廓裁切，不能按图像内容随意剪掉空白。样例不包含已经验证的纸卡套导轨、粘接片或限位结构。</p>
<p><a href="print-kit.pdf">查看实际尺寸打印 PDF</a> · <a href="manifest.json">查看本次构建参数</a></p>
<details><summary>为什么同一动作还会慢慢向右移动？</summary>
<p class="small">向右拉动的是整张底图。移动一个条纹周期以后，帧相位会重复，但画面同时整体右移一个周期。固定镜头窗口应限制有效行程并留余量，不能用播放原始帧的视频替代这项检查。</p>
</details>
</main>
<script id="build-data" type="application/json">__BUILD_DATA__</script>
<script>
(() => {
  "use strict";
  const p = JSON.parse(document.getElementById("build-data").textContent);
  const canvas = document.getElementById("view");
  const ctx = canvas.getContext("2d");
  const slider = document.getElementById("pull");
  const showFront = document.getElementById("front");
  const output = document.getElementById("distance");
  const status = document.getElementById("status");
  canvas.width = p.width;
  canvas.height = p.height;
  slider.max = String(p.maxPullMm);
  document.getElementById("geometry").textContent =
    "缝宽 " + p.slitMm + " mm · " + p.frameCount + " 帧 · 实际采样 " + p.dpi.toFixed(2) + " dpi";
  function load(src) {
    return new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = reject;
      image.src = src;
    });
  }
  Promise.all([load(p.image), load(p.front)]).then(([paper, front]) => {
    const win = p.windowMm.map(v => v / p.pixelMm);
    const period = p.stripPx * p.frameCount;
    function draw() {
      const mm = Number(slider.value);
      const shift = mm / p.pixelMm;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, p.trimMm[0] / p.pixelMm, p.trimMm[1] / p.pixelMm);
      ctx.clip();
      ctx.fillStyle = "black";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.save();
      ctx.beginPath(); ctx.rect(win[0], win[1], win[2], win[3]); ctx.clip();
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(paper, shift, 0);
      ctx.fillStyle = "black";
      for (let x = p.stripPx; x < p.width; x += period)
        ctx.fillRect(x, win[1], period - p.stripPx, win[3]);
      ctx.restore();
      if (showFront.checked) ctx.drawImage(front, 0, 0);
      ctx.restore();
      output.value = mm.toFixed(2) + " mm";
      const phase = mm / p.slitMm;
      const aligned = Math.abs(phase - Math.round(phase)) < 0.00001;
      status.textContent = aligned
        ? "对齐相位 " + ((Math.round(phase) % p.frameCount) + 1) + " / " + p.frameCount + "；内纸整体右移 " + mm.toFixed(2) + " mm"
        : "相邻帧之间的过渡；内纸整体右移 " + mm.toFixed(2) + " mm";
      canvas.setAttribute("aria-label", status.textContent);
    }
    slider.addEventListener("input", draw);
    showFront.addEventListener("change", draw);
    draw();
  }).catch(() => { status.textContent = "图像加载失败，请重新构建。"; });
})();
</script>
</body>
</html>
"""
