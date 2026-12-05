"""設定画面でペイントを縮小画像から選ぶための一覧と、ZIP に入ったペイントの読み取り（2026-12-04）。

保存のデータと ZIP は読むだけ。ZIP の中身は、作業用のフォルダーに Livery_<車>_<印> の形で写して開く。
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import struct
import zipfile
from pathlib import Path
from typing import Any

THUMB_NAME = "bigThumb.webp"
_LIVERY = re.compile(r"Livery_(\d{4})_(\d{14})")
MAX_MEMBER_BYTES = 64 * 1024 * 1024
KEEP_EXTRACTED = 10


class LiveryZipError(ValueError):
    """ZIP をペイントとして開けない（reason は画面の文の鍵）。"""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def is_zip(value: Any) -> bool:
    return str(value or "").strip().casefold().endswith(".zip")


def extracted_folder() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "Livery Organizer for FH6" / "PreviewBridge" / "zip-liveries"


# ---- 保存のデータの一覧 ----
def find_root(*candidates: Any) -> Path | None:
    """ペイントを探すフォルダー（ContainersRoot）。最初の候補 → 既定の保存のデータ → 残りの候補の順。"""
    from vinyl_groups import catalog
    for candidate in [*candidates[:1], *catalog.default_save_roots(), *candidates[1:]]:
        if not candidate or is_zip(candidate):
            continue
        root = catalog.resolve_save_root(candidate)
        try:
            if any(_LIVERY.fullmatch(entry.name) for entry in os.scandir(root)):
                return root
        except OSError:
            continue
    return None


class Cars:
    """車の名前（GameDB と、ゲームの文字列の表。引けない車はゲーム内部の名前）。"""

    def __init__(self, game_folder: Any, language: str) -> None:
        from organizer_preview_database import resolve_database_path
        from vinyl_groups.usage import CarNames
        self._game = Path(game_folder) if game_folder else None
        try:
            found = resolve_database_path()
        except ValueError:
            found = None
        self._names = CarNames(found.path if found else None, self._game, language)
        self._index: dict[int, Any] | None = None

    def name(self, car_id: int) -> str:
        found = self._names.get(car_id)
        if found or self._game is None:
            return found
        if self._index is None:
            from tools.livery.vehicle_assets import VehicleAssetError, load_or_build_vehicle_asset_index
            from vinyl_groups.on_car import work_folder
            try:
                self._index = load_or_build_vehicle_asset_index(self._game, work_folder() / "vehicle-index.json")
            except (OSError, ValueError, VehicleAssetError):
                self._index = {}
        asset = self._index.get(car_id)
        return asset.model_code if asset is not None else ""


def list_liveries(root: Path, cars: Any) -> list[dict[str, Any]]:
    """ペイントの一覧（FH6 のマイデザインの順）。"""
    from vinyl_groups.header_file import parse_header_file
    result = []
    for entry in sorted(os.scandir(root), key=lambda item: item.name):
        match = _LIVERY.fullmatch(entry.name)
        if match is None or not entry.is_dir() or not (Path(entry.path) / "C_livery").is_file():
            continue
        header = parse_header_file(Path(entry.path))
        result.append({"id": entry.name, "title": header["title"], "creator": header["creator"], "date": header["date"],
                       "car": cars.name(int(match.group(1))), "acquired": match.group(2)})
    return result


def thumb_url(data: bytes | None) -> str:
    return "data:image/webp;base64," + base64.b64encode(data).decode("ascii") if data else ""


def read_thumb(folder: Path) -> str:
    try:
        return thumb_url((folder / THUMB_NAME).read_bytes())
    except OSError:
        return ""


# ---- ZIP ----
def read_zip(path: Path | str) -> dict[str, Any]:
    """ZIP の直下か、1 つのフォルダーの下にあるペイント 1 件（C_livery・header・bigThumb.webp）を読む。"""
    try:
        with zipfile.ZipFile(path) as bundle:
            members = {}
            for info in bundle.infolist():
                parts = tuple(part for part in info.filename.replace("\\", "/").split("/") if part)
                if not info.is_dir() and parts and parts[0] != "__MACOSX":
                    members[tuple(part.casefold() for part in parts)] = info
            found = [parts for parts in members if parts[-1] == "c_livery"]
            if not found:
                raise LiveryZipError("zipNoLivery")
            if len(found) > 1:
                raise LiveryZipError("zipManyLiveries")
            parent = found[0][:-1]
            if len(parent) > 1:
                raise LiveryZipError("zipTooDeep")
            files = {}
            for name in ("C_livery", "header", THUMB_NAME):
                info = members.get((*parent, name.casefold()))
                if info is not None:
                    if info.file_size > MAX_MEMBER_BYTES:
                        raise LiveryZipError("zipUnreadable")
                    files[name] = bundle.read(info)
    except LiveryZipError:
        raise
    except Exception as exc:  # noqa: BLE001  壊れた ZIP・暗号化された ZIP
        raise LiveryZipError("zipUnreadable") from exc
    return livery_from_files(files)


def livery_from_files(files: dict[str, bytes]) -> dict[str, Any]:
    """ペイントのファイルの中身から、{"car_id", "files"} を作る。車の番号は C_livery の中の値。"""
    from fh_livery_preview_core.source_envelope import unpack_source_bytes
    found = {name: data for name in ("C_livery", "header", THUMB_NAME)
             for key, data in files.items() if key.casefold() == name.casefold()}
    if "C_livery" not in found:
        raise LiveryZipError("zipNoLivery")
    try:
        payload = unpack_source_bytes(found["C_livery"])
        if not payload.startswith(b"vlrc"):
            raise ValueError("not a livery")
        car_id = struct.unpack_from("<I", payload, 0x10)[0]
    except Exception as exc:  # noqa: BLE001  読めない C_livery
        raise LiveryZipError("zipUnreadable") from exc
    return {"car_id": car_id, "files": found}


def read_folder(folder: Path) -> dict[str, Any]:
    try:
        return livery_from_files({item.name: item.read_bytes() for item in folder.iterdir()
                                  if item.name.casefold() in ("c_livery", "header", THUMB_NAME.casefold()) and item.is_file()})
    except OSError as exc:
        raise LiveryZipError("zipUnreadable") from exc


def needs_copy(value: Any) -> bool:
    """開く前に作業用のフォルダーへ写す物か（ZIP と、名前から車が分からないフォルダー）。"""
    if is_zip(value):
        return True
    folder = Path(str(value or ""))
    return _LIVERY.match(folder.name) is None and (folder / "C_livery").is_file()


def extract(value: Path | str) -> tuple[Path, int]:
    """ZIP・フォルダーのペイントを作業用のフォルダーに写し、(フォルダー, 車の番号) を返す。"""
    return store(read_zip(value) if is_zip(value) else read_folder(Path(value)))


def store(livery: dict[str, Any]) -> tuple[Path, int]:
    """読んだペイントを作業用のフォルダーに書く。新しい KEEP_EXTRACTED 件だけを残す。"""
    stamp = int(hashlib.sha256(livery["files"]["C_livery"]).hexdigest()[:12], 16) % 10 ** 14
    root = extracted_folder()
    folder = root / f"Livery_{livery['car_id']:04d}_{stamp:014d}"
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in livery["files"].items():
        partial = folder / (name + ".partial")
        partial.write_bytes(data)
        os.replace(partial, folder / name)
    os.utime(folder)
    old = sorted((item for item in root.iterdir() if _LIVERY.fullmatch(item.name) and item != folder),
                 key=lambda item: item.stat().st_mtime, reverse=True)
    for item in old[KEEP_EXTRACTED - 1:]:
        shutil.rmtree(item, ignore_errors=True)
    return folder, livery["car_id"]


def describe(value: Any, cars: Any) -> dict[str, Any]:
    """選んだペイント（フォルダーか ZIP）の題名・作成者・車・縮小画像。ZIP が開けなければ LiveryZipError。"""
    from vinyl_groups.header_file import parse_header_bytes
    if not is_zip(value) and not (Path(value) / "C_livery").is_file():
        return {}
    livery = read_zip(value) if is_zip(value) else read_folder(Path(value))
    header = parse_header_bytes(livery["files"].get("header", b""))
    return {"title": header["title"], "creator": header["creator"], "car": cars.name(livery["car_id"]),
            "thumb": thumb_url(livery["files"].get(THUMB_NAME))}


# ---- ドラッグ（livery-drop.js） ----
def accept_dropped_paths() -> None:
    """窓の部品（pywebview）に、ドラッグされた物の場所を覚えさせる。できない版では、ページが中身を渡す。"""
    try:
        from webview.dom import _dnd_state
        _dnd_state["num_listeners"] = max(1, _dnd_state["num_listeners"])
    except Exception:  # noqa: BLE001
        pass


def _take_dropped_path(name: str) -> str:
    try:
        from webview.dom import _dnd_state
        paths = [str(item[1]) for item in _dnd_state["paths"]]
        _dnd_state["paths"].clear()
    except Exception:  # noqa: BLE001
        return ""
    return next((path for path in reversed(paths) if Path(path).name == name), "")


def dropped_source(name: str, files: Any = None) -> str:
    """ドラッグされた物の場所（ペイントのフォルダーか ZIP）。場所が分からず、中身も無いときは空（ページが中身を付けて呼び直す）。"""
    path = Path(_take_dropped_path(str(name)) or "?")
    if path.name.casefold() in ("c_livery", "header", THUMB_NAME.casefold()):
        path = path.parent
    if path.exists():
        if not is_zip(path) and not (path / "C_livery").is_file():
            raise LiveryZipError("zipNoLivery")
        return str(path)
    if not isinstance(files, dict):
        return ""
    data = {str(key): base64.b64decode(value) for key, value in files.items()}
    if len(data) == 1 and is_zip(next(iter(data))):
        folder = extracted_folder() / "dropped"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "dropped.zip"
        target.write_bytes(next(iter(data.values())))
        return str(target)
    return str(store(livery_from_files(data))[0])
