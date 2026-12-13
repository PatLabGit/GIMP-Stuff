# Audio-SWARM for GIMP 3.2 — User Guide

Audio-SWARM draws an audio file as a sinusoidal wave (a smooth, oscillating line whose
height follows the loudness of the music) on a new layer in GIMP. It works in two shapes:
a **linear** wave across the image, or a **circular** ring.

- One audio file per run (mp3, opus, ogg, m4a, wav, flac… anything ffmpeg can read).
- The result is a normal GIMP layer named **Audio-SWARM**, plus a vector path you can edit.
- It adapts to your canvas, or to your selection's bounding box.

---

## 1. Installation

You need two things: the plug-in folder, and **ffmpeg** (the free tool that reads audio files).

### 1.1 Install ffmpeg

**Easiest method on every system:** put the ffmpeg program inside the plug-in's own `bin`
folder (see 1.3). Audio-SWARM looks there first, so no system setup is needed.

#### Linux
Debian, Ubuntu, Linux Mint:

```
sudo apt install ffmpeg
```

Fedora: `sudo dnf install ffmpeg` (may need RPM Fusion). Arch: `sudo pacman -S ffmpeg`.

#### Windows
Option A — winget (Windows 10/11), in PowerShell:

```
winget install Gyan.FFmpeg
```

Close and reopen GIMP afterwards.

Option B — manual:
1. Download a Windows build of ffmpeg ("release essentials" zip) from <https://www.gyan.dev/ffmpeg/builds/>.
2. Unzip it, open the `bin` folder and copy **`ffmpeg.exe`**.
3. Paste it into the plug-in's `bin` folder (see 1.3). No PATH setting needed.

#### macOS
Option A — Homebrew:

```
brew install ffmpeg
```

Apps opened from Finder (like GIMP) often cannot see Homebrew's folder, so also copy the
program into the plug-in's `bin` folder (see 1.3):

```
mkdir -p "$HOME/Library/Application Support/GIMP/3.2/plug-ins/audio-swarm/bin"
cp "$(which ffmpeg)" "$HOME/Library/Application Support/GIMP/3.2/plug-ins/audio-swarm/bin/"
```

Option B — download a ready-made macOS build of `ffmpeg` (for example from
<https://evermeet.cx/ffmpeg/> or <https://ffmpeg.org/download.html>) and place the file in the
plug-in's `bin` folder. If macOS refuses to run it ("cannot be opened because the developer
cannot be verified"), run once in Terminal:

```
xattr -d com.apple.quarantine "$HOME/Library/Application Support/GIMP/3.2/plug-ins/audio-swarm/bin/ffmpeg"
```

### 1.2 Install the plug-in

Copy the whole `audio-swarm` folder (it contains `audio-swarm.py` and `swarm_engine.py`) into
GIMP's plug-ins folder:

| System | Folder |
|---|---|
| Linux | `~/.config/GIMP/3.2/plug-ins/` |
| Linux (Flatpak) | `~/.var/app/org.gimp.GIMP/config/GIMP/3.2/plug-ins/` |
| Windows | `%APPDATA%\GIMP\3.2\plug-ins\` |
| macOS | `~/Library/Application Support/GIMP/3.2/plug-ins/` |

You can also find or add a folder in GIMP: **Edit → Preferences → Folders → Plug-ins**.

**Linux and macOS only:** make the script executable, otherwise GIMP silently ignores it:

```
chmod +x ~/.config/GIMP/3.2/plug-ins/audio-swarm/audio-swarm.py
```

(On macOS use the `Application Support` path from the table.) Do this again every time you
replace the file with a freshly downloaded copy.

Restart GIMP. The command appears at **Filters → Render → Audio-SWARM…**

### 1.3 The plug-in's `bin` folder

Inside the `audio-swarm` folder, create a folder named `bin` and put ffmpeg in it:

- Linux/macOS: `audio-swarm/bin/ffmpeg`
- Windows: `audio-swarm\bin\ffmpeg.exe`

Audio-SWARM checks, in this order: the `bin` folder, the `AUDIO_SWARM_FFMPEG` environment
variable, then your system PATH.

---

## 2. Quick start

1. Open or create an image (the canvas size is the output size).
2. *Optional:* make a rectangular selection to draw the wave only in that area.
3. Choose **Filters → Render → Audio-SWARM…**
4. Pick your audio file, adjust the settings, press **OK**.
5. A new layer **Audio-SWARM** appears on top. Done.

Everything can be undone with a single **Ctrl+Z**.

---

## 3. Where the wave is drawn

- **No selection:** the wave fills the whole canvas.
- **With a selection:** the wave fills the selection's *bounding box*, even if the selection
  has an irregular or stretched shape. The selection is restored afterwards.
- The layer is slightly larger than the box so the line is never cut off at the edges.
- Linear waves run left to right and are centered vertically. Circular waves form a ring
  centered in the box; in a wide box the ring becomes an ellipse.

---

## 4. Settings reference

### Audio file
The audio to draw. Its loudness over time becomes the wave's shape (start of song on the
left, or at the top of the ring, going clockwise).

### Mode
- **Linear** — a horizontal wave.
- **Circular** — a closed ring.

### Oscillation cycles (1–1000, default 24)
How many full waves fit along the line (or around the ring). More cycles = denser, finer
wave. Large canvases (for example 12000 px wide) look best with a lot more cycles.

### Amplitude (0.01–1, default 0.6)
How tall the wave is, as a fraction of the available height (linear) or ring thickness
(circular). 1 uses all the space. Very high values plus a thick line may touch the edges.

### Compression (−1 to 1, default 0)
Squeezes the oscillations together.
- **0** — evenly spaced cycles.
- **Positive** — cycles bunch up toward the center, with wider spacing at the ends.
- **Negative** — cycles bunch up toward the ends.

### Wave shape
The basic form of each oscillation:
- **Sine** — smooth and rounded.
- **Triangle** — straight diagonal sides, pointed peaks.
- **Sawtooth** — rises slowly, drops sharply (a saw blade).
- **Square** — flat tops and bottoms with steep sides.

### Peak roundness (0–1, default 0.5)
How rounded the peaks are.
- **1** — fully rounded (a pure sine for the Sine shape).
- **0** — sharp, pointed peaks and crisp edges (the "real" triangle, sawtooth or square).
- In between, you get a softened version of the chosen shape.

The default is 0.5 so that the effect of the shape is visible right away.

### Envelope
How the music's loudness shapes the wave. All of them except **Flat** follow the audio, so
different songs give different pictures.

| Envelope | Effect |
|---|---|
| **Follow audio** (default) | Height follows the loudness of the track as it is. |
| **Soft** | Smoother, with quiet and loud parts closer together. A calmer wave. |
| **Sharp** | Stronger contrast: loud parts stand out, quiet parts shrink. A punchier wave. |
| **Bell** | Follows the audio but is strongest in the middle and fades toward both ends. |
| **Edges** | Follows the audio but is strongest at the ends and quiet in the middle. |
| **Fade in** | Follows the audio, growing from nothing at the start. |
| **Fade out** | Follows the audio, shrinking to nothing at the end. |
| **Flat (no audio)** | Constant height, ignoring the music. A pure mathematical wave. |

### Line width (px, 0.5–500, default 3)
Thickness of the line in pixels. On big canvases use a larger value.

### Color
- **Foreground color** — uses the current GIMP foreground color. Change it in the toolbox
  before running.
- **Active gradient (left to right)** — colors the wave with the currently selected GIMP
  gradient, from the left edge of the box to the right edge. Pick the gradient in the
  Gradients dialog first (and use its reverse option there if you want it flipped).

### Lock transparency for easy recolor (unchecked by default)
Locks the new layer's alpha channel (the same as the "lock alpha" padlock in the Layers
dialog). With it on, any fill or gradient you apply later colors only the wave and never
touches the transparent areas, so recoloring is one click. Leave it off if you want to paint
freely outside the line.

### Circular-only settings
Used only when Mode is **Circular**.
- **Inner radius (0.05–0.97, default 0.35)** — where the ring starts, as a fraction of the
  box's half-size.
- **Outer radius (0.10–0.98, default 0.85)** — where the ring ends. It must be larger than
  the inner radius. The wave oscillates between the two.
- **Rotation (−360 to 360°, default 0)** — turns the ring. The song starts at the top.

---

## 5. What you get

- **Layer "Audio-SWARM"** — transparent background, on top of the layer stack. Put a
  picture or color layer *below* it for a background.
- **Path "Audio-SWARM wave"** (Paths tab) — the exact vector wave. You can re-stroke it
  with another brush, gradient or color using **Edit → Stroke Path**, or delete it.
- Your selection is untouched afterwards.

---

## 6. Tips

- **Recolor later:** tick *Lock transparency*, then use a fill, gradient, or **Colors**
  adjustments on the layer.
- **Looks too thin or thick:** change *Line width*. It is in pixels, so it depends on your
  canvas size.
- **Experimenting:** there is no live preview. Run it, press **Ctrl+Z** if you don't like the
  result, change a setting and run again. GIMP remembers your last settings.
- **Vinyl or radar look:** Circular + Sine + many cycles + a thin ring (inner 0.6, outer 0.8).
- **Sharp "sound spike" look:** Sawtooth or Square + Peak roundness 0.1 + Envelope Sharp.
- **Calm, clean wave:** Sine + Peak roundness 1 + Envelope Soft.
- **Pure geometric pattern:** Envelope Flat.

---

## 7. Troubleshooting

| Problem | What to do |
|---|---|
| The menu entry is missing | Linux/macOS: run `chmod +x` on `audio-swarm.py`. Check the folder is `plug-ins/audio-swarm/audio-swarm.py` (the plug-in must sit inside a folder with the same name). Restart GIMP. |
| "ffmpeg was not found" | Install ffmpeg (section 1.1) or put it in `audio-swarm/bin`. Restart GIMP. |
| "Could not read audio" | The file may be damaged or have no audio. Try another file. |
| Wave is cut at the edges | Lower *Amplitude* or *Line width*. |
| Gradient colors the transparent area too | Tell the developer; this depends on your GIMP version. |
| Still stuck | Start GIMP from a terminal and look for lines mentioning `audio-swarm`; report them. |

---

## 8. Limits of version 1

- One audio file per run (no batch).
- Sinusoidal waves only (linear and circular).
- The gradient always runs left to right. For other directions, leave *Lock transparency* on
  and apply your own gradient with the Gradient tool.
- No live preview.

---

### Window size

The Audio-SWARM dialog opens at 600 × 750 pixels the first time. Drag its edges to resize it:
the plug-in remembers the size you chose and reopens at that size.

The size is stored in a small file, `audio-swarm-window.json`, in GIMP's user folder:

| System | File |
|---|---|
| Linux | `~/.config/GIMP/3.2/audio-swarm-window.json` |
| Linux (Flatpak) | `~/.var/app/org.gimp.GIMP/config/GIMP/3.2/audio-swarm-window.json` |
| Windows | `%APPDATA%\GIMP\3.2\audio-swarm-window.json` |
| macOS | `~/Library/Application Support/GIMP/3.2/audio-swarm-window.json` |

To go back to the default size, delete that file.

---

## License

Audio-SWARM for GIMP — Copyright (C) 2026 Patrice Laborda (PixLab)

Licensed under the **GNU Affero General Public License, version 3 or later (AGPL-3.0-or-later)**.

This is free software made in the hope that it will be useful, but **without any warranty**;
without even the implied warranty of merchantability or fitness for a particular purpose.
You are free to use, study, share and modify it under the terms of the license:
<https://www.gnu.org/licenses/agpl-3.0.html>

ffmpeg is a separate program with its own license and is not part of Audio-SWARM.
