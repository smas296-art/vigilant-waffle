"""Width and height from a shape and a megapixel dial: the sizes ComfyUI's Resolution Selector gives with Multiple 32
(comfy_extras/nodes_resolution.py, v0.47.0), which is what the H3 guide asks for. One megapixel is 1024x1024 pixels.
0.4 is a quick draft (864x480 at 16:9); 0.98 is the native 1344x768."""
import math

SHAPES = ["16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3", "21:9"]
MP_MIN, MP_MAX, MP_DEFAULT = 0.1, 2.0, 0.4
NATIVE = 1344 * 768  # the documented native size; above it H3 is past what it was trained at


def mp_size(shape, mp):
    """ResolutionSelector.execute with multiple 32: the same steps, and Python's round()."""
    w, h = (int(n) for n in (shape if shape in SHAPES else "16:9").split(":"))
    mp = min(MP_MAX, max(MP_MIN, float(mp)))
    scale = math.sqrt(mp * 1024 * 1024 / (w * h))
    return max(32, round(w * scale / 32) * 32), max(32, round(h * scale / 32) * 32)
