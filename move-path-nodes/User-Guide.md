# Move Path Nodes -- User Guide

## 1. Purpose

**Move Path Nodes** lets you either move or delete path nodes whose
anchor points fall inside the current image selection.

-   In move mode, the selected nodes move together by the same angle and
    distance.
-   In delete mode, the selected nodes are removed from the path.

The plug-in is written for **GIMP 3.2**.

## 2. Prepare the image

1.  Open your image in GIMP.
2.  Open the **Paths** panel.
3.  Select the path, or paths, containing the nodes you want to move or
    delete.
4.  Create a selection around the nodes you want to affect.
    -   The selection must include each node's anchor point.
    -   Nodes outside the selection will not be affected.

## 3. Run the plug-in

1.  Open the **Tools** menu.
2.  Choose **Move Path Nodes...**
3.  Check the node count displayed in the dialog.

The plug-in stops with an error if no path is selected, there is no
active selection, or no selected-path nodes are inside the selection.

## 4. Choose the operation

### Move nodes

Leave the **Delete selected nodes** checkbox unchecked to move the
selected nodes.

#### Angle

Sets the movement direction in degrees:

    Angle Direction
  ------- -----------
       0° Right
      90° Down
     180° Left
     270° Up

Enter a value or use the circular angle control.

#### Distance (px)

Sets the movement distance in pixels. The allowed range is **0 to 5000
px**. The slider display is limited to 500 px, but you can type a larger
value.

### Delete selected nodes

1.  Check **Delete selected nodes** to remove the nodes inside the
    selection.
2.  Inspect the canvas preview. It shows how the path will look after
    those nodes are deleted.
3.  Uncheck the option to return to the move operation.

The preview lets you inspect the resulting path before committing the
deletion.

## 5. Preview

Preview is enabled by default.

-   In move mode, changing the angle or distance updates the selected
    nodes' positions on the canvas.
-   In delete mode, the canvas shows the path with the selected nodes
    removed.
-   Turn **Preview** off to see the original path.
-   Turn it on again to see the proposed result.

For the preview, the plug-in temporarily makes the selected paths
visible. Their original visibility settings are restored when the dialog
closes.

## 6. Apply or cancel

-   Click **OK** to apply the selected operation: move or delete.
-   Click **Cancel** to discard the preview and restore the original
    path geometry.

The applied operation is recorded as one undoable operation.

## 7. Important behaviour

-   Nodes are selected according to their anchor points, not their
    Bézier handles.
-   When moving nodes, their two Bézier handles move with them,
    preserving their positions relative to each node.
-   When deleting nodes, the preview shows how the path will look
    without those nodes.
-   Nodes outside the selection remain unchanged.
-   The selection itself is not moved or modified.
-   The plug-in processes the paths selected when it is launched.

## 8. Example: move nodes 25 pixels down

1.  Select the required path in the Paths panel.
2.  Draw a selection around the nodes to move.
3.  Choose **Tools → Move Path Nodes...**
4.  Make sure **Delete selected nodes** is unchecked.
5.  Set **Angle** to `90`.
6.  Set **Distance (px)** to `25`.
7.  Inspect the preview.
8.  Click **OK** to apply the movement.

## 9. Example: delete selected nodes

1.  Select the required path in the Paths panel.
2.  Draw a selection around the nodes to delete.
3.  Choose **Tools → Move Path Nodes...**
4.  Check **Delete selected nodes**.
5.  Inspect the canvas preview to verify the resulting path.
6.  Click **OK** to apply the deletion, or **Cancel** to keep the
    original path.
