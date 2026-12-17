# Spinning Coin Animation: User Guide

A GIMP 3 plug-in that turns three layers into the frames of a spinning coin animation.

Original script (GIMP 2.x) by Brian Andersen, July 2017. 
Ported with new options to GIMP 3.x (written for 3.2.x) by Patrice Laborda (PixLab), 2026/12/14.
Download at https://github.com/PatLabGit/GIMP-Stuff 

---

## 1. Installing

GIMP 3 needs every plug-in in its own folder, named like the script.

1. In GIMP, open **Edit > Preferences > Folders > Plug-ins** and pick one of the folders listed there.
2. Inside it, create a folder called `spinning-coin-animation`.
3. Put `spinning-coin-animation.py` in that folder, so the path is:
   `.../plug-ins/spinning-coin-animation/spinning-coin-animation.py`
4. On Linux and macOS, make the file executable:
   `chmod +x spinning-coin-animation.py`
5. Restart GIMP.

You will find it under **Filters > Animation > Spinning Coin Animation...**

If the menu entry does not appear, check the folder name, the file name and (on Linux/macOS) the executable permission.

---

## 2. Preparing your image

Your image needs **three layers**, in this order from top to bottom in the Layers dialog:

| Position | Layer | What it holds |
|----------|-------|---------------|
| Top | Front | The front face of the coin |
| Middle | Back | The back face of the coin |
| Bottom | Edge | The pattern for the outer edge of the coin |

Tips:
- For the edge, use a **vertical** gradient or pattern. A horizontal one gives a moire effect.
- Keep the front and back artwork inside a circle shape on a transparent background.
- Save your `.xcf` file before you start, just in case.

---

## 3. Running it

1. Open the image with the three layers.
2. Choose **Filters > Animation > Spinning Coin Animation...**
3. Set the options (see below) and click **OK**.
4. Wait. **It is slow**: Map Object runs once for every frame, so a smooth animation can take a while. The progress bar shows which frame is being made.
5. When it finishes, a **new image** opens containing only the finished frames, one per layer.

Your original image is never changed, so you do not have to delete the three source layers.

---

## 4. The options

### Smoothness
Degrees turned per frame. Smaller steps are smoother but make more frames and take longer. The frame count is shown next to each choice.

| Step | Frames |
|------|--------|
| 5° | 72 |
| 6° | 60 |
| 8° | 45 |
| 9° | 40 |
| **10° (default)** | **36** |
| 12° | 30 |
| 15° | 24 |
| 18° | 20 |
| 20° | 18 |
| 24° | 15 |
| 30° | 12 |

Only values that divide 360 evenly are offered, so the animation loops without a jump.

### Spin direction
- **Left to right** is the original behaviour.
- **Right to left** turns the coin the other way, as seen on screen.

### Coin size
How large the coin is in the frame. The default (0.25) is the safe margin from the original script. Larger coins fill more of the image but may be clipped at the edges as they turn. The maximum is 0.45. Preview the result before rendering a long animation.

### Flip back layer (horizontal + vertical)
On by default. Flips the middle layer both ways before rendering, so the back of the coin does not look inverted. It only affects the working copy, not your original image. Turn it off if your back artwork already looks right.

### Start 90° out of phase
Starts the turn 90 degrees further along. Useful if you want to make a second coin that spins offset from the first.

### Frame delay in layer names (ms, 0 = off)
- **0 (default):** frame names are plain ("Frame 01", "Frame 02", and so on), and the export dialog decides the timing.
- **Above 0:** each name gets a delay tag, such as "Frame 07 (100ms)". GIF and WebP export read this tag, and it overrides the delay set in the export dialog.

---

## 5. Exporting the animation

In the new image:

1. **File > Export As...** and choose `.gif` or `.webp`.
2. Tick **As animation**.
3. Set the frame delay (unless you used the layer-name option above).
4. If your coin has a transparent background, set the frame disposal to **One frame per layer (replace)**. Otherwise each frame is drawn on top of the previous one.
5. Click **Export**.

Save the new image as `.xcf` as well if you want to edit the frames later.

---

## 6. Troubleshooting

**The menu entry is missing.**
Check the folder and file names (section 1), the executable permission, and restart GIMP.

**"The image needs 3 layers."**
The image has fewer than three layers. Set it up as in section 2.

**An error mentioning Map Object arguments.**
GIMP's Map Object may use different argument names in your version. Copy the full error text, which lists the arguments GIMP offers, and use it to report the problem.

**The back of the coin looks mirrored or upside down.**
Toggle **Flip back layer** and try again.

**The coin is clipped at the edges.**
Lower the **Coin size**.

**The progress message flickers.**
This is cosmetic. The Map Object plug-in shows its own message in the same place. The progress bar still moves normally.

---

## Credits

Original script by Brian Andersen (2017). 
GIMP 3 port and extensions by Patrice Laborda (PixLab) adding: new-image output, spin direction, coin size, smoothness/number of frames, auto flip tail side, frame delay, whatnot.
