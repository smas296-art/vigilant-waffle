"""Width and height from an aspect ratio and a megapixel dial: the sizes ComfyUI's Resolution Selector gives with
Multiple 32 (comfy_extras/nodes_resolution.py), with its ratio names. One megapixel is 1024x1024 pixels. 0.4 is a quick
draft (864x480 at 16:9). At the top of the dial, 1.0, the widescreen ratio gives H3's documented native 1344x768 (the
Resolution Selector's own sum gives 1376x768 there): my choice, so the top of the dial is the size H3 was trained at."""
import math

RATIOS = ["16:9 (Widescreen)", "9:16 (Portrait Widescreen)", "1:1 (Square)", "4:3 (Standard)", "3:4 (Portrait Standard)",
          "3:2 (Photo)", "2:3 (Portrait Photo)", "21:9 (Ultrawide)"]
MP_MIN, MP_MAX, MP_DEFAULT, MP_STEP = 0.1, 1.0, 0.4, 0.1
NATIVE = {(16, 9): (1344, 768)}  # the documented native size


def ratio(text):
    """'16:9 (Widescreen)' or '16:9' -> (16, 9); anything else is widescreen."""
    head = str(text).split(" ")[0]
    try:
        w, h = (int(n) for n in head.split(":"))
        return (w, h) if w > 0 and h > 0 else (16, 9)
    except ValueError:
        return 16, 9


def mp_size(aspect, mp):
    """ResolutionSelector.execute with multiple 32: the same steps, and Python's round()."""
    w, h = ratio(aspect)
    try:
        mp = float(mp)
    except (TypeError, ValueError):
        mp = MP_DEFAULT
    mp = min(MP_MAX, max(MP_MIN, mp))
    if mp >= MP_MAX and (w, h) in NATIVE:
        return NATIVE[w, h]
    scale = math.sqrt(mp * 1024 * 1024 / (w * h))
    return max(32, round(w * scale / 32) * 32), max(32, round(h * scale / 32) * 32)
