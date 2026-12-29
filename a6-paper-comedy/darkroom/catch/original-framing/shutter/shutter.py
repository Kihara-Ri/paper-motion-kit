"""The original bird portrait with a visible three-position leaf shutter."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from framing import capture, run
from darkroom import box, ellipse, fill, INK, CORAL


def exposure(c, frame):
    capture(c, frame)
    # Press down into the top plate at the middle stop.
    box(c, 66, 57.5, 7.5, 1.8 if frame == 1 else 3.8, INK, .8)
    box(c, 66.7, 58.4 if frame == 1 else 60.4, 6.1, .9, CORAL, .4)
    if frame != 1:
        return

    # The cyan rim stays in place while five overlapping metal leaves cover the glass.
    c.saveState()
    c.translate(52, 40)
    radius = 9
    ellipse(c, 0, 0, radius, radius, '#90B5BF')
    disk = c.beginPath()
    disk.circle(0, 0, radius)
    c.clipPath(disk, stroke=0)
    for shade in ['#D0DBD2', '#7894A2', '#ACC5C4', '#688797', '#A7BBBA']:
        blade = c.beginPath()
        blade.moveTo(0, 0)
        blade.curveTo(2.5, 0, 7.0, 3.2, 11, 0)
        blade.lineTo(12, 10)
        blade.lineTo(3.3992, 10.4616)
        blade.curveTo(3.3992-3.0434, 10.4616-2.8151, .7725, 2.3776, 0, 0)
        blade.close()
        fill(c, shade)
        c.drawPath(blade, fill=1, stroke=0)
        c.rotate(72)
    c.restoreState()


if __name__ == '__main__':
    run(exposure, HERE)
