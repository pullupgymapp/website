# The hand-and-phone pictures

How the hand holding the phone on the home page (`images/hand/`) and the video
in its screen (`media/feed.mp4`) were made, so they can be made again with new
app screens.

## The photo

One take from Higgsfield, made on 10 December 2026:

- Model: Soul Cinematic, with the Soul ID "PullUpMan", style General
- Size: 1536 x 2048
- Seed: 350710
- Prompt: `prompt.txt`

The phone in the take shows a plain white screen; the app screens go in afterwards.
The take, its job ID and every in-between file are in `source/`, which stays on
this Mac only (it isn't in git).

## The feed video

At the first step the phone plays a short skateboarding clip under a made-up
feed's interface. The clip was made on 10 December 2026:

- Start picture: a photo by pixelperfektion on Unsplash
  (unsplash.com/photos/OS2WODdxy1A), cut to 9:16 (x 120 to 1847, full height)
- Model: Kling 4.0 on Higgsfield, image to video, 3 s, 1080p, 9:16
- Prompt: `feed-prompt.txt`

The page plays it as a boomerang: frames 10 to 48 forward, then back, slowing
into each turn. It starts at frame 10 because the board moves fastest at the
clip's start, which showed a double edge where the loop repeats. The clip and
its job ID are in `source/feed-motion/`.

## Making the pictures

Needs macOS (for `lift.swift`) and Python 3 with numpy and Pillow. Run from this
folder:

```bash
# 1. Cut the hand and phone out of the take. Apple's Vision gives a rough mask;
#    matte.py makes the clean edge without the backdrop's white in it.
mkdir -p source/lift source/check
swift scripts/lift.swift source/take-b1.png source/lift
python3 -I scripts/matte.py source/take-b1.png source/lift/lifted.png source/matte.png

# 2. Widen the take a little, so the phone's screen has an iPhone 16 Pro's shape
python3 -I scripts/stretch.py source/take-b1.png source/matte.png 1.034926 source/take-b1-wide.png source/matte-wide.png

# 3. Put each app screen into the phone, then place it on the 652 x 884 frame
#    (the same pictures as in Figma)
for pair in home:home blocked:blocked lock:lock checkin:checkin-found unlocked:unlocked; do
  n=${pair%%:*}; f=${pair##*:}
  python3 -I scripts/make_hand.py source/take-b1-wide.png source/matte-wide.png screens/$f.webp source/cut-$n.png 1 0 0.08 | tail -1 > source/cut-$n.json
  python3 -I scripts/place.py source/cut-$n.png source/cut-$n.json source/hand-$n.png 652 884 368.461 15.169 637.792 2 > source/hand-$n.json
done

# 4. The feed: make the boomerang loop, put each of its frames in the phone
#    under the feed's interface, and keep the first one as the still picture
mkdir -p source/feed-loop
ffmpeg -i source/feed-motion/motion-1.mp4 -an -c:v copy source/feed-motion/motion-1-silent.mp4
python3 -I scripts/loop.py source/feed-motion/motion-1-silent.mp4 10 48 time 1.0 6 0 source/feed-loop.mkv
ffmpeg -i source/feed-loop.mkv -start_number 0 source/feed-loop/%04d.png
python3 -I scripts/screen_frames.py source/feed-loop 0 0 967.7 1920 screens/feed-ui.webp source/feed-screens
python3 -I scripts/hand_frames.py scripts/make_hand.py source/take-b1-wide.png source/matte-wide.png source/feed-screens source/feed-hand 0.08 652 884 368.461 15.169 637.792 2
cp source/feed-hand/0000.png source/hand-feed.png

# 5. Write the website's pictures: the whole picture once, only the screen
#    part for the others, and the shape the video is cut to
python3 -I scripts/web_hand.py source ../../images/hand source/check

# 6. Write the video: the same screen part of every feed frame. It is tagged
#    as sRGB: with the usual tag, Chrome on a Mac drew it lighter than the
#    still picture under it. (setparams sets the tags because ffmpeg's
#    -color_trc option didn't.)
ffmpeg -framerate 24 -start_number 0 -i source/feed-hand/%04d.png -vf "crop=598:1264:438:22,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709:range=tv" -c:v libx264 -preset veryslow -crf 18 -profile:v high -level:v 4.0 -g 88 -keyint_min 88 -movflags +faststart -an ../../media/feed.mp4
```

The app screens in `screens/` are 880 x 1912 pictures of the app.
`feed-ui.webp` is only the feed's interface, from the Figma feed screen, and is
see-through where the video goes.
