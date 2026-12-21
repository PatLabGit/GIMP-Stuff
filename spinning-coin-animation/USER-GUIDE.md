# Spinning Coin Animation: User Guide

A GIMP 3 plug-in that turns three layers into the frames of a spinning coin animation.

A plug-in for GIMP 3 (written for 3.2.x), based on the idea of Brian Andersen's 2017 spinning coin script for GIMP 2.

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

### Coin thickness
The distance between the front and back faces. The default (0.03) is the original value, and the slider goes from 0.005 to 0.10. Like the coin size, it is relative to the image, not in pixels. A thicker coin shows more of the edge pattern. A thin one looks like a flat sign, which is good for spinning text. The slider does not go to 0, because the two faces would sit on top of each other and may flicker.

Tip for spinning text: put your text in the top layer, a copy of it (or nothing) in the middle layer, and keep the bottom edge layer transparent. A 16:9 image works well.

### Free 3D rotation (advanced)
Each of the three axes has two settings:

- **Start angle X / Y / Z (°):** the orientation of the coin in the first frame, from -180° to 180°.
- **Turns around X / Y / Z per loop:** how many whole turns that axis makes during one loop, from -4 to 4. Negative reverses that axis, and 0 holds it still.

The defaults (start X 90°, Y 0°, Z 0°; turns X 0, Y 0, Z 1) give the classic upright spin, exactly as before.

Ideas to try:
- Turns Z = 1 and Y = 1: the coin spins and wobbles at the same time.
- Turns X = 1 and Z = 0: the coin flips end over end, like a toss.
- Turns X = 1, Y = 1, Z = 1: a free tumble on all three axes.
- Change only the **start angles** to spin the coin at a slant.

Notes:
- Whole turns keep the loop seamless. That is why fractions are not offered.
- The angles are applied by the Map Object filter in its own fixed order, so mixing axes can look different from what you expect. Experiment, and use a larger **Smoothness** step (fewer frames) while testing.
- Several turns in one loop with big steps can look jumpy. Use smaller steps (more frames) for fast tumbling.
- **Spin direction** reverses every turning axis. **Start 90° out of phase** shifts the whole animation in time.
- The **Flip back layer** setting was chosen for the upright start. If the back of the coin looks wrong in a tilted setup, toggle it.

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

The idea, the three-layer coin setup and the Map Object cylinder settings come from Brian Andersen's 2017 spinning coin script for GIMP 2 (found at https://github.com/PatLabGit/GIMP-Stuff). This is a new plug-in written for the GIMP 3 API, not a port of that script.

Added in this plug-in: new-image output, spin direction, coin size, coin thickness, smoothness, frame delay option, free 3D rotation, options dialog with sliders.

## License

Free software: you can redistribute it and/or modify it under the terms of the GNU General Public License, version 2 or (at your option) any later version. It comes without any warranty. See the header of the script for the full notice.
