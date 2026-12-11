"""Puts a Pull Up app screen into a generated hand-and-phone photo whose phone shows a plain
white screen, and cuts the hand and phone out.

Usage: python3 -I make_hand.py <take.png> <lifted.png> <screen.webp> <out.png> [scale] [shade]

- The white screen is found inside Vision's subject mask. Its four straight edges are fitted
  from sub-pixel 50% crossings (bezel black -> screen white), and the corners are where those
  lines meet, so a phone held at a slight angle gets a true perspective quad.
- The corner radius comes from how far the lit screen sits in from each fitted corner along
  the diagonal (r = d / (sqrt 2 - 1)).
- The app screen is warped onto the quad and clipped by a rounded rectangle drawn in the app
  screen's own pixels and warped the same way, so the corners follow the perspective too.
- The old screen is painted with the bezel's black first, a few pixels wider, so no white can
  show at the edges. `shade` (0..1, default 0) carries the photo's soft light falloff across
  the old white screen onto the new one.
- Where the arm leaves the photo, it fades out, so it never ends in a hard cut.
Prints the measurements as JSON on the last line.
"""
import json
import math
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

take_path, lifted_path, screen_path, out_path = sys.argv[1:5]
scale = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
shade_k = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0
fade_frac = float(sys.argv[7]) if len(sys.argv) > 7 else 0.14   # arm fade length, share of photo height

photo = Image.open(take_path).convert("RGB")
W, H = photo.size
P = np.asarray(photo).astype(np.float32)
Y = 0.2126 * P[..., 0] + 0.7152 * P[..., 1] + 0.0722 * P[..., 2]
lifted = Image.open(lifted_path).convert("RGBA")
A = np.asarray(lifted.split()[3]).astype(np.float32) / 255.0
# Colours for the output come from the cut-out (backdrop already taken out of its edge pixels);
# the photo itself is only used for measuring the screen and sampling the bezel.
base = lifted.convert("RGB")

# --- 1. The white screen: the big bright region inside the subject
fg = A > 0.5
bright = (Y > 200) & fg
ys, xs = np.nonzero(bright)
sx, sy = int(np.median(xs)), int(np.median(ys))
if not bright[sy, sx]:
    d = np.hypot(xs - sx, ys - sy)
    i = int(np.argmin(d))
    sx, sy = int(xs[i]), int(ys[i])
mimg = Image.fromarray((bright * 255).astype(np.uint8)).copy()  # a view of the array can't be drawn on
ImageDraw.floodfill(mimg, (sx, sy), 128)
region = np.asarray(mimg) == 128
ry, rx = np.nonzero(region)
y0, y1, x0, x1 = int(ry.min()), int(ry.max()), int(rx.min()), int(rx.max())
h, w = y1 - y0, x1 - x0


def crossing(profile):
    """Sub-pixel index where a dark-to-bright profile crosses halfway between its levels."""
    n = len(profile)
    lo = float(np.percentile(profile[: n // 2], 10))
    hi = float(np.percentile(profile[n // 2:], 90))
    level = (lo + hi) / 2
    for i in range(n - 1):
        a, b = profile[i], profile[i + 1]
        if a < level <= b:
            return i + (level - a) / (b - a), level
    return None, level


R = 14
left_pts, right_pts, top_pts, bot_pts = [], [], [], []
levels = []
for y in range(y0 + int(0.18 * h), y1 - int(0.18 * h), 3):
    row = np.nonzero(region[y])[0]
    if len(row) == 0:
        continue
    xl, xr = int(row.min()), int(row.max())
    c, lv = crossing(Y[y, xl - R: xl + R + 1])
    if c is not None:
        left_pts.append((y, xl - R + c)); levels.append(lv)
    c, lv = crossing(Y[y, xr - R: xr + R + 1][::-1])
    if c is not None:
        right_pts.append((y, xr + R - c)); levels.append(lv)
cols = [x for x in range(x0 + int(0.2 * w), x1 - int(0.2 * w), 3)
        if abs(x - (x0 + x1) / 2) > 0.14 * w]
for x in cols:
    col = np.nonzero(region[:, x])[0]
    if len(col) == 0:
        continue
    yt, yb = int(col.min()), int(col.max())
    c, lv = crossing(Y[yt - R: yt + R + 1, x])
    if c is not None:
        top_pts.append((x, yt - R + c)); levels.append(lv)
    c, lv = crossing(Y[yb - R: yb + R + 1, x][::-1])
    if c is not None:
        bot_pts.append((x, yb + R - c)); levels.append(lv)
LEVEL = float(np.median(levels))


def fit(pts):
    """Robust least squares v = a*u + b over (u, v) pairs; returns a, b, rms."""
    u = np.array([p[0] for p in pts], float)
    v = np.array([p[1] for p in pts], float)
    keep = np.ones(len(u), bool)
    for _ in range(4):
        a, b = np.polyfit(u[keep], v[keep], 1)
        res = np.abs(v - (a * u + b))
        keep = res < max(1.0, 2.5 * np.median(res[keep]))
    a, b = np.polyfit(u[keep], v[keep], 1)
    rms = float(np.sqrt(np.mean((v[keep] - (a * u[keep] + b)) ** 2)))
    return a, b, rms


aL, bL, eL = fit(left_pts)    # x = aL*y + bL
aR, bR, eR = fit(right_pts)
cT, dT, eT = fit(top_pts)     # y = cT*x + dT
cB, dB, eB = fit(bot_pts)


def meet(a, b, c, d):
    """Intersection of x = a*y + b with y = c*x + d."""
    x = (a * d + b) / (1 - a * c)
    return (x, c * x + d)


TL, TR = meet(aL, bL, cT, dT), meet(aR, bR, cT, dT)
BL, BR = meet(aL, bL, cB, dB), meet(aR, bR, cB, dB)


def sample(x, y):
    x0_, y0_ = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - x0_, y - y0_
    v = Y[y0_:y0_ + 2, x0_:x0_ + 2]
    return (v[0, 0] * (1 - fx) * (1 - fy) + v[0, 1] * fx * (1 - fy)
            + v[1, 0] * (1 - fx) * fy + v[1, 1] * fx * fy)


def corner_inset(c, p1, p2):
    d1 = np.subtract(p1, c); d1 /= np.linalg.norm(d1)
    d2 = np.subtract(p2, c); d2 /= np.linalg.norm(d2)
    dvec = d1 + d2; dvec /= np.linalg.norm(dvec)
    prev = sample(*c)
    for i in range(1, 2000):
        t = i * 0.25
        v = sample(c[0] + dvec[0] * t, c[1] + dvec[1] * t)
        if prev < LEVEL <= v:
            return t - 0.25 + 0.25 * (LEVEL - prev) / (v - prev)
        prev = v
    return None


insets = [corner_inset(TL, TR, BL), corner_inset(TR, TL, BR),
          corner_inset(BL, BR, TL), corner_inset(BR, BL, TR)]
radii = [d / (math.sqrt(2) - 1) for d in insets if d is not None]
r_photo = float(np.median(radii))

top_w = math.dist(TL, TR)
bot_w = math.dist(BL, BR)
left_h = math.dist(TL, BL)
right_h = math.dist(TR, BR)
scr_w = (top_w + bot_w) / 2
scr_h = (left_h + right_h) / 2

# --- 2. The app screen, warped onto the quad
screen = Image.open(screen_path).convert("RGB")
SW0, SH0 = screen.size
pre_w = int(round(scr_w * 1.25))
pre_h = int(round(pre_w * SH0 / SW0))
screen = screen.resize((pre_w, pre_h), Image.LANCZOS)
SW, SH = screen.size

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
warped = screen.transform((RW, RH), Image.PERSPECTIVE,
                          coeffs(dst1, [(0, 0), (SW, 0), (SW, SH), (0, SH)]),
                          resample=Image.BICUBIC)

# Rounded clip drawn in the app screen's own pixels (2x), warped at 4x and reduced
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

# Bezel colour: just outside the fitted side edges, mid-height
band = []
for y, x in left_pts[len(left_pts) // 4: 3 * len(left_pts) // 4]:
    band.append(P[int(y), int(x) - 6: int(x) - 3])
for y, x in right_pts[len(right_pts) // 4: 3 * len(right_pts) // 4]:
    band.append(P[int(y), int(x) + 4: int(x) + 7])
bezel = tuple(int(v) for v in np.median(np.concatenate(band), axis=0))

region_img = base.crop((RX0, RY0, RX1, RY1))
region_img = Image.composite(Image.new("RGB", (RW, RH), bezel), region_img, black_mask)

if shade_k > 0:
    # The old screen's soft light falloff, carried onto the new screen
    Yr = Y[RY0:RY1, RX0:RX1]
    inside = (np.asarray(mask, np.float32) > 250) & (Yr > LEVEL + 20)
    med = float(np.median(Yr[inside]))
    filled = np.where(inside, Yr, med).astype(np.float32)
    blur = np.asarray(Image.fromarray(filled, "F").filter(ImageFilter.GaussianBlur(28)), np.float32)
    norm = blur / float(np.percentile(blur[inside], 99))
    shade = np.clip(norm, 0.7, 1.0) ** shade_k
    wa = np.asarray(warped, np.float32) * shade[..., None]
    warped = Image.fromarray(np.clip(wa, 0, 255).round().astype(np.uint8), "RGB")

region_img = Image.composite(warped, region_img, mask)
out = base.copy()
out.paste(region_img, (RX0, RY0))

# --- 3. Alpha: the subject mask, solid over the screen, the arm faded where the photo ends
a = A.copy()
full = np.zeros((H, W), np.float32)
full[RY0:RY1, RX0:RX1] = np.asarray(black_mask, np.float32) / 255.0
a = np.maximum(a, full)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
F = fade_frac * H
below = np.clip((yy - max(BL[1], BR[1])) / (0.08 * H), 0, 1)   # only under the phone
fade = np.ones((H, W), np.float32)
if A[-1, :].max() > 0.5:
    fade = np.minimum(fade, np.clip((H - 1 - yy) / F, 0, 1))
if A[:, -1].max() > 0.5:
    fade = np.minimum(fade, np.clip((W - 1 - xx) / F, 0, 1))
if A[:, 0].max() > 0.5:
    fade = np.minimum(fade, np.clip(xx / F, 0, 1))
fade = 1 - below * (1 - fade)
a = a * (fade * fade * (3 - 2 * fade))

rgba = out.convert("RGBA")
rgba.putalpha(Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8)))
bbox = rgba.split()[3].getbbox()
rgba = rgba.crop(bbox)
if scale != 1:
    rgba = rgba.resize((round(rgba.width * scale), round(rgba.height * scale)), Image.LANCZOS)
rgba.save(out_path, optimize=True)

ox, oy = bbox[0], bbox[1]
info = {
    "out": out_path, "size": rgba.size, "bbox": bbox, "scale": scale,
    "quad": [[round((x - ox) * scale, 1), round((y - oy) * scale, 1)] for x, y in quad],
    "screen_w": round(scr_w * scale, 1), "screen_h": round(scr_h * scale, 1),
    "aspect": round(scr_w / scr_h, 4), "app_aspect": round(SW0 / SH0, 4),
    "radius": round(r_photo * scale, 1), "radii": [round(r, 1) for r in radii],
    "fit_rms": [round(e, 2) for e in (eL, eR, eT, eB)], "bezel": bezel, "level": round(LEVEL, 1),
    "edges": {"left": len(left_pts), "right": len(right_pts), "top": len(top_pts), "bottom": len(bot_pts)},
}
print(json.dumps(info))
