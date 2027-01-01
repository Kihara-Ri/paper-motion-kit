"""Generate 148 x 100 mm postcard files from original animation frames, not rescaled rasters."""
import argparse, hashlib, io, json, math
import pymupdf
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import kg
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm

kg.PAPER = (148, 100)
kg.SIZE = tuple(round(v/kg.PX) for v in kg.PAPER)
kg.PW, kg.PH = [v*kg.PX for v in kg.SIZE]
# artwork only is scaled to leave clearance for the printer's compulsory borders.
K = min((kg.PW-20)/kg.W, (kg.PH-16)/kg.H)
FONT = kg.FONT

def pdf(jpg, dst):
    c = Canvas(str(dst), pagesize=(148*mm,100*mm), invariant=1)
    c.drawImage(str(jpg),0,0,148*mm,100*mm)
    c.showPage(); c.save()

def calibration(out, scale):
    p = kg.P/scale
    # broader ladder includes loss of scale caused by the postcard printer's fit-to-page.
    for name, values in [('A-wide', np.arange(1.68,2.041,.02)), ('B-fine', p+np.arange(-8,9)*.002)]:
        im = Image.new('RGB',kg.SIZE,'white')
        kg.label(im, f'CAL-{name} | はがき 148×100 mm', 9, 90, 2.8)
        kg.label(im, '膜を重ねて左右に動かす / 横尺の実測を確認', 9, 86, 2.0)
        top, bottom = 83, 15
        step = (top-bottom)/len(values)
        for n, pitch in enumerate(values):
            yy = top-n*step
            kg.stripes(im,float(pitch), 19, 132, yy-step+.6, yy)
            kg.label(im,f'{pitch:.3f}',8,yy-step+.8,1.9)
        kg.ruler(im,24,9,100)
        kg.ruler(im,138,14,60,True)
        kg.label(im,'100 mm',126,8.1,1.8)
        kg.label(im,'60 mm',138,76,1.8,'ms')
        path=out/'calibration'/f'HAGAKI-CAL-{name}.jpg'
        kg.save(im,path); pdf(path,path.with_suffix('.pdf'))
        # Verify JPEG optical period in every ladder row.
        a=np.asarray(Image.open(path)).astype(float)
        x=kg.columns(); keep=(x+kg.PW/2>21)&(x+kg.PW/2<130)
        for n,pitch in enumerate(values):
            y=top-n*step-(step-.6)/2
            row=a[kg.SIZE[1]-round(y/kg.PX),keep]
            red=np.exp(-((row-kg.COLOURS[0])**2).sum(1)/5000)
            trials=np.arange(pitch-.004,pitch+.0041,.0002)
            found=max(trials,key=lambda v:abs(np.sum((red-red.mean())*np.exp(-2j*np.pi*x[keep]/v))))
            assert abs(found-pitch)<.0012,(name,pitch,found)

def render_full(source, i, bare=False):
    """Recompose the clean frame at the exact postcard size, removing the decorative card border.
    Only the scene artwork changes size; optical stripes are generated afterwards.
    """
    if isinstance(source,tuple):
        a=np.asarray(Image.open(source[i]).convert('RGB')).copy()
        yy,xx=np.where((a<245).any(2))
        a=a[yy.min():yy.max()+1,xx.min():xx.max()+1].copy()
        # The saved cat image has rounded corners on white. Extend its original
        # background in the corner regions, not the white eye/spot details.
        h,w=a.shape[:2]
        bg=a[0,w//2].copy()
        for ys,xs in [(slice(0,72),slice(0,72)),(slice(0,72),slice(-72,None)),
                      (slice(-72,None),slice(0,72)),(slice(-72,None),slice(-72,None))]:
            corner=a[ys,xs]; white=np.all(corner>245,axis=2); corner[white]=bg
        return np.array(Image.fromarray(a).resize(kg.SIZE,Image.Resampling.LANCZOS))
    buf=io.BytesIO()
    c=Canvas(buf,pagesize=(kg.PW*mm,kg.PH*mm),invariant=1)
    c.scale(kg.PW/139*mm,kg.PH/99*mm)
    c.translate(-3,-3)
    def square_ground(cv,col):
        path=cv.beginPath(); path.rect(3,3,139,99); cv.clipPath(path,stroke=0)
        kg.art.box(cv,0,0,kg.W,kg.H,col)
    old=kg.art.ground,kg.remake.ground,kg.art.phase_strip
    try:
        kg.art.ground=kg.remake.ground=square_ground
        if bare: kg.art.phase_strip=lambda cv,k:None
        c.saveState(); kg.CARDS[source][3](c,i); c.restoreState()
    finally:
        kg.art.ground,kg.remake.ground,kg.art.phase_strip=old
    c.showPage(); c.save()
    with pymupdf.open(stream=buf.getvalue(),filetype='pdf') as doc:
        pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(kg.DPI/72,kg.DPI/72),alpha=False)
    assert (pix.width,pix.height)==kg.SIZE
    return np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3).copy()

def build_card(c,out,scale,full_bleed=False):
    no,slug,title,tilted,source=c
    pitch,opening=kg.P/scale,kg.OPEN/scale
    shrink=K/scale
    # Render exact same scene source at postcard artwork size, then generate new optical columns.
    frames=[render_full(source,i) if full_bleed else kg.render(source,i,shrink) for i in range(3)]
    printed=kg.interlace(frames,pitch)
    image=Image.fromarray(printed)
    angle=math.degrees(math.atan(kg.P/(kg.PH*scale if full_bleed else kg.H*K))) if tilted else 0
    # Put a small identification in the outer white margin, clear of artwork.
    if not full_bleed: kg.label(image,f'{no} {title}'+(f'  斜膜 {angle:.2f}°' if tilted else ''),10,5.8,2.0)
    path=out/'raster'/f'HAGAKI-R-{no}-{slug}.jpg'
    kg.save(image,path)
    back=np.array(Image.open(path))
    # Exclude caption below artwork; independent optical checks on every generated frame.
    top=0 if full_bleed else int(8/kg.PX); bottom=kg.SIZE[1]-top
    clean=[f.copy() for f in frames]; masked=back.copy()
    for f in clean+[masked]:
        if top: f[:top]=255; f[bottom:]=255
    found,phase,agree=kg.decode(masked,clean,pitch)
    assert abs(found-pitch)<=.0015 and abs(phase)<=.06,(no,found,phase)
    errors=[]; wrong=[]
    for i in range(3):
        m=kg.slit(i*pitch/3,pitch,opening)[top:bottom]
        errors.append(float(np.abs(back[top:bottom].astype(np.int16)-frames[i][top:bottom])[m].mean()))
        wrong.append(float(np.abs(back[top:bottom].astype(np.int16)-frames[(i+1)%3][top:bottom])[m].mean()))
    assert max(errors)<2.5 and min(w-e for e,w in zip(errors,wrong))>1,(no,errors,wrong)
    static_path=out/'static'/f'HAGAKI-S-{no}-{slug}.jpg'
    still=render_full(source,kg.KEY.get(no,0),bare=True) if full_bleed else kg.render(source,kg.KEY.get(no,0),K,bare=True)
    kg.save(Image.fromarray(still),static_path)
    for file in (path,static_path):
        with Image.open(file) as im:
            assert im.size==kg.SIZE and im.info['icc_profile']==kg.srgb_profile()
    return dict(no=no,title=title,raster=path.name,static=static_path.name,decoded_pitch_mm=round(found,4),phase_mm=round(phase,3),agreement=round(agree,4),errors=errors,wrong_errors=wrong,tilt_degrees=round(angle,3))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--ruler-mm',type=float,default=100)
    ap.add_argument('--only')
    ap.add_argument('--full-bleed',action='store_true')
    args=ap.parse_args()
    scale=args.ruler_mm/100
    if not .85<=scale<=1.08: raise ValueError('check ruler and printer settings')
    out=args.out
    for sub in ('calibration','raster','static'): (out/sub).mkdir(parents=True,exist_ok=True)
    calibration(out,scale)
    cards = kg.card_list(kg.HERE.parent/'plans')
    if args.only: cards=[c for c in cards if c[0] in args.only.split(',')]
    results=[]
    for c in cards:
        result=build_card(c,out,scale,args.full_bleed); results.append(result); print('verified',result['no'],result['title'],flush=True)
        if result['no']=='28':
            path=out/'raster'/result['raster']; pdf(path,path.with_suffix('.pdf'))
    files={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.suffix in ('.jpg','.pdf')}
    (out/'report.json').write_text(json.dumps(dict(paper_mm=kg.PAPER,pixels=kg.SIZE,dpi=300,film_pitch_mm=kg.P,print_scale=scale,file_pitch_mm=kg.P/scale,art_scale=None if args.full_bleed else K,full_bleed=args.full_bleed,cards=results,sha256=files,physical_verification=False),ensure_ascii=False,indent=2))
if __name__=='__main__': main()
