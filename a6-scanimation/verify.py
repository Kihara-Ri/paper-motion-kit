"""Check delivered PDF dimensions, masks, and content seen through the overlay."""
import argparse
import io
import re
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from generate import draw_scene


def verify(pdf, pitches, phase, reverse):
    doc = pymupdf.open(pdf)
    assert len(doc) == 1
    page = doc[0]
    assert np.allclose([page.rect.width/mm,page.rect.height/mm],[210,297],atol=.0001)
    strokes = [d['items'][0] for d in page.get_drawings() if d['type']=='s']
    def has_line(x1,y1,x2,y2):
        expected = np.array([x1,297-y1,x2,297-y2])*mm
        return any(s[0]=='l' and np.allclose([*s[1],*s[2]],expected,atol=.001) for s in strokes)
    assert has_line(31,14,131,14) and has_line(31,14,31,17) and has_line(131,14,131,17)
    for base in [157,35]:
        for x,sx in [(31,-1),(179,1)]:
            for y,sy in [(base,-1),(base+105,1)]:
                assert has_line(x+sx,y,x+4*sx,y) and has_line(x,y+sy,x,y+4*sy)
    # Decode all serialized vector stripe boundaries using an independent phase formula.
    masks = re.findall(rb'^n ((?:[.\d]+ 0 [.\d]+ 105 re )+)W\* n$',page.read_contents(),re.M)
    assert len(masks)==6
    scale=24
    for panel,(period,base) in enumerate(zip(pitches,[157,35])):
        box=pymupdf.Rect(31*mm,(297-base-105)*mm,179*mm,(297-base)*mm)
        pix=page.get_pixmap(matrix=pymupdf.Matrix(scale/mm,scale/mm),clip=box,colorspace=pymupdf.csGRAY)
        data=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
        local_x=(pix.x+np.arange(pix.width)+.5)/scale-31
        local_y=297-base-(pix.y+np.arange(pix.height)+.5)/scale
        for view,eye in enumerate([-11,0,11]):
            spans=np.array([(float(a),float(w)) for a,w in re.findall(rb'([.\d]+) 0 ([.\d]+) 105 re',masks[panel*3+view])])
            starts,widths=spans.T
            slot=2-view if reverse else view
            interior=(starts>.001)&(starts+widths<147.999)
            assert np.max(np.abs(np.diff(starts[interior])-period))<.0002
            assert np.max(np.abs(widths[interior]-period/3))<.0002
            expected_start=(phase+slot*period/3)%period
            all_starts=np.arange(-1, int(148/period)+2)*period+expected_start
            use=(all_starts+period/3>1e-8)&(all_starts<148-1e-8)
            assert np.allclose(starts,np.maximum(0,all_starts[use]),atol=.0002)
            assert np.allclose(starts+widths,np.minimum(148,all_starts[use]+period/3),atol=.0002)
            buf=io.BytesIO()
            canvas=Canvas(buf,pagesize=(210*mm,297*mm))
            canvas.scale(mm,mm)
            canvas.translate(31,base)
            draw_scene(canvas,eye)
            canvas.showPage()
            canvas.save()
            with pymupdf.open(stream=buf.getvalue(),filetype='pdf') as ref:
                r=ref[0].get_pixmap(matrix=pymupdf.Matrix(scale/mm,scale/mm),clip=box,colorspace=pymupdf.csGRAY)
                ideal=np.frombuffer(r.samples,np.uint8).reshape(r.height,r.width)
            # Exclude antialiased mask boundaries, test every remaining visible column.
            distance=(local_x-phase-slot*period/3)%period
            columns=(distance>.09)&(distance<period/3-.09)&(local_x>1)&(local_x<147)
            rows=(local_y>13)&(local_y<99)
            assert columns.any()
            diff=np.abs(data[np.ix_(rows,columns)].astype(int)-ideal[np.ix_(rows,columns)])
            assert np.mean(diff<8)>.9999
            ids=data[np.argmin(abs(local_y-8)),columns]
            mid=local_x[columns]
            inside=(mid>(148*view/3+.1))&(mid<(148*(view+1)/3-.1))
            outside=(mid<(148*view/3-.1))|(mid>(148*(view+1)/3+.1))
            assert ids[inside].max()<5 and ids[outside].min()>250
        gif=Image.open(pdf.with_name(f'overlay-{"ab"[panel]}.gif'))
        assert gif.n_frames==24 and gif.size==(764,597)
    gif=Image.open(pdf.with_name('three-views.gif'))
    assert gif.n_frames==4
    frames=[]
    for i in range(4):
        gif.seek(i)
        frames.append(np.array(gif.convert('L')))
    assert np.array_equal(frames[1],frames[3]) and all(np.any(frames[i]!=frames[i+1]) for i in (0,1))
    print('PASS: A4, two A6 cuts, 100 mm ruler, every stripe, six decoded poses and identifiers, three GIFs.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--pitch',type=float,nargs=2,default=[6.858,2.286])
    ap.add_argument('--phase',type=float,default=0)
    ap.add_argument('--reverse',action='store_true')
    args=ap.parse_args()
    verify(args.pdf,args.pitch,args.phase,args.reverse)
