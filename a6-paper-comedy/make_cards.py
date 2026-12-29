"""Generate A6 three-pose comedy cards and simulate a sliding opaque-bar overlay."""
import argparse
import io
import math
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'a6-scanimation'))
from generate import masks, rect, polygon, text, LEFT, ROWS, WIDTH, HEIGHT, DEFAULT_PITCHES


def oval(c, x, y, rx, ry, gray=0):
    c.setFillGray(gray)
    c.ellipse(x-rx, y-ry, x+rx, y+ry, fill=1, stroke=0)


def stroke(c, pts, thickness):
    c.setLineWidth(thickness)
    c.setLineCap(1)
    p = c.beginPath()
    p.moveTo(*pts[0])
    for seg in pts[1:]:
        p.curveTo(*seg)
    c.drawPath(p, stroke=1, fill=0)


def cactus(c, frame):
    # A fixed clay pot holds the bottom of the plant while its upper body tips.
    c.saveState()
    c.translate(74, 37)
    c.rotate((0, 21, -43)[frame])
    rx, ry = ((20,23), (28,27), (15,23))[frame]
    oval(c, 0, ry*.75, rx, ry)
    if frame < 2:
        for degrees in range(-22, 204, 25):
            a = math.radians(degrees)
            x, y = rx*math.cos(a), ry*(.75+math.sin(a))
            dx, dy = math.cos(a), math.sin(a)
            length = 6 if frame == 0 else 9
            polygon(c, [(x-2.5*dy-dx,y+2.5*dx-dy),(x+length*dx,y+length*dy),
                        (x+2.5*dy-dx,y-2.5*dx-dy)], 0)
    for ex in (-6.5,6.5):
        if frame == 1:
            polygon(c,[(ex-3,24),(ex+3,22),(ex+3,20),(ex-3,21)],1)
        else:
            oval(c,ex,ry*.84+3,2.6,3.5,1)
    oval(c,0,ry*.65-3,3 if frame!=2 else 5,2 if frame==0 else 5,1)
    c.restoreState()
    if frame == 2:
        for x,y,deg in [(97,75,62),(109,68,38),(118,58,19),(124,46,1),(117,31,-18),(129,73,32)]:
            c.saveState()
            c.translate(x,y)
            c.rotate(deg)
            polygon(c,[(0,-1.8),(10,0),(0,1.8)],0)
            c.restoreState()
    polygon(c, [(58,39),(90,39),(85,17),(63,17)],0)
    rect(c,55,37,38,6,0)
    rect(c,60,36,28,1.8,1)
    rect(c,58,14,32,2,0)


def cat(c, frame):
    floor=18
    if frame == 0:
        oval(c,74,40,25,22)
        head=(66,49)
        stroke(c,[(86,26),(109,25,109,55,91,59)],6)
    elif frame == 1:
        # Negative space below a tall arched back stays open between the paws.
        p=c.beginPath()
        p.moveTo(41,floor)
        p.curveTo(42,42,46,83,70,86)
        p.curveTo(91,90,102,66,108,18)
        p.lineTo(97,18)
        p.curveTo(88,65,65,76,52,18)
        p.close()
        c.setFillGray(0)
        c.drawPath(p,stroke=0,fill=1)
        head=(47,42)
        stroke(c,[(98,51),(121,66,102,86,116,92)],5)
    else:
        oval(c,75,27,46,8)
        head=(28,31)
        stroke(c,[(111,27),(126,25,127,47,136,44)],5)
    hx,hy=head
    oval(c,hx,hy,12,11)
    for side in (-1,1):
        polygon(c,[(hx+side*12,hy+2),(hx+side*10,hy+18),(hx+side*1.5,hy+9)],0)
    for ex in (-4.4,4.4):
        oval(c,hx+ex,hy+2,2.2,3 if frame==1 else 2,1)
    polygon(c,[(hx-2,hy-2),(hx+2,hy-2),(hx,hy-4.4)],1)
    feet=[(64,20),(82,20)] if frame==0 else ([(45,19),(102,19)] if frame==1 else [(18,19),(112,19)])
    for x,y in feet:
        oval(c,x,y,7,2.8)
    rect(c,9,14,130,1.2,0)


CARDS=(('Gesundheit!',cactus),('The Elastic Cat',cat))


def crop_marks(c):
    c.setLineWidth(.15)
    for x,sx in [(0,-1),(WIDTH,1)]:
        for y,sy in [(0,-1),(HEIGHT,1)]:
            c.line(x+sx,y,x+4*sx,y)
            c.line(x,y+sy,x,y+4*sy)


def draw_pdf(pdf,pitches,phase,cards=CARDS,title="Paper Comedy"):
    c=Canvas(str(pdf),pagesize=(210*mm,297*mm),invariant=1)
    c.setTitle(title+' / Three-frame overlay cards')
    for letter,pitch in zip('AB',pitches):
        c.scale(mm,mm)
        text(c,LEFT,282,title,23,'Times-Bold')
        text(c,LEFT,274,f'{letter}   /   PERIOD {pitch:g} mm   /   SLIDE {pitch/3:.3f} mm PER FRAME',9,'Courier-Bold')
        for base,(card_title,scene) in zip(ROWS,cards):
            text(c,LEFT,base+HEIGHT+3.5,card_title,12,'Times-Italic')
            c.saveState()
            c.translate(LEFT,base)
            for frame in range(3):
                c.saveState()
                mask=c.beginPath()
                for a,b in masks(pitch,phase%pitch,frame):
                    mask.rect(a,0,b-a,HEIGHT)
                c.clipPath(mask,stroke=0)
                scene(c,frame)
                rect(c,WIDTH*frame/3,6.5,WIDTH/3,3,0)
                c.restoreState()
            for i in range(3):
                text(c,(i+.5)*WIDTH/3-1,2.1,str(i+1),8)
            crop_marks(c)
            c.restoreState()
        c.setLineWidth(.18)
        c.line(LEFT,14,LEFT+100,14)
        for i in range(101):
            c.line(LEFT+i,14,LEFT+i,14+(3 if i%10==0 else 1))
        text(c,LEFT+104,13,'100 mm',8)
        text(c,LEFT,24,'A4 at 100%. Cut at the corner marks. Hold the card still and slide the striped overlay to the right.',8)
        c.showPage()
    c.save()


def pictures(page,base,scale,color=False):
    box=pymupdf.Rect(LEFT*mm,(297-base-HEIGHT)*mm,(LEFT+WIDTH)*mm,(297-base)*mm)
    pix=page.get_pixmap(matrix=pymupdf.Matrix(scale/mm,scale/mm),clip=box,colorspace=pymupdf.csRGB if color else pymupdf.csGRAY)
    x=(pix.x+np.arange(pix.width)+.5)/scale-LEFT
    y=297-base-(pix.y+np.arange(pix.height)+.5)/scale
    shape=(pix.height,pix.width,3) if color else (pix.height,pix.width)
    return np.frombuffer(pix.samples,np.uint8).reshape(shape),x,y


def render_and_check(pdf,pitches,phase,slit,out,cards=CARDS,color=False,steady=False):
    scale=10
    buf=io.BytesIO()
    c=Canvas(buf,pagesize=(210*mm,297*mm),invariant=1)
    for frame in range(3):
        c.scale(mm,mm)
        for base,(_,scene) in zip(ROWS,cards):
            c.saveState()
            c.translate(LEFT,base)
            scene(c,frame)
            c.restoreState()
        c.showPage()
    c.save()
    with pymupdf.open(pdf) as doc,pymupdf.open(stream=buf.getvalue(),filetype='pdf') as references:
        assert len(doc)==2
        for index,(page,pitch) in enumerate(zip(doc,pitches)):
            assert abs(page.rect.width/mm-210)<.001 and abs(page.rect.height/mm-297)<.001
            strokes=[d['items'][0] for d in page.get_drawings() if d['type']=='s']
            def line(x,y,u,v):
                return any(it[0]=='l' and np.allclose([*it[1],*it[2]],np.array([x,297-y,u,297-v])*mm,atol=.001) for it in strokes)
            assert line(LEFT,14,LEFT+100,14)
            poses=[[] for _ in cards]
            plates=[]
            for j,base in enumerate(ROWS):
                for x_edge,sx in [(LEFT,-1),(LEFT+WIDTH,1)]:
                    for y_edge,sy in [(base,-1),(base+HEIGHT,1)]:
                        assert line(x_edge+sx,y_edge,x_edge+4*sx,y_edge)
                        assert line(x_edge,y_edge+sy,x_edge,y_edge+4*sy)
                plate,x,y=pictures(page,base,scale,color)
                plates.append(plate)
                for frame,ref in enumerate(references):
                    ideal,_,_=pictures(ref,base,scale,color)
                    pos=(x-phase-frame*pitch/3)%pitch
                    cols=(pos>.16)&(pos<pitch/3-.16)&(x>1)&(x<147)
                    rows=(y>12)&(y<98)
                    assert cols.any()
                    difference=abs(plate[np.ix_(rows,cols)].astype(int)-ideal[np.ix_(rows,cols)])
                    assert np.mean(difference<10)>.999
                    marker=plate[np.argmin(abs(y-8)),cols]
                    if color:
                        marker=marker[:,0]
                    xx=x[cols]
                    away_from_edges=(abs(xx-WIDTH/3)>.3)&(abs(xx-2*WIDTH/3)>.3)
                    expected=np.floor(xx[away_from_edges]/(WIDTH/3))==frame
                    assert np.array_equal(marker[away_from_edges]<128,expected)
                    poses[j].append(Image.fromarray(ideal).resize((444,315),Image.Resampling.LANCZOS))
            animation=[]
            steps=30 if steady else 18
            for n in range(steps):
                travel=pitch*n/steps
                opened=(x-phase-travel)%pitch < (pitch/3 if slit is None else slit)
                if not steady:
                    opened |= x<travel
                canvas=Image.new('RGB' if color else 'L',(444,630),'white')
                for j,plate in enumerate(plates):
                    shown=np.where(opened[:,None] if color else opened,plate,8).astype(np.uint8)
                    canvas.paste(Image.fromarray(shown).resize((444,315),Image.Resampling.LANCZOS),(0,315*j))
                animation.append(canvas)
            timing=30 if steady else [390 if n%6==0 else 60 for n in range(steps)]
            animation[0].save(out/f'overlay-{"ab"[index]}.gif',save_all=True,append_images=animation[1:],
                              duration=timing,loop=0)
            if index==0:
                clean=[]
                for n in range(3):
                    canvas=Image.new('RGB' if color else 'L',(444,630),'white')
                    for j in range(2):
                        canvas.paste(poses[j][n],(0,j*315))
                    clean.append(canvas)
                clean[0].save(out/'poses.gif',save_all=True,append_images=clean[1:],duration=300 if steady else 450,loop=0)
    print('Verified two A4 pages, four A6 cuts, both rulers, and all twelve PDF-decoded poses and frame markers.')


def run(cards=CARDS,title='Paper Comedy',stem='paper-comedy',directory=Path(__file__).resolve().parent,color=False,steady=False):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pitch',nargs=2,type=float,default=DEFAULT_PITCHES)
    p.add_argument('--phase',type=float,default=0)
    p.add_argument('--slit',type=float,help='measured opening in mm, used by preview')
    p.add_argument('--out',type=Path,default=directory)
    a=p.parse_args()
    if not all(1.5<=v<=20 for v in a.pitch) or not math.isfinite(a.phase):
        p.error('Expected finite phase and 1.5..20 mm pitch.')
    if a.slit is not None and not 0<a.slit<min(a.pitch):
        p.error('Clear width must be smaller than both periods.')
    a.out.mkdir(parents=True,exist_ok=True)
    pdf=a.out/(stem+'.pdf')
    draw_pdf(pdf,a.pitch,a.phase,cards,title)
    render_and_check(pdf,a.pitch,a.phase,a.slit,a.out,cards,color,steady)


if __name__=='__main__':
    run()
