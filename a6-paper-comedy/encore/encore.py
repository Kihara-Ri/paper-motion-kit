"""Two three-frame visual riddles for the A6 striped overlay."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from make_cards import oval, polygon, rect, run, stroke


def key(c, tip_x):
    c.saveState()
    c.translate(tip_x, 54)
    oval(c,-41,0,11,11)
    oval(c,-41,0,5.4,5.4,1)
    rect(c,-32,-2.6,32,5.2,0)
    polygon(c,[(-12,0),(-12,-9),(-8,-9),(-8,-5),(-4,-5),(-4,-8),(0,-8),(0,0)],0)
    c.restoreState()


def keyhole(c, gray):
    oval(c,0,6.5,6.8,6.8,gray)
    polygon(c,[(-2.8,3),(2.8,3),(6.8,-11),(-6.8,-11)],gray)


def runaway(c, frame):
    # The white recessed panel makes the vacated escutcheon visible.
    c.setLineWidth(1.6)
    c.roundRect(70,16,52,77,3,fill=0,stroke=1)
    rect(c,74,18,2,73,.72)
    for y in (26,76):
        rect(c,119,y,5,9,0)
    c.setFillGray(.79)
    c.roundRect(77,33,33,41,7,fill=1,stroke=0)
    for y in (37,70):
        oval(c,93.5,y,1.1,1.1,.32)
    c.saveState()
    c.translate(93.5,54)
    keyhole(c,1 if frame==2 else 0)
    c.restoreState()
    key(c,(56,86,95)[frame])
    if frame==2:
        c.saveState()
        c.translate(130,77)
        c.rotate(-19)
        stroke(c,[(-3,0),(-9,-1,-13,1,-15,5)],2.3)
        stroke(c,[(3,-1),(7,0,9,4,11,7)],2.3)
        stroke(c,[(-3,-9),(-4,-15,-9,-19,-13,-16)],2.8)
        stroke(c,[(3,-9),(7,-11,11,-9,12,-15)],2.8)
        keyhole(c,0)
        c.restoreState()


def tennis_ball(c,x,y,r):
    oval(c,x,y,r,r)
    c.saveState()
    c.setStrokeGray(1)
    stroke(c,[(x-r*.64,y+r*.64),(x+r*.15,y+r*.7,x-r*.13,y-r*.4,x+r*.68,y-r*.64)],1.35)
    c.restoreState()


def serve(c,frame):
    # The raised racket and the frying pan share the same black rim and handle.
    center=[(54,59),(73,59),(85,54)][frame]
    angle=[54,28,8][frame]
    c.saveState()
    c.translate(*center)
    c.rotate(angle)
    c.setLineCap(1)
    c.setLineWidth(5.5)
    c.line(-53,0,-13,0)
    oval(c,-49,0,2,1,1)
    rx,ry=[(22,15),(25,17),(37,21)][frame]
    oval(c,0,0,rx,ry)
    if frame==0:
        # Three wide cuts still show through the coarser mask.
        for x,h in [(-9,5),(0,8),(9,5)]:
            polygon(c,[(x-2,-h),(x+1,-h),(x+3,h),(x,h)],1)
    elif frame==1:
        oval(c,2,1,8.2,8.2,1)
        c.saveState()
        c.setStrokeGray(0)
        stroke(c,[(-3,7),(4,7,0,-3,7,-5)],1.5)
        c.restoreState()
    else:
        p=c.beginPath()
        p.moveTo(-22,0)
        p.curveTo(-22,10,-12,13,-5,11)
        p.curveTo(4,8,8,17,17,11)
        p.curveTo(25,7,24,0,18,-3)
        p.curveTo(13,-6,14,-13,2,-12)
        p.curveTo(-7,-10,-14,-14,-18,-8)
        p.curveTo(-20,-5,-22,-4,-22,0)
        p.close()
        c.setFillGray(1)
        c.drawPath(p,fill=1,stroke=0)
        oval(c,2,1,7.7,7,0)
    c.restoreState()
    if frame==0:
        tennis_ball(c,109,77,8)
        for x,y in [(119,85),(124,77)]:
            polygon(c,[(x,y),(x+9,y+4),(x+2,y-1.7)],0)
    if frame==2:
        for x in (72,85,98):
            stroke(c,[(x,80),(x+5,85,x-4,87,x,92)],1.9)


if __name__=='__main__':
    run((('Catch Me If You Can',runaway),('Breakfast Service',serve)),
        title='Sight Gags',stem='sight-gags',directory=HERE)
