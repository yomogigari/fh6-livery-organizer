"""EXE に同梱する第三者の部品の一覧とライセンスの文書を集め、THIRD-PARTY-NOTICES.txt を書く。

作成用の Python の環境で実行する（その環境に入っている部品の、配布物に含まれるライセンスのファイルを読む）。
使い方：python collect-third-party-notices.py --output <ファイル> --tcl-dir <Tcl のフォルダー> --viewer-dist <Viewer の EXE のフォルダー> <部品名…>

- Python の実行環境：Python のインストール先の LICENSE.txt
- Tcl/Tk（Organizer・Navigator Bridge の画面）：Tcl・Tk のフォルダーの license.terms。
  無いものは、Python の LICENSE.txt に同じ本文が収められていることを確かめて、Python の項を指し示す。
- 部品（Pillow・numpy・pywebview など）：各部品の配布情報（dist-info）に含まれるライセンスのファイル。
  配布情報に無いものは、キットの licenses/<部品名>-<版>-LICENSE.txt（元の本文をそのまま写したもの）を使う。
- Microsoft WebView2 の部品（pywebview に同梱）：同梱の DLL の版を読み、キットの
  licenses/Microsoft.Web.WebView2-<版>-LICENSE.txt・-NOTICE.txt を収める（版が合わなければ「要確認」）。
- Rust の標準の部品（Viewer の自前の部品 lo4fh6_native.dll に入る core・compiler_builtins。2026-11-20）：作るのに使った
  Rust の配布物の share/doc/rust/licenses の MIT・Apache-2.0・LLVM-exception の本文（--rust-version・--rust-licenses）。
- MinGW-w64・GCC の実行時の部品（3 つの EXE と lo4fh6_native.dll に静的に結び付く。2026-11-20）：キットの licenses の
  mingw-w64 の本文（実行時の部品・winpthreads）と GCC Runtime Library Exception 3.1。
- Nuitka の実行時の部品（3 つの EXE）と、Nuitka が内蔵する Zstandard（1 ファイル形式の展開）：作成用の環境の Nuitka の
  配布物の LICENSE-RUNTIME.txt・NOTICE.txt と nuitka/build/inline_copy/zstd/LICENSE.txt。
- Three.js（同梱しない・初回起動時に取得）：取得元とライセンスの名前を書く。
見つからないものは「要確認」と書き、黙って省かない。
"""
from __future__ import annotations

import argparse
import ctypes
from importlib import metadata
from pathlib import Path
import sys

SEPARATOR = "\n" + "=" * 78 + "\n"
KIT_LICENSES = Path(__file__).resolve().parents[1] / "licenses"
# Python の LICENSE.txt に収められた Tcl・Tk のライセンスの本文の書き出し（Tk の本文だけに Apple Inc. が入る）。
TCL_TERMS_IN_PYTHON = "California, Sun Microsystems, Inc., Scriptics Corporation, ActiveState\nCorporation and other parties."
TK_TERMS_IN_PYTHON = "Corporation, Apple Inc. and other parties."
# 配布情報の License の欄と、本文の種類が食い違う部品の注記。
LICENSE_NOTES = {
    "proxy_tools": "配布情報（PyPI）の License の欄は MIT ですが、配布物にはライセンスのファイルがありません。"
                   "作者の置き場（https://github.com/jtushman/proxy_tools）の LICENSE.txt は BSD 形式のため、その本文をそのまま収めます。",
}


def file_version(path: Path) -> str:
    """Windows の DLL の版（FileVersion の 4 つの数）を読む。読めなければ空の文字列。"""
    try:
        version = ctypes.windll.version
        size = version.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return ""
        buffer = ctypes.create_string_buffer(size)
        if not version.GetFileVersionInfoW(str(path), 0, size, buffer):
            return ""
        pointer, length = ctypes.c_void_p(), ctypes.c_uint()
        if not version.VerQueryValueW(buffer, "\\", ctypes.byref(pointer), ctypes.byref(length)):
            return ""
        fixed = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint32 * 13)).contents
        ms, ls = fixed[2], fixed[3]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except (AttributeError, OSError):
        return ""


def license_files(dist: metadata.Distribution) -> list[tuple[str, str]]:
    found = []
    for item in dist.files or []:
        name = str(item).replace("\\", "/")
        base = name.rsplit("/", 1)[-1].upper()
        if any(key in base for key in ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")) and (
                ".dist-info/" in name or "/licenses/" in name.lower()):
            try:
                found.append((name, Path(dist.locate_file(item)).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                pass
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tcl-dir", required=True, type=Path)
    parser.add_argument("--viewer-dist", required=True, type=Path)
    parser.add_argument("--rust-version", default="", help="自前の部品を作った rustc の版（rustc --version）")
    parser.add_argument("--rust-licenses", type=Path, help="その Rust の share/doc/rust/licenses")
    parser.add_argument("distributions", nargs="+")
    args = parser.parse_args()

    sections = [
        "Livery Organizer for FH6 / Navigator Bridge for FH6 / Livery Viewer for FH6\n"
        "THIRD-PARTY NOTICES（同梱する第三者の部品とライセンス）\n\n"
        "この配布物の EXE には、次の第三者の部品が含まれます。各部品のライセンスの文書を以下に収めます。\n"
        "This distribution includes the following third-party components. Their license texts follow.\n",
    ]
    summary = []

    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    python_text = python_license.read_text(encoding="utf-8", errors="replace") if python_license.is_file() else ""
    summary.append(f"- Python {sys.version.split()[0]}（実行環境・3 つの EXE）: PSF License")
    sections.append(f"Python {sys.version.split()[0]}\n\n" + (
        python_text or "要確認：LICENSE.txt が見つかりません（" + str(python_license) + "）"))

    summary.append("- Tcl/Tk（Organizer・Navigator Bridge の画面）: Tcl/Tk License")
    python_text_flat = python_text.replace("\r\n", "\n")
    tcl_parts = []
    for label, folder_name, marker in (("Tcl", "tcl8.6", TCL_TERMS_IN_PYTHON), ("Tk", "tk8.6", TK_TERMS_IN_PYTHON)):
        candidates = [args.tcl_dir.parent / folder_name / "license.terms",
                      Path(sys.base_prefix) / "tcl" / folder_name / "license.terms"]
        if folder_name == "tcl8.6":
            candidates.insert(0, args.tcl_dir / "license.terms")
        found = next((path for path in candidates if path.is_file()), None)
        if found is not None:
            tcl_parts.append(f"[{label}: {folder_name}/license.terms]\n"
                             + found.read_text(encoding="utf-8", errors="replace"))
        elif marker in python_text_flat:
            tcl_parts.append(f"[{label}] {label} のライセンスの本文は、上の Python の項（LICENSE.txt）に収められています"
                             f"（「This software is copyrighted by the Regents of the University of California, ...」で始まる本文）。")
        else:
            tcl_parts.append(f"[{label}] 要確認：license.terms が見つかりません（"
                             + ", ".join(str(path) for path in candidates) + "）")
    sections.append("Tcl/Tk\n\n" + "\n\n".join(tcl_parts))

    for name in args.distributions:
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            summary.append(f"- {name}: 要確認（作成用の環境に見つかりません）")
            continue
        license_name = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
        license_name = license_name.splitlines()[0][:80] if license_name else "（配布情報に記載なし。下の文書を参照）"
        summary.append(f"- {dist.metadata['Name']} {dist.version}（Viewer）: {license_name}")
        texts = license_files(dist)
        kit_text = KIT_LICENSES / f"{dist.metadata['Name']}-{dist.version}-LICENSE.txt"
        if not texts and kit_text.is_file():
            texts = [(f"licenses/{kit_text.name}（キットに収めた元の本文）",
                      kit_text.read_text(encoding="utf-8", errors="replace"))]
        note = LICENSE_NOTES.get(dist.metadata["Name"], "")
        body = "\n\n".join(f"[{path}]\n{text}" for path, text in texts) if texts else \
            "要確認：配布情報にライセンスのファイルが見つかりません。"
        sections.append(f"{dist.metadata['Name']} {dist.version}\n\n" + (note + "\n\n" if note else "") + body)

    webview_lib = args.viewer_dist / "webview" / "lib"
    webview2 = sorted(webview_lib.rglob("*WebView2*.dll"))
    versions = sorted({file_version(path) for path in webview2})
    names = sorted({path.name for path in webview2})
    summary.append("- Microsoft Edge WebView2 SDK " + (versions[0] if len(versions) == 1 else "")
                   + "（pywebview に同梱、Viewer）: Microsoft の BSD 形式のライセンス")
    head = ("Microsoft Edge WebView2 SDK\n\n"
            "含まれるファイル: " + (", ".join(names) or "要確認：見つかりません") + "\n"
            "版: " + (", ".join(v or "読めない" for v in versions) or "要確認") + "\n"
            "取得元: pywebview に同梱（NuGet パッケージ Microsoft.Web.WebView2）。\n"
            "WebView2 の実行環境（Evergreen Runtime）は Windows に入っているものを使い、同梱しない。\n")
    if len(versions) == 1 and versions[0]:
        texts = []
        for kind in ("LICENSE", "NOTICE"):
            path = KIT_LICENSES / f"Microsoft.Web.WebView2-{versions[0]}-{kind}.txt"
            texts.append(f"[NuGet Microsoft.Web.WebView2 {versions[0]} の {kind}.txt]\n"
                         + path.read_text(encoding="utf-8", errors="replace") if path.is_file()
                         else f"要確認：{path.name} がキットの licenses にありません（同じ版の NuGet の配布物から取り出す）。")
        sections.append(head + "\n" + "\n\n".join(texts))
    else:
        sections.append(head + "\n要確認：同梱の DLL の版を 1 つに決められません（" + ", ".join(versions) + "）。")

    if args.rust_version:
        summary.append(f"- Rust の標準の部品（{args.rust_version}、Viewer の自前の部品 lo4fh6_native.dll）: "
                       "MIT OR Apache-2.0（compiler_builtins の一部は Apache-2.0 WITH LLVM-exception）")
        parts = []
        for name in ("MIT.txt", "Apache-2.0.txt", "LLVM-exception.txt"):
            path = args.rust_licenses / name if args.rust_licenses else None
            parts.append(f"[Rust の配布物の share/doc/rust/licenses/{name}]\n"
                         + path.read_text(encoding="utf-8", errors="replace") if path is not None and path.is_file()
                         else f"要確認：{name} が Rust の配布物にありません（{args.rust_licenses}）。")
        sections.append(
            f"Rust の標準の部品（{args.rust_version}）\n\n"
            "Viewer の自前の部品（Livery-Viewer-for-FH6\\tools\\livery\\native\\lo4fh6_native.dll。ソースは公開の "
            "fh6-livery-organizer の src/viewer/tools/livery/native/lo4fh6_native）は、Rust の core と compiler_builtins を"
            "含みます（外の crate は使いません）。\n\n" + "\n\n".join(parts))

    # ACL・rtm（2026-12-08）。Viewer の自前の部品 lo4fh6_native.dll の中の、ゲームの動きの記録（ACL の形式）の展開は、
    # ACL 2.1.0 と、ACL が使う rtm 2.2.0 の展開の手順を Rust で書き直したもの（ソースは写していないが、手順に倣ったので表示を収める）
    if args.rust_version:
        summary.append("- Animation Compression Library 2.1.0・Realtime Math 2.2.0（Viewer の lo4fh6_native.dll の中の、"
                       "動きの記録の展開の手順）: MIT")
        acl_parts = []
        for name, label in (("acl-2.1.0-LICENSE.txt", "Animation Compression Library 2.1.0"),
                            ("rtm-2.2.0-LICENSE.txt", "Realtime Math 2.2.0")):
            path = KIT_LICENSES / name
            acl_parts.append(f"[licenses/{name}（{label}。キットに収めた元の本文）]\n"
                             + path.read_text(encoding="utf-8", errors="replace") if path.is_file()
                             else f"要確認：{name} がキットの licenses にありません。")
        sections.append(
            "Animation Compression Library・Realtime Math\n\n"
            "Viewer の自前の部品 lo4fh6_native.dll は、ドア・ボンネットなどの開け閉めの動き（ゲームの記録は ACL の形式）を展開するため、"
            "Animation Compression Library 2.1.0（https://github.com/nfrechette/acl）と Realtime Math 2.2.0"
            "（https://github.com/nfrechette/rtm）の展開の手順を Rust で書き直して含みます。\n\n" + "\n\n".join(acl_parts))

    # MinGW-w64・GCC の実行時の部品（2026-11-20）。本文の冒頭のとおり、一部の部品は配布物の文書に表示を収めることが条件。
    summary.append("- MinGW-w64 の実行時の部品・winpthreads（3 つの EXE と Viewer の lo4fh6_native.dll）: "
                   "MinGW-w64 runtime の各ライセンス（下の本文）")
    summary.append("- GCC の実行時の部品（libgcc など、3 つの EXE と lo4fh6_native.dll）: "
                   "GPLv3 と GCC Runtime Library Exception 3.1")
    mingw_parts = []
    for name, label in (("mingw-w64-13.0.0-COPYING.MinGW-w64-runtime.txt", "MinGW-w64 runtime"),
                        ("mingw-w64-13.0.0-winpthreads-COPYING.txt", "winpthreads")):
        path = KIT_LICENSES / name
        mingw_parts.append(f"[licenses/{name}（{label}。キットに収めた元の本文）]\n"
                           + path.read_text(encoding="utf-8", errors="replace") if path.is_file()
                           else f"要確認：{name} がキットの licenses にありません。")
    sections.append(
        "MinGW-w64 の実行時の部品\n\n"
        "3 つの EXE は MinGW64（GCC 15.2.0・MinGW-w64 13.0.0。Nuitka が取得する WinLibs の配布）で作り、Viewer の自前の部品 "
        "lo4fh6_native.dll は Rust が同梱する MinGW の起動の部品と結び付きます。どちらも MinGW-w64 の実行時の部品を静的に結び付けて"
        "います。\n\n" + "\n\n".join(mingw_parts))
    gcc = KIT_LICENSES / "GCC-Runtime-Library-Exception-3.1.txt"
    sections.append(
        "GCC の実行時の部品（libgcc など）\n\n"
        "GCC の実行時の部品は GNU General Public License version 3 に、次の GCC Runtime Library Exception 3.1 を付けたものです。"
        "この例外により、これらの部品を結び付けた EXE・DLL は、どの条件でも配布できます。\n\n"
        + (f"[licenses/{gcc.name}]\n" + gcc.read_text(encoding="utf-8", errors="replace") if gcc.is_file()
           else f"要確認：{gcc.name} がキットの licenses にありません。"))

    # Nuitka の実行時の部品と、Nuitka が内蔵する Zstandard（2026-11-20）
    try:
        nuitka_dist = metadata.distribution("Nuitka")
    except metadata.PackageNotFoundError:
        nuitka_dist = None
    if nuitka_dist is None:
        summary.append("- Nuitka の実行時の部品（3 つの EXE）: 要確認（作成用の環境に見つかりません）")
    else:
        summary.append(f"- Nuitka {nuitka_dist.version} の実行時の部品（3 つの EXE）: "
                       "AGPLv3 と Nuitka Runtime Library Exception")
        texts = []
        for item in nuitka_dist.files or []:
            name = str(item).replace("\\", "/")
            if ".dist-info/" in name and name.rsplit("/", 1)[-1] in ("LICENSE-RUNTIME.txt", "NOTICE.txt"):
                texts.append((name, Path(nuitka_dist.locate_file(item)).read_text(encoding="utf-8", errors="replace")))
        sections.append(
            f"Nuitka {nuitka_dist.version}\n\n"
            "3 つの EXE は Nuitka で作り、Nuitka の実行時の部品を含みます。Nuitka の実行時の部品は AGPLv3 に Nuitka Runtime "
            "Library Exception を付けたもので、この例外により、作った EXE はどの条件でも配布できます。\n\n"
            + ("\n\n".join(f"[{path}]\n{text}" for path, text in sorted(texts))
               or "要確認：Nuitka の配布物に LICENSE-RUNTIME.txt・NOTICE.txt が見つかりません。"))
        zstd = Path(nuitka_dist.locate_file("nuitka/build/inline_copy/zstd/LICENSE.txt"))
        summary.append("- Zstandard（Nuitka が内蔵する写し。Organizer・Navigator Bridge の 1 ファイル形式の展開）: BSD License")
        sections.append(
            "Zstandard\n\n"
            "Organizer と Navigator Bridge の EXE（1 ファイル形式）は、中身の展開に Nuitka が内蔵する Zstandard の部品を含みます。\n\n"
            + ("[Nuitka の nuitka/build/inline_copy/zstd/LICENSE.txt]\n" + zstd.read_text(encoding="utf-8", errors="replace")
               if zstd.is_file() else "要確認：Nuitka の配布物に zstd の LICENSE.txt が見つかりません。"))

    summary.append("- three.js 0.185.1（Viewer、同梱しない・初回起動時に取得）: MIT License")
    sections.append(
        "three.js 0.185.1\n\n"
        "この配布物には含まれません。Viewer の初回起動時に npm の公式配布（https://registry.npmjs.org/three/-/three-0.185.1.tgz）"
        "から取得し、照合値を確かめて %LOCALAPPDATA%\\Livery Organizer for FH6\\PreviewBridge\\dependencies\\three-0.185.1 に置きます。"
        "ライセンス（MIT）の原文も同じ場所に置きます。")

    text = sections[0] + "\n" + "\n".join(summary) + "\n" + SEPARATOR + SEPARATOR.join(sections[1:]) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8", newline="\n")
    print(f"書いた: {args.output}（{len(summary)} 件、要確認 {text.count('要確認')} か所）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
