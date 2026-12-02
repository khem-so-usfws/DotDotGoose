# DotDotGoose

DotDotGoose is a free, open source tool for manually counting objects in images.
This fork extends upstream DotDotGoose 1.7.1 with native annotations, up to four dockable
image views, dockable panes, and shared counting and editing tools.

Current fork version **1.9.5**.

Count points and annotations retain original-image pixel coordinates, making
them suitable for review, analysis, and future computer-assisted counting.

## Download and run on Windows

Download the Windows x64 ZIP from this fork's
[GitHub Releases](https://github.com/khem-so-usfws/DotDotGoose/releases).
Extract the entire archive, then run `DotDotGoose.exe` inside the extracted
folder. Keep the bundled runtime files alongside the executable.

The 1.9.5 package is named `DotDotGoose-1.9.5-windows-x64.zip`. Python and Conda
are required only when running from source or building a release.

## Workspace: views and panes

DDG uses two words for its windows:

- **Views** (View 1 to View 4) show images. Each view is editable. Its title
  bar shows its name and Close. Below, an image picker with **Prev** and
  **Next** steps through images in filename order, and a row of **Fit**,
  **1:1**, **↶**, **↷** (rotate left and right), and **Enhance** acts on that
  view. In a narrow view, controls that do not fit move into **⋯**.
- **Panes** hold everything else: **Classes**, **Summary**, **Project**,
  **Fields**, and **Image Selection**. Every pane can be docked on either side,
  tabbed with another pane, floated, or closed.

Panes and views move the same way. Drag a title bar to move, float, or dock
it; double-click a title bar to float or dock it in place. There are no Float
or Dock buttons.

Panes start in a default layout: Classes, Summary, and Project on the left;
Fields on the right. The Project pane keeps its buttons' height at the bottom
of the left column, so Reset and Export line up with the Working Directory row.
Image Selection is open by default as a tab behind Summary; click its tab or
the image count at the right end of the Working Directory row to bring it
forward.
**Left Panes** and **Right Panes** in the toolbar hide or
show every pane docked on that side. Hiding remembers which panes it hid, and
showing restores exactly those. Membership follows where a pane is docked when
you click, so moving Summary to the right makes it part of Right Panes.
Floating panes are never hidden by these buttons. Open a single pane from
**View > Panes**, by right-clicking any toolbar or pane title, or close it with
its own close button. The layout is remembered for the app. **View > Panes >
Reset Layout** restores the default.

The **Views** toolbar menu (also **View > Views**) chooses 1 to 4 views,
**Arrange**s them as a Row, Column, or Grid, and **Reopen**s a closed view
with its last image. Views remember their images, zoom, rotation, and
enhancement for each working directory.

- Drag a view's title bar out of the workspace to float it on another monitor.
  Drag it back over the image area and use the docking preview to place it, or
  double-click its title bar to dock it again.
- Closing a floating view remembers its image and view settings. It reopens
  **docked** in the main window.
- Click a view or its header to make it active. A blue border marks it. The
  Fields pane follows the active view and names it, for example
  “View 2 · IMG_0402.JPG”.

The window title names the project file, for example “survey.pnt —
DotDotGoose 1.9.5”, and adds * while changes are unsaved.

## Counting

Choose a class in the toolbar's class list beside **Count Points**, or in the
Classes pane, then click any open view to add points. Classes and counts are
shared across views. **Add** in the Classes pane creates “New class” and starts
editing its name in place. Deleting a class states how many points it holds.
The Classes pane footer sets **Point Radius** and the active class color. The
toolbar's **Grid** button toggles the grid; its arrow sets grid size and color.

For a colony-wide annotation pass, keep a wide or overlapping reference image
in one view and use the others to mark count regions and cutlines before
counting. See the [Views guide](docs/compare_pane.md) for the full workflow.

### Keyboard and mouse

**Help > Keyboard and Mouse** opens a reference you can keep beside the images.

| Input | Action |
| --- | --- |
| Click in Count Points | Add a point in the selected class |
| Shift+drag | Select points and annotations within a rectangle |
| Mouse wheel | Zoom toward the cursor |
| Middle-button drag | Pan, in every tool |
| C+drag | Pan |
| Z+drag / X+drag | Rectangle zoom in / out |
| Up or W / Down or S | Previous / next image in the active view |
| Ctrl+S / Ctrl+Shift+S | Save / Save As |
| Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) | Undo / redo across all views |
| Ctrl+Shift+M, T, L, P, E, C | Landmark, Text Label, Line, Polygon, Select, Count Points |
| 1 to 0 | Select class 1 to 10 |
| R | Change selected points to the active class |
| D / G | Show or hide points / grid |
| Enter or double-click while drawing | Finish a line or polygon |
| Esc | Cancel an unfinished shape or clear the selection, keeping the tool |
| Delete or Backspace | Delete the selection |
| Drag / double-click a title bar | Move, float, or dock a pane or view |

Save, Undo, Redo, Quit, and the image-step keys work from any DDG window,
including floating views and the Image Selection pane. Up, Down, W, and S stay
with a list or text field while it has focus.

## Image selection from Auto-DDG Cutline

Open the original image directory or a DDG project. Open the **Image
Selection** pane, choose **Load…**, and open one of the companion's files:

- `tier2-selection.json` contains the exact images checked before **Refine
  cutlines**. In the refinement job, this file is one directory above the
  nested `run.json` and report. Use it for counting on the reviewed set.
- `selection-plan.json` contains the plan's counting subset. Use the Tier 1
  copy to review the initial recommendation in DDG.

DDG matches original filenames. Every picker, Prev/Next, and the Summary pane
show the selected images in filename order. When an open view shows an image
outside the selection, DDG switches it to a selected image. The right end of
the Working Directory row always shows “N of M images selected”, even before any
JSON is loaded; click it to open the Image Selection pane. If
any requested image is missing, the import reports the missing filenames and
keeps the current selection.

**Export** uses the selection for Counts CSV, Points CSV, and image chips, and
labels them “(selected images)”. Counts CSV includes selected images with zero
counts. Use **Export… → All images** to export the full project while keeping
the selection. **Overlay…** exports the active view's image. Save and recovery
include the full project, and image annotation sidecars stay with their
respective images.

Choose **Select All** in the Image Selection pane to bring every image back
into scope. Saving the project stores the working selection in the `.pnt`, so
reopening the project restores it. Older DDG versions ignore it and open every
image.

### Editing the selection

The **Image Selection** pane is open by default. If you close it, reopen it from
**View > Panes** or by clicking the image count on the Working Directory row.
It lists every project image, including images the companion left out. It
works with no JSON loaded, starting from all images.

- Check or clear an image to select or deselect it. Each change applies at
  once to every view's picker, Prev/Next, the Summary pane, the image count, and
  selected-image exports. A view showing a newly deselected image moves to the
  nearest selected image after it.
- Highlight several rows with Ctrl+click, Shift+click, or Ctrl+A. Then press
  Space, click one highlighted row's checkbox, or right-click and choose
  **Select** or **Deselect** to change every highlighted image at once.
- **Select All** selects every image and **Invert** swaps selected and not
  selected. The line above the list reads, for example, “40 of 52 selected ·
  +2 −5 from imported”.
- The **Count** column shows each image's point total. An image that is not
  selected but has points is marked in amber: its points stay in the project
  but leave selected-image exports. **+** and **−** mark images added to or
  removed from the original.
- The list fills the pane. To preview images, drag the divider at the bottom
  of the list up; clicking a row then previews the image, including images that
  are not selected. Double-click or press Enter to open a selected image in the active
  view.
- **Load…** opens a companion JSON file.
- **Restore Imported** returns to the imported selection.
- **Save As…** writes a new JSON file, suggested as
  `<original name>-ddg-edited.json`. It never overwrites the original file,
  `selection-plan.json`, `tier2-selection.json`, or `run.json`.

At least one image stays selected. Saved files use the companion's
`selection-plan.json` layout (`schema_version` 1, `photos`, `counting_set`) with
`counting_set_source` set to `analyst`, and record their provenance:
`source_application` (`DotDotGoose`), `source_version`, `created_at`,
`original_selection` (relative path, SHA-256, description, and filenames), and
`modification_history` (images added and removed). DDG reloads these files with
their original, so Restore Imported still works.

## Native annotations and shape editing

Use **Landmark**, **Line**, or **Polygon** to mark reference points, cutlines, and
count regions directly in any open view. The first click activates that view and
starts the shape. Drawing tools stay selected after a shape is completed.
Finish an unfinished shape with Enter, or cancel it with Esc, before changing
tools or images or starting a shape in another view. The status bar says which
view holds the unfinished shape.

Choose **Text Label** beside **Landmark**, click an image, and enter a short
caption such as “Start count here.” The outlined text stays upright and readable
when you zoom or rotate the image. To edit the text, select the label and open
**Properties…** from its right-click menu. Text labels are saved with
the image's annotations and leave the point counts unchanged.

Choose **Select** to work with count points and annotations together.

| Input | Action |
| --- | --- |
| Click an item | Select it |
| Shift+click | Add or remove an item from the selection |
| Shift+drag | Add visible items fully enclosed by the selection rectangle |
| Drag an already selected item | Move the selected group |
| Right-click > Change Class or R | Reclassify the selected points |
| Delete / Backspace | Delete selected items |
| Esc or click empty space | Clear the selection |

The first click selects an item. Use a subsequent drag to move it. Moves and
deletions of mixed point/annotation groups are single undoable actions. A selection
containing a locked annotation must be unlocked or adjusted before moving or
deleting it. An overlap menu helps choose between nearby items.

Right-clicking a view opens the same menu in every tool, mirrored by the
**Edit** menu: **Change to Active Class (R)**, **Change Class ▸** (lists the
project's classes), **Move by Offset…** (one X/Y dialog), **Delete**, **Clear
Selection**, **Properties…**, **Lock**, and **Unlock**. Commands that do not
fit the selection are grayed rather than hidden. Deleting needs no
confirmation; use Undo. Counts and point colors update together after a class
change, the points stay selected, and each command is one undoable step. Use
**View > Symbology…** to change the color and weight of Landmarks, Lines, and
Polygons.

Select one visible, unlocked line or polygon and open **Edit Shape** to change
its geometry:

- **Reshape** redraws a stretch between two crossings or snapped joins. When
  two polygon previews appear, click the area you want to keep.
- **Trim/Extend** changes one line end. Click the endpoint first, then click a
  new stop on the line or sketch outward to extend it.
- **Edit Vertices** lets you drag vertices, click an edge to insert one, and
  Shift+click to select multiple vertices for deletion.
- **Snap** is off when the app starts. Turn it on to attach clicks to nearby
  vertices or edges. **Trace** follows a cutline between two clicked locations
  while drawing or reshaping a count area in the same image.

Press **Enter** to apply a reshape or line-end preview as one undoable edit.
Press **Esc** to cancel. Reshape stays active after applying. At narrow widths,
Snap and Trace are in the **Edit Shape** menu; they are also in the **Tools** menu.

Count-region polygons can dim the area outside a region, highlight outside
points, and support QA review. Standard point totals and exports include all
count points, including those outside a count region.

See [Native Annotations](docs/native_annotations.md) for geometry, sidecar, and
count-region workflows.

## Image display and toolbar

Use **↶** and **↷** in a view to turn it in 90-degree steps. Points, grids,
annotations, and the navigator follow the view. The grid covers the image only.
A view's **Enhance** opens brightness and contrast sliders for its image.
Changes apply as you drag, **Show Original** previews unadjusted pixels, and
**Reset** returns both values to 0. Display adjustments preserve source-image
pixel coordinates.

The main toolbar has five groups separated by pipe dividers. The tool groups
keep the 1.9.4 order: Annotate, Edit, then Count.

| Group | Controls |
| --- | --- |
| Layout | Left Panes, Right Panes, Views |
| Display | Points, Grid, Navigator, Annotations |
| Annotate | Landmark, Text Label, Line, Polygon |
| Edit | Select, Edit Shape, Snap, Trace |
| Count | Count Points, class list |

Tools share one active mode across all views. As the window narrows, Snap and
Trace move into the Edit Shape menu, then Display, Layout, Edit, and Annotate
each collapse into one button. A collapsed Annotate or Edit button shows its
active or last-used tool: click it to use that tool again, or use its arrow to
choose another. Count Points and the class list never collapse. Tooltips give
each control's name and shortcut.

Use **Annotations** to hide or show annotations and their count-region overlays
in all views. **View > Annotation Types** sets Landmarks, Text Labels, Lines,
and Polygons separately; these are grayed while Annotations is off. **View**
also holds the Points, Grid, Navigator, and Annotations toggles, **Grid
Settings…**, and the **Count Region** display options.

The menus group related commands with dividers. **File**: open and load; save;
import and export; recover and reset; quit. **Edit**: undo and redo; class
changes and Move by Offset; Delete and Clear Selection; Properties, Lock, and
Unlock. **Tools** mirrors the toolbar: Landmark, Text Label, Line, Polygon;
Select, Edit Shape, Snap, Trace; Count Points; **Count Region** (Use Whole
Image as Count Region, Count Region QA…).

The **Fields** pane follows the most recently clicked view. Coordinates and
field values belong to that image, while Survey ID and field definitions
apply to the project. Pending field edits are committed to their original image
before changing views or saving. Fields scroll vertically when needed. Use
**Add Field** and **Delete Field** to change the project's fields.

The **Project** pane holds Load, Save, Import, Recover, Export, and Reset. The
**File** menu has the same commands plus Open Directory…. The directory button and
**Working Directory** row sit below the views. Long paths shorten in the
middle. Hover for the full path, or right-click to copy it.

The Summary pane's Image and Count columns resize by dragging the divider in
their header. A collapsed image row shows the image's total count; expand it to
see the count for each class. The menu bar reads File, Edit, View, Tools, Help.

The status bar shows state only: the current tool and class, the active view's
drawing or selection, and the save state. Short
notices, such as “No image in the active view”, replace former pop-up messages.
Adding a point outside the count region shows a notice instead of a dialog;
**View > Count Region > Notify When Adding Point Outside** turns it off.

## Saving and recovery

Count points, field values, and project metadata are saved in the `.pnt`
project. Native annotations save immediately in LabelMe-compatible `.json`
sidecars beside the source images, with `.json.bak` backups of the previous
sidecar version. Keep the images and their sidecars together when moving a
project. Source images retain their original pixels.

The status bar reports unsaved point/field changes and save failures. A confirmed
save displays **Saved** briefly, then the save indicator becomes blank when idle.
Hover over the indicator for save and recovery details, or click it to save.

Every two minutes while point/field changes are unsaved, DotDotGoose writes a
separate recovery snapshot in the image directory and retains the preceding
snapshot. Use **Recover > Open Recovery Snapshot…** in the Project pane or the
**File** menu to open one, then save the recovered project to a chosen destination.
Recovery snapshots contain point/project data. Annotation geometry is stored in
its image sidecars.

See the [recovery documentation](docs/compare_pane.md#saving-and-recovery)
for snapshot filenames and behavior.

## Run from source

The application requirements are PyQt6 6.7.1, Pillow 10.3.0, and NumPy 1.26.4,
pinned in `requirements.txt`.

Clone the repository and enter its directory.

```bash
git clone https://github.com/khem-so-usfws/DotDotGoose.git
cd DotDotGoose
```

On Windows, use Anaconda Prompt or Miniconda Prompt to create the development
environment.

```bat
conda create -n ddg-dev python=3.12
conda activate ddg-dev
python -m pip install -r requirements.txt
python main.py
```

For later sessions, activate `ddg-dev`, enter the repository directory, and run
`python main.py`.

On Linux or macOS, use a Python 3.12 virtual environment.

```bash
python3.12 -m venv ddg-env
source ddg-env/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## Build a Windows executable

Run the build on Windows x64, from the repository root in the activated
development environment.

```bat
python -m pip install -r requirements-build.txt
build_windows.bat
```

The script runs the tests, builds the application using `DotDotGoose.spec`, adds
the license and documentation, and creates the versioned folder and ZIP.

```text
dist\DotDotGoose-1.9.5-windows-x64\DotDotGoose.exe
dist\DotDotGoose-1.9.5-windows-x64.zip
```

The package version comes from `ddg.__version__`. Generated `build/` and `dist/`
directories are ignored by Git. The complete application folder is required
for distribution.

### Recover from a staging error

If PyInstaller reports **Build complete** followed by **Access is denied** and
**Could not stage the versioned release directory**, first confirm that
`dist\DotDotGoose\DotDotGoose.exe` exists. Close any running copy of the built
application. The following commands copy that existing build into a new temp
folder, add the documentation, and create the ZIP.

Run these commands from the repository root in Anaconda Prompt.

```bat
set "DDG_STAGE=%TEMP%\ddg-1.9.5-release-%RANDOM%"
set "DDG_PACKAGE=DotDotGoose-1.9.5-windows-x64"

powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $package=Join-Path $env:DDG_STAGE $env:DDG_PACKAGE; New-Item -ItemType Directory -Path $package -Force | Out-Null; Get-ChildItem -LiteralPath 'dist\DotDotGoose' -Force | Copy-Item -Destination $package -Recurse -Force; Copy-Item -LiteralPath 'LICENSE','README.md','changelog.md','docs' -Destination $package -Recurse; $zip=$package+'.zip'; Compress-Archive -LiteralPath $package -DestinationPath $zip -CompressionLevel Optimal; Get-Item -LiteralPath $zip | Select-Object FullName,Length"

explorer "%DDG_STAGE%"
```

Use the ZIP in that temp folder as the release asset.

### Publish a release

Build from the exact commit being released. Extract the ZIP and test image
loading, counting in all views, selection/movement/deletion, save and reopen,
annotations, rotation, enhancement, recovery, undo/redo, and export. Include a
Windows machine without Python or Conda when testing the packaged application.

For each new release, commit the final source, push the release branch, and
create an annotated version tag. The example below uses `main` and `v1.9.5`.
Use a new version for a release following an already published tag.

```bat
git push origin main
git tag -a v1.9.5 -m "DotDotGoose 1.9.5"
git push origin refs/tags/v1.9.5
```

Create a release from that tag on the
[GitHub Releases page](https://github.com/khem-so-usfws/DotDotGoose/releases),
add release notes, and attach `DotDotGoose-1.9.5-windows-x64.zip`. The attached
Windows ZIP contains the executable and runtime files. GitHub's automatic
source archives contain the source code.

## Documentation

- [Native Annotations](docs/native_annotations.md)
- [Views, panes, workspace controls, and recovery](docs/compare_pane.md)
- [Changelog](changelog.md)

## Upstream project

This fork is based on the upstream
[DotDotGoose project](https://github.com/persts/DotDotGoose). Upstream executables
are available from the
[AMNH DotDotGoose page](https://biodiversityinformatics.amnh.org/open_source/dotdotgoose/).
Use this fork's releases for the features described here.

## Generative AI disclosure

During October and November 2026, OpenAI ChatGPT helped generate and revise
Python code, automated tests, and documentation for this fork, including work
on native annotations, dockable image panes, and workspace controls.
Development of versions 1.9.1 through 1.9.3 used OpenAI Codex with the GPT-6 model
family. In December 2026, development of versions 1.9.4 and 1.9.5 used Anthropic
Claude through Claude Code, including the photo selection editor, the controls
and workspace update, project fixes, tests, and documentation.
Automated tests check the affected workflows. The fork maintainer reviews
changes, tests the Windows releases, and is responsible for the released software.

Any use of trade, firm, or product names is for descriptive purposes only and
does not imply endorsement by the U.S. Government.

## Contributors

- Peter Erst — https://github.com/persts
- Ido Senesh — https://github.com/idoadse
- Julie Young — https://github.com/julieyoung6
- Ștefan Istrate — https://github.com/stefanistrate
- Khem So — https://github.com/khem-so-usfws
