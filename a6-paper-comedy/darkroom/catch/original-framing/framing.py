"""The bird-in-the-print action staged in the original instant-camera composition."""
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from catch import run
from darkroom import instant, box, ellipse, shape, INK, GOLD


def capture(c,frame):
    if frame != 1:
        instant(c,frame)
        return

    instant(c,0)
    # Only the emerging top of the print is exposed above the camera.
    c.saveState()
    clip=c.beginPath()
    clip.rect(35,58,39,16)
    c.clipPath(clip,stroke=0)
    c.translate(46,34)
    c.rotate(-7)
    box(c,-20,-1,40,38,INK,1.4)
    box(c,-19,0,38,36,'#FFFBED',1)
    box(c,-16,6,32,27,'#A8DFD1')
    c.restoreState()
    burst=[]
    for i in range(12):
        a=i*math.pi/6
        r=10 if i%2==0 else 4.6
        burst.append((26+r*math.cos(a),71+r*math.sin(a)))
    shape(c,burst,GOLD)
    ellipse(c,26,71,2.8,2.8,'#FFFFF5')


if __name__=='__main__':
    run(capture,HERE)
