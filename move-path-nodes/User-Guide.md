# Move Path Nodes -- User Guide

## 1. Purpose

Move or delete **multiple path nodes at once with a simple selection.**
Instead of editing nodes one by one, select the anchor points you want to
affect. The plug-in finds the matching nodes in the selected paths.

The plug-in is written for **GIMP 3.2**.

## Main Features

- **Two ways to pick nodes:** use a selection you already made, or select
  several intersections one after the other while the plug-in runs.
- **Any selection tool:** rectangle, ellipse, free select and so on.
- **Move nodes together:** by angle and distance, by X and Y, or with the
  mouse. Their Bézier handles follow them.
- **Whole-number moves:** place nodes exactly on whole pixels.
- **Delete multiple nodes:** remove all picked nodes at once.
- **Two previews:** a small view in the dialog and the paths on the image.
- **Safe editing:** click **OK** to apply, or **Cancel** to keep the
  original paths.

## Quick Start

1. Select one or more paths in GIMP's Paths panel.
2. Draw a selection around the nodes you want to edit.
3. Open **Tools → Move Path Nodes...**
4. Choose **1. Select Area** and click **Next**.
5. Move or delete the nodes, check the preview and click **OK**.

## 2. Installation

1. Create a folder named `move-path-nodes` in your GIMP plug-ins folder.
2. Copy `move-path-nodes.py` into it.
3. On Linux and macOS, make the file executable.
4. Restart GIMP.

## 3. Pick the nodes

Open your image, select the path or paths in the **Paths** panel, then choose
**Tools → Move Path Nodes...** The first window offers two workflows.

### 1. Select Area

Use this when one selection covers all the nodes you want.

1. Draw the selection **before** starting the plug-in.
2. Choose **1. Select Area** and click **Next**.

### 2. Select Path Intersection

Use this to collect nodes from several places, for example where several
paths meet.

1. Choose **2. Select Path Intersection** and click **Next**. Any existing
   selection is removed.
2. Choose any selection tool.
3. Select around each intersection, one after the other. Picked nodes turn
   red in the plug-in window, which also counts them.
4. Click the plug-in window and press any key, or click **Next**.

Picks add up: drawing a new selection, or shrinking the current one, does not
remove nodes already picked. Click **Clear picks** to start again. **Escape**
or **Cancel** leaves the plug-in.

### What counts as selected

- The selection must include the node's anchor point. Bézier handles are
  ignored.
- All nodes at the same spot are picked together.
- With a feathered selection, a node must be at least half selected.
- Nodes outside the image are not picked.

## 4. Move nodes

Leave **Delete selected nodes** unchecked. All values describe the movement
from the nodes' starting position.

| Control | What it does | Slider range | Field range |
|---|---|---|---|
| Angle | Direction of the movement | 0 to 360° | 0 to 360° |
| Distance (px) | Length of the movement | 0 to 500 | 0 to 7100 |
| Position X | Horizontal movement | -500 to 500 | -5000 to 5000 |
| Position Y | Vertical movement | -500 to 500 | -5000 to 5000 |

Angles: **0°** right, **90°** down, **180°** left, **270°** up.

You can move the nodes in any of these ways:

- Drag a **slider**.
- Type in a **field** and press **Enter** or **Tab** to see the result. The
  plug-in stays open until you click **OK**.
- Use the **−/+** buttons beside a field.
- Turn the round **angle control**.
- Drag with the **mouse** in the small preview view.

The two boxes marked **X** and **Y** show the resulting position in the
image, in pixels. With several nodes, they show the centre of the group.
They cannot be edited.

## 5. Delete nodes

1. Check **Delete selected nodes**. The movement controls turn grey.
2. Check the preview to see the resulting paths.
3. Click **OK** to delete, or uncheck the option to go back to moving.

A stroke with no nodes left is removed. This option is off each time the
dialog opens.

## 6. Options

| Option | Effect |
|---|---|
| Move only between whole numbers | Moved nodes land on whole pixels. On by default. |
| Delete selected nodes | Deletes the picked nodes instead of moving them. |
| Preview on image | Shows the result on the image. Turn it off to see the original. On each time the dialog opens. |
| Selection none | Removes the selection when you leave the plug-in. On by default. |
| Values Zero | The next run starts at 0. Turn it off to get your last values back. On by default. |

The small view in the dialog always shows the result, even with **Preview on
image** off.

## 7. Apply or cancel

- **OK** applies the move or deletion. The path change is a single undo step.
  Selections you made while picking have their own undo steps.
- **Cancel** restores the original paths.

Hidden paths are shown while the plug-in runs. Their visibility is restored
when it closes.

## 8. Remembered settings

- The plug-in remembers the size of the picking and moving windows, even
  after **Cancel**.
- After **OK**, it also remembers the chosen workflow and your options.
- GIMP's **Repeat** command always uses the current selection and the last
  applied values, **including deletion**. Check this before using it.

## 9. Messages

The plug-in stops with an error if no path is selected. With **Select Area**
(or **Repeat**), it also stops if there is no selection or if no node of the
selected paths is inside it.

## 10. Example: move nodes 25 pixels down

1. Select the path in the Paths panel.
2. Draw a selection around the nodes to move.
3. Choose **Tools → Move Path Nodes...**, then **1. Select Area**.
4. Set **Position X** to `0` and **Position Y** to `25`.
5. Check the preview and click **OK**.

## 11. Example: delete nodes at two intersections

1. Select the paths in the Paths panel.
2. Choose **Tools → Move Path Nodes...**, then
   **2. Select Path Intersection**.
3. Select around the first intersection, then around the second.
4. Click the plug-in window and press any key.
5. Check **Delete selected nodes**.
6. Check the preview and click **OK**.
