"""Places a make_hand cut-out on a transparent canvas the size of a Figma frame, scaled and moved
so its screen lands exactly on a given box (the box the old picture's screen had).

Usage: python3 -I place.py <cutout.png> <cutout.json> <out.png> <frame_w> <frame_h>
                            <screen_cx> <screen_top> <screen_bottom> [density]
All box numbers are Figma px; density is canvas px per Figma px (default 2).
Prints the needed frame width (where the hand ends on the right) and the screen box it got.
"""
import json
import math
import sys

from PIL import Image

cut_path, info_path, out_path = sys.argv[1:4]
fw, fh, cx, top, bot = map(float, sys.argv[4:9])
dens = float(sys.argv[9]) if len(sys.argv) > 9 else 2.0
info = json.load(open(info_path))
q = info["quad"]                       # TL, TR, BR, BL in cut-out px
s_top = (q[0][1] + q[1][1]) / 2
s_bot = (q[2][1] + q[3][1]) / 2
s_cx = sum(p[0] for p in q) / 4
k = (bot - top) / (s_bot - s_top) * dens    # cut-out px -> canvas px

im = Image.open(cut_path).convert("RGBA")
im = im.convert("RGBa").resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).convert("RGBA")
ox = round(cx * dens - s_cx * k)
oy = round(top * dens - s_top * k)
canvas = Image.new("RGBA", (round(fw * dens), round(fh * dens)), (0, 0, 0, 0))
canvas.paste(im, (ox, oy))             # plain copy onto a clear canvas; clipped at the edges
canvas.save(out_path, optimize=True)

box = [[round((ox + x * k) / dens, 2), round((oy + y * k) / dens, 2)] for x, y in q]
print(json.dumps({
    "out": out_path, "canvas": canvas.size, "scale_figma_per_cut_px": round(k / dens, 5),
    "hand_left": round(ox / dens, 2), "hand_right": round((ox + im.width) / dens, 2),
    "hand_top": round(oy / dens, 2), "hand_bottom": round((oy + im.height) / dens, 2),
    "needed_frame_w": math.ceil((ox + im.width) / dens),
    "screen_box": box,
}))
