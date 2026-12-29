from PIL import Image
from pathlib import Path
import numpy as np
import pymupdf
root=Path(__file__).resolve().parent
for stem,pages in [('film',1),('studio',3),('camera',1)]:
    doc=pymupdf.open(root/f'{stem}-1.768.pdf')
    assert len(doc)==pages
    for page in doc:
        assert np.allclose(np.array(page.rect)[2:]*25.4/72,[210,297],atol=.001)
        assert '1.768 mm' in page.get_text()
        segments=[np.array([tuple(i[1]),tuple(i[2])])*25.4/72 for path in page.get_drawings() for i in path['items'] if i[0]=='l']
        for x,d in [(32.5,-1),(177.5,1)]:
            for y in (39,144,166,271):
                assert any(np.allclose(s,[[x+d,y],[x+4*d,y]],atol=.001) for s in segments)
        assert any(np.allclose(s,[[32.5,282],[132.5,282]],atol=.001) for s in segments)
    print(stem,'OK')
im=Image.open(root/'film-preview.gif')
assert im.n_frames==24
for y,indices,deltas in [(0,[0,8,16,0],[32]*3),(315,[0,6,12,18,0],[21,21,-21,-21])]:
    frames=[]
    for i in indices:
        im.seek(i)
        frames.append(np.array(im.convert('RGB'),float)[:,(y//315)*435:(y//315+1)*435])
    for a,b,d in zip(frames,frames[1:],deltas):
        for start,end in [(59,71),(96,218),(245,257)]:
            def error(dx):
                return abs(a[start:end,60:-60]-b[start:end,60+dx:375+dx]).mean()
            best=min(range(-45,46),key=error)
            print(start,best,end=' / ')
            assert abs(best-d)<=3
        print()
