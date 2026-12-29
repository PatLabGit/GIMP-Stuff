# Word Fill for GIMP 3.2+

Fills an image, or the current selection, with your words.

## Install (Linux)
1. Copy the `word-fill` folder into `~/.config/GIMP/3.2/plug-ins/`.
2. `chmod +x ~/.config/GIMP/3.2/plug-ins/word-fill/word-fill.py`
3. Restart GIMP, then use Filters > Render > Word Fill.

## Use
- **Favourites** are the big words, separated by commas. **Big words** sets how many are placed.
- **Words**: one word or phrase per line. End a line with `| 3` to give it a weight (1-5).
- **Split lines on spaces**: for paragraphs. Quotes keep a phrase together.
- **Preview** computes the layout; **Create layer** adds what you see.
- **Selection**: select a shape before opening the window.
- **Style**: font, color palette and background. Pale palettes look best on a dark background.

## Translations
Add `locales/<language>.json`, using `fr.json` as the model.

GPL-3.0-or-later. Copyright (C) 2026 Patrice Laborda (PixLab).
