# Windows Build Kit for Livery Organizer for FH6

**日本語:** [README.md](README.md)

This kit builds the three EXEs (Livery Organizer for FH6, Navigator Bridge for FH6 and Livery Viewer for FH6) and the release ZIP
from the `fh6-livery-organizer` source (Windows only; the EXEs are built with [Nuitka](https://nuitka.net/)).

- The kit does not hold copies of the source or checksums of it. The source that is built is determined by its Git commit.
- No windows are shown (the built EXEs are checked only with `--help` and the role dispatch of the Viewer).

## Requirements

| Item | Description |
| --- | --- |
| Windows 10/11 (x64) | |
| [uv](https://docs.astral.sh/uv/) | Provides Python 3.12 and the packages for the build (Nuitka 4.1.3, pywebview 6.2.1, etc.; the versions are in `BUILD_REQUIREMENTS` in `build-suite.py`) |
| git | Reads the source commit and whether there are uncommitted changes |
| Rust 1.100.0 (target `x86_64-pc-windows-gnu`) | Builds the Viewer's native component `lo4fh6_native.dll`. Visual Studio is not needed. `cargo` is looked up in the environment variable `LO4FH6_CARGO`, then PATH, then `%USERPROFILE%\.cargo\bin`. The build stops if the version differs (see "Native component" below) |
| MinGW64 | Downloaded by Nuitka on the first build (`--assume-yes-for-downloads`) |
| Source | A Git working tree of `fh6-livery-organizer` (see "Source location" below) |

The source must contain the following (otherwise the build stops before starting):

- The sources in `src/organizer`, `src/navigator_bridge` and `src/viewer`.
- The documents for the release ZIP: `README.txt`, `README_EN.txt`, `CHANGELOG.md`, `NAVIGATOR-BRIDGE-README.txt` and `NAVIGATOR-BRIDGE-README_EN.txt` in `docs/releases`, and `LICENSE`.
- No built files (`.dll`, `.exe`, `.pyd`) and no files with `research` in their names in `src/viewer` (the build stops if there are any; the source holds only what comes before the EXE build).
- The versions of the three tools must match (if the Organizer `VERSION` is `X.Y.Z`, the Navigator Bridge `APP_VERSION` must be `vX.Y.Z`).

## Source location

Pass the source working tree with `--source-root`. If omitted, the kit looks in this order:

1. The Git repository that contains the kit (when the kit is placed inside the source repository)
2. `fh6-livery-organizer` next to that repository (when the kit is placed in another repository)

If neither is found, the build stops and asks for `--source-root`.

## Usage

Double-click `build-suite.bat` (no arguments).

- The build work (build environment, Tcl/Tk, EXE builds, reports) is done in a short path on the same drive as the kit: `<drive>:\lo4fh6-build\<date-time>`.
- The results (release ZIP, release folder, build record) are also copied to `this folder\out\<date-time>\release` (`out\` is not tracked by Git).
- Why the work path is kept short: Nuitka creates `module.<module name>.c` in the work path. If that path exceeds the Windows limit (260 characters), the C compilation stops with "No such file or directory". Before starting, the kit checks the path length with the longest module name and stops if it exceeds 250 characters.

With arguments (PowerShell):

```powershell
cd <this folder>
.\build-suite.bat --output-root <drive>:\lo4fh6-trial --lto no
```

| Argument | Description |
| --- | --- |
| `--source-root <folder>` | The source working tree (see "Source location" above) |
| `--output-root <folder>` | The place for the build work and the output. It is newly created (the build stops if it is not empty). In this case nothing is copied to `out\`. Use a short path |
| `--lto yes\|no` | Link-time optimization. The default is `no` (releases are built this way since v0.9.0). `yes` is the earlier way and takes longer |
| `--release` | Builds a release. It refuses a source with uncommitted changes or a commit that is not in `origin/main`. Sets `draft` in the build record to `false` and writes `SHA256SUMS.txt` next to the ZIP |
| `--resume` | Continues in an output folder where a build stopped (the existing build environment, Tcl/Tk and EXEs are not rebuilt; the native component is always checked with cargo) |
| `--cache-root <folder>` | Where build results are kept for reuse (default: `<drive>:\lo4fh6-build\_cache`). See "Reuse" below |
| `--no-exe-cache` | Builds without reusing EXEs and without keeping them |

Approximate time (measured on 2026-12-10, without other heavy work running):

| | Empty cache (everything is built) | Nothing changed in the three tools | One file used by all three changed |
| --- | --- | --- | --- |
| `--lto yes` (total) | about 12.5 min (749 s) | about 33 s | about 9 min (548 s) |
| Organizer / Bridge / Viewer | 125 / 76 / 495 s | reused | 99 / 74 / 345 s |
| `--lto no` (total) | about 13.5 min (803 s) | about 33 s | about 4.7 min (284 s) |
| Organizer / Bridge / Viewer | 180 / 95 / 494 s | reused | 69 / 50 / 129 s |

The time of each step is written to `timings_seconds` in the build record (`BUILD-INPUTS.json`).

### Reuse

To avoid rebuilding, the following are kept in the cache folder (`--cache-root`) and reused:

- **EXEs**: each EXE is keyed by the checksum of everything passed to Nuitka (the source files, the Nuitka arguments, all packages in the build environment and their versions, the Python version, Tcl/Tk, the kit's `assets` and `build-suite.py`). Checksums of the files are recorded when an EXE is stored and verified before it is reused. The newest three are kept for each EXE. The Viewer's build identity (which includes the source commit) is not part of the key; it is written to the release folder after the build.
- **Native component (Rust)**: the build folder is kept, and it is emptied when the source has changed. The checksum of the DLL is verified every time.
- **Tcl/Tk**: kept for each Python version.
- **C files (ccache)**: the C files generated by Nuitka are reused one by one (`<cache-root>\ccache`, up to 4 GB). The kit uses the ccache 4.12.3 that comes with the GCC 15.2.0 (WinLibs) downloaded by Nuitka, and verifies its SHA-256 (`CCACHE_SHA256` in `build-suite.py`). ccache is a build tool and is not part of the release.

Whether each EXE was reused, and its key, are written to `exe_cache` in the build record.

It can also be run directly with `uv run`:

```powershell
uv run --no-project --python 3.12 python -X utf8 build-suite.py --output-root <drive>:\lo4fh6-trial
```

## Output

`<work path>\release\` (when started by double-click, the same files are also in `this folder\out\<date-time>\release\`)

| File | Contents |
| --- | --- |
| `Livery-Organizer-for-FH6-v<version>.zip` | The release ZIP. It holds the folder below, with the folder name at the top. <version> is the common version of the three tools, read from the Organizer `VERSION` |
| `Livery-Organizer-for-FH6-v<version>\Livery-Organizer-for-FH6.exe` | Single-file (onefile) |
| `Livery-Organizer-for-FH6-v<version>\Navigator-Bridge-for-FH6.exe` | Single-file (onefile) |
| `Livery-Organizer-for-FH6-v<version>\Livery-Viewer-for-FH6\Livery-Viewer-for-FH6.exe` | Folder form (it restarts itself many times, so unpacking on every start is avoided). Includes the native component `tools\livery\native\lo4fh6_native.dll`. The Android part of pywebview (`pywebview-android.jar`) is not included |
| `Livery-Organizer-for-FH6-v<version>\THIRD-PARTY-NOTICES.txt` | The list of bundled third-party components and their license texts (see "License notices" below) |
| `Livery-Organizer-for-FH6-v<version>\README.txt` and others | The documents in `docs/releases` of the source, and `LICENSE` (as `LICENSE.txt`) |
| `BUILD-INPUTS.json` | The build record (not included in the ZIP): the source folder name, the `origin` URL, the commit, whether there are uncommitted changes, the package and Rust versions, and the SHA-256 of the inputs, outputs and ZIP. No paths on the PC are written |
| `SHA256SUMS.txt` (only with `--release`) | The SHA-256 of the ZIP (same format as `sha256sum`). Publish it together with the ZIP |

The work path also gets the build environment (`.build-venv`), a copy of Tcl/Tk (`.build-tk`), the work folder (`build-work`) and the Nuitka reports (`build-reports`). These contain paths on the PC, so do not distribute them.

## Native component (Rust)

- The source is `src/viewer/tools/livery/native/lo4fh6_native` (a cdylib without external crates; it uses the standard library).
- The kit copies the source to the work path and builds it with `cargo build --release --locked --target x86_64-pc-windows-gnu`.
  To get the same bytes from the same source, variations of the path (`--remap-path-prefix`), time (`SOURCE_DATE_EPOCH=0`, `--no-insert-timestamp`) and image base (`--image-base=0x6b4f0000`) are removed.
- The build stops if the SHA-256 of the built DLL differs from `DLL_SHA256` in `src/viewer/tools/livery/native_kernels.py` of the source (the Viewer does not load a different DLL).
- The DLL is placed only in the folder of the Viewer EXE (`--include-data-files`; `--include-data-dir` drops DLLs). After the build, the checksum of the DLL in the EXE folder is checked as well.
- When running from source (without the DLL), `native_kernels.py` does the same calculation in Python.

## Notes on building the Viewer EXE

- The pywebview handling of Nuitka 4.1.3 drops `webview.platforms.win32` of pywebview 6 (startup then stops with "pythonnet cannot be loaded"). Including it explicitly stops the build with a conflict.
  So the kit uses `--disable-plugin=pywebview --include-package=webview --include-package-data=webview` and excludes the non-Windows GUI parts with `--nofollow-import-to`.
- The Viewer does not use Tkinter, so it is excluded with `--nofollow-import-to=tkinter`.
- The icon of the Viewer EXE is `assets/livery-viewer-for-fh6.ico`. The SHA-256 of the same ICO is written in `APP_ICON_SHA256` in `src/viewer/viewer_app_icon.py` of the source (the window icon). The build stops if they differ.
- The screen HTML and JavaScript (`tools/livery-inspector`), the page of the vinyl group tool (`tools/vinyl-group-viewer`), the material tables (`tools/livery/*.json`) and `organizer-preview-request.schema.json` are included as data.
- The vinyl group tool (`--lo4fh6-run=vinyl-groups`) is imported inside the role dispatch, so it is named with `--include-module=vinyl_group_viewer --include-package=vinyl_groups`.
- `--help` of the Organizer EXE stops when its output goes to a pipe, because the Windows default code page (cp932) cannot write "¥". The kit runs it with `PYTHONIOENCODING=utf-8` for the check.

## License notices

`tools/collect-third-party-notices.py` creates `THIRD-PARTY-NOTICES.txt` from the build environment.

- For Python packages, the license files in their distribution info (dist-info) are collected.
- For components whose distribution info has no license text (the WebView2 SDK, proxy_tools, the MinGW-w64 runtime and the GCC exception), the original texts stored in `licenses/` are used (the sources are in `licenses/README.md`).
- The texts for the Rust standard library are taken from the Rust distribution used for the build, and the texts for the Nuitka runtime and the Zstandard bundled with Nuitka are taken from the Nuitka distribution in the build environment.
- Anything not found is written as "要確認" (needs checking) and is never silently omitted. After a build, check that `THIRD-PARTY-NOTICES.txt` has no "要確認" (the build output shows "要確認 N か所").
- The MinGW64 version depends on what Nuitka downloads (checked with GCC 15.2.0 and MinGW-w64 13.0.0). If the version changes, fetch the MinGW-w64 texts in `licenses/` again for the same version and update the version notation in `collect-third-party-notices.py`.

## Publishability check

`tools/check-publishable.py` checks that the kit folder (and any build record passed to it) contains no absolute paths on the PC, e-mail addresses, private repository names, secret values and so on (read-only).
Product-specific and person-specific words are added by passing a list file (one regular expression per line) to `--deny-list`.

```powershell
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py --deny-list <list file>
uv run --no-project --python 3.12 python -X utf8 tools\check-publishable.py <output>\release\BUILD-INPUTS.json --deny-list <list file>
```

If nothing is found, the exit code is 0.

## Folder contents

| Item | Description |
| --- | --- |
| `build-suite.bat` | Double-click entry point (runs `build-suite.py` with `uv run`) |
| `build-suite.py` | The build itself |
| `tools/prepare-tk-runtime.py` | Copies Tcl/Tk of the build Python (the GUI parts of the Organizer and Navigator Bridge) |
| `tools/collect-third-party-notices.py` | Creates `THIRD-PARTY-NOTICES.txt` |
| `tools/check-publishable.py` | The publishability check |
| `licenses/` | License texts of components whose distribution info has none (unchanged originals) and their sources |
| `assets/` | Icons of the three EXEs |
| `README.md`, `README_EN.md` | This description (Japanese and English) |

## License

- This kit (scripts, tools and icons) is covered by the [`LICENSE`](https://github.com/yomogigari/fh6-livery-organizer/blob/main/LICENSE) of the `fh6-livery-organizer` repository (MIT License, Copyright (c) 2026 yomogigari). The copyright notice in the version information of the built EXEs (`COPYRIGHT` in `build-suite.py`) is the same.
- The files in `licenses/` are license texts of third-party components included in the release. They are not covered by the license of this kit and are subject to their own terms (the sources are in `licenses/README.md`).
