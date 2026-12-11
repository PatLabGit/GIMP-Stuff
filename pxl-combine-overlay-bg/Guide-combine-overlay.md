## Combine / Overlay Background

Four tools that use the **bottom layer** of your image (the "background") together with each of your other layers. They are useful for animation frames that need the same background, and for preparing layers for effects such as G'MIC 3D lathing.

> **Tip:** the script respects each layer's **mode** and **opacity**, so you can use them for effects. For example, a layer set to *Multiply* or at 50% opacity is blended with the background that way when the layers are combined.

Menu: **Layer > Multi-Layer Tools**

| Submenu | Command |
|---|---|
| **Combine Background** | Combine background merged |
| | Combine background non merged |
| **Overlay Background** | Overlay background merged |
| | Overlay background non merged |

### TL;DR

| I want... | Use |
|---|---|
| Each layer **on top of** the background, as finished frames | **Combine background merged** |
| The same, but keep the layer and its background copy separate | **Combine background non merged** |
| The background **on top of** each layer, merged | **Overlay background merged** |
| The same, but keep everything as separate layers | **Overlay background non merged** |

### Before you start

- The **bottom layer** of the image is the background. It must be the last layer in the **Layers** tab.
- Only **visible** layers are processed. Hide the layers you want to leave alone.
- Only the **top-level** layers are handled. A layer group counts as one layer.
- There is **no dialog**. Just click the menu entry. Your selection is kept as it was.
- All the work is recorded together, so one **Undo** should bring everything back.
- **Tip:** try it on a copy of your image the first time.

### What each command does

**Combine = layer on top of the background**

- **Combine background merged:** each visible layer is merged onto its own copy of the background. The result is one layer per frame, with the same name as the original, the size of the background. Parts of a layer outside the background are cut off.
- **Combine background non merged:** the same, but nothing is merged. Under each layer you get a copy of the background, with the same name as the layer. GIMP numbers duplicate names, so you see `Frame` above and `Frame #1` below.

**Overlay = background on top of the layer**

- **Overlay background merged:** a copy of the background is put above each layer and merged with it. With an opaque background, each result looks like the background alone.
- **Overlay background non merged:** a copy of the background is put right above each layer, and nothing is merged. The copies are named `Background copy`, `Background copy #1` and so on.

### Example

Image with these layers, from bottom to top: `Background`, `A`, `B`, `C` (hidden), `D`.

| Command | Result, top to bottom |
|---|---|
| Combine merged | `D`, `C` (hidden), `B`, `A`, `Background` |
| Combine non merged | `D`, `D #1`, `C` (hidden), `B`, `B #1`, `A`, `A #1`, `Background` |
| Overlay merged | `D`, `C` (hidden), `B`, `A`, `Background` |
| Overlay non merged | `Background copy #2`, `D`, `C` (hidden), `Background copy #1`, `B`, `Background copy`, `A`, `Background` |

In every case the hidden layer `C` is left untouched and stays hidden.

### Good to know

- The original background layer is never changed. Only copies are used.
- If you have no visible layer, the script shows a message and does nothing.
- If the image only has a background, nothing changes.
- These tools work on the layers as they are, so reorder or hide layers before you run them, not after.

### Troubleshooting

| Problem | What to check |
|---|---|
| The menu is empty or missing | The script must be in your GIMP 3.2 scripts folder. Restart GIMP |
| Nothing seems to happen | Make sure at least one layer is visible, besides the background |
| A layer was ignored | It was hidden, or inside a layer group |
| The result is the wrong way round | You probably wanted the other family: **Combine** puts the layer on top, **Overlay** puts the background on top |
| The wrong layer is used as background | Move the layer you want to the bottom of the **Layers** tab |
