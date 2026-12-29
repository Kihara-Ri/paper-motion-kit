"""One stationary camera print and one optically registered four-frame shuttle."""
from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageDraw

from .core import interlace
from .lever import INK_COLOR, PHOTO_Y, lens_slits


@dataclass
class LensPrint:
    face: Image.Image
    ink: Image.Image
    box: tuple
    proof_box: tuple
    openings: Image.Image
    pixel_mm: float

    @property
    def ink_rect(self):
        left, top, right, bottom = self.box
        return (left*self.pixel_mm, PHOTO_Y+top*self.pixel_mm,
                (right-left)*self.pixel_mm, (bottom-top)*self.pixel_mm)

    def proof(self, shift):
        x, y, right, bottom = self.proof_box
        size = (right-x,bottom-y)
        offset = round(shift/self.pixel_mm, 7)
        matrix = (1,0,x-self.box[0]-offset,0,1,y-self.box[1])
        moved = self.ink.transform(size,Image.Transform.AFFINE,matrix,Image.Resampling.BILINEAR)
        return Image.composite(moved,self.face.crop(self.proof_box),self.openings)


def prepare_print(p, design, frames):
    # Pre-register each source to the FIXED glass. A source pixel printed at u
    # is viewed at u+i*w when slit i aligns. The camera bezel never translates.
    registered = [image.transform(image.size, Image.Transform.AFFINE,
                                  (1,0,i*p.strip_px,0,1,0), Image.Resampling.NEAREST)
                  for i,image in enumerate(frames)]
    px = p.pixel_mm
    cx,cy,rx,ry = design.lens
    left = cx-rx-(p.frame_count-1)*p.slit_width_mm-1
    # Even print samples keep the compact inline version on the same grid.
    box = (2*math.floor(left/(2*px)), 2*math.floor((cy-ry-1)/(2*px)),
           2*math.ceil((cx+rx+1)/(2*px)), 2*math.ceil((cy+ry+1)/(2*px)))
    ink = interlace(registered,p).crop(box)
    face = frames[-1].copy()
    ImageDraw.Draw(face).ellipse([(cx-rx)/px,(cy-ry)/px,(cx+rx)/px,(cy+ry)/px],fill=INK_COLOR)
    # The ribs carry a subdued, fixed blade engraving. This is printed once on
    # the cover, so even the first, fully closed pose reads as a shutter.
    face = Image.blend(face,frames[0],.53)
    proof_box = design.proof_box(p)
    x, y, r, b = proof_box
    xx = ((np.arange(x,r)+.5)*px-cx)/rx
    yy = ((np.arange(y,b)[:,None]+.5)*px-cy)/ry
    sample_x = (np.arange(x,r)+.5)*px
    in_slit = np.any([(left <= sample_x) & (sample_x < right)
                      for left,right in lens_slits(p,design.lens)],axis=0)
    clear = (xx**2+yy**2 <= 1) & in_slit
    return LensPrint(face,ink,box,proof_box,Image.fromarray(clear),px)
