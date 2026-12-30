"""Livery Organizer for FH6・Navigator Bridge for FH6・Livery Viewer for FH6 の 3 つの EXE と、配布の ZIP を作る。

fh6-livery-organizer のソース（Git の作業ツリー）から直接作る。ソースの写しと照合値はキットの中に持たない。
正式の配布は --release で作る（コミットしていない変更が無く、origin/main に入ったコミットからだけ作る）。

使い方（Windows、uv・git・Rust 1.100.0 が必要。詳しくは README.md）：
    build-suite.bat をダブルクリックする（引数なし）。作る作業は、キットと同じドライブの短い場所
    （<ドライブ>:\\lo4fh6-build\\<日時>）で行い、出来上がった release フォルダーの中身を このフォルダー\\out\\<日時>\\release にも写す。
    uv run --no-project --python 3.12 python -X utf8 build-suite.py [--output-root <新しいフォルダー>]
        [--source-root <fh6-livery-organizer>] [--lto yes] [--resume] [--release]

--source-root を省いたときは、キットを含む Git のリポジトリ（ソースの中にキットを置いたとき）、
その隣の fh6-livery-organizer の順に探す。

作る作業の場所は短くする：Nuitka は作業の場所に「module.<部品の名前>.c」を作り、場所が Windows の上限（260 文字）を
超えると C のコンパイルが「No such file or directory」で止まる。長すぎる場所は、作り始める前に止める。

作るもの（<output-root>\\release）：
- Livery-Organizer-for-FH6-v<版>.zip（配布の ZIP。下のフォルダーと同じ中身。<版> は 3 つのツールの共通の版で、Organizer の VERSION から読む）
- Livery-Organizer-for-FH6-v<版>\\（EXE と、EXE の動作に必要なファイルだけ。ソースは入れない）
  - Livery-Organizer-for-FH6.exe（1 ファイル形式）
  - Navigator-Bridge-for-FH6.exe（1 ファイル形式）
  - Livery-Viewer-for-FH6\\Livery-Viewer-for-FH6.exe（フォルダー形式。自分自身を何度も起動し直すため、毎回の展開を避ける）。
    自前の部品 tools\\livery\\native\\lo4fh6_native.dll を含む（ソースの Rust から、このキットが作る）
  - THIRD-PARTY-NOTICES.txt（同梱する部品の一覧とライセンスの文書）
  - README.txt・README_EN.txt・CHANGELOG.md・NAVIGATOR-BRIDGE-README.txt・NAVIGATOR-BRIDGE-README_EN.txt（ソースの
    docs/releases）と LICENSE.txt（ソースの LICENSE）
- BUILD-INPUTS.json（ソースのコミット・入力と出力と ZIP の照合値。ZIP には入れない。PC の場所は書かない）
- SHA256SUMS.txt（--release のときだけ。ZIP の SHA-256。ZIP と一緒に載せる）

画面は出さない（EXE の起動の確認は --help と、Viewer の役割の振り分けだけ）。

作り直しを減らす使い回し（2026-12-05。置き場は --cache-root、既定は <ドライブ>:\\lo4fh6-build\\_cache）：
- EXE：EXE ごとに、Nuitka へ渡す材料（作る作業の場所へ写したファイルの中身・Nuitka の引数・作成の環境に入った
  すべての部品と版（uv pip freeze）・Python の版・Tcl/Tk・キットの assets・このキットの作成の手順）の照合値を鍵にし、同じ鍵の EXE（Viewer はフォルダー）が
  あれば作らずに使う。Viewer の版の情報（lo4fh6-build-identity.json。ソースのコミットを含む）は鍵から外し、
  作った後の配布のフォルダーへ書く（Nuitka の --include-data-dir と同じ場所。中身は同じ）。--no-exe-cache で使わない。
  置くときに中のファイルの照合値を記録し、使う前に確かめる（違えば作り直す）。
- 自前の部品（Rust）：作る場所を置き場に残し、cargo の差分の作成を使う。ソースの中身が前と違えば作る場所を空にする
  （cargo の更新日時の判断に頼らない）。DLL の照合値は毎回確かめる。
- Tcl/Tk：Python の版ごとに置き場に残す。
- C のファイル（2026-12-09）：Nuitka が作る C のファイルを、ccache で 1 ファイルずつ使い回す。置き場は
  <cache-root>\\ccache。ccache の本体は、Nuitka が取ってくる WinLibs の GCC に入っている物（版と照合値を下で決めて
  確かめる）。作る作業の場所は毎回違うので、CCACHE_BASEDIR を作る作業と出力のフォルダーにし、その中の場所を
  相対にして照合する（付けないと、場所が違うだけで全部が外れる）。ソースの 1 ファイルを変えたときは、その部品の
  C のファイルだけをコンパイルし直す。Python の段（Nuitka の最適化と C の生成）と、リンク（--lto yes では LTO の
  コンパイルを含む）は毎回行う。
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

KIT = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9), name="JST")
NUITKA = "4.1.3"
# 作成に使う部品の版（Viewer の EXE に入る。動作を確かめた組み合わせ）
BUILD_REQUIREMENTS = (
    f"Nuitka=={NUITKA}", "ordered-set==4.1.0", "zstandard==0.23.0",
    "Pillow==12.3.0", "numpy==2.5.5", "psutil==7.2.2", "pywebview==6.2.1",
)
# Viewer の EXE に入る第三者の部品（ライセンスの文書を集める対象）
VIEWER_DISTRIBUTIONS = (
    "pillow", "numpy", "psutil", "pywebview", "pythonnet", "clr_loader", "cffi", "pycparser",
    "bottle", "proxy_tools", "typing_extensions",
)
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")
DEFAULT_OUTPUT = KIT / "out"
# 既定の作る作業の場所（キットと同じドライブの短い場所）と、Nuitka が作るファイルの場所の長さの上限
# （キットのフォルダーの中で作ると、Viewer の C のファイルの場所が 260 文字を超えて、コンパイルが止まることがある）。
DEFAULT_WORK_ROOT = Path(KIT.anchor) / "lo4fh6-build"
MAX_BUILD_PATH = 250
# 配布の名前（ZIP と、中のフォルダー）。Organizer の版から決める。
RELEASE_NAME_FORMAT = "Livery-Organizer-for-FH6-v{version}"
# Viewer の配布物から外すファイル：pywebview の Android 用の部品（Windows では使わない）。
VIEWER_RELEASE_EXCLUDE = ("pywebview-android.jar",)
# 配布の ZIP に入れる、使う人向けの文書（ソースの docs/releases。中身はソースで直す）と、
# ライセンス（ソースの LICENSE を LICENSE.txt として入れる）。
RELEASE_DOCS = ("README.txt", "README_EN.txt", "CHANGELOG.md", "NAVIGATOR-BRIDGE-README.txt", "NAVIGATOR-BRIDGE-README_EN.txt")
# 自前の部品（Rust）。ソースは fh6-livery-organizer の src/viewer の中に置き、作る手順はこのキットに置く。
# 作った DLL は、ソースの native_kernels.py に書いた DLL_SHA256 と同じバイト列でなければ止める（Viewer は違う DLL を
# 読み込まない）。同じバイト列になるよう、DLL_SHA256 を決めたときと同じ版・形・設定（場所・時刻・基準の番地の揺れを
# 入れない）で作る。
NATIVE_CRATE = ("src", "viewer", "tools", "livery", "native", "lo4fh6_native")
NATIVE_LOADER = ("src", "viewer", "tools", "livery", "native_kernels.py")
NATIVE_DLL = "lo4fh6_native.dll"
NATIVE_IN_VIEWER = "tools/livery/native/" + NATIVE_DLL
RUST_VERSION = "1.100.0"
RUST_TARGET = "x86_64-pc-windows-gnu"
NATIVE_IMAGE_BASE = "0x6b4f0000"
# EXE の版の情報に書く著作権の表示（ソースの LICENSE の著作権者）
COPYRIGHT = "Copyright (c) 2026 yomogigari"
# --source-root を省いたときに、キットを含むリポジトリの隣で探すソースのフォルダーの名前
SOURCE_FOLDER_NAME = "fh6-livery-organizer"
# 使い回しの置き場（既定）と、EXE ごとに残す数
DEFAULT_CACHE_ROOT = DEFAULT_WORK_ROOT / "_cache"
EXE_CACHE_KEEP = 3
VIEWER_IDENTITY = ("tools", "livery-inspector", "lo4fh6-build-identity.json")
# EXE の鍵に入れる版（使い回しの作りを変えたら上げる）
EXE_CACHE_FORMAT = "lo4fh6.exe-cache.v2"
# C のファイルの使い回し（ccache）。本体は Nuitka 4.1.3 が取ってくる WinLibs の GCC 15.2.0 に入っている物を使い、
# 照合値を確かめる（Nuitka の版を上げて GCC の配布が変わったら、ここも合わせる）。置き場の大きさの上限は、
# 3 つの EXE の一式（約 500 ファイル）を LTO のあり・なしで何組も残せる大きさにする。
CCACHE_VERSION = "4.12.3"
CCACHE_SHA256 = "000049ecdb8b9cc356908c26678f24e9945665447a8c0c03e628624d31c22ba4"
NUITKA_GCC_BIN = ("gcc", "x86_64", "15.2.0posix-13.0.0-msvcrt-r6", "mingw64", "bin")
CCACHE_MAX_SIZE = "4G"


def log(message: str) -> None:
    print(f"\n=== {message} ===", flush=True)


def run(command: list, **kwargs) -> None:
    print("$ " + " ".join(map(str, command)), flush=True)
    result = subprocess.run(list(map(str, command)), **kwargs)
    if result.returncode:
        raise SystemExit(f"失敗（終了コード {result.returncode}）: {' '.join(map(str, command[:4]))}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def git(source: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(source), *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def version_quad(text: str) -> str:
    """'0.4.62-r05' → '0.4.62.5'、'v0.0.28' → '0.0.28.0'。"""
    numbers = [int(n) for n in re.findall(r"\d+", text)][:4]
    return ".".join(str(n) for n in (numbers + [0, 0, 0, 0])[:4])


def read_constant(path: Path, name: str) -> str:
    match = re.search(rf'^{name}\s*=\s*"([^"]+)"', path.read_text(encoding="utf-8"), re.MULTILINE)
    if not match:
        raise SystemExit(f"{path.name} に {name} がありません")
    return match.group(1)


def is_source_root(path: Path) -> bool:
    return (path / "src" / "organizer" / "livery-organizer-for-fh6.py").is_file()


def default_source_root() -> Path:
    """--source-root を省いたときのソース。キットを含む Git のリポジトリ（ソースの中にキットを置いたとき）、
    その隣の fh6-livery-organizer（キットを別のリポジトリに置いたとき）の順に探す。"""
    top = subprocess.run(["git", "-C", str(KIT), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         encoding="utf-8")
    repo = Path(top.stdout.strip()) if top.returncode == 0 and top.stdout.strip() else KIT
    for candidate in (repo, repo.parent / SOURCE_FOLDER_NAME):
        if is_source_root(candidate):
            return candidate
    raise SystemExit(f"ソースが見つかりません。--source-root に {SOURCE_FOLDER_NAME} の作業ツリーを指定してください"
                     f"（探した所：キットを含むリポジトリ、その隣の {SOURCE_FOLDER_NAME}）")


def origin_url(source: Path) -> str | None:
    """ソースの origin の URL（作成の記録用。URL に認証の情報が入っていれば外す）。"""
    result = subprocess.run(["git", "-C", str(source), "remote", "get-url", "origin"], capture_output=True, text=True,
                            encoding="utf-8")
    url = result.stdout.strip() if result.returncode == 0 else ""
    return re.sub(r"^(\w+://)[^/@]+@", r"\1", url) or None


def nuitka(python: Path, args: list, *, cwd: Path, env: dict | None = None) -> None:
    run([python, "-m", "nuitka", *args], cwd=str(cwd), env=env)


def nuitka_ccache_binary() -> Path:
    """Nuitka が取ってくる WinLibs の GCC に入っている ccache の場所（Nuitka の置き場の決め方に合わせる）。"""
    downloads = os.environ.get("NUITKA_CACHE_DIR_DOWNLOADS")
    if not downloads:
        root = os.environ.get("NUITKA_CACHE_DIR") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Nuitka",
                                                                   "Nuitka", "Cache")
        downloads = os.path.join(root, "downloads")
    return Path(downloads).joinpath(*NUITKA_GCC_BIN, "ccache.exe")


def check_ccache(binary: Path) -> None:
    actual = sha256(binary)
    if actual != CCACHE_SHA256:
        raise SystemExit(f"ccache の SHA-256（{actual}）が、決めた ccache {CCACHE_VERSION} の物（{CCACHE_SHA256}）と"
                         f"違います: {binary}（Nuitka の版を上げたときは、CCACHE_VERSION・CCACHE_SHA256・NUITKA_GCC_BIN を"
                         "合わせてください）")


def ccache_env(ctx: dict) -> dict:
    """Nuitka へ渡す環境。ccache の置き場・照合の基準の場所・本体（照合値を確かめた物）を決める。"""
    env = {**os.environ, "CCACHE_DIR": str(ctx["ccache_dir"]), "CCACHE_BASEDIR": str(ctx["out"]),
           "CCACHE_NOHASHDIR": "1", "CCACHE_MAXSIZE": CCACHE_MAX_SIZE}
    env.pop("CCACHE_DISABLE", None)
    binary = nuitka_ccache_binary()
    if binary.is_file():
        check_ccache(binary)
        env["NUITKA_CCACHE_BINARY"] = str(binary)
    else:
        print("ccache は、初めの作成で Nuitka が GCC と一緒に取ってくる（作った後に照合値を確かめる）")
    return env


def ccache_counts(env: dict) -> dict:
    """ccache の当たり・外れの数（置き場はキット専用なので、EXE ごとに数え直す）。"""
    result = subprocess.run([env["NUITKA_CCACHE_BINARY"], "--print-stats"], capture_output=True, text=True,
                            encoding="utf-8", env=env)
    stats = dict(line.split("\t", 1) for line in result.stdout.splitlines() if "\t" in line)
    count = lambda *names: sum(int(stats.get(name, "0")) for name in names)
    return {"hit": count("direct_cache_hit", "preprocessed_cache_hit"), "miss": count("cache_miss")}


def nuitka_with_ccache(ctx: dict, name: str, args: list, work: Path) -> None:
    """Nuitka で作る（C のファイルは ccache で使い回す）。当たり・外れの数を作成の記録へ残す。"""
    env = ccache_env(ctx)
    # 数を数え直せるのは、作る前に本体があったときだけ（初めの作成では、Nuitka が作る途中で取ってくる）
    counted = "NUITKA_CCACHE_BINARY" in env
    if counted:
        subprocess.run([env["NUITKA_CCACHE_BINARY"], "--zero-stats"], env=env, stdout=subprocess.DEVNULL, check=True)
    nuitka(ctx["python"], args, cwd=work, env=env)
    binary = nuitka_ccache_binary()
    if not binary.is_file():
        raise SystemExit(f"Nuitka の GCC に ccache がありません: {binary}（Nuitka の版を上げたときは、NUITKA_GCC_BIN を"
                         "合わせてください）")
    check_ccache(binary)
    if counted:
        counts = ccache_counts(env)
        ctx["exe_cache"][name]["ccache"] = counts
        print(f"ccache: 当たり {counts['hit']}・外れ {counts['miss']}")


def find_rust() -> tuple[Path, Path, Path, Path]:
    """cargo・rustc と、Rust の置き場（CARGO_HOME・RUSTUP_HOME）。cargo は環境変数 LO4FH6_CARGO、PATH、
    %USERPROFILE%\\.cargo\\bin の順に探す。"""
    home = Path(os.environ.get("USERPROFILE", ""))
    cargo_home = Path(os.environ.get("CARGO_HOME") or home / ".cargo")
    rustup_home = Path(os.environ.get("RUSTUP_HOME") or home / ".rustup")
    candidates = [Path(os.environ["LO4FH6_CARGO"])] if os.environ.get("LO4FH6_CARGO") else []
    if shutil.which("cargo"):
        candidates.append(Path(shutil.which("cargo")))
    candidates.append(cargo_home / "bin" / "cargo.exe")
    for cargo in candidates:
        if cargo.is_file():
            rustc = cargo.with_name("rustc.exe")
            return cargo, rustc if rustc.is_file() else Path(shutil.which("rustc") or "rustc"), cargo_home, rustup_home
    raise SystemExit(f"Rust（cargo）が見つかりません。Rust {RUST_VERSION}（{RUST_TARGET}）を入れるか、"
                     "環境変数 LO4FH6_CARGO で cargo.exe の場所を指定してください")


def build_native(source: Path, build_work: Path) -> tuple[Path, str, Path]:
    # build_work は作る場所の親（使い回しの置き場の native、または作る作業の場所）
    """自前の部品の DLL を、公開のソースの Rust から作り、ソースに書いた DLL_SHA256 と同じかを確かめる。
    戻り値は（作った DLL、rustc の版、Rust の sysroot）。"""
    crate = source.joinpath(*NATIVE_CRATE)
    if not (crate / "Cargo.toml").is_file():
        raise SystemExit(f"自前の部品の Rust のソースがありません: {crate}")
    expected = read_constant(source.joinpath(*NATIVE_LOADER), "DLL_SHA256")
    cargo, rustc, cargo_home, rustup_home = find_rust()
    version = subprocess.run([str(rustc), "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if not version.startswith(f"rustc {RUST_VERSION} "):
        raise SystemExit(f"Rust の版が違います（{version}）。ソースに書いた DLL と同じバイト列にするため、"
                         f"Rust {RUST_VERSION} で作ります")
    sysroot = Path(subprocess.run([str(rustc), "--print", "sysroot"], capture_output=True, text=True,
                                  check=True).stdout.strip())
    work = build_work / "native"
    # ソースの写しは毎回入れ替える（copy2 で更新日時を写すので、変わっていないファイルは cargo が作り直さない）。
    # target は残し、cargo の差分の作成を使う。
    if (work / "lo4fh6_native").exists():
        shutil.rmtree(work / "lo4fh6_native")
    shutil.copytree(crate, work / "lo4fh6_native", ignore=shutil.ignore_patterns("target"))
    # cargo はファイルの更新日時で作り直すかを決める。日時に頼らないよう、ソースの中身が前と違えば target を空にする
    crate_digest = hashlib.sha256()
    tree_digest(work / "lo4fh6_native", work / "lo4fh6_native", crate_digest)
    stamp = work / "source.sha256"
    if not stamp.is_file() or stamp.read_text(encoding="ascii").strip() != crate_digest.hexdigest():
        if (work / "target").exists():
            shutil.rmtree(work / "target")
            print("自前の部品のソースが前と違うので、作る場所を空にした")
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(crate_digest.hexdigest() + "\n", encoding="ascii")
    target_dir = work / "target"
    flags = [
        f"--remap-path-prefix={work / 'lo4fh6_native'}=lo4fh6_native",
        f"--remap-path-prefix={target_dir}=target",
        f"--remap-path-prefix={cargo_home}=cargo",
        f"--remap-path-prefix={rustup_home}=rustup",
        "-C", "link-arg=-Wl,--no-insert-timestamp",
        "-C", "link-arg=-Wl,--disable-auto-image-base",
        "-C", f"link-arg=-Wl,--image-base={NATIVE_IMAGE_BASE}",
    ]
    # 場所に空白があっても崩れないよう、区切りを 0x1f にした CARGO_ENCODED_RUSTFLAGS で渡す（rustc へ渡る値は同じ）
    env = {**os.environ, "CARGO_ENCODED_RUSTFLAGS": "\x1f".join(flags), "SOURCE_DATE_EPOCH": "0",
           "CARGO_INCREMENTAL": "0"}
    env.pop("RUSTFLAGS", None)
    run([cargo, "build", "--release", "--locked", "--target", RUST_TARGET,
         "--manifest-path", work / "lo4fh6_native" / "Cargo.toml", "--target-dir", target_dir], env=env)
    dll = target_dir / RUST_TARGET / "release" / NATIVE_DLL
    actual = sha256(dll)
    if actual != expected:
        raise SystemExit(f"作った {NATIVE_DLL} の SHA-256（{actual}）が、ソースの native_kernels.py の DLL_SHA256"
                         f"（{expected}）と違います。Rust の版・ソースの取り違えを確かめてください")
    print(f"{NATIVE_DLL}: {dll.stat().st_size} バイト・SHA-256 {actual}（ソースの DLL_SHA256 と同じ）・{version}")
    return dll, version, sysroot


def write_release_zip(folder: Path, zip_path: Path) -> None:
    """配布のフォルダーを、フォルダーの名前を先頭にした ZIP にする（名前の順に並べる）。"""
    import zipfile
    if zip_path.exists():
        zip_path.unlink()
    files = sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: p.relative_to(folder).as_posix())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, f"{folder.name}/{path.relative_to(folder).as_posix()}")
    with zipfile.ZipFile(zip_path) as archive:
        broken = archive.testzip()
        if broken is not None or len(archive.namelist()) != len(files):
            raise SystemExit(f"ZIP の確かめに失敗しました: {zip_path}（{broken}）")


def build_organizer(ctx: dict) -> Path:
    work, out = ctx["work"] / "organizer", ctx["work"] / "organizer" / "out"
    shutil.copytree(ctx["organizer_dir"], work, ignore=IGNORE)
    # ハイフンを含む部品は、名前を付け替えて含め、入口で元の名前でも読めるように登録する
    (work / "livery-organizer-for-fh6.py").rename(work / "livery_organizer_for_fh6.py")
    (work / "vehicle-metadata-update.py").rename(work / "vehicle_metadata_update.py")
    (work / "livery-authorship-audit.py").rename(work / "livery_authorship_audit.py")
    shutil.copytree(ctx["suite_dir"], work / "lo4fh6_desktop_suite", ignore=IGNORE)
    (work / "livery_organizer_entry.py").write_text(
        "import sys\nimport livery_authorship_audit as _laa\nimport vehicle_metadata_update as _vmu\n"
        "sys.modules['livery-authorship-audit'] = _laa\nsys.modules['vehicle-metadata-update'] = _vmu\n"
        "from livery_organizer_for_fh6 import main\nif __name__ == '__main__':\n    raise SystemExit(main())\n",
        encoding="ascii")
    quad, tk = ctx["organizer_quad"], ctx["tk"]
    return nuitka_cached(ctx, "livery-organizer", work, [
        "--mode=onefile", *ctx["common"], "--enable-plugin=tk-inter",
        f"--tcl-library-dir={tk['tcl_dir']}", f"--tk-library-dir={tk['tk_dir']}",
        "--include-module=i18n", "--include-module=vehicle_metadata_update",
        "--include-module=livery_authorship_audit", "--include-package=locales",
        "--include-module=creator_sns", "--include-module=creator_sns_app",  # 名前で読み込むので、自動では入らない
        "--include-package=lo4fh6_desktop_suite",
        f"--include-data-files={work / 'fh6-vehicle-metadata.json'}=fh6-vehicle-metadata.json",
        f"--include-data-files={work / 'fh6-vehicle-metadata-manifest.json'}=fh6-vehicle-metadata-manifest.json",
        "--windows-console-mode=disable", f"--windows-icon-from-ico={KIT / 'assets' / 'livery-organizer-for-fh6.ico'}",
        "--product-name=Livery Organizer for FH6", f"--product-version={quad}", f"--file-version={quad}",
        "--file-description=Livery Organizer for FH6", f"--output-dir={out}",
        "--output-filename=Livery-Organizer-for-FH6.exe",
        f"--report={ctx['reports'] / 'livery-organizer-compilation-report.xml'}",
        str(work / "livery_organizer_entry.py")], "Livery-Organizer-for-FH6.exe")


def build_bridge(ctx: dict) -> Path:
    work, out = ctx["work"] / "bridge", ctx["work"] / "bridge" / "out"
    work.mkdir(parents=True)
    shutil.copyfile(ctx["bridge_source"], work / "navigator_bridge_for_fh6.py")
    shutil.copytree(ctx["suite_dir"], work / "lo4fh6_desktop_suite", ignore=IGNORE)
    (work / "navigator_bridge_entry.py").write_text(
        "from navigator_bridge_for_fh6 import main\nif __name__ == '__main__':\n    raise SystemExit(main())\n",
        encoding="ascii")
    quad, tk = ctx["bridge_quad"], ctx["tk"]
    return nuitka_cached(ctx, "navigator-bridge", work, [
        "--mode=onefile", *ctx["common"], "--enable-plugin=tk-inter",
        f"--tcl-library-dir={tk['tcl_dir']}", f"--tk-library-dir={tk['tk_dir']}",
        "--include-package=lo4fh6_desktop_suite",
        "--windows-console-mode=disable", f"--windows-icon-from-ico={KIT / 'assets' / 'navigator-bridge-for-fh6.ico'}",
        "--product-name=Navigator Bridge for FH6", f"--product-version={quad}", f"--file-version={quad}",
        "--file-description=Navigator Bridge for FH6", f"--output-dir={out}",
        "--output-filename=Navigator-Bridge-for-FH6.exe",
        f"--report={ctx['reports'] / 'navigator-bridge-compilation-report.xml'}",
        str(work / "navigator_bridge_entry.py")], "Navigator-Bridge-for-FH6.exe")


def build_viewer(ctx: dict) -> Path:
    work, out = ctx["work"] / "viewer", ctx["work"] / "viewer" / "out"
    shutil.copytree(ctx["viewer_dir"], work, ignore=IGNORE)
    # 自前の部品の DLL（このキットがソースの Rust から作った物）を、読み込みの部品（native_kernels.py）が探す場所へ
    # 置いて EXE に含める（--include-data-dir は DLL を外すので、--include-data-files で名前を指定する）
    native = work / NATIVE_IN_VIEWER
    native.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ctx["native_dll"], native)
    # EXE のアイコンと、ソースに埋め込んだ窓のアイコン（viewer_app_icon.py）が同じか（片方だけ作り直した取り違えを防ぐ）
    embedded = re.search(r'APP_ICON_SHA256 = "([0-9a-f]{64})"',
                         (work / "viewer_app_icon.py").read_text(encoding="utf-8"))
    if not embedded or embedded.group(1) != sha256(KIT / "assets" / "livery-viewer-for-fh6.ico"):
        raise SystemExit("Viewer のアイコンが一致しません：assets/livery-viewer-for-fh6.ico と "
                         "src/viewer/viewer_app_icon.py の APP_ICON_SHA256 を、同じ ICO にそろえてください")
    # 版の情報（設定画面に表示する。配布物に偽の版を付けないよう、ソースのコミットから作る）
    identity = {
        "schema": "lo4fh6.viewer.private-build-identity.v1",
        "source_commit": ctx["commit"],
        "source_commit_at_jst": ctx["commit_at"].strftime("%Y-%m-%d %H:%M JST"),
        "display_label": f"Livery Organizer for FH6 {ctx['organizer_version']} 同梱｜ソース {ctx['commit'][:12]}"
                         + ("（未コミットの変更あり）" if ctx["dirty"] else ""),
    }
    # 版の情報はソースのコミットを含むので、EXE の鍵から外し、作った後の配布のフォルダーへ書く
    # （--include-data-dir で入れていたときと同じ場所・同じ中身）
    stale = work.joinpath(*VIEWER_IDENTITY)
    if stale.exists():
        stale.unlink()
    quad = ctx["organizer_quad"]
    dist = nuitka_cached(ctx, "livery-viewer", work, [
        "--mode=standalone", *ctx["common"],
        "--include-package=lo4fh6_desktop_suite", "--include-package=tools", "--include-package=fh_livery_preview_core",
        "--include-module=viewer_gui", "--include-module=organizer_preview_bridge",
        "--include-module=vehicle_preview", "--include-module=original_demo_preview_bridge",
        # バイナルグループを見る道具（--lo4fh6-run=vinyl-groups。役割の振り分けの中で読み込むので、名前を指定する）
        "--include-module=vinyl_group_viewer", "--include-package=vinyl_groups",
        # Nuitka 4.1.3 の pywebview 用の処理は pywebview 6 の webview.platforms.win32 を外し、明示すると衝突する。
        # 専用の処理を止め、部品とデータ（WebView2 の部品・JavaScript）を指定する。
        "--disable-plugin=pywebview", "--include-package=webview", "--include-package-data=webview",
        *[f"--nofollow-import-to=webview.platforms.{name}" for name in ("android", "cocoa", "gtk", "qt", "cef")],
        # Viewer は Tkinter を使わない（lo4fh6_desktop_suite.tk_theme は Organizer・Bridge 用）
        "--nofollow-import-to=tkinter",
        f"--include-data-dir={work / 'tools' / 'livery-inspector'}=tools/livery-inspector",
        # バイナルグループを見る道具のページ（模様を描く処理・共通の見た目は、上の livery-inspector の物を使う）
        f"--include-data-dir={work / 'tools' / 'vinyl-group-viewer'}=tools/vinyl-group-viewer",
        f"--include-data-files={work / 'tools' / 'livery'}/*.json=tools/livery/",
        f"--include-data-files={work / 'organizer-preview-request.schema.json'}=organizer-preview-request.schema.json",
        f"--include-data-files={native}={NATIVE_IN_VIEWER}",
        # Viewer のアイコン（ソースの src/viewer/viewer_app_icon.py に埋め込んだものと同じ ICO）
        "--windows-console-mode=disable", f"--windows-icon-from-ico={KIT / 'assets' / 'livery-viewer-for-fh6.ico'}",
        "--product-name=Livery Viewer for FH6", f"--product-version={quad}", f"--file-version={quad}",
        "--file-description=Livery Viewer for FH6", f"--output-dir={out}",
        "--output-filename=Livery-Viewer-for-FH6.exe",
        f"--report={ctx['reports'] / 'livery-viewer-compilation-report.xml'}",
        str(work / "livery_viewer_for_fh6.py")], "livery_viewer_for_fh6.dist")
    target = dist.joinpath(*VIEWER_IDENTITY)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(identity, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dist / "Livery-Viewer-for-FH6.exe"


def built_or_build(name: str, ctx: dict, existing: Path | None, builder) -> Path:
    log(name)
    if ctx["resume"] and existing is not None and existing.is_file():
        print(f"作成済みの EXE を使う（--resume）: {existing}")
        return existing
    folder = ctx["work"] / {"Livery Organizer for FH6": "organizer", "Navigator Bridge for FH6": "bridge",
                            "Livery Viewer for FH6": "viewer"}[name]
    if folder.exists():
        shutil.rmtree(folder)
    started = time.monotonic()
    result = builder(ctx)
    seconds = round(time.monotonic() - started, 1)
    ctx["timings"][folder.name] = seconds
    print(f"{name}: {seconds} 秒")
    return result


def tree_digest(folder: Path, base: Path, digest) -> None:
    """フォルダーの中のファイル（名前の順）の場所と中身を digest に入れる。"""
    for path in sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: p.relative_to(folder).as_posix()):
        digest.update(path.relative_to(base).as_posix().encode("utf-8") + b"\0")
        digest.update(bytes.fromhex(sha256(path)))


def _product_hashes(product: Path) -> dict:
    """置き場の EXE（またはフォルダー）の中のファイルの照合値。"""
    if product.is_file():
        return {".": sha256(product)}
    return {p.relative_to(product).as_posix(): sha256(p) for p in sorted(product.rglob("*")) if p.is_file()}


def _cache_entry_intact(entry: Path) -> bool:
    """置き場の物が、置いたときの記録と同じか（壊れた・書き換わった物を使わない）。"""
    try:
        recorded = json.loads((entry / "MANIFEST.json").read_text(encoding="utf-8"))
        return recorded == _product_hashes(entry / "product")
    except (OSError, ValueError):
        return False


def exe_cache_key(ctx: dict, work: Path, args: list, extra: dict) -> str:
    """EXE の鍵：作る作業の場所の中身・Nuitka の引数（作る作業の場所はつまみ出す）・作成の環境。"""
    digest = hashlib.sha256()
    header = {"format": EXE_CACHE_FORMAT, "nuitka": NUITKA, "requirements": list(BUILD_REQUIREMENTS),
              "installed": ctx["installed"], "python": ctx["python_version"], "tk": ctx["tk_digest"],
              "kit": ctx["kit_digest"],
              "args": [str(a).replace(str(work), "<work>").replace(str(ctx["reports"]), "<reports>") for a in args],
              **extra}
    digest.update(json.dumps(header, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    tree_digest(work, work, digest)
    return digest.hexdigest()


def nuitka_cached(ctx: dict, name: str, work: Path, args: list, product: str) -> Path:
    """Nuitka で作る（同じ鍵の物が置き場にあれば、作らずに写す）。product は out からの EXE（またはフォルダー）の場所。"""
    out = work / "out"
    cache = ctx["cache_root"] / "exe" / name if ctx["cache_root"] else None
    key = exe_cache_key(ctx, work, args, {"name": name, "product": product}) if cache else None
    ctx.setdefault("exe_cache", {})[name] = {"key": key, "reused": False}
    if cache and (cache / key / "DONE").is_file() and not _cache_entry_intact(cache / key):
        print(f"置き場の物が記録と違うので使わない（作り直す。鍵 {key[:12]}）")
        shutil.rmtree(cache / key, ignore_errors=True)
    if cache and (cache / key / "DONE").is_file():
        source = cache / key / "product"
        target = out / product
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        report = cache / key / "report.xml"
        if report.is_file():
            shutil.copy2(report, ctx["reports"] / f"{name}-compilation-report.xml")
        ctx["exe_cache"][name]["reused"] = True
        print(f"作らずに使い回す（材料が前と同じ。鍵 {key[:12]}）: {source}")
        return target
    nuitka_with_ccache(ctx, name, args, work)
    target = out / product
    if cache:
        entry = cache / key
        partial = cache / f"{key}.partial"
        if partial.exists():
            shutil.rmtree(partial)
        partial.mkdir(parents=True)
        if target.is_dir():
            shutil.copytree(target, partial / "product")
        else:
            shutil.copy2(target, partial / "product")
        report = ctx["reports"] / f"{name}-compilation-report.xml"
        if report.is_file():
            shutil.copy2(report, partial / "report.xml")
        (partial / "MANIFEST.json").write_text(json.dumps(_product_hashes(partial / "product"), indent=0) + "\n",
                                              encoding="utf-8")
        (partial / "DONE").write_text(key + "\n", encoding="ascii")
        if entry.exists():
            shutil.rmtree(entry)
        partial.rename(entry)
        # 新しい物から EXE_CACHE_KEEP 個だけ残す
        kept = sorted((p for p in cache.iterdir() if (p / "DONE").is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in kept[EXE_CACHE_KEEP:]:
            shutil.rmtree(old, ignore_errors=True)
        print(f"置き場に残した（鍵 {key[:12]}）: {entry}")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="3 つの EXE と Releases の ZIP を作る（作成キット。正式のリリースは --release）")
    parser.add_argument("--output-root", type=Path,
                        help="作る作業と出力のフォルダー（新しく作る。既定はキットと同じドライブの \\lo4fh6-build\\<日時> で、"
                             "出来上がった物を このキット\\out\\<日時>\\release にも写す）")
    parser.add_argument("--source-root", type=Path,
                        help="ソース（fh6-livery-organizer の Git の作業ツリー）。省くと、キットを含むリポジトリ、"
                             "その隣の fh6-livery-organizer の順に探す")
    parser.add_argument("--resume", action="store_true",
                        help="途中で止まった出力のフォルダーで続きから進める（できている環境・EXE は作り直さない）")
    parser.add_argument("--lto", choices=("yes", "no"), default="no",
                        help="リンク時の最適化（既定は no。v0.9.0 から正式の作成も no。yes は前の作り方で、作る時間が長い）")
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE_ROOT,
                        help="使い回しの置き場（EXE・自前の部品・Tcl/Tk。既定はキットと同じドライブの \\lo4fh6-build\\_cache）")
    parser.add_argument("--no-exe-cache", action="store_true",
                        help="EXE を使い回さず、置き場にも残さずに作る")
    parser.add_argument("--release", action="store_true",
                        help="正式のリリースとして作る（コミットしていない変更があるソースや、公開していない"
                             "（origin/main に入っていない）コミットからは作らない。ZIP の隣に SHA256SUMS.txt を書く）")
    args = parser.parse_args()
    started = time.monotonic()

    source = (args.source_root or default_source_root()).resolve()
    stamp = datetime.now(JST).strftime("%Y%m%d-%H%M")
    out = (args.output_root or DEFAULT_WORK_ROOT / stamp).resolve()
    mirror = None if args.output_root else (DEFAULT_OUTPUT / stamp / "release").resolve()
    print(f"作る作業と出力: {out}" + (f"（出来上がった物は {mirror} にも写す）" if mirror else ""))
    if out.exists() and any(out.iterdir()) and not args.resume:
        raise SystemExit(f"出力のフォルダーが空ではありません（続きから進めるときは --resume）: {out}")
    organizer_dir = source / "src" / "organizer"
    bridge_source = source / "src" / "navigator_bridge" / "navigator-bridge-for-fh6.py"
    viewer_dir = source / "src" / "viewer"
    for required in (organizer_dir / "livery-organizer-for-fh6.py", bridge_source,
                     viewer_dir / "livery_viewer_for_fh6.py", viewer_dir / "lo4fh6_desktop_suite" / "__init__.py"):
        if not required.is_file():
            raise SystemExit(f"ソースがありません: {required}")
    release_docs = [source / "docs" / "releases" / name for name in RELEASE_DOCS] + [source / "LICENSE"]
    for required in release_docs:
        if not required.is_file():
            raise SystemExit(f"Releases の ZIP に入れる文書がありません: {required}")
    if any(viewer_dir.rglob("*research*")):
        raise SystemExit("src/viewer に研究用の名前のファイルがあります（配布するソースから外してください）")
    # ソースには EXE にする前の物だけを置く。作った DLL はこのキットが Rust から作る。
    # Nuitka が作る C のファイルの場所が Windows の上限を超えないか（いちばん長い部品の名前で確かめる）
    longest = max(("module." + ".".join(p.relative_to(viewer_dir).with_suffix("").parts) + ".c"
                   for p in viewer_dir.rglob("*.py") if "__pycache__" not in p.parts), key=len)
    probe = out / "build-work" / "viewer" / "out" / "livery_viewer_for_fh6.build" / longest
    if len(str(probe)) > MAX_BUILD_PATH:
        raise SystemExit(f"作る作業の場所が長すぎます（Nuitka が作る C のファイルの場所が {len(str(probe))} 文字になり、"
                         f"Windows の上限 260 文字を超えるおそれがあります）。--output-root に短い場所を指定してください: {out}")
    built_in_source = sorted(str(p.relative_to(source)) for p in viewer_dir.rglob("*")
                             if p.suffix.lower() in (".dll", ".exe", ".pyd"))
    if built_in_source:
        raise SystemExit("ソースに作った物があります（キットが作るので、ソースからは外してください）: "
                         + ", ".join(built_in_source[:5]))

    organizer_version = read_constant(organizer_dir / "livery-organizer-for-fh6.py", "VERSION")
    bridge_version = read_constant(bridge_source, "APP_VERSION")
    # 3 つのツール（Organizer・Viewer・Bridge）は同じ版で出す（v0.5.0 から）。Viewer の EXE の版は Organizer の版から付ける
    if bridge_version != f"v{organizer_version}":
        raise SystemExit(f"版がそろっていません：Organizer {organizer_version}・Bridge {bridge_version}"
                         f"（3 つのツールは同じ版にします。Bridge の APP_VERSION を v{organizer_version} にしてください）")
    commit = git(source, "rev-parse", "HEAD")
    commit_at = datetime.fromisoformat(git(source, "show", "-s", "--format=%cI", "HEAD")).astimezone(JST)
    dirty = bool(git(source, "status", "--porcelain"))
    print(f"ソース: {source} {commit[:12]}{'（未コミットの変更あり）' if dirty else ''}")
    if args.release:
        # 正式のリリースは、公開したコミットでソースを決める（ソースの写しと埋め込みの照合値は持たない）
        if dirty:
            raise SystemExit("正式のリリースは、コミットしていない変更が無いソースから作ります。"
                             "ソースのリポジトリで git status を確かめてください（試しに作るときは --release を外す）")
        published = subprocess.run(["git", "-C", str(source), "merge-base", "--is-ancestor", "HEAD", "origin/main"],
                                   capture_output=True).returncode == 0
        if not published:
            raise SystemExit("正式のリリースは、公開した（origin/main に入った）コミットから作ります。"
                             "コミットを push してから作ってください（試しに作るときは --release を外す）")
        print("正式のリリースとして作ります（コミットしていない変更なし・公開したコミット）")
    print(f"Organizer {organizer_version} / Bridge {bridge_version}")

    work, reports = out / "build-work", out / "build-reports"
    release_name = RELEASE_NAME_FORMAT.format(version=organizer_version)
    release = out / "release" / release_name
    for folder in (work, reports):
        folder.mkdir(parents=True, exist_ok=True)
    if release.exists():
        shutil.rmtree(release)
    release.mkdir(parents=True)

    cache_root = args.cache_root.resolve()
    cache_root.mkdir(parents=True, exist_ok=True)
    print(f"使い回しの置き場: {cache_root}" + ("（EXE は使い回さない）" if args.no_exe_cache else ""))

    log("自前の部品の DLL（Rust）")
    native_started = time.monotonic()
    native_dll, rust_version, rust_sysroot = build_native(source, cache_root)
    native_seconds = round(time.monotonic() - native_started, 1)

    log("uv / CPython / Nuitka の準備")
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("uv が見つかりません")
    venv = out / ".build-venv"
    python = venv / "Scripts" / "python.exe"
    if not python.is_file():
        run([uv, "python", "install", "3.12"])
        run([uv, "venv", "--python", "3.12", str(venv)])
    run([uv, "pip", "install", "--python", str(python), *BUILD_REQUIREMENTS])

    log("ソースの事前確認（画面は出さない）")
    # 構文の確認（py_compile はソースの横に __pycache__ を書くので、書かない compile で確かめる）
    targets = [*organizer_dir.glob("*.py"), *(organizer_dir / "locales").glob("*.py"), bridge_source,
               *viewer_dir.rglob("*.py")]
    for target in targets:
        compile(target.read_bytes(), str(target), "exec", dont_inherit=True)
    print(f"構文の確認: {len(targets)} ファイル")
    run([python, "-X", "utf8", "-B", str(organizer_dir / "livery-organizer-for-fh6.py"), "--help"], stdout=subprocess.DEVNULL)
    run([python, "-X", "utf8", "-B", str(bridge_source), "--help"], stdout=subprocess.DEVNULL)

    log("Tcl/Tk の準備（Organizer・Bridge）")
    python_version = subprocess.run([str(python), "-c", "import sys; print(sys.version)"], capture_output=True,
                                    text=True, check=True).stdout.strip()
    tk_root = cache_root / "tk" / hashlib.sha256(python_version.encode("utf-8")).hexdigest()[:16]
    tk_json = tk_root / "runtime.json"
    if not tk_json.is_file():
        tk_root.mkdir(parents=True, exist_ok=True)
        run([python, str(KIT / "tools" / "prepare-tk-runtime.py"), "--output-root", str(tk_root), "--json", str(tk_json)])
    else:
        print(f"Tcl/Tk は置き場の物を使う: {tk_root}")
    tk_digest = hashlib.sha256()
    tree_digest(tk_root, tk_root, tk_digest)
    kit_digest = hashlib.sha256(bytes.fromhex(sha256(Path(__file__).resolve())))
    tree_digest(KIT / "assets", KIT, kit_digest)
    installed = sorted(subprocess.run([uv, "pip", "freeze", "--python", str(python)], capture_output=True, text=True,
                                      encoding="utf-8", check=True).stdout.split())

    ctx = {
        "python": python, "work": work, "reports": reports, "resume": args.resume,
        "organizer_dir": organizer_dir, "bridge_source": bridge_source, "viewer_dir": viewer_dir,
        "suite_dir": viewer_dir / "lo4fh6_desktop_suite", "tk": json.loads(tk_json.read_text(encoding="utf-8")),
        "common": ["--mingw64", f"--lto={args.lto}", "--deployment", "--python-flag=no_docstrings",
                   "--assume-yes-for-downloads", "--remove-output", f"--copyright={COPYRIGHT}"],
        "organizer_quad": version_quad(organizer_version), "bridge_quad": version_quad(bridge_version),
        "organizer_version": organizer_version, "commit": commit, "commit_at": commit_at, "dirty": dirty,
        "native_dll": native_dll, "cache_root": None if args.no_exe_cache else cache_root,
        # C のファイルの使い回し（ccache）の置き場と、照合の基準の場所（作る作業と出力のフォルダー）。
        # --no-exe-cache のときも使う（出来上がる物は同じで、コンパイルを減らすだけ）
        "ccache_dir": cache_root / "ccache", "out": out,
        "python_version": python_version, "tk_digest": tk_digest.hexdigest(),
        # 作成の手順（このファイル）とアイコン（assets）が変われば、EXE を作り直す
        "kit_digest": kit_digest.hexdigest(),
        # 作成の環境に入った部品と版（版を決めていない間接の部品が変わっても、EXE を作り直す）
        "installed": installed,
        # 段ごとの時間（秒）。作成の記録に書く
        "timings": {"native": native_seconds},
    }
    organizer_exe = built_or_build("Livery Organizer for FH6", ctx,
                                   work / "organizer" / "out" / "Livery-Organizer-for-FH6.exe", build_organizer)
    bridge_exe = built_or_build("Navigator Bridge for FH6", ctx,
                                work / "bridge" / "out" / "Navigator-Bridge-for-FH6.exe", build_bridge)
    viewer_exe = built_or_build("Livery Viewer for FH6", ctx,
                                next((work / "viewer" / "out").glob("*.dist/Livery-Viewer-for-FH6.exe"), None),
                                build_viewer)
    viewer_dist = viewer_exe.parent
    shipped = viewer_dist / NATIVE_IN_VIEWER
    if not shipped.is_file() or sha256(shipped) != sha256(native_dll):
        raise SystemExit(f"Viewer の EXE のフォルダーに、作った {NATIVE_DLL} が入っていません: {shipped}"
                         "（--resume で古い EXE を使ったときは、--resume を外して作り直してください）")

    log("EXE の起動の確認（--help と Viewer の役割の振り分け。画面は出さない）")
    # 出力をパイプへ回すときの文字コードは UTF-8 にする（Organizer の使い方の表示には「¥」が含まれ、
    # Windows の既定の cp932 では書けずに止まるため。コンソールへ直接出す普通の使い方では起きない）
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "env": env}
    run([organizer_exe, "--help"], **quiet)
    run([bridge_exe, "--help"], **quiet)
    for role in ("bridge", "vehicle-preview"):
        run([viewer_exe, f"--lo4fh6-run={role}", "--help"], **quiet)

    log("同梱する部品のライセンスの文書")
    notices = release / "THIRD-PARTY-NOTICES.txt"
    run([python, "-X", "utf8", str(KIT / "tools" / "collect-third-party-notices.py"), "--output", str(notices),
         "--tcl-dir", ctx["tk"]["tcl_dir"], "--viewer-dist", str(viewer_dist),
         "--rust-version", rust_version, "--rust-licenses", str(rust_sysroot / "share" / "doc" / "rust" / "licenses"),
         *VIEWER_DISTRIBUTIONS])

    log("配布物の組み立て")
    shutil.copyfile(organizer_exe, release / "Livery-Organizer-for-FH6.exe")
    shutil.copyfile(bridge_exe, release / "Navigator-Bridge-for-FH6.exe")
    shutil.copytree(viewer_dist, release / "Livery-Viewer-for-FH6",
                    ignore=shutil.ignore_patterns(*VIEWER_RELEASE_EXCLUDE))
    # 使う人向けの文書とライセンス（ソースの docs/releases と LICENSE）
    for path in release_docs:
        shutil.copyfile(path, release / ("LICENSE.txt" if path.name == "LICENSE" else path.name))
    outputs ={str(p.relative_to(release)).replace("\\", "/"): sha256(p) for p in sorted(release.rglob("*")) if p.is_file()}
    inputs = {str(p.relative_to(source)).replace("\\", "/"): sha256(p)
              for p in sorted([*organizer_dir.rglob("*"), bridge_source, *viewer_dir.rglob("*"), *release_docs])
              if p.is_file() and "__pycache__" not in p.parts}
    record = {
        "schema": "lo4fh6.suite-build.v1",
        "built_at_jst": datetime.now(JST).strftime("%Y-%m-%d %H:%M JST"),
        "draft": not args.release, "release": bool(args.release),
        # PC の場所は書かない（ソースは、フォルダーの名前・origin の URL（認証の情報を除く）・コミットで示す）
        "source": {"folder": source.name, "origin": origin_url(source)},
        "source_commit": commit, "source_dirty": dirty,
        "versions": {"organizer": organizer_version, "navigator_bridge": bridge_version,
                     "viewer_file_version": ctx["organizer_quad"]},
        "nuitka": NUITKA, "lto": args.lto, "requirements": list(BUILD_REQUIREMENTS),
        "ccache": {"version": CCACHE_VERSION, "sha256": CCACHE_SHA256},
        # EXE ごとの鍵と、前に作った物を使い回したか（作ったときは ccache の当たり・外れの数）
        "exe_cache": ctx.get("exe_cache", {}),
        # 段ごとの時間（秒。自前の部品・EXE ごと（使い回しも含む）・全体）
        "timings_seconds": ctx["timings"],
        "rust": {"version": rust_version, "target": RUST_TARGET, "native_dll_sha256": sha256(native_dll)},
        "inputs_sha256": inputs, "outputs_sha256": outputs,
    }

    log("Releases の ZIP")
    # 配布の ZIP に入れるのは EXE と、EXE の動作に必要なファイルだけ（ソースと作成の記録は入れない）
    zip_path = release.parent / f"{release_name}.zip"
    write_release_zip(release, zip_path)
    record["release_zip"] = {"name": zip_path.name, "bytes": zip_path.stat().st_size, "sha256": sha256(zip_path)}
    ctx["timings"]["total"] = round(time.monotonic() - started, 1)
    print(f"全体: {ctx['timings']['total']} 秒")
    (release.parent / "BUILD-INPUTS.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    if args.release:
        # ZIP と一緒に載せる照合値（sha256sum と同じ形）
        (release.parent / "SHA256SUMS.txt").write_text(f"{record['release_zip']['sha256']}  {zip_path.name}\n",
                                                    encoding="utf-8", newline="\n")
    size = sum(p.stat().st_size for p in release.rglob("*") if p.is_file())
    print(f"\n配布物: {release}（{len(outputs)} ファイル、{size / (1 << 20):.0f} MB）")
    print(f"Releases の ZIP: {zip_path}（{zip_path.stat().st_size / (1 << 20):.0f} MB、SHA-256 {record['release_zip']['sha256']}）")
    if mirror is not None:
        # ダブルクリックで作ったときは、出来上がった物（ZIP・配布のフォルダー・作成の記録）をキットの out にも写す
        if mirror.exists():
            shutil.rmtree(mirror)
        shutil.copytree(release.parent, mirror)
        print(f"写した: {mirror}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
