"""Original bird-in-the-print scene with the rotating six-leaf lens."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'catch' / 'original-framing'))
sys.path.insert(0, str(HERE.parent / 'loop'))
from loop import six_leaf_lens
from framing import capture, run


def instant_shutter(canvas, frame):
    capture(canvas, frame)
    canvas.saveState()
    canvas.translate(52, 40)
    canvas.scale(14/18, 14/18)
    six_leaf_lens(canvas, frame)
    canvas.restoreState()


if __name__ == '__main__':
    run(instant_shutter, HERE)
