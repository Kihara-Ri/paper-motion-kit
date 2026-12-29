"""Rebuild the two qualitative perspective comparisons (FabObscura Figs. 24–25)."""
import csv
import json
import numpy as np
from PIL import Image, ImageOps
from quality import ROOT, SIZE, ray_map, render, similarity

ASSETS=ROOT/"papermotion/studio"
OUT=ROOT/"output/quality"


def main():
    # Four distinct motifs let us see exactly where the neighbouring frame leaks.
    stack=np.stack([np.asarray(ImageOps.fit(Image.open(ASSETS/(name+"0.png")).convert("L"),
                                         (SIZE,SIZE),method=Image.Resampling.LANCZOS))
                    for name in ("train","whale","snow","sumo")])
    panels=[]
    with (OUT/"perspective.csv").open("w") as f:
        writer=csv.writer(f)
        writer.writerow("distance_inches gap_inches corrected frame wrong_source_fraction mse ssim".split())
        for d,g in ((80,.25),(20,.25),(80,.2),(80,5)):
            pair=[]
            for corrected in (False,True):
                errors=[]
                for i in range(4):
                    geom=ray_map(2,2,3,i,d,g,corrected)
                    image=render(stack,geom)
                    errors.append(float(np.mean(geom[2]!=i)))
                    writer.writerow([d,g,corrected,i,errors[-1],*similarity(stack[i],image)])
                    if i==0:
                        # Raw 1:1 crop from the same top right location in all conditions.
                        pair.append(image[36:236,360:560])
                print(d,g,corrected,round(np.mean(errors),5))
                if corrected:
                    assert max(errors)==0
            panels.append(np.vstack(pair))
    Image.fromarray(np.hstack(panels)).save(ROOT/"docs/perspective.png")


if __name__=="__main__":
    main()
