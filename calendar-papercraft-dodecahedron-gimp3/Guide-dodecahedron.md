## Papercraft calendar: a paper dodecahedron calendar

This script creates a printable **net** (a flat pattern) of a dodecahedron, the 12-faced solid. Each of the 12 faces carries one month of the calendar. Print it, cut it out, fold it and glue it to get a desk calendar. You can also put a picture on each face.

Menu: **Filters > Render > Calendar > Papercraft calendar (dodecahedron)...**

> **Requirement:** this script draws the months with *Calendar Month*, so `calendar-gimp3.scm` must be in the same scripts folder. If it is missing, the script shows a message and stops.

Download `calendar-gimp3.scm`  here > https://github.com/PatLabGit/GIMP-Stuff

### Installation

Put both files in your GIMP 3.2 scripts folder, then restart GIMP:

- Windows: `%APPDATA%\GIMP\3.2\scripts`
- Linux: `~/.config/GIMP/3.2/scripts`
- macOS: `~/Library/Application Support/GIMP/3.2/scripts`

The script creates its own **new image**. You do not need to open an image first.

### Quick start

1. Open **Filters > Render > Calendar > Papercraft calendar (dodecahedron)...**
2. Choose the **Language** and the **Year**.
3. Leave the other options at their defaults and click **OK**.
4. A new image opens with the 12 faces, each holding one month.

### Options

| Option | What it does |
|---|---|
| **Edge length** | Length of one side of a pentagon, in pixels (100 to 1500, default 400). The image size is 6 × edge wide and 8 × edge tall. |
| **Banner format** | How the month and year are written on each face (see below) |
| **Language** | Language of month and day names (20 languages) |
| **Year** | Year of the calendar (1753 to 2099) |
| **Sunday first** | Check it if weeks start on Sunday, uncheck for Monday |
| **Day format** | Weekday names as 1, 2 or 3 letters (`S M T`, `Su Mo Tu`, `Sun Mon Tue`) |
| **Layout** | How a month that needs six week-rows is handled (see below) |
| **Text font** | Font for the month, year and weekday names |
| **Number font** | Font for the dates |
| **Font Size (% of maximum)** | Size of the date numbers, as a percentage of the largest size that fits in a cell |
| **Right Justify** | Aligns one-digit dates with two-digit ones |
| **Date Position** | Where the number sits inside its cell (top-left, center, bottom-right and so on) |
| **Use facet image** | Put pictures on the faces (see below) |
| **Facet image** | The image whose layers are used as pictures |
| **Scale pictures to fill the faces** | Resizes each picture so that it covers its face |

### Banner format

The banner is the month and year text on each face.

| Choice | Result |
|---|---|
| **Year at bottom** | Month name above the grid, year below it |
| **Year then Month (horiz)** | One line above the grid: `2027  January` |
| **Month then Year (horiz)** | One line above the grid: `January  2027` |
| **Year over Month equal size** | Two lines above the grid, same size |
| **Large Month under Year** | Two lines, with the month larger than the year |
| **Small Month under Year** | Two lines, with the year larger than the month |

The text size is chosen so that the **longest** month name still fits. All twelve faces therefore have the same text size.

### Layout (weeks per month)

| Choice | Result |
|---|---|
| **Allow 6-week span** | A sixth row appears only when the month needs it |
| **Force 6-week span** | Every month has six rows, so all grids look the same |
| **Wrap Week 6 to Week 1** | The last days go into the first row, in the empty cells |
| **Wrap Week 6 to Week 5** | The last days share cells in the fifth row (for example 23/30) |

The two "wrap" choices keep the grid at five rows. That is useful on a small face.

### Using your own pictures

1. Open your pictures in GIMP as **layers of one image**. The easiest way is **File > Open as Layers...** and select all your pictures.
2. Put them in the order you want. **The bottom layer goes to January**, the next one up to February, and so on.
3. In the dialog, check **Use facet image** and select that image in **Facet image**.
4. Choose whether to check **Scale pictures to fill the faces**.

Things to know:

- **Fewer than 12 layers:** the pictures repeat from the start. With 4 pictures, January and May use the same one.
- **More than 12 layers:** only the first 12 are used, starting from the bottom.
- **Scale pictures to fill the faces (checked):** each picture is resized so it covers the face completely, and the extra is cropped. The picture is centered.
- **Scale pictures to fill the faces (unchecked):** the picture keeps its size and its top-left part is used. A picture smaller than the face leaves part of the face empty.
- A **layer group** counts as one picture.
- Your picture image is **not modified**.
- If **Use facet image** is checked but no valid image is selected, you get a message and the calendar is created without pictures.

### What you get

The new image has these layers (top to bottom):

| Layer | Content |
|---|---|
| **Folds** | The grey outlines of the faces and the glue tabs |
| **All text** | All the month banners and calendar grids |
| **All facets** | Your pictures (only if you used them) |
| **Background** | Plain fill with your current background color |

The **Paths** tab also holds one path per face, named after its month, and four paths named `tab-mar`, `tab-apr`, `tab-may` and `tab-jun`. You can use them to make selections.

You can hide, move or recolor layers, for example hiding **Folds** to remove the lines. The text is merged into one layer, so it can no longer be edited as text. To change the year or the language, run the script again.

### Tips for a good result

- **Colors:** the background uses your **background color**. The text uses your **foreground color**, so for white text on dark pictures set both colors before running the script.
- **Size for printing:** the image is in pixels, so choose a print size in **Image > Print Size**. For example, with an edge length of 400 pixels at 300 ppi, each side of a face is about 3.4 cm (1.3 in). With 1500 pixels it is about 12.7 cm (5 in). A big edge length gives sharper text and pictures when you print large.
- **Pictures:** use pictures at least as large as the faces, about 1.6 × the edge length wide, so they stay sharp.

### Assembling

1. Print the image and cut along the **outer outline** of the whole net.
2. Fold along the grey lines.
3. Glue the tabs first. There are 8 of them.
4. A dodecahedron has 19 seams in total, so you need to **tape the remaining seams**.

I have not assembled a paper model from this net, so this part comes from the geometry and not from testing.

### Troubleshooting

| Problem | Solution |
|---|---|
| Message "needs calendar-gimp3.scm" | Put `calendar-gimp3.scm` in the same scripts folder and restart GIMP |
| The script is not in the menu | Check the folder is the `3.2` one and restart GIMP |
| Message "No facet image" | Select the image that holds your pictures in **Facet image** |
| Odd values in the dialog after an update | Click **Reset** |
| Text is too small | Use a shorter banner format, or a larger edge length |
