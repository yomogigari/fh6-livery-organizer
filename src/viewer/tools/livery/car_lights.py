"""車の灯火の光（Lights.bin・LightPresets.bin）と接地の陰（Textures/AO/ground_AO）を、ページへ渡す記録にする（2026-11-29）。

灯火（車の ZIP の Lights.bin。691 台すべて版 1）：
- 先頭の印 0xDEADBEEF と版、取り付け先（モデルの参照の文字列・骨の番号）の一覧、灯の一覧、LOD ごとの置き換えの一覧。
- 灯 1 つ：プリセットの ID（u32）・旗（u32）・取り付け先の番号（u32）・位置（4 つの float）・回り（四元数 x, y, z, w）・
  壊れたときの位置・回り（使わない）。位置・回りは車の座標（x は左が負、y は上、z は前）。灯の向きは、回りで +Z を回した
  向き（左右の灯が対称の向きになり、前照灯は少し下・尾灯は後ろを向くのを確かめた）。
- 旗は使わない（下位の数ビットの意味は前の作品の物で、FH6 では室内の灯にも同じビットが立つ。上位のビットは意味が不明）。

プリセット（車の ZIP の LightPresets.bin。印 LDFB、691 台すべて版 3）：
- 16 バイトの見出し（印・大きさ・版・数）、版 2 以上はプリセットの ID の表、続けてプリセットごとに（大きさ・数）と
  （番号 1 バイト・長さ 1 バイト・値）の並び。灯の ID がプリセットの ID に当たる（691 台すべてで見つかる）。
- 使う値：0x00 点けるか・0x01 種類（1 がスポット）・0x02 色（直線の RGB）・0x03 届く距離（m）・0x04 強さ・
  0x06 照らす角度（全角の度。前照灯 85、尾灯 160 等）。半影の角度（0x05）は照らす角度より大きい物・小さい物があり、
  意味が決まらないので使わない（縁の柔らかさはページの決まった値）。減衰の表の番号（0x07）・点く距離（0x08・0x09）・
  影の種類（0x0A）・投影の画像（0x0B）・光の輪（0x0C〜）は使わない。
- 種類がスポット（1）でないもの（2 室内の弱い光・3 遠くまでの弱い光・4 意味が不明の灯）、強さ・距離が 0 の物は
  床へ落とさない。後ろ向きの白い灯（後退灯。車庫では点いていない）も落とさない。

床へ落とす光は、同じ所（左右・前後）の同じ色の灯を 1 つにまとめる（強さを足し、位置・向き・角度は強さで重み付けした
平均、距離は最大）。ページは強い順に、画質の段ごとの数だけ使う（viewer.js の carLightPoolLimit）。

接地の陰（Textures/AO/ground_AO.swatchbin。692 台の ZIP すべてにある。BC4 の 1 チャンネル、白が陰なし）：
- 画像 1 枚は、車の 4 輪の中心の真ん中（前後・左右）を中心にした 10 m 四方の床に当たる（16 台で、画像の 4 つの
  タイヤの接地の黒い点の間隔と GameDB のホイールベースから 9.9〜10.15 m、中心のずれ 0.03 m 以下を確かめた）。
  画像の上（v=0）が車の前（+Z）、左（u=0）が車の左（-X）。
- 参考の作品に接地の陰の扱いは無い。原本の中にも ground_AO を参照する項目は無い（名前で使う物）。
"""
from __future__ import annotations

import hashlib
import math
import struct
import zipfile
from pathlib import Path
from typing import Any

SCHEMA = "lo4fh6.car-lights.v1"
LIGHTS_MEMBER = "lights.bin"
PRESETS_MEMBER = "lightpresets.bin"
GROUND_AO_MEMBER = "textures/ao/ground_ao.swatchbin"
GROUND_AO_SIZE_M = 10.0
LIGHTS_MAGIC = 0xDEADBEEF
PRESETS_MAGIC = 0x4246444C  # "LDFB"
SPOT = 1
# 読む値の番号
P_ENABLED, P_TYPE, P_COLOUR, P_RANGE, P_INTENSITY, P_CONE = 0x00, 0x01, 0x02, 0x03, 0x04, 0x06
# 渡す数の上限（ページの上限より多めに。強い順）
MAX_SOURCES = 12


class CarLightsError(ValueError):
    pass


def _string(data: bytes, offset: int) -> tuple[str, int]:
    length = struct.unpack_from("<I", data, offset)[0]
    if length > 4096:
        raise CarLightsError("Lights.bin の文字列の長さが不正")
    end = offset + 4 + length
    return data[offset + 4:end].decode("ascii", "replace"), end


def parse_lights(data: bytes) -> dict[str, Any]:
    """Lights.bin → {version, attachments: [参照], lights: [{preset_id, attachment, position, rotation}]}。"""
    offset = 0
    version = 0
    if len(data) >= 8 and struct.unpack_from("<I", data, 0)[0] == LIGHTS_MAGIC:
        version = struct.unpack_from("<I", data, 4)[0]
        offset = 8
    count = struct.unpack_from("<I", data, offset)[0]
    offset += 4
    if count > 4096:
        raise CarLightsError("Lights.bin の取り付け先の数が不正")
    attachments = []
    for _ in range(count):
        reference, offset = _string(data, offset)
        offset += 2  # 骨の番号（使わない）
        attachments.append(reference)
    count = struct.unpack_from("<I", data, offset)[0]
    offset += 4
    if count > 65536:
        raise CarLightsError("Lights.bin の灯の数が不正")
    lights = []
    for _ in range(count):
        preset_id, _flags, attachment = struct.unpack_from("<3I", data, offset)
        position = struct.unpack_from("<3f", data, offset + 12)
        rotation = struct.unpack_from("<4f", data, offset + 28)
        offset += 12 + 64
        if version >= 2:
            _name, offset = _string(data, offset)
        if version >= 3:
            offset += 16
        lights.append({"preset_id": preset_id, "attachment": attachment, "position": position, "rotation": rotation})
    return {"version": version, "attachments": attachments, "lights": lights}


def parse_presets(data: bytes) -> dict[int, dict[int, bytes]]:
    """LightPresets.bin → {プリセットの ID: {値の番号: 値のバイト列}}。版 2 より前（ID の表が無い）は空。"""
    magic, _size, version, count = struct.unpack_from("<4I", data, 0)
    if magic != PRESETS_MAGIC:
        raise CarLightsError("LightPresets.bin の印が違う")
    if version < 2 or count > 65536:
        return {}
    offset = 16
    ids = struct.unpack_from(f"<{count}I", data, offset)
    offset += 4 * count
    presets: dict[int, dict[int, bytes]] = {}
    for preset_id in ids:
        start = offset
        size, params = struct.unpack_from("<2I", data, offset)
        offset += 8
        values: dict[int, bytes] = {}
        for _ in range(params):
            key, length = data[offset], data[offset + 1]
            values[key] = bytes(data[offset + 2:offset + 2 + length])
            offset += 2 + length
        if size < 8 or start + size > len(data):
            raise CarLightsError("LightPresets.bin のプリセットの大きさが不正")
        offset = start + size
        presets[int(preset_id)] = values
    return presets


def _float(values: dict[int, bytes], key: int) -> float | None:
    value = values.get(key)
    if value is None or len(value) != 4:
        return None
    number = struct.unpack("<f", value)[0]
    return number if math.isfinite(number) else None


def _rotate_forward(rotation) -> tuple[float, float, float]:
    """四元数 (x, y, z, w) で +Z を回した向き。"""
    x, y, z, w = (float(v) for v in rotation)
    norm = math.sqrt(x * x + y * y + z * z + w * w)
    if not norm or not math.isfinite(norm):
        return (0.0, 0.0, 1.0)
    x, y, z, w = x / norm, y / norm, z / norm, w / norm
    return (2.0 * (x * z + w * y), 2.0 * (y * z - w * x), 1.0 - 2.0 * (x * x + y * y))


def _part(reference: str) -> str:
    name = reference.replace("\\", "/").rsplit("/", 1)[-1].casefold()
    for key, part in (("headlight", "head"), ("taillight", "tail"), ("tailight", "tail"), ("foglight", "fog"),
                      ("plate", "plate"), ("interior", "interior")):
        if key in name:
            return part
    return "other"


def light_sources(parsed: dict[str, Any], presets: dict[int, dict[int, bytes]]) -> list[dict[str, Any]]:
    """床へ落とすスポットの灯（同じ所の同じ色をまとめ、強い順）。"""
    groups: dict[tuple, dict[str, Any]] = {}
    attachments = parsed["attachments"]
    for light in parsed["lights"]:
        values = presets.get(int(light["preset_id"]))
        if not values:
            continue
        enabled = values.get(P_ENABLED, b"\x01")
        kind = values.get(P_TYPE)
        colour = values.get(P_COLOUR)
        intensity = _float(values, P_INTENSITY)
        distance = _float(values, P_RANGE)
        cone = _float(values, P_CONE)
        if (enabled[:1] == b"\x00" or kind is None or len(kind) != 4 or struct.unpack("<I", kind)[0] != SPOT
                or colour is None or len(colour) != 12 or not intensity or intensity <= 0 or not distance
                or distance <= 0 or cone is None or cone <= 0):
            continue
        rgb = struct.unpack("<3f", colour)
        if not all(math.isfinite(v) and v >= 0 for v in rgb) or max(rgb) <= 0:
            continue
        position = tuple(float(v) for v in light["position"])
        if not all(math.isfinite(v) for v in position):
            continue
        direction = _rotate_forward(light["rotation"])
        if direction[2] < 0 and min(rgb) >= 0.6 * max(rgb):
            # 後ろ向きの白い灯は後退灯（車庫で点いていない）。床へ落とさない
            continue
        side =0 if abs(position[0]) < 0.05 else (1 if position[0] > 0 else -1)
        key = (side, direction[2] >= 0, tuple(round(v / max(rgb), 1) for v in rgb))
        index = int(light["attachment"])
        part = _part(attachments[index]) if 0 <= index < len(attachments) else "other"
        group = groups.setdefault(key, {"weight": 0.0, "position": [0.0, 0.0, 0.0], "direction": [0.0, 0.0, 0.0],
                                        "cone": 0.0, "range": 0.0, "color": rgb, "parts": set(), "count": 0})
        group["weight"] += intensity
        for axis in range(3):
            group["position"][axis] += position[axis] * intensity
            group["direction"][axis] += direction[axis] * intensity
        group["cone"] += min(cone, 178.0) * intensity
        group["range"] = max(group["range"], distance)
        group["parts"].add(part)
        group["count"] += 1
    sources = []
    for group in groups.values():
        weight = group["weight"]
        direction = [v / weight for v in group["direction"]]
        length = math.sqrt(sum(v * v for v in direction)) or 1.0
        sources.append({
            "position": [round(v / weight, 4) for v in group["position"]],
            "direction": [round(v / length, 4) for v in direction],
            "color": [round(float(v), 4) for v in group["color"]],
            "intensity": round(weight, 3),
            "range": round(group["range"], 3),
            "cone_deg": round(group["cone"] / weight, 2),
            "parts": sorted(group["parts"]),
            "count": group["count"],
        })
    sources.sort(key=lambda row: -row["intensity"])
    return sources[:MAX_SOURCES]


def _ground_ao(archive: zipfile.ZipFile, archive_path: Path, index: dict[str, str]) -> dict[str, Any] | None:
    """接地の陰の画像の記録（{file, swatch, size_m}）。無い・渡せない形なら None。"""
    from . import swatch_passthrough

    member = index.get(GROUND_AO_MEMBER)
    if member is None:
        return None
    info = archive.getinfo(member)
    data = archive.read(info)
    sha = hashlib.sha256(data).hexdigest()
    reference = f"Game:/Media/cars/{archive_path.stem}/{member}"
    entry = swatch_passthrough.source_entry(data, reference, swatch_passthrough.zip_location(archive_path, info), sha)
    if entry is None:
        return None
    return {"file": f"{sha}-rgba.swatch", "swatch": swatch_passthrough.descriptor("rgba", [entry]),
            "size_m": GROUND_AO_SIZE_M}


def car_lights_contract(vehicle_archive: Path | str) -> dict[str, Any]:
    """目録に入れる car_lights（灯火の光と接地の陰）。読めない物は error に理由を残し、ほかは渡す。"""
    path = Path(vehicle_archive)
    result: dict[str, Any] = {"schema": SCHEMA, "lights": [], "ground_ao": None}
    errors = []
    with zipfile.ZipFile(path) as archive:
        index = {name.replace("\\", "/").casefold(): name for name in archive.namelist()}
        try:
            if LIGHTS_MEMBER in index and PRESETS_MEMBER in index:
                parsed = parse_lights(archive.read(index[LIGHTS_MEMBER]))
                presets = parse_presets(archive.read(index[PRESETS_MEMBER]))
                result["lights"] = light_sources(parsed, presets)
                result["light_count"] = len(parsed["lights"])
        except (CarLightsError, struct.error, IndexError, KeyError) as exc:
            errors.append(f"lights: {type(exc).__name__}: {exc}")
        try:
            result["ground_ao"] = _ground_ao(archive, path, index)
        except (KeyError, OSError, ValueError, zipfile.BadZipFile) as exc:
            errors.append(f"ground_ao: {type(exc).__name__}: {exc}")
    if errors:
        result["error"] = "; ".join(errors)
    return result


def ground_ao_swatches(car_lights: object) -> list[dict]:
    """car_lights にある、BC のまま渡す画像の記録（接地の陰）。サーバーが渡してよい原本に加える。"""
    ground = car_lights.get("ground_ao") if isinstance(car_lights, dict) else None
    desc = ground.get("swatch") if isinstance(ground, dict) else None
    return [desc] if isinstance(desc, dict) else []
