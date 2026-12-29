"""Original blue whale kinegrams, inspired by michaelbach.de/ot/mot-scanimation/."""
from pathlib import Path
import sys
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from PIL import Image
import pymupdf as fitz
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from check import P,check_page,reference,mask,np
ink='#0044CF'
white='#FFFFFF'
def oval(x,y,rx,ry,color=ink):
    c.setFillColor(HexColor(color))
    c.ellipse(x-rx,y-ry,x+rx,y+ry,fill=1,stroke=0)
def whale(i):
    # Local origin is the centre of the feeding lane.
    c.setFillColor(HexColor(ink))
    p=c.beginPath()
    p.moveTo(15,-3)
    p.curveTo(25,-3,21,19,40,19)
    p.curveTo(51,19,57,14,57,8)
    p.lineTo(57,[5,9,0][i])
    p.lineTo(36,0)
    p.lineTo(57,[-5,-10,0][i])
    p.curveTo(57,-17,43,-20,31,-16)
    p.curveTo(21,-13,18,-8,15,-7)
    p.curveTo(8,-10,4,-6,3,0)
    p.curveTo(9,1,12,0,15,-4)
    p.curveTo(13,3,12,7,18,10)
    p.curveTo(19,3,18,-1,15,-3)
    p.close()
    c.drawPath(p,stroke=0,fill=1)
    oval(39,9,3.1,[3.1,3.1,1.1][i],white)
    oval(30,-8,5,1.8,white)
    if i==2:
        oval(39,25,2.1,3.6)
        oval(31,23,2.3,2.3)
        oval(47,23,2.3,2.3)
    # Four pitches per step. The leading ball at closure is hidden in the jaw.
    for k in range(5):
        x=62.5+(3*k-i)*4*P
        if x>55 and x<149:oval(x,0,4.6,4.6)
def scene(i,twin):
    p=c.beginPath()
    p.rect(3,3,139,99)
    c.clipPath(p,stroke=0)
    for y,d in ([(72,1),(24,-1)] if twin else [(52.5,1)]):
        c.saveState()
        c.translate(0 if d==1 else 145,y)
        c.scale(d,1)
        whale(i)
        c.restoreState()
pdf=root/'blue-A4.pdf'
c=Canvas(str(pdf),pagesize=A4,invariant=1)
c.scale(mm,mm)
c.setTitle('Blue whales / three-phase kinegrams')
c.setFont('Helvetica-Bold',6)
c.drawString(32.5,277,'Blue whales')
c.setFont('Helvetica',3.3)
c.drawRightString(177.5,277,'145 x 105 mm   /   1.768 mm   /   3 FRAMES')
c.setLineWidth(.15)
for j,y in enumerate([153,26]):
    c.drawString(32.5,y+110,['01    Half-cover experiment','02    Opposite currents'][j])
    c.drawRightString(177.5,y+110,'SLIDE FILM TO THE RIGHT')
    c.saveState()
    c.translate(32.5,y)
    for x,d in [(0,-1),(145,1)]:
        for h,e in [(0,-1),(105,1)]:
            c.line(x+d,h,x+4*d,h)
            c.line(x,h+e,x,h+4*e)
    for i in range(3):
        c.saveState()
        clip=c.beginPath()
        for k in range(-51,52):
            clip.rect(72.5+(k+(i-.5)/3)*P,0,P/3,105)
        c.clipPath(clip,stroke=0)
        scene(i,j)
        c.restoreState()
    c.restoreState()
c.line(32.5,15,132.5,15)
for x in [32.5,132.5]:c.line(x,13,x,17)
c.drawString(136,14,'100 mm    /    A4 at 100%')
c.showPage()
c.save()
doc=fitz.open(pdf)
frames=[]
for i in range(3):
    frame=Image.new('RGB',(580,840),'white')
    for j in range(2):
        a=reference(doc[0],j,j*3+i,150)
        frame.paste(Image.fromarray(a).resize((580,420),Image.Resampling.LANCZOS),(0,420*j))
    frames.append(frame)
frames[0].save(root/'preview.gif',save_all=True,append_images=frames[1:],duration=380,loop=0)
sheet=Image.new('RGB',(1740,840))
for i,f in enumerate(frames):sheet.paste(f,(580*i,0))
sheet.resize((1044,504)).save(root/'poses.png')
for dpi in (300,600):
    for j,(errors,seq) in enumerate(check_page(doc[0],[3,3],dpi,dpi==600)):
        print(j,dpi,errors)
        assert max(errors)<.1
        if seq:
            def save(name,imgs):
                imgs[0].save(root/(name+'.gif'),save_all=True,append_images=imgs[1:],duration=[280,60,60,60]*3,loop=0)
            save(['single','twin'][j],seq[:24:2])
            if j==0:
                from check import render
                unmasked=Image.fromarray(render(doc[0],0,600)[0]).resize((580,420),Image.Resampling.BOX)
                for f in seq:f.paste(unmasked.crop((0,210,580,420)),(0,210))
                save('half',seq[:24:2])
out=fitz.open()
for i in range(2):
    y=[39,166][i%2]
    pg=out.new_page(width=178*mm,height=127*mm)
    pg.show_pdf_page(fitz.Rect(12.5,7,165.5,120)*mm,doc,i//2,clip=fitz.Rect(28.5,y-4,181.5,y+109)*mm)
    pg.draw_line((39*mm,6*mm),(139*mm,6*mm),width=.4)
    for x in [39,139]:pg.draw_line((x*mm,5*mm),(x*mm,7*mm),width=.4)
    pg.insert_text((142*mm,7*mm),f'100 mm   /   0{i+1}',fontsize=7)
path=root/'blue-2L.pdf'
out.save(path,garbage=4,deflate=True)
d=fitz.open(path)
for i,p in enumerate(d):
    assert np.allclose(np.array(p.rect)[2:]/mm,[178,127],atol=.001)
    y=[39,166][i%2]
    for dpi in (300,600):
        m=fitz.Matrix(dpi/72,dpi/72)
        target=fitz.Rect(16.5,11,161.5,116)*mm
        r=fitz.Rect(32.5,y,177.5,y+105)*mm
        a=doc[i//2].get_pixmap(matrix=m,clip=r)
        b=p.get_pixmap(matrix=m*fitz.Matrix(1,0,0,1,16*dpi/25.4,(y-11)*dpi/25.4),clip=target)
        assert (a.x,a.y,a.width,a.height)==(b.x,b.y,b.width,b.height)
        x=(np.arange(a.width)+a.x+.5)*25.4/dpi-105
        diff=abs(np.frombuffer(a.samples,np.uint8).astype('int16')-np.frombuffer(b.samples,np.uint8)).reshape(a.height,a.width,3)
        errors=[np.average(diff.mean(axis=(0,2)),weights=mask(x,P*j/24)) for j in range(25)]
        print(i+1,dpi,round(max(errors),5))
        assert max(errors)<0.1
