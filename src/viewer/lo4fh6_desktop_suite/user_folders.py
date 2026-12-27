"""「ドキュメント」「ダウンロード」の実際の場所。

Windows では、これらのフォルダーを別のドライブや OneDrive へ移せる。``%USERPROFILE%\\Documents`` と決めずに、
Windows に登録された場所を聞く。聞けないときは、今までどおり ``%USERPROFILE%`` の下を使う。
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys
import uuid

APP_DIR = 'Livery-Organizer-for-FH6'
_FOLDER_IDS = {
    'Profile': '5E6C858F-0E22-4760-9AFE-EA3317B67173',
    'Documents': 'FDD39AD0-238F-46AF-ADB4-6C85480369C7',
    'Downloads': '374DE290-123F-4565-9164-39C4925E467B',
}


def _registered_folder(name: str) -> Path | None:
    """Windows に登録された場所。Windows 以外・取得できない・フォルダーが無い（外したドライブなど）ときは None。"""
    if sys.platform != 'win32':
        return None
    try:
        shell32 = ctypes.WinDLL('shell32')
        ole32 = ctypes.WinDLL('ole32')
        get_path = shell32.SHGetKnownFolderPath
        get_path.argtypes = (ctypes.c_char_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        get_path.restype = ctypes.c_long
        ole32.CoTaskMemFree.argtypes = (ctypes.c_void_p,)
        ole32.CoTaskMemFree.restype = None
        pointer = ctypes.c_void_p()
        try:
            if get_path(uuid.UUID(_FOLDER_IDS[name]).bytes_le, 0, None, ctypes.byref(pointer)) != 0 or not pointer.value:
                return None
            text = ctypes.wstring_at(pointer.value)
        finally:
            ole32.CoTaskMemFree(pointer)
    except (OSError, AttributeError):
        return None
    return Path(text) if text else None


def _same(left: Path, right: Path) -> bool:
    return os.path.normcase(os.path.normpath(left)) == os.path.normcase(os.path.normpath(right))


def _folder(name: str) -> Path:
    home = Path.home()
    profile = _registered_folder('Profile')
    # USERPROFILE を別の場所にして動かしているとき（試験など）は、その下だけを使い、本物のフォルダーには触れない
    if profile is None or not _same(profile, home):
        return home / name
    return _registered_folder(name) or home / name


def documents_dir() -> Path:
    return _folder('Documents')


def downloads_dir() -> Path:
    return _folder('Downloads')


def app_folders(*parts: str) -> list[Path]:
    """「ドキュメント」の中の、このアプリのフォルダーの候補。今の場所、``%USERPROFILE%\\Documents`` の順（同じなら 1 つ）。"""
    current = documents_dir().joinpath(APP_DIR, *parts)
    former = (Path.home() / 'Documents').joinpath(APP_DIR, *parts)
    return [current] if _same(current, former) else [current, former]


def app_folder(*parts: str) -> Path:
    """使うフォルダー。今の「ドキュメント」の下。

    前の版が ``%USERPROFILE%\\Documents`` の下に作った物が残っていて、今の場所にまだ無いときは、残っている方を使う
    （残したペイントの控えなどが、更新した途端に見えなくなるのを防ぐ）。
    """
    candidates = app_folders(*parts)
    return next((folder for folder in candidates if folder.is_dir()), candidates[0])


def follow_documents(value: str | Path | None) -> str:
    """保存した設定の場所が ``%USERPROFILE%\\Documents`` のこのアプリのフォルダーの中で、もうそこに無いときは、
    今の「ドキュメント」の下の同じ場所に読み替える。それ以外は、そのまま返す。"""
    text = str(value or '').strip()
    if not text:
        return ''
    former = Path.home() / 'Documents' / APP_DIR
    path = Path(os.path.normpath(text))
    folded = [os.path.normcase(part) for part in path.parts]
    base = [os.path.normcase(part) for part in former.parts]
    if folded[:len(base)] != base or path.is_dir():
        return text
    return str(app_folder(*path.parts[len(base):]))
