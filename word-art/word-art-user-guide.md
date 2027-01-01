# Word Art: user guide

A GIMP 3 plug-in that scatters random text across the image you have open. Each piece of text gets its own size, position, color, opacity and rotation.

## Install

1. In GIMP, open **Edit > Preferences > Folders > Plug-ins** to see your plug-in folder. Use the one in your personal (user) folder.
2. Inside it, create a folder called `word-art`.
3. Put `word-art.py` in that folder. The folder and file names must match.
4. Linux and macOS only: make the file executable with `chmod +x word-art.py`.
5. Restart GIMP.

## Quick start

1. Open a picture, or create an image with **File > New**.
2. Choose **Filters > Render > Word Art...**
3. Type one phrase per line in the **Text** box.
4. Click **OK**.

The text covers the full size of your image, as new layers. Some words may run past the edges. One **Edit > Undo** removes the whole result.

## General tab

| Setting | What it does |
|---|---|
| Font range | **All fonts**, or **Limited fonts** to use part of your font list |
| Lower limit / Upper limit | First and last font number, used with Limited fonts |
| Iterations | **Font number** makes one text layer per selected font. **Custom** uses the number below |
| Custom iterations | How many text layers to make when Iterations is Custom |
| Text options | **User input** writes your lines. **Font names** writes each font's name |
| Text | One phrase per line. Press Enter for a new line. Blank or punctuation-only lines are skipped |
| Random seed | Same seed and same settings give the same result. Change it for a new layout |

## Appearance tab

| Setting | What it does |
|---|---|
| Add background layer | Off: your picture stays visible. On: a solid layer covers it, under the new text |
| Background color | Color of that layer (greyed out when it is off) |
| Base text color | Starting color for the text |
| Text color variation | How far each text color may drift from the base |
| Base text size (px) | Starting size |
| Text size variation (px) | Random amount added or subtracted. Text is never smaller than 8 px |
| Rotation variation (degrees) | Largest tilt in either direction |
| Base text opacity (%) | Starting opacity |
| Opacity variation (%) | Random amount added or subtracted |
| Flatten image | Merges **all** layers, including your original ones |

## Using the sliders

Drag a slider or type in the box beside it. Some sliders stop below the largest allowed value; type the number if you need more.

## Tips

- **All fonts** with **Font number** can create a very large number of layers and take a long time. For a first try, set Iterations to **Custom** with 50.
- On a large photo, raise the base text size and size variation.
- With **User input**, a short list of lines repeats until all layers are made.
- Any selection you have is kept. It does not limit where the text goes.

## Troubleshooting

| Problem | Check |
|---|---|
| Word Art is missing from the menu | Folder and file are both named `word-art`, the file is executable, and GIMP was restarted |
| Word Art is greyed out | Open or create an image first |
| "Lower limit must not be greater than upper limit" | Swap or correct the two font limits |
| "You didn't provide any text" | Add at least one line containing a letter or number |

## Credits and license

- Original plug-in: Andrei Roslovtsev, 2011 (www.bytes-and-pixels.com)
- Updated and ported to GIMP 3: rich2005, December 2026
- Tabs: Patrice Laborda (PixLab), January 2027

Released under version 2 of the GNU General Public License.
