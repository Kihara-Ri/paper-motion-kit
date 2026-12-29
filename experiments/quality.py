"""Controlled reimplementation of FabObscura §8; no assets downloaded by this script."""
import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SIZE = 600
COORD = np.arange(SIZE, dtype=np.float64) + .5 - SIZE/2


import sys
sys.path.insert(0, str(ROOT))
from papermotion.perceptual import network, features, similarity


def scores(net, originals, renders, device, side):
    # One target at a time keeps peak unified memory independent of dataset size.
    for i in range(len(originals)):
        ref = list(features(net, originals[i:i+1], device, side))
        group = [r for r in renders if r[1]==i]
        for start in range(0,len(group),3):
            batch = group[start:start+3]
            imgs = np.stack([r[2] for r in batch])
            values, sizes = [], []
            for x,y in zip(features(net,imgs,device,side),ref):
                values.append((x-y).square().mean((1,2,3)))
                sizes.append(y.numel())
            loss=torch.stack(values,1).cpu().numpy()
            for (params,idx,img), row in zip(batch,loss):
                mse,ssim = similarity(originals[idx],img)
                yield [*params,idx,mse,ssim,float(row.sum()),float(row@np.array(sizes)),*row]
        del ref


def ray_map(rows,cols,spacing,index,distance=20,gap=.25,correct=True):
    """Evaluate at front pixel centres. Continuous back-plane bands, nearest texels."""
    scale=1+gap/distance
    def axis(n,i):
        if n==1:
            return np.ones(SIZE,bool), np.zeros(SIZE,int), np.floor(scale*COORD+SIZE/2).astype(int)
        # Negative eye travel projects the ray toward positive back-plane indices.
        eye = -i*spacing*(distance+gap)/gap if i else 0
        rear = scale*COORD-eye*gap/distance
        q = (rear/(scale if correct else 1))/spacing
        # Use the same tie convention at exact band boundaries on both planes.
        offset = .5/spacing if spacing%2==0 else 0.
        clear = np.floor(COORD/spacing+offset+1e-9).astype(int)%n==0
        source = np.floor(q+offset+1e-9).astype(int)%n
        return clear,source,np.floor(rear+SIZE/2).astype(int)
    ay,iy,y = axis(rows,index//cols)
    ax,ix,x = axis(cols,index%cols)
    visible = np.outer(ay & (y>=0) & (y<SIZE),ax & (x>=0) & (x<SIZE))
    ids = iy[:,None]*cols+ix
    yy,xx = np.nonzero(visible)
    return yy,xx,ids[yy,xx],y[yy],x[xx]


def render(stack,geom):
    yy,xx,ids,y,x=geom
    frame=np.zeros_like(stack[0])
    frame[yy,xx]=stack[ids,y,x]
    return frame


def animation(k):
    # 15 deterministic motion studies: different counts, orbits and silhouettes.
    frames=[]
    for t in range(9):
        im=Image.new("L",(600,600),245)
        draw=ImageDraw.Draw(im)
        for j in range(3+k%5):
            q=(j/(3+k%5)+t/9)*math.tau
            r=140+53*math.cos(q*(k%3+1)+k)
            x,y=300+r*math.cos(q),300+r*math.sin(q)
            size=35+8*(k%6)+16*math.sin(q)
            box=(x-size,y-size,x+size,y+size)
            color=(30+27*j)%175
            if k//5==0:
                draw.ellipse(box,fill=color)
            elif k//5==1:
                draw.rounded_rectangle(box,radius=12,fill=color)
            else:
                draw.regular_polygon((x,y,size),3+k%5,rotation=40*t,fill=color)
        draw.ellipse((252,252,348,348),fill=20+k*7)
        frames.append(np.asarray(im))
    return np.stack(frames)


def datasets(folder):
    for filename, digest in {
        "pmk-fa.ttf":"d2f0593540b0e33ba6de255a54f272d466e31144806956bea8cfdbf7edffc9bd",
        "pmk-icons.json":"a3a705d0e03c4fbdf1a61aece3d8fd462024b33794187ef7ee2a0764439170eb"
    }.items():
        if hashlib.sha256((folder/filename).read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Unexpected Font Awesome Free 6.7.2 file {filename}")
    icons=json.loads((folder/"pmk-icons.json").read_text())
    font=ImageFont.truetype(folder/"pmk-fa.ttf",480)
    pool=sorted(k for k,v in icons.items() if "solid" in v.get("free",[]))
    rng=np.random.default_rng(2025)
    pool=rng.permutation(pool)[:1000]
    for k in range(15):
        yield f"motion{k:02}",animation(k),[]
        group=pool[k::15][:9].tolist()
        ims=[]
        for name in group:
            im=Image.new("L",(600,600),255)
            ImageDraw.Draw(im).text((300,300),chr(int(icons[name]["unicode"],16)),font=font,anchor="mm",fill=0)
            ims.append(np.asarray(im.point(lambda c:255 if c>127 else 0)))
        yield f"icons{k:02}",np.stack(ims),group


def cases():
    for spacing in range(1,11):
        for layout in [(4,1),(2,2)]:
            yield (*layout,spacing,20,.25,True)
    yield (3,3,3,20,.25,True)
    for distance in (10,20,40):
        for gap in (.125,.25,.5):
            for correct in (False,True):
                if (distance,gap,correct)!=(20,.25,True):
                    yield (2,2,3,distance,gap,correct)


@torch.inference_mode()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--assets",type=Path,required=True)
    ap.add_argument("--side",type=int,default=600)
    ap.add_argument("--out",type=Path,default=ROOT/"output/quality")
    ap.add_argument("--device",default="mps" if torch.backends.mps.is_available() else "cpu")
    ap.add_argument("--resume",action="store_true")
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    net=network(args.assets/"pmk-vgg19.h5",args.device)
    print(torch.__version__,args.device,args.side)
    start=time.time()
    for name,stack,names in datasets(args.assets):
        out=args.out/(name+".csv")
        if args.resume and out.exists() and out.with_suffix(".json").is_file():
            previous=json.loads(out.with_suffix(".json").read_text())
            if previous["side"]!=args.side or previous["sha256"]!=hashlib.sha256(stack).hexdigest():
                raise ValueError("Cannot resume with different images or VGG resolution")
            continue
        samples=[(p,i,render(stack,ray_map(*p[:3],i,*p[3:]))) for p in cases() for i in range(p[0]*p[1])]
        with out.with_suffix(".tmp").open("w") as f:
            w=csv.writer(f)
            w.writerow("rows cols spacing distance gap corrected frame mse ssim vgg vgg_sum l0 l5 l10 l19 l28".split())
            for j,row in enumerate(scores(net,stack,samples,args.device,args.side)):
                w.writerow(row)
                if j==3: print(name,round(time.time()-start,1))
        out.with_suffix(".tmp").replace(out)
        (args.out/(name+".json")).write_text(json.dumps(dict(icons=names,side=args.side,sha256=hashlib.sha256(stack).hexdigest())))
        if args.device=="mps": torch.mps.empty_cache()
        print(name,len(samples),round(time.time()-start,1))


if __name__=="__main__":
    main()
