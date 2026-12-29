"""Three-phase railway postcards. Run with the repository Python environment."""
import sys, math
from pathlib import Path
import pymupdf as fitz
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from check import P,check_page,reference,mask,np
N='#101933'; W='#FFF6D9'; R='#FF5038'; Y='#FFD14F'; G='#99E63B'; A='#78DAD5'
def box(x,y,w,h,col,r=0):
    c.setFillColor(HexColor(col))
    c.roundRect(x,y,w,h,r,stroke=0,fill=1)
def oval(x,y,w,h,col):
    c.setFillColor(HexColor(col))
    c.ellipse(x-w,y-h,x+w,y+h,stroke=0,fill=1)
def dot(x,y,r,col):oval(x,y,r,r,col)
def poly(col,*pts):
    p=c.beginPath()
    p.moveTo(*pts[0])
    for pt in pts[1:]:p.lineTo(*pt)
    p.close()
    c.setFillColor(HexColor(col))
    c.drawPath(p,stroke=0,fill=1)
def line(x,y,u,v,w,col):
    c.setLineCap(1)
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(w)
    c.line(x,y,u,v)
def label(s,x,y,size,col):
    c.setFont('Helvetica-Bold',size)
    c.setFillColor(HexColor(col))
    c.drawCentredString(x,y,s)
def jp(s,x,y,h,ink,bg):
    f=ImageFont.truetype(next(Path('/System/Library/Fonts').glob('*角* W8.ttc')),240)
    l,t,r,b=f.getbbox(s)
    im=Image.new('RGB',(r-l,b-t),bg)
    ImageDraw.Draw(im).text((-l,-t),s,font=f,fill=ink)
    w=h*im.width/im.height
    c.drawInlineImage(im,x-w/2,y,w,h)
def sky(col):
    p=c.beginPath()
    p.roundRect(3,3,139,99,5)
    c.clipPath(p,stroke=0)
    box(0,0,145,105,col)
def tokyo(i):
    sky(A)
    dot(113,81,16,W)
    for j,h in enumerate([17,12,7,13,5,10,6,5,12,9,20]):
        box(13*j,58,12,h,'#439BA9')
    box(0,84,145,1.5,N)
    for x in (36,80):
        for a,b in ((x,68),(x+19,81)):line(a,b,x+7,75,2,N)
    box(0,0,145,25,N)
    for x in range(0,180,18):
        poly(Y,(x-6*i,6),(x+9-6*i,6),(x+3-6*i,14),(x-6-6*i-6,14))
    box(0,17,145,2,W)
    for x in (22,37,89,104):dot(x,23,7,N);dot(x,23,3,'#8EA5AF')
    box(-14,25,138,45,N,9)
    box(-15,28,136,39,W,7)
    box(93,32,29,34,N,6)
    box(98,45,19,16,'#30778B',3)
    poly(A,(100,47),(107,59),(112,59),(105,47))
    for x in (1,32,63):
        box(x,28,27,37,N,1)
        box(x+1,28,25,36,'#E2E8DB')
        for u in (x+3,x+15):box(u,44,9,17,N,2)
        box(x+13,28,1.2,36,N)
    box(0,33,121,9,G)
    box(0,62,91,2,G)
    box(99,35,16,4,W,2)
    for x in range(18,210,69):
        u=x-23*i
        box(u,17,5,88,N)
        poly(N,(u,82),(u+17,98),(u+21,98),(u,77))
        box(u,23,5,5,Y)
    box(14,73,44,13,N,2)
    jp('山手線',36,76,7,W,N)
def ryogoku(i):
    sky('#FFB747')
    dot(76,55,43,'#FF7044')
    box(0,16,145,52,'#954035')
    for x in (23,72,122):
        dot(x,47,18,W)
        box(x-18,15,36,32,W)
        dot(x,47,15,N)
        box(x-15,15,30,32,N)
        box(x-1,16,2,46,'#AA5940')
        box(x-16,45,32,2,'#AA5940')
    poly(N,(0,66),(24,82),(121,82),(145,66))
    box(0,66,145,3,N)
    box(44,74,57,25,W,2)
    jp('両 国 駅',72.5,86,10,N,W)
    box(44,81,57,3,Y)
    label('RYOGOKU',72.5,75,5,N)
    box(0,0,145,17,W)
    oval(71,14,60,8,'#CC6040')
    oval(71,14,55,6,N)
    skin='#FFD195'
    c.saveState()
    c.translate(70,33)
    c.rotate(9*i)
    # Bent supporting leg stays planted in world coordinates below.
    t=math.radians(9*i)
    def fixed(x,y):return (x*math.cos(t)+y*math.sin(t),y*math.cos(t)-x*math.sin(t))
    for col,w in [(N,15),(skin,10)]:
        knee=fixed(-20,-5);ankle=fixed(-16,-17)
        line(-6,0,*knee,w,col);line(*knee,*ankle,w-2,col)
        line(*ankle,*fixed(-24,-18),w-4,col)
        end=[(23,-17),(30,-5),(36,6)][i]
        line(8,0,22,2+i,w,col)
        line(22,2+i,*end,w-2,col)
        line(*end,end[0]+6,end[1]+2*i,w-4,col)
    for sign in (-1,1):
        for col,w in [(N,13),(skin,8)]:
            line(sign*11,16,sign*29,10+4*i,w,col)
    oval(0,10,22,18,N);oval(0,11,19,15,skin)
    dot(0,26,12,N);oval(0,24,9,8,skin)
    box(-6,36,12,4,N,2)
    for x in (-4,4):box(x-1.7,24,3.4,2,N)
    box(-20,-1,40,7,N,3);box(-17,1,34,3,R)
    poly(N,(-9,1),(9,1),(4,-10),(-4,-10))
    c.restoreState()
    if i==0:
        for x in (38,108):
            for d in (-1,1):line(x,17,x+d*7,23,3,W)
def north(i):
    sky('#67BFC9')
    dot(102,79,17,R)
    poly('#297190',(0,44),(0,70),(20,82),(46,62),(88,71),(115,59),(145,81),(145,40))
    poly('#FFFEF1',(0,47),(23,65),(33,63),(61,93),(71,80),(76,81),(104,57),(121,68),(145,51),(145,40),(0,40))
    poly('#81C9DB',(61,93),(55,73),(62,77),(47,55),(74,64),(71,59),(94,53),(76,78),(70,76))
    box(0,0,145,46,'#081629')
    for x,h in [(7,26),(16,20),(24,13),(123,10),(132,21),(141,29)]:
        poly('#081629',(x-8,45),(x,45+h),(x+8,45))
    for x in (32,67,102):box(x,46,4,6,N)
    box(0,51,145,2,N)
    for x in (36,61,86):
        box(x,53,24,9,R,2)
        box(x,59,24,2,W)
        for u in range(x+2,x+21,6):box(u,55,4,3,N)
    for y,offset,w,col in [(41,5,22,W),(36,18,14,A),(29,2,26,W),(21,23,17,A),(12,10,23,W)]:
        for k in range(-2,5):
            x=k*42+offset+14*i
            box(x,y,w,2.6,col,1.3)
    for y,w in [(40,18),(34,13),(27,10),(19,7),(11,4)]:
        box(102-w/2+[0,3,-3][i],y,w,3,R,1)
def beans(i):
    sky('#2C2356')
    for x,y in [(13,80),(84,75),(119,89),(111,26),(74,14),(18,18)]:
        poly(A,(x-5,y),(x-1,y+1),(x,y+6),(x+1,y+1),(x+5,y),(x+1,y-1),(x,y-6),(x-1,y-1))
    for y in (32,65):box(68,y,80,1.6,'#815699')
    # A fox with a white-tipped curled tail and a hinged lower jaw.
    oval(27,39,19,15,R)
    poly(W,(9,34),(7,56),(24,49),(17,44),(21,39))
    oval(41,39,17,22,R)
    oval(47,36,9,14,W)
    for x in (34,52):box(x-7,16,16,6,R,3)
    for x in (28,52):
        poly(R,(x-8,62),(x-6,90),(x+12,69))
        poly(N,(x-4,67),(x-3,81),(x+6,69))
    dot(42,57,22,R)
    low=[41,36,50][i]
    poly(N,(44,51),(68,52),(68,low),(49,low))
    poly(W,(40,52),(49,low-3),(70,low-3),(70,low+2),(50,low+2))
    poly(W,(40,52),(72,52),(72,58),(55,59))
    dot(71,57,4,N)
    if i==2:line(48,63,55,63,3,N)
    else:dot(52,64,3.6,N)
    oval(38,57,5,3,'#FF9973')
    for j in range(4):
        x=78+27*j-9*i
        if x>64:dot(x,46,5.2,Y);dot(x-1,48,1.4,W)
    if i==2:
        for j in range(3):
            t=.6+j*.5
            line(68+13*math.cos(t),61+13*math.sin(t),68+20*math.cos(t),61+20*math.sin(t),2.5,Y)
cards=[('Yamanote',tokyo),('Ryogoku',ryogoku),('Hokkaido',north),('Bean express',beans)]
pitch=P
counts=[3]*4
pdf=root/'journey-A4.pdf'
c=Canvas(str(pdf),pagesize=A4,invariant=1)
c.setTitle('Railway postcards / 145 x 105 mm')
for page in range(len(cards)//2):
    c.scale(mm,mm)
    c.setFont('Helvetica-Bold',6)
    c.drawString(32.5,277,'Railway postcards')
    c.setFont('Helvetica',3.3)
    c.drawRightString(177.5,277,f'PROOF   /   {pitch:g} mm   /   145 x 105 mm   /   0{page+1}')
    c.setLineWidth(.15)
    for j,y in enumerate([153,26]):
        idx=page*2+j
        name,scene=cards[idx]
        c.drawString(32.5,y+110,f'0{idx+1}    {name}')
        c.drawRightString(177.5,y+110,'3 FRAMES    /    '+'SLIDE  >')
        c.saveState()
        c.translate(32.5,y)
        for x,d in [(0,-1),(145,1)]:
            for h,e in [(0,-1),(105,1)]:
                c.line(x+d,h,x+4*d,h)
                c.line(x,h+e,x,h+4*e)
        for i in range(counts[idx]):
            c.saveState()
            clip=c.beginPath()
            for k in range(-51,52):
                clip.rect(72.5+(k+(i-.5)/counts[idx])*pitch,0,pitch/counts[idx],105)
            c.clipPath(clip,stroke=0)
            scene(i)
            c.restoreState()
        c.restoreState()
    c.line(32.5,15,132.5,15)
    for x in [32.5,132.5]:c.line(x,13,x,17)
    c.drawString(136,14,'100 mm    /    A4 at 100%')
    c.showPage()
c.save()
doc=fitz.open(pdf)
sheet=Image.new('RGB',(3*362,4*262),'white')
for i in range(4):
    for j in range(3):
        a=reference(doc[i//2],i%2,i%2*3+j,150)
        sheet.paste(Image.fromarray(a).resize((362,262),Image.Resampling.LANCZOS),(362*j,262*i))
sheet.save(root/'poses.png')
proof=Image.new('RGB',(1160,840))
for page in doc:
    for dpi in (300,600):
        for slot,(errors,frames) in enumerate(check_page(page,[3,3],dpi,dpi==600)):
            idx=2*page.number+slot
            print(idx+1,dpi,errors)
            assert max(errors)<.1
            if frames:
                proof.paste(frames[8],(slot*580,page.number*420))
                seq=frames[:24:2]
                seq[0].save(root/f'{idx+1}.gif',save_all=True,append_images=seq[1:],duration=[330,60,60,60]*3,loop=0)
proof.save(root/'screen.png')
out=fitz.open()
for i in range(4):
    y=[39,166][i%2]
    pg=out.new_page(width=178*mm,height=127*mm)
    pg.show_pdf_page(fitz.Rect(12.5,7,165.5,120)*mm,doc,i//2,clip=fitz.Rect(28.5,y-4,181.5,y+109)*mm)
    pg.draw_line((39*mm,6*mm),(139*mm,6*mm),width=.4)
    for x in [39,139]:pg.draw_line((x*mm,5*mm),(x*mm,7*mm),width=.4)
    pg.insert_text((142*mm,7*mm),f'100 mm   /   0{i+1}',fontsize=7)
path=root/'journey-2L.pdf'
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
