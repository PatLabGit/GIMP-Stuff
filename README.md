# GIMP-Stuff

A growing collection of scripts, plug-ins, and utilities for [GIMP](https://www.gimp.org/), created to extend its functionality and make everyday workflows easier.

More tools will be added as I need them and as new ideas come along.

Actual versions of the add-ons/scripts are for GIMP 3.2+.

## 😌 Contents

- Script-Fu scripts
- Plug-ins and extensions in Python
- Other GIMP-related utilities

## 🚧 Projects

### 🛠️ Utility tools

- **[Guides Grid](./guides-grid-gimp3/)**: GIMP guides and grid utility (my favorite, should be in GIMP by default, so useful).
- **[Export All Images As](./pxl-export-all-images-as-gimp-3.2/)**: Export ALL opened images at once! Especially useful after a slice, and 100s opened images.
- **[Combine-Overlay Background](./pxl-combine-overlay-bg):** Four tools that combine the **bottom layer** of your image (the background) with each of the other layers. They are particularly useful for creating animation frames that share the same background, or preparing layers for effects such as G'MIC 3D Lathing.
- **[Select Multiple Path Nodes at Once](./move-path-nodes):** No more Shift+Click on each and every single path nodes, make a selection with the free select tool, then launch Move Path Nodes...
### 🖼️ Collage Montage

> Turn your image layers into photo collages. Automatically arrange, resize and balance photos into different layouts and shapes, with plenty of control over the final composition.

* **[Collage Montage](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/collage-montage):** A GIMP 3 plugin for creating photo collages from existing image layers.
* **[Contact Sheet](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/collage-montage):** A GIMP 3 plugin for creating contact sheets included in Collage Montage.
* **[Shape Photos](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/collage-montage):** A GIMP 3 plugin to batch shape your photos (Heart, Hexagon, your own shape, etc...)
#### Localization:
> Translated in 34 Languages, All locale JSON files can be opened with Gettext or Poedit, and edited (duplicate en.json to your locale, e.g fr.json for French, then use your preferred translator (Gettext, PoEdit, etc...)

### 🔊 Audio-SWARM

> Audio-SWARM renders an audio file as a sinusoidal waveform (a smooth, oscillating line whose amplitude follows the music's volume) on a new layer in GIMP. It offers two shapes: a **linear waveform** spanning the image, or a **circular waveform** arranged in a ring.

- **[Audio-SWARM](audio-swarm):** A simplified port of my original project, [Audio-SWARM](https://audio-swarm.github.io/), adapted to work as a GIMP plugin.

### 📅 Calendars

> The calendars can be generated in multiple languages (15 languages).
You can also set the first day of the week to either **Sunday or Monday**.
For the yearly calendar, you can choose which months to include, even across two consecutive years.

`calendars-all-in-one` brings all calendars functionality together in one place, making it the recommended version to use.

**[Calendars All-in-One](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/calendar-all-in-one)**: The main calendar project and the actively maintained version.

#### Individual calendar scripts: Reference only

The following scripts are also updated for GIMP 3 and kept for reference.
They're actually where I started this whole update process, use **calendars all-in-one** instead.

- **[Calendar GIMP 3](./calendar-gimp3/)**: Individual calendar script.
- **[Papercraft Calendar (Dodecahedron)](./calendar-papercraft-dodecahedron-gimp3/)**: Generates a printable papercraft dodecahedron calendar.

### 🪙 Spinning Coin Animation

> A ported GIMP 3 plug-in that creates a spinning coin animation from three layers, I also added many features/options:

- **Top Layer:** The front face of the coin.
- **Middle Layer:** The back face of the coin.
- **Bottom Layer:** The pattern used for the coin's outer edge.

### 🔠 Word Fill

> Word Fill is a GIMP plug-in that fills an image, or a selected shape, with your words in different sizes, directions and colors. The result is one new layer.

- **[Word Fill](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/word-fill-word-clouds):** Create word clouds, typography collages and word art in GIMP. Arrange words and expressions into creative compositions with customizable sizes, colours, orientations, multilingual text, and randomized layouts.

### 🔤 Word Art (different from Word Fill)

> Word Art is a GIMP 3 plug-in that creates randomized typographic artwork by scattering text across your image, with customizable fonts, sizes, colors, opacity and rotation.

- **[Word Art](https://github.com/PatLabGit/GIMP-Stuff/releases/tag/word-art):** Start with low settings to understand it, read the user guide.

## ✅ Compatibility

Tools are developed or updated for GIMP 3. Compatibility requirements and installation instructions are provided in their respective project folders.

## License

GNU General Public License v3.0 (GPL-3.0).
