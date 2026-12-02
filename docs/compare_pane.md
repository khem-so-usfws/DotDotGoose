# Views, panes, and multi-monitor review

DotDotGoose shows images in up to four editable **views**, View 1 through
View 4. Each view has the same counting and annotation tools and displays its
own image from the working directory. Everything else lives in dockable
**panes**: Classes, Summary, Project, Fields, and Image Selection.

## Manage the views

Open **Views** in the main toolbar (also **View > Views**) to choose 1 to 4
views, arrange them, or reopen a closed view.

| Views | Grid arrangement |
| --- | --- |
| 1 | Full image workspace |
| 2 | Side by side |
| 3 | Large view on the left and two stacked on the right |
| 4 | 2 × 2 grid |

**Arrange > Row** places every docked view side by side, **Column** stacks
them, and **Grid** uses the table above. Choose an arrangement again to reapply
it after rearranging views by hand. Drag the dividers to resize neighboring
docked views. Arrangements apply to docked views and leave floating views on
their monitors.

Each view's title bar shows its name and Close. The rest of the title bar is a
drag handle. Inside the view, an image picker with **Prev** and **Next** steps
through images in filename order, and a row of **Fit**, **1:1**,
**↶**, **↷**, and **Enhance** acts on that view alone. When a view is too narrow
for the row, the controls that do not fit move into **⋯**.

### Dock or float a view

- Drag the view's title bar clear of the image workspace to float it. Move it to
  the monitor you want. Try two docked views and two floats on a second monitor
  for a four-image review.
- Drag a floating view's title bar back over the image workspace. The preview
  shows the available docking position. Release when it shows the desired split.
- Double-click the title bar to float a docked view, or to dock a floating view
  where it was last docked. Views and panes have no Float or Dock buttons.
- Close a floating view with its close button. **Views > Reopen** restores that
  image and view **docked** in the main window.
- Open floating windows are recorded when you quit. The app restores them when
  you return to the working directory and docks windows whose saved locations are
  outside the available displays.

## Manage the panes

Panes start with Classes, Summary, and Project on the left and Fields on the
right. Project keeps its buttons' height at the bottom of the left column, so
Reset and Export line up with the Working Directory row. Image Selection is open
by default below Fields in the right column. Drag a pane by its title to dock it on either side, tab it onto another
pane, or float it, and double-click its title to float or dock it in place.

**Left Panes** and **Right Panes** in the toolbar (also **View > Panes**) hide
or show the panes docked on that side:

- A side's group is whatever is docked there when you click. Floating panes
  are left alone.
- Hiding remembers exactly which panes it hid, and showing restores those.
  With nothing remembered, showing opens every pane docked on that side.
- The button stays pressed while any pane on its side is open.
- Docking a pane into a side starts that side's memory afresh.

Open or close one pane from **View > Panes**, the right-click list on any
toolbar or pane title, or the pane's close button. The pane layout and the
group memory are saved for the app. **View > Panes > Reset Layout** returns to
the default.

## Review a sequence of colony images

1. Open the image directory or load its project.
2. Choose three or four views and pick the images you want to compare. Keep a
   useful overlap or overview image in one view while navigating the others.
3. Use **Line** to draw cutlines and **Polygon** to mark count areas across the
   colony before counting. Click directly in the view you want to edit.
4. Press **Enter** or double-click to finish a shape. Press **Esc** to cancel a
   draft. Finish or cancel before changing the editing target, selecting a
   different image, or closing the view.
5. Choose **Count Points** and pick a class beside it in the toolbar or in the
   Classes pane. Click birds in whichever views you are counting. Save to write
   the project file.

Navigating one view leaves the other images in place. Use the same image in two
views if you want separate views of it. Completed point and annotation edits
appear in both.

## Active view and shared editing

Click a view or its header to activate it. The blue border marks the active
view. The Fields pane names it, for example “View 2 · IMG_0402.JPG”, and shows
that image's coordinates and field values. Survey ID and field definitions
apply to the project. Pending field edits are committed to their original image
before activation changes. Each view's Fit, 1:1, rotation, and
Enhance controls act on that view.

Use **Text Label** to place an outlined caption in any docked or floating view.
Click the image and enter the caption. If the same image is open in two views,
both show the updated label. **View > Annotation Types > Text Labels** controls their
visibility across the workspace.

Choose **Select** to move or delete whole points and annotations in any open view.
Use the main toolbar's **Edit Shape** tools to reshape or edit vertices on one
line or polygon in the active view, including a floating view.

| Gesture or action | Result |
| --- | --- |
| Click an item | Select it |
| Shift+click | Add or remove one item |
| Shift+drag | Add fully enclosed visible items |
| Drag an already-selected item | Move the group |
| Drag a selected annotation vertex | Move that vertex |
| Delete or Backspace | Delete the selected items |
| Esc | Clear the selection or cancel an unfinished shape |
| R | Change selected points to the active class |

Selections are edited in one view at a time. The right-click menu is the same
in every tool and matches the **Edit** menu: Change to Active Class, Change
Class ▸, Move by Offset…, Delete, Clear Selection, Properties…, Lock, and
Unlock. Commands that do not fit the selection are grayed. Locked annotations
must be unlocked or removed from a selection before moving or deleting the
group.

**Ctrl+Z** and **Ctrl+Y** follow project edit order across views. **Ctrl+S**
saves the shared project from any DDG window, including floating views and the
Image Selection pane. **Tools > Count Region QA…** opens for the active image.
See [Native annotations](native_annotations.md) for the count-region and
sidecar workflows.

## Independent views

- Zoom toward the cursor with the mouse wheel, or use **Z+drag / X+drag**. Pan
  with a middle-button drag or **C+drag**.
- **Fit** fits the image while keeping its rotation. **1:1** displays source
  pixels at actual size.
- The toolbar **Navigator** shows an overview and visible extent per view.
- Use **↶** and **↷** for quarter turns. Points, annotations, grid, and the
  navigator follow that view. The grid covers the image only.
- Use the view's **Enhance** to adjust brightness and contrast for its image.
  Changes apply as you drag. **Show Original** previews unadjusted pixels, and
  **Reset** returns to the original.

View settings are remembered for each image in each view, including zoom, pan,
rotation, brightness, and contrast. The view arrangement, divider sizes, active
view, open images, and floating positions are workstation settings for the
working directory. View adjustments preserve the source pixels and annotation
coordinates.

## Saving and recovery

Count points, image fields, and project metadata save in the shared `.pnt` file.
Landmarks, text labels, cutlines, and count regions save immediately to the image's
LabelMe-compatible JSON sidecar. Keep the images and their sidecars together when
moving a project.

The window title names the project file and adds * while changes are unsaved.
The status bar reports unsaved point or field changes, confirmed saves, and
failures. Click the save indicator to save. While changes are unsaved, the app
writes a recovery snapshot every two minutes, retaining the preceding snapshot.
A project named `survey.pnt` uses `.survey.ddg-recovery.pnt`. Before the first
save the name is `.ddg-recovery.pnt`. The preceding snapshot has `-previous` in
its name.

Use **Recover > Open Recovery Snapshot…** in the Project pane or the **File**
menu to open one, then save the recovered points and fields to a chosen project
file. Annotation geometry stays in the image sidecars.
