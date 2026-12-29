"""A three-pose magic instant photograph for a sliding A6 stripe overlay."""
import argparse
import io
import math
from pathlib import Path
import sys

import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from darkroom import bird, box, ellipse, shape, INK, CREAM, GOLD, CORAL, MINT
from make_cards import masks, rect, text, pictures, crop_marks, DEFAULT_PITCHES, ROWS, LEFT, WIDTH, HEIGHT


def capture(c, frame):
    box(c,4,13,140,85,'#C2EBDC',4)
    ellipse(c,124,83,7.5,7.5,'#F8D489')
    # The fork is visible at both ends of the action, even under the coarse screen.
    shape(c,[(78,58),(96,60),(142,48),(142,43),(97,55),(78,54)],'#375957')
    shape(c,[(116,54),(125,66),(128,67),(121,52)],'#375957')
    if frame:
        cx=(76,64)[frame-1]
        bottom=(34,48)[frame-1]
        c.saveState()
        c.translate(cx,bottom)
        c.rotate((0,5)[frame-1])
        box(c,-22,0,44,42,INK,1.3)
        box(c,-21,1,42,40,'#FFFAE8',1)
        box(c,-18,7,36,31,'#82CFC1')
        if frame==2:
            shape(c,[(-17,11),(17,14),(17,12),(-17,9)],'#375957')
            bird(c,0,20,.81)
        c.restoreState()
    if frame<2:
        bird(c,(90,83)[frame],(66,67)[frame],(1.03,.92)[frame])
    # Camera occludes the lower edge of the emerging print.
    box(c,20,19,78,33,INK,4)
    box(c,22,31,74,18,CREAM,2)
    box(c,22,21,74,10,'#295970',2)
    for i,col in enumerate((CORAL,GOLD,MINT)):
        box(c,27+3.3*i,22,3.3,11,col)
    box(c,24,50,15,7,INK,1.5)
    box(c,26,52,11,3.5,'#FFF8DB',1)
    for radius,col in [(13.6,INK),(10.6,'#6DC8CA'),(7.6,'#19354B')]:
        ellipse(c,63,35,radius,radius,col)
    ellipse(c,60,38,2.6,2.6,CREAM)
    box(c,84,41,8,4,INK,1)
    if frame==1:
        shape(c,[(32,61),(26,69),(31,67),(33,77),(36,67),(43,69),(38,61)],GOLD)


def make(out,pitches,phase,scene=capture):
    file=out/'the-bird-in-the-print.pdf'
    pdf=Canvas(str(file),pagesize=(210*mm,297*mm),invariant=1)
    pdf.setTitle('The Bird in the Print')
    pdf.scale(mm,mm)
    text(pdf,LEFT,282,'The Bird in the Print',24,'Times-Bold')
    text(pdf,LEFT,274,'THREE EXPOSURES   /   SLIDE TO CAPTURE, REVERSE TO RELEASE',8,'Courier')
    for name,pitch,base in zip('AB',pitches,ROWS):
        text(pdf,LEFT,base+HEIGHT+4,f'{name}     PERIOD {pitch:g} mm     /     FRAME STEP {pitch/3:.3f} mm',9)
        pdf.saveState()
        pdf.translate(LEFT,base)
        for i in range(3):
            pdf.saveState()
            mask=pdf.beginPath()
            for a,b in masks(pitch,phase%pitch,i):
                mask.rect(a,0,b-a,HEIGHT)
            pdf.clipPath(mask,stroke=0)
            scene(pdf,i)
            rect(pdf,WIDTH*i/3,6.5,WIDTH/3,3,0)
            pdf.restoreState()
            text(pdf,WIDTH*(i+.5)/3-1,2,str(i+1),8)
        crop_marks(pdf)
        pdf.restoreState()
    text(pdf,LEFT,23,'A4 at 100%. Cut the card that matches your overlay. Hold on 3 to see the empty branch.',8)
    pdf.setLineWidth(.18)
    pdf.line(LEFT,14,LEFT+100,14)
    for i in range(101):
        pdf.line(LEFT+i,14,LEFT+i,14+(3 if i%10==0 else 1))
    text(pdf,LEFT+104,13,'100 mm',8)
    pdf.save()
    return file


def preview(file,pitches,phase,scene=capture):
    buf=io.BytesIO()
    ref=Canvas(buf,pagesize=(210*mm,297*mm),invariant=1)
    for i in range(3):
        ref.scale(mm,mm)
        for base in ROWS:
            ref.saveState()
            ref.translate(LEFT,base)
            scene(ref,i)
            ref.restoreState()
        ref.showPage()
    ref.save()
    with pymupdf.open(file) as doc,pymupdf.open(stream=buf.getvalue(),filetype='pdf') as reference:
        p=doc[0]
        assert len(doc)==1 and np.allclose([p.rect.width/mm,p.rect.height/mm],[210,297],atol=.001)
        lines=[d['items'][0] for d in p.get_drawings() if d['type']=='s']
        def line(x,y,u,v):
            return any(it[0]=='l' and np.allclose([*it[1],*it[2]],np.array([x,297-y,u,297-v])*mm,atol=.001) for it in lines)
        assert line(LEFT,14,LEFT+100,14)
        for letter,base,pitch in zip('ab',ROWS,pitches):
            for x0,sx in [(LEFT,-1),(LEFT+WIDTH,1)]:
                for y0,sy in [(base,-1),(base+HEIGHT,1)]:
                    assert line(x0+sx,y0,x0+4*sx,y0) and line(x0,y0+sy,x0,y0+4*sy)
            art,x,y=pictures(p,base,12,True)
            poses=[]
            for i in range(3):
                ideal,_,_=pictures(reference[i],base,12,True)
                slot=(x-phase-i*pitch/3)%pitch
                valid=(slot>.14)&(slot<pitch/3-.14)&(x>1)&(x<147)
                active=np.ix_((y>12)&(y<99),valid)
                assert np.mean(np.abs(art[active].astype(int)-ideal[active])<10)>.999
                poses.append(Image.fromarray(ideal).resize((592,420),Image.Resampling.LANCZOS))
            if letter=='a':
                poses[0].save(file.with_name('capture.gif'),save_all=True,append_images=[poses[1],poses[2],poses[1]],duration=[620,240,900,240],loop=0)
            frames=[]
            for k in range(21):
                travel=k*pitch/30
                visible=((x-phase-travel)%pitch<pitch/3)|(x<travel)
                shown=np.where(visible[:,None],art,8).astype(np.uint8)
                frames.append(Image.fromarray(shown).resize((592,420),Image.Resampling.LANCZOS))
            sequence=frames+frames[-2:0:-1]
            sequence[0].save(file.with_name(f'overlay-{letter}.gif'),save_all=True,append_images=sequence[1:],
                             duration=[550]+[40]*19+[850]+[40]*19,loop=0)
    print('PASS: A4, A6 cuts, 100 mm scale and six decoded color exposures')


def run(scene=capture,directory=HERE):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pitch',nargs=2,type=float,default=DEFAULT_PITCHES)
    parser.add_argument('--phase',type=float,default=0)
    parser.add_argument('--out',type=Path,default=directory)
    args=parser.parse_args()
    if not all(1.5<=v<=20 for v in args.pitch) or not math.isfinite(args.phase):
        parser.error('Expected two pitches in 1.5..20 mm and finite phase.')
    args.out.mkdir(parents=True,exist_ok=True)
    preview(make(args.out,args.pitch,args.phase,scene),args.pitch,args.phase,scene)


if __name__=='__main__':
    run()
