"""Check shipped examples, committed dimensions and legacy phase registration.
The layer images are not in the repository. Build them first, for example:
  python -m papermotion build examples/studio/wave.json --out output/studio/wave
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pymupdf as fitz
from reportlab.lib.units import mm

root=Path(__file__).resolve().parents[1]
physical=root/"output/grid-145/physical"
sys.path.insert(0,str(physical))
from check import pattern

with fitz.open(physical/"journey/journey-A4.pdf") as previous:
    clips=pattern.findall(previous[0].read_contents())[:3]
assert len(clips)==3
for example,pages in [("grid-145",1),("wave",2),("spiral",2),("view",2),("nested",3),("rotate-view",3),("view-rotate",3)]:
    folder=root/"output/studio"/example
    manifest=json.loads((folder/"manifest.json").read_text())
    for file,digest in manifest["output_sha256"].items():
        assert hashlib.sha256((folder/file).read_bytes()).hexdigest()==digest
    with fitz.open(folder/"studio-A4.pdf") as a,fitz.open(folder/"studio-2L.pdf") as b:
        assert len(a)==len(b)==pages
        for left,right in zip(a,b):
            assert np.allclose(np.array(left.rect)[2:]/mm,[210,297],atol=.001)
            assert np.allclose(np.array(right.rect)[2:]/mm,[178,127],atol=.001)
            if example=="grid-145":
                assert pattern.findall(left.read_contents())==clips*2
                assert pattern.findall(right.read_contents())==clips
            def images(page):
                return [im["digest"] for im in page.get_image_info(hashes=True)]
            assert images(left)==images(right)*2 and images(right)
    print(example,pages,"OK")
