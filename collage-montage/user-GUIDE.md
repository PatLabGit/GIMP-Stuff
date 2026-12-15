# Collage Montage: User Guide (GIMP 3.2)

**Collage Montage** (`python-fu-collage-montage`) is a Python plug-in for GIMP 3.2 that packs every photo layer in an image into a structured collage without cropping or distortion (except in **Grid** mode when **Grid fit** is set to **Crop**). You can find it under **Filters > Combine > Collage Montage...**.

---

## Installation

GIMP 3 requires each plug-in script to live inside its own subdirectory matching the plug-in's base name:

1. Create a folder named `collage-montage` inside your GIMP 3.2 `plug-ins` directory (for example, `.../GIMP/3.2/plug-ins/collage-montage/` on Windows or your GIMP 3.2 user plug-ins folder on Linux/macOS).
2. Place `collage-montage.py` inside `collage-montage/collage-montage.py`.
3. On Linux/macOS, make sure the file is executable (`chmod +x collage-montage.py`).
4. Restart GIMP 3.2 so it scans and registers the procedure.

---

## Preparing Your Image

* **Layers become photos:** Every non-group pixel layer in the active image is treated as a separate photo. Layer groups are searched recursively.
* **Hidden layers:** By default, hidden layers are skipped unless you enable **Include hidden layers**.
* **Favourites:** Any layer that has a **colour tag** set in GIMP (anything other than *None*) is automatically treated as a **favourite**, allowing you to boost its size and influence its placement.

---

## Quick Start

1. Open an image containing the photo layers you want to arrange.
2. Colour-tag any standout photos you want to feature as favourites (optional).
3. Go to **Filters > Combine > Collage Montage...**.
4. Configure your **Canvas**, **Photos & Layout**, and **Favourites and variation** tab's options.
5. Click **Preview** to inspect a rectangle layout preview, reshuffle variations, or go back, or click **Build collage** to generate the result directly.

---

## Settings Reference

The plug-in dialog is organized into four tabs. Controls that do not apply to your current arrangement or sizing mode are greyed out automatically.

### 1. Canvas

| Option | Range / Choices | Default | Description |
| :--- | :--- | :--- | :--- |
| **Output** | *New image*, *Rearrange this image* | *New image* | Creates a new RGB image or resizes and rearranges the current image in place (wrapped in an undo group). |
| **Canvas preset** | *A0*, *A1*, *A2*, *A3*, *A4*, *Screen: square 1080*, *Screen: Full HD*, *Screen: 4K*, *Custom (sliders)* | *A2* | Sets canvas dimensions from standard print sizes (at the chosen DPI) or screen resolutions. Adjusting width/height sliders switches this to *Custom (sliders)*. |
| **Orientation** | *Portrait*, *Landscape* | *Portrait* | Swaps width and height for presets. |
| **DPI** | `72` – `1200` | `300` | Sets image resolution and converts print presets (`A0`–`A4`) from millimetres to pixels. |
| **Canvas width (px)** | `100` – `60000` | `4961` | Target canvas width in pixels. |
| **Canvas height (px)** | `100` – `60000` | `7016` | Target canvas height in pixels. |
| **Add a background colour** | On / Off | On | Adds a bottom `Background` layer filled with the selected colour. |
| **Background colour** | Colour picker | White | Colour used for the `Background` layer when enabled. |

### 2. Photos and Layout

#### Layout

| Option | Range / Choices | Default | Description |
| :--- | :--- | :--- | :--- |
| **Arrangement** | *Mosaic: free*, *Small in the centre*, *Big in the centre*, *Rings (60 photos or more)*, *Balanced: big photos spread out*, *Frame (empty centre)*, *Grid: identical boxes* | *Mosaic: free* | Chooses how photos are grouped, sized, and positioned across the canvas. |
| **Size contrast (%)** | `150` – `500` | `300` | Controls the size ratio between largest and smallest photos in centre and ring arrangements (*Small in the centre*, *Big in the centre*, *Rings*). |
| **Frame opening (%)** | `10` – `80` | `45` | Sets the relative size of the empty centre space in *Frame* mode (requires at least 4 photos). |
| **Grid box shape** | *Auto: follows most photos*, *Landscape*, *Portrait*, *Square* | *Auto* | Sets cell aspect ratio for *Grid* mode (*Auto* picks the typical aspect ratio of your photos). |
| **Grid fit** | *Borders: whole photo*, *Crop: fill the box* | *Borders* | In *Grid* mode, either fits each full photo inside its box with borders/padding or scales and crops to fill the box completely. |
| **Space between photos (px)** | `0` – `500` | `10` | Gap in pixels between adjacent photos/cells. |
| **Outer margin (px)** | `0` – `500` | `20` | Padding around the outer edges of the collage. |

#### Photos

| Option | Range / Choices | Default | Description |
| :--- | :--- | :--- | :--- |
| **Sizing mode** | *Auto fit: keep canvas, calculate resize*, *Auto canvas: average resize % sets the size* | *Auto fit* | *Auto fit* fits the layout into your specified canvas size; *Auto canvas* calculates canvas dimensions from your target resize percentage while preserving the chosen aspect ratio. |
| **Average resize (%)** | `1` – `100` | `50` | Used in *Auto canvas* mode to scale the overall collage size based on source photo areas. |
| **Size balancing (%)** | `0` – `100` | `0` | For *Mosaic*, *Balanced*, and *Frame*: `0` preserves relative photo area differences; `100` makes photo areas roughly equal. |
| **Resize quality** | *None*, *Linear*, *Cubic*, *NoHalo*, *LoHalo* | *Cubic* | Interpolation method used when scaling layers. |
| **Include hidden layers** | On / Off | Off | Includes layers whose visibility is turned off. |

### 3. Favourites and variation

| Option | Range / Choices | Default | Description |
| :--- | :--- | :--- | :--- |
| **Favourite size (%)** | `100` – `300` | `150` | Scales up colour-tagged favourite layers (`150` ≈ 1.5× width and height). In *Grid* mode, values above `100` let favourites span `2×2` or `3×3` cells. |
| **Favourite position** | *Follow the arrangement*, *Centre*, *Spread evenly* | *Follow the arrangement* | Controls where favourites are placed (not used in *Frame* mode). |
| **Optimisation effort** | `1` – `5` | `2` | Higher values evaluate more candidate layouts for a cleaner fit, taking longer to compute. |
| **Layout variation** | `0` – `9999` | `1` | Random seed controlling layout variations. In *Grid* mode, `1` preserves layer order while other seeds shuffle non-favourite layers. |

---

## Preview Window & Layout Diagnostics

Clicking **Preview** opens a **Collage preview** dialog before any layers are resized:

* **Visual map:** Shows placed rectangles with a red outline around **favourite** photos.
* **Summary metrics:** Displays photo and favourite counts, final pixel and cm dimensions at your chosen DPI, min/max resize percentages relative to original layers, canvas fill percentage, smallest photo side length (in px and mm), and an estimated minimum 8-bit pixel memory footprint.
* **Warnings:** Alerts you if photos are enlarged above `100.5%` (which may look soft), if constraints were automatically relaxed so the layout could fit, or if *Rings* is used with fewer than `60` photos.
* **Actions:** Choose **Back to settings**, **Reshuffle** (increments the seed and recomputes), or **Build collage**.

---

## Are photos ever enlarged?

**Yes, sometimes.** The plug-in fills the canvas, so a photo can end up bigger than its original (over 100%). It then looks softer. If that happens, the Preview text and a GIMP message say "Some photos were enlarged, up to X%".

**When it happens**

| Situation | Why |
|---|---|
| **Auto fit with few photos on a big canvas** | The photos must fill the space, so they grow. |
| **Size balancing at a high value** | Small photos are made closer to the bigger ones, so they grow. |
| **Favourite size above 100%** | Favourites are made larger than the other photos. |
| **Grid** | Every photo fills a box of the same size, so small photos grow. |
| **Auto canvas near 100%** | The mosaic is approximate, so a few photos can end up a little above 100%. |

**How to avoid it**
- Use a **smaller canvas** or more photos.
- Use **Auto canvas** with a photo size of 100% or less.
- Lower **Size balancing** and **Favourite size**.
- In **Grid**, use a smaller box size, or lower the canvas size.

> #### In other words, some photos may be enlarged if the canvas is too big compared to the combined size of the photos, if there aren't enough photos to fill it, or a combination of both.

---

## Troubleshooting Tips

* **"No layout fits" / grid doesn't fit:** Lower **Space between photos** or **Outer margin**, increase the canvas size, or switch to **Auto canvas**. If non-grid layouts still struggle, the solver automatically retries with relaxed size balance/contrast settings and notes that the layout was relaxed.
* **Frame mode error:** *Frame* requires **at least 4 photos**.
* **Soft/blurry enlarged photos:** If **Max resize %** exceeds `100%`, use a smaller canvas or enable **Auto canvas** with a lower **Average resize (%)**.
