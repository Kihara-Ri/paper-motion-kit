"""A4 print sheets for a replacement insert or a complete pull-card kit."""
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .core import Profile, simulate
from .export import FONT_BOLD, _crop_marks, _image_reader, _num, _raster_at, _ruler
from .sleeve import Piece, path_data, sleeve_pieces
from .shutter import SHUTTER_LABELS


INK = "#26332f"
RED = "#ad2540"
FOLD = "#276488"
GLUE = "#dceadd"
CJK = "PMK-Print-SC"
INSERT_TOP = 57


def _svg(piece: Piece, path: Path) -> None:
    """Each operation is a distinct layer. Only the CUT layer is through-cut."""
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                     width=f"{_num(piece.width)}mm", height=f"{_num(piece.height)}mm",
                     viewBox=f"0 0 {_num(piece.width)} {_num(piece.height)}")
    def rect(group, box):
        ET.SubElement(group, "rect", dict(zip(("x", "y", "width", "height"), map(_num, box))))

    if piece.glue:
        glue = ET.SubElement(svg, "g", id="GLUE", fill=GLUE)
        for land in piece.glue:
            rect(glue, land)
    if piece.folds:
        score = ET.SubElement(svg, "g", id="SCORE", fill="none", stroke=FOLD,
                              attrib={"stroke-width": "0.12"})
        for line in piece.folds:
            ET.SubElement(score, "line", dict(zip(("x1", "y1", "x2", "y2"), map(_num, line))))
    cut = ET.SubElement(svg, "g", id="CUT", fill="none", stroke=RED, attrib={"stroke-width": "0.1"})
    for hole in piece.holes:
        rect(cut, hole)
    ET.SubElement(cut, "path", d=path_data(piece.outline))
    ET.indent(svg)
    ET.ElementTree(svg).write(path, encoding="utf-8", xml_declaration=True)


def _path(c, outline, x, y):
    result = c.beginPath()
    for op, *coords in outline:
        pts = [(x + v)*mm if i % 2 == 0 else (297 - y - v)*mm for i, v in enumerate(coords)]
        {"M": result.moveTo, "L": result.lineTo, "C": result.curveTo, "Z": result.close}[op](*pts)
    return result


def _rect(c, x, y, w, h, *, stroke=0, fill=1):
    c.rect(x*mm, (297-y-h)*mm, w*mm, h*mm, stroke=stroke, fill=fill)


def _text(c, x, y, text, size=9.5, color=INK, font=CJK):
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    c.drawString(x*mm, (297-y)*mm, text)


def _header(c, index, title, material):
    _text(c, 16, 13, "PAPER MOTION KIT", 9, RED, FONT_BOLD)
    _text(c, 163, 13, f"A4    /    0{index} — 04", 8, INK, FONT_BOLD)
    _text(c, 16, 25, title, 22)
    _text(c, 16, 34, material)


def _footer(c):
    _text(c, 16, 286, "试制版   /   纸张厚度、走纸比例及装配手感需用首件确认。", 8, "#59635e")
    _text(c, 162, 286, "1 : 1    /    mm", 8, INK, FONT_BOLD)
    c.showPage()


def _face_page(c, p, face, front):
    _header(c, 1, "光栅封面", "350 g/m² 白卡，单面彩印。使用预染色卡纸时，可直接调用封面 SVG 裁切。")
    x, y = (210-face.width)/2, 46
    outline = _path(c, face.outline, x, y)
    color = HexColor(p.sleeve.color)
    c.setFillColor(color)
    c.drawPath(outline, fill=1, stroke=0)
    if front is not None:
        # Front art covers the registered insert artboard. Extend the stock
        # colour to the physical outline; the grate itself is coloured stock.
        c.saveState()
        c.clipPath(outline, stroke=0)
        iy = (face.height-p.insert_height_mm)/2
        _raster_at(c, front, p, x, 297-y-iy-p.insert_height_mm)
        wx, wy, ww, wh = p.window_mm
        c.setFillColor(color)
        _rect(c, x+wx, y+iy+wy, ww, wh)
        c.restoreState()
    c.setFillColor(white)
    c.setStrokeColor(HexColor("#67565a"))
    c.setLineWidth(0.07*mm)
    for sx, sy, sw, sh in face.holes:
        _rect(c, x+sx, y+sy, sw, sh, stroke=1)
    c.drawPath(outline, fill=0, stroke=1)
    notes = y+face.height+11
    _text(c, 16, notes, f"先挖 {len(face.holes)} 条白色窄缝，再沿外轮廓及右侧指槽裁下。保留每根有色纸条的上下两端。")
    _text(c, 16, notes+7, f"成品 {face.width:g} × {face.height:g} mm     透光缝 {p.slit_width_mm:g} mm     周期 {p.period_mm:g} mm")
    checks = max(220, notes + 20)
    _text(c, 16, checks, "先校验打印比例", 14)
    _text(c, 16, checks+8, "选择 A4、实际大小或 100%。关闭适合页面和无边距放大。")
    _text(c, 16, checks+15, "用直尺分别量两条刻度，两个方向都应为 50 mm。")
    _ruler(c, 19, 297-checks-29)
    _ruler(c, 182, 80, vertical=True)
    _footer(c)


def _pocket_page(c, p, pocket):
    _header(c, 2, "导向纸套", "单面打印在可压折的薄卡上。实线裁切，两根相邻蓝虚线各压一道折痕，绿色为背面的粘口。")
    x, y = (210-pocket.width)/2, 42
    c.setFillColor(HexColor(GLUE))
    for gx, gy, gw, gh in pocket.glue:
        _rect(c, x+gx, y+gy, gw, gh)
    c.setStrokeColor(HexColor(INK))
    c.setLineWidth(0.13*mm)
    c.drawPath(_path(c, pocket.outline, x, y), fill=0, stroke=1)
    for hx, hy, hw, hh in pocket.holes:
        _rect(c, x+hx, y+hy, hw, hh, stroke=1, fill=0)
        _text(c, x+hx+4, y+hy+hh/2, "挖去整块窗口", 11, "#59635e")
    c.saveState()
    c.setStrokeColor(HexColor(FOLD))
    c.setLineWidth(0.12*mm)
    c.setDash(1.3*mm, 0.8*mm)
    for x1, y1, x2, y2 in pocket.folds:
        c.line((x+x1)*mm, (297-y-y1)*mm, (x+x2)*mm, (297-y-y2)*mm)
    c.restoreState()
    _text(c, 16, y+pocket.height+6, "印面朝外，将背板从长边折到窗口后方。先试插，再把上、左两片绕到背面，贴在绿色区域。", 9)
    _text(c, 16, y+pocket.height+12, f"右侧留口。先试插。本版上下总余隙 {p.sleeve.guide_play_mm:g} mm，双压线间距 {p.sleeve.fold_gap_mm:g} mm。", 9)
    _footer(c)


def _register_targets(c, y):
    c.setStrokeColor(HexColor(INK))
    c.setLineWidth(0.25)
    for x in (25, 185):
        c.circle(x*mm, (297-y)*mm, 1.7*mm, stroke=1, fill=0)
        c.line((x-3)*mm, (297-y)*mm, (x+3)*mm, (297-y)*mm)
        c.line(x*mm, (297-y-3)*mm, x*mm, (297-y+3)*mm)


def _insert_page(c, p, art, reverse, *, proofs=(), single_sided=False):
    w, h = p.insert_width_mm, p.insert_height_mm
    if reverse:
        _header(c, 4, "抽拉内页 · 背面", "与第 3 页印在同一张纸的两面。长边翻转，顶边朝向一致，背面图文保持正读。")
    elif single_sided:
        _header(c, 3, "抽拉内页 · 正面", "250 g/m² 白卡，单面打印。按实际大小输出，沿四角裁标裁切。")
    else:
        _header(c, 3, "抽拉内页 · 正面", "250 g/m² 双面可印的纸。仅将第 3、4 页作为一组，纵向 A4 双面打印，长边翻转。")
    x, y = (210-w)/2, 297-INSERT_TOP-h
    if art is not None:
        _raster_at(c, art, p, x, y)
    _crop_marks(c, x, y, w, h)
    _register_targets(c, INSERT_TOP+h+12)
    note_y = INSERT_TOP+h+26
    if reverse:
        _text(c, 16, note_y, "合套与验收", 14)
        lines = [
            "将交织图朝向窗口，从右侧把内页推到底。封面和纸套的左边对齐，右侧指槽中心对齐。",
            "先临时固定封面，正对窗口缓慢试拉。各处同时换帧后，只在窗口四周的实心纸框上胶。",
            f"从零位起每拉 {p.slit_width_mm:g} mm 换一帧，到 {p.period_mm:g} mm 回到首帧。往返试拉 {p.max_pull_mm:g} mm。",
            "若两端换帧不同步，检查走纸比例和倾斜。胶干后抽出整张内页，在背面写下祝福。",
        ]
    else:
        _text(c, 16, note_y, "裁切与套准", 14)
        lines = [
            f"沿正面四角裁标把整张内页裁成 {w:g} × {h:g} mm，保留画面四周的空白。",
            "两枚十字中心应相距 160 mm。" if single_sided else
            "两枚十字中心应相距 160 mm。透光检查正反面重合，手动翻面时先用普通纸确认进纸方向。",
            "先将内页放进折好的纸套试滑，再粘牢舌片。纸道内和右侧抽口保持干净。",
        ]
    for i, line in enumerate(lines):
        _text(c, 16, note_y+10+i*8, line)
    for i, (pull, proof) in enumerate(proofs):
        column = 91 if len(proofs) <= 2 else 178/len(proofs)
        x = 16 + i*column
        top = note_y+51
        _text(c, x, top-3, f"窗口预期画面   /   {pull:g} mm", 8.5)
        img_scale = min(min(74, column-9)/proof.width, (276-top)/proof.height)
        pw, ph = proof.width*img_scale, proof.height*img_scale
        c.drawImage(_image_reader(proof), x*mm, (297-top-ph)*mm, pw*mm, ph*mm)
    _footer(c)


def _print_font():
    if CJK not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(CJK, str(Path(__file__).with_name("fonts") / "print-sc.ttf")))


def _insert_trim(path, p):
    w, h = p.insert_width_mm, p.insert_height_mm
    _svg(Piece(w, h, [("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)],
               [], [], []), path)


def _pack(outdir, paths):
    pack = outdir / "print-pack.zip"
    with ZipFile(pack, "w") as archive:
        for file in paths.values():
            archive.writestr(ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED)
    return {**paths, "print_pack": pack}


def export_insert_kit(outdir: Path, p: Profile, mixed: Image.Image, back=None, *, panels=(), radial=None) -> dict[str, Path]:
    """The purchased sleeve is an input. Only the rectangular insert goes to print."""
    _print_font()
    if back is not None and back.size != p.canvas_px:
        raise ValueError("Insert reverse must use the compiled canvas")
    w, h = p.insert_width_mm, p.insert_height_mm
    if w > 190 or h > 160:
        raise ValueError("This A4 insert sheet fits a trim up to 190 × 160 mm")
    paths = {"pdf": outdir/"print-kit.pdf", "insert_trim_svg": outdir/"insert-trim.svg"}
    _insert_trim(paths["insert_trim_svg"], p)
    c = canvas.Canvas(str(paths["pdf"]), pagesize=A4, pageCompression=1, invariant=1,
                      initialFontName=FONT_BOLD)
    c.setTitle("Paper Motion Kit / existing sleeve / insert")
    c.setAuthor("Paper Motion Kit")
    for side, image in enumerate((mixed,) if back is None else (mixed, back)):
        _text(c, 16, 15, "PAPER MOTION KIT", 9, RED, FONT_BOLD)
        _text(c, 16, 29, "抽拉内卡" + (" · 正面" if side == 0 else " · 背面"), 21)
        _text(c, 16, 39, f"裁成 {w:g} × {h:g} mm，装入已有的竖栅封套。按 A4 实际大小或 100% 打印。")
        x, top = (210-w)/2, 48
        _raster_at(c, image, p, x, 297-top-h)
        _crop_marks(c, x, 297-top-h, w, h)
        below = top+h+12
        side_note = "正面" if panels else "交织图"
        _text(c, 16, below, f"沿四角裁标裁下整张内卡。将{side_note}朝向外层竖栅，从右侧插到底。")
        if side == 0 and radial:
            _text(c, 16, below+8, f"向右拉出 {radial.stroke:.2f} mm，短线对齐套口时快门打开。"
                                  f"镜头在竖栅下约每 {p.period_mm:g} mm 重复一次。")
            box = radial.proof_box(p)
            for i in range(5):
                pull = radial.stroke*i/4
                proof = simulate(mixed, p, pull).crop(box)
                px, py = 16+i*36, below+22
                _text(c, px, py, f"{pull:.2f} mm", 9)
                scale = min(32/proof.width, (263-py-3)/proof.height)
                pw, ph = proof.width*scale, proof.height*scale
                c.drawImage(_image_reader(proof), px*mm, (297-py-3-ph)*mm, pw*mm, ph*mm)
        elif side == 0 and panels:
            _text(c, 16, below+8, "向右抽出内卡。下图标出每张画面拉出套口时的行程。")
            slot_width = 178 / len(panels)
            for index, panel in enumerate(panels):
                px, py = 16+index*slot_width, below+22
                _, end = panel.pull_range(p.sleeve.width_mm)
                _text(c, px, py, f"{end:g} mm", 9)
                x0, y0, pw, ph = panel.box_mm
                box = tuple(round(v/p.pixel_mm) for v in (x0, y0, x0+pw, y0+ph))
                proof = mixed.crop(box)
                scale = min(.84*slot_width/pw, (263-py-4)/ph)
                c.drawImage(_image_reader(proof), px*mm, (297-py-3-ph*scale)*mm, pw*scale*mm, ph*scale*mm)
        elif side == 0:
            _text(c, 16, below+8,
                  f"截图估算的栅距约 {p.period_mm:g} mm，透光缝约 {p.slit_width_mm:g} mm。下图为套内对照。")
            for i, pull in enumerate((0, p.slit_width_mm)):
                proof = simulate(mixed, p, pull).crop(p.window_box_px)
                proof.thumbnail((850, 450), Image.Resampling.LANCZOS)
                px, py = 16+i*91, below+20
                _text(c, px, py, f"抽出 {pull:g} mm", 9)
                pw = min(81, (263-py)*proof.width/proof.height)
                ph = pw*proof.height/proof.width
                c.drawImage(_image_reader(proof),px*mm,(297-py-3-ph)*mm,pw*mm,ph*mm)
        _ruler(c, 17, 23)
        _text(c, 79, 275, "打印后量左侧标尺，长度应为 50 mm。", 8.5)
        c.showPage()
    c.save()
    return _pack(outdir, paths)


def _shutter_proof_page(c, p, mixed, shutter):
    _header(c, 4, "四帧快门 · 镜头校样", "先将封面临时固定在导向纸套上，把内卡印面朝向栅缝，从右侧推到底。")
    for i, label in enumerate(SHUTTER_LABELS):
        d = i*p.slit_width_mm
        crop = simulate(mixed, p, d).crop(shutter.proof_box(p, d))
        x, y = 24+(i%2)*88, 48+(i//2)*89
        _text(c, x, y, f"{d:.2f} mm   /   {label}", 12)
        h = 65*crop.height/crop.width
        c.drawImage(_image_reader(crop), x*mm, (297-y-5-h)*mm, 65*mm, h*mm)
    _text(c, 16, 235, f"沿导轨向右慢慢拉，镜头中心依次露出花纹。到 {p.period_mm:g} mm 再次对准闭合帧。", 10)
    _text(c, 16, 245, "试滑时保持内卡与缝平行。画面清楚后沿实心外框粘牢封面，保留右侧抽口。", 10)
    _footer(c)


def export_sleeve_kit(outdir: Path, p: Profile, mixed: Image.Image, front, back, *, shutter=None) -> dict[str, Path]:
    if back is not None and back.size != p.canvas_px:
        raise ValueError("Insert reverse must use the compiled canvas")
    _print_font()
    face, pocket = sleeve_pieces(p)
    paths = {key: outdir / name for key, name in (
        ("pdf", "print-kit.pdf"), ("face_cut_svg", "sleeve-face-cut.svg"),
        ("pocket_svg", "sleeve-pocket.svg"), ("insert_trim_svg", "insert-trim.svg"))}
    _svg(face, paths["face_cut_svg"])
    _svg(pocket, paths["pocket_svg"])
    _insert_trim(paths["insert_trim_svg"], p)
    tmp = outdir / ".print-kit.pdf.tmp"
    c = canvas.Canvas(str(tmp), pagesize=A4, invariant=1, pageCompression=1, initialFontName=FONT_BOLD)
    c.setTitle(f"Paper Motion Kit / {p.name}")
    c.setAuthor("Paper Motion Kit")
    _face_page(c, p, face, front)
    _pocket_page(c, p, pocket)
    _insert_page(c, p, mixed, False, single_sided=bool(shutter and back is None))
    if back is not None or shutter is None:
        proofs = []
        for index in range(p.frame_count if shutter else 2):
            pull = index*p.slit_width_mm
            box = shutter.proof_box(p, pull) if shutter else p.window_box_px
            view = simulate(mixed, p, pull).crop(box)
            view.thumbnail((850, 420), Image.Resampling.LANCZOS)
            proofs.append((pull, view))
        _insert_page(c, p, back, True, proofs=proofs)
    if shutter and back is None:
        _shutter_proof_page(c, p, mixed, shutter)
    c.save()
    tmp.replace(paths["pdf"])
    # A single handoff keeps the cutter files paired with their printed insert.
    return _pack(outdir, paths)
