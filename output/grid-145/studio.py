from pathlib import Path
import sys, math
import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]/'a6-paper-comedy/darkroom'))
from darkroom import box,ellipse,shape,fill
pitch=float(sys.argv[1]) if len(sys.argv)>1 else 1.75
assert 1.5<pitch<2.5
N='#101C38'; W='#FFF8DA'; Y='#FFCA36'; R='#FF503D'; B='#79EDDC'; P='#FF98AC'; G='#13506A'
def disk(x,y,r,col):ellipse(c,x,y,r,r,col)
def star(x,y,r,col=Y,k=4):
    shape(c,[(x+math.cos(i*math.pi/k)*r*(.38 if i%2 else 1),y+math.sin(i*math.pi/k)*r*(.38 if i%2 else 1)) for i in range(k*2)],col)
def caption(s,x,y,size,col):
    fill(c,col)
    c.setFont('Helvetica-Bold',size)
    c.drawCentredString(x,y,s)
def bg(col):box(c,3,3,139,99,col,5)
def finder(col,top=95):
    for x,d in [(10,1),(135,-1)]:
        for y,e in [(10,1),(top,-1)]:
            box(c,min(x,x+d*13),y-1.5,13,3,col)
            box(c,x-1.5,min(y,y+e*12),3,12,col)
def greeting(y,col):
    # One bitmap column per full slit period keeps stems visible at every phase.
    glyphs={'H':[127,8,8,127],'A':[126,9,9,126],'P':[127,9,9,6],
            'Y':[7,8,112,8,7],'B':[127,73,73,73,54],'I':[65,127,65],
            'R':[127,9,25,41,70],'T':[1,1,127,1,1],'D':[127,65,65,62],' ':[0,0]}
    bits=[b for ch in 'HAPPY BIRTHDAY' for b in glyphs[ch]+[0]][:-1]
    if pitch*len(bits)>132:
        caption('HAPPY BIRTHDAY',72.5,y,12,col)
        return
    for k,b in enumerate(bits):
        for row in range(7):
            if b&(1<<row):
                box(c,72.5+(k-len(bits)//2-.5)*pitch,y+1.42*(6-row),pitch,1.42,col)

def cake(i):
    bg(N);finder(B,72)
    greeting(84,W)
    box(c,31,17,83,5,B,2)
    box(c,39,22,67,23,R,4)
    box(c,39,29,67,4,P)
    box(c,39,38,67,8,W,3)
    for j,x in enumerate((49,61,73,85,97)):
        disk(x,39,5,W)
    for j,x in enumerate((54,72.5,91)):
        box(c,x-3,46,6,13,B,1)
        t=(i+j)%3
        u=x+(-4,0,4)[t]
        shape(c,[(x-5,64),(u,73+(t==1)*3),(x+5,64)],Y)
        disk(x,64,5,Y);disk(x,63,2.5,R)
    for j,(x,y) in enumerate([(24,49),(120,56),(32,65),(113,36)]):
        star(x,y,(3,8,5)[(i+j)%3],P if j%2 else Y)
def film(i):
    bg(Y)
    box(c,3,16,139,73,N)
    for x in range(8,140,11):
        for y in (20,80):box(c,x,y,8,5,W,1)
    for j in range(3):
        x=10+j*43
        t=(i+j)%3
        box(c,x,29,39,47,(B,P,G)[t])
        disk(x+19.5,(59,51,42)[t],10,(Y,R,W)[t])
        shape(c,[(x,29),(x,40),(x+13,53),(x+25,38),(x+33,46),(x+39,40),(x+39,29)],N)
        if t==2:star(x+28,65,6,W)
def aperture(i):
    bg(B)
    for x in (17,128):
        for y in (21,84):star(x,y,7,N)
    c.saveState()
    c.translate(72.5,52.5)
    for r,col in [(48,N),(44,W),(41,N),(36,G)]:disk(0,0,r,col)
    c.rotate(i*20)
    r=(23,15,8)[i]
    def pt(rad,deg):
        return (rad*math.cos(math.radians(deg)),rad*math.sin(math.radians(deg)))
    for j in range(6):
        shape(c,[pt(r,0),pt(r,60),pt(36,100),pt(36,40)],(N,'#27456B')[j%2])
        shape(c,[pt(r,0),pt(36,40),pt(36,46)],B)
        c.rotate(60)
    shape(c,[pt(r,60*k) for k in range(6)],(B,W,N)[i])
    c.rotate(-i*20)
    star(0,0,(12,10,7)[i],(W,R,Y)[i])
    c.restoreState()
def sunset(i):
    bg((B,'#FF9466','#49326D')[i])
    disk(98,(73,51,33)[i],20,(Y,W,R)[i])
    for x,y in [(22,82),(61,71),(121,78)]:
        if i==2:star(x,y,4,W)
        else:box(c,x-10,y,20,4,W,2)
    box(c,3,8,139,40,'#397F93')
    box(c,3,3,139,15,'#397F93',5)
    for k in range(4):
        w=32-6*k
        box(c,98-w/2,42-8*k,w,3,(Y,W,R)[i],1)
    for dx in (-18,0,18):
        shape(c,[(34,51),(40,51),(40+dx,11),(34+dx,11)],N)
    box(c,19,49,35,22,N,3);box(c,24,69,12,6,N,2)
    shape(c,[(53,55),(65,51),(65,70),(53,66)],N)
    disk(28,61,3,R)
def wink(i):
    bg(P)
    greeting(84,N)
    box(c,21,14,103,56,N,7)
    box(c,22,29,101,29,R,3)
    box(c,33,68,21,7,N,2)
    box(c,89,63,25,14,N,3);box(c,93,67,17,6,W,1)
    for r,col in [(32,N),(28,B),(24,N),(20,W)]:disk(72.5,42,r,col)
    disk(72.5,42,12,N);disk(77,47,4,W)
    if i<2:
        c.saveState()
        p=c.beginPath();p.circle(72.5,42,21);c.clipPath(p,stroke=0)
        box(c,51,42 if i else 20,44,44,Y)
        if i==0:
            shape(c,[(56,44),(72,38),(89,44),(89,39),(72,33),(56,39)],N)
        else:box(c,51,40,43,4,N)
        c.restoreState()
    if i==2:
        star(105,65,17,Y,7);disk(105,65,6,W)
        star(21,60,10,W);star(126,28,10,Y)
def balloon(i):
    bg(W);finder(N)
    for j,(x,y) in enumerate([(24,56),(120,69),(107,22),(35,26)]):
        star(x,y,(4,7,5)[(j+i)%3],(G,R,B,Y)[j])
    x,y=[(110,39),(72,55),(44,105)][i]
    c.saveState()
    clip=c.beginPath();clip.roundRect(3,3,139,99,5);c.clipPath(clip,stroke=0)
    if i==1:
        for dx in [-1,1]:
            for dy in [-1,1]:
                box(c,x+dx*29-2,y+dy*26-6,4,12,'#008571')
                box(c,x+dx*25-6,y+dy*31-2,12,4,'#008571')
    if i<2:
        shape(c,[(x-2,y-20),(x+2,y-20),(x-4,y-36),(x-7,y-36)],N)
    ellipse(c,x,y,20,23,R)
    shape(c,[(x,y-19),(x-5,y-27),(x+5,y-27)],R)
    ellipse(c,x-9,y+10,4,6,W)
    c.restoreState()
    if i==2:
        caption('HAPPY',73,56,19,N)
        caption('BIRTHDAY',73,34,18,N)
cards=[('Birthday in focus',cake),('Flash a smile',wink),('Catch a wish',balloon),('Iris',aperture),('Last light',sunset),('Daylight roll',film)]
pdf=out/f'studio-{pitch:g}.pdf'
c=Canvas(str(pdf),pagesize=A4,invariant=1)
c.setTitle('Light studies / 145 x 105 mm')
for page in range(len(cards)//2):
    c.scale(mm,mm)
    c.setFont('Helvetica-Bold',6)
    c.drawString(32.5,277,'Light studies')
    c.setFont('Helvetica',3.3)
    c.drawRightString(177.5,277,f'PROOF   /   {pitch:g} mm   /   145 x 105 mm   /   0{page+1}')
    c.setLineWidth(.15)
    for j,y in enumerate([153,26]):
        idx=page*2+j
        name,scene=cards[idx]
        c.drawString(32.5,y+110,f'0{idx+1}    {name}')
        c.drawRightString(177.5,y+110,'SLIDE FILM  >')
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
                clip.rect(72.5+(k+(i-.5)/3)*pitch,0,pitch/3,105)
            c.clipPath(clip,stroke=0)
            scene(i)
            c.restoreState()
        c.restoreState()
    c.line(32.5,15,132.5,15)
    for x in [32.5,132.5]:c.line(x,13,x,17)
    c.drawString(136,14,'100 mm    /    A4 at 100%')
    c.showPage()
c.save()
doc=pymupdf.open(pdf)
assert len(doc)*2==len(cards)
proof=Image.new('RGB',(870,210*len(cards)),'white')
slides=[Image.new('RGB',(870,315*(len(cards)//2)),'white') for _ in range(18)]
for idx in range(len(cards)):
    y=[153,26][idx%2]
    r=pymupdf.Rect(32.5,297-y-105,177.5,297-y)*mm
    pix=doc[idx//2].get_pixmap(matrix=pymupdf.Matrix(12,12),clip=r)
    a=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
    x=(np.arange(pix.width)+pix.x+.5)/(12*mm)-105
    for j,slide in enumerate(slides):
        visible=np.flatnonzero(abs((x-j*pitch/18+pitch/2)%pitch-pitch/2)<.185)
        cuts=np.flatnonzero(np.diff(visible)>1)+1
        cols=np.stack([a[:,s].mean(axis=1) for s in np.split(visible,cuts)],axis=1)
        im=Image.fromarray(cols.astype('uint8'))
        slide.paste(im.resize((435,315),Image.Resampling.BILINEAR),(idx%2*435,idx//2*315))
        if j%6==0:proof.paste(im.resize((290,210),Image.Resampling.BILINEAR),(290*(j//6),210*idx))
proof.save(out/f'poses-{pitch:g}.png')
slides[0].save(out/f'preview-{pitch:g}.gif',save_all=True,append_images=slides[1:],duration=110,loop=0)
