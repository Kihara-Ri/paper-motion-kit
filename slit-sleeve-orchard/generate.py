"""Two-pose parallax insert for the existing vertical-slit sleeve."""
import argparse
import json
import math
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
PROFILE = json.loads((ROOT / 'profiles/existing-red-sleeve.json').read_text())
W, H = PROFILE['insert_width_mm'], PROFILE['insert_height_mm']
X, Y, WW, WH = PROFILE['window_mm']
ORIGIN = PROFILE['existing_sleeve']['grid_origin_mm']
LEFT, BOTTOM = 15.5, 99


def rect(c, x, y, w, h, shade):
    c.setFillGray(shade)
    c.rect(x, y, w, h, stroke=0, fill=1)


def art(c, eye):
    # Project front-facing layers with parallel axes; the tree at z=100 anchors the view.
    def dx(z):
        return 80 * eye * (1/100 - 1/z)

    rect(c, -10, 0, W+20, H, .97)
    for z, gray, base, heights in [
        (280,.75,53,[1,6,12,16,11,6,3,7,14,21,17,11,8,3]),
        (168,.52,43,[7,11,6,3,5,9,12,7,4,8,11,14,9,5]),
    ]:
        for i,h in enumerate(heights):
            rect(c, -16+16*i+dx(z), 0, 16, base+h, gray)
    rect(c,-10,0,200,32,.66)
    for x,y,s in [(34,30,.73),(78,30,1),(125,30,.82)]:
        rect(c,x,y,7*s,23*s,.22)
        rect(c,x-10*s,y+18*s,27*s,12*s,.18)
        rect(c,x-5*s,y+30*s,18*s,7*s,.30)
        rect(c,x+11*s,y+18*s,6*s,12*s,.35)
    for x,y,w in [(-13,31,50),(49,22,33),(101,26,39),(152,33,43)]:
        x += dx(52)
        rect(c,x,0,w,y,.16)
        rect(c,x,y-5,w,5,.40)
        rect(c,x+4,y,3,4,.23)
        rect(c,x+7,y,4,2,.23)
        rect(c,x+11,y-11,6,2,.38)


def make(directory, pitch, phase):
    directory.mkdir(parents=True,exist_ok=True)
    pdf = directory/'orchard-insert.pdf'
    c = Canvas(str(pdf),pagesize=(210*mm,297*mm),invariant=1)
    c.setTitle('Ridge Orchard / slit sleeve insert')
    c.scale(mm,mm)
    def label(x,y,msg,size):
        c.setFillGray(.12)
        c.setFont('Helvetica',size/mm)
        c.drawString(x,y,msg)
    label(LEFT,261,'Ridge Orchard',26)
    label(LEFT,250,'SLIT SLEEVE    /    TWO-VIEW PULL CARD',11)
    label(LEFT,232,f'179 x 97 mm insert    /    {pitch:g} mm pitch    /    {phase:g} mm phase',10)
    label(LEFT,223,'Print A4 at 100%. Cut at the corner marks. Seat against the left fold.',10)
    c.saveState()
    c.translate(LEFT,BOTTOM)
    for i,eye in enumerate((-6,6)):
        c.saveState()
        mask=c.beginPath()
        for k in range(-2,math.ceil((W+ORIGIN)/pitch)+2):
            a=ORIGIN + phase + (k+i/2)*pitch
            left,right=max(0,a),min(W,a+pitch/2)
            if right>left:
                mask.rect(left,0,right-left,H)
        c.clipPath(mask,stroke=0)
        # Offset the second drawing to cancel the physical rightward half-pitch pull.
        c.translate(-i*pitch/2,0)
        art(c,eye)
        c.restoreState()
    c.setLineWidth(.15)
    for x,sx in [(0,-1),(W,1)]:
        for y,sy in [(0,-1),(H,1)]:
            c.line(x+sx,y,x+4*sx,y)
            c.line(x,y+sy,x,y+4*sy)
    c.restoreState()
    label(LEFT,78,f'Seat for view A; pull right {pitch/2:g} mm for view B. Rock between these positions.',10)
    label(LEFT,68,'Watch the grass edges and mountain steps move in opposite directions around the trees.',10)
    c.line(LEFT,47,LEFT+100,47)
    for x in (LEFT,LEFT+100):
        c.line(x,45,x,49)
    label(LEFT,38,'100 mm  /  measure between ticks',9)
    c.showPage()
    c.save()
    return pdf


def preview(pdf,pitch,slit):
    # Move the printed PDF crop behind stationary slots at every sampled pull position.
    scale=10
    with pymupdf.open(pdf) as doc:
        bounds=pymupdf.Rect(LEFT*mm,(297-BOTTOM-H)*mm,(LEFT+W)*mm,(297-BOTTOM)*mm)
        pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(scale/mm,scale/mm),clip=bounds)
        insert=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    size=(180*scale,100*scale)
    mask=Image.new('1',size)
    draw=ImageDraw.Draw(mask)
    top=Y+(100-H)/2
    for x in range(size[0]):
        pos=(x+.5)/scale
        if X<=pos<X+WW and (pos-ORIGIN)%pitch<slit:
            draw.line((x,round(top*scale),x,round((top+WH)*scale)-1),fill=1)
    frames=[]
    for i in range(13):
        back=Image.new('RGB',size,'white')
        back.paste(insert,(round(scale*pitch/2*i/12),round((100-H)*scale/2)))
        frame=Image.composite(back,Image.new('RGB',size,'#e90304'),mask)
        frames.append(frame.resize((900,500),Image.Resampling.LANCZOS))
    frames[0].save(pdf.with_name('pull-preview.gif'),save_all=True,append_images=frames[1:]+frames[-2:0:-1],
                   duration=[650]+[75]*11+[650]+[75]*11,loop=0)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pitch',type=float,default=PROFILE['slit_width_mm']*PROFILE['frame_count'])
    p.add_argument('--slit',type=float,default=PROFILE['slit_width_mm'],help='physical opening in mm (preview)')
    p.add_argument('--phase',type=float,default=0,help='horizontal registration adjustment in mm')
    p.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    a=p.parse_args()
    if not (0.1<=a.slit<a.pitch<=WW and math.isfinite(a.phase)):
        p.error('Specify finite phase and 0.1 <= slit < pitch <= window width (mm).')
    preview(make(a.out,a.pitch,a.phase%a.pitch),a.pitch,a.slit)
