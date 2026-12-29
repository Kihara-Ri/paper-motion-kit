"""Color illustrations for the user's A6 three-frame screen."""
import math
from pathlib import Path
import sys

from reportlab.lib.colors import HexColor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from make_cards import run

INK='#19273F'
CREAM='#FFF2CB'
CORAL='#FF6859'
GOLD='#FFBD44'
MINT='#63DFC4'


def fill(c, color):
    c.setFillColor(HexColor(color))


def box(c,x,y,w,h,color,r=0):
    fill(c,color)
    c.roundRect(x,y,w,h,r,fill=1,stroke=0)


def ellipse(c,x,y,rx,ry,color):
    fill(c,color)
    c.ellipse(x-rx,y-ry,x+rx,y+ry,fill=1,stroke=0)


def shape(c,points,color):
    path=c.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.close()
    fill(c,color)
    c.drawPath(path,stroke=0,fill=1)


def bird(c,x,y,scale):
    c.saveState()
    c.translate(x,y)
    c.scale(scale,scale)
    shape(c,[(-6,-2),(-19,5),(-16,-5),(-7,-8)],INK)
    ellipse(c,0,0,12,9,CORAL)
    ellipse(c,7,5,7,7,CORAL)
    shape(c,[(-8,4),(4,1),(-2,-5)],'#B02F54')
    shape(c,[(13,7),(20,4),(13,2)],GOLD)
    ellipse(c,9,7,1.6,1.6,INK)
    c.restoreState()


def instant(c,frame):
    box(c,4,13,140,85,'#BEEBDD',4)
    ellipse(c,118,80,11,11,'#FFDB7F')
    # The empty perch in the last pose is the other half of the disappearing act.
    shape(c,[(88,31),(132,40),(142,45),(142,39),(126,34),(90,28)],'#315B59')
    shape(c,[(122,36),(128,49),(129,47),(126,35)],'#315B59')
    if frame<2:
        bird(c,109,45,1 if frame==0 else .94)
    if frame==2:
        c.saveState()
        c.translate(46,56)
        c.rotate(-7)
        box(c,-20,-1,40,38,INK,1.4)
        box(c,-19,0,38,36,'#FFFBED',1)
        box(c,-16,6,32,27,'#8FDBCC')
        bird(c,0,19,.77)
        c.restoreState()
    # Fixed camera, three-color spine, glass reflections, top flash.
    box(c,16,23,62,35,INK,4)
    box(c,17.5,36,59,19,CREAM,2)
    box(c,16,24.5,62,10,'#26536A',2)
    for i,color in enumerate((CORAL,GOLD,MINT)):
        box(c,21+i*3.1,25,3.1,13,color)
    box(c,20,55,14,6,INK,1.5)
    box(c,22,56,10,3.5,'#FFFFEF',1)
    ellipse(c,52,40,14,14,INK)
    ellipse(c,52,40,10.3,10.3,'#58BCC4')
    ellipse(c,52,40,7.4,7.4,'#12283C')
    ellipse(c,49,43,2.5,2.5,'#FFF8D8')
    box(c,66,47,7,4,INK,1)
    if frame==1:
        star=[]
        for i in range(16):
            angle=i*math.pi/8
            r=19 if i%2==0 else 7
            star.append((27+math.cos(angle)*r,72+math.sin(angle)*r))
        shape(c,star,GOLD)
        ellipse(c,27,72,5,5,'#FFFFF5')


def trails(c,frame):
    c.saveState()
    clip=c.beginPath()
    clip.roundRect(4,13,140,85,4)
    c.clipPath(clip,stroke=0)
    box(c,4,13,140,85,'#243A69')
    cx,cy=67,56
    c.setLineCap(1)
    for radius,start,weight,color in [
        (11,23,2.3,CREAM),(19,93,2.6,MINT),(27,-26,3.1,GOLD),
        (35,55,3.1,'#FF9B9B'),(43,106,3.6,'#99E3FD'),(51,-7,3.6,CREAM),
        (60,36,3.1,MINT),(68,115,2.7,GOLD)]:
        x=cx+radius*math.cos(math.radians(start))
        y=cy+radius*math.sin(math.radians(start))
        ellipse(c,x,y,weight*.73,weight*.73,color)
        if frame:
            c.setStrokeColor(HexColor(color))
            c.setLineWidth(weight)
            c.arc(cx-radius,cy-radius,cx+radius,cy+radius,start,(36,104)[frame-1])
    ellipse(c,cx,cy,1.9,1.9,'#FFF8D8')
    shape(c,[(4,13),(4,29),(25,39),(46,33),(71,45),(100,31),(126,38),(144,28),(144,13)],'#577E95')
    shape(c,[(4,13),(4,26),(27,32),(53,23),(83,33),(107,27),(129,34),(144,31),(144,13)],'#152B45')
    # Small camera and tripod silhouette anchored on the ridge.
    shape(c,[(98,31),(102,44),(105,44),(102,31)],CREAM)
    shape(c,[(104,44),(107,44),(111,31),(108,31)],CREAM)
    c.translate(105,46)
    c.rotate(-19)
    box(c,-6,-2,13,8,CREAM,1.3)
    box(c,-10,0,5,5,GOLD,.7)
    box(c,0,5,4,2,CREAM,.5)
    c.restoreState()


if __name__=='__main__':
    run((('The Last Bird in the Frame',instant),('One Long Exposure',trails)),
        title='After the Shutter',stem='after-the-shutter',directory=HERE,color=True)
