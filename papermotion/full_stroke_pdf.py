"""Create the separate A4 workshop prototype for the full withdrawal of the camera insert."""
import argparse
import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from . import full_stroke as m
from .camera import Part, arc, rect
from .camera_export import _cut, _draw_path, _photo
from .core import Profile, normalize_insert
from .export import FONT_BOLD, _register_fonts
from .radial import RadialReveal
from .sleeve_export import _text

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/camera-shutter/project.json"
OUTPUT = ROOT / "output/pdf/camera-full-stroke-prototype.pdf"
CJK = "PMK-Workshop-SC"
INK, BLUE, PAPER = "#272925", "#2f6969", "#f9f4e9"
LINE, RED = "#b7c2b9", "#a44447"


def label(c, x, y, value, size=9.5, color=INK, font=CJK):
    if pdfmetrics.stringWidth(value, font, size) / mm + x > 204:
        raise ValueError("PDF label exceeds its page: " + value)
    _text(c, x, y, value, size, color, font)


def line(c, a, b, color=BLUE, width=.25):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width*mm)
    c.line(a[0]*mm, (297-a[1])*mm, b[0]*mm, (297-b[1])*mm)


def shape(c, points, x=0, y=0, *, fill=None, stroke=None, weight=.2):
    if fill:
        c.setFillColor(HexColor(fill))
    if stroke:
        c.setStrokeColor(HexColor(stroke))
        c.setLineWidth(weight*mm)
    c.drawPath(_draw_path(c, points, x, y), fill=int(bool(fill)), stroke=int(bool(stroke)))


def dashed(c, points, x, y):
    c.saveState()
    c.setDash([1.4*mm, 1*mm])
    shape(c, points, x, y, stroke=BLUE, weight=.15)
    c.restoreState()


def title(c, n, heading, sub):
    label(c, 10, 12, "PAPER MOTION KIT   /   CAMERA", 9, BLUE, FONT_BOLD)
    label(c, 182, 12, f"0{n} / 07", 9, BLUE, FONT_BOLD)
    label(c, 10, 23, heading, 20)
    label(c, 10, 30, sub, 9, BLUE)


def footer(c):
    line(c, (10, 278), (199, 278), LINE, .15)
    label(c, 10, 286, "A4 单面原大打印   ·   实线裁切，蓝绿标线用于定位", 8, BLUE)
    for i in range(11):
        x = 148 + 5*i
        line(c, (x, 285), (x, 282 if i % 2 == 0 else 283.5))
    line(c, (148, 285), (198, 285))
    label(c, 148, 290, "0", 7, BLUE, FONT_BOLD)
    label(c, 188, 290, "50 mm", 7, BLUE, FONT_BOLD)
    c.showPage()


def row(c, y, tag, heading, lines):
    label(c, 10, y, tag, 10, BLUE, FONT_BOLD)
    label(c, 25, y, heading, 13)
    for i, value in enumerate(lines):
        label(c, 25, y+7+5.6*i, value, 9.4)


def page_overview(c, art, parts):
    title(c, 1, "让镜头在整张抽出时打开", "全行程纸样   /   镜头随内卡向右移动，花固定在镜头后面。红色竖栅留在封套上。")
    for x, d, caption in [(37, 0, "推到底"), (105, 90, "抽到一半"), (173, 180, "完全抽出")]:
        r, y = 19, 59
        shape(c, arc(x,y,r+1.6), fill="#333330")
        c.saveState()
        c.clipPath(_draw_path(c, arc(x,y,r)), stroke=0)
        _photo(c, art, x-m.CX*r/m.APERTURE, y-m.CY*r/m.APERTURE,
               m.WIDTH*r/m.APERTURE, m.HEIGHT*r/m.APERTURE)
        for i in range(m.iris.COUNT):
            points = [(px*r/m.APERTURE, py*r/m.APERTURE) for px,py in m.leaf_at(m.ring_angle(d), i)]
            shape(c, points, x, y, fill="#515251", stroke="#9b9b96", weight=.12)
        c.restoreState()
        label(c, x-14, 86, f"{d} mm", 12, BLUE, FONT_BOLD)
        label(c, x-14, 93, caption, 10)
    label(c, 10, 107, "从相机正面透视背部传动", 14)
    label(c, 10, 114, "图中已抽出 90 mm。只有红点固定在套口。斜槽、转环和相机都随内卡向右走。", 9, BLUE)
    scale, ox, oy = .73, 31, 121
    def diagram(points, *, dy=0, **kw):
        shape(c, [(a*scale, (b+dy)*scale) for a,b in points], ox, oy, **kw)
    diagram(m.card_edge(), fill=PAPER, stroke=LINE)
    diagram(arc(m.CX, m.CY, m.RING_RADIUS), fill="#d5d8ca", stroke=BLUE)
    diagram(arc(m.CX, m.CY, m.APERTURE), fill=PAPER, stroke=BLUE)
    diagram(parts["yoke"].outline, dy=9, fill="#c4d9d0", stroke=BLUE)
    for hole in parts["yoke"].holes:
        diagram(hole, dy=9, fill=PAPER, stroke=BLUE)
    diagram(arc(*m.drive_xy(m.ring_angle(90)), 1.9), fill=INK)
    diagram(arc(90, m.MOUTH_Y, 2.6), fill=RED)
    line(c, (ox+90*scale,oy+m.MOUTH_Y*scale-2.2), (ox+90*scale,oy-1), RED)
    label(c, 83, 119, "套口固定销", 8.5, RED)
    line(c, (129,164), (142,177))
    label(c, 143, 180, "转环上的销", 8.5, BLUE)
    line(c, (169,163), (187,163))
    shape(c, [(184,161.9), (187,163), (184,164.1)], fill=BLUE)
    label(c, 169, 170, "向右抽", 8.5, BLUE)
    label(c, 13, 203, "抽 180 mm", 12, BLUE)
    label(c, 69, 203, "滑板下移 18 mm", 12, BLUE)
    label(c, 143, 203, "转环旋转约 31°", 12, BLUE)
    row(c, 220, "01", "先做白样", [
        "先用第 2、3 页和第 4 页的 B 板试抽拉，顺畅后再装第 5 页的八片叶片。",
        "单层印图经过同一副竖栅时会再次对齐。要在套外继续打开并停住，镜头里需要活动件。"])
    row(c, 248, "02", "备料", [
        "试样可用 250–350 g/m² 卡纸、0.10–0.15 mm 深色薄 PET 做叶片、约 0.3 mm PET 做弹片。",
        "Ø1 mm 光面圆杆裁 20 根销，按各层实厚截长。另备两枚薄垫圈、胶和垫框纸。"])
    footer(c)


def page_slider(c, parts):
    title(c, 2, "背面滑板与出入口", "所有零件均按相机正视方向画。转印时始终让同一条边朝上、手柄朝右。")
    x, y = 9, 39
    label(c, 10, 36, "S   /   纵向滑板，薄硬卡或挺括胶片", 9, BLUE)
    _cut(c, parts["yoke"], x, y)
    label(c, x+17, y+43, "S", 10, BLUE, FONT_BOLD)
    label(c, x+48, y+37, "两条竖孔套在 B 板导向销上", 8.5, BLUE)
    label(c, x+91, y+52, "横孔接转环销", 8.5, BLUE)
    label(c, 10, 101, "从左边喇叭口沿两边分开裁，再挖掉中间细条。两端之间的斜槽要平滑。", 9.4)
    _cut(c, parts["spring"], 15-167.1, 109-47.4)
    label(c, 32, 115, "K   /   侧边弹片", 11)
    label(c, 32, 123, "只粘宽脚，小尖端自由。两个浅凹口分别扣住闭合位和全开位。", 9.2)
    label(c, 32, 131, "上胶前轻推过凹口，弹片应能弹开并回位。", 9.2)
    label(c, 10, 151, "G   /   内卡背盖，水平长口供套口固定销穿过", 9, BLUE)
    _cut(c, parts["back"], x, 155)
    label(c, 12, 264, "G 与 B 齐边。先试插左端喇叭口，再沿垫条贴合背盖。", 9.3)
    label(c, 12, 271, "右侧把手固定在内卡上。手握把手试拉，滑板在背盖下面上下走。", 9.3)
    footer(c)


def page_sleeve(c, profile):
    title(c, 3, "开口试验套", "手头没有现成封套时用这一页。试验套含外侧 4 mm 粘边，尺寸比参考图宽松。")
    front, back = m.sleeve_parts()
    x, y = 14, 42
    label(c, 10, 36, "J   /   固定背板，小耳上的圆孔装固定销", 9, BLUE)
    _cut(c, back, x, y)
    for patch in [rect(-4,-4.5,184,4), rect(-4,97.5,184,4), rect(-4,-.5,4,98)]:
        dashed(c, patch, x, y)
    dashed(c, rect(170,18.5,15,11), x, y)
    label(c, 24, 78, "虚线带上贴等宽垫条，右边整边敞开。", 11, BLUE)
    label(c, 24, 89, "先量装好内卡最厚处，再把三边垫高约多 0.3–0.5 mm 试滑。", 9.2)
    label(c, 24, 98, "可用薄片补强右耳。销由背面朝镜头伸出，穿过 G，伸入 S 的斜槽。", 9.2)
    label(c, 24, 107, "先留长试配，再修至能推斜槽侧壁且尖端碰不到 B 板。", 9.2)
    label(c, 24, 116, "闭合内卡左边贴左挡边。销心距左挡边 180 mm，距内卡顶边 24 mm。", 9.2)
    label(c, 10, 155, "V   /   固定前片，可转印到红卡上。先用上下两条纸桥临时压住内卡试滑。", 9, BLUE)
    wx, wy, ww, wh = profile.window_mm
    holes = [rect(wx+i*profile.period_mm, wy, profile.slit_width_mm, wh)
             for i in range(round((ww-profile.slit_width_mm)/profile.period_mm)+1)]
    _cut(c, Part(front.outline, holes), x, 164)
    label(c, 12, 272, "参考图估算有 38 条透光缝，约 4.04 mm 一个栅距。试验套内净高 98 mm。", 9.3)
    footer(c)


def page_art(c, art, parts):
    title(c, 4, "相机面板与花卉底板", "内卡主体 179 × 97 mm，右侧另留握柄。相机面和所有固定板须齐边。")
    x, y = 9, 39
    label(c, 10, 36, "A   /   正面，裁掉白色镜头圆孔", 9, BLUE)
    shape(c, parts["face"].outline, x,y,fill=PAPER)
    _photo(c, art, x,y,m.WIDTH,m.HEIGHT)
    shape(c, arc(m.CX,m.CY,m.APERTURE), x,y, fill="#ffffff")
    _cut(c, parts["face"], x,y)
    label(c, x+181, y+34, "拉", 10, INK)
    y = 158
    label(c, 10, 153, "B   /   花卉朝前，弧孔给转环长销让位。两圆孔装朝后的滑板导向销。", 9, BLUE)
    c.saveState()
    c.clipPath(_draw_path(c, arc(m.CX,m.CY,m.APERTURE+1), x,y), stroke=0)
    _photo(c, art, x,y,m.WIDTH,m.HEIGHT)
    c.restoreState()
    _cut(c, parts["flower"], x,y)
    for patch in m.BACK_SPACERS:
        dashed(c, rect(*patch), x,y)
    dashed(c, parts["spring"].outline, x,y)
    label(c, 14, 266, "虚线位置透光描到 B 的背面。四块垫条支起 G，弹片只在宽脚处点胶。", 9.3)
    label(c, 14, 272, "背盖与 B 的间距应略大于滑板和销头垫圈的叠厚，留到能用手指轻推。", 9.3)
    footer(c)


def page_iris(c, parts):
    title(c, 5, "转环与八片快门", "红线均为切割轮廓。销杆约 Ø1 mm，活动轴孔 Ø1.3 mm，弧槽宽 1.5 mm。")
    x, y = 14, 39
    label(c, 10, 36, "P   /   固定轴板，八个圆孔供叶片的前轴转动", 9, BLUE)
    _cut(c, parts["carrier"], x, y)
    dashed(c, m.leaf_at(0), x+m.CX, y+m.CY)
    label(c, x+14, y+32, "右侧第一片的闭合姿态", 8.5, BLUE)
    line(c, (x+52,y+33), (x+m.CX+11, y+m.CY-12), BLUE, .13)
    label(c, 12, 151, "D   /   转环，建议用平整硬卡或胶片", 9, BLUE)
    label(c, 108, 151, "L × 8   /   照同一方向转印到薄 PET", 9, BLUE)
    rx, ry = 52, 195
    _cut(c, parts["ring"], rx,ry)
    line(c, (rx,ry-m.RING_RADIUS+.7), (rx,ry-m.RING_RADIUS+2.9))
    label(c, rx-7, ry+1, "顶标", 9, BLUE)
    for i in range(8):
        bx, by = 110+45*(i%2), 170+23*(i//2)
        _cut(c, parts["blade"], bx, by)
        label(c, bx+13, by-7, str(i+1), 8, BLUE, FONT_BOLD)
    label(c, 12, 250, "每片有两根短销。靠钝尾的孔装朝相机面的轴销，另一孔装朝背面的随动销。", 9.3)
    label(c, 12, 258, "将销固定在叶片上，使反面齐平。转环独立小圆孔装一根朝背面的长销。", 9.3)
    label(c, 12, 266, "顶部蓝短线标记转环闭位。八个弧槽穿透，每槽接一枚叶片的随动销。", 9.3)
    footer(c)


def page_guides(c, parts):
    title(c, 6, "叶片隔框与转环导框", "先把垫框干叠起来试。按实际叶片搭接厚度和销高决定垫几层，同一模板可重复打印。")
    for key, y, name in [("blade-guide",39,"H1   /   叶片隔框"), ("ring-guide",158,"H2   /   转环导框")]:
        label(c, 10, y-3, name, 9, BLUE)
        _cut(c, parts[key], 14, y)
        if key == "ring-guide":
            sy = y+m.CY-m.RING_RADIUS-.35
            line(c, (14+m.CX,sy-.8), (14+m.CX,sy-3.2))
            # Keep the cross-section inside the discarded centre of the spacer.
            tx, ty = 14+m.CX-21, y+m.CY-17
            label(c, tx, ty-3, "镜头处侧剖示意", 9.5, BLUE)
            for i,(name, color) in enumerate([("相机面和轴板",INK), ("叶片","#62645c"),
                                              ("转环",BLUE), ("花卉底板","#a58aa4"),
                                              ("背面滑板","#628979"), ("内卡背盖",INK)]):
                level = ty+i*6.4
                line(c, (tx,level), (tx+13,level), color, .65 if i in (1,2,4) else .3)
                label(c, tx+16, level+1.1, name, 8, color)
    label(c, 12, 265, "H1 给叶片叠层和转动留空间，H2 使转环保持同心。胶只涂在固定实边上。", 9.3)
    label(c, 12, 272, "转环应能轻拨到底；随动销在全行程中都要留在各自槽内，销尖不能擦相邻板。", 9.3)
    footer(c)


def page_assembly(c):
    title(c, 7, "装配与首件验收", "先试传动，再合相机面。裁每页前先用直尺量页脚标尺，打印对话框选实际大小或 100%。")
    row(c, 43, "01", "空载试斜槽", [
        "在 B 背面装两根朝后的导向销。套上 S 的两条竖孔，加可自由滑动的薄垫圈。",
        "按 B 背面的描线装 K。图纸为正视方向，从背面看时把手在左。试推 S 上下 18 mm。",
        "把 B、S 放到 J 上，套口销伸入斜槽。沿水平方向抽 0、45、90、135、180 mm，",
        "滑板应依次下移 0、4.5、9、13.5、18 mm。临时夹上 G 再试，左端应能脱出并重新咬入。"])
    row(c, 82, "02", "在花上叠出镜头", [
        "B 花面朝上，架空背面。把 H2 固定在 B 上，放入 D，让顶标对齐，长销穿过 B 的弧孔",
        "并套入 S 的短横孔。把 S 置于闭位。在 H2 上放 H1，按第 5 页的虚线放右侧第一片。",
        "顺时针排齐八片，每枚随动销向下入环槽。搭接处每片压住顺时针下一片，末片穿搭回首片。",
        "将 P 的八孔对上朝前的八根轴。轻压 P、试拨滑板，确认叶片能逐一退到镜孔外。"])
    row(c, 121, "03", "留好厚度，再封面", [
        "用垫框调到八根轴不会跳孔、随动销不蹭 B。把 A 贴在 P 前面，正面对准同一镜孔。",
        "在 B 背面四个虚线区垫高 G，使导向销帽与弹片可自由活动。套口销依次穿过 G 和 S。",
        "从正面到背面依次为 A、P、H1 与叶片、H2 与转环、B、S 与 K、G，最后是纸套背板 J。"])
    row(c, 154, "04", "合试验套", [
        "在 J 的上、下、左三边贴垫条。按内卡成品实厚加起始余量试滑，最后盖上前片 V。",
        "旧封套可保留正面竖栅，但套口背面须增加固定销，也要容纳内卡叠厚。现有尺寸来自截图。",
        "若旧套太紧，可保留竖栅面，换成按实测厚度垫高的背板。"])
    row(c, 187, "05", "观察抽出、脱离和回插", [
        "闭合时看不到花。分四段缓拉，花应从中央逐渐显露；镜头经过套口后仍应继续打开。",
        "完全抽离后让手松开，花应保持全露。将卡重新插回，固定销应从左端进入并沿原路闭合。",
        "来回试十次并记录卡点。开位退回先调 K；回插顶住先查喇叭口与套口销的高度；",
        "若叶片翘起或跳槽，复核销的朝向、叠片顺序和 H1、H2 的层高。"])
    line(c, (10,225), (199,225), LINE, .15)
    label(c, 10, 236, "样件状态", 12, BLUE)
    label(c, 10, 245, "180 mm 为设计行程。入口放宽和销槽间隙会影响最后几毫米的到位时机，须用首件测定。", 9.4)
    label(c, 10, 254, "虹膜原理参考", 9, BLUE)
    source = "US 3,785,265 A  /  Iris diaphragm"
    label(c, 39, 254, source, 9, BLUE, FONT_BOLD)
    c.linkURL("https://patents.google.com/patent/US3785265A",
              (39*mm,41*mm,112*mm,47*mm), relative=0, thickness=0)
    footer(c)


def make_pdf(path, font_path):
    spec = json.loads(EXAMPLE.read_text())
    profile = Profile.from_dict(json.loads((EXAMPLE.parent / spec["profile"]).read_text()))
    design = RadialReveal.from_spec(profile, spec["animation"])
    if (profile.insert_width_mm, profile.insert_height_mm, *design.lens[:3]) != (
            m.WIDTH, m.HEIGHT, m.CX, m.CY, m.APERTURE):
        raise ValueError("Full-stroke cutter and printed camera lens are out of register")
    art = design.register(normalize_insert(EXAMPLE.parent/spec["animation"]["files"][1], profile), profile)
    parts = m.card_parts()
    _register_fonts()
    pdfmetrics.registerFont(TTFont(CJK, str(font_path)))
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1, initialFontName=FONT_BOLD)
    c.setTitle("相机全行程抽拉快门卡 · 原尺寸结构白样")
    c.setAuthor("Paper Motion Kit")
    page_overview(c, art, parts)
    page_slider(c, parts)
    page_sleeve(c, profile)
    page_art(c, art, parts)
    page_iris(c, parts)
    page_guides(c, parts)
    page_assembly(c)
    c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=OUTPUT)
    cli.add_argument("--font", type=Path, default=Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
                     help="Embeddable TrueType font covering Simplified Chinese")
    args = cli.parse_args()
    make_pdf(args.out, args.font)
