# The hand-and-phone pictures

How the hand holding the phone on the home page (`images/hand/`) was made, so it
can be made again with new app screens.

## The photo

One take from Higgsfield, made on 10 December 2026:

- Model: Soul Cinematic, with the Soul ID "PullUpMan", style General
- Size: 1536 x 2048
- Seed: 350710
- Prompt: `prompt.txt`

The phone in the take shows a plain white screen; the app screens go in afterwards.
The take, its job ID and every in-between file are in `source/`, which stays on
this Mac only (it isn't in git).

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
for pair in home:home lock:lock checkin:checkin-found unlocked:unlocked; do
  n=${pair%%:*}; f=${pair##*:}
  python3 -I scripts/make_hand.py source/take-b1-wide.png source/matte-wide.png screens/$f.webp source/cut-$n.png 1 0 0.08 | tail -1 > source/cut-$n.json
  python3 -I scripts/place.py source/cut-$n.png source/cut-$n.json source/hand-$n.png 652 884 368.461 15.169 637.792 2 > source/hand-$n.json
done

# 4. Write the website's files: the whole picture once, and only the screen
#    part for the other three
python3 -I scripts/web_hand.py source ../../images/hand source/check
```

The app screens in `screens/` are 880 x 1912 pictures of the app.
