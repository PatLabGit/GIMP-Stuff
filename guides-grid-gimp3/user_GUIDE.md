# Grid with Guides

**Grid with Guides** is a Script-Fu tool for creating evenly spaced horizontal and vertical guides in GIMP. You can build a grid based on the image canvas or the dimensions of the active layer.

## Installation

This script is compatible with **GIMP 3.2+**.

### 1. Download and install

Save the script as:

`guides-grid-gimp3.scm`, put it in a folder named the very same name `guides-grid-gimp3`

Place the whole in GIMP's user scripts folder.

**Linux**
```text
~/.config/GIMP/3.2/scripts/
```

**Windows**
```text
%APPDATA%\GIMP\3.2\scripts\
```

**macOS**
```text
~/Library/Application Support/GIMP/3.2/scripts/
```

If the `scripts` folder doesn't exist, create it.

**Important:** This is a Script-Fu script (`.scm`), not a regular GIMP plug-in. Put it in the `scripts` folder, not `plug-ins`.

### 2. Load the script

1. Close & Open GIMP if GIMP was opened
3. Open an image.
4. Find the script under **Image → Guides → Grid with Guides...**

If it doesn't appear, restart GIMP and check that the file is in the correct folder.

---

## How to use

Open **Image → Guides → Grid with Guides...** to access the settings.

### Based on

Choose what the grid should be calculated from:

- **Image Canvas:** Uses the full image dimensions.
- **Active Layer:** Uses the dimensions and position of the selected layer.

When using Active Layer, make sure you have a layer selected.

### Horizontal

Controls the number of divisions across the image width, or the horizontal spacing between guides, depending on the selected mode.

### Vertical

Controls the number of divisions across the image height, or the vertical spacing between guides.

### Mode

Two calculation modes are available:

**Number of Divisions**

Specify how many sections you want across the width and height.

For example:
- Horizontal: 4
- Vertical: 4

Creates a 4 × 4 grid.

**Spacing of Guides (px)**

Specify the distance between guides in pixels.

For example:
- Horizontal: 100 px
- Vertical: 100 px

Creates guides every 100 pixels horizontally and vertically.

### Border guides?

When enabled, additional guides are placed along the boundaries of the selected area.

- For Image Canvas, guides are placed along the image edges.
- For Active Layer, guides are placed along the layer boundaries.

This is particularly useful when working with individual layers or preparing elements for compositing.

---

## Tips

- Use **Number of Divisions** for evenly divided layouts.
- Use **Spacing of Guides** when you need precise pixel distances.
- Use **Active Layer** to create guides around a particular element without calculating the entire canvas.
- Enable **Border guides?** when you also need to mark the outer boundaries.

All guides are added to the current image and can be moved or removed using GIMP's standard guide tools.

The operation is grouped in the undo history, so you can undo the generated grid in one step.

---

## Credits

- **Original script:** Luigi Chiesa (2008), Public Domain.
- **Active Layer modification:** R. Antonishen (2012).
- **GIMP 3.2 compatibility update:** Patrice Laborda / PixLab (2026).

Original discussion and download:  
[ GIMP Chat – Grid of Guides](http://gimpchat.com/viewtopic.php?f=11&t=19515#p266574)

**License:** Public Domain.
