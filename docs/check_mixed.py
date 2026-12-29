"""Trace rays from printed pixel centres to both masks, independent of the encoder.
The layer images are not in the repository. Build them first, for example:
  python -m papermotion build examples/studio/wave.json --out output/studio/wave
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def decode(s, layers, group, frame, stride=1):
    nx,ny=layers['interlaced'].size
    w,h=s["width"],s["height"]
    # Restrict diagnostics to the common interior, avoiding hub and film edges.
    y,x=np.mgrid[:ny:stride,:nx:stride]
    x=(x+.5)*w/nx-w/2
    y=(y+.5)*h/ny-h/2
    radius=np.hypot(x,y)
    valid=(radius>0.18*min(w,h))&(radius<0.42*min(w,h))
    for j,kind in enumerate(s["mode"].split("-")):
        steps=group/2 if j else frame/s["count"]
        if kind=="rotate":
            theta=-2*np.pi*steps/s["cycles"]
            u=x*np.cos(theta)-y*np.sin(theta)
            v=y*np.cos(theta)+x*np.sin(theta)
        else:
            angle=np.radians(s["secondAngle" if j else "angle"])
            distance=steps*s["secondPitch" if j else "pitch"]
            if kind=="view":
                # Intersect the eye-to-print segment with the fixed front plane.
                ratio=s["distance"]/(s["distance"]+s["gap"])
                eye=-distance*(s["distance"]+s["gap"])/s["gap"]
                u=x*ratio+eye*(1-ratio)*np.cos(angle)
                v=y*ratio+eye*(1-ratio)*np.sin(angle)
            else:
                u=x-distance*np.cos(angle)
                v=y-distance*np.sin(angle)
        ix=np.floor((u/w+.5)*nx).astype(int)
        iy=np.floor((v/h+.5)*ny).astype(int)
        valid &= (ix>=0)&(ix<nx)&(iy>=0)&(iy<ny)
        alpha=np.asarray(layers[f"mask{j+1}"].getchannel("A"))
        valid &= alpha[iy.clip(0,ny-1),ix.clip(0,nx-1)]==0
    return valid


def measure(path):
    from PIL import ImageOps
    s=json.loads((path/"studio.json").read_text())["settings"]
    layers={name:Image.open(path/(name+".png")) for name in ("interlaced","mask1","mask2")}
    # Compare final PNG values against the registered inputs, independently fit.
    size=layers["interlaced"].size
    ink=np.asarray(layers["interlaced"])[::4,::4]
    results=[]
    for group in range(2):
        for i in range(s["count"]):
            source=Image.open(path/f"source-{group*s['count']+i:02}.png")
            fit=ImageOps.contain(source.convert("RGBA"),size,Image.Resampling.LANCZOS)
            target=Image.new("RGB",size,"white")
            target.paste(fit,tuple((a-b)//2 for a,b in zip(size,fit.size)),fit)
            valid=decode(s,layers,group,i,4)
            err=np.abs(ink[valid].astype(float)-np.asarray(target)[::4,::4][valid])
            assert valid.sum()>1000 and err.mean()<1
            results.append(dict(group=group,frame=i,visible=int(valid.sum()),mae=float(err.mean())))
    return results


if __name__=="__main__":
    data={mode:measure(ROOT/"output/studio"/mode) for mode in ("rotate-view","view-rotate")}
    (ROOT/"output/studio/mixed-check.json").write_text(json.dumps(data,indent=2))
    print(data)
