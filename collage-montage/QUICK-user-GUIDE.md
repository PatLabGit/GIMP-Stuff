# Collage Montage: quick guide

A GIMP 3 plug-in that turns **all the layers of an image into a photo collage**. Nothing is cropped or stretched (except Grid with *Crop*), and the gaps between photos are exact.

---

## 1. Install (once)

1. In GIMP: **Edit > Preferences > Folders > Plug-ins**. Note your personal folder.
2. Inside it, create a folder `collage-montage` and put `collage-montage.py` in it.
3. Linux / macOS only: make the file executable (`chmod +x collage-montage.py`).
4. Restart GIMP.

## 2. Use (30 seconds)

1. **File > Open as Layers...** and pick your photos. One photo = one layer.
2. **Filters > Combine > Collage Montage...**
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

**Rings** needs about 60 photos or more. With fewer, don't expect clear rings.

---

## 4. The settings, tab by tab

### Canvas
- **Output:** *New image* (safe, default) or *Rearrange this image*.
- **Canvas preset:** A0 to A4, screen sizes (square, Full HD, 4K) or *Custom*.
- **Orientation, DPI, width, height:** the sliders switch the preset to *Custom*.
- **Background colour:** the colour behind the photos.

### Photos & Layout
- **Arrangement:** see above. The settings below it grey out when they don't apply to your choice. That's normal.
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

### Favourites and variation
- **Favourite size:** a favourite is made larger (150 = about 1.5 times wider and taller).
- **Favourite position:** follow the arrangement, centre, or spread evenly.
- **Optimisation effort:** higher tries more layouts, and takes longer.
- **Layout variation:** change the number for a different layout.

---

## 5. Favourites: mark them with a colour

In the Layers panel, **right-click a layer > Color Tag** and choose **any colour**. Every colour-tagged layer is a favourite. No renaming needed.

---

## 6. Buttons

- **Preview:** shows the layout as coloured rectangles, with the final size, how much the photos are resized and the memory needed. The window can be enlarged. Red outlines are favourites.
  - **Reshuffle:** a different layout.
  - **Back to settings:** returns to the tab you were on.
  - **Build collage:** creates the image.
- **Build collage** (settings window): builds without a preview.

---

## 7. Tips

- **For print:** use **Auto fit** with a paper preset. At 300 DPI, 10 px is less than 1 mm, so try 30 to 60 px for a visible gap.
- **For sharing online:** use the screen presets.
- **Huge image warning:** above about 300 megapixels you get a popup with the size. Choose **Back to settings** and lower the photo size, use a smaller canvas, or use Auto fit.
- **Photos look soft:** they were enlarged to fill the canvas. Use a smaller canvas or Auto canvas.
- **A big gap around a photo:** its layer may have invisible transparent borders. Use **Layer > Crop to Content**.
- **Hide layers that aren't photos** (for example a background layer), or they will be placed as photos.
- **Not enough room:** the plug-in first evens out photo sizes and says so in the Preview. Less spacing gives a truer result.
- **Settings feel stuck?** In the settings window: **Reset > Factory Defaults**.

## 8. Are photos ever enlarged?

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

## 9. If something goes wrong

Open **Windows > Dockable Dialogs > Error Console** and send the exact message, with your settings and the number of photos.
