"""Video frames into the hand picture: make_hand.py's own measuring code, run once, then its screen
warp and place.py's placing for every frame in a folder. Given the same screen it makes the same
picture as make_hand.py + place.py (shade 0, scale 1, as the README runs them).

Usage: python3 -I hand_frames.py <make_hand.py> <take.png> <lifted.png> <frames dir> <out dir>
       <fade_frac> <frame_w> <frame_h> <screen_cx> <screen_top> <screen_bottom> <density>
"""
import glob
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

mh, take, lifted, frames_dir, out_dir = sys.argv[1:6]
fade_arg = sys.argv[6]
fw, fh, cx, top, bot, dens = map(float, sys.argv[7:13])
frames = sorted(glob.glob(os.path.join(frames_dir, '*.png')))
os.makedirs(out_dir, exist_ok=True)

# 1. make_hand.py's measuring part, unchanged (everything before its step 2)
code = open(mh).read()
head = code.split('# --- 2. The app screen, warped onto the quad')[0]
g = {'__name__': 'make_hand_measure'}
saved = sys.argv
sys.argv = ['make_hand.py', take, lifted, frames[0], os.devnull, '1', '0', fade_arg]
exec(compile(head, mh, 'exec'), g)
sys.argv = saved
TL, TR, BR, BL = g['TL'], g['TR'], g['BR'], g['BL']
scr_w, r_photo, fade_frac = g['scr_w'], g['r_photo'], g['fade_frac']
base, A, H, W, P = g['base'], g['A'], g['H'], g['W'], g['P']
left_pts, right_pts = g['left_pts'], g['right_pts']

# 2. make_hand.py's step 2, with everything that doesn't depend on the screen done once
SW0, SH0 = Image.open(frames[0]).size
pre_w = int(round(scr_w * 1.25))
pre_h = int(round(pre_w * SH0 / SW0))
SW, SH = pre_w, pre_h
M = 24
RX0 = int(math.floor(min(TL[0], BL[0]))) - M
RX1 = int(math.ceil(max(TR[0], BR[0]))) + M
RY0 = int(math.floor(min(TL[1], TR[1]))) - M
RY1 = int(math.ceil(max(BL[1], BR[1]))) + M
RW, RH = RX1 - RX0, RY1 - RY0


def coeffs(dst, src):
    A_, b_ = [], []
    for (x, y), (u, v) in zip(dst, src):
        A_.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A_.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b_ += [u, v]
    return np.linalg.solve(np.array(A_, float), np.array(b_, float)).tolist()


quad = [TL, TR, BR, BL]
dst1 = [(x - RX0, y - RY0) for x, y in quad]
C1 = coeffs(dst1, [(0, 0), (SW, 0), (SW, SH), (0, SH)])
r_screen = r_photo * SW / scr_w
MS = 2
clip = Image.new("L", (SW * MS, SH * MS), 0)
ImageDraw.Draw(clip).rounded_rectangle([0, 0, SW * MS - 1, SH * MS - 1], radius=r_screen * MS, fill=255)
SS = 4
dst4 = [(x * SS, y * SS) for x, y in dst1]
mask = clip.transform((RW * SS, RH * SS), Image.PERSPECTIVE,
                      coeffs(dst4, [(0, 0), (SW * MS, 0), (SW * MS, SH * MS), (0, SH * MS)]),
                      resample=Image.BILINEAR).reduce(SS)
black_mask = mask.filter(ImageFilter.MaxFilter(7))
band = []
for y, x in left_pts[len(left_pts) // 4: 3 * len(left_pts) // 4]:
    band.append(P[int(y), int(x) - 6: int(x) - 3])
for y, x in right_pts[len(right_pts) // 4: 3 * len(right_pts) // 4]:
    band.append(P[int(y), int(x) + 4: int(x) + 7])
bezel = tuple(int(v) for v in np.median(np.concatenate(band), axis=0))
region0 = base.crop((RX0, RY0, RX1, RY1))
region0 = Image.composite(Image.new("RGB", (RW, RH), bezel), region0, black_mask)

# 3. make_hand.py's alpha (it doesn't depend on the screen either)
a = A.copy()
full = np.zeros((H, W), np.float32)
full[RY0:RY1, RX0:RX1] = np.asarray(black_mask, np.float32) / 255.0
a = np.maximum(a, full)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
F = fade_frac * H
below = np.clip((yy - max(BL[1], BR[1])) / (0.08 * H), 0, 1)
fade = np.ones((H, W), np.float32)
if A[-1, :].max() > 0.5:
    fade = np.minimum(fade, np.clip((H - 1 - yy) / F, 0, 1))
if A[:, -1].max() > 0.5:
    fade = np.minimum(fade, np.clip((W - 1 - xx) / F, 0, 1))
if A[:, 0].max() > 0.5:
    fade = np.minimum(fade, np.clip(xx / F, 0, 1))
fade = 1 - below * (1 - fade)
a = a * (fade * fade * (3 - 2 * fade))
alpha_img = Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8))
bbox = alpha_img.getbbox()

# 4. place.py's placing, from the quad as make_hand.py prints it (rounded to 0.1 px)
q = [[round(x - bbox[0], 1), round(y - bbox[1], 1)] for x, y in quad]
s_top = (q[0][1] + q[1][1]) / 2
s_bot = (q[2][1] + q[3][1]) / 2
s_cx = sum(p[0] for p in q) / 4
k = (bot - top) / (s_bot - s_top) * dens
nw, nh = round((bbox[2] - bbox[0]) * k), round((bbox[3] - bbox[1]) * k)
ox, oy = round(cx * dens - s_cx * k), round(top * dens - s_top * k)
CW, CH = round(fw * dens), round(fh * dens)

for fpath in frames:
    screen = Image.open(fpath).convert("RGB").resize((pre_w, pre_h), Image.LANCZOS)
    warped = screen.transform((RW, RH), Image.PERSPECTIVE, C1, resample=Image.BICUBIC)
    region = Image.composite(warped, region0, mask)
    out = base.copy()
    out.paste(region, (RX0, RY0))
    rgba = out.convert("RGBA")
    rgba.putalpha(alpha_img)
    rgba = rgba.crop(bbox)
    im = rgba.convert("RGBa").resize((nw, nh), Image.LANCZOS).convert("RGBA")
    canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    canvas.paste(im, (ox, oy))
    canvas.save(os.path.join(out_dir, os.path.basename(fpath)), compress_level=1)
print(f'{len(frames)} frames -> {out_dir} (canvas {CW}x{CH}, cut-out scale {k:.5f}, at {ox},{oy})')
