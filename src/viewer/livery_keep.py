"""ペイントの控え（2026-12-05）。Organizer で選んだペイントを、保存のデータの外へ写す。FH6 で消した後も Viewer で見られる。

保存のデータは読むだけ。控えをゲームへ戻すことはしない。
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import parse_qs, urlsplit

from lo4fh6_desktop_suite.settings import load_settings, update_settings
from lo4fh6_desktop_suite.user_folders import app_folder, app_folders
from organizer_preview_handoff import URI_SCHEME, load_manifest

URI_HOST = "keep"
_LIVERY = re.compile(r"Livery_(\d{4})_\d{14}")
MESSAGES = {
    "ja": {"title": "ペイントのコピー", "kept": "{n} 件のコピーを保存しました。", "already": "{n} 件は、すでにコピーがあります。",
           "missing": "{n} 件は、保存データに見つかりませんでした。", "failed": "{n} 件はコピーを保存できませんでした。FH6 で削除しないでください。",
           "where": "Viewer の設定画面の「ペイントを選ぶ」で「保存したコピー」を選ぶと表示できます。\n{path}",
           "stale": "レポートが作り直されているため、コピーを保存しませんでした。新しいレポートを開いて、もう一度選んでください。"},
    "en": {"title": "Paint copies", "kept": "Copies saved: {n}.", "already": "Already saved: {n}.",
           "missing": "Not found in the save data: {n}.", "failed": "Could not be saved: {n}. Do not delete these in FH6.",
           "where": "To view them, open Choose a paint in the Viewer settings window and select Saved copies.\n{path}",
           "stale": "The report has been regenerated, so no copies were saved. Open the new report and select the paints again."},
}


class StaleReportError(ValueError):
    """レポートと目録の並びが違う（番号が別のペイントを指すので、何も写さない）。"""


KEPT_DIR = "kept-liveries"
FORMER_LIMIT = 8  # 覚えておく前の置き場の数


def _viewer_settings() -> dict[str, Any]:
    try:
        return load_settings()["apps"]["viewer"]
    except (OSError, ValueError, KeyError, TypeError):  # 壊れた共有設定は読まない（既定の置き場を使う）
        return {}


def _same(left: Path, right: Path) -> bool:
    return os.path.normcase(os.path.normpath(left)) == os.path.normcase(os.path.normpath(right))


def configured_root() -> str:
    """利用者が選んだ控えの置き場。既定のままなら空。"""
    value = _viewer_settings().get("kept_folder")
    return value.strip() if isinstance(value, str) else ""


def kept_root() -> Path:
    """控えを置く場所。選んだ置き場が今つながっていなくても、黙って既定の場所へは書かない。"""
    chosen = configured_root()
    return Path(chosen) if chosen else app_folder(KEPT_DIR)


def kept_roots() -> list[Path]:
    """控えを読む場所。今の置き場と、前に使っていた置き場・既定の場所（置き場を変えても、前の控えを見られるように）。"""
    former = _viewer_settings().get("kept_former")
    candidates = [kept_root(), *(Path(item) for item in (former if isinstance(former, list) else [])
                                 if isinstance(item, str) and item.strip()), *app_folders(KEPT_DIR)]
    roots: list[Path] = []
    for candidate in candidates:
        if not any(_same(candidate, root) for root in roots):
            roots.append(candidate)
    return roots


def set_kept_root(value: str) -> None:
    """控えの置き場を覚える（空なら既定へ戻す）。控えは動かさず、今までの置き場も読む場所として覚える。"""
    previous = kept_root()
    chosen = os.path.normpath(value) if value else ""
    current = Path(chosen) if chosen else app_folder(KEPT_DIR)
    former = [previous, *kept_roots()[1:]]
    kept = [str(root) for root in former if not _same(root, current)
            and not any(_same(root, default) for default in app_folders(KEPT_DIR))]
    update_settings({"apps": {"viewer": {"kept_folder": chosen, "kept_former": kept[:FORMER_LIMIT]}}})


def list_kept(list_folder: Callable[[Path], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """すべての置き場の控え。同じ名前・同じ中身の控えが 2 か所にあるときは、今の置き場の物だけを出す。"""
    result: list[dict[str, Any]] = []
    seen: dict[str, list[str]] = {}
    for index, root in enumerate(kept_roots()):
        try:
            found = list_folder(root) if root.is_dir() else []
        except OSError:
            if index == 0:
                raise
            continue  # 前の置き場が読めなくても、今の置き場の一覧は出す
        for item in found:
            path = str(item["path"])
            others = seen.setdefault(Path(path).name, [])
            if any(_same_paint(Path(path), Path(other)) for other in others):
                continue
            others.append(path)
            result.append(item)
    return result


def _same_paint(left: Path, right: Path) -> bool:
    try:
        return (left / "C_livery").read_bytes() == (right / "C_livery").read_bytes()
    except OSError:
        return False


def is_kept(value: Any) -> bool:
    return bool(value) and any(_same(Path(str(value)).parent, root) for root in kept_roots())


def keep_request_uri(argv: list[str]) -> str:
    """起動の引数が控えの依頼（--uri liveryorganizerpreviewforfh6://keep?…）なら、その URI。違えば空。"""
    for index, value in enumerate(argv):
        uri = argv[index + 1] if value == "--uri" and index + 1 < len(argv) else value[6:] if value.startswith("--uri=") else ""
        if is_request(uri, URI_HOST):
            return uri
    return ""


def is_request(uri: str, host: str) -> bool:
    """URI がこの依頼か。ブラウザーは「…://keep?…」を「…://keep/?…」に直して渡すので、後ろの / は見ない。"""
    try:
        parts = urlsplit(uri)
    except ValueError:
        return False
    return parts.scheme.casefold() == URI_SCHEME and parts.netloc.casefold() == host and parts.path in ("", "/")


def requested_folders(uri: str) -> list[Path]:
    """依頼のペイントのフォルダー。set は、目録の何件目かをビットで並べた物（URL に数百件を収めるため）。"""
    query = {key: values[0] for key, values in parse_qs(urlsplit(uri).query).items()}
    records = load_manifest(query["manifest"])["records"]
    ids = "\n".join(str(record["record_id"]) for record in records)
    if hashlib.sha256(ids.encode("utf-8")).hexdigest()[:16] != query.get("check"):
        raise StaleReportError("report and manifest differ")
    chosen = query["set"]
    bits = base64.urlsafe_b64decode(chosen + "=" * (-len(chosen) % 4))
    folders = [Path(record["source"]["path"]) for index, record in enumerate(records)
               if index // 8 < len(bits) and bits[index // 8] >> (index % 8) & 1]
    return [folder.parent if folder.name.casefold() == "c_livery" else folder for folder in folders]


def keep(folder: Path, root: Path, others: Iterable[Path] = ()) -> str:
    """ペイント 1 件を写し、書いた物を読み直して確かめる。結果は kept・already・missing・failed。

    others（前の置き場）に同じ名前・同じ中身の控えがあるときは、写さずに already にする。
    """
    match = _LIVERY.fullmatch(folder.name)
    if match is None or not (folder / "C_livery").is_file():
        return "missing"
    if any(_same_paint(folder, other / folder.name) for other in others):
        return "already"
    partial = None
    try:
        files = {item.name: item.read_bytes() for item in folder.iterdir() if item.is_file()}
        # 同じ名前で中身の違う控えがあるとき（自分のペイントを直した後など）は、両方残す
        stamp = int(hashlib.sha256(files["C_livery"]).hexdigest()[:12], 16) % 10 ** 14
        for target in (root / folder.name, root / f"Livery_{match[1]}_{stamp:014d}"):
            if not target.exists():
                partial = root / f".{target.name}.partial"
                shutil.rmtree(partial, ignore_errors=True)
                partial.mkdir(parents=True)
                for name, data in files.items():
                    (partial / name).write_bytes(data)
                if any((partial / name).read_bytes() != data for name, data in files.items()):
                    raise OSError("the copy differs from the source")
                os.replace(partial, target)
                return "kept"
            if (target / "C_livery").read_bytes() == files["C_livery"]:
                return "already"
    except (OSError, KeyError):
        if partial is not None:
            shutil.rmtree(partial, ignore_errors=True)
    return "failed"


def keep_all(folders: Iterable[Path], root: Path, others: Iterable[Path] = ()) -> dict[str, int]:
    counts = dict.fromkeys(("kept", "already", "missing", "failed"), 0)
    for folder in folders:
        counts[keep(folder, root, others)] += 1
    return counts


def show_message(title: str, text: str) -> None:
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x40 | 0x10000 | 0x40000)  # 知らせ・手前に出す


def run(uri: str, language: str, current_path: Callable[[Path], Path], show: Callable[[str, str], None] = show_message) -> int:
    """依頼のペイントを控え、結果を知らせる。"""
    text = MESSAGES.get(language, MESSAGES["ja"])
    root = kept_root()
    try:
        counts = keep_all(map(current_path, requested_folders(uri)), root, kept_roots()[1:])
    except (OSError, ValueError, KeyError, TypeError):
        show(text["title"], text["stale"])
        return 1
    lines = [text[name].format(n=count) for name, count in counts.items() if count]
    show(text["title"], "\n".join([*lines, "", text["where"].format(path=root)]))
    return 1 if counts["failed"] else 0
