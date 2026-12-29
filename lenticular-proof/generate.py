"""Generate the Ridge Orchard lenticular proof. All drawing coordinates are mm."""
import argparse
import math
from pathlib import Path

import pymupdf as fitz
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

SIZE = 80
ZERO = 100
FOCAL = 80
BASELINE = 11


def cameras(n):
    return [BASELINE * (i / (n - 1) - .5) for i in range(n)]


def shift(eye, depth):
    # Parallel optical axes, asymmetric frustum centered on the same plane.
    return FOCAL * eye * (1 / ZERO - 1 / depth)


def poly(c, points, gray):
    c.setFillGray(gray)
    path = c.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


def block(c, x, y, w, h, top, front, side):
    # Three planar facets of a pixel-art block, drawn within one depth layer.
    d = w * .24
    poly(c, [(x,y),(x+w,y),(x+w,y+h),(x,y+h)], front)
    poly(c, [(x+w,y),(x+w+d,y+d*.6),(x+w+d,y+h+d*.6),(x+w,y+h)], side)
    poly(c, [(x,y+h),(x+w,y+h),(x+w+d,y+h+d*.6),(x+d,y+h+d*.6)], top)


def scene(c, eye):
    def layer(depth):
        c.translate(shift(eye, depth), 0)

    c.saveState()
    clip = c.beginPath()
    clip.rect(0, 0, SIZE, SIZE)
    c.clipPath(clip, stroke=0)
    c.setFillGray(.97)
    c.rect(0, 0, SIZE, SIZE, fill=1, stroke=0)
    for z, base, heights, gray in [
        (280, 39, [6,9,12,16,21,24,20,16,12,10,13,17,20,16,10,7,6], .76),
        (175, 31, [12,14,10,8,7,9,12,14,17,20,23,20,16,14,10,8,7], .55),
    ]:
        c.saveState()
        layer(z)
        points = [(-9, 0)]
        for i, h in enumerate(heights):
            x = -9 + i * 6
            points.extend([(x, base+h),(x+6, base+h)])
        poly(c, points + [(93,0)], gray)
        c.restoreState()
    c.saveState()
    layer(ZERO)
    block(c, 12, 19, 48, 5, .73, .47, .34)
    for x, y, scale in [(17,26,.71),(45,29,1)]:
        c.saveState()
        c.translate(x,y)
        c.scale(scale,scale)
        block(c, 0,0,4,23,.45,.29,.20)
        block(c, -7,15,16,8,.51,.28,.18)
        block(c, -4,22,12,6,.57,.32,.23)
        block(c, -1,27,7,4,.64,.39,.28)
        c.restoreState()
    c.restoreState()
    c.saveState()
    layer(53)
    for x,y,w,h in [(55,-5,26,21),(-9,-4,30,20),(20,-7,18,16)]:
        block(c,x,y,w,h,.65,.23,.15)
        block(c,x,y+h-1,w,3,.78,.42,.32)
        for j in range(6):
            px = x + (j*7 % 19)/20*w
            py = y + 2 + (j*3 % 9)
            poly(c,[(px,py),(px+1.6,py),(px+1.6,py+1),(px,py+1)],.38)
        for offset in [.21,.68]:
            gx, gy = x + offset*w, y+h+3
            poly(c,[(gx,gy),(gx,gy+3),(gx+1,gy+3),(gx+1,gy+1),(gx+2,gy+1),(gx+2,gy+2),(gx+3,gy+2),(gx+3,gy)],.24)
    c.restoreState()
    c.restoreState()


def stripes(index, n, pitch, phase, reverse):
    slot = n-1-index if reverse else index
    for period in range(-1, math.ceil(SIZE/pitch)+1):
        a = pitch*(period + slot/n - phase)
        b = pitch*(period + (slot+1)/n - phase)
        if b > 0 and a < SIZE:
            yield max(0,a), min(SIZE,b)


def label(c, x, y, value, size=9, font='Helvetica'):
    c.setFillGray(.1)
    c.setFont(font,size/mm)
    c.drawString(x,y,value)


def sheet(path, lpi, phase, reverse):
    c = Canvas(str(path),pagesize=(210*mm,297*mm),invariant=1)
    c.setTitle('Ridge Orchard | Lenticular proof')
    c.scale(mm,mm)
    label(c,16,279,'Ridge Orchard',28,'Times-Bold')
    label(c,16,269,'LENTICULAR STUDY    /    HORIZONTAL PARALLAX',9,'Courier-Bold')
    label(c,16,260,f'{lpi:g} LPI   /   phase {phase:g} cycles   /   '+('reversed' if reverse else 'forward order'),9)
    for n, y in [(4,161),(6,59)]:
        c.saveState()
        c.translate(16,y)
        for i, eye in enumerate(cameras(n)):
            c.saveState()
            mask = c.beginPath()
            for a,b in stripes(i,n,25.4/lpi,phase,reverse):
                mask.rect(a,-6,b-a,86)
            c.clipPath(mask,stroke=0)
            scene(c,eye)
            c.setFillGray(0)
            c.rect(SIZE*i/n,-6,SIZE/n,4,stroke=0,fill=1)
            c.restoreState()
        for i in range(n):
            label(c,SIZE*(i+.5)/n-1,-9.8,str(i+1),8)
        c.restoreState()
        label(c,110,y+68,f'{n} views',23,'Times-Bold')
        label(c,110,y+59,'80 x 80 mm',10,'Courier')
        lines = (['Start here. Each view gets a wider','stripe and tolerates more print blur.','The black index below the scene','identifies the selected camera.'] if n==4 else
                 ['Same endpoints, finer angular steps.','Look for a smoother sideways sweep.','If adjacent index marks merge or the','edges double, compare with 4 views.'])
        for j,s in enumerate(lines):
            label(c,110,y+46-j*5,s)
        label(c,110,y+17,'LENS RIDGES   |   VERTICAL',8,'Courier-Bold')
    label(c,16,31,'PRINT SCALE',9,'Courier-Bold')
    label(c,16,24,'A4 at 100%. Measure between the two end ticks.',10)
    c.setLineWidth(.18)
    c.line(16,17,116,17)
    for i in range(101):
        c.line(16+i,17,16+i,17+(3 if i%10==0 else 1))
    label(c,120,16,'100 mm',9,'Courier')
    c.showPage()
    c.save()


def preview(path):
    import io
    frames = []
    for eye in cameras(11):
        buf = io.BytesIO()
        c = Canvas(buf,pagesize=(320,320))
        c.scale(4,4)
        scene(c,eye)
        c.save()
        with fitz.open(stream=buf.getvalue(),filetype='pdf') as doc:
            pix = doc[0].get_pixmap(colorspace=fitz.csGRAY)
            frames.append(Image.frombytes('L',(pix.width,pix.height),pix.samples))
    frames[0].save(path,save_all=True,append_images=frames[1:]+frames[-2:0:-1],
                   duration=[320]+[85]*9+[320]+[85]*9,loop=0)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lpi',type=float,default=75)
    p.add_argument('--phase',type=float,default=0,help='fraction of one lens pitch (wraps at 1)')
    p.add_argument('--reverse',action='store_true',help='reverse physical stripe order')
    p.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    args = p.parse_args()
    if not (1 <= args.lpi <= 500 and math.isfinite(args.phase)):
        p.error('Specify 1..500 LPI and a finite phase.')
    args.out.mkdir(parents=True,exist_ok=True)
    sheet(args.out/'ridge-orchard-a4.pdf',args.lpi,args.phase%1,args.reverse)
    preview(args.out/'parallax.gif')
