from pathlib import Path
import sys
import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[2]/'a6-paper-comedy/darkroom/instant-shutter'))
from instant_shutter import six_leaf_lens
from framing import capture

from darkroom import instant,box,bird,INK
pitch=float(sys.argv[1]) if len(sys.argv)>1 else 1.768
stem=out/f'camera-{pitch:g}'
def pose(c,i,n):
    if i==0 or i==n-1:
        instant(c,0 if i==0 else 2)
        if i:
            c.saveState()
            c.translate(46,56)
            c.rotate(-7)
            for edge in (-20,18):box(c,edge,5,2,31,INK)
            c.restoreState()
    else:
        instant(c,0)
        if i==1:
            # Keep the burst, replace the old cropped photo with a full edge.
            c.saveState()
            region=c.beginPath()
            region.rect(15,60,20,23)
            c.clipPath(region,stroke=0)
            capture(c,1)
            c.restoreState()
        else:
            c.saveState()
            region=c.beginPath()
            region.rect(82,14,60,65)
            c.clipPath(region,stroke=0)
            instant(c,2)
            c.restoreState()
        c.saveState()
        clip=c.beginPath()
        clip.rect(21,58,56,40)
        c.clipPath(clip,stroke=0)
        c.translate(46,36 if i==1 else 47)
        c.rotate(-7)
        box(c,-20,-1,40,38,INK,1.4)
        box(c,-18,0,36,36,'#FFFBED',1)
        box(c,-16,6,32,27,'#8FDBCC')
        if i==2:bird(c,0,19,.77)
        c.restoreState()
    c.saveState()
    c.translate(52,40)
    c.scale(14/18,14/18)
    six_leaf_lens(c,i*3/n)
    c.restoreState()
