# Word Fill: User Guide

Word Fill is a GIMP plug-in that fills an image, or a selected shape, with your words in different sizes, directions and colors. The result is one new layer.

## 1. Installation

You need GIMP 3.2 or newer.

### Linux

1. Close GIMP.
2. Unzip `word-fill.zip`.
3. Copy the `word-fill` folder into `~/.config/GIMP/3.2/plug-ins/`.
4. Make the main file executable:

   ```
   chmod +x ~/.config/GIMP/3.2/plug-ins/word-fill/word-fill.py
   ```

5. Start GIMP.

### Other systems

**Windows:** copy the `word-fill` folder into `%APPDATA%\GIMP\3.2\plug-ins\` and restart GIMP. No `chmod` is needed.

**macOS:** copy the folder into your GIMP plug-ins folder, shown under **Preferences → Folders → Plug-ins**. Word Fill has not been tested on macOS.

## 2. Your first collage

1. Open or create an image.
2. Choose **Filters → Decor → Word Fill…**
3. Type a few words, one per line.
4. Press **Preview**.
5. Press **Create layer** when you like the result.

## 3. Words tab

### Favourites

Favourites are your big words. Separate them with commas:

```
Janie, PixLab
```

You do not need to repeat them in the word list. Their direction is chosen by chance. **Small favourites (%)** on the Layout tab sets how often they also appear among the smaller words.

### Word list

Each line is one entry and stays whole, so a phrase stays together.

```
Happy birthday
Joyeux anniversaire | 5
Feliz cumpleaños | 2
```

The optional `| 1` to `| 5` at the end of a line is its **weight**. A higher weight makes the entry appear more often.

### Split lines on spaces

Turn this on to use a whole paragraph.

- Each word becomes a separate entry.
- Quotes keep words together: `"New York"`.
- Punctuation at the edges of words is removed, and lone symbols such as `=` are skipped.
- A weight at the end of a line applies to every word on that line.

Chinese, Japanese and Thai do not normally put spaces between words. Add spaces or use one word per line.

### Repeat words to fill

- **On:** words are repeated until the area is filled. Two or three words are enough.
- **Off:** each entry appears only once.

### Import TXT and Clear

**Import TXT…** replaces the word list with the content of a UTF-8 text file. **Clear** empties the word list.

## 4. Layout tab

Each setting has a slider and a box for an exact value.

| Setting | What it does |
|---|---|
| Density | Low leaves more white space. High fills the gaps with smaller words. |
| Largest size (px) | Size of the biggest words. |
| Smallest size (px) | Size of the smallest words. |
| Big words | How many large words are placed. Each favourite gets at least one. |
| Minimum gap (px) | Space between words. |
| Vertical words (%) | 0 is all horizontal. 50 is an even mix. |
| Small favourites (%) | 0: favourites appear only as big words. 100: they are preferred for the small words too. |
| Seed | A number that fixes the arrangement. |
| Vertical reading | Top to bottom, Bottom to top, or Both. Choose one so all upright words read the same way. |
| Angle (°) | Tilts the whole text, from -90 to 90. Use the slider, drag the dial, or scroll over the dial. |
| Fill the current selection | Places words only inside your selection. |

Words are never mirrored or upside down. When a tilt would turn the second direction upside down, it is flipped, so **Top to bottom** and **Bottom to top** are exact only at angle 0. For a single direction, set **Vertical words** to 0 and pick any angle.

If you have no other words than favourites, they fill the whole picture.

If some entries do not fit, Word Fill tries again with smaller sizes. The sizes you set are therefore targets.

### Filling a shape

1. Make a selection in GIMP **before** opening Word Fill: ellipse, free select, or a selection from a layer's transparency.
2. Open Word Fill. **Fill the current selection** is already checked.
3. Lower the largest and smallest sizes if the outline is not sharp enough.

## 5. Style tab

- **Fill words with:** choose what colors the words, then pick it in the matching list:
  - **Word Fill palette:** the built-in color sets.
  - **One color:** any color.
  - **GIMP palette:** each word takes one color of the palette.
  - **GIMP gradient:** the gradient runs across every word, from its first letter to its last.
  - **GIMP pattern:** the pattern is tiled inside the words. With **Turn the pattern with each word** on, it rotates with the word. Off, one continuous pattern runs behind all the words.
- **Background:** Transparent, White, Cream, Navy, Black or Custom. Use a dark background for Neon, Pastel, Gold and Candy.

Color and background changes show in the preview immediately. In the preview, a transparent background appears light grey.

## Fonts tab

- **Main font:** family and style. Sizes come from the Layout tab.
- **Add font:** up to four more fonts. Press **−** to remove one.
- **Same font for each word:** every copy of a word looks the same.
- **Random font for every copy:** copies of a word can differ.
- **Own font for favourites:** favourites use this font only.

After changing fonts, press **Preview** again.

## 6. Buttons

| Button | What it does |
|---|---|
| Preview | Builds the layout. Press it again after changing words, font or layout settings. |
| Reshuffle | Picks a new seed and builds another arrangement. |
| Create layer | Adds the collage to your image and closes the window. |
| Stop | Stops the word placement. |
| Close | Closes the window without adding a layer. |

## 7. Saved settings

Your words and settings are saved when you close the window or create a layer. They are stored in `word-fill.json` in your GIMP configuration folder.

The seed is new each time. To rebuild an earlier collage, read its seed in the layer name, such as `Word Fill (seed 4821)`, and type it in **Seed**. You also need the same words, settings, image size and selection.

## 8. Troubleshooting

| Problem | What to try |
|---|---|
| Word Fill is not in the menu | Check the folder name and location, run the `chmod` command, then restart GIMP. |
| Squares or boxes instead of letters | No installed font has these characters. Install a font for that language. |
| "Entries didn't fit" | Shorten the text, lower the smallest size, or use a larger image. |
| It is slow | Lower the density, raise the smallest size, or use a smaller image. |
| The selection box is greyed out | Make a selection first, then reopen Word Fill. |

## License

GPL-3.0-or-later. Copyright (C) 2026 Patrice Laborda (PixLab).
