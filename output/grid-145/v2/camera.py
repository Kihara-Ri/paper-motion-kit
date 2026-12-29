from pathlib import Path
import sys
import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[2]/'a6-paper-comedy/darkroom/instant-shutter'))
from instant_shutter import six_leaf_lens
from framing import capture
from optics import decode
from darkroom import instant,box,bird,INK
pitch=float(sys.argv[1]) if len(sys.argv)>1 else 1.768
stem=out/f'camera-{pitch:g}'
def pose(c,i,n):
    if i==0 or i==n-1:
        instant(c,0 if i==0 else 2)
        if i:
            c.saveState()
            c.translate(46,56)
            c.rotate(-7)
            for edge in (-20,18):box(c,edge,5,2,31,INK)
            c.restoreState()
    else:
        instant(c,0)
        if i==1:
            # Keep the burst, replace the old cropped photo with a full edge.
            c.saveState()
            region=c.beginPath()
            region.rect(15,60,20,23)
            c.clipPath(region,stroke=0)
            capture(c,1)
            c.restoreState()
        else:
            c.saveState()
            region=c.beginPath()
            region.rect(82,14,60,65)
            c.clipPath(region,stroke=0)
            instant(c,2)
            c.restoreState()
        c.saveState()
        clip=c.beginPath()
        clip.rect(21,58,56,40)
        c.clipPath(clip,stroke=0)
        c.translate(46,36 if i==1 else 47)
        c.rotate(-7)
        box(c,-20,-1,40,38,INK,1.4)
        box(c,-18,0,36,36,'#FFFBED',1)
        box(c,-16,6,32,27,'#8FDBCC')
        if i==2:bird(c,0,19,.77)
        c.restoreState()
    c.saveState()
    c.translate(52,40)
    c.scale(14/18,14/18)
    six_leaf_lens(c,i*3/n)
    c.restoreState()
pdf=Path(str(stem)+'.pdf')
c=Canvas(str(pdf),pagesize=A4,invariant=1)
c.setTitle('The bird in the print / 145 x 105 mm')
c.scale(mm,mm)
c.setFont('Helvetica-Bold',6)
c.drawString(32.5,278,'The bird in the print')
c.setFont('Helvetica',3.2)
c.drawRightString(177.5,278,f'TEST   /   {pitch:g} mm   /   145 x 105 mm')
c.setLineWidth(.15)
for n,y in [(3,153),(4,26)]:
    c.drawString(32.5,y+110,f'{n} FRAMES     /     {pitch/n:.3f} mm per step')
    c.saveState()
    c.translate(32.5,y)
    for x,d in [(0,-1),(145,1)]:
        for h,e in [(0,-1),(105,1)]:
            c.line(x+d,h,x+4*d,h)
            c.line(x,h+e,x,h+4*e)
    for i in range(n):
        c.saveState()
        clip=c.beginPath()
        for k in range(-43,44):
            clip.rect(72.5+(k+(i-.5)/n)*pitch,0,pitch/n,105)
        c.clipPath(clip,stroke=0)
        c.translate(72.5,52.5)
        c.scale(145/148,145/148)
        c.translate(-74,-55.5)
        pose(c,i,n)
        c.restoreState()
    c.restoreState()
c.line(32.5,15,132.5,15)
for x in [32.5,132.5]:c.line(x,13,x,17)
c.drawString(136,14,'100 mm   /   A4 at 100%')
c.save()
doc=pymupdf.open(pdf)
for n,y in [(3,153),(4,26)]:
    r=pymupdf.Rect(32.5,297-y-105,177.5,297-y)*mm
    pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(12,12),clip=r)
    a=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
    x=(np.arange(pix.width)+pix.x+.5)/(12*mm)-105
    frames=[]
    for j in range(n*6):
        frames.append(decode(a,x,pitch,j*pitch/(6*n),(580,420)))
    frames[0].save(str(stem)+f'-{n}.gif',save_all=True,append_images=frames[1:],duration=90,loop=0)
    proof=Image.new('RGB',(290*n,420))
    for j in range(n*2):proof.paste(frames[j*3].resize((290,210)),(290*(j//2),210*(j%2)))
    proof.save(out/f'bird{n}.png')
