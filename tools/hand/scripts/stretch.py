"""Widens a take and its cut-out by the same factor, so the generated phone gets a real
iPhone 16 Pro's screen proportions and app screens go in without being squeezed.

Usage: python3 -I stretch.py <take.png> <matte.png> <factor> <out-take.png> <out-matte.png>
The cut-out is resized premultiplied (RGBa), so its soft edge never picks up a halo.
"""
import sys

from PIL import Image

take_path, matte_path, k, out_take, out_matte = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4], sys.argv[5]
take = Image.open(take_path).convert("RGB")
W, H = take.size
NW = round(W * k)
take.resize((NW, H), Image.LANCZOS).save(out_take)
matte = Image.open(matte_path).convert("RGBA").convert("RGBa").resize((NW, H), Image.BICUBIC).convert("RGBA")
matte.save(out_matte)
print(f"{W}x{H} -> {NW}x{H} (x{NW / W:.5f})")
