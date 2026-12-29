"""Registered frame-centre comparisons for the local editor, no network access."""
import base64
import io
import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .optics import artwork, coordinates, expression, motions, settings


def candidates(s):
    """All suggestions keep physical dimensions, interaction and frame count."""
    yield "当前", {}
    if s["mode"] == "fixed":
        for i in (0, -1, 1, -2, 2):
            shift = round(s["pitch"]*i/6, 5)
            if abs(shift-s["artShift"]) > .0001:
                label = "原始构图" if not i else f"全组{'左' if i<0 else '右'}移 {abs(shift):.3f} mm"
                yield label, {"artShift": shift}
        return
    kinds = motions(s["mode"])
    for j,kind in enumerate(kinds):
        pitch, opening, angle = (("secondPitch","secondOpening","secondAngle") if j
                                 else ("pitch","opening","angle"))
        prefix = "换组" if j else "切帧"
        count = 2 if j else s["count"]
        if kind == "rotate":
            for value in (12,24,36):
                if value != s["cycles"]:
                    yield f"转盘 {value} 周期", {"cycles":value}
        else:
            for width in (.8, 1.2, .6 if not j else 2.0):
                p = round(count*width, 4)
                if p == s[pitch]:
                    continue
                gap = math.floor(p*s[opening]/s[pitch]*10000+1e-8)/10000
                patch = {pitch:p, opening:gap}
                try:
                    settings({**s, **patch})
                except ValueError:
                    continue
                yield f"{prefix}周期 {p:g} · 开口 {gap:g} mm", patch
            new_angle = 90 if abs(s[angle]) < 45 or abs(s[angle]) > 135 else 0
            yield f"{prefix}方向 {new_angle:g}°", {angle:new_angle}
        # Leave a 10% strip margin per side in this candidate.
        gap = math.floor(.8*s[pitch]/count*10000)/10000
        if .1 <= gap <= s[pitch]/count and abs(gap-s[opening])>.001:
            yield f"{prefix}开口 {gap:g} mm", {opening:gap}


@lru_cache(maxsize=1)
def engine():
    path = Path(os.getenv("PAPER_MOTION_VGG", ".models/pmk-vgg19.h5"))
    if not path.is_file():
        return None
    try:
        from . import perceptual as p
        device = "mps" if p.torch.backends.mps.is_available() else "cpu"
        if device == "cpu":
            p.torch.set_num_threads(min(4,p.torch.get_num_threads()))
        return p, p.network(path,device),device
    except (ImportError, OSError, ValueError, RuntimeError):
        return None


def measure(pairs):
    """Evaluate the same five feature layers as the paper at editor resolution."""
    model = engine()
    if model is None:
        # Standalone installation without optional ML packages.
        return [(float(np.mean(((a.astype(float)-b)/255)**2)),None,None) for a,b in pairs]
    p,net,device = model
    results=[]
    with p.torch.inference_mode():
        for i in range(0,len(pairs),3):
            batch=pairs[i:i+3]
            tensor=np.stack([img for pair in batch for img in pair])
            terms=[(layer[::2]-layer[1::2]).square().mean((1,2,3))
                   for layer in p.features(net,tensor,device,192)]
            loss=p.torch.stack(terms).sum(0).cpu().tolist()
            results.extend((float(mse),float(ssim),vgg) for (mse,ssim),vgg in
                           zip((p.similarity(a,b) for a,b in batch),loss))
    return results


def apertures(s, size):
    """Evaluate each stop in print coordinates, compensating only the view plane."""
    nx,ny=size
    w,h=s["width"],s["height"]
    x=((np.arange(nx)+.5)/nx-.5)*w
    y=((np.arange(ny)[:,None]+.5)/ny-.5)*h
    kinds=motions(s["mode"])
    support=np.ones((ny,nx),bool)
    if "rotate" in kinds:
        r=np.hypot(x,y)
        support=(r>=3)&(r<=min(w,h)/2-1)
    masks=[]
    for j,kind in enumerate(kinds):
        scale=1+s["gap"]/s["distance"] if kind=="view" else 1
        pitch=s["secondPitch" if j else "pitch"]
        opening=s["secondOpening" if j else "opening"]
        angle=math.radians(s["secondAngle" if j else "angle"])
        curve=expression(s["secondFormula" if j else "formula"])
        phase=coordinates(s,x/scale,y/scale,curve,j)
        # Fractional opening coverage along the axis of movement.
        pixel=max(w/nx,h/ny)/scale/pitch
        if kind=="rotate":
            pixel=max(w/nx,h/ny)*s["cycles"]/(2*np.pi*np.maximum(r,3))
        count=2 if j else s["count"]
        axis=[]
        for i in range(count):
            dist=np.abs((phase-i/count+.5)%1-.5)
            alpha=np.clip((opening/pitch*.5-dist)/pixel+.5,0,1)
            if kind!="rotate":
                shift=pitch*i/count
                alpha *= ((abs(x/scale-shift*math.cos(angle))<=w/2) &
                          (abs(y/scale-shift*math.sin(angle))<=h/2))
            axis.append(alpha.astype(np.float32))
        masks.append(axis)
    for selector in masks[1] if len(masks)>1 else [1]:
        for primary in masks[0]:
            yield primary*selector*support,support


def thumbnail(im):
    stream=io.BytesIO()
    im.save(stream,"JPEG",quality=90)
    return "data:image/jpeg;base64,"+base64.b64encode(stream.getvalue()).decode()


def diagnostic(target, through, aperture, support, s):
    """Estimate local detail loss after removing average light reduction."""
    radius=max(2,round(target.width/s["width"]*s["pitch"]*.55))
    def blur(image):
        return np.asarray(image.filter(ImageFilter.BoxBlur(radius)),dtype=np.float32)
    density=blur(Image.fromarray((aperture*255).round().astype(np.uint8)))
    restored=blur(through)*255/np.maximum(density,1)
    original=blur(target)
    valid=support & (density>1)
    delta=np.where(valid,abs(restored-original)/255,0)
    # 8 × 6 equal tiles, including the right and bottom edges.
    tiles=np.asarray(Image.fromarray(delta).resize((8,6),Image.Resampling.BOX))
    j,i=np.unravel_index(tiles.argmax(),tiles.shape)
    peak=float(tiles[j,i])
    frame=target.resize((320,round(320*target.height/target.width)),Image.Resampling.LANCZOS).convert("RGB")
    x0,y0=i*40,round(j*frame.height/6)
    box=(int(x0),int(y0),int(x0+39),int(round((j+1)*frame.height/6)-1))
    lost=float(1-valid.sum()/max(1,support.sum()))
    label=(("左上","上方","右上"),("左侧","中央","右侧"),("左下","下方","右下"))[j//2][min(2,i*3//8)]
    u,v=int(i*target.width/8),int(j*target.height/6)
    region=np.s_[v:v+target.height//6,u:u+target.width//8]
    # Show two equally filtered crops, suppressing brightness differences.
    left=original[region]
    right=np.where(valid[region],restored[region],0)
    crop=Image.fromarray(np.clip(np.hstack([left,right]),0,255).astype("uint8"))
    crop=crop.resize((320,146),Image.Resampling.BILINEAR)
    ImageDraw.Draw(crop).line((159,0,159,146),fill=255,width=3)
    local=np.asarray(target,dtype=np.float32)[region]
    across=float(abs(np.diff(local,axis=1)).mean())
    down=float(abs(np.diff(local,axis=0)).mean())
    span=float(local.max()-local.min())
    detail="vertical" if across>1.25*down else "horizontal" if down>1.25*across else "mixed"
    if peak>=.05:
        ImageDraw.Draw(frame).rectangle(box,outline="#f5401a",width=3)
    return dict(peak=peak,mean=float(delta[support].mean()),blind=lost,
                region=label,thumb=thumbnail(frame),crop=thumbnail(crop),detail=detail,span=span)


def compare(s,images):
    size=(round(s["width"]*7),round(s["height"]*7))
    small=tuple(round(v*400/max(size)) for v in size)
    samples=[np.asarray(artwork(im,small,s).convert("L"),dtype=float) for im in images]
    # Compare within groups only. A static hold can be intentional.
    repeated=[]
    for i,src in enumerate(samples):
        before=i-1 if i%s["count"] else i+s["count"]-1
        repeated.append(bool(np.array_equal(src,samples[before])))
    options=[]
    for label,patch in candidates(s):
        config=settings({**s,**patch})
        pairs=[]
        details=[]
        for im,(alpha,support) in zip(images,apertures(config,size),strict=True):
            target=artwork(im,size,config).convert("L")
            ink=np.asarray(target)
            through=Image.fromarray((ink*alpha).round().astype(np.uint8))
            target=Image.fromarray(ink*support)
            d=diagnostic(target,through,alpha,support,config)
            d["covered"]=thumbnail(through.resize((320,round(320*size[1]/size[0])),Image.Resampling.BOX))
            details.append(d)
            pairs.append(tuple(np.asarray(pic.resize(small,Image.Resampling.BOX)) for pic in (target,through)))
        for d,(mse,ssim,vgg) in zip(details,measure(pairs)):
            d.update(mse=mse,ssim=ssim,vgg=vgg)
            d["loss"]=d["mean"]+.45*d["peak"]+d["blind"]+.12*mse
            if vgg is not None:
                d["loss"]+=.12*(1-ssim)+.04*math.log1p(vgg/1e6)
        avg=lambda key:float(np.mean([d[key] for d in details]))
        loss=.7*avg("loss")+.3*max(d["loss"] for d in details)
        options.append(dict(label=label,patch=patch,loss=loss,frames=details,
                            mse=avg("mse"),ssim=avg("ssim") if details[0]["ssim"] is not None else None,
                            vgg=avg("vgg") if details[0]["vgg"] is not None else None))
    best=min(range(len(options)),key=lambda i:options[i]["loss"])
    gain=1-options[best]["loss"]/max(options[0]["loss"],1e-9)
    if gain<.02 or options[0]["loss"]<1e-8:
        best=0
    return dict(options=options,repeated=repeated,best=best,gain=gain if best else 0,full=options[0]["vgg"] is not None)
