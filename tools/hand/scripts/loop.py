# A boomerang loop (the feed's video at the first step): a stretch of a clip, frames START..END, played forward then
# back (the turn frames once each, so it loops seamlessly from the first frame), with a short cosine ramp slowing into
# each turn and out again, and an optional slow camera push-in that follows the loop (in on the way forward, out on
# the way back), centred. The same tool as the app's Title screen loops.
# Pacing: "time" plays the stretch at real speed x SPEED; "motion:x0,y0,x1,y1" (fractions of the frame) places each
# frame by the measured change in that box from the frame before (less a grain floor), at SPEED x the moving part's
# own pace, for clips whose first half second is nearly still (paced by time, the loop would dwell there).
# With "time" at speed 1, use an even ramp: the steady frames are then the clip's own (an odd one lands each of them
# halfway between two frames, which softens the picture).
# Writes a lossless master (ffv1 .mkv). Usage:
#   python3 -I loop.py <clip> <start> <end> <time|motion:x0,y0,x1,y1> <speed> <ramp frames> <push-in> <out.mkv>
#   the feed: motion-1.mp4 10 48 time 1.0 6 0 (see ../README.md)
import math, subprocess, sys, statistics
import numpy as np
from PIL import Image
clip, START, END, pacing, speed, RAMP, drift, out = (sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4],
                                                     float(sys.argv[5]), int(sys.argv[6]), float(sys.argv[7]), sys.argv[8])
probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", clip], capture_output=True, text=True).stdout.strip().split(",")
w, h = int(probe[0]), int(probe[1])
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-vf", f"select='between(n\\,{START}\\,{END})'",
                      "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
A = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
assert len(A) == END - START + 1, (len(A), END - START + 1)
if pacing == "time":
    m = [1.0] * (len(A) - 1)
    v = speed
else:
    x0, y0, x1, y1 = [float(t) for t in pacing.split(":")[1].split(",")]
    G = A[:, int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].astype(np.float32).mean(axis=3)
    m = [max(float(np.abs(G[i] - G[i - 1]).mean()) - 0.1, 0.02) for i in range(1, len(G))]
    v = statistics.median(sorted(m)[len(m) // 2:]) * speed
C = [0.0]
for d in m:
    C.append(C[-1] + d)
total = C[-1]
L = round(total / v + RAMP)                    # pass length: steady speed plus the ramps' lost distance
def vel(t):
    if t < RAMP: return 0.5 * (1 - math.cos(math.pi * t / RAMP))
    if t > L - RAMP: return 0.5 * (1 - math.cos(math.pi * (L - t) / RAMP))
    return 1.0
q = [0.0]
for j in range(1, L + 1):                      # integrate the velocity profile finely
    a, n = 0.0, 32
    for s in range(n):
        a += vel(j - 1 + (s + 0.5) / n) / n
    q.append(q[-1] + a)
q = [x * total / q[-1] for x in q]             # land exactly on the last frame of the stretch
def frame_at(x):
    for i in range(len(C) - 1):
        if C[i] <= x <= C[i + 1]:
            t = (x - C[i]) / (C[i + 1] - C[i]) if C[i + 1] > C[i] else 0.0
            if t < 1e-3: return A[i].astype(np.float32)
            if t > 1 - 1e-3: return A[i + 1].astype(np.float32)
            return A[i] * (1 - t) + A[i + 1] * t
    return A[-1].astype(np.float32)
def push(img, x):                              # centred zoom by 1 + drift * (how far along the stretch)
    k = 1 + drift * (x / total)
    if k == 1: return img
    cw, ch = w / k, h / k
    box = ((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)
    return np.asarray(Image.fromarray(img).resize((w, h), Image.LANCZOS, box=box))
order = list(range(0, L)) + list(range(L, 0, -1))
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "24",
                        "-i", "-", "-c:v", "ffv1", "-pix_fmt", "yuv444p", out], stdin=subprocess.PIPE)
for j in order:
    enc.stdin.write(push(np.clip(frame_at(q[j]) + 0.5, 0, 255).astype(np.uint8), q[j]).tobytes())
enc.stdin.close(); enc.wait()
print(f"frames {START}-{END}: pacing {pacing}, total {total:.2f}, speed {v:.2f}/frame")
print(f"pass {L} frames, loop {2 * L} frames = {2 * L / 24:.2f} s; ramps {RAMP} frames; push-in {drift}")
