"""Pulls a clean cut-out (alpha + backdrop-free colours) of the hand and phone from a take shot
on a plain light backdrop, using Vision's soft mask only as a guide.

Usage: python3 -I matte.py <take.png> <vision-lifted.png> <out-matte.png> [debug.json]

Vision's mask fades over ~8 px while the photo's real edge is 1-2 px wide, so its half-clear
outer pixels are pure backdrop: a light halo on black. Instead:
- B, the backdrop colour, comes from clear backdrop pixels just outside the edge, and
  F, the subject colour, from subject pixels just inside it (the white screen left out);
- near Vision's edge, alpha = how far each pixel sits from B towards F (the projection of
  C - B onto F - B), which is as sharp as the photo itself;
- holes inside the subject (a skin highlight that reads as backdrop) are filled, and every
  pixel more than 2 px from the resulting edge is fully in or fully out;
- each edge pixel's colour is rebuilt without the backdrop, F' = B + (C - B) / alpha, easing
  to the nearby subject colour where alpha is small, so no backdrop grey is left in it.
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

take_path, vision_path, out_path = sys.argv[1:4]
debug_path = sys.argv[4] if len(sys.argv) > 4 else None

C = np.asarray(Image.open(take_path).convert("RGB")).astype(np.float64)
A = np.asarray(Image.open(vision_path).split()[3]).astype(np.float64) / 255.0
H, W = A.shape
Y = 0.2126 * C[..., 0] + 0.7152 * C[..., 1] + 0.0722 * C[..., 2]


def boxsum(x, r):
    """Sum over a (2r+1)-square window; the border is repeated outwards."""
    k = 2 * r + 1
    for axis in (0, 1):
        pw = [(0, 0)] * x.ndim
        pw[axis] = (r + 1, r)
        c = np.cumsum(np.pad(x, pw, mode="edge"), axis=axis)
        x = c[k:] - c[:-k] if axis == 0 else c[:, k:] - c[:, :-k]
    return x


def dilate(m, r):
    return boxsum(m.astype(np.float64), r) > 0.5


def erode(m, r):
    return ~dilate(~m, r)


def smooth(x, r, passes=3):
    for _ in range(passes):
        x = boxsum(x, r) / (2 * r + 1) ** 2
    return x


def local_mean(samples, radii):
    """Average colour of the sample pixels near each pixel (normalized convolution), trying
    small radii first and falling back to larger ones where samples are too few."""
    w = samples.astype(np.float64)
    out = np.full(C.shape, np.nan)
    for r in radii:
        ws = smooth(w, r)
        cs = smooth(C * w[..., None], r)
        ok = (ws > 0.02) & np.isnan(out[..., 0])
        out[ok] = cs[ok] / ws[ok][:, None]
    rest = np.isnan(out[..., 0])
    out[rest] = np.median(C[samples], axis=0)
    return out


inside = A >= 0.5
bg_samples = ~dilate(inside, 6) & dilate(inside, 40) & (A < 0.02)
fg_samples = erode(inside, 4) & ~erode(inside, 16) & (Y < 175)
B = local_mean(bg_samples, (10, 24, 60))
F = local_mean(fg_samples, (6, 14, 40))

d = F - B
den = np.sum(d * d, axis=2)
ap = np.clip(np.sum((C - B) * d, axis=2) / np.maximum(den, 1e-6), 0, 1)
contrast = np.sqrt(den)
low = contrast < 45                               # subject too close to the backdrop to tell
vision_sharp = np.clip((A - 0.5) * 2.5 + 0.5, 0, 1)
ap = np.where(low, vision_sharp, ap)

band = dilate(inside, 6) & ~erode(inside, 6)
core = np.where(band, ap >= 0.5, inside)

# The phone's side buttons stick out past the frame's dark outer line, and their metal is the
# same light grey as the backdrop, so the projection above drops them. Around the phone's sides,
# any patch that differs from the backdrop, reaches at least 3 px out from the edge found so far
# and isn't next to skin is phone metal: it is grown back from those far pixels, so a 1 px
# transition along the frame's own edge (which is only ever 1 px from it) is never picked up.
bright = (Y > 200) & (A > 0.5)
by, bx = np.nonzero(bright)
seed = (int(np.median(bx)), int(np.median(by)))
scr_img = Image.fromarray(np.where(bright, 255, 0).astype(np.uint8)).copy()
ImageDraw.floodfill(scr_img, seed, 128)
screen = np.asarray(scr_img) == 128
ring = dilate(screen, 50) & ~dilate(screen, 12)
chroma = C.max(axis=2) - C.min(axis=2)
skin = (chroma > 24) & core     # the titanium itself has a faint tint (chroma 11-18); skin is 30+
dev = np.sqrt(np.mean((C - B) ** 2, axis=2))
cand = ring & ~dilate(skin, 1) & (A > 0.03) & (dev > 9) & ~core
metal = cand & ~dilate(core, 2)
for _ in range(6):
    metal = dilate(metal, 1) & cand
md = np.clip((dev - 9) / 10, 0, 1)
ap = np.where(metal, np.maximum(ap, md * md * (3 - 2 * md)), ap)
core = np.where(band, ap >= 0.5, inside) | metal

# Fill holes: anything not connected to the open backdrop belongs to the subject
holes_img = Image.fromarray(np.where(core, 0, 255).astype(np.uint8)).copy()
seeds = [(2, 2), (W - 3, 2), (2, H // 3), (W - 3, H // 3)]
for s in seeds:
    if holes_img.getpixel(s) == 255:
        ImageDraw.floodfill(holes_img, s, 128)
hole_mask = np.asarray(holes_img) == 255
holes = []
if hole_mask.any():
    work = Image.fromarray(np.where(hole_mask, 255, 0).astype(np.uint8)).copy()
    arr = np.asarray(work)
    pts = np.argwhere(arr == 255)
    done = np.zeros_like(hole_mask)
    for y, x in pts:
        if done[y, x]:
            continue
        lab = work.copy()
        ImageDraw.floodfill(lab, (int(x), int(y)), 77)
        comp = np.asarray(lab) == 77
        done |= comp
        ys, xs = np.nonzero(comp)
        holes.append({"area": int(comp.sum()), "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})
        if len(holes) >= 300:
            break
core = core | hole_mask

edge = dilate(core, 2) & ~erode(core, 2)
alpha = np.where(edge, np.where(hole_mask, 1.0, ap), core.astype(np.float64))
# A button is solid metal: only its outermost pixel is a soft edge. (Its bright middle stripe is
# barely lighter than the backdrop and would otherwise come out half clear, as speckles.)
alpha = np.where(erode(core, 1) & dilate(metal, 2), 1.0, alpha)
alpha = np.where(alpha < 0.04, 0.0, np.where(alpha > 0.96, 1.0, alpha))

w = np.clip((alpha - 0.25) / 0.45, 0, 1)
w = (w * w * (3 - 2 * w))[..., None]
rebuilt = np.clip(B + (C - B) / np.maximum(alpha, 0.25)[..., None], 0, 255)
colour = np.where((alpha >= 1.0)[..., None], C, w * rebuilt + (1 - w) * F)


def soften(x):
    """[1 2 1]/4 in both directions (about a 0.7 px blur): evens out a ragged edge, where
    fine arm hair or noise made the edge step from row to row."""
    for axis in (0, 1):
        p = np.pad(x, [(1, 1) if a == axis else (0, 0) for a in range(x.ndim)], mode="edge")
        n = x.shape[axis]
        x = (np.take(p, range(0, n), axis=axis) + 2 * np.take(p, range(1, n + 1), axis=axis)
             + np.take(p, range(2, n + 2), axis=axis)) / 4
    return x


alpha = soften(alpha)   # pixels this pulls outwards get colour F: subject colour, never backdrop

out = np.dstack([colour, alpha * 255]).round().astype(np.uint8)
Image.fromarray(out, "RGBA").save(out_path)

outer_ring = dilate(inside, 6) & ~dilate(inside, 5)
inner_ring = erode(inside, 5) & ~erode(inside, 6)
info = {
    "out": out_path,
    "band_px": int(band.sum()),
    "low_contrast_band_px": int((band & low).sum()),
    "outer_ring_still_subject": round(float((ap[outer_ring] > 0.15).mean()), 4),
    "inner_ring_still_backdrop": round(float((ap[inner_ring & ~low] < 0.85).mean()), 4),
    "soft_px_before": int(((A > 0.02) & (A < 0.98)).sum()),
    "soft_px_after": int(((alpha > 0.02) & (alpha < 0.98)).sum()),
    "holes_filled": len(holes),
    "screen_px": int(screen.sum()),
    "metal_px": int(metal.sum()),
    "metal_bbox": ([int(v) for v in (np.nonzero(metal)[1].min(), np.nonzero(metal)[0].min(),
                    np.nonzero(metal)[1].max(), np.nonzero(metal)[0].max())] if metal.any() else None),
    "big_holes": sorted([h for h in holes if h["area"] >= 40], key=lambda h: -h["area"])[:12],
    "backdrop_rgb": [round(v, 1) for v in np.median(C[bg_samples], axis=0)],
}
print(json.dumps(info))
if debug_path:
    json.dump(info, open(debug_path, "w"), indent=1)
if len(sys.argv) > 5:   # masks of every step, for checking one spot
    np.savez_compressed(sys.argv[5], inside=inside, band=band, ap=ap, core=core, skin=skin, cand=cand,
                        metal=metal, hole=hole_mask, edge=edge, ring=ring, dev=dev, A=A)
