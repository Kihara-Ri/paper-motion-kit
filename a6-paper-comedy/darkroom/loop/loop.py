"""Closed-cycle three-frame artwork for a steadily translated striped screen."""
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from darkroom import box, ellipse, shape, fill, HexColor, run, INK, GOLD, CREAM, CORAL, MINT


def wingbeat(c,x,y,scale,angle):
    c.saveState()
    c.translate(x,y)
    c.scale(scale,scale)
    shape(c,[(-7,-1),(-20,2),(-16,-5),(-6,-7)],'#294F59')
    ellipse(c,0,0,12,8,CORAL)
    ellipse(c,8,5,7,7,CORAL)
    shape(c,[(13,7),(21,4),(13,2)],GOLD)
    ellipse(c,10,7,1.65,1.65,INK)
    # An elliptic path of the wingtip supplies three distinct silhouettes.
    tip=(-7+4*math.cos(angle),8+6*math.sin(angle))
    p=c.beginPath()
    p.moveTo(3,2)
    p.curveTo(0,7,tip[0]+4,tip[1]+2,*tip)
    p.curveTo(tip[0]+1,tip[1]-5,-4,-4,3,2)
    fill(c,'#A63854')
    c.drawPath(p,fill=1,stroke=0)
    c.restoreState()


def six_leaf_lens(c,frame):
    for r,col in [(18,INK),(15.8,'#64CEC3'),(13.4,'#2D5268')]:
        ellipse(c,0,0,r,r,col)
    c.rotate(frame*20)
    for blade in range(6):
        c.rotate(60)
        shape(c,[(4,-1.8),(6,2.7),(12.5,3),(10.5,6.2),(5.1,5.1),(2.1,2.8)],'#B8F0D4')
    ellipse(c,0,0,3.6,3.6,INK)


def shutter(c,frame):
    a=math.tau*frame/3
    box(c,4,13,140,85,'#B6E9D8',4)
    ellipse(c,125,81,8,8,'#FBE6A4')
    shape(c,[(86,36),(119,43),(141,49),(141,45),(119,38),(87,32)],'#33675F')
    wingbeat(c,112,49+1.2*math.sin(a),1,a)
    # Instant print stays seated. Its subject echoes the bird one exposure later.
    c.saveState()
    c.translate(42,58)
    c.rotate(6)
    box(c,-19,-1,39,35,INK,1)
    box(c,-18,0,37,33,'#FFF9E5',1)
    box(c,-15,5,31,25,'#88CDBF')
    wingbeat(c,-1,16,.65,a-math.tau/3)
    c.restoreState()
    box(c,13,21,72,40,INK,5)
    box(c,15,34,68,24,CREAM,3)
    box(c,15,23,68,11,'#29607A',2)
    for i,color in enumerate((CORAL,GOLD,MINT)):
        box(c,20+i*3.5,24,3.5,13,color)
    box(c,18,57,14,7,INK,1)
    box(c,20,59,10,3.3,CREAM,1)
    box(c,69,50,8,4,INK,1)
    c.saveState()
    c.translate(53,41)
    six_leaf_lens(c,frame)
    c.restoreState()


def startrails(c,frame):
    c.saveState()
    clip=c.beginPath()
    clip.roundRect(4,13,140,85,4)
    c.clipPath(clip,stroke=0)
    box(c,4,13,140,85,'#263D68')
    cx,cy=66,65
    c.setLineCap(1)
    # Repetition keeps the outer trails' displacement similar to the inner trails.
    for radius,count,start,color in [(9,3,8,CREAM),(17,5,31,MINT),(26,6,12,GOLD),
                                     (36,8,-8,'#FFA6A7'),(46,10,9,'#A4DFEF'),(57,12,14,CREAM)]:
        bounds=(cx-radius,cy-radius,cx+radius,cy+radius)
        c.setStrokeColor(HexColor('#445B81'))
        c.setLineWidth(1.3)
        c.ellipse(*bounds,stroke=1,fill=0)
        period=360/count
        for k in range(count):
            angle=start+period*(k+frame/3)
            c.setStrokeColor(HexColor(color))
            c.setLineWidth(2.2)
            c.arc(*bounds,angle,period*.62)
            tip=math.radians(angle+period*.62)
            ellipse(c,cx+radius*math.cos(tip),cy+radius*math.sin(tip),1.7,1.7,color)
    ellipse(c,cx,cy,2.2,2.2,CREAM)
    shape(c,[(4,13),(4,34),(27,47),(50,35),(77,44),(98,35),(127,45),(144,38),(144,13)],'#668399')
    shape(c,[(4,13),(4,28),(25,36),(53,26),(81,37),(106,31),(129,38),(144,34),(144,13)],'#172B43')
    for x in (103,117):
        shape(c,[(110,46),(112,46),(x+1,30),(x-1.5,30)],CREAM)
    c.translate(110,48)
    c.rotate(-17)
    box(c,-6,-2,13,8,CREAM,1.2)
    box(c,-10,0,5,5,GOLD,.8)
    box(c,0,5,4,2,CREAM,.6)
    c.restoreState()


if __name__=='__main__':
    run((('Wingbeat / Six Blades',shutter),('Sidereal Time',startrails)),
        title='After the Shutter / In Orbit',stem='shutter-loops',directory=HERE,color=True,steady=True)
