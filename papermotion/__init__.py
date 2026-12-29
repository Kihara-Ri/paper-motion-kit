"""Paper Motion Kit: physical-profile driven pull-card rendering."""

from .core import Profile, barrier_mask, interlace, normalize_frames, prepare_front, simulate, union_alpha_bbox

__all__ = ["Profile", "barrier_mask", "interlace", "normalize_frames", "prepare_front", "simulate", "union_alpha_bbox"]
__version__ = "0.2.0"
