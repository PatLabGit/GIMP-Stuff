# Move Path Nodes -- User Guide

## 1. Purpose

**Move Path Nodes** moves all path nodes whose anchor points fall inside the current selection. The qualifying nodes move together by the same angle and distance.

The plug-in is written for **GIMP 3.2**.

## 2. Prepare the image

1.  Open your image in GIMP.
2.  Open the **Paths** panel.
3.  Select the path, or paths, containing the nodes you want to move.
4.  Create a selection around the nodes you want to move.
    -   The selection must include each node's anchor point (you won't see the nodes because of the selection tool).
    -   Nodes outside the selection will not be moved.

## 3. Then run the plug-in

1.  Open the **Tools** menu.
2.  Choose **Move Path Nodes...**
3.  Check the node count displayed **in the dialog.**

The plug-in stops with an error if no path is selected, there is no active selection, or no selected-path nodes are inside the selection.

## 4. Set the movement

### Angle

Sets the movement direction in degrees (you can use the wheel):

    Angle Direction
  ------- -----------
       0° Right
      90° Down
     180° Left
     270° Up

Enter a value, use the circular angle control, or the slider control.

### Distance (px)

Sets the movement distance in pixels. The allowed range is **0 to 5000 px**. The slider display is limited to 500 px, but you can input a larger value.

### Preview

Preview is enabled by default.

1.  Change the angle or distance.
2.  Inspect the updated node positions in the image.
3.  Turn Preview off to see the original positions.
4.  Turn it on again to see the proposed movement.

For the preview, the plug-in temporarily makes the selected paths visible. Their original visibility settings are restored when the dialog closes.

## 5. Apply or cancel

-   Click **OK** to apply the movement.
-   Click **Cancel** to discard the preview and restore the original path geometry.

The applied movement is recorded as one undoable operation.

## 6. Important behaviour

-   A node is selected for movement according to its anchor point, not its Bézier handles.
-   The node's two Bézier handles move with it, preserving their positions relative to the node.
-   Nodes outside the selection remain unchanged.
-   The selection itself is not moved or modified.
-   The plug-in processes the paths selected when it is launched.

## 7. Example: move nodes 25 pixels down

1.  Select the required path in the Paths panel.
2.  Draw a selection around the nodes to move.
3.  Choose **Tools → Move Path Nodes...**
4.  Set **Angle** to `90`.
5.  Set **Distance (px)** to `25`.
6.  Inspect the preview.
7.  Click **OK** to apply the movement.
