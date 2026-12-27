# Collage Montage: quick guide

A GIMP 3 plug-in that turns **all the layers of an image into a photo collage** or a **contact sheet**. Nothing is cropped or stretched (except Grid with *Crop* and *Cut to shape*), and the gaps between photos are exact.

It adds three menu entries, grouped in **Filters > Combine > Collage Montage & Shape** (restart GIMP to see the new group):
- **Collage Montage...** for collages.
- **Contact Sheet...** for captioned thumbnail pages (see section 10).
- **Shape Photos...** gives every photo its own shape: circle, heart, star... (see section 12).

---

## 1. Install (once)

1. In GIMP: **Edit > Preferences > Folders > Plug-ins**. Note your personal folder.
2. Inside it, create a folder named like the file (without `.py`), and put the file in it. Example: `collage-montage/collage-montage.py`.
3. Linux / macOS only: make the file executable (`chmod +x collage-montage.py`).
4. Optional, for another language: copy the `locales` folder into the same folder, next to the file (see section 13).
5. Restart GIMP.

## 2. Use (30 seconds)

1. **File > Open as Layers...** and pick your photos. One photo = one layer.
2. **Filters > Combine > Collage Montage & Shape > Collage Montage...**
3. Pick a canvas (for example **A2**), keep the other settings, click **Preview**.
4. Happy? Click **Build collage**. A new image opens. Your original layers are untouched.

---

## 3. Choose an arrangement

| Arrangement | What you get | Good for |
|---|---|---|
| **Mosaic** | Photos edge to edge, no holes. Sizes adapt. | Almost everything (the default) |
| **Small in the centre** | Small photos in the middle, bigger ones towards the edges | A focus on the centre |
| **Big in the centre** | The reverse | Big photos as the focal point |
| **Rings** | Bands around the centre: medium-large, medium, little, then large at the edge | 60 photos or more |
| **Balanced** | The big photos spread evenly | A varied look |
| **Frame** | Photos around the edge, **empty centre** | A title or a picture you add yourself |
| **Grid** | Identical boxes, like stamps on a sheet | A tidy, regular look |
| **Scattered prints** | Overlapping photos, a little turned, like prints on a table | A relaxed, natural look |
| **Diamonds: diagonal mosaic** | A square grid turned 45 degrees: every photo sits upright in a diamond, some photos get a bigger piece, and the pieces at the edge are cut by the canvas | A bold, modern look (travel posters, covers) |

**Rings** needs about 60 photos or more. With fewer, don't expect clear rings.

---

## 4. The settings, tab by tab

Settings that don't apply to your choices are **greyed out**. That's normal.

### Canvas
- **Output:** *New image* (safe, default) or *Rearrange this image*.
- **Canvas preset:** A0 to A4, screen sizes (square, Full HD, 4K) or *Custom*.
- **Orientation, DPI, width, height:** the sliders switch the preset to *Custom*.
- **Add a background colour / Background colour:** the colour behind the photos.
- **Split into pages:** *No*, *By photos per page*, or *By number of pages*. See section 7.
- **Flatten when done:** merges everything into one layer. Leave it off if you want to fine tune single photos afterwards. Several pages are always flattened.

### Photos & Layout
- **Arrangement:** see above. When a shape is chosen on the *Shapes and overlap* tab, a note at the top of this tab tells you that Arrangement is not available. Set *Fill a shape* to *No shape* to use it again.
- **Size contrast:** how different the sizes are, for the centre layouts and Rings.
- **Frame opening:** size of the empty centre (Frame only).
- **Grid box shape / Grid fit:** *Auto, Landscape, Portrait or Square* boxes. *Borders* keeps the whole photo, *Crop* fills the box and cuts the edges.
- **Space between photos:** 0 to 500 px.
- **Outer margin:** 0 to 500 px.
- **Photos sizing mode:**
  - **Auto fit:** the canvas stays as you set it, the photos are shrunk to fit. *Best for print.*
  - **Auto canvas:** the photo size sets the canvas size.
- **Photo size (% of original):** used by Auto canvas. **100% = original size = a huge canvas.** 25% is a quarter as wide and tall.
- **Size balancing:** 0% keeps the relative sizes, 100% makes areas about equal. For very mixed photos (DSLR next to old phone), try 50 to 70%.
- **Resize quality:** None, Linear, **Cubic** (default), NoHalo, LoHalo. NoHalo and LoHalo are slower but sharper.
- **Include hidden layers:** off by default.

### Photo style
- **Tilt:** off, the same angle for all photos, or a random angle for each (up to 15 degrees). 90 degrees turns the photos with no loss of space.
- **Rounded corners:** the radius is a percentage of the shorter side. 50% makes circles from square photos.
- **Stamp edge (0 = off):** cuts half round holes into the outer edge of the border, like the perforation of a postage stamp. A low value gives big holes, but few; a high value gives small holes, but many. The size follows the border width (a hole is never deeper than half the border), and with no border or a very thin one (under about 6 px) there are no holes. It works on rectangular photos and on the pieces of the Diamonds arrangement (the holes follow the diamond's sides, with one on each corner), but not on other shapes, and combines with tilt, shadow, the border fill and the background colour. A cream border, a little tilt and a soft shadow on a coloured background gives a stamp collection.
- **Border width and fill:** a frame around each photo. *Colour* uses the colour button on the same row, *Gradient* uses the gradient that is active in GIMP (choose or edit the gradient in GIMP before you start) and replaces the colour button by a **Gradient shape** list: Linear and Bi-linear run diagonally from the top-left to the bottom-right of each photo, the other shapes (Radial, Square, Conical, Shaped burst, Spiral) start in the middle of the photo. GIMP's Gradient tool options cannot be read by a plug-in, so Offset is always 0; Reverse and Repeat should be followed too, but I have not been able to test that, and *Blurred photo* uses a blurred, enlarged copy of the photo itself (slower with many photos). On shaped photos (hearts, circles... made with Shape Photos, or any layer with transparent parts) the border follows the outline of the shape, not the rectangle.
- **Shadow:** off by default. Colour (black by default), opacity, direction, distance and softness. The shadow follows the outline of shaped photos too. Slower with many photos.

### Shapes and overlap
- **Fill a shape:** the photos fill an outline. Choose where the shape comes from (section 6).
- **Shape filling:** *Tidy rows* (best with 100 photos or more) or *Scattered prints* (30 photos or more).
- **Shape edge:** *Whole photos* (nothing is cut) or *Cut to shape* (photos reach the edge and are trimmed to the outline).
- **Use all photos, whatever it takes:** off by default. If the photos do not fit the shape you get a message. With this ticked, a second, looser layout shrinks the photos and lets some stick out of the outline a little, so every photo is used. Tick *Cut to shape* as well to trim the parts that stick out.
- **Order along the path, Turn photos to follow the path, Rows along the path, Spread across the path:** for the path line (section 6).
- **Overlap, Rotation, Allow photos outside the canvas:** for Scattered prints.
- **Flatten when done:** for Scattered prints and shapes, ticked by default.

### Favourites and variation
- **Favourite size:** a favourite is made larger (150 = about 1.5 times wider and taller).
- **Favourite position:** follow the arrangement, centre, or spread evenly.
- **Diamonds only** (greyed out for the other arrangements): *Diamonds across* (0 = automatic, the size is chosen to match your number of photos), *Big diamonds* (% of the photos that get a bigger piece made of 2 or 4 cells; favourites get the biggest ones), *Pieces at the canvas edge* (keep them cut by the edge, or whole diamonds only), *Angle of the grid* (45 = true diamonds) and *Which part of the photo to keep* (centre, a little high for faces, or top). The space between photos is the normal *Space between photos*, and the border and shadow follow the diamonds. Tilt, rounded corners and the outer margin are not used.
- **Optimisation effort:** higher tries more layouts, and takes longer.
- **Seed number (0 to 999999):** changes the random part of the layout. The same seed, photos and settings give the same result. Reshuffle in the Preview adds 1 to it. It is also saved in the image comment of the result.

---

## 5. Favourites: mark them with a colour

In the Layers panel, **right-click a layer > Color Tag** and choose **any colour**. Every colour-tagged layer is a favourite. No renaming needed.
In Scattered prints, favourites are always on top.

---

## 6. Shapes: fill an outline with photos

Choose the source under **Fill a shape** (tab *Shapes and overlap*). The result always opens as a new image.

| Source | How to prepare it |
|---|---|
| **The current selection** | Make any selection (Free Select, Ellipse...). |
| **The path, as a shape** | Draw a closed path, select it in the Paths panel. If none is selected, the first visible path is used. |
| **The top layer: its opaque part** | Put the shape layer **last in the stack (at the top)**. It needs transparent areas: the photos fill the opaque part. It is **not** used as a photo. An opaque layer gives an error message. |
| **The path, as a line** | Draw a path (open or closed). The photos sit along it. The **first point you drew** is where the photos start. |

Then:
- **Tidy rows:** neat rows following the outline. On a path line: one row of equal-height photos.
- **Scattered prints:** loose and overlapping. On a path line, **Spread across the path** sets how far the photos wander sideways.
- **Rows along the path** (path line): 1 to 3 rows side by side. With more rows the photos zigzag along the path and can be bigger.
- **Order along the path** (path line): *Bottom to top* or *Top to bottom* of the layer stack, or *Random* (follows the seed).
- **Cut to shape** cuts along your original selection, path or layer at full size, so the edge is as smooth as the shape itself. A selection with hard edges gives a sharp cut; for a softer cut use **Select > Feather** first, or a shape layer with soft edges.

Tips: Tidy rows fills about 70 to 80% of a shape, because the rows stay straight. A very thin shape with many photos gives a "too small" message: use a bigger canvas or fewer photos.

---

## 7. Pages

Set **Split into pages** on the Canvas tab for many photos (by photos per page, or by number of pages).
- **Photos on the pages:** *In layer order* or *Mixed* (every page gets a similar mix of big and small photos).
- Each page opens as its own **flattened** image, named "Collage, page i of N".
- **Warning:** every new page window takes the focus while the plug-in works. **Don't run the plug-in again** and don't click around in the new windows until it has finished. To watch the progress bar, click the original image.
- The Preview has **Previous page / Next page** buttons.
- The limit is 50 pages.

---

## 8. Buttons

- **Preview:** shows the layout as coloured rectangles, with the final size, how much the photos are resized and the memory needed. The last line tells how many layers are used: *Photos used: 193 of 195 layers (1 used as the shape, 1 hidden)*. Hidden layers are skipped unless *Include hidden layers* is ticked. The Contact Sheet preview shows the same line. The window can be enlarged, and the plug-in remembers its size for next time, even after GIMP is restarted (separately for Collage and Contact Sheet; it never opens bigger than your screen). The sizes are kept in a small file, `collage-montage-windows.json`, in GIMP's user folder (for example `~/.config/GIMP/3.2`); delete it to go back to the default sizes. Red outlines are favourites. Shadows are not drawn in the Preview.
  - **Reshuffle:** a different layout.
  - **Back to settings:** returns to the tab you were on.
  - **Build collage:** creates the image.
- **Build collage** (settings window): builds without a preview.

---

## 9. Tips

- **For print:** use **Auto fit** with a paper preset. At 300 DPI, 10 px is less than 1 mm, so try 30 to 60 px for a visible gap.
- **For sharing online:** use the screen presets.
- **Huge image warning:** above about 300 megapixels you get a popup with the size. Choose **Back to settings** and lower the photo size, use a smaller canvas, or use Auto fit.
- **"Some photos were enlarged, up to 139%":** this message in the Error Console means small photos had to be enlarged to fill their space and may look soft. Use a smaller canvas or Auto canvas. Photos are only enlarged when the canvas is big compared with the photos. Under 100% means all are reduced.
- **A big gap around a photo:** its layer may have invisible transparent borders. Use **Layer > Crop to Content**.
- **Hide layers that aren't photos** (for example a background layer), or they will be placed as photos. The exception is the shape layer, which must be the top layer.
- **Not enough room:** the plug-in first evens out photo sizes and says so in the Preview. Less spacing gives a truer result.
- **Settings feel stuck?** In the settings window: **Reset > Factory Defaults**.

---

## 10. Contact Sheet

**Filters > Combine > Contact Sheet...** makes captioned pages of equal boxes, like a photographer's proof sheet. Each page is a new flattened image, named "Contact sheet, page i of N". The same warning as in section 7 applies: let it finish.

**Page tab**
- **Page size:** A0 to A6, US Letter, Legal, Tabloid, Executive, screen sizes (HD, Full HD, QHD, UHD 4K, 8K, square) or *Custom*. Orientation, DPI, width and height work like the collage.
- **Page colour, outer margin, space between boxes.**

**Photos tab**
- **Columns and Rows.**
- **Pages:** *As many as needed* (columns x rows photos per page), or *A number of pages* (the rows are worked out for you).
- **One photo per page, repeated to fill the grid:** every page shows one photo again and again. 40 photos make 40 pages.
- **Photo order:** layer order (top first), bottom first, or by layer name (A to Z, Z to A).
- **Border around photos:** a frame in the colour you choose.
- **Resize quality, Include hidden layers.**

**Text tab**
- **Caption: layer name** (the file name), with **Show the extension** to keep the `.jpg`.
- **Caption: number x / out of y**, for example `12 / 194`.
- **Caption size, font, text colour.** Long names are shortened in the middle.
- **Title** at the top of each page (leave empty for none), and **Title size**.
- **Footer: Page i of N.**

The **Preview** button shows every page with the boxes, captions, title and footer (use Previous and Next page). 

Photos are never cropped: each one fits its box, bottom-aligned above its caption. The limit is 100 pages.

---

## 11. If something goes wrong

Open **Windows > Dockable Dialogs > Error Console** and send the exact message, with your settings and the number of photos.

---

## 12. Shape Photos

**Filters > Combine > Collage Montage & Shape > Shape Photos...** cuts every layer into a shape, each photo staying on its own layer with its own name. Use the result alone, or feed it to **Collage Montage** to pack the shaped photos into a collage.

**Preview:** the **Preview** button shows every shaped photo as an outline on the finished canvas (with the whole photo drawn lighter inside the shape when *Whole photo inside the shape* is chosen), the result size, whether the canvas will grow, and for the side by side result the memory needed. Nothing is changed in your image until you click **Shape photos**. Like the other previews, the window can be enlarged and its size is remembered.

**Tab Shape**
- **Result:** *New image* (default: the shaped photos keep their places, one on top of the other, as in the original, so the image stays about as big), *New image, side by side* (every photo laid out in rows: a huge image and slower, and the space between photos is set on the Photos tab) or *This image* (its own layers are cut in place; Edit > Undo brings them back).
- **Shape:** circle, rectangle, diamond, triangle, hexagon, polygon, star, heart, flower, or your own: the current selection, the path, or the top layer's opaque part (same rules as section 6). With your own shape, the top layer is not shaped.
- **Points:** sides of a polygon, tips of a star, petals of a flower.
- **Rotation:** turns the shape, 0 to 360 degrees.
- **Roundness of the corners:** 0 keeps sharp corners (a crisp diamond), higher values round them.
- **Proportions of the shape:** *Same as each photo* (default: the shape is stretched to each photo's proportions, so a circle becomes an ellipse on a wide photo), or a fixed 1:1, 4:3, 3:4, 16:9, 9:16, or *As drawn* for your own shape.

**Tab Photos**
- **Photo in the shape:** *Fill the shape* (default; the photo is cropped to fit) or *Whole photo inside the shape* (the photo is made as big as it can be inside the outline).
- **Crop position** (Fill): *Centre*, *A little high* (keeps more of the top, where faces usually are) or *Top*.
- **Empty part** (Whole photo): *Blurred photo* (default: a blurred, enlarged copy of the photo), *Colour* (the colour button sits on the same row) or *Gradient* (GIMP's active gradient, with a **Gradient shape** list in place of the colour button, as for the borders in Collage Montage).
- **Size of the shaped photos:** *Each photo keeps its own size* (default, nothing is enlarged), *All the same* (longest side in pixels) or *a percentage* of the original. A message tells you if photos were enlarged.

If a shaped photo is bigger than the canvas (a big photo with *Whole photo inside the shape* makes a bigger shape), the canvas grows by itself to hold it, like **Image > Fit Canvas to Layers**. GIMP can only cut inside the canvas.

The edges of the built-in shapes are drawn at each photo's own size, so they stay crisp and smooth.

## 13. Languages and translations

The plug-in speaks the language of GIMP. It follows **Edit > Preferences > Interface > Language** (or your system language) and uses it for menus, dialogs, hints, previews and messages. If there is no translation for your language, or a text has not been translated yet, you simply see the English text. Restart GIMP after changing its language.

**Installing a language.** The translations are small text files in a folder called `locales`, next to the plug-in file:

```
collage-montage/
    collage-montage.py
    locales/
        fr.json        (French)
        en.json        (English, the template)
```

French (`fr.json`) is included. Keep the `locales` folder next to `collage-montage.py`, or the plug-in stays in English.

**Translating into your own language.**
1. Copy `en.json` and name the copy with your language code: `de.json`, `es.json`, `pt_BR.json`... (the two letters of the language, plus the country if the language differs by country, as in `pt_BR`).
2. Open it in a text editor or in Poedit. Each line is `"English text": "your translation"`. Change only the part on the right.
3. Change `_language_name` to the name of your language, written in that language.
4. Restart GIMP.

Rules for translators:
- Keep the placeholders such as `%d`, `%s`, `%.0f` and `%%` exactly as they are, and in the same order. If a translation changes them, the plug-in ignores it and shows the English text, so that a message can never break.
- Keep `\n` (a new line) where it is, and the `_` before a letter (`_Preview`), which makes that letter a keyboard shortcut. Pick a letter that is not used by another button of the same window.
- Texts that mention another text of the dialog ("tick *Use all photos*") must use the same words as your translation of that other text.
- A line left empty, or equal to the English, is shown in English.
- Save the file as UTF-8.
- Long translations make the window wider. If a label does not fit on a small screen, use a shorter wording.
