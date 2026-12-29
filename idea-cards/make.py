"""Build print sheets and previews, then check every frame from the final PDF."""
import io, math, os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pymupdf
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from art import CARDS as NEW, W, H, P, text, INK
from remake import CARDS as REMADE

CARDS = NEW+REMADE

HERE = Path(__file__).resolve().parent
OPEN, DPI = .370, 600          # estimated clear slit; analysis resolution
TILT = math.atan(P/H)          # one whole period of drift from top to bottom

def isolated(c, fn, i):
    c.saveState(); fn(c, i); c.restoreState()

def interlaced(c, fn):
    for i in range(3):
        c.saveState(); clip = c.beginPath()
        for k in range(-42, 43): clip.rect(W/2+(k+(i-.5)/3)*P, 0, P/3, H)
        c.clipPath(clip, stroke=0); isolated(c, fn, i); c.restoreState()

def sheets(path, photo):
    pw, ph = (178,127) if photo else (210,297)
    slots = [11] if photo else [158, 30]
    c = Canvas(str(path), pagesize=(pw*mm, ph*mm), invariant=1); c.setTitle('Idea cards / three-frame kinegrams')
    n = len(slots); x0 = (pw-W)/2
    for start in range(0, len(CARDS), n):
        c.scale(mm, mm)
        for (no,slug,title,fn,tilt), y0 in zip(CARDS[start:start+n], slots):
            c.saveState(); c.translate(x0, y0); c.setStrokeColorRGB(0,0,0); c.setLineWidth(.15)
            for x,d in [(0,-1),(W,1)]:
                for y,e in [(0,-1),(H,1)]: c.line(x+d,y,x+4*d,y); c.line(x,y+e,x,y+4*e)
            note = f'{no} {title}   '+('膜斜贴：左侧色带从上到下依次为黄、蓝、红各一段' if tilt else '膜向右推')
            text(c, W/2, H+1.4, note, 2.8, INK); interlaced(c, fn); c.restoreState()
        ry = 5 if photo else 15
        c.setStrokeColorRGB(0,0,0); c.setLineWidth(.2); c.line(pw/2-50,ry,pw/2+50,ry)
        for x in (pw/2-50, pw/2+50): c.line(x,ry-1.5,x,ry+1.5)
        text(c, pw/2+60, ry-1, '100 mm', 2.8, INK); c.showPage()
    c.save(); return x0, slots, ph

def raster(page, x0, ytop):
    s = DPI/25.4
    pix = page.get_pixmap(matrix=pymupdf.Matrix(DPI/72, DPI/72), clip=pymupdf.Rect(x0*mm, ytop*mm, (x0+W)*mm, (ytop+H)*mm), alpha=False)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
    return a, (np.arange(pix.width)+pix.x+.5)/s-x0, (np.arange(pix.height)+pix.y+.5)/s-ytop

def slit(x, y, shift, tilt=0):
    u = ((x-W/2)[None,:]+math.tan(tilt)*(y-H/2)[:,None]-shift)/P
    return np.abs(u-np.round(u)) < OPEN/2/P

def small(a, w=580):   # average in linear light
    im = [Image.fromarray(ch) for ch in np.moveaxis(a.astype('float32'),2,0)]
    out = np.stack([np.asarray(q.resize((w, round(w*H/W)), Image.Resampling.BOX)) for q in im], 2)
    return Image.fromarray((np.clip(out,0,1)**(1/2.2)*255+.5).astype('uint8'))

def seen(lin, m):      # what the eye pieces together: average over one period, exposure restored
    k = round(P*DPI/25.4)
    def run(v):
        s = np.cumsum(np.pad(v, ((0,0),(k,0))+((0,0),)*(v.ndim-2)), 1, dtype='float64'); return s[:,k:]-s[:,:-k]
    return run(lin*m[:,:,None])/np.maximum(run(m.astype('float32'))[:,:,None], 1)

def card(job):
    n, x0, slots, ph, x2, s2, ph2 = job
    no, slug, title, fn, tilt = CARDS[n]
    doc, photo = pymupdf.open(HERE/'idea-cards-A4.pdf'), pymupdf.open(HERE/'idea-cards-2L.pdf')
    out = HERE/'preview'
    with doc, photo:
        a, x, y = raster(doc[n//2], x0, ph-slots[n%2]-H)
        b, xb, yb = raster(photo[n], x2, ph2-s2[0]-H)
        worst = 0; wrong = 1e9
        buf = io.BytesIO(); c = Canvas(buf, pagesize=(210*mm,297*mm))
        for i in range(3):
            c.scale(mm,mm); c.translate(x0, slots[n%2]); isolated(c, fn, i); c.showPage()
        c.save(); ref = pymupdf.open(stream=buf.getvalue(), filetype='pdf')
        refs = [raster(ref[i], x0, ph-slots[n%2]-H)[0].astype('int16') for i in range(3)]
        buf = io.BytesIO(); c = Canvas(buf, pagesize=(178*mm,127*mm))
        for i in range(3):
            c.scale(mm,mm); c.translate(x2, s2[0]); isolated(c, fn, i); c.showPage()
        c.save(); refp = pymupdf.open(stream=buf.getvalue(), filetype='pdf')
        for i in range(3):
            for img, xx, yy, rr in ((a,x,y,refs[i]), (b,xb,yb,raster(refp[i],x2,ph2-s2[0]-H)[0].astype('int16'))):
                m = slit(xx, yy, i*P/3); worst = max(worst, abs(img.astype('int16')-rr)[m].mean())
            wrong = min(wrong, abs(a.astype('int16')-refs[(i+1)%3])[slit(x,y,i*P/3)].mean())
        assert worst < .1 < wrong
        lin = (a/255.)**2.2; lin = lin.astype('float32'); t = TILT if tilt else 0
        small(lin).save(out/f'{no}-{slug}-bare.png')
        for i in range(3): small((refs[i]/255.)**2.2).save(out/f'{no}-{slug}-{i+1}.png')
        real, view = [], []
        for j in range(12):
            m = slit(x, y, j*P/12, t); real.append(small(lin*m[:,:,None])); view.append(small(seen(lin[1::3], m[1::3])))
        for name, f in (('film',real),('seen',view)):
            f[0].save(out/f'{no}-{slug}-{name}.gif', save_all=True, append_images=f[1:], duration=[300,70,70,70]*3 if not tilt else 110, loop=0)
        view[0].save(out/f'{no}-{slug}-seen.png'); real[0].save(out/f'{no}-{slug}-film.png')
        return f'{no} {slug} error {worst:.4f}  neighbour frame differs by {wrong:.2f}', view, small(lin)

def main():
    x0, slots, ph = sheets(HERE/'idea-cards-A4.pdf', False)
    x2, s2, ph2 = sheets(HERE/'idea-cards-2L.pdf', True)
    assert len(pymupdf.open(HERE/'idea-cards-A4.pdf')) == math.ceil(len(CARDS)/2)
    assert len(pymupdf.open(HERE/'idea-cards-2L.pdf')) == len(CARDS)
    (HERE/'preview').mkdir(exist_ok=True)
    with ProcessPoolExecutor(min(5, os.cpu_count() or 1)) as pool:   # about 1 GB per worker
        done = list(pool.map(card, [(n,x0,slots,ph,x2,s2,ph2) for n in range(len(CARDS))]))
    for message, _, _ in done: print(message)
    cw, ch, cols = 330, 239, 4
    def tile(images):
        sheet = Image.new('RGB', (cols*(cw+12)+12, math.ceil(len(images)/cols)*(ch+12)+12), 'white')
        for k, im in enumerate(images): sheet.paste(im.resize((cw,ch), Image.Resampling.LANCZOS), (12+k%cols*(cw+12), 12+k//cols*(ch+12)))
        return sheet
    frames = [tile([v[j] for _, v, _ in done]) for j in range(12)]
    frames[0].save(HERE/'all-moving.gif', save_all=True, append_images=frames[1:], duration=[300,70,70,70]*3, loop=0)
    tile([b for _, _, b in done]).save(HERE/'all-bare.png')

if __name__ == '__main__': main()
