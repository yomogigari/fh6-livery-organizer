"""バイナルグループを車に貼って見るための、仮のペイントを作る（2026-12-04）。

手元のペイント（C_livery）の中身を写し、末尾に「どの面に、どの図形を足すか」の記録を付けて、作業用のフォルダーに書く。
解読の入口がこの記録を読み、面の図形の後ろに足す（`fh_livery_preview_core.trial_shapes`）。それ以外は普段の
3D プレビューと同じ。保存のデータ（GameSave）は読むだけで、仮のペイントは FH6 で使うファイルではない。
"""
from __future__ import annotations

import math
import os
import re
import struct
import zlib
from pathlib import Path
from typing import Any

from fh_livery_preview_core.first_party_affine_bridge import _candidate_components, _render_matrix
from fh_livery_preview_core.native_affine_trial import Affine
from fh_livery_preview_core.source_envelope import unpack_source_bytes
from fh_livery_preview_core.trial_shapes import append_trial

from .group_file import FLAT_SECTION, decode_group_file
from .header_file import parse_header_file

CAR_ID_OFFSET = 0x10
# ページで選べる面（C_livery の面の名前 → 車のマスクの名前）
SECTIONS = {"Left": "left", "Right": "right", "Top": "top", "Front": "front", "Back": "back"}
# 上の面は車の長さの向きが横なので、前から見て正しい向きになるよう回す
SECTION_TURNS = {"Top": -90.0}
# 図形の元の大きさの半分（倍率 1 のとき）と、面に収めるときの余白
SHAPE_HALF_SIZE = 64.0
FIT_RATIO = 0.96
CELL = 8  # 塗れる部分を探すます目（画素）
# 左の面の輪郭から、窓の下端（前から 2 割の所のボンネットの高さ）と屋根（上から 1 割以内）を求める。屋根の両脇は外す
HOOD_COLUMN = 0.2
ROOF_DEPTH = 0.1
ROOF_SIDE = 0.2
_LIVERY = re.compile(r"Livery_(\d{4})_\d{14}")
_SHAPE_KEYS = ("type", "type_word", "type_word_hex", "color", "mask", "mask_source", "mask_group_depth",
               "group_depth", "is_raster_logo", "raster_id", "source_raw_type_word")


class OnCarError(ValueError):
    """貼って見られない（理由は reason。ページの文の鍵）。"""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def work_folder() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "Livery Organizer for FH6" / "VinylGroups" / "on-car"


# ---- 車とペイントの一覧 ----
def list_cars(save_root: Path, game_folder: Path, names: Any, *, index_cache: Path | None = None) -> list[dict[str, Any]]:
    """貼って見られる車（名前の順）と、その車の手元のペイント。"""
    from tools.livery.vehicle_assets import load_or_build_vehicle_asset_index
    index = load_or_build_vehicle_asset_index(game_folder, index_cache or work_folder() / "vehicle-index.json")
    paints: dict[int, list[dict[str, str]]] = {}
    for entry in os.scandir(save_root):
        match = _LIVERY.fullmatch(entry.name)
        if match and (Path(entry.path) / "C_livery").is_file():
            paints.setdefault(int(match.group(1)), []).append(
                {"id": entry.name, "title": parse_header_file(Path(entry.path))["title"]})
    cars = [{"id": car, "name": names.get(car) or asset.model_code,
             "paints": sorted(paints.get(car, []), key=lambda paint: paint["title"].casefold())}
            for car, asset in index.items()]
    return sorted(cars, key=lambda car: car["name"].casefold())


# ---- 位置と大きさ ----
def largest_area(pixels: Any, width: float, height: float) -> tuple[float, float, float, float] | None:
    """塗れる画素の中で、width : height の絵を一番大きく置ける四角（左・上・右・下の画素）。

    取っ手や細い隙間は無いものとして、小さなます目（CELL 画素）で探す。同じ大きさなら、面の中心に近い物にする。
    """
    import numpy as np
    rows, columns = pixels.shape[0] // CELL, pixels.shape[1] // CELL
    if not rows or not columns:
        return None
    cells = pixels[:rows * CELL, :columns * CELL].reshape(rows, CELL, columns, CELL).mean(axis=(1, 3)) >= 0.7
    best: tuple[float, float, tuple[int, int, int, int]] | None = None
    for top in range(rows):
        free = np.ones(columns, dtype=bool)
        for bottom in range(top, rows):
            free &= cells[bottom]
            edges = np.flatnonzero(np.diff(np.concatenate(([0], free.view(np.int8), [0]))))
            for left, right in zip(edges[::2].tolist(), edges[1::2].tolist()):
                scale = min((right - left) / width, (bottom + 1 - top) / height)
                away = abs(left + right - columns) / columns + abs(top + bottom + 1 - rows) / rows
                if best is None or (round(scale, 5), -away) > best[:2]:
                    best = (round(scale, 5), -away, (left, top, right, bottom + 1))
    return tuple(float(value * CELL) for value in best[2]) if best else None


def section_areas(asset: Any, bounds: tuple[float, float, float, float], rotation: float) -> dict[str, tuple[float, float, float, float]]:
    """車の面ごとの、絵（bounds を回した物）を一番大きく置ける所（中心の x・y と幅・高さ。図形の座標で、面の中心が 0, 0）。

    車のマスクは輪郭で、窓も塗れる所に入っている。窓を避けるため、左の面の輪郭から、ボンネットの高さ（窓の下端に近い）と
    屋根の範囲を求める。右の面は左の面の左右を反対にした物とする。
    """
    import numpy as np
    from tools.livery.render_contract import ATLAS_SIZE, _archive_masks, _projection_pixel_bounds
    masks = _archive_masks(asset)
    faces = {}
    for section in ("Left", "Top", "Front", "Back"):
        if SECTIONS[section] in masks:
            image, projection, _digest = masks[SECTIONS[section]]
            left, top, right, bottom = _projection_pixel_bounds(projection)
            # 画素の (0, 0) の、面の中心からの位置
            corner = (left - ATLAS_SIZE[0] / 2 - float(projection["xorigin"]), ATLAS_SIZE[1] / 2 - top - float(projection["yorigin"]))
            faces[section] = (np.asarray(image.convert("L"))[top:bottom, left:right] > 127, corner)
    if "Left" in faces:
        side, side_corner = faces["Left"]
        edge = np.where(side.any(axis=0), side.argmax(axis=0), side.shape[0])  # 列ごとの、輪郭の上の端
        belt = int(edge[int(side.shape[1] * HOOD_COLUMN)])
        roof = np.flatnonzero(edge <= side.shape[0] * ROOF_DEPTH)
        if 0 < belt < side.shape[0] * 0.8:
            side = side.copy()
            side[:belt + CELL] = False
            faces["Left"] = (side, side_corner)
        if "Top" in faces and len(roof):
            top_pixels, top_corner = faces["Top"]
            start, end = (int(value + side_corner[0] - top_corner[0]) for value in (roof[0], roof[-1]))
            inside = np.zeros_like(top_pixels)
            margin = int(top_pixels.shape[0] * ROOF_SIDE)
            inside[margin:-margin, max(0, start):max(0, end)] = True
            if (top_pixels & inside).any():
                faces["Top"] = (top_pixels & inside, top_corner)
    areas = {}
    for section, (pixels, (corner_x, corner_y)) in faces.items():
        found = largest_area(pixels, *_turned_size(bounds, rotation + SECTION_TURNS.get(section, 0.0)))
        if found is not None:
            column0, row0, column1, row1 = found
            areas[section] = (corner_x + (column0 + column1) / 2, corner_y - (row0 + row1) / 2, column1 - column0, row1 - row0)
    if "Left" in areas:
        x, y, width, height = areas["Left"]
        areas["Right"] = (-x, y, width, height)
    return areas


def group_bounds(shapes: list[dict[str, Any]]) -> tuple[float, float, float, float]:
    """切り抜きを除いた図形を囲む範囲（左・下・右・上）。"""
    boxes = []
    for shape in shapes:
        if shape["mask"] or not shape["color"][3]:
            continue
        a, b, c, d, x, y = _render_matrix(shape["data"])
        half_x, half_y = (abs(a) + abs(c)) * SHAPE_HALF_SIZE, (abs(b) + abs(d)) * SHAPE_HALF_SIZE
        boxes.append((x - half_x, y - half_y, x + half_x, y + half_y))
    if not boxes:
        raise OnCarError("no-shapes")
    return (min(box[0] for box in boxes), min(box[1] for box in boxes),
            max(box[2] for box in boxes), max(box[3] for box in boxes))


def _turned_size(bounds: tuple[float, float, float, float], rotation: float) -> tuple[float, float]:
    """絵を回したときの、囲む四角の幅と高さ。"""
    left, bottom, right, top = bounds
    cos, sin = abs(math.cos(math.radians(rotation))), abs(math.sin(math.radians(rotation)))
    return (max(cos * (right - left) + sin * (top - bottom), 1e-6), max(sin * (right - left) + cos * (top - bottom), 1e-6))


def fit_placement(bounds: tuple[float, float, float, float], area: tuple[float, float, float, float], *, scale: float = 1.0,
                  x: float = 0.0, y: float = 0.0, rotation: float = 0.0, mirror: bool = False) -> Affine:
    """塗れる部分（area）に収まる大きさを 1 として、scale 倍で置く変換。x・y は幅・高さに対する割合（中心からのずれ）。"""
    center_x, center_y, width, height = area
    left, bottom, right, top = bounds
    angle = math.radians(rotation)
    cos, sin, flip = math.cos(angle), math.sin(angle), -1.0 if mirror else 1.0
    group_width, group_height = _turned_size(bounds, rotation)
    factor = scale * FIT_RATIO * min(width / group_width, height / group_height)
    cos, sin = cos * factor, sin * factor
    turn = Affine(cos * flip, sin * flip, -sin, cos)
    middle_x, middle_y = turn.point((left + right) / 2, (bottom + top) / 2)
    return Affine(turn.a, turn.b, turn.c, turn.d, center_x + x * width - middle_x, center_y + y * height - middle_y)


def place_shape(shape: dict[str, Any], placement: Affine) -> dict[str, Any]:
    """バイナルグループの図形 1 つを、面の座標へ置いた形（解読したペイントの図形と同じ項目）にする。"""
    _matrix, components = _candidate_components(placement.then_local(Affine(*_render_matrix(shape["data"]))), FLAT_SECTION)
    return {**{key: shape[key] for key in _SHAPE_KEYS},
            "data": [*(float(value) for value in components), 1.0 if shape["mask"] else 0.0]}


def clean_options(value: Any) -> dict[str, Any]:
    """ページから来た値を、使える範囲の値だけにする。"""
    value = value if isinstance(value, dict) else {}

    def number(key: str, default: float, low: float, high: float) -> float:
        try:
            found = float(value.get(key, default))
        except (TypeError, ValueError):
            return default
        return min(high, max(low, found)) if math.isfinite(found) else default

    sections = [name for name in SECTIONS if name in (value.get("sections") or [])]
    if not sections:
        raise OnCarError("no-section")
    return {"sections": sections, "scale": number("size", 100, 5, 1000) / 100, "x": number("x", 0, -200, 200) / 100,
            "y": number("y", 0, -200, 200) / 100, "rotation": number("rotation", 0, -360, 360),
            "mirror_right": value.get("mirror_right") is True}


# ---- 仮のペイント ----
def _header_with_title(base: Path, title: str) -> bytes | None:
    """元のペイントの header の題名だけを替える（Viewer の見出しに、貼ったバイナルグループの題名を出すため）。"""
    try:
        data = (base / "header").read_bytes()
        old = struct.unpack_from("<I", data, 4)[0]
    except (OSError, struct.error):
        return None
    text = title.encode("utf-16le")
    return data[:4] + struct.pack("<I", len(text) // 2) + text + data[8 + old * 2:]


def write_trial_livery(base: Path, group: Path, asset: Any, options: dict[str, Any], *,
                       blank: bool, out_root: Path | None = None) -> Path:
    """仮のペイントのフォルダー（車ごとに 1 つ。次に貼ると書き換える）を作って返す。blank なら元のペイントの図形は使わない。"""
    shapes = decode_group_file(group).shapes
    bounds, car_id = group_bounds(shapes), asset.car_id
    areas = section_areas(asset, bounds, options["rotation"])
    added = {}
    for section in options["sections"]:
        if section in areas:
            # 左右の面で、同じ値なら車の前後の同じ向きに動かす
            x = -options["x"] if section == "Right" else options["x"]
            placement = fit_placement(bounds, areas[section], scale=options["scale"], x=x, y=options["y"],
                                      rotation=options["rotation"] + SECTION_TURNS.get(section, 0.0),
                                      mirror=options["mirror_right"] and section == "Right")
            added[section] = [place_shape(shape, placement) for shape in shapes]
    if not added:
        raise OnCarError("no-surfaces")
    payload = unpack_source_bytes((base / "C_livery").read_bytes())
    payload = payload[:CAR_ID_OFFSET] + struct.pack("<I", car_id) + payload[CAR_ID_OFFSET + 4:]
    body = append_trial(payload, {"blank": blank, "sections": added})
    packed = zlib.compress(body, 1)
    folder = (out_root or work_folder()) / f"Livery_{car_id:04d}_{0:014d}"
    folder.mkdir(parents=True, exist_ok=True)
    files = {"C_livery": struct.pack("<II", len(packed), len(body)) + packed,
             "header": _header_with_title(base, parse_header_file(group)["title"])}
    for name, data in files.items():
        if data is not None:
            partial = folder / (name + ".partial")
            partial.write_bytes(data)
            os.replace(partial, folder / name)
    return folder


def build(save_root: Path, game_folder: Path, group: Path, car_id: Any, base_id: Any, value: Any, *,
          index_cache: Path | None = None, out_root: Path | None = None) -> Path:
    """ページの選び（車・下地のペイント・面・大きさ）から、仮のペイントを作る。base_id が空なら無地の車に貼る。"""
    from tools.livery.vehicle_assets import load_or_build_vehicle_asset_index
    options = clean_options(value)
    asset = load_or_build_vehicle_asset_index(game_folder, index_cache or work_folder() / "vehicle-index.json").get(int(car_id))
    if asset is None:
        raise OnCarError("no-car")
    liveries = sorted(entry.name for entry in os.scandir(save_root)
                      if _LIVERY.fullmatch(entry.name) and (Path(entry.path) / "C_livery").is_file())
    same_car = [name for name in liveries if int(_LIVERY.fullmatch(name).group(1)) == asset.car_id]
    if base_id:
        if base_id not in same_car:
            raise OnCarError("no-base")
        base = str(base_id)
    elif liveries:
        # 無地の車：図形は使わないので、形の写し元はどのペイントでもよい（同じ車の物があれば、それを使う）
        base = (same_car or liveries)[0]
    else:
        raise OnCarError("no-base")
    return write_trial_livery(save_root / base, group, asset, options,
                              blank=not base_id, out_root=out_root)
