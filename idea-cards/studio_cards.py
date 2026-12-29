"""Export every card as three registered frames for the local studio."""
import io, json
from pathlib import Path
import pymupdf
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from make import CARDS, W, H, TILT, math

OUT = Path(__file__).resolve().parent.parent/'papermotion/studio/cards'
SCALE = 14     # px per mm. Eight frames in two groups stay below the studio's 48 MP limit.

def main():
    OUT.mkdir(exist_ok=True)
    buf = io.BytesIO(); c = Canvas(buf, pagesize=(W, H))      # one point per mm
    for *_, fn, _ in CARDS:
        for i in range(3): c.saveState(); fn(c, i); c.restoreState(); c.showPage()
    c.save(); doc = pymupdf.open(stream=buf.getvalue(), filetype='pdf'); index = []
    for n, (no, slug, title, _, tilt) in enumerate(CARDS):
        for i in range(3):
            p = doc[3*n+i].get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), alpha=False)
            im = Image.frombytes('RGB', (p.width, p.height), p.samples); assert im.size == (W*SCALE, H*SCALE)
            im.save(OUT/f'{no}-{i}.png', optimize=True)
            if i: continue
            im.resize((290, 210), Image.Resampling.LANCZOS).save(OUT/f'{no}.webp', quality=82)
            row = [im.getpixel((x, round(4.2*SCALE))) for x in range(W*SCALE//8, W*SCALE*7//8, 5)]
        index.append(dict(no=no, slug=slug, title=title, tilt=round(math.degrees(TILT), 4) if tilt else 0,
                          color='#%02X%02X%02X' % max(set(row), key=row.count)))
    (OUT/'cards.json').write_text('[\n'+',\n'.join(json.dumps(x, ensure_ascii=False) for x in index)+'\n]\n')

if __name__ == '__main__': main()
