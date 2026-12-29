"""Build the mechanical iris preview and the 1:1 print/cut set from the same parts."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from . import __version__
from . import camera as g
from .export import FONT_BOLD, _register_fonts, _ruler
from .preview import _data_url, web_template
from .sleeve_export import CJK, _text

CUT = "#975358"
INK = "#302d2a"
GRID = "#302a27"


def _draw_path(c, points, x=0, y=0):
    path = c.beginPath()
    for i, (px, py) in enumerate(points):
        op = path.lineTo if i else path.moveTo
        op((x+px)*mm, (297-y-py)*mm)
    path.close()
    return path


def _cut(c, part, x, y):
    c.setLineWidth(.10*mm)
    c.setStrokeColor(HexColor(CUT))
    for loop in (part.outline, *part.holes):
        c.drawPath(_draw_path(c,loop,x,y),stroke=1,fill=0)


def _photo(c, image, x, y, w, h):
    c.drawImage(ImageReader(image),x*mm,(297-y-h)*mm,w*mm,h*mm,mask="auto")


def _mark(c, x, y):
    c.setStrokeColor(HexColor(INK))
    c.setLineWidth(.2*mm)
    c.line(x*mm,(297-y)*mm,x*mm,(297-y-1.15)*mm)


def _header(c, n, title, note):
    _text(c, 16, 13, "PAPER MOTION KIT   /   CAMERA", 9, INK, FONT_BOLD)
    _text(c, 177, 13, f"0{n} / 05", 9, INK, FONT_BOLD)
    _text(c, 16, 23, title, 18, INK)
    _text(c, 16, 30, note, 8.5, INK)


def _notes(c, y, lines):
    for i, text in enumerate(lines):
        _text(c, 16, y+6*i, text, 9, INK)


def _footer(c):
    _text(c, 16, 287, "原尺寸打样   /   单面打印   /   纸厚、销钉高度和滑动余量请用首件确认。", 8, INK)
    c.showPage()


def _write_pdf(path, art, parts):
    _register_fonts()
    if CJK not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(CJK, str(Path(__file__).with_name("fonts") / "print-sc.ttf")))
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1, initialFontName=FONT_BOLD)
    c.setTitle("Camera paper iris / 1:1")
    c.setAuthor("Paper Motion Kit")
    face, flower, tab, blade = art
    cx,cy = g.CENTER
    x, y1, y2 = (210-g.WIDTH)/2, 40, 162
    _header(c, 1, "相机面板与花卉底板", "A4 单面彩印在硬卡上。红细线裁切或打孔，顶边朝上。两块板各为 162 × 106.8 mm。")
    _photo(c, face, x,y1,g.WIDTH,g.HEIGHT)
    c.setFillColor(HexColor("#ffffff"))
    c.circle((x+cx)*mm,(297-y1-cy)*mm,g.LENS*mm,fill=1,stroke=0)
    _cut(c,parts["front"],x,y1)
    _text(c, x, y2-3, "花卉底板   /   八个小孔承托叶片的下销", 8.5, INK)
    _photo(c,flower,x+cx-g.LENS,y2+cy-g.LENS,2*g.LENS,2*g.LENS)
    _cut(c,parts["back"],x,y2)
    _mark(c,x+cx,y2+cy-g.RING_OUTER)
    _footer(c)

    _header(c, 2, "叶片隔框与转环导框", "按实测厚度叠纸框。上胶位置限于固定框四周，圆形内腔保持通畅。")
    for name, y, text in [("blade-spacer",y1,"叶片隔框   /   与花卉底板齐边粘合"),
                           ("ring-guide",y2,"转环导框   /   框厚略高于转环，四周留出滑动余量")]:
        _cut(c,parts[name],x,y)
        _text(c,x+5,y+8,text,8.5,INK)
        _mark(c,x+cx,y+cy-(42.45 if name=="blade-spacer" else g.RING_OUTER+.4)-1.5)
    _footer(c)

    _header(c,3,"拉片与水平导槽","上方整块为固定导槽板。右侧出口留通，下方的折角拉片整块裁下。")
    _cut(c,parts["slider-guide"],x,y1)
    _text(c,x+5,y1+8,"导槽板   /   圆孔朝向镜头",8.5,INK)
    xs, ys = -48, 151
    c.setFillColor(HexColor("#f2e1cf"))
    c.drawPath(_draw_path(c,parts["slider"].outline,xs,ys),fill=1,stroke=0)
    c.saveState()
    c.clipPath(_draw_path(c,parts["slider"].outline,xs,ys),stroke=0)
    _photo(c,tab,xs+g.WIDTH,ys+g.TAB_Y-g.TAB_HALF,g.TAB_END-g.WIDTH,2*g.TAB_HALF)
    c.restoreState()
    _cut(c,parts["slider"],xs,ys)
    _notes(c,228,["拉片上的竖向长孔套住转环的上销。装好后先将拉片推到最左端。",
                  "向右拉 20 mm，叶片开足。导槽的两端限制行程。反向推回应平顺闭合。",
                  "树脂胶片或薄卡均可作拉片。按实际厚度叠导槽板，让拉片轻松滑动。",
                  "用直尺量下方刻度，长度应为 50 mm。所有页均选实际大小或 100%。"])
    _ruler(c,18,297-262)
    _footer(c)

    _header(c,4,"转环与八枚快门叶片","转环用硬卡，叶片用薄而挺的纸。先裁封闭孔槽，再裁外轮廓，光滑面朝前。")
    rx, ry = 65,81
    _cut(c,parts["drive-ring"],rx,ry)
    _mark(c,rx,ry-g.RING_OUTER+1.1)
    _text(c,113,66,"转环顶标朝上",12,INK)
    _text(c,113,75,"八条弧槽各容纳一枚叶片的上销。",8.5,INK)
    _text(c,113,82,"左上小圆孔安装拉片驱动销。",8.5,INK)
    _text(c,113,89,"先干装，转环外缘应能自由转动。",8.5,INK)
    for i in range(g.COUNT):
        bx, by = 20+(i%4)*46, 159+(i//4)*39
        tx,ty,tw,th = g.TEX_BOX
        _photo(c,blade,bx+tx,by+ty,tw,th)
        _cut(c,parts["blade"],bx,by)
        _text(c,bx-1,by+8,f"{i+1}",8,INK,FONT_BOLD)
    _notes(c,224,["每枚叶片有两根约 1 mm 的短销。靠圆钝尾端的孔装向下的轴销，靠长侧边的孔装向上的随动销。",
                  "可将短圆杆按层高截取并粘在叶片上。下销从背面固定，上表面齐平，供相邻叶片搭过。",
                  "先把八枚下销插入底板八孔，每枚压住前一枚，最后一枚与第一枚同样搭接。",
                  "转环顶标对齐底板顶标，八个随动销同时进入各自弧槽。搭接处和转动面应保持无胶。"])
    _footer(c)

    _header(c,5,"镜头细栅与总装","本页使用适配打印机的透明片。沿外框裁切，只在四角粘到机身面板背面。")
    fx, fy, side = 25,47,54.
    c.setStrokeColor(HexColor(CUT))
    c.setLineWidth(.1*mm)
    c.rect(fx*mm,(297-fy-side)*mm,side*mm,side*mm,stroke=1,fill=0)
    c.saveState()
    c.clipPath(_draw_path(c, g.arc(0,0,g.LENS), fx+side/2,fy+side/2),stroke=0)
    c.setFillColor(HexColor(GRID))
    for rib in g.GRID:
        c.rect((fx+side/2+rib-g.GRID_WIDTH/2)*mm,(297-fy-side/2-g.LENS)*mm,
               g.GRID_WIDTH*mm,2*g.LENS*mm,stroke=0,fill=1)
    c.restoreState()
    _text(c,91,65,"细栅朝向观察者",11,INK)
    _text(c,91,75,"将细栅圆心与面板圆孔重合。",9,INK)
    _text(c,91,83,"透明片与转动叶片之间留有间隙。",9,INK)
    _text(c,16,124,"从后向前装配",15,INK)
    _notes(c,137,["1   花卉底板上粘叶片隔框，装入八枚叶片。轴销在底板背后须有转动空间。",
                  "2   叠上转环导框和转环。转环小圆孔的驱动销向前突出，叶片随动销在槽内滑动。",
                  "3   放上水平导槽板和拉片，使驱动销进入竖向长孔。先试拉，确认两端均能到位。",
                  "4   将细栅贴在面板背后，最后沿实心周边合面。右侧纸签和开口处留空。",
                  "5   闭合时中心保留小花孔。缓拉至中间，八条叶缘应同时退开，拉到底可见整朵鸢尾。",
                  "6   推回后重复数次，检查叶片搭接、槽边摩擦与各层净空，再决定最终材料厚度。"])
    _ruler(c,21,297-219)
    _ruler(c,182,297-201,vertical=True)
    _footer(c)
    c.save()


def _cut_svg(path, part):
    """Each individual cutter part uses its own zero-based millimetre artboard."""
    xmin,ymin = map(min,zip(*part.outline))
    xmax,ymax = map(max,zip(*part.outline))
    w,h = xmax-xmin,ymax-ymin
    svg = ET.Element("svg",xmlns="http://www.w3.org/2000/svg",width=f"{w:.4f}mm",height=f"{h:.4f}mm",
                     viewBox=f"0 0 {w:.4f} {h:.4f}")
    group = ET.SubElement(svg,"g",id="CUT",fill="none",stroke=CUT,attrib={"stroke-width":"0.1"})
    for loop in [*part.holes,part.outline]:
        points = " ".join(f"{x-xmin:.4f},{y-ymin:.4f}" for x,y in loop)
        ET.SubElement(group,"polygon",points=points)
    ET.ElementTree(svg).write(path,encoding="utf-8",xml_declaration=True)


def build_camera(project_path, project, outdir):
    paths = [(project_path.parent / project[key]).resolve() for key in ("artwork","blade_grain")]
    with Image.open(paths[0]) as source, Image.open(paths[1]) as grain:
        art = g.registered_art(source,grain)
    parts = g.parts()
    pdf = outdir / "print-kit.pdf"
    _write_pdf(pdf, art, parts)
    outputs = {"pdf":pdf}
    for name, part in parts.items():
        path = outdir / f"camera-{name}.svg"
        _cut_svg(path,part)
        outputs[name+"_svg"] = path
    pack = outdir / "print-pack.zip"
    with ZipFile(pack,"w") as archive:
        for path in outputs.values():
            archive.writestr(ZipInfo(path.name),path.read_bytes(),compress_type=ZIP_DEFLATED)
    face, flower, tab, blade = art
    data = {"size":[g.WIDTH,g.HEIGHT],"center":g.CENTER,"radius":g.LENS,"travel":g.TRAVEL,
            "driveRadius":g.DRIVE_RADIUS,"angle":g.BLADE_ANGLE,"count":g.COUNT,"pivot":g.PIVOT,
            "bladeBox":g.TEX_BOX,"bladePath":parts["blade"].outline,"grid":g.GRID,"gridWidth":g.GRID_WIDTH,
            "tabY":g.TAB_Y,"tabHalf":g.TAB_HALF,"tabEnd":g.TAB_END,
            "face":_data_url(face,"JPEG"),"flower":_data_url(flower,"JPEG"),
            "tab":_data_url(tab,"JPEG"),"blade":_data_url(blade)}
    preview = outdir / "preview.html"
    preview.write_text(web_template("camera",project["title"]).replace("__BUILD_DATA__",json.dumps(data)),encoding="utf-8")
    outputs.update(print_pack=pack,preview=preview)
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"schema_version":1, "compiler":f"paper-motion-kit/{__version__}", "project":project["name"],
                "mechanism":"paper-iris", "calibration_status":"UNVERIFIED_PHYSICAL_SAMPLE",
                "profile":{"width_mm":g.WIDTH,"height_mm":g.HEIGHT,"lens_radius_mm":g.LENS,
                           "pull_mm":g.TRAVEL,"blade_count":g.COUNT,"blade_rotation_deg":math.degrees(g.BLADE_ANGLE)},
                "input_sha256":{p.name:digest(p) for p in (project_path,*paths)},
                "outputs":{k:p.name for k,p in outputs.items()},
                "output_sha256":{p.name:digest(p) for p in outputs.values()}}
    (outdir/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return manifest
