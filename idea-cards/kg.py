"""KG (102 x 152 mm) JPEG export for lab photo prints, raster and static.

The 145 x 105 mm card is placed 1:1 on the paper, centre on centre, and the three
frames are interleaved on the 300 dpi grid of the paper itself. Nothing is resampled
from the 2L PDFs. See docs/kg.md.
"""
import argparse, hashlib, io, json, math, struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageCms, ImageDraw, ImageFont
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import art, remake                                             # noqa: E402
from papermotion.optics import PRESET, coordinates, expression  # noqa: E402

DPI = 300
PX = 25.4/DPI                               # mm per file pixel
SIZE = (1795, 1205)                         # 152 x 102 mm, landscape
PW, PH = SIZE[0]*PX, SIZE[1]*PX
PAPER = (152, 102)
W, H, P, OPEN = PRESET['width'], PRESET['height'], PRESET['pitch'], PRESET['opening']
SAFE = 3.0                                  # text to trim edge, mm
KEY = {'17': 2, '18': 2, '19': 2, '23': 2, '27': 2}       # frame used by the static card
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
COLOURS = ((231, 37, 37), (0, 118, 234), (255, 202, 0))    # frames 1, 2, 3
CARDS = art.CARDS+remake.CARDS


def srgb_profile():
    """sRGB ICC with a fixed creation date, so that a rebuild gives the same bytes."""
    raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    raw[24:36] = struct.pack('>6H', 2026, 1, 1, 0, 0, 0)
    raw[84:100] = bytes(16)
    return bytes(raw)


def save(image, path):
    image.save(path, 'JPEG', quality=100, subsampling=0, dpi=(DPI, DPI), icc_profile=srgb_profile())


def card_list(plans):
    """(number, slug, title, tilted, source). Built-in cards, then fixed-film plans saved on this computer."""
    cards = [(no, slug, title, bool(tilt), n) for n, (no, slug, title, _, tilt) in enumerate(CARDS)]
    for folder in sorted(plans.glob('*/plan.json')) if plans else []:
        plan = json.loads(folder.read_text())
        s = plan['settings']
        if s.get('mode') != 'fixed' or len(plan['frames']) != 3 or s.get('artShift') or plan.get('tilt'):
            print(f'skip plan {plan["title"]}: only untilted fixed-film three-frame plans')
            continue
        frames = tuple(str(folder.parent/f) for f in plan['frames'])
        cards.append((f'{len(cards)+1:02}', 'plan-'+plan['id'][-4:], plan['title'], False, frames))
    return cards


def render(source, i, shrink=1.0, box=None, bare=False, texts=None):
    """One frame on a blank KG sheet. Card millimetres times `shrink`, centred; `box` moves the centre."""
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(PW*mm, PH*mm), invariant=1)
    c.translate(*(box or (PW*mm/2, PH*mm/2)))
    c.scale(mm*shrink, mm*shrink)
    c.translate(-W/2, -H/2)
    if isinstance(source, tuple):
        c.drawImage(ImageReader(source[i]), 0, 0, W, H)
    else:
        originals = art.text, remake.text, art.phase_strip

        def spy(cv, x, y, s, size, col, bold=0):
            from reportlab.pdfbase import pdfmetrics
            half = pdfmetrics.stringWidth(s, 'AU', size)/2+bold/2
            a, b, c_, d, e, f = cv._currentMatrix
            pts = [(a*u+c_*v+e, b*u+d*v+f) for u in (x-half, x+half) for v in (y-.25*size, y+.95*size)]
            xs, ys = [p[0]/mm for p in pts], [p[1]/mm for p in pts]
            texts.append((s, min(min(xs), PW-max(xs), min(ys), PH-max(ys))-max(PW-PAPER[0], PH-PAPER[1], 0)))
            originals[0](cv, x, y, s, size, col, bold)

        try:
            if texts is not None:
                art.text = remake.text = spy
            if bare:
                art.phase_strip = lambda cv, k: None
            c.saveState(); CARDS[source][3](c, i); c.restoreState()
        finally:
            art.text, remake.text, art.phase_strip = originals
    c.showPage(); c.save()
    with pymupdf.open(stream=buf.getvalue(), filetype='pdf') as doc:
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(DPI/72, DPI/72), alpha=False)
    assert (pix.width, pix.height) == SIZE, (pix.width, pix.height)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3).copy()


def columns():
    return (np.arange(SIZE[0])+.5)*PX-PW/2


def frame_of_column(pitch):
    """Same physical phase field as the studio: frame 1 is centred on the card centre."""
    q = coordinates(dict(PRESET, mode='fixed', pitch=pitch), columns(), np.zeros(SIZE[0]), expression('0'))
    return np.floor(q*3+.5).astype(int) % 3


def interlace(frames, pitch):
    ids = frame_of_column(pitch)
    out = np.empty_like(frames[0])
    for i in range(3):
        out[:, ids == i] = frames[i][:, ids == i]
    return out


def label(image, text, x, y, height, anchor='ls', fill=(14, 24, 51)):
    """Text placed in millimetres from the bottom left of the sheet."""
    ImageDraw.Draw(image).text((x/PX, SIZE[1]-y/PX), text, font=ImageFont.truetype(FONT, round(height/PX)),
                               fill=fill, anchor=anchor)


def caption(image, text):
    """Upright along the left white margin, outside the artwork and 3 mm clear of the trim."""
    font = ImageFont.truetype(FONT, round(2.3/PX))
    l, t, r, b = font.getbbox(text)
    strip = Image.new('RGB', (r-l, b-t), 'white')
    ImageDraw.Draw(strip).text((-l, -t), text, font=font, fill=(14, 24, 51))
    strip = strip.rotate(90, expand=True)
    assert strip.height*PX < PH-2*SAFE and SAFE+.3+strip.width*PX < 6.3, text
    image.paste(strip, (math.ceil((SAFE+.3)/PX), (SIZE[1]-strip.height)//2))


def slit(shift, pitch, opening, tilt=0.0):
    y = (np.arange(SIZE[1])+.5)*PX-PH/2                 # downwards
    u = (columns()[None, :]+math.tan(tilt)*y[:, None]-shift)/pitch
    return np.abs(u-np.round(u)) < opening/2/pitch


def decode(image, frames, pitch):
    """Read pitch and phase back from a finished file by matching each column to the clean frames."""
    errors = np.stack([np.abs(image.astype(np.int16)-f).sum((0, 2)) for f in frames])
    order = np.sort(errors, 0)
    weight = (order[1]-order[0]).astype(float)          # columns where the frames differ
    best = np.argmin(errors, 0)
    x = columns()

    def score(p, phase):
        return weight[best == np.floor((x-phase)/p*3+.5).astype(int) % 3].sum()/weight.sum()
    pitches = np.arange(pitch-.03, pitch+.03001, .0005)
    found = max(pitches, key=lambda p: score(p, 0))
    phases = np.arange(-.3, .3001, .01)
    good = [f for f in phases if score(found, f) >= score(found, 0)-1e-12]
    return float(found), float(np.mean(good)), float(score(pitch, 0))


def view(frames_linear, mask):
    lin = frames_linear*mask[:, :, None]
    small = [np.asarray(Image.fromarray(lin[:, :, k]).resize((359, 241), Image.Resampling.BOX)) for k in range(3)]
    return Image.fromarray((np.clip(np.stack(small, 2), 0, 1)**(1/2.2)*255+.5).astype(np.uint8))


def card(job):
    (no, slug, title, tilted, source), out, scale = job
    pitch, opening = P/scale, OPEN/scale
    texts = []
    frames = [render(source, i, 1/scale, texts=texts) for i in range(3)]
    assert all(margin >= SAFE for _, margin in texts), (no, texts)
    printed = interlace(frames, pitch)
    ink = np.argwhere((printed < 250).any(2))
    top, left = ink.min(0)*PX
    bottom, right = (ink.max(0)+1)*PX
    image = Image.fromarray(printed)
    tilt = math.atan(P/H) if tilted else 0
    caption(image, f'{no} {title} · 光栅版 · '+(f'膜斜贴约{math.degrees(tilt):.2f}°（色带黄蓝红）' if tilted else '膜盖上后向右推'))
    raster = out/'raster'/f'KG-R-{no}-{slug}.jpg'
    save(image, raster)

    # checks on the file as written
    back = np.asarray(Image.open(raster).convert('RGB'))
    x0 = round(6.3/PX)                                   # leave the caption margin out
    errors, wrong = [], []
    for i in range(3):
        m = slit(i*pitch/3, pitch, opening)[:, x0:]
        errors.append(float(np.abs(back[:, x0:].astype(np.int16)-frames[i][:, x0:])[m].mean()))
        wrong.append(float(np.abs(back[:, x0:].astype(np.int16)-frames[(i+1) % 3][:, x0:])[m].mean()))
    clean = [f.copy() for f in frames]
    for f in clean:
        f[:, :x0] = 255
    masked = back.copy(); masked[:, :x0] = 255
    found, phase, agree = decode(masked, clean, pitch)
    assert max(errors) < 2.5 and min(e-w for w, e in zip(errors, wrong)) > 1, (no, errors, wrong)
    assert abs(found-pitch) <= .0015 and abs(phase) <= .06, (no, found, phase)

    # static card: one frame, even white border
    k = min((PW-8)/(W-6), (PH-8)/(H-6))
    pose = KEY.get(no, 0)
    static_texts = []
    still = render(source, pose, k, bare=True, texts=static_texts)
    assert all(margin >= SAFE for _, margin in static_texts), (no, static_texts)
    static = out/'static'/f'KG-S-{no}-{slug}.jpg'
    save(Image.fromarray(still), static)

    linear = [((f/255.)**2.2).astype(np.float32) for f in frames]
    combined = ((printed/255.)**2.2).astype(np.float32)
    seen = [view(combined, slit(j*pitch/3, pitch, opening, tilt)) for j in range(3)]
    del linear
    return dict(no=no, slug=slug, title=title, tilted=tilted, raster=raster.name, static=static.name,
                static_frame=pose+1, ink_mm=[round(float(v), 2) for v in (left, top, right, bottom)],
                text_margin_mm=round(min((m for _, m in texts), default=99), 2) if texts else None,
                slit_error=[round(e, 3) for e in errors], neighbour_error=[round(e, 2) for e in wrong],
                decoded_pitch_mm=round(found, 4), decoded_phase_mm=round(phase, 3),
                column_agreement=round(agree, 4)), seen


def stripes(image, pitch, x0, x1, y0, y1):
    ids, x = frame_of_column(pitch), columns()+PW/2
    a = np.asarray(image).copy()
    rows = slice(SIZE[1]-round(y1/PX), SIZE[1]-round(y0/PX))
    for i, col in enumerate(COLOURS):
        a[rows, (ids == i) & (x >= x0) & (x < x1)] = col
    image.paste(Image.fromarray(a))


def ruler(image, x0, y0, length, vertical=False):
    d = ImageDraw.Draw(image)
    def line(a, b, c, e):
        d.line((a/PX, SIZE[1]-b/PX, c/PX, SIZE[1]-e/PX), fill=(0, 0, 0), width=2)
    if vertical:
        line(x0, y0, x0, y0+length)
        for t in range(0, length+1, 10):
            line(x0-(2 if t in (0, length) else 1), y0+t, x0+(2 if t in (0, length) else 1), y0+t)
    else:
        line(x0, y0, x0+length, y0)
        for t in range(0, length+1, 10):
            line(x0+t, y0-(2 if t in (0, length) else 1), x0+t, y0+(2 if t in (0, length) else 1))


def calibration(path, pitches, title, note, mark):
    image = Image.new('RGB', SIZE, 'white')
    label(image, title, 5, 95.5, 3.2)
    label(image, note, 5, 91.8, 2.3)
    top, bottom = 90.0, 12.0
    step = (top-bottom)/len(pitches)
    for n, pitch in enumerate(pitches):
        y1 = top-n*step
        stripes(image, pitch, 16, 138, y1-step+.7, y1)
        label(image, f'{pitch:.3f}'+('◀' if abs(pitch-mark) < 1e-6 else ''), 4.5, y1-step+1.2, 2.3)
    ruler(image, 26, 6.6, 100)
    label(image, '横尺 100 mm', 128, 5.7, 2.2)
    ruler(image, 145, 12, 70, True)
    label(image, '竖 70', 145, 84, 1.7, 'ms')
    ink = np.argwhere((np.asarray(image) < 250).any(2))
    edges = np.concatenate((ink.min(0), np.array(SIZE[::-1])-1-ink.max(0)))*PX
    assert edges.min() >= SAFE, (path.name, edges)
    save(image, path)
    return dict(edge_margin_mm=round(float(edges.min()), 2), file=path.name, pitches=[round(p, 4) for p in pitches], rows_mm=[16, 138])


def measure_period(path, pitch, y):
    """Fourier fit of the red/blue/yellow ladder: period and phase of the frame-1 (red) bar."""
    a = np.asarray(Image.open(path).convert('RGB')).astype(float)
    keep = (columns()+PW/2 >= 17) & (columns()+PW/2 < 137)
    row = a[SIZE[1]-round(y/PX), keep]
    red = np.exp(-((row-COLOURS[0])**2).sum(1)/5000)
    x = columns()[keep]
    trial = np.arange(pitch-.004, pitch+.004001, .0001)
    z = [np.sum((red-red.mean())*np.exp(-2j*np.pi*x/p)) for p in trial]
    k = int(np.argmax(np.abs(z)))
    return float(trial[k]), float(-np.angle(z[k])/(2*np.pi)*trial[k])


def sheet(images, names, cols, path, note):
    w, h = images[0].size
    rows = math.ceil(len(images)/cols)
    out = Image.new('RGB', (cols*(w+14)+14, rows*(h+44)+60), '#D9D9D9')
    d = ImageDraw.Draw(out)
    d.text((14, 16), note, font=ImageFont.truetype(FONT, 24), fill='black')
    for n, (im, name) in enumerate(zip(images, names)):
        x, y = 14+n % cols*(w+14), 60+n//cols*(h+44)
        out.paste(im, (x, y))
        d.text((x, y+h+6), name, font=ImageFont.truetype(FONT, 20), fill='black')
    out.save(path, 'JPEG', quality=90, icc_profile=srgb_profile())


def build(out, scale=1.0, only=None, plans=HERE.parent/'plans', workers=4):
    if not .95 <= scale <= 1.05:
        raise ValueError('打印比例应在 0.95–1.05 之间；超出时请检查尺子量法或打印设置')
    for name in ('raster', 'static', 'calibration', 'preview'):
        (out/name).mkdir(parents=True, exist_ok=True)
        for old in (out/name).glob('KG-*.jpg'):
            old.unlink()
    cards = [c for c in card_list(plans) if only is None or c[0] in only]
    jobs = [(c, out, scale) for c in cards]
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            done = list(pool.map(card, jobs))
    else:
        done = list(map(card, jobs))

    centre = round(P/scale, 3)
    wide = [1.716+.004*n for n in range(17)]
    fine = [centre+.001*n for n in range(-6, 7)]
    a = out/'calibration'/'KG-CAL-A-wide.jpg'
    b = out/'calibration'/'KG-CAL-B-fine.jpg'
    cal = [calibration(a, wide, 'CAL-A 粗调：尺子和周期  KG 152×102', '膜竖纹对齐色条、向右推。选整行从左到右同时变色的一行。数字是文件周期 mm。', 1.768),
           calibration(b, fine, f'CAL-B 细调：中心 {centre:.3f} mm', '向右推应依次看到 红 → 蓝 → 黄。顺序相反或整行花，不要下整批。', centre)]
    for info, path in zip(cal, (a, b)):
        step = 78/len(info['pitches'])
        measured = []
        for n, pitch in enumerate(info['pitches']):
            found, phase = measure_period(path, pitch, 90-n*step-(step-.7)/2)
            assert abs(found-pitch) <= .0006 and abs(phase) < .05, (path.name, pitch, found, phase)
            measured.append([round(found, 4), round(phase, 3)])
        info['measured_pitch_phase'] = measured

    thumb = lambda p: Image.open(p).resize((359, 241), Image.Resampling.LANCZOS)
    names = [f'{r["no"]} {r["title"]}' for r, _ in done]
    sheet([thumb(out/'static'/r['static']) for r, _ in done], names, 5, out/'preview'/'KG-contact-static.jpg',
          '普通静态版（不配膜）')
    sheet([thumb(out/'raster'/r['raster']) for r, _ in done], names, 5, out/'preview'/'KG-contact-raster-bare.jpg',
          '光栅版打印文件缩小图（不盖膜时看起来就是重影，属正常）')
    pairs = []
    for _, seen in done:
        row = Image.new('RGB', (3*359+8, 241), '#D9D9D9')
        for j, im in enumerate(seen):
            row.paste(im, (j*363, 0))
        pairs.append(row)
    sheet(pairs, names, 2, out/'preview'/'KG-contact-raster-film.jpg',
          '电脑模拟：盖膜后推 0 / 1/3 / 2/3 周期（正贴或按斜贴角）。未经实物验证')

    files = sorted(p for p in out.rglob('KG-*.jpg'))
    checks = {}
    for p in files:
        with Image.open(p) as im:
            checks[p.relative_to(out).as_posix()] = dict(
                size=im.size, mode=im.mode, dpi=[round(v) for v in im.info.get('dpi', (0, 0))],
                sRGB=im.info.get('icc_profile') == srgb_profile(),
                sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        if p.parent.name != 'preview':
            with Image.open(p) as im:
                assert im.size == SIZE and im.mode == 'RGB' and checks[p.relative_to(out).as_posix()]['sRGB']
                assert max(max(t) for t in im.quantization.values()) == 1      # quality 100
    report = dict(paper_mm=PAPER, pixels=SIZE, dpi=DPI, film_mm=[W, H], film_pitch_mm=P, film_opening_mm=OPEN,
                  print_scale=scale, file_pitch_mm=round(P/scale, 5), file_px_per_period=round(P/scale/PX, 3),
                  cards=[r for r, _ in done], calibration=cal, files=checks,
                  physical_verification='NOT DONE: no lab print has been made or measured')
    (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    guide = HERE.parent/'docs/kg.md'
    (out/'打印说明.md').write_text(guide.read_text())
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=HERE.parent/'output/kg')
    ap.add_argument('--print-scale', type=float, help='实际打印比例，例如 1.012')
    ap.add_argument('--ruler-mm', type=float, help='校准片上 100 mm 横尺的实测长度，例如 101.2')
    ap.add_argument('--only', help='只导出这些编号，逗号分隔')
    ap.add_argument('--plans', type=Path, default=HERE.parent/'plans', help='本机保存的网页方案目录')
    ap.add_argument('--workers', type=int, default=4)
    args = ap.parse_args(argv)
    if args.print_scale and args.ruler_mm:
        ap.error('--print-scale 和 --ruler-mm 只用一个')
    scale = args.print_scale or (args.ruler_mm/100 if args.ruler_mm else 1.0)
    report = build(args.out, scale, set(args.only.split(',')) if args.only else None, args.plans, args.workers)
    print(f'{len(report["cards"])} cards, file pitch {report["file_pitch_mm"]} mm -> {args.out}')


if __name__ == '__main__':
    main()
