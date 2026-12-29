"""Actual-size A4 stock, assembly instructions and optical proofs for the long pull."""
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .camera_export import _cut, _draw_path, _photo
from .export import FONT_BOLD, _register_fonts, _ruler
from .lever import BODY_COLOR, PHOTO_Y, graduations, seated_spring
from .shutter import SHUTTER_LABELS
from .sleeve_export import _print_font, _text


def _header(c, page, title):
    _text(c, 12, 13, "PAPER MOTION KIT    /    CAMERA", 9, "#655a4c", FONT_BOLD)
    _text(c, 177, 13, f"0{page} / 06", 9, "#655a4c", FONT_BOLD)
    _text(c, 12, 24, title, 16)


def _end(c):
    _ruler(c, 14, 23)
    _text(c, 82, 278, "A4 原尺寸 100% 单面打印。先量左侧 50 mm 再裁切。", 8.5)
    c.showPage()


def _fill(c, points, x, y, color):
    c.setFillColor(HexColor(color))
    c.drawPath(_draw_path(c, points, x, y), stroke=0, fill=1)


def _line(c, x1, y1, x2, y2):
    c.line(x1*mm, (297-y1)*mm, x2*mm, (297-y2)*mm)


def print_book(path, p, art, pieces, link):
    _register_fonts()
    _print_font()
    c = canvas.Canvas(str(path), pagesize=A4, pageCompression=1, invariant=1)
    c.setTitle("长行程相机纸样")
    _header(c, 1, "相机封面与抽卡")
    _text(c, 12, 33, "封面  |  用不透光白卡打印。裁开镜头内的细缝，保留深色纸肋。", 9)
    x, y = 13, 40
    face = pieces["face"]
    _fill(c, face.outline, x, y, BODY_COLOR)
    _photo(c, art.face, x, y+PHOTO_Y, art.face.width*p.pixel_mm, art.face.height*p.pixel_mm)
    for hole in face.holes:
        _fill(c, hole, x, y, "#ffffff")
    _cut(c, face, x, y)
    _text(c, 12, 153, "单层抽卡  |  沿轮廓和贯通的槽口下刀。拉耳在右，左边开口。", 9)
    x, y = 8, 157
    _fill(c, pieces["card"].outline, x, y, "#f8efdf")
    c.setStrokeColor(HexColor("#746b5c"))
    c.setLineWidth(.25*mm)
    for u, length, pull in graduations():
        _line(c, x+u, y+3, x+u, y+3+length)
        if pull % 60 == 0:
            _text(c, x+u+1, y+10.4, str(pull), 7.5)
    for a, b in [((183.5,51),(190.5,51)),((187.7,48.4),(190.5,51)),((187.7,53.6),(190.5,51))]:
        _line(c, x+a[0], y+a[1], x+b[0], y+b[1])
    _cut(c, pieces["card"], x, y)
    _end(c)

    boards = [
        ("抽卡导向层", "back", "底板  |  外壳背面，可用硬卡。", "card-rail",
         "抽卡导轨  |  只粘此 U 形边框，右边留开口。"),
        ("拨杆支撑层", "deck", "轴座隔板  |  小圆孔固定转轴，右侧弧槽供长销穿过。", "lever-guide",
         "拨杆垫框  |  取掉右侧框内材料，厚度应容许拨杆自由转动。"),
        ("印片导向层", "separator", "分隔板  |  短销向上穿过小槽。", "shuttle-guide",
         "印片导框  |  镂空区域容纳印片、侧臂和弹片。"),
    ]
    for page, (title, top, top_note, bottom, bottom_note) in enumerate(boards, 2):
        _header(c, page, title)
        for key, note, y in [(top, top_note, 40), (bottom, bottom_note, 157)]:
            _text(c, 12, y-7, note, 9)
            _cut(c, pieces[key], 13, y)
        _end(c)

    _header(c, 5, "印片、拨杆与定位弹片")
    _text(c, 13, 36, "镜头印片  |  按轮廓裁切，图面朝向相机。", 9)
    x, y = -56, 10
    _fill(c, pieces["shuttle"].outline, x, y, BODY_COLOR)
    ix, iy, iw, ih = art.ink_rect
    _photo(c, art.ink, x+ix, y+iy, iw, ih)
    _cut(c, pieces["shuttle"], x, y)
    _text(c, 128, 45, "直角拨杆  |  硬片", 9)
    _cut(c, pieces["lever"], 143, 68)
    _text(c, 128, 81, "中孔为轴，短臂销向上，", 8.5)
    _text(c, 128, 87, "长臂销向下。", 8.5)
    _text(c, 13, 112, "定位弹片  |  用有弹性的薄 PET 片按轮廓剪切。", 9)
    _cut(c, pieces["spring"], -57, 94)
    _text(c, 13, 140, "只粘左端宽脚。按下图装入导框，弹片尖端对准印片上沿的凹口。", 9)
    # Guide and spring use exactly the same coordinates as their cutter files.
    gx, gy = -54, 134
    c.setLineWidth(.18*mm)
    c.setStrokeColor(HexColor("#807b71"))
    c.drawPath(_draw_path(c, pieces["shuttle-guide"].holes[0], gx, gy), stroke=1)
    _fill(c, pieces["shuttle"].outline, gx, gy, "#e6d8b9")
    _fill(c, seated_spring(pieces["spring"].outline, 0, link.stroke), gx, gy, "#83907c")
    _text(c, 122, 176, "印片推到底时，右凹口扣住。", 8.5)
    _text(c, 122, 183, "抽满行程时，左凹口扣住。", 8.5)
    _text(c, 13, 242, "销钉公称直径 1 mm。固定轴底端与隔板底面齐平，避免刮到抽卡。", 9)
    _text(c, 13, 249, "按实测材料叠厚增减垫框。先试留 0.15–0.25 mm 层间活动余量。", 9)
    _end(c)

    _header(c, 6, "装配与镜头校样")
    _text(c, 13, 37, "四幅校样取自同一印片透过固定栅缝的图像。", 9)
    for i, label in enumerate(SHUTTER_LABELS):
        pull = 60*i
        _, shift = link.solve(pull)
        proof = art.proof(shift)
        x = 13+47*i
        _photo(c, proof, x, 44, 40, 40*proof.height/proof.width)
        _text(c, x, 93, f"{pull} mm   {label}", 10)
        _text(c, x, 100, f"印片 {shift:.2f} mm", 8.5)
    instructions = [
        ("叠放顺序", 119, 13),
        ("1   各层沿左边和上边对齐。在底板上粘导轨，推入抽卡至止挡，拉耳朝右。", 130, 9),
        ("2   加轴座隔板和拨杆垫框。拨杆长臂朝右上约 17.5°，长销向下穿过隔板、伸入抽卡槽。", 139, 9),
        ("3   盖分隔板，让短销向上露出。加印片导框，套入印片的小竖槽，齿口朝上。", 148, 9),
        ("4   在导框内固定弹片宽脚。预合封面，调至第一幅校样，再沿固定区粘合。", 157, 9),
        ("校准与试拉", 180, 13),
        ("将 60、120、180 mm 刻度依次拉到套口，查看中间镜头。相邻位置会同时透出两帧的细条。", 191, 9),
        ("抽至 180 mm 时末端扣位应保持花面。继续抽至 188 mm，抽卡离开封套。", 200, 9),
        ("从左端喇叭口重新送入抽卡，推回止挡。检查拨杆重入、回程串帧、卡滞和弹片保持力。", 209, 9),
        ("先干装检查销钉两端的高度与实际纸厚。校准样张通过后再粘面板。", 226, 9),
        ("活动销应穿入对应槽，与底板和封面留有间隙。轴帽留出转动余量。", 235, 9),
    ]
    for line, y, size in instructions:
        _text(c, 13, y, line, size)
    _end(c)
    c.save()
