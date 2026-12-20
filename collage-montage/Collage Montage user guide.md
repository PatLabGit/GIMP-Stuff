

# Collage Montage – User Guide

A GIMP 3 plug-in that turns the layers of an image into photo collages or captioned contact sheets.

Collage Montage offers several ways to arrange photos, control their size and appearance, fill shapes, create multiple pages, and produce different layouts from the same collection of images.

It adds two commands under **Filters → Combine**:

- **Collage Montage…** – arrange photos into a collage.
- **Contact Sheet…** – arrange photos into captioned thumbnail pages.

---

## Table of Contents

1. [Installation](#1-installation)
2. [Preparing Your Photos](#2-preparing-your-photos)
3. [Creating Your First Collage](#3-creating-your-first-collage)
4. [Canvas Settings](#4-canvas-settings)
5. [Photo Sizing and Layout](#5-photo-sizing-and-layout)
6. [Photo Style](#6-photo-style)
7. [Favourites](#7-favourites)
8. [Shapes and Overlap](#8-shapes-and-overlap)
9. [Variation and Optimisation](#9-variation-and-optimisation)
10. [Multiple Pages](#10-working-with-multiple-pages)
11. [Preview and Build Controls](#11-preview-and-build-controls)
12. [Practical Tips](#12-practical-tips-for-collages)
13. [Contact Sheet Introduction](#13-what-is-contact-sheet?)
14. [Contact Sheet Page Settings](#14-page-settings)
15. [Contact Sheet Photo Settings](#15-contact-sheet-photo-settings)
16. [Text and Captions](#16-text-and-captions)
17. [Contact Sheet Preview](#17-contact-sheet-preview)
18. [Troubleshooting](#18-troubleshooting)

---

## 1. Installation

Install the plug-in once:

1. Open GIMP and go to **Edit → Preferences → Folders → Plug-ins**.
2. Identify your personal plug-in folder.
3. Inside that folder, create a directory named `collage-montage`.
4. Place `collage-montage.py` inside it.

The resulting structure should look like this:

```text
plug-ins/
└── collage-montage/
    └── collage-montage.py
```

5. On Linux and macOS, make the Python file executable:

```bash
chmod +x collage-montage.py
```

6. Restart GIMP.

Both commands should now be available under **Filters → Combine**.

## 2. Preparing your photos

Each photo must be on its own layer.

The easiest way to prepare an image is:

1. Choose **File → Open as Layers…**
2. Select the photos you want to use.
3. GIMP loads each photo as a separate layer.
4. Hide any layers that should not be included.

By default, hidden layers are excluded. You can enable **Include hidden layers** if you want them included.

**Important:** A normal background layer will also be treated as a photo if it is included. Hide it unless you intend to use it in the collage.

Layers can also be placed inside layer groups. The plug-in searches inside groups for usable photo layers.

## 3. Creating your first collage

1. Open your image containing the photo layers.
2. Select **Filters → Combine → Collage Montage…**
3. Choose a canvas preset.
4. Select an arrangement.
5. Click **Preview** to inspect the proposed layout.
6. Click **Build collage** when satisfied.

The default output is a new image. Your original image and its layers remain untouched.

You can also choose **Rearrange this image** to work directly on the current image. This option is not available for multi-page, shape or path-based results.

## 4. Canvas settings

### Output

Choose how the result is created:

- **New image:** creates a separate image. This is the default and safest option.
- **Rearrange this image:** resizes and rearranges the current image.

### Canvas preset

Choose a predefined canvas size:

- A0, A1, A2, A3 or A4.
- Square 1080.
- Full HD.
- 4K.
- Custom.

### Orientation

Choose portrait or landscape.

### DPI

Sets the image resolution. The default is 300 DPI. The permitted range is 72 to 1200 DPI.

For print work, 300 DPI is a common choice.

### Canvas width and height

These values are used when the canvas is set to Custom. Changing the dimensions also switches the preset to Custom.

### Add a background colour

Enable this option to add a solid background behind the photos.

The **Background colour** setting determines the colour used.

### Split into pages

Useful when working with a large collection of photos.

There are three modes:

- **No: one collage:** all photos are arranged on one canvas.
- **By photos per page:** creates pages containing the specified number of photos.
- **By number of pages:** divides the photos across the requested number of pages.

See section 10 for more information.

### Flatten when done

Merges the finished collage into one layer.

Leave this disabled if you want to adjust individual photos afterwards.

When several pages are generated, the results are always flattened.

## 5. Photo sizing and layout

### Photos sizing mode

Two sizing modes are available.

**Auto fit**

Keeps the canvas dimensions and calculates the photo sizes needed to fit the layout.

This is generally the best choice when preparing an image for printing at a specific paper size.

**Auto canvas**

Uses the photo size percentage to determine the canvas dimensions.

This is useful when you want to preserve a chosen proportion of the original photo sizes rather than fit everything into a fixed canvas.

### Photo size (% of original)

Controls the size of the photos in Auto canvas mode.

- 100% means original photo dimensions.
- 50% means half the original width and height.
- 25% means one quarter of the original width and height.

Remember that reducing both dimensions to 50% produces an image with approximately one quarter of the original pixel area.

### Size balancing

Controls how much the relative sizes of the photos are equalised.

- 0% preserves their relative sizes.
- 100% makes their areas approximately equal.

Intermediate values provide a compromise.

For collections containing photos with very different dimensions, values around 50–70% can be useful.

### Resize quality

Choose the interpolation method used when resizing photos:

- None
- Linear
- Cubic
- NoHalo
- LoHalo

Cubic is the default. NoHalo and LoHalo can take longer to process.

### Arrangement

Eight arrangements are available.

| Arrangement | Description |
|---|---|
| **Mosaic: free** | Photos are arranged edge to edge, with no empty holes. Their sizes adapt to the available space. |
| **Small in the centre** | Smaller photos are placed towards the centre, with larger photos towards the outside. |
| **Big in the centre** | Larger photos are concentrated in the centre. |
| **Rings** | Photos are arranged in bands around the centre. |
| **Balanced** | Larger photos are distributed across the layout. |
| **Frame** | Photos are arranged around the edges, leaving an empty centre. |
| **Grid** | Photos are placed in identical boxes. |
| **Scattered prints** | Photos overlap and are randomly rotated, like printed photographs spread across a table. |

**Rings** is intended for collections of approximately 60 photos or more. With fewer photos, the ring structure may not be clearly visible.

### Size contrast

Controls the difference between the largest and smallest photos in the centre-based arrangements and Rings.

The available range is 150–500%.

### Frame opening

Controls the size of the empty centre in the Frame arrangement.

This setting applies only to Frame.

### Grid box shape

Choose the shape of the boxes:

- Auto: follows the proportions of most photos.
- Landscape.
- Portrait.
- Square.

### Grid fit

Two options determine how photos fit inside the boxes:

- **Borders:** keeps the entire photo visible.
- **Crop:** fills the box by cutting away the excess edges.

Crop is the exception to the general rule that photos are not cropped.

### Space between photos

Controls the gap between photos, from 0 to 500 pixels.

### Outer margin

Controls the space between the photos and the edge of the canvas, from 0 to 500 pixels.

## 6. Photo style

### Tilt

Three modes are available:

- **Off:** photos remain straight.
- **Same angle for all photos:** applies the same rotation to every photo.
- **Random angle per photo:** gives each photo an individual rotation.

For a shared angle, negative values tilt left and positive values tilt right. The permitted range is -90° to 90°.

For random tilt, the maximum angle is adjustable from 1° to 15°.

A 90° rotation turns the photos without losing space in the layout calculation.

### Rounded corners

Enable rounded corners and adjust the radius as a percentage of the shorter side of each photo.

A radius of 50% turns a square photo into a circle.

### Border width and colour

Add a border around each photo.

The width can be set from 0 to 100 pixels. A value of 0 disables the border.

### Shadow

Adds a shadow beneath each photo.

Available controls:

- **Shadow opacity:** 0–100%.
- **Shadow direction:** 0–360°.
- **Shadow distance:** 0–100 pixels.
- **Shadow softness:** 0–50 pixels.

The default shadow is disabled.

Shadows require additional processing, particularly with large collections.

## 7. Favourites

You can mark selected photos as favourites using GIMP's layer colour tags.

1. Open the Layers panel.
2. Right-click the layer you want to mark.
3. Select **Color Tag**.
4. Choose any colour.

Every layer with a colour tag is treated as a favourite.

No special layer names are required.

### Favourite size

Controls how much larger favourite photos become.

The default is 150%, which makes them approximately 1.5 times wider and taller.

### Favourite position

Choose how favourites are placed:

- **Follow the arrangement:** their positions follow the selected layout.
- **Centre:** places favourites towards the centre.
- **Spread evenly:** distributes favourites across the collage.

In Scattered prints, favourite photos are always placed on top.

## 8. Shapes and overlap

Collage Montage can fill a selection, a path or the opaque part of a layer with photos.

When a shape is selected, the normal Arrangement setting is unavailable. Set **Fill a shape** to No shape to return to the normal arrangements.

### Fill a shape

Four sources are available:

**The current selection**

Create any selection in GIMP, such as:

- Rectangle Select.
- Ellipse Select.
- Free Select.
- Other selection tools.

The photos fill the selected area.

**The path, as a shape**

Draw a closed path and select it in the Paths panel.

If no path is selected, the first visible path is used.

The photos fill the inside of the path.

**The top layer: its opaque part**

Place a shape layer at the top of the layer stack.

The layer must have transparency. Its opaque areas define the shape that the photos will fill.

This layer is used as the shape, not as a photo.

If the layer is fully opaque, the plug-in reports an error because no shape can be identified.

**The path, as a line**

Draw a path, either open or closed.

Photos are arranged along the path. The first point drawn is where the photos start.

### Shape filling

Two methods are available:

- **Tidy rows:** places photos in neat rows. This is best suited to collections of 100 photos or more.
- **Scattered prints:** creates a loose, overlapping arrangement. This is intended for 30 photos or more.

For a path line, Tidy rows creates one neat row of equal-height photos. Scattered prints distributes photos loosely around the line.

### Shape edge

Choose how photos interact with the outline:

- **Whole photos:** photos remain intact, even if they extend beyond the shape.
- **Cut to shape:** photos are trimmed at the outline.

Cut to shape works best with reasonably large, smooth shapes. Very small shapes may produce blocky edges.

### Path-specific settings

These settings apply when using The path, as a line.

**Order along the path**

Determines the order in which photos are placed:

- Bottom to top of the layer stack.
- Top to bottom of the layer stack.
- Random, controlled by the seed number.

The first photo is placed at the first point of the path.

**Turn photos to follow the path**

When enabled, photos rotate to follow the direction of the path.

**Rows along the path**

Sets the number of rows from 1 to 3.

With multiple rows, photos zigzag along the path and can occupy more space.

**Spread across the path**

Controls how far photos wander sideways from the line when using Scattered prints.

### Scattered prints settings

These settings control the overlapping layout:

- **Overlap:** controls how much photos cover one another.
- **Rotation, up to:** sets the maximum random rotation angle.
- **Allow photos outside the canvas:** permits photos to extend beyond the canvas edges.

The Scattered prints flatten option is enabled by default. Disable it if you want to keep individual photo layers for further editing.

## 9. Variation and optimisation

### Optimisation effort

Controls how much effort the plug-in spends trying different layouts.

The range is 1–5. Higher values try more layouts and take longer.

### Seed number

The seed controls the randomisation used for photo placement and arrangement.

Its permitted range is 0–999999.

Using the same seed, photos and settings produces the same layout.

The Preview's Reshuffle button increases the seed by one to generate another arrangement.

The seed and arrangement are also saved in the resulting image's comment.

## 10. Working with multiple pages

For large photo collections, use **Split into pages** on the Canvas tab.

Two methods are available:

**By photos per page**

Specify how many photos should appear on each page.

**By number of pages**

Specify how many pages you want. The photos are divided between them.

### Photos on the pages

Choose:

- **In layer order:** photos follow their layer order.
- **Mixed:** pages receive a similar mix of large and small photos.

Each page opens as a separate flattened image, named:

`Collage, page i of N`

The maximum is 50 pages.

### Important while processing

GIMP gives focus to each newly created page window while the plug-in works.

Do not launch the plug-in again or interact with the new windows before processing has finished.

To watch the progress bar, click the original image.

The Preview window includes Previous page and Next page buttons when several pages are involved.

## 11. Preview and build controls

### Preview

The Preview displays a simplified representation of the proposed layout using coloured rectangles.

It shows:

- The proposed arrangement.
- The final canvas dimensions.
- How much the photos will be resized.
- An estimate of the memory required.

Favourite photos are outlined in red.

Shadows are not drawn in the Preview.

The Preview window can be enlarged.

### Reshuffle

Creates another arrangement using a new seed number.

### Back to settings

Returns to the settings window so you can change the options.

### Build collage

Creates the final image using the displayed layout.

You can also use **Build collage** directly from the settings window without opening the Preview.

## 12. Practical tips for collages

**For printing**

Use Auto fit and choose a paper preset. At 300 DPI, a 10-pixel gap is less than 1 mm. For a more visible gap, try 30–60 pixels.

**For online sharing**

Use one of the screen presets, such as Full HD or 4K.

**For very large images**

Images exceeding approximately 300 megapixels trigger a warning with the proposed dimensions.

Return to the settings and reduce the photo size, use a smaller canvas or choose Auto fit.

**When photos appear too soft**

The plug-in may have enlarged small photos to fill their allocated spaces.

If the Error Console reports that some photos were enlarged, try a smaller canvas or Auto canvas.

**When a photo has an unexpectedly large gap around it**

The layer may contain transparent borders around the visible photo.

Use **Layer → Crop to Content** to remove them.

**When the layout does not have enough room**

Try reducing the spacing or changing the canvas dimensions.

**When settings seem stuck**

Use **Reset → Factory Defaults** in the settings window.

---

# Contact Sheet

## 13. What is Contact Sheet?

Contact Sheet creates captioned pages containing all the selected photo layers in equal-sized boxes.

It is useful for:

- Reviewing a large collection of photographs.
- Creating a visual index of images.
- Producing proof sheets.
- Comparing photos while keeping their filenames visible.

Open it through:

**Filters → Combine → Contact Sheet…**

Each page is created as a separate flattened image, named:

`Contact sheet, page i of N`

The plug-in does not crop photos. Each photo is fitted into its box and positioned above its caption.

## 14. Page settings

### Page size

Choose a predefined size:

**Paper formats**

- A0, A1, A2, A3, A4, A5 and A6.
- US Letter.
- US Legal.
- US Tabloid.
- US Executive.

**Screen formats**

- HD.
- Full HD.
- QHD.
- UHD 4K.
- 8K.
- Square.

You can also select Custom.

### Orientation

Choose portrait or landscape.

### DPI

Sets the page resolution, from 72 to 1200 DPI. The default is 300 DPI.

### Page width and height

Used when Custom is selected.

### Page colour

Sets the background colour of the contact sheet.

### Outer margin

Controls the space between the boxes and the edge of the page.

### Space between boxes

Controls the gap separating the individual photo boxes.

## 15. Contact sheet photo settings

### Columns and rows

Specify the number of columns and rows in the grid.

The available ranges are:

- Columns: 1–30.
- Rows: 1–40.

### Pages

Two modes are available:

**As many as needed: columns × rows per page**

The number of pages is calculated automatically from the number of photos and the grid dimensions.

**A number of pages**

Specify the desired page count. The number of rows is adjusted to accommodate the photos.

### One photo per page, repeated to fill the grid

When enabled, each page displays one photo repeatedly to fill the grid.

For example, 40 photos produce 40 pages, each showing one photo repeated in its boxes.

### Photo order

Choose the order in which photos are placed:

- **Layer order, top layer first.**
- **Layer order, bottom layer first.**
- **By layer name, A to Z.**
- **By layer name, Z to A.**

### Resize quality

Choose the interpolation method:

- None.
- Linear.
- Cubic.
- NoHalo.
- LoHalo.

Cubic is the default.

### Border around photos

Adds a border around each photo box.

The width can be set from 0 to 50 pixels. You can choose the border colour.

### Include hidden layers

Disabled by default. Enable it to include hidden photo layers.

## 16. Text and captions

### Caption: layer name

Displays the layer name beneath each photo. This is normally the original filename when photos were imported as layers.

### Show the extension

Adds the filename extension, such as `.jpg`, to the caption.

### Caption: number x / out of y

Adds the photo's position and the total number of photos.

For example:

`12 / 194`

### Caption size

Controls the caption size as a percentage of the box height.

The permitted range is 2–20%.

### Font and text colour

Choose the font and colour used for captions.

Long filenames are shortened in the middle to fit the available space.

### Title

Adds a title at the top of each page.

Leave the title field empty if you do not want one.

### Title size

Controls the title size as a percentage of the page height.

### Footer: Page i of N

Adds a page number at the bottom of each page.

## 17. Contact Sheet preview

The Preview button displays the proposed pages, including:

- Photo boxes.
- Captions.
- Page title.
- Page footer.

When more than one page is available, use Previous page and Next page to navigate through the preview.

Once satisfied, build the contact sheet.

The maximum number of pages is 100.

## 18. Troubleshooting

If something goes wrong, open:

**Windows → Dockable Dialogs → Error Console**

When reporting a problem, include:

- The exact error message.
- The settings you used.
- The number of photo layers.
- The GIMP version.

This information is much more useful than a report saying that it simply did not work.

---

**Collage Montage**  
A GIMP 3 plug-in for arranging photo layers into collages and contact sheets.


