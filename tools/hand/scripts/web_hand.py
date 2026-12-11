"""Make the website's hand pictures from the hand composites.

The six composites (home, feed, blocked, lock, checkin, unlocked) are the same
picture of the hand except inside the phone screen. The page shows the Home
one whole and lays just the screen part of the others over it, so this writes:

  home.webp / home@2x.webp            the whole picture (652 / 1304 wide)
  <screen>.webp / <screen>@2x.webp    only the screen part, cut on a rounded
                                      shape that ends a few pixels into the
                                      phone's black edge, transparent outside
  feed-mask.png                       the shape the feed's video is cut to
                                      (2x): just past the screen's edge, so
                                      the black edge around it stays the
                                      still picture's

and prints where the screen part sits on the whole picture (in %).

Usage: python3 -I web_hand.py <composites dir> <out dir> <verify dir>
"""
import json
import math
import sys

import numpy as np
from PIL import Image, ImageDraw

SRC, OUT, VER = sys.argv[1], sys.argv[2], sys.argv[3]
SCREENS = ['feed', 'blocked', 'lock', 'checkin', 'unlocked']

# Screen corners on the 1304 x 1768 picture: top left, top right, bottom right, bottom left
QUAD = [(455.7, 28.0), (1029.6, 32.9), (1018.1, 1278.2), (445.4, 1273.2)]
RADIUS = 76.0   # the screen's corner radius, in picture pixels
PAD = 5.0       # how far the cut reaches past the screen, into the black edge
VIDEO_PAD = 2.0  # how far the feed video's (soft-edged) cut reaches past the screen


def load(name):
    return Image.open(f'{SRC}/hand-{name}.png').convert('RGBA')


def rounded_quad_mask(size, quad, radius, pad, ss=4, soft=False):
    """The screen's rounded shape grown by pad: a true/false mask, or with
    soft, its 0-255 coverage (smooth edge)."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    cx = (x0 + x1 + x2 + x3) / 4
    cy = (y0 + y1 + y2 + y3) / 4
    w = (math.dist(quad[0], quad[1]) + math.dist(quad[3], quad[2])) / 2 + 2 * pad
    h = (math.dist(quad[0], quad[3]) + math.dist(quad[1], quad[2])) / 2 + 2 * pad
    # Tilt of the top and bottom edges (y grows downward)
    angle = math.degrees((math.atan2(y1 - y0, x1 - x0) + math.atan2(y2 - y3, x2 - x3)) / 2)
    big = Image.new('L', (size[0] * ss, size[1] * ss), 0)
    ImageDraw.Draw(big).rounded_rectangle(
        [(cx - w / 2) * ss, (cy - h / 2) * ss, (cx + w / 2) * ss, (cy + h / 2) * ss],
        radius=(radius + pad) * ss, fill=255)
    # PIL turns counter-clockwise for a positive angle; the screen leans clockwise
    big = big.rotate(-angle, resample=Image.BICUBIC, center=(cx * ss, cy * ss))
    small = big.resize(size, Image.BOX)
    if soft:
        return np.asarray(small), angle
    return (np.asarray(small) >= 128), angle


def half(img):
    """Half size, averaging in premultiplied colour so edges stay clean."""
    return img.convert('RGBa').resize((img.width // 2, img.height // 2), Image.LANCZOS).convert('RGBA')


def save(img, path):
    img.save(path, 'WEBP', quality=90, method=6, alpha_quality=100)


base = load('home')
W, H = base.size
arr = {n: np.asarray(load(n)).astype(np.int16) for n in SCREENS}
b = np.asarray(base).astype(np.int16)

mask, angle = rounded_quad_mask((W, H), QUAD, RADIUS, PAD)
mask &= b[..., 3] == 255  # only where the picture is solid

differs = np.zeros((H, W), bool)
for n in SCREENS:
    differs |= np.abs(arr[n] - b).max(axis=2) > 0
outside = differs & ~mask
print(f'screen tilt {angle:.3f} deg; changed pixels outside the cut: {int(outside.sum())}')

# Pixels on the cut's edge must be the same in every picture (so no seam can show)
edge = mask & ~np.pad(mask, 1)[2:, 1:-1] | mask & ~np.pad(mask, 1)[:-2, 1:-1] \
    | mask & ~np.pad(mask, 1)[1:-1, 2:] | mask & ~np.pad(mask, 1)[1:-1, :-2]
print(f'edge pixels: {int(edge.sum())}, of which differ between pictures: {int((edge & differs).sum())}')
lum = (0.3 * b[..., 0] + 0.59 * b[..., 1] + 0.11 * b[..., 2])[edge]
print(f'edge brightness (0-255): median {np.median(lum):.0f}, 95th pct {np.percentile(lum, 95):.0f}, max {lum.max():.0f}')

# Crop box: the cut's bounds, widened to even numbers so the half-size pictures line up
ys, xs = np.nonzero(mask)
X0, Y0 = (xs.min() - 2) // 2 * 2, (ys.min() - 2) // 2 * 2
X1, Y1 = (xs.max() + 4) // 2 * 2, (ys.max() + 4) // 2 * 2
box = (int(X0), int(Y0), int(X1), int(Y1))
cw, ch = X1 - X0, Y1 - Y0
alpha = Image.fromarray((mask * 255).astype(np.uint8)).crop(box)

save(base, f'{OUT}/home@2x.webp')
save(half(base), f'{OUT}/home.webp')
for n in SCREENS:
    part = load(n).crop(box)
    part.putalpha(alpha)
    save(part, f'{OUT}/{n}@2x.webp')
    save(half(part), f'{OUT}/{n}.webp')

# The feed video's cut, on the same box: it must stay inside the still's cut
video_cover, _ = rounded_quad_mask((W, H), QUAD, RADIUS, VIDEO_PAD, soft=True)
print(f'video cut pixels outside the still\'s cut: {int(((video_cover > 0) & ~mask).sum())}')
video_alpha = Image.fromarray(video_cover).crop(box)
Image.merge('LA', (Image.new('L', video_alpha.size, 0), video_alpha)).save(f'{OUT}/feed-mask.png', optimize=True)

place = {
    'box_px': box,
    'left_pct': round(X0 / W * 100, 4), 'top_pct': round(Y0 / H * 100, 4),
    'width_pct': round(cw / W * 100, 4), 'height_pct': round(ch / H * 100, 4),
}
print(json.dumps(place))

# Check: each screen laid over the base must equal the original composite exactly (2x)
for n in SCREENS:
    over = base.copy()
    over.alpha_composite(Image.open(f'{OUT}/{n}@2x.webp').convert('RGBA'), (X0, Y0))
    d = np.abs(np.asarray(over).astype(np.int16) - arr[n])
    print(f'{n}: base + screen part vs composite: max diff {d.max()}, mean {d.mean():.3f}')

# A picture of where the cut runs, at the four corners
sheet = Image.new('RGB', (4 * 300 + 30, 300), (90, 90, 90))
outline = Image.fromarray((edge * 255).astype(np.uint8))
for i, (qx, qy) in enumerate([QUAD[0], QUAD[1], QUAD[3], QUAD[2]]):
    crop = (int(qx) - 50, int(qy) - 50, int(qx) + 50, int(qy) + 50)
    c = Image.new('RGBA', (100, 100), (90, 200, 90, 255))
    c.alpha_composite(base.crop(crop))
    red = Image.new('RGBA', (100, 100), (255, 0, 0, 255))
    c.paste(red, (0, 0), outline.crop(crop))
    sheet.paste(c.convert('RGB').resize((300, 300), Image.NEAREST), (i * 310, 0))
sheet.save(f'{VER}/hand-cut-corners.png')
