"""Feed screen frames: the part of each video frame the phone shows, fitted to the screen's video area
(880 x 1746 at 2x, from the top), black below it, the feed's interface layer on top.

Usage: python3 -I screen_frames.py <frames dir> <x0> <y0> <x1> <y1> <overlay rgba png> <out dir>
x0..y1: the video-frame box (px, may be fractional) that fills the screen's video area.
"""
import glob
import os
import sys

from PIL import Image

src, (x0, y0, x1, y1), ov_path, out = sys.argv[1], map(float, sys.argv[2:6]), sys.argv[6], sys.argv[7]
os.makedirs(out, exist_ok=True)
ov = Image.open(ov_path).convert('RGBA')
VW, VH = 880, 1746
n = 0
for p in sorted(glob.glob(os.path.join(src, '*.png'))):
    fr = Image.open(p).convert('RGB')
    vid = fr.resize((VW, VH), Image.LANCZOS, box=(x0, y0, x1, y1))
    scr = Image.new('RGBA', ov.size, (0, 0, 0, 255))
    scr.paste(vid, (0, 0))
    scr.alpha_composite(ov)
    scr.convert('RGB').save(os.path.join(out, os.path.basename(p)), compress_level=1)
    n += 1
print(f'{n} screen frames -> {out}')
