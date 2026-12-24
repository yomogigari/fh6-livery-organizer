#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
import shutil
import sys
from pathlib import Path


def _as_items(interp, value):
    if isinstance(value, tuple):
        return list(value)
    if not value:
        return []
    return list(interp.splitlist(value))


def _tcl_exists(interp, path: str) -> bool:
    try:
        return bool(int(interp.call("file", "exists", path)))
    except Exception:
        return False


def _copy_from_tcl(interp, source: str, dest: Path) -> None:
    is_dir = bool(int(interp.call("file", "isdirectory", source)))
    if not is_dir:
        dest.parent.mkdir(parents=True, exist_ok=True)
        interp.call("file", "copy", "-force", "--", source, str(dest))
        return
    dest.mkdir(parents=True, exist_ok=True)
    children = _as_items(interp, interp.call("glob", "-nocomplain", "-directory", source, "*"))
    for child in children:
        child_text = str(child)
        _copy_from_tcl(interp, child_text, dest / str(interp.call("file", "tail", child_text)))


def _copy_tree(interp, source: str, dest: Path) -> str:
    disk = Path(source)
    if disk.is_dir():
        shutil.copytree(disk, dest, dirs_exist_ok=True)
        return "filesystem"
    if _tcl_exists(interp, source):
        _copy_from_tcl(interp, source, dest)
        return "tcl-vfs"
    raise RuntimeError("Tcl/Tk source is unavailable: " + source)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-root", required=True)
    ap.add_argument("--json", required=True)
    args = ap.parse_args()
    out = Path(args.output_root).resolve()
    if out.exists():
        shutil.rmtree(out)
    runtime = out / "runtime-copy"
    runtime.mkdir(parents=True, exist_ok=True)

    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        interp = root.tk
        tcl_source = str(interp.eval("info library"))
        tk_source = str(interp.eval("set tk_library"))
        if not tcl_source or not tk_source:
            raise RuntimeError("Unable to resolve Tcl/Tk library paths")

        tcl_dest = runtime / "tcl8.6"
        tk_dest = runtime / "tk8.6"
        tcl_mode = _copy_tree(interp, tcl_source, tcl_dest)
        tk_mode = _copy_tree(interp, tk_source, tk_dest)

        parent = str(interp.call("file", "dirname", tcl_source))
        tcl8_source = str(interp.call("file", "join", parent, "tcl8"))
        tcl8_dest = runtime / "tcl8"
        if _tcl_exists(interp, tcl8_source) or Path(tcl8_source).is_dir():
            tcl8_mode = _copy_tree(interp, tcl8_source, tcl8_dest)
        else:
            # Python の配布物によっては、補助のファイルを 1 つ上の階層に置いている。
            grand = str(interp.call("file", "dirname", parent))
            alt = str(interp.call("file", "join", grand, "tcl8"))
            if _tcl_exists(interp, alt) or Path(alt).is_dir():
                tcl8_source = alt
                tcl8_mode = _copy_tree(interp, tcl8_source, tcl8_dest)
            else:
                raise RuntimeError("Required sibling tcl8 directory was not found")

        checks = [
            tcl_dest / "init.tcl",
            tk_dest / "dialog.tcl",
            tcl8_dest,
        ]
        missing = [str(p) for p in checks if not p.exists()]
        if missing:
            raise RuntimeError("Tcl/Tk runtime validation failed: " + ", ".join(missing))

        result = {
            "python": sys.executable,
            "tk_version": str(tk.TkVersion),
            "tcl_version": str(tk.TclVersion),
            "tcl_source": tcl_source,
            "tk_source": tk_source,
            "tcl8_source": tcl8_source,
            "tcl_dir": str(tcl_dest),
            "tk_dir": str(tk_dest),
            "tcl8_dir": str(tcl8_dest),
            "mode": {"tcl": tcl_mode, "tk": tk_mode, "tcl8": tcl8_mode},
        }
        Path(args.json).write_text(json.dumps(result, ensure_ascii=True, indent=2), encoding="ascii")
        print(json.dumps(result, ensure_ascii=True))
    finally:
        root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
