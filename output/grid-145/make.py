from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
base=Path(__file__).resolve().parent
font=TTFont('UniHei',str(base.parents[1]/'papermotion/fonts/print-sc.ttf'))
pdfmetrics.registerFont(font)
c=Canvas(str(base/'pitch.pdf'),pagesize=A4)
c.setTitle('145 x 105 mm | Grid pitch')
c.scale(mm,mm)
green='#006957'
def label(x,y,s,size=10,color='#172926',latin=False):
 if not latin: assert all(ord(t) in font.face.charWidths for t in s),s
 c.setFillColor(HexColor(color))
 c.setFont('Helvetica-Bold' if latin else 'UniHei',size/mm)
 c.drawString(x,297-y,s)
def line(x,y,u,v):
 c.setLineWidth(.14)
 c.line(x,297-y,u,297-v)
label(20,17,'光栅间距校准',19)
label(141,16,'145 × 105 mm   /   A4',11,green,True)
label(20,26,'按实际大小 100% 打印，关闭适应页面。先量下方两端刻线间距。')
line(20,33,120,33)
for x in range(20,121,10):line(x,31,x,35)
label(124,34,'100 mm',10,green,True)
def panel(y,title,values):
 label(20,y-4,title,11,green)
 label(175,y-4,'mm',9,green,True)
 for x in [32.5,177.5]:
  for v,d in [(y,-1),(y+105,1)]:
   line(x,v,x,v+d*2)
   line(x,v,x+(2 if x>100 else -2),v)
 h=104/len(values)
 for i,n in enumerate(values):
  p=n/1000
  top=y+.5+i*h
  for x in [19,179]:
   label(x,top+h/2+.95,f'{p:.3f}',8,green if i%5==0 else '#222222',True)
  c.setFillGray(0)
  for k in range(-50,51):
   a=max(33,105+(k-.25)*p)
   b=min(177,105+(k+.25)*p)
   if b>a:c.rect(a,297-top-h+.25,b-a,h-.5,fill=1,stroke=0)
panel(47,'01   初测    /    步长 0.010 mm    /    末行用于对比',list(range(1680,1841,10))+[2286])
panel(166,'02   细测    /    步长 0.002 mm',list(range(1724,1785,2)))
label(20,281,'将光栅竖纹对齐竖线，贴平后慢慢左右滑动。选整行同时变亮、变暗，无明显波纹的一行。',9)
c.save()
