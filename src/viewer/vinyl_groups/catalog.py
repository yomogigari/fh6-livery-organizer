"""保存のデータの中のバイナルグループ（`LayerGroup_*` フォルダー）を一覧にする。読むだけ。"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .group_file import GROUP_FILE_NAME
from .header_file import parse_header_file

FOLDER_PREFIX = "LayerGroup_"
THUMBNAIL_FILE_NAME = "thumb.webp"
CONTAINERS_ROOT_NAME = "ContainersRoot"
# ページ・URL に出してよいフォルダー名（LayerGroup_ ＋ 英数字とハイフン）
_FOLDER_NAME = re.compile(r"LayerGroup_[0-9A-Za-z-]{1,80}\Z")
# FH6 の「マイバイナルグループ」の画面の段の数（列ごとに上の段・下の段の順に詰める）
FH6_ROWS = ("U", "D")


def is_group_folder_name(name: str) -> bool:
    return bool(_FOLDER_NAME.fullmatch(name))


def fh6_order_key(name: str) -> tuple[str, str]:
    """FH6 の「マイバイナルグループ」の画面の並びの鍵。

    FH6 は、フォルダー名 `LayerGroup_<ID>` の ID（GUID の文字列）の昇順で並べる（2026-12-01 に画面の 10 件で確かめた）。
    保存のデータの ID は小文字の GUID（ハイフンは決まった位置）なので、文字列の昇順で比べる。
    大文字が混じったときは小文字にそろえて比べ（大文字の ID は FH6 では確かめていない）、同じならフォルダー名の順。
    """
    identifier = name[len(FOLDER_PREFIX):] if name.startswith(FOLDER_PREFIX) else name
    return identifier.lower(), name


def fh6_position(index: int) -> dict[str, Any]:
    """0 から数えた並びの番号を、FH6 の画面の位置（通し番号・列・段）にする。

    表示は Organizer のペイントの位置（`#603 / #302U`）と同じ形の `#<通し番号> / #<列><U|D>`。
    """
    column, row = divmod(index, len(FH6_ROWS))
    return {"fh6_index": index + 1, "fh6_column": column + 1, "fh6_row": FH6_ROWS[row]}


def resolve_save_root(value: Path | str) -> Path:
    """バイナルグループを探すフォルダーを決める。

    渡された場所が `LayerGroup_*`・`Livery_*` などの 1 件のフォルダーなら、その親（ContainersRoot）。
    `ContainersRoot` を中に持つフォルダー（利用者のフォルダー・その上の `pgs` も）なら、その `ContainersRoot`。それ以外は渡された場所そのもの。
    """
    root = Path(value).expanduser()
    if (root / GROUP_FILE_NAME).is_file() or (root / "C_livery").is_file():
        return root.parent
    for pattern in (CONTAINERS_ROOT_NAME, f"current/{CONTAINERS_ROOT_NAME}", f"*/current/{CONTAINERS_ROOT_NAME}"):
        found = next(iter(sorted(root.glob(pattern))), None)
        if found is not None:
            return found
    return root


def default_save_roots() -> list[Path]:
    """PC 版 FH6 の保存のデータの場所の候補（`<ドライブ>:/XboxGames/GameSave/pgs/<利用者>/current/ContainersRoot`）。"""
    found: list[Path] = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        base = Path(f"{letter}:/XboxGames/GameSave/pgs")
        try:
            users = sorted(entry for entry in base.iterdir() if entry.is_dir())
        except OSError:
            continue
        for user in users:
            candidate = user / "current" / CONTAINERS_ROOT_NAME
            if candidate.is_dir():
                found.append(candidate)
    return found


def group_folder(save_root: Path, name: str) -> Path | None:
    """一覧の名前から、バイナルグループのフォルダーを引く。名前が決まった形でない・無いときは None。"""
    if not is_group_folder_name(name):
        return None
    folder = save_root / name
    return folder if (folder / GROUP_FILE_NAME).is_file() else None


def list_groups(save_root: Path | str) -> list[dict[str, Any]]:
    """バイナルグループの一覧（題名・作成者・日付・図形の数・縮小画像があるか）。

    図形の数は header の値（`C_group` は開かない）。`modified` は `C_group` の更新時刻（秒）で、ページの「取得の順」と
    「取得した日時」に使う（header の日付は作成者の付けた日付で、取得した日ではない）。並びは FH6 の画面の順（`fh6_order_key`）で、
    各件に FH6 での位置（`fh6_index`・`fh6_column`・`fh6_row`）を付ける。位置は、この一覧に載る件（`C_group` がある件）で数える。
    """
    root = Path(save_root)
    entries: list[dict[str, Any]] = []
    try:
        names = sorted((entry.name for entry in os.scandir(root)
                        if entry.name.startswith(FOLDER_PREFIX) and entry.is_dir()), key=fh6_order_key)
    except OSError:
        return entries
    for name in names:
        if not is_group_folder_name(name):
            continue
        folder = root / name
        group_path = folder / GROUP_FILE_NAME
        try:
            stat = group_path.stat()
        except OSError:
            continue
        header = parse_header_file(folder)
        entries.append({
            "id": name,
            "title": header["title"],
            "description": header["description"],
            "creator": header["creator"],
            "date": header["date"],
            "shape_count": header["shape_count"],
            "header_parsed": header["parsed"],
            "has_thumbnail": (folder / THUMBNAIL_FILE_NAME).is_file(),
            "group_bytes": int(stat.st_size),
            "modified": int(stat.st_mtime),
            **fh6_position(len(entries)),
        })
    return entries
