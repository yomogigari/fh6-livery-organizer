# Livery Organizer for FH6

**Japanese / 日本語:** [README.md](README.md)

**Livery Organizer for FH6** is a Windows tool for listing, searching, and organizing paint designs (liveries) downloaded in the PC version of **Forza Horizon 6**.

It reads information from the local FH6 GameSave and game assets and generates an HTML report with thumbnails (an Excel report can also be created in the settings). The generated HTML provides search, filtering, sorting, organization states, tags, notes, backups, FH6 My Designs ordering, and optional integration with **Navigator Bridge for FH6**.

This repository and the release package contain three tools:

| Tool | Role |
| --- | --- |
| **Livery Organizer for FH6** (main tool) | Lists, searches, and organizes downloaded liveries and generates HTML / Excel reports. |
| **Livery Viewer for FH6** (optional) | Shows a report's livery in 3D on the FH6 car body. Bundled starting with v0.5.0. |
| **Navigator Bridge for FH6** (optional) | Moves the FH6 My Designs cursor to a livery position selected in Organizer. It also moves in My Vinyl Groups to a vinyl group selected in the Viewer. |

**v1.1.0** (release date 2026-12-31) brings a major redesign of the HTML report. More liveries fit on the screen, you can keep sorting them while a thumbnail is enlarged, and you can filter by clicking tags and charts. **Livery Viewer for FH6** adds a slideshow that switches through the liveries in the list while the car turns, plus Previous and Next buttons.

> [!TIP]
> ### ✨ [How do I use the latest features?](docs/LATEST-FEATURES_EN.md)
> One page with the settings for the newer features: the game's studio backdrop, reflections on the floor and the car, garage walls, two cars side by side, the slideshow, moving without bringing FH6 to the front, and moving without reopening My Designs.

> [!IMPORTANT]
> FH6's internal save-data and asset formats are not public specifications, and some parsing behavior is based on observations from real data. The 3D rendering of Livery Viewer for FH6 does not exactly match the in-game appearance.

## What's new in v1.1.0

> [!IMPORTANT]
> **Replace the three tools with v1.1.0 together.** After replacing them, run "Register Both" in Organizer's "Integration…" window and create the report again.

### HTML report: easier to read, faster to sort

- **More liveries at a glance**: vehicles with only a few liveries are placed side by side, and only one row (search, sort order and filters) stays at the top while you scroll. The card layout was redesigned too.
- **Sort while enlarged**: with a thumbnail enlarged, move to the previous or next livery with the ← → keys and choose Keep, Delete candidate, Favorite and so on.
- **Tags**: add or remove the tags you use often from the "+" on a card. Click a tag to show only the liveries with that tag.
- **Statistics**: see the number of liveries by month, manufacturer, creator and more as charts. Click a bar to show only those liveries.
- **Creator URLs**: save one link (X, Bluesky or any other URL) per creator. An icon appears next to the creator name in the report and in Livery Viewer.
- The number of liveries shown now appears next to the search box, and pressing "Move in FH6" on a card is all it takes to move to that position in FH6.

### Livery Viewer for FH6: keep looking without stopping

- **Slideshow**: switches to the next livery every 5, 10, 20 or 30 seconds while the car turns (S key).
- **Previous and Next**: switch liveries in the order and with the filter of the report or list, also with the ← → keys. The next livery is prepared while you look at the current one, so the wait is shorter.
- **Visual fixes**: fixed wheel center marks and white areas shown too dark, factory parts missing on some cars (148 vehicles), and more.
- Fixed an issue where the view stopped when switching between certain combinations of cars.

### Where files are saved

- If your Documents folder has been moved to another drive or OneDrive, the tools now use the moved folder. You can also change where livery copies and ZIP backups of the save data are stored.

### Version number

Organizer, Livery Viewer for FH6, and Navigator Bridge for FH6 are all **v1.1.0**. The bundled vehicle metadata is the **2026-11 update / 681 vehicles / package revision 5** (same as v1.0.0).

See [docs/releases/CHANGELOG.md](docs/releases/CHANGELOG.md) (Japanese) for the detailed change history.

## Main features

- List downloaded paint designs by vehicle
- Resolve vehicle name, manufacturer, year, and related information from FH6 assets where available
- Local HTML report with embedded thumbnails
- Excel output with thumbnails (when "Also create Excel (.xlsx)" is ON in the main window)
- Search, filtering, and sorting by vehicle, manufacturer, creator, year, title, and other fields
- 3D view of a livery applied to the car body from each report card (Livery Viewer for FH6)
- A list of your saved vinyl groups shown as flat pictures, with similar groups and liveries that probably use them (View vinyl groups in Livery Viewer for FH6)
- Japanese and English Organizer GUI / Viewer / Navigator Bridge / generated HTML / Excel output
- Language, theme (Follow system / Light / Dark), and folder settings shared by the three tools
- `/` shortcut to focus the search field and `?` shortcut to open Help
- Live-search optimizations for large reports
- FH6 My Designs order view
- Current real-slot sequence number and `#columnU / #columnD` FH6-position display
- Keep / Delete candidate / Undecided organization states
- Favorites, Review later, tags, and notes
- Persistent creator colors with a dedicated creator-color manager
- **Link creator names…**, which counts a creator who changed their name as one person (current names that Navigator Bridge read on the FH6 screen are also offered as candidates)
- **Creator URLs…** in the main window: register one URL per creator, such as X or Bluesky, to show an icon next to the creator in the report and in the Viewer lists; click it to open the page in your browser (other URLs use a chain icon)
- “Newer version exists” / “Latest version” marks for paints that the same creator published again, and a bulk action that marks the older versions as delete candidates
- “In use on a car” marks for paints applied to your current cars, with in-use / not-in-use filters (and a confirmation before marking them as delete candidates)
- **"Back up save data (ZIP)…"** in the main window copies every file in the GameSave save data folder into one ZIP (`Documents\Livery-Organizer-for-FH6\save-backups\FH6-save-date-time.zip`; the destination can be changed to another drive or folder). It shows the size, progress, and elapsed time, and can be stopped. The save data is only read; there is no function to put the ZIP back into the game
- Purchased paints (bought at the auction house or the aftermarket; `SoulBoundLivery_*` in the save data) are listed too, with a “Purchased” mark and “Purchased only” / “My Designs only” filters. They are not listed in My Designs, so they have no FH6 position and are not targets of Navigator Bridge moves or “Selected → Save copies” (3D preview, similar candidates, and the in-use mark work). Their thumbnails come from the thumbnail list FH6 keeps on this PC
- A notice in the Organizer window when paints were added or deleted after the report was generated
- Compare two paints side by side in 3D (Livery Viewer for FH6)
- Save copies of selected paints outside the save data, so you can still view them in Livery Viewer for FH6 after deleting them in FH6
- Creator upload-date display and newest-first / oldest-first sorting
- Similar-candidate review (exact thumbnail match and similar paint content) with Similar: highest first / lowest first sorting
- The match rate for "Similar content" can be chosen in the main window (60, 70, 80, or 90%; the default 70% gives the same results as before). **"Similar image candidates"** in the report filters (Very close / Close / Somewhat close; off by default) adds paints whose thumbnails have a similar perceptual hash (only cards without other similar candidates; available in reports with thumbnails embedded in the HTML)
- Re-download duplicate comparison and organization
- Organization-state changes and “Deleted in FH6” marking from comparison views
- Per-vehicle organization progress
- Temporary “Deleted in FH6” state with search, restore, and current-position recalculation
- Numeric creation-method audit score with high-to-low / low-to-high sorting
- Undo / Redo
- User-data and decision backups/restores, including data outside the current report
- CSV export
- In-browser diagnostics
- Optional Navigator Bridge for FH6 integration

The creation-method audit score checks five structural/statistical signals in saved `C_livery` data (shapes, colors, transform values, and similar) and shows the number of matching signals as `0/5` through `5/5`. It is not a determination of the creation method, a probability or confidence value, a paint-quality score, or an evaluation of the creator.

## Livery Viewer for FH6

**Livery Viewer for FH6** is a tool that shows a report's livery in 3D on the FH6 car body. It reads the FH6 game assets and the GameSave livery (`Livery_*` folder) as read-only input and renders them on your PC (WebGL2).

1. Put the release folder where you will keep it, then start `Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` and run **Register Organizer integration** once in the settings window (the registration stores the Viewer's location, so decide the location first). You can also register the Viewer and Navigator Bridge together with **Register Both** in Organizer's **Integration…** window. After registering, you can close the settings window. Opening a 3D preview starts the Viewer automatically.
2. Generate a report in Organizer. Reports that could confirm the FH6 installation location show "Preview" on each card.
3. Click "Preview". The Viewer window shows the car with that livery. If the browser asks whether to open an external application, allow it. Clicking another livery switches the view in the same window.

You can also choose a `Livery_*` folder in the Viewer settings window. **Choose** next to **Paint** in the settings window lists paints and vinyl groups from Game saves, Saved copies and folders registered with **Add a location...** (ZIPs too) as thumbnails, and you can search the **Paint** field by entering a title, creator or car name. From the preview screen, you can save the current view or a six-direction image as JPEG / PNG (the title, creator, upload date, and capture time are added below the image; the creator and upload date are included when the livery is opened from an Organizer report).

**View vinyl groups** in the settings window lists the vinyl groups in your save data (groups of shapes that can be applied to a livery) and shows the selected one as a flat picture. It shows the FH6 order, the position in FH6, similar groups, liveries that probably use the group, and the shape breakdown, and **Move in FH6** has Navigator Bridge move to the group in FH6's My Vinyl Groups. The save data and the game data are only read. See "バイナルグループを見る" (Japanese) in [src/viewer/README.md](src/viewer/README.md) for details. The **?** button at the top right of the 3D preview, the settings window, and the vinyl group window (or the `?` key) shows short help.

The Windows integration registration stores the Viewer's **absolute path**. If you move the Viewer folder, run "Register Organizer integration" again from the moved Viewer. Before removing the Viewer, run "Remove Organizer integration" in the settings window.

At the top right of the preview window, the frequently used controls (Auto rotate, Lights, image saving, Quit Viewer) are always shown, and **Body & parts** (body kit, parts, wheel size, open and close, flip the car), **Display** (Image quality, Auto-rotate speed, Language), **Lighting** (Game style, Xbox style, Garage (game reflections), Studio (game), Studio style, Light color, Reflections on the car, Reflect the car on the floor, Match HDR display look, Show garage walls), **No livery**, and **Demo privacy** are grouped into collapsible sections. The settings chosen in the window and the window size and position are used again the next time.

Main things you can do in the 3D preview window (see [src/viewer/README.md](src/viewer/README.md) for details):

- **Driver view**: use Front, Back, Left and Right under Driver at the bottom to look from the driver seat, and drag to look around. Zoom shows it 2x closer.
- **Opening doors, hood and trunk**: open and close parts with the same motion as the game, using the button for each part and Open all / Close all. Parts the game switches behind a fade to black switch during a fade, and parts that are taken off are no longer seen. Linking arms and struts move along. As in the game, some parts cannot be opened or closed while another part is open. Pop-up headlights light up when both sides are open. Cars with nothing for Open all do not show the two buttons. On a car opened for the first time, the controls show as preparing for a few seconds until the data is ready. As this follows how the game shows the car, some things are as hard to read as in the game.
- **Garage walls and flipping the car**: with Xbox style lighting, show the garage walls and ceiling reflected on the car around it. Turn the car upside down to see the underside.
- **Light color**: choose from Standard, Morning, Day, Afternoon, Dusk, Twilight and Night. The darker the time, the brighter the lights; the light color (LED bluish white, halogen warm yellow) and the light cast on the floor come from the data of each car.
- **Viewing a car without a livery**: in the Viewer settings window, search a car by name and view it without a paint, choosing black, red, white, silver or a factory color of the car, the finish, and the colors for Body 2, Rims and Brakes. An open car can also be switched with **No livery** in the 3D window.
- **Factory livery**: when a car that comes with a factory livery is opened without a paint (with the factory finish), its base pattern and logo plates are rendered. Clear the **Factory livery** check box under **No livery** in the 3D window to render the car in its plain color.
- **Garage (game reflections)**: one of the lighting choices. Lights, floor and background are the same as Xbox style; only the reflections on the body and glass come from the game's garage environment map.
- **Studio (game)**: one of the lighting choices. It shows the lights, reflections and backdrop of the game's Autoshow studio, read from the game files on your PC (the Xbox style room is used when they cannot be read). Reflect the car on the floor can be Off, When still or Always; Always can make movement less smooth. The car is not reflected while it is flipped upside down or when viewed from below the floor.
- **Traffic cars**: cars that players cannot use (traffic cars) can also be opened without a livery, with the body color only.
- **Wheel size**: choose the front and rear rim diameter and tire width from the values you can pick in the game (requires the GameDB).
- **Body kits**: kit names use the game's words, and kits switch in place in the window (a kit chosen for the first time can take a while to prepare).
- **Window color**: the livery on parts drawn as windows is mixed into the window color in the same ratio as the game's windows.
- **Resizing the window**: while you resize, the last picture is stretched; the view is redrawn cleanly when you stop.

On the development PC, a car opened for the first time takes about 2.5-3 seconds, a car opened before about 1.3 seconds, and the next livery of the same car about 1 second. The very first time the Viewer opens on a PC, it takes about 15-28 seconds because the rendering components are built for the first time.

The first time you open a 3D preview, the Viewer downloads three.js (MIT License), which it uses for 3D rendering, from the official npm distribution (an internet connection is required). The downloaded files are verified against fixed checksums and reused afterwards.

### Waiting in the background and preparing when Organizer starts

- After you close the window, the Viewer stays hidden for 10 minutes. A 3D preview opened during that time opens faster. While it waits, it still uses memory and remains visible in Task Manager.
- When Organizer starts, it starts the Viewer without a window and keeps it waiting (on by default). The Viewer stays while Organizer is running, and ends 10 minutes after Organizer closes, as above. Turn this on or off with the **Prepare the 3D preview when Organizer starts** check box in the Viewer settings window. It does nothing when the Organizer integration is not registered.
- The waiting time can be changed with `viewer_keep_alive_seconds` (seconds; `0` means no waiting) in `%LOCALAPPDATA%\Livery Organizer for FH6\PreviewBridge\preview-settings.json`. To end the Viewer immediately, press **Quit Viewer** at the top right of the preview window (you can also end `Livery-Viewer-for-FH6.exe` in Task Manager).

### Cache (preview-cache)

- Prepared data for each car is kept in `preview-cache` inside the report-output folder (by default `Documents\Livery-Organizer-for-FH6\preview-cache`). When you open a preview from the Viewer settings window, the location in its "preview-cache" field is used.
- To keep the cache from growing, the Viewer keeps only the three most recent livery preparations, deletes the body shapes of cars other than the three most recently used (they are rebuilt the next time the car is opened), and automatically deletes data made by older Viewer versions. Body shapes are stored compressed.
- No size limit is set by default. To set one, add a value in GB such as `"vehicle_cache_limit_gb": 2` to `preview-settings.json` (the car being shown and data used within the last 7 days are kept, so the cache can slightly exceed the limit).
- To delete the cache, make sure the Viewer has ended (see the background waiting and Organizer startup preparation above), then delete the `preview-cache` folder. It is rebuilt the next time a car is opened (which takes extra time).

### GameDB

With the FH6 GameDB (a decrypted SQLite file of the game's database), liveries are shown more accurately. Without the GameDB, liveries can still be shown in 3D, with the following differences:

- Game logo stickers: their images are looked up in the GameDB. Without it, they are omitted.
- Wheels and tires: the game's wheel and tire placement, sizes, and types come from the GameDB. Without it, the placement and sizes are estimated from the game files, and the car's own wheels with generic tires are shown (simplified wheels for cars that cannot be estimated).
- When something is omitted or estimated because the GameDB is missing, the Viewer shows a notice at the top of the screen.
- Unchecking **Use GameDB** in the Viewer settings window shows liveries without the GameDB while keeping it in place.

The GameDB is not included in the distribution or in this repository, and Organizer and the Viewer do not create, decrypt, copy, or modify it. A GameDB that the user has prepared locally is used, read-only, when it is placed at the following location (for other ways to specify it, see [docs/3D-PREVIEW-GAMEDB.md](docs/3D-PREVIEW-GAMEDB.md), Japanese):

```text
Documents\Livery-Organizer-for-FH6\game-data\fh6-gamedb.sqlite
```

`Documents` is your Windows Documents folder. If you have moved it to another drive or to OneDrive, use the folder at its new location (it is normally `%USERPROFILE%\Documents`, which is also checked when the GameDB is not found at the new location).

If you keep it somewhere else, specify it in the **GameDB** field of the Livery Viewer for FH6 settings window (it is checked before it is registered, and Organizer uses the same setting).

How to prepare the GameDB is not covered. If you prepare one, do so at your own responsibility and check the game's terms of use.

See [docs/3D-PREVIEW-GAMEDB.md](docs/3D-PREVIEW-GAMEDB.md) (Japanese) for details.

## Navigator Bridge for FH6

**Navigator Bridge for FH6** is an optional companion tool that moves the cursor in FH6's **My Designs** screen to a paint position selected in Organizer.

Organizer can display a position such as:

```text
#603 / #302U
```

`#603` is the current real-slot sequence number. `#302U` means column 302, upper row (U), in FH6 My Designs.

After selecting a move target, press `F` or use **Move to Selected Design in FH6**. Organizer passes the target position, current final real-slot number, and movement timing settings to Navigator Bridge.

Bridge calculates the required Left / Right / Down cursor inputs from `#001U` and sends the fixed cursor-key sequence to the FH6 window. In the Bridge window you can choose how keys are sent: **Send without bringing FH6 to the front** (default; Bridge sends key input to the FH6 window with PostMessage, FH6 keeps working even behind other windows, and no key is sent while FH6 is minimized) or **Bring FH6 to the front and send** (fallback; Bridge brings FH6 to the foreground, verifies it, and uses the standard Windows input API). With the optional **Move from the current position** setting on (off by default), Bridge does not reopen My Designs and sends only the difference from the current position read on the screen (see below).

There are two main uses:

1. Find a downloaded livery you want to use in Organizer first, move to its position in FH6, and then load it yourself with "Load Design".
2. Choose liveries to clean up in Organizer, check and delete them yourself in FH6, then mark them as "Deleted in FH6 (temporary)" so the remaining positions are recalculated, and move on to the next one.

Navigator Bridge is optional. Organizer alone can list, search, and organize liveries and export CSV / Excel.

### Integration registration

On first use, start Navigator Bridge by itself and run **Register integration** once (or run **Register Both** in Organizer's **Integration…** window). Windows stores the absolute path of the Bridge executable/script for the `navigatorbridgeforfh6://` protocol.

Register again from the new Bridge location if you:

- move Bridge to another folder;
- rename the Bridge file;
- switch between the EXE and running from source (Python);
- extract a newer release ZIP into a different folder and use it from there (release ZIPs from v0.5.0 on extract into a folder named after the version);
- registered the Bridge from the `python` folder of the v0.4.62 release ZIP.

You do not need to remove the registration before moving. Registering again from the new Bridge overwrites the registration with the new location.

If you replace an EXE with a newer version while keeping the same folder and filename, registration normally does not need to be repeated.

For detailed behavior and setup, see [docs/releases/NAVIGATOR-BRIDGE-README_EN.txt](docs/releases/NAVIGATOR-BRIDGE-README_EN.txt).

## Safety

### Livery Organizer for FH6 / Livery Viewer for FH6

Organizer and the Viewer treat the FH6 GameSave and FH6 game assets as **read-only inputs**.

They do not write, delete, move, rename, or overwrite the source data, and the GameSave directory cannot be used as a report-output location. Settings, caches, generated reports, and the Viewer's prepared data are stored outside the GameSave.

States such as Delete candidate or Deleted in FH6 (temporary) are Organizer-side organization data. They do not delete files from the GameSave.

None of Organizer, the Viewer, or Navigator Bridge has a network feature for sending the user's livery data to an external server. Livery Viewer for FH6 connects externally only the first time you open a 3D preview, to download three.js from the official npm distribution (`registry.npmjs.org`). (When running from source, `uv` also downloads Python packages.)

### Navigator Bridge for FH6

Navigator Bridge does not modify the FH6 GameSave, game files, or game memory.

The current Bridge accepts an FH6 target only when its title, after trimming outer spaces, **exactly matches `Forza Horizon 6`** and the owning process is **`forzahorizon6.exe`**. If more than one window satisfies both checks, Bridge stops instead of choosing one automatically. Before every Left / Right / Down / Up movement key, Bridge revalidates that the same target HWND still has the exact title and belongs to the FH6 process, and that it is still foreground (when bringing FH6 to the front) or not minimized (when sending without bringing it to the front); if any check fails, the next movement key is not sent.

Normal position movement can send only:

- Left
- Right
- Down

Only when the optional **Move from the current position** setting is on and the FH6 selection frame is read on the lower row, Bridge also sends `Up` to move from the lower row to the upper row (at most once per move and once per resend). Moves counted from `#001U` never send `Up`.

If the optional **Return to #001U** setting is enabled, Bridge additionally sends one fixed `Esc` followed by one fixed `Return` before normal movement. Arbitrary key codes, key names, or key sequences cannot be supplied through Organizer or the external URI (the Move from the current position setting cannot be changed from the URI either).

Bridge does **not** automate:

- Load Design
- paint selection
- paint deletion
- confirmation actions

It also does not inspect the FH6 screen with image recognition, read the game's internal paint/cursor position, or verify that the resulting cursor is at the expected item. Final confirmation, loading, and deletion remain user actions in FH6.

## Release package

GitHub Releases provides a ZIP (`Livery-Organizer-for-FH6-v1.1.0.zip`) containing the EXEs, the files they need to run, and the Japanese / English documentation. Extracting it creates a folder named after the version with the following files:

```text
Livery-Organizer-for-FH6-v1.1.0\
  Livery-Organizer-for-FH6.exe
  Navigator-Bridge-for-FH6.exe
  Livery-Viewer-for-FH6\
    Livery-Viewer-for-FH6.exe
    (files the Viewer needs to run)
  README.txt
  README_EN.txt
  NAVIGATOR-BRIDGE-README.txt
  NAVIGATOR-BRIDGE-README_EN.txt
  CHANGELOG.md
  LICENSE.txt
  THIRD-PARTY-NOTICES.txt
```

When you update from an earlier version and use the new folder, run "Register Both" in the new Organizer's "Integration…" window (or run "Register Organizer integration" in the Viewer and "Register integration" in Navigator Bridge again; both registrations store the absolute path of the EXE).

Livery Viewer for FH6 uses the files inside the `Livery-Viewer-for-FH6` folder. Keep the folder together; do not move the EXE out of it by itself.

Livery Viewer for FH6 and Navigator Bridge for FH6 are optional. If you do not use them, you do not need to start them.

The release ZIP does not include the source code or a Python version. The source code is published in this repository. The kit for building the Windows EXEs and the release ZIP yourself is in [build-kit/](build-kit/README_EN.md).

## Repository layout

| Location | Contents |
| --- | --- |
| `src/organizer/` | Livery Organizer for FH6 (Python) |
| `src/navigator_bridge/` | Navigator Bridge for FH6 (Python) |
| `src/viewer/` | Livery Viewer for FH6 (Python, JavaScript, Rust) |
| `docs/` | How to use the latest features, internationalization policy, 3D preview and GameDB, release documents (`docs/releases/`) |
| `build-kit/` | Build kit for the Windows EXEs and the release ZIP ([description](build-kit/README_EN.md)) |
| `tests/` | Tests |

`src/viewer/tools/livery/native/lo4fh6_native/` is the Rust source of a component that speeds up some of the Viewer's computations. The release Viewer includes the component (DLL) built from this source. When running from source, the component is not present and the same computations run in Python (they take longer).

## Languages and documentation

The user-facing UI of Organizer, Viewer, and Navigator Bridge currently supports **Japanese** and **English**. The language and theme are shared by the three tools. A language change takes effect immediately in Organizer, Navigator Bridge, and the Viewer settings window, without restarting (if you change it while Organizer is creating a report or Navigator Bridge is moving, the screen switches when that finishes). The 3D preview screen starts in the Windows display language rather than the shared language setting (English unless it is Japanese), and you can switch it with "Language" in "Display" at the top right of the screen. The 3D preview screen uses dark colors only. Dates are shown as YYYY/MM/DD in Japanese and DD/MM/YYYY in English (dates that follow the FH6 My Designs screen stay DD/MM/YYYY). Generated HTML and Excel output use the Organizer language that is active when the report is generated.

Livery titles, descriptions, creator names, vehicle/proper-name data, tags, notes, IDs, and similar user/game data are not translated.

Japanese is the source/primary language for the project's main documentation. English is maintained as the common second documentation language. The release ZIP also includes `README_EN.txt` and `NAVIGATOR-BRIDGE-README_EN.txt`.

If you find awkward or incorrect English, feedback is welcome. When possible, please propose the correction as a change to:

- Organizer: `src/organizer/locales/en.py`
- Livery Viewer for FH6: the translation table in `src/viewer/viewer_gui.py` (settings window) and `src/viewer/tools/livery-inspector/locales/en.js` (3D screen)
- Navigator Bridge: the translation table in `src/navigator_bridge/navigator-bridge-for-fh6.py`

A pull request with the relevant locale change is especially helpful. Translation changes may take time to review because wording, feature meaning, terminology consistency, tests, and UI/layout effects are checked before incorporation.

Additional UI languages may be added in the future, but a complete documentation set will not necessarily be maintained for every language. For languages other than Japanese, use the English documentation as the common reference.

See [docs/I18N_EN.md](docs/I18N_EN.md) for the translation and internationalization policy.

## Demo

A public demo generated from anonymized/dummy data is available here:

https://yomogigari.github.io/fh6-livery-organizer/fh6-livery-organizer-demo.html

For safety, the public demo disables launching Navigator Bridge and sending keys to FH6. The 3D preview (Livery Viewer for FH6) is not available in the public demo. The demo was generated with v0.9.0.

## Supported environment

Primary target environment:

- Windows 11
- PC version of Forza Horizon 6
- A common desktop web browser for generated HTML reports

Livery Viewer for FH6 additionally requires:

- A GPU that supports WebGL2
- The Microsoft Edge WebView2 Runtime (included with Windows 11)
- An internet connection the first time you open a 3D preview, to download three.js

Development and verification are centered on the Microsoft Store / Xbox App version.

Users have reported successful Organizer use with the Steam version, but Steam is not an officially verified development environment and save/game paths or file layouts may differ. Navigator Bridge and Livery Viewer for FH6 are also not formally verified on Steam. Navigator Bridge requires both the exact `Forza Horizon 6` window title and a verifiable FH6 owning process.

## Running the tools

### Windows EXE

- **Organizer**: run `Livery-Organizer-for-FH6.exe`.
- **Livery Viewer for FH6**: run `Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` and, on first use, run "Register Organizer integration".
- **Navigator Bridge**: run `Navigator-Bridge-for-FH6.exe` and, on first use, run **Register integration**.

After the Organizer GUI starts, confirm the FH6 save location, FH6 installation path, and report-output location as needed. They are normally detected automatically.

Fully closing FH6 before scanning is recommended.

### Running from source

Organizer and Navigator Bridge run on Python 3.12 or later using only the standard library (Tkinter for the GUI). From this repository's folder, run:

```powershell
python src\organizer\livery-organizer-for-fh6.py
python src\navigator_bridge\navigator-bridge-for-fh6.py
```

With `uv`:

```powershell
uv run src\organizer\livery-organizer-for-fh6.py
uv run src\navigator_bridge\navigator-bridge-for-fh6.py
```

Navigator Bridge can also be started without a console window from `src\navigator_bridge\start-navigator-bridge-quiet.vbs` (requires `uv`). To use a Bridge running from source with Organizer, start that Bridge by itself and run **Register integration**. The registration stores the `pythonw.exe` of the base Python that runs Bridge (not the virtual environment launcher, so no console window appears). Bridge cannot be registered from a Python in a temporary folder or in the uv cache, or from a Python without a usable `pythonw.exe` (Bridge shows the reason).

Livery Viewer for FH6 uses `uv` and Python 3.12. Run `src\viewer\start-viewer-gui.cmd` (or `start-viewer-gui-quiet.vbs` to start without a console window) to open the Viewer settings window. On first launch, `uv` downloads the required Python packages (Pillow, numpy, psutil, and pywebview). A Viewer running from source does not have the speed-up component (DLL), so it takes longer to show a car than the release version. See [src/viewer/README.md](src/viewer/README.md) (Japanese) for details.

## Generated files

Normal mode generates:

```text
livery-organizer-for-fh6.html
```

The HTML normally embeds thumbnails and can be viewed as a standalone file.

When "Also create Excel (.xlsx)" is ON in the main window (OFF by default), `livery-organizer-for-fh6.xlsx` is also created. Excel also embeds thumbnails. When OFF, no Excel file is created and report generation finishes sooner. An Excel file created earlier is not deleted from the output folder. On the command line, use `--export-excel` / `--no-export-excel` (defaults to the saved setting).

Optional analysis JSON/CSV files can be written under a `data` directory.

HTML-side exports use names such as:

```text
livery-organizer-for-fh6-userdata.json
livery-organizer-for-fh6-decisions-backup.json
livery-organizer-for-fh6-decisions.csv
livery-organizer-for-fh6-decisions-filtered.csv
```

For settings and cache locations, see "Settings / cache locations" in the release [README_EN.txt](docs/releases/README_EN.txt).

## Organizer data stored in the browser

The generated HTML stores the following in browser `localStorage`:

- Keep / Delete candidate / Undecided
- Favorite
- Review later
- tags
- notes
- Deleted in FH6 (temporary)
- some UI settings

These values are not written back to the FH6 GameSave.

Deleted in FH6 (temporary) is local to that generated HTML and is not carried into a newly generated report. Use the built-in backup functions for organization data you want to preserve.

## Limitations

FH6 save-data and game-asset structures are not controlled by this project. Game updates, format/location changes, or environment differences can cause parsing failures or misidentification.

The 3D rendering of Livery Viewer for FH6 is an independent reproduction from the game files and does not exactly match the in-game appearance. It has not been verified to match the Xbox or PC game screen.

Navigator Bridge does not read the cursor position from the game's memory. With “Screen check” on (the default; you can turn it off in the Bridge window), it captures only the leftmost column of My Designs in the FH6 window, waits for the selection frame after reopening My Designs, reads the title and date of the selected design with the text recognition built into Windows (through Windows PowerShell), and resends Left / Right / Down (up to twice) if the position is wrong. With **Move from the current position** on (off by default; available only while the position check is on), Bridge reads the title, creator, and date in the selection frame before moving, finds the current position, and sends only the difference without reopening My Designs. It picks the fewest keys among Right, Left, and the wraps between column `#001` and the last column in either direction, and sends `Up` once only to move from the lower row to the upper row. When Bridge cannot confirm that the screen is My Designs (no selection frame, or the text in the frame has no date), it stops without sending any key, including `Esc` / `Return`. When designs with the same title sit next to each other, when the text still does not match any design in the save data after trying again, or when the FH6 screen does not change after the first key (for example right after deleting a design; Left / Right is sent once more), it goes back to the usual route (reopen and move from `#001U`); the completion message tells which route was used. For a move that arrives while another move is running, Bridge uses the position where the previous move arrived and skips reading it again. As before, the save-data order must match the order in FH6 (mark designs deleted in FH6 as “Deleted in FH6 (temporary)”). This setting is not used for My Vinyl Groups. Captured images are not sent anywhere. If the screen cannot be captured or read, Bridge only sends keys at the set intervals; dropped key input can then leave the cursor at a different position. Adjust the timing settings when necessary and confirm the final state in FH6.

When the check after a move reads a creator on the tile (the current gamertag on the FH6 screen) that differs from the name in the save data, Bridge counts “save-data name → screen name” in `navigator-bridge-creator-sightings.json`, in the same folder as the navigation settings. Names that look like misread text (`I` and `1`, `O` and `0`, and so on) are not counted. Link Creator Names in the Organizer offers only pairs read at least twice as candidates and never links them automatically.

**“Check all My Designs”** (from the Bridge window, or from “Link Creator Names” in Organizer) goes through My Designs in FH6 from #1 to the end and reads the title, creator, and date of eight paints per screen (about 2–3 minutes for 1,000 paints). It reports whether the order matches the save data and which creators changed their name; the name pairs appear as candidates in “Link Creator Names”. It only sends Left and Right, plus the fixed `Esc` and `Return` that return to #1 at the start. If it is stopped partway, the next run starts again from #1.

The **Move in FH6** button (or the `F` key) in the Vinyl Groups tool of Livery Viewer for FH6 moves to the selected vinyl group in FH6's My Vinyl Groups screen. The order is read from the vinyl groups in the save data (read only). The screen-reading values for My Vinyl Groups (frame position and color) have not yet been tuned against the real game. Therefore, in My Vinyl Groups, Bridge stops without sending any key when it cannot see the selection frame (reopening with `Esc` → `Return` returns the selection to #1; this was checked in the real game). The keys are the same as for My Designs (Left, Right, Down, and the fixed `Esc` / `Return`).

When reporting a problem, do not publish private information or your actual GameSave files.

## Unofficial project

This is an unofficial, non-commercial fan-made project. It is not affiliated with, endorsed by, sponsored by, or approved by Microsoft, Xbox, Turn 10 Studios, Playground Games, or the Forza franchise.

It is not intended to automate game progression, competition, economy, rankings, or similar gameplay systems.

Product names, service names, trademarks, and other rights belong to their respective owners. Users are responsible for reviewing the rules and terms that apply to their use.

## License

Copyright (c) 2026 yomogigari

Author: yomogigari (X: [Yomogigari](https://x.com/Yomogigari))

This project is released under the [MIT License](LICENSE).

The MIT License is a permissive license that broadly allows use, copying, modification, and distribution, provided that the copyright notice and the license notice are retained.

For third-party components bundled in the release ZIP and their licenses, see `THIRD-PARTY-NOTICES.txt` in the ZIP.

### No warranty / disclaimer

The software is provided without warranty.

**To the maximum extent permitted by applicable law, the author is not liable for any direct or indirect damages, data loss, lost profits, or any other claims, damages, or liabilities arising from the use of or inability to use the software.** Back up important data as appropriate and use the software at your own responsibility.

For the formal terms, see the MIT License text in [`LICENSE`](LICENSE).
