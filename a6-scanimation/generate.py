"""Print and preview three-view scanimation for a 148 x 105 mm strip overlay."""
import argparse
import io
import math
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

WIDTH, HEIGHT = 148, 105
LEFT = 31
ROWS = (157, 35)
EYES = (-11, 0, 11)
STEP_IN_LISTING = 2.286
DEFAULT_PITCHES = (3 * STEP_IN_LISTING, STEP_IN_LISTING)
FONT = Path(__file__).resolve().parents[1] / 'papermotion' / 'fonts' / 'print-sc.ttf'


def rect(c, x, y, w, h, gray):
    c.setFillGray(gray)
    c.rect(x, y, w, h, fill=1, stroke=0)


def polygon(c, points, gray):
    p = c.beginPath()
    p.moveTo(*points[0])
    for point in points[1:]:
        p.lineTo(*point)
    p.close()
    c.setFillGray(gray)
    c.drawPath(p, fill=1, stroke=0)


def draw_scene(c, eye):
    # Local x,y are the image coordinates of each plane at the central eye.
    def dx(depth):
        return 80 * eye * (1/100 - 1/depth)

    c.saveState()
    clip = c.beginPath()
    clip.rect(0, 12, WIDTH, 88)
    c.clipPath(clip, stroke=0)
    # Cut flat terraces into two distant ridges.
    for depth, base, heights, gray in [
        (260, 52, (4, 8, 15, 21, 29, 33, 28, 23, 15, 10, 14, 23, 29, 33, 27, 20, 12, 7, 9), .51),
        (165, 40, (4, 8, 14, 18, 12, 7, 9, 13, 21, 28, 24, 18, 14, 9, 14, 17, 19, 11, 6), .71),
    ]:
        for i, height in enumerate(heights):
            rect(c, -19+10*i+dx(depth), 12, 10, base+height-12, gray)
    # The large central tree is the zero-parallax landmark.
    rect(c, -10, 12, 170, 28, .93)
    for x,y,s in [(20,40,.68),(66,40,1),(118,40,.73)]:
        c.saveState()
        c.translate(x, y)
        c.scale(s, s)
        rect(c, -2, 0, 5, 22, .06)
        rect(c, -12, 15, 24, 12, .09)
        rect(c, -7, 23, 16, 11, .09)
        rect(c, -2, 30, 8, 8, .09)
        rect(c, 6, 15, 6, 9, .24)
        rect(c, -8, 25, 6, 2, .43)
        c.restoreState()
    # Overlapping near blocks with a top turf plane and a shaded right face.
    for x, y, width, height in [(-20, 9, 50, 20),(27, 7, 29, 15),(77, 8, 35, 23),(132, 10, 38, 17)]:
        x += dx(52)
        rect(c, x, y, width, height, .15)
        polygon(c, [(x,y+height),(x+width,y+height),(x+width+6,y+height+4),(x+6,y+height+4)], .45)
        polygon(c, [(x+width,y),(x+width+6,y+4),(x+width+6,y+height+4),(x+width,y+height)], .06)
        rect(c, x+width*.42,y+height+3,3,4,.14)
        rect(c, x+width*.42+3,y+height+3,3,2,.14)
        rect(c, x+5,y+height-6,5,2,.59)
    c.restoreState()


def text(c, x, y, value, pt=8, font='Helvetica'):
    c.setFont(font, pt/mm)
    c.setFillGray(.10)
    c.drawString(x,y,value)


def masks(pitch, phase, view):
    step = pitch/3
    first = phase + view * step
    for k in range(math.floor(-first/pitch), math.ceil((WIDTH-first)/pitch)):
        left = first + k*pitch
        a, b = max(0,left), min(WIDTH,left+step)
        if a < b:
            yield a, b


def insert(c, pitch, phase, reverse):
    # Fixed card + overlay moving right selects views 1,2,3.
    for i, eye in enumerate(EYES):
        c.saveState()
        p = c.beginPath()
        slot = 2-i if reverse else i
        for a,b in masks(pitch,phase,slot):
            p.rect(a, 0, b-a, HEIGHT)
        c.clipPath(p,stroke=0)
        draw_scene(c,eye)
        rect(c, i*WIDTH/3, 6.5, WIDTH/3, 3, 0)
        c.restoreState()
    for i in range(3):
        text(c, (i+.5)*WIDTH/3-1, 2.1, str(i+1), 8)
    c.setLineWidth(.15)
    for x,sx in [(0,-1),(WIDTH,1)]:
        for y,sy in [(0,-1),(HEIGHT,1)]:
            c.line(x+sx,y,x+4*sx,y)
            c.line(x,y+sy,x,y+4*sy)


def sheet(path, pitches, phase, reverse):
    c = Canvas(str(path), pagesize=(210*mm,297*mm), invariant=1)
    c.setTitle('Ridge Orchard | A6 three-frame scanimation')
    c.scale(mm,mm)
    text(c, LEFT, 282, 'Ridge Orchard', 23,'Times-Bold')
    text(c, LEFT, 275, 'A6   /   THREE-FRAME SCANIMATION', 9,'Courier-Bold')
    for i,(pitch,base) in enumerate(zip(pitches,ROWS)):
        text(c,LEFT,base+HEIGHT+3.2,
             f'{"AB"[i]}    /    Period {pitch:.4f} mm     /    Step {pitch/3:.4f} mm     /    Phase {phase:g} mm',9)
        c.saveState()
        c.translate(LEFT,base)
        insert(c,pitch,phase%pitch,reverse)
        c.restoreState()
    text(c,LEFT,24,'Print A4 at 100%. Cut one card at the corner marks. Align the overlay vertically and slide it right.',8)
    c.setLineWidth(.18)
    c.line(LEFT,14,LEFT+100,14)
    for j in range(101):
        c.line(LEFT+j,14,LEFT+j,14+(3 if j%10==0 else 1))
    text(c,LEFT+104,13,'100 mm',8)
    c.showPage()
    c.save()


def previews(pdf, pitches, phase, slit_width, reverse, out):
    scale = 6
    font = ImageFont.truetype(str(FONT),22)
    def to_image(page, box):
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale/mm,scale/mm),clip=box,colorspace=pymupdf.csGRAY)
        return Image.frombytes('L',(pix.width,pix.height),pix.samples)
    # Rasterize the finished page. Sample the physical apertures in PDF page coordinates.
    with pymupdf.open(pdf) as doc:
        for i,(pitch,base) in enumerate(zip(pitches,ROWS)):
            box = pymupdf.Rect(LEFT*mm,(297-base-HEIGHT)*mm,(LEFT+WIDTH)*mm,(297-base)*mm)
            plate = to_image(doc[0],box)
            x = (np.arange(plate.width)+.5+math.floor(LEFT*scale))/scale-LEFT
            aperture = pitch/3 if slit_width is None else slit_width
            frames = []
            for n in range(13):
                travel = pitch/3*n/6
                visible = ((x-phase-travel)%pitch < aperture) & (x >= travel)
                pixels = np.where(visible[None,:],np.asarray(plate),12).astype(np.uint8)
                # As the sheet moves, its left edge uncovers the print.
                pixels[:, x<travel] = np.asarray(plate)[:,x<travel]
                simulation = Image.fromarray(pixels).resize((740,525),Image.Resampling.LANCZOS)
                card = Image.new('L',(764,597),248)
                card.paste(simulation,(12,52))
                ImageDraw.Draw(card).text((14,13), f'{"AB"[i]}    /    A6     + {travel:.2f} mm',font=font,fill=18)
                frames.append(card)
            frames[0].save(out/f'overlay-{"ab"[i]}.gif',save_all=True,append_images=frames[1:]+frames[-2:0:-1],
                           duration=[600]+[80]*5+[450]+[80]*5+[600]+[80]*5+[450]+[80]*5,loop=0)
    # Unobstructed reference made from the same three drawings.
    buf=io.BytesIO()
    c=Canvas(buf,pagesize=(WIDTH*mm,HEIGHT*mm),invariant=1)
    for eye in EYES[::(-1 if reverse else 1)]:
        c.scale(mm,mm)
        draw_scene(c,eye)
        c.showPage()
    c.save()
    with pymupdf.open(stream=buf.getvalue(),filetype='pdf') as doc:
        frames=[to_image(p,None).resize((740,525),Image.Resampling.LANCZOS) for p in doc]
    frames[0].save(out/'three-views.gif',save_all=True,append_images=frames[1:]+frames[1:2],duration=430,loop=0)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--pitch',type=float,nargs=2,metavar=('A_MM','B_MM'),default=DEFAULT_PITCHES,
                    help='full repeat: clear-slit center to the next clear-slit center')
    ap.add_argument('--phase',type=float,default=0,help='printed stripe offset in mm')
    ap.add_argument('--slit',type=float,help='measured clear width in mm for both simulations; default: each period / 3')
    ap.add_argument('--reverse',action='store_true',help='reverse the three camera views')
    ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    args=ap.parse_args()
    if not all(.1 <= p <= WIDTH for p in args.pitch) or not math.isfinite(args.phase):
        ap.error('Use finite periods from 0.1 to 148 mm and finite phase.')
    if args.slit is not None and not 0 < args.slit < min(args.pitch):
        ap.error('Clear width must be positive and smaller than each period.')
    args.out.mkdir(parents=True,exist_ok=True)
    pdf=args.out/'ridge-orchard-a6.pdf'
    sheet(pdf,args.pitch,args.phase,args.reverse)
    previews(pdf,args.pitch,args.phase,args.slit,args.reverse,args.out)


if __name__=='__main__':
    main()
