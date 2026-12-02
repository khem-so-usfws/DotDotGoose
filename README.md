# DotDotGoose

DotDotGoose is a free, open source tool for manually counting objects in images.
This fork extends upstream DotDotGoose 1.7.1 with native annotations, up to four dockable
image panes, and shared counting and editing tools.

Current fork version **1.9.4**.

Count points and annotations retain original-image pixel coordinates, making
them suitable for review, analysis, and future computer-assisted counting.

## Download and run on Windows

Download the Windows x64 ZIP from this fork's
[GitHub Releases](https://github.com/khem-so-usfws/DotDotGoose/releases).
Extract the entire archive, then run `DotDotGoose.exe` inside the extracted
folder. Keep the bundled runtime files alongside the executable.

The 1.9.4 package is named `DotDotGoose-1.9.4-windows-x64.zip`. Python and Conda
are required only when running from source or building a release.

## Counting and image panes

Select a class in the left sidebar, choose **Count dots**, and click any open
image to add count points. The class and project counts are shared. Each pane
is editable and has its own photo picker, Previous/Next, Fit, 1:1, rotation,
and Enhance controls. Previous/Next steps through filenames in that pane alone.

Use the **Panes** toolbar button to restore your last multi-pane setup. Its
arrow lets you choose one to four panes, arrange docked views, or reopen an
individual pane. Docked layouts include side by side or stacked for two panes,
one large view beside two stacked views for three, and a 2 × 2 grid for four.

- Drag a pane's title bar out of the workspace to float it on another monitor.
  Drag it back over the image area and use the docking preview to place it.
- Use **More > Float pane** or **More > Dock pane** for the same commands.
- Closing a floating pane remembers its photo and view settings. It reopens
  **docked** in the main window.
- The app remembers the open setup, including windows still floating when you
  quit, along with each pane's image and view settings for that working folder.
- Click a pane or its header controls to make it active. The right sidebar
  follows that pane, and Ctrl+Z/Ctrl+Y work across the project in edit order.
- Use **Navigator** for the overview inset. Zoom and pan are independent.

For a colony-wide annotation pass, keep a wide or overlapping reference photo
in one pane and use the others to mark count regions and cutlines before
counting. See the [Panes guide](docs/compare_pane.md) for the full workflow.

### Navigation and keyboard controls

| Input | Action |
| --- | --- |
| Click in Count dots | Add a count point in the selected class |
| Shift+drag in Count dots | Select count points within a rectangle |
| C+drag | Temporarily pan |
| Z+drag | Rectangle zoom in |
| X+drag | Rectangle zoom out |
| Mouse wheel | Incremental zoom |
| Ctrl+Z / Ctrl+Y | Undo / redo across all panes |
| Enter or double-click while drawing | Finish a line or polygon |
| Esc | Cancel an unfinished shape or clear selection, retaining the selected tool |

C, Z, and X also work while drawing or editing annotations. Choose **Count dots**
to return to counting after using another tool.

## Photo selection from Auto-DDG Cutline

Open the original photo folder or a DDG project. Choose **View → Photo Selection
→ Load Selection JSON…** and open one of the companion's files:

- `tier2-selection.json` contains the exact photos checked before **Refine
  cutlines**. In the refinement job, this file is one folder above the nested
  `run.json` and report. Use it for counting on the reviewed set.
- `selection-plan.json` contains the plan's counting subset. Use the Tier 1
  copy to review the initial recommendation in DDG.

DDG matches original filenames. Every picker, Previous/Next, and the count
sidebar show the selected photos in filename order. When an open pane shows a
photo outside the selection, DDG switches it to a selected photo. The status
bar shows the number of selected and total project photos. If any requested
photo is missing, the import reports the missing filenames and keeps the
current selection.

**Export…** uses the selection for Counts CSV, Points CSV, and image chips.
Counts CSV includes selected photos with zero counts. Use **Export… → All
photos** to export the full project while keeping the filter. **Overlay…**
exports the active photo. Save and recovery include the full project, and
image annotation sidecars stay with their respective photos.

Choose **View → Photo Selection → Show All Photos** to clear the filter.
Saving the project stores the working selection in the `.pnt`, so reopening
the project restores it. Older DDG versions ignore it and open every photo.

### Editing the selection

Choose **View → Photo Selection → Edit Selection** to open the selection pane.
It docks beside the workspace or floats, and lists every project photo,
including photos the companion excluded. It works with no JSON loaded, starting
from all photos.

- Check or clear a photo to include or exclude it. Each change applies at once
  to every pane's picker, Previous/Next, the count sidebar, the status bar, and
  selected-photo exports. A pane showing a newly excluded photo moves to the
  nearest included photo after it.
- Type in the filter box to narrow the list by filename. **Include filtered**,
  **Exclude filtered**, and **Invert filtered** act only on the listed rows.
- The **Dots** column shows each photo's dot total. An excluded photo with dots
  is marked in amber: its dots stay in the project but leave selected-photo
  exports. **+** and **−** mark photos added to or removed from the original.
- Selecting a row previews the photo in the pane, including excluded photos.
  Double-click or press Enter to open an included photo in the active pane.
- **Restore Original** (also **View → Photo Selection → Restore Imported
  Selection**) returns to the imported selection.
- **Save As…** (also **Save Selection As…**) writes a new JSON file, suggested
  as `<original name>-ddg-edited.json`. It never overwrites the original file,
  `selection-plan.json`, `tier2-selection.json`, or `run.json`.

At least one photo stays included. Saved files use the companion's
`selection-plan.json` layout (`schema_version` 1, `photos`, `counting_set`) with
`counting_set_source` set to `analyst`, and record their provenance:
`source_application` (`DotDotGoose`), `source_version`, `created_at`,
`original_selection` (relative path, SHA-256, description, and filenames), and
`modification_history` (photos added and removed). DDG reloads these files with
their original, so Restore Original still works.

## Native annotations and shape editing

Use **Landmark**, **Line**, or **Polygon** to mark reference points, cutlines, and
count regions directly in any open pane. The first click activates that pane and
starts the shape. Drawing tools stay selected after a shape is completed.
Finish an unfinished shape with Enter, or cancel it with Esc, before changing
tools or images or starting a shape in the other pane.

Choose **Text Label** beside **Landmark**, click a photo, and enter a short
caption such as “Start count here.” The outlined text stays upright and readable
when you zoom or rotate the photo. To edit the text, select the label and open
**Annotation properties…** from its right-click menu. Text labels are saved with
the photo's annotations and leave the dot counts unchanged.

Choose **Select** to work with count dots and annotations together.

| Input | Action |
| --- | --- |
| Click an item | Select it |
| Shift+click | Add or remove an item from the selection |
| Shift+drag | Add visible items fully enclosed by the selection rectangle |
| Drag an already selected item | Move the selected group |
| Change class… in the selection or right-click menu | Reclassify the selected dots |
| Delete / Backspace | Delete selected items |
| Esc or click empty space | Clear the selection |

The first click selects an item. Use a subsequent drag to move it. Moves and
deletions of mixed dot/annotation groups are single undoable actions. A selection
containing a locked annotation must be unlocked or adjusted before moving or
deleting it. An overlap menu helps choose between nearby items.

The pane's selection menu offers **Move by pixel offset**, Delete, and Clear
selection. **Annotation properties…** controls labels, captions, and locking.
Use **Annotations > Symbology…** to change the appearance of landmarks, cutlines,
and count regions.

In any pane, **Change class…** works in Count dots and Select. Choose an
existing class and click **Apply**. Counts and dot colors update together, and
the dots stay selected. The entire change is undoable in one step.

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
Snap and Trace are accessible through the **Edit Shape** menu.

Count-region polygons can dim the area outside a region, highlight outside
points, and support QA review. Standard point totals and exports include all
count points, including those outside a count region.

See [Native Annotations](docs/native_annotations.md) for geometry, sidecar, and
count-region workflows.

## Image display and workspace

Use the rotation buttons in any pane to rotate its view in 90-degree steps.
Dots, grids, annotations, and the navigator follow the view. **Enhance** provides
independent brightness and contrast controls with Apply, Reset, and an original
image preview. Both values start at 0 and can be lowered to −100. Press Enter
after typing a value to apply both settings.

Zoom, pan, rotation, and enhancement settings are remembered per image within
each pane and restored when reopening the working folder. **Reset view** returns the image upright and
fits it to the pane. Display adjustments preserve source-image pixel coordinates.

The main toolbar has three groups separated by pipe dividers.

| Group | Controls |
| --- | --- |
| Panels | Left sidebar, Right sidebar, Panes |
| Display | Dots, Grid, Navigator, Annotations |
| Tools | Landmark, Text Label, Line, Polygon, Select, Edit Shape, Snap, Trace, Count dots, Class |

Tools share one active mode across all panes. The selected class appears beside
Count dots, or beside the active-tool selector when the toolbar is compact.
Toolbar groups collapse into menus as the window narrows.

The sidebar and Panes buttons stay pressed while their areas are visible.
Use **Annotations** to hide or show annotations and their count-region overlays
in all panes. **Annotations > Show Text Labels** controls text labels separately
from landmarks, cutlines, and count regions. Per-type settings are retained.

Both sidebars start open and can be toggled or resized. The left sidebar starts
at 425 pixels when space permits. The right sidebar initially receives one quarter
of the space remaining after the left sidebar. Custom fields scroll vertically
when needed to keep their editors usable.

The right sidebar follows the most recently clicked pane. Its heading identifies
the pane number. Coordinates and custom-field values belong to that image,
while Survey ID and field definitions apply to the project. Pending field edits
are committed to their original image before changing panes or saving.

The **Working Directory** row below the images displays the image folder. Long
paths shorten in the middle. Hover for the full path, or right-click to copy it.

## Saving and recovery

Count dots, custom-field values, and project metadata are saved in the `.pnt`
project. Native annotations save immediately in LabelMe-compatible `.json`
sidecars beside the source images, with `.json.bak` backups of the previous
sidecar version. Keep the images and their sidecars together when moving a
project. Source images retain their original pixels.

The status bar reports unsaved point/field changes and save failures. A confirmed
save displays **Saved** briefly, then the save indicator becomes blank when idle.
Hover over the indicator for save and recovery details.

Every two minutes while point/field changes are unsaved, DotDotGoose writes a
separate recovery snapshot in the image folder and retains the preceding
snapshot. Use **Recover > Open recovery snapshot** beside Load, Import, Save,
and Reset to open one, then save the recovered project to a chosen destination.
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
dist\DotDotGoose-1.9.4-windows-x64\DotDotGoose.exe
dist\DotDotGoose-1.9.4-windows-x64.zip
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
set "DDG_STAGE=%TEMP%\ddg-1.9.4-release-%RANDOM%"
set "DDG_PACKAGE=DotDotGoose-1.9.4-windows-x64"

powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $package=Join-Path $env:DDG_STAGE $env:DDG_PACKAGE; New-Item -ItemType Directory -Path $package -Force | Out-Null; Get-ChildItem -LiteralPath 'dist\DotDotGoose' -Force | Copy-Item -Destination $package -Recurse -Force; Copy-Item -LiteralPath 'LICENSE','README.md','changelog.md','docs' -Destination $package -Recurse; $zip=$package+'.zip'; Compress-Archive -LiteralPath $package -DestinationPath $zip -CompressionLevel Optimal; Get-Item -LiteralPath $zip | Select-Object FullName,Length"

explorer "%DDG_STAGE%"
```

Use the ZIP in that temp folder as the release asset.

### Publish a release

Build from the exact commit being released. Extract the ZIP and test image
loading, counting in all panes, selection/movement/deletion, save and reopen,
annotations, rotation, enhancement, recovery, undo/redo, and export. Include a
Windows machine without Python or Conda when testing the packaged application.

For each new release, commit the final source, push the release branch, and
create an annotated version tag. The example below uses `main` and `v1.9.4`.
Use a new version for a release following an already published tag.

```bat
git push origin main
git tag -a v1.9.4 -m "DotDotGoose 1.9.4"
git push origin refs/tags/v1.9.4
```

Create a release from that tag on the
[GitHub Releases page](https://github.com/khem-so-usfws/DotDotGoose/releases),
add release notes, and attach `DotDotGoose-1.9.4-windows-x64.zip`. The attached
Windows ZIP contains the executable and runtime files. GitHub's automatic
source archives contain the source code.

## Documentation

- [Native Annotations](docs/native_annotations.md)
- [Panes, workspace controls, and recovery](docs/compare_pane.md)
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
family. In December 2026, development of version 1.9.4 used Anthropic Claude
through Claude Code, including the photo selection editor, project fixes, tests,
and documentation.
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
