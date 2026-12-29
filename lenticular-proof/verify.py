"""Verify the geometry actually serialized by generate.py (not source constants)."""
import argparse
import math
import re

import pymupdf
from PIL import Image
from pathlib import Path


def close(a, b):
    assert abs(a-b) < 0.00002, (a,b)


def check(path, lpi, phase, reverse):
    doc = pymupdf.open(path)
    assert len(doc) == 1
    page = doc[0]
    for points, size in zip(page.rect.br,(210,297)):
        close(points*25.4/72,size)
    stream = page.read_contents().decode('ascii')
    ruler = [p for p in page.get_drawings() if p['type']=='s' and
             abs(p['rect'].width*25.4/72-100)<.00002]
    assert len(ruler)==1
    assert 'n 16 17 m 16 20 l S' in stream and 'n 116 17 m 116 20 l S' in stream
    masks = list(re.finditer(r'^n ((?:[-.\d]+ -6 [.\d]+ 86 re )+)W\* n$',stream,re.M))
    assert len(masks)==10
    endpoints = []
    for offset,n in [(0,4),(4,6)]:
        for i in range(n):
            mask = masks[offset+i]
            actual = [(float(a),float(w)) for a,w in re.findall(r'([.\d]+) -6 ([.\d]+) 86 re',mask[1])]
            expected = []
            pitch = 25.4/lpi
            slot = n-1-i if reverse else i
            for k in range(-n,math.ceil(80/pitch+2)*n):
                if k % n != slot:
                    continue
                a = max(0,pitch*(k/n-phase))
                b = min(80,pitch*((k+1)/n-phase))
                if b-a > 1e-10:
                    expected.append((a,b-a))
            assert len(actual)==len(expected)
            for (a,w),(left,width) in zip(actual,expected):
                close(a,left)
                close(w,width)
            layer = stream[mask.end():].split('\n0 g\n',1)
            assert '0 0 80 80 re W* n' in layer[0]
            marker = re.match(r'n ([.\d]+) -6 ([.\d]+) 4 re',layer[1])
            close(float(marker[1]),80*i/n)
            close(float(marker[2]),80/n)
            if i in (0,n-1):
                endpoints.append(layer[0])
    assert endpoints[:2]==endpoints[2:] and endpoints[0]!=endpoints[1]
    with Image.open(Path(path).with_name('parallax.gif')) as gif:
        assert gif.size==(320,320) and gif.n_frames==20
        first=gif.convert('L').tobytes()
        gif.seek(10)
        assert first!=gif.convert('L').tobytes()
    print('PASS: A4, 100 mm ruler, 80 mm panels, all mask edges and indices, identical endpoint scenes, GIF')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf',type=Path)
    p.add_argument('--lpi',type=float,default=75)
    p.add_argument('--phase',type=float,default=0)
    p.add_argument('--reverse',action='store_true')
    args=p.parse_args()
    check(args.pdf,args.lpi,args.phase%1,args.reverse)
