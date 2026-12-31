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
# バイナルグループ（2026-12-13）：フォルダー LayerGroup_* と、その中の C_group・header・thumb.webp
GROUP_FILE = "C_group"
GROUP_THUMB = "thumb.webp"
_GROUP = re.compile(r"LayerGroup_[0-9A-Za-z-]{1,80}")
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
        result.append({"id": entry.name, "path": entry.path, "title": header["title"], "creator": header["creator"],
                       "date": header["date"], "car": cars.name(int(match.group(1))), "acquired": match.group(2)})
    # バイナルグループ（LayerGroup_*）も並べる（2026-12-13。選ぶと「バイナルグループを車に貼って見る」の画面で開く）
    for entry in sorted(os.scandir(root), key=lambda item: item.name):
        if _GROUP.fullmatch(entry.name) and entry.is_dir() and is_group_folder(entry.path):
            result.append({**read_group_folder_entry(Path(entry.path)), "id": entry.name, "path": entry.path})
    return result


def thumb_url(data: bytes | None) -> str:
    return "data:image/webp;base64," + base64.b64encode(data).decode("ascii") if data else ""


def read_thumb(folder: Path) -> str:
    """ペイントのフォルダーの bigThumb.webp、バイナルグループのフォルダーの thumb.webp。"""
    try:
        return thumb_url((folder / (GROUP_THUMB if is_group_folder(folder) else THUMB_NAME)).read_bytes())
    except OSError:
        return ""


# ---- ZIP ----
def read_zip(path: Path | str) -> dict[str, Any]:
    """ZIP の直下か、1 つのフォルダーの下にあるペイント 1 件（C_livery・header・bigThumb.webp）を読む。"""
    try:
        with zipfile.ZipFile(path) as bundle:
            files = {name: bundle.read(info) for name, info in _paint_members(bundle).items()}
    except LiveryZipError as exc:
        # バイナルグループの ZIP も、開くときは「ペイントが無い」の知らせ（画面の文は今のまま）
        if exc.reason == "zipVinylGroup":
            raise LiveryZipError("zipNoLivery") from exc
        raise
    except Exception as exc:  # noqa: BLE001  壊れた ZIP・暗号化された ZIP
        raise LiveryZipError("zipUnreadable") from exc
    return livery_from_files(files)


def _paint_members(bundle: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    """ZIP の目次から、ペイント 1 件の C_livery・header・bigThumb.webp を探す（中身は読まない）。

    バイナルグループ（C_group）だけの ZIP は zipVinylGroup（一覧で数を分けるため）。
    """
    members = {}
    for info in bundle.infolist():
        parts = tuple(part for part in info.filename.replace("\\", "/").split("/") if part)
        if not info.is_dir() and parts and parts[0] != "__MACOSX":
            members[tuple(part.casefold() for part in parts)] = info
    found = [parts for parts in members if parts[-1] == "c_livery"]
    if not found:
        raise LiveryZipError("zipVinylGroup" if any(parts[-1] == "c_group" for parts in members) else "zipNoLivery")
    if len(found) > 1:
        raise LiveryZipError("zipManyLiveries")
    parent = found[0][:-1]
    if len(parent) > 1:
        raise LiveryZipError("zipTooDeep")
    result = {}
    for name in ("C_livery", "header", THUMB_NAME):
        info = members.get((*parent, name.casefold()))
        if info is not None:
            if info.file_size > MAX_MEMBER_BYTES:
                raise LiveryZipError("zipUnreadable")
            result[name] = info
    return result


# ---- 利用者が足した場所の一覧（2026-12-12。12-13 にフォルダーのペイントも混ぜる形へ） ----
# ZIP は目次と header・C_livery の先頭だけを読む（全体は展開しない）。縮小画像は見えた物だけを、その都度読む。
_PEEK_CHUNK = 64 * 1024


def _peek_car_id(bundle: zipfile.ZipFile, info: zipfile.ZipInfo) -> int:
    """C_livery の先頭だけを展開して、車の番号を読む（read_zip → livery_from_files と同じ値）。"""
    import zlib
    want = 0x14
    with bundle.open(info) as stream:
        head = stream.read(8)
        if head.startswith(b"vlrc"):
            payload = head + stream.read(want - len(head))
        elif head.startswith(b"gyvl") or len(head) < 8:
            raise LiveryZipError("zipUnreadable")
        else:
            packed_length = struct.unpack_from("<I", head, 0)[0]
            inflater = zlib.decompressobj()
            payload = b""
            left = min(packed_length, MAX_MEMBER_BYTES)
            while len(payload) < want and left > 0:
                chunk = stream.read(min(_PEEK_CHUNK, left))
                if not chunk:
                    break
                left -= len(chunk)
                payload += inflater.decompress(chunk, want - len(payload))
                while len(payload) < want and inflater.unconsumed_tail:
                    payload += inflater.decompress(inflater.unconsumed_tail, want - len(payload))
    if len(payload) < want or not payload.startswith(b"vlrc"):
        raise LiveryZipError("zipUnreadable")
    return struct.unpack_from("<I", payload, 0x10)[0]


def _acquired_from(names: list[str], mtime: float) -> str:
    """並べ替えの「取得の新しい順」に使う 14 桁。名前に Livery_<車>_<日時> があればそれ、無ければ ZIP の時刻。"""
    import time
    for name in names:
        match = _LIVERY.search(name)
        if match:
            return match.group(2)
    return time.strftime("%Y%m%d%H%M%S", time.localtime(mtime))


def read_zip_entry(path: Path, cars: Any) -> dict[str, Any]:
    """ZIP 1 つを一覧の 1 件にする。ペイントでなければ LiveryZipError（reason で外した理由を分ける）。"""
    from vinyl_groups.header_file import parse_header_bytes
    try:
        stat = path.stat()
        with zipfile.ZipFile(path) as bundle:
            members = _paint_members(bundle)
            livery = members["C_livery"]
            car_id = _peek_car_id(bundle, livery)
            header = parse_header_bytes(bundle.read(members["header"])) if "header" in members else {}
    except LiveryZipError:
        raise
    except Exception as exc:  # noqa: BLE001  壊れた ZIP・暗号化された ZIP
        raise LiveryZipError("zipUnreadable") from exc
    folder = livery.filename.replace("\\", "/").rsplit("/", 1)[0] if "/" in livery.filename.replace("\\", "/") else ""
    return {"id": path.name, "title": header.get("title", ""), "creator": header.get("creator", ""),
            "date": header.get("date", ""), "car": cars.name(car_id), "car_id": car_id,
            "acquired": _acquired_from([folder, path.name], stat.st_mtime)}


def read_folder_entry(path: Path, cars: Any) -> dict[str, Any]:
    """ペイントのフォルダー 1 つを一覧の 1 件にする。車は名前の Livery_<車>_ から、無ければ C_livery から。"""
    from vinyl_groups.header_file import parse_header_file
    match = _LIVERY.fullmatch(path.name)
    car_id = int(match.group(1)) if match else read_folder(path)["car_id"]
    header = parse_header_file(path)
    try:
        mtime = (path / "C_livery").stat().st_mtime
    except OSError:
        mtime = 0.0
    return {"id": path.name, "title": header["title"], "creator": header["creator"], "date": header["date"],
            "car": cars.name(car_id), "car_id": car_id, "acquired": _acquired_from([path.name], mtime)}


def _is_paint_folder(path: str) -> bool:
    return os.path.isfile(os.path.join(path, "C_livery"))


def list_place(root: Path, cars: Any) -> dict[str, Any]:
    """利用者が足した場所の一覧（2026-12-13）。ペイントのフォルダーとペイントの ZIP を混ぜて並べる。

    見るのは直下と 1 階層下まで（作成者ごとにフォルダーを分ける使い方）。ペイントのフォルダー（C_livery がある）の中へは
    入らない。各項目の id は場所からの相対（"/" 区切り）、path は開くときの場所、zip は ZIP かどうか。
    並べなかった物の数は skipped（other・broken）。バイナルグループ（ZIP と LayerGroup_* のフォルダー）も混ぜて並べ、
    印 kind="group" を付ける（2026-12-13）。
    """
    liveries = []
    skipped = {"other": 0, "broken": 0}

    def visit(entry: os.DirEntry, prefix: str, depth: int) -> None:
        try:
            if entry.is_file():
                if not is_zip(entry.name):
                    return
                try:
                    item = read_zip_entry(Path(entry.path), cars)
                except LiveryZipError as exc:
                    if exc.reason != "zipVinylGroup":
                        raise
                    item = read_group_zip_entry(Path(entry.path))
            elif entry.is_dir():
                if is_group_folder(entry.path):
                    item = read_group_folder_entry(Path(entry.path))
                    liveries.append({**item, "id": prefix + entry.name, "path": entry.path, "zip": False})
                    return
                if not _is_paint_folder(entry.path):
                    if _LIVERY.fullmatch(entry.name):
                        skipped["other"] += 1  # ペイントの名前なのに C_livery が無い
                    elif depth == 0:
                        for child in sorted(os.scandir(entry.path), key=lambda item: item.name.casefold()):
                            visit(child, prefix + entry.name + "/", 1)
                    return
                item = read_folder_entry(Path(entry.path), cars)
            else:
                return
        except LiveryZipError as exc:
            skipped["other" if exc.reason == "zipNoLivery" else "broken"] += 1
            return
        except OSError:
            skipped["broken"] += 1
            return
        liveries.append({**item, "id": prefix + entry.name, "path": entry.path, "zip": entry.is_file()})

    for entry in sorted(os.scandir(root), key=lambda item: item.name.casefold()):
        visit(entry, "", 0)
    return {"liveries": liveries, "skipped": skipped}


def read_place_thumb(path: Path) -> str:
    """一覧の 1 件（ペイント・バイナルグループのフォルダーか ZIP）の縮小画像。"""
    return read_zip_thumb(path) if is_zip(path.name) and path.is_file() else read_thumb(path)


# ---- バイナルグループ（2026-12-13）。選ぶと、作業用のフォルダーへ LayerGroup_* の形で写して、バイナルグループの画面で開く ----
def is_group_folder(path: Any) -> bool:
    return os.path.isfile(os.path.join(str(path), GROUP_FILE))


def _group_members(bundle: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    """ZIP の目次から、バイナルグループ 1 件の C_group・header・thumb.webp を探す（直下か 1 つのフォルダーの下）。"""
    members = {}
    for info in bundle.infolist():
        parts = tuple(part for part in info.filename.replace("\\", "/").split("/") if part)
        if not info.is_dir() and parts and parts[0] != "__MACOSX":
            members[tuple(part.casefold() for part in parts)] = info
    found = [parts for parts in members if parts[-1] == GROUP_FILE.casefold()]
    if not found:
        raise LiveryZipError("zipNoLivery")
    if len(found) > 1:
        raise LiveryZipError("zipManyLiveries")
    parent = found[0][:-1]
    if len(parent) > 1:
        raise LiveryZipError("zipTooDeep")
    result = {}
    for name in (GROUP_FILE, "header", GROUP_THUMB):
        info = members.get((*parent, name.casefold()))
        if info is not None:
            if info.file_size > MAX_MEMBER_BYTES:
                raise LiveryZipError("zipUnreadable")
            result[name] = info
    return result


def _group_entry(header: dict[str, Any], acquired: str) -> dict[str, Any]:
    return {"title": header.get("title", ""), "creator": header.get("creator", ""), "date": header.get("date", ""),
            "car": "", "car_id": None, "acquired": acquired, "kind": "group"}


def read_group_zip_entry(path: Path) -> dict[str, Any]:
    """バイナルグループの ZIP 1 つを一覧の 1 件にする（目次と header だけを読む）。"""
    from vinyl_groups.header_file import parse_header_bytes
    try:
        stat = path.stat()
        with zipfile.ZipFile(path) as bundle:
            members = _group_members(bundle)
            header = parse_header_bytes(bundle.read(members["header"])) if "header" in members else {}
            folder = members[GROUP_FILE].filename.replace("\\", "/").rsplit("/", 1)[0] if "/" in members[GROUP_FILE].filename else ""
    except LiveryZipError:
        raise
    except Exception as exc:  # noqa: BLE001  壊れた ZIP・暗号化された ZIP
        raise LiveryZipError("zipUnreadable") from exc
    return {**_group_entry(header, _acquired_from([folder, path.name], stat.st_mtime)), "id": path.name}


def read_group_folder_entry(path: Path) -> dict[str, Any]:
    """バイナルグループのフォルダー（C_group がある）1 つを一覧の 1 件にする。"""
    from vinyl_groups.header_file import parse_header_file
    try:
        mtime = (path / GROUP_FILE).stat().st_mtime
    except OSError:
        mtime = 0.0
    import time
    return {**_group_entry(parse_header_file(path), time.strftime("%Y%m%d%H%M%S", time.localtime(mtime))), "id": path.name}


def is_group_source(value: Any) -> bool:
    """バイナルグループ（LayerGroup_* などの C_group があるフォルダーか、C_group だけの ZIP）か。"""
    text = str(value or "").strip()
    if not text:
        return False
    if is_zip(text):
        try:
            with zipfile.ZipFile(text) as bundle:
                return not any(Path(info.filename).name.casefold() == "c_livery" for info in bundle.infolist()) \
                    and bool(_group_members(bundle))
        except Exception:  # noqa: BLE001
            return False
    return is_group_folder(text)


def group_folder_for(value: Any) -> Path:
    """開くバイナルグループのフォルダー。ZIP と、名前が LayerGroup_* でないフォルダーは作業用のフォルダーへ写す。"""
    path = Path(str(value or ""))
    if not is_zip(path.name) and _GROUP.fullmatch(path.name) and is_group_folder(path):
        return path
    try:
        if is_zip(path.name):
            with zipfile.ZipFile(path) as bundle:
                files = {name: bundle.read(info) for name, info in _group_members(bundle).items()}
        else:
            files = {name: (path / name).read_bytes() for name in (GROUP_FILE, "header", GROUP_THUMB) if (path / name).is_file()}
    except LiveryZipError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise LiveryZipError("zipUnreadable") from exc
    if GROUP_FILE not in files:
        raise LiveryZipError("zipNoLivery")
    stamp = hashlib.sha256(files[GROUP_FILE]).hexdigest()[:16]
    root = extracted_groups_folder()
    folder = root / f"LayerGroup_zip-{stamp}"
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        partial = folder / (name + ".partial")
        partial.write_bytes(data)
        os.replace(partial, folder / name)
    os.utime(folder)
    old = sorted((item for item in root.iterdir() if _GROUP.fullmatch(item.name) and item != folder),
                 key=lambda item: item.stat().st_mtime, reverse=True)
    for item in old[KEEP_EXTRACTED - 1:]:
        shutil.rmtree(item, ignore_errors=True)
    return folder


def extracted_groups_folder() -> Path:
    return extracted_folder().parent / "zip-vinyl-groups"


def other_source(path: Any) -> str:
    """「ほかから開く...」で選んだファイルから、開く物（ZIP か、ペイントのフォルダー）の場所を決める。

    ZIP はそのまま。C_livery・header・bigThumb.webp を選んだら、それが入ったフォルダー。ほかは LiveryZipError("fileNoLivery")。
    """
    chosen = Path(str(path or ""))
    if is_zip(chosen.name):
        return str(chosen)
    if chosen.name.casefold() in ("c_livery", "header", THUMB_NAME.casefold()) and (chosen.parent / "C_livery").is_file():
        return str(chosen.parent)
    raise LiveryZipError("fileNoLivery")


def read_zip_thumb(path: Path) -> str:
    """ペイントの ZIP の縮小画像（bigThumb.webp）、バイナルグループの ZIP なら thumb.webp だけを読む。無い・読めなければ空。"""
    try:
        with zipfile.ZipFile(path) as bundle:
            try:
                info = _paint_members(bundle).get(THUMB_NAME)
            except LiveryZipError as exc:
                if exc.reason != "zipVinylGroup":
                    raise
                info = _group_members(bundle).get(GROUP_THUMB)
            return thumb_url(bundle.read(info)) if info is not None else ""
    except Exception:  # noqa: BLE001  縮小画像が無くても選べる
        return ""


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


# ---- 一覧から開いたときの並び（2026-12-26。Viewer の「前のペイント」「次のペイント」） ----
# 設定画面が、開いたときの絞り込みと並びの順のペイントの場所をファイルに書き、Viewer へファイルと何番目かを渡す
# （1,000 件を超えることがあり、起動の引数・受付の 1 通に入らないため）。ペイントそのものは書かない。
OPEN_ORDER_FORMAT = "lo4fh6.viewer-open-order.v1"
KEEP_OPEN_ORDERS = 8


def open_orders_folder() -> Path:
    return extracted_folder().parent / "open-orders"


def save_open_order(paths: list[str]) -> Path:
    """並びを書いて、そのファイルを返す（名前は中身の照合値。同じ並びなら書き直さない）。新しい KEEP_OPEN_ORDERS 件を残す。"""
    import json
    text = json.dumps({"format": OPEN_ORDER_FORMAT, "paths": [str(path) for path in paths]}, ensure_ascii=False)
    root = open_orders_folder()
    root.mkdir(parents=True, exist_ok=True)
    target = root / (hashlib.sha256(text.encode("utf-8")).hexdigest()[:24] + ".json")
    if target.is_file():
        os.utime(target)
    else:
        partial = target.with_suffix(f".{os.getpid()}.partial")
        partial.write_text(text, encoding="utf-8")
        os.replace(partial, target)
    old = sorted((item for item in root.glob("*.json") if item != target), key=lambda item: item.stat().st_mtime, reverse=True)
    for item in old[KEEP_OPEN_ORDERS - 1:]:
        item.unlink(missing_ok=True)
    return target


def load_open_order(path: Any) -> list[str]:
    """save_open_order が書いた並び。無い・形が違えば空（「前のペイント」「次のペイント」を出さない）。"""
    import json
    try:
        data = json.loads(Path(str(path)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    paths = data.get("paths") if isinstance(data, dict) and data.get("format") == OPEN_ORDER_FORMAT else None
    return paths if isinstance(paths, list) and all(isinstance(item, str) and item for item in paths) else []


def open_order_from_uri(uri: str) -> tuple[str, int]:
    """Organizer のレポートのリンクに付いた並び（order）を並びのファイルにして、(ファイル, 何番目か) を返す。無ければ ("", -1)。

    order は「件数.番号」。番号は、目録の件の順列を 1 つの数にした物（i 件目は、残りの件の何番目かを、残りの件数を底にして
    重ねる）を base64url にした物で、ブラウザーが渡せる長さ（約 2,000 字）に約 1,000 件の順番を収める。
    check は目録の並びの印で、レポートの後に目録が作り直されていたら使わない（ペイントは開く）。
    """
    import base64
    from urllib.parse import parse_qs, urlsplit
    from organizer_preview_handoff import load_manifest
    query = {key: values[0] for key, values in parse_qs(urlsplit(uri).query).items()}
    if not query.get("order"):
        return "", -1
    records = load_manifest(query["manifest"])["records"]
    ids = [str(record["record_id"]) for record in records]
    if hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()[:16] != query.get("check"):
        return "", -1
    length, _, text = query["order"].partition(".")
    count = int(length)
    if not 1 < count <= len(ids):
        return "", -1
    number = int.from_bytes(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)), "big")
    left = list(range(len(ids)))
    chosen = []
    for _ in range(count):
        number, place = divmod(number, len(left))
        chosen.append(left.pop(place))
    index = [ids[item] for item in chosen].index(query["record"])
    folders = [Path(str(records[item]["source"]["path"])) for item in chosen]
    paths = [str(folder.parent if folder.name.casefold() == "c_livery" else folder) for folder in folders]
    return str(save_open_order(paths)), index


LAST_OPENED_FORMAT = "lo4fh6.viewer-last-opened.v1"


def last_opened_file() -> Path:
    return extracted_folder().parent / "last-opened.json"


def save_last_opened(path: str) -> None:
    """一覧から開いた件のうち、今 Viewer に出ている物の場所（一覧の場所のまま）を書く（2026-12-26）。

    設定画面と Viewer は別のプロセスなので、Viewer が開き終えるたびに書き、一覧を開いている設定画面が読んで
    「最後に開いた」の印を合わせる。設定画面が無くても、書くだけで何も起きない。
    """
    import json
    import time
    target = last_opened_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(f".{os.getpid()}.partial")
    partial.write_text(json.dumps({"format": LAST_OPENED_FORMAT, "path": str(path), "at": time.time()}, ensure_ascii=False),
                       encoding="utf-8")
    for left in (3, 2, 1, 0):
        try:
            os.replace(partial, target)
            return
        except PermissionError:  # 設定画面がちょうど読んでいる
            if not left:
                partial.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def load_last_opened() -> tuple[str, float]:
    """save_last_opened が書いた場所と時刻。無い・読めない・形が違えば ("", 0.0)。"""
    import json
    try:
        data = json.loads(last_opened_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", 0.0
    if not isinstance(data, dict) or data.get("format") != LAST_OPENED_FORMAT:
        return "", 0.0
    path, at = data.get("path"), data.get("at")
    return (path, float(at)) if isinstance(path, str) and path and type(at) in (int, float) else ("", 0.0)


def open_source(value: Any) -> tuple[Path, int]:
    """一覧の 1 件（ペイントのフォルダーか ZIP）を、Viewer に渡せる (フォルダー, 車の番号) にする。開けなければ LiveryZipError。"""
    if needs_copy(value):
        return extract(value)
    folder = Path(str(value))
    match = _LIVERY.match(folder.name)
    if match is None or not (folder / "C_livery").is_file():
        raise LiveryZipError("zipNoLivery")
    return folder, int(match.group(1))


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
