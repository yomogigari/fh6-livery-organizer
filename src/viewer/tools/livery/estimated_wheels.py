"""GameDB が無い（この車が入っていない）ときに、利用者のゲームのファイルから車輪の位置と大きさを推し量る（2026-12-04）。

- 位置：車体の組み立て（Carbin）のホイールの取り付け位置。ボディキットは、フェンダーの縁が標準より出た分だけ外へ出す。
- リム：ブレーキのローターの実際の大きさに、すき間を足して 1 インチ刻みに丸める。
- タイヤの高さ：ホイールベースと、リムからの 2 つの見積もりの平均。幅はローターの大きさから。
- 種類：一般的な道路用（利用者のゲームにある tire_road）。

求めた値を、今の車輪の処理が読む形（GameDB と同じ表の形の、その車 1 台分の小さなファイル）で利用者の PC に書く。
GameDB のデータは使わず、配布物にも含めない。
"""
from __future__ import annotations

import os
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

REVISION = 2
TIRE_MODEL = "Road"
INCH = 0.0254
ROTOR_CLEARANCE_M = 0.05  # ローターの外側に、キャリパーとホイールの厚みの分
SIDEWALL_M = 0.10
CAR_BODY = 2  # Carbin の部品の種類（車体）
OUTER_PARTS = (34, 35, 37)  # 前後のバンパー・サイドスカート
FLUSH_M = 0.03
ARCH_M = 0.42  # 車輪の中心からこの範囲を、フェンダーの縁と見る
DEFAULT_ROTOR_M = 0.15  # ローターの形が車の ZIP に無いとき


def folder() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "Livery Organizer for FH6" / "PreviewBridge" / "estimated-wheels"


def modelbin_points(payload: bytes) -> list[Any]:
    """ModelBin の部品ごとの頂点の位置（N×3）。"""
    import numpy as np
    from . import wheel_morph_internal as wm
    blobs = wm._parse_blobs(payload)
    indices = wm._parse_buffer(next(blob for blob in blobs if blob.tag == wm._TAG_INDB))
    layouts = [blob for blob in blobs if blob.tag in (wm._TAG_VLAY, wm._TAG_ILAY)]
    buffers = {int(blob.identifier): wm._parse_buffer(blob) for blob in blobs
               if blob.tag == wm._TAG_VERB and blob.identifier is not None}
    found = []
    for blob in blobs:
        if blob.tag != wm._TAG_MESH:
            continue
        mesh = wm._parse_mesh(blob)
        layout = wm._parse_layout(layouts[mesh.vertex_layout_index])
        position = next(item for item in layout if item.semantic == "POSITION")
        used = wm._read_indices(indices, mesh)
        first, count = int(used.min()), int(used.max()) - int(used.min()) + 1
        values = wm._vertex_array(blobs, buffers, mesh, position, first, count)
        points = wm._snorm16_array(values)[:, :3] if position.fmt == 13 else values.astype(np.float64)
        found.append(points * np.array(mesh.position_scale[:3]) + np.array(mesh.position_translate[:3]))
    return found


def modelbin_radius(payload: bytes) -> float:
    """円い部品（ローター）の、軸（X）から一番遠い頂点までの距離（m）。"""
    import numpy as np
    return max(float(np.hypot(points[:, 1], points[:, 2]).max()) for points in modelbin_points(payload))


def rotor_radius(bundle: zipfile.ZipFile) -> dict[str, float]:
    """前と後のブレーキのローターの半径（m）。"""
    found: dict[str, float] = {}
    for name in bundle.namelist():
        stem = name.replace("\\", "/").rsplit("/", 1)[-1].casefold()
        axle = "front" if "rotorlf" in stem or "rotorrf" in stem else "rear" if "rotorlr" in stem or "rotorrr" in stem else ""
        if not axle or axle in found or not stem.endswith(".modelbin"):
            continue
        try:
            radius = modelbin_radius(bundle.read(name))
        except Exception:  # noqa: BLE001  読めない形は使わない
            continue
        if 0.05 < radius < 0.35:
            found[axle] = radius
    return found


def read_carbin(raw: bytes) -> dict[str, Any]:
    """Carbin から、標準のホイールの取り付け位置 [(x, y, z)] と、部品の選択肢（bodies）・車体の形（models）を読む。"""
    from .independent_chassis import carbin_reader as cr
    reader = cr._Reader(raw)
    reader.h(), reader.take(16), reader.boolean(), reader.u(), reader.text(), reader.text(), reader.h()
    wheels: set[tuple[float, float, float]] = set()
    options: list[dict[str, Any]] = []
    models: list[tuple[str, tuple[float, ...], tuple[int, ...], int]] = []

    def keep(model: Any, chosen: tuple[int, ...] = ()) -> None:
        if "wheels" in model.path.casefold().replace("\\", "/").split("/")[:-1]:
            wheels.add(tuple(round(value, 4) for value in model.matrix[12:15]))
        if model.part_type_raw in (CAR_BODY, *OUTER_PARTS):
            models.append((model.path, model.matrix, chosen, model.part_type_raw))

    for group in range(reader.count(500)):
        reader.b()
        version, part_type = reader.h(), reader.u()
        for _ in range(reader.count(300)):
            keep(cr._model(reader, group, True, (), part_type))
        if version >= 2:
            reader.bounds()
    for group in range(reader.count(100)):
        version, part_type = reader.h(), reader.u()
        for _ in range(reader.count(100)):
            option_version = reader.h()
            reader.b()
            stock, option = reader.boolean(), reader.i()
            options.append({"part_type": "CarBody" if part_type == CAR_BODY else str(part_type), "id": option,
                            "body_id": reader.i(), "stock": stock})
            reader.boolean()
            if option_version < 3:
                for _ in range(reader.count(200)):
                    keep(cr._model(reader, group, True, (), part_type), (option,))
            if option_version >= 2:
                reader.bounds()
        if version >= 3:
            for _ in range(reader.count(500)):
                chosen = tuple(reader.i() for _ in range(reader.count(100)))
                keep(cr._model(reader, group, True, (), part_type), chosen)
    return {"wheels": sorted(wheels), "options": options, "models": models}


def wheel_centers(points: list[tuple[float, float, float]]) -> dict[str, list[float]] | None:
    """4 つの取り付け位置を角に分ける。4 輪でない車は None。"""
    if len(points) != 4:
        return None
    by_length = sorted(points, key=lambda point: point[2])
    centers = {}
    for axle, pair in (("rear", by_length[:2]), ("front", by_length[2:])):
        left, right = sorted(pair)
        if not left[0] < 0 < right[0]:
            return None
        centers[f"{axle}_left"], centers[f"{axle}_right"] = list(left), list(right)
    return centers


def fender_edges(points: Any, centers: dict[str, list[float]]) -> dict[str, float]:
    """前輪・後輪のまわりの、車体の一番外側までの距離（m）。"""
    import numpy as np
    edges = {}
    for axle in ("front", "rear"):
        _x, y, z = centers[f"{axle}_left"]
        near = (np.abs(points[:, 2] - z) < ARCH_M) & (points[:, 1] > y) & (points[:, 1] < y + ARCH_M)
        if near.any():
            edges[axle] = float(np.abs(points[near, 0]).max())
    return edges


def kit_shifts(carbin: dict[str, Any], centers: dict[str, list[float]], read: Any) -> dict[int, dict[str, float]]:
    """ボディキットの車体ごとに、車輪を外へ出す量（m）{車体: {"front", "rear"}}。フェンダーの縁が標準より出た分。

    read は、Carbin に書かれた形の場所から中身を返す関数（読めなければ None）。
    """
    import numpy as np
    from .vehicle_assets import car_body_families
    bodies = {option["id"]: option["stock"] for option in carbin["options"] if option["part_type"] == "CarBody"}
    if len(bodies) < 2 or sum(bodies.values()) != 1:
        return {}
    families = car_body_families(carbin["options"])
    cache: dict[str, list[Any]] = {}
    edges: dict[int, dict[str, float]] = {}
    for body in bodies:
        # この車体の、標準のバンパー・サイドスカート（フェンダーが付いていることがある）
        parts = {(option["part_type"], option["id"]) for option in carbin["options"]
                 if option["stock"] and option["body_id"] == families.get(body)}
        widest: dict[str, float] = {}
        for path, matrix, chosen, part_type in carbin["models"]:
            if part_type == CAR_BODY:
                # 全部の車体に共通の形は、外側の形（車体・フェンダー）だけを読む
                stem = path.replace("\\", "/").rsplit("/", 1)[-1].casefold()
                common = not chosen or set(bodies) <= set(chosen)
                if (chosen and body not in chosen) or (common and not stem.startswith(("body_", "body.", "fender", "quarter"))):
                    continue
            elif not any((str(part_type), option) in parts for option in chosen):
                continue
            if path not in cache:
                payload = read(path)
                try:
                    cache[path] = modelbin_points(payload) if payload else []
                except Exception:  # noqa: BLE001  読めない形は使わない
                    cache[path] = []
            transform = np.array(matrix).reshape(4, 4)
            for points in cache[path]:
                for axle, edge in fender_edges(points @ transform[:3, :3] + transform[3, :3], centers).items():
                    widest[axle] = max(widest.get(axle, 0.0), edge)
        edges[body] = widest
    stock = edges[next(body for body, is_stock in bodies.items() if is_stock)]
    shifts = {}
    for body, widest in edges.items():
        if bodies[body] or body not in families:
            continue
        wider = {axle: widest.get(axle, 0.0) - stock.get(axle, 9.0) for axle in ("front", "rear")}
        # 広がったキットは、車輪をフェンダーの縁いっぱいまで出す
        shifts[families[body]] = {axle: min(value + FLUSH_M, 0.25) if value > 0.01 else 0.0 for axle, value in wider.items()}
    return shifts


def estimate(asset: Any) -> dict[str, Any] | None:
    """車輪の位置と大きさ。4 輪でない車・読めない車は None。"""
    with zipfile.ZipFile(asset.archive_path) as bundle:
        name = next((item for item in bundle.namelist() if item.casefold().endswith(".carbin")), None)
        if name is None:
            return None
        carbin = read_carbin(bundle.read(name))
        centers = wheel_centers(carbin["wheels"])
        if centers is None:
            return None
        rotors = rotor_radius(bundle)
        names = {item.replace("\\", "/").casefold(): item for item in bundle.namelist()}

        def read(path: str) -> bytes | None:
            parts = path.replace("\\", "/").casefold().split(f"/{asset.model_code.casefold()}/", 1)
            entry = names.get(parts[-1]) if len(parts) == 2 else None
            return bundle.read(entry) if entry else None

        kits = kit_shifts(carbin, centers, read)
    rotor = max(rotors.values(), default=DEFAULT_ROTOR_M)
    front_rotor = rotors.get("front", rotor)
    rim_inches = round((rotor + ROTOR_CLEARANCE_M) * 2 / INCH)
    rim = rim_inches * INCH / 2
    wheelbase = centers["front_left"][2] - centers["rear_left"][2]
    radius = (wheelbase * 0.12 + 0.01 + rim + SIDEWALL_M) / 2
    width = min(0.36, max(0.15, front_rotor * 1.4))
    return {"centers": centers, "rim_inches": rim_inches, "tire_radius": max(rim + 0.03, min(radius, 0.55)),
            "width_mm": {"front": round(width * 200) * 5, "rear": round(min(0.40, width * 1.1) * 200) * 5},
            "kits": kits}


def write_database(path: Path, car_id: int, media_name: str, wheels: dict[str, Any]) -> None:
    """求めた値を、車輪の処理が読む表の形で書く（fh6_gamedb.read_stock_wheel_rows と同じ表と列）。"""
    centers, width, inches = wheels["centers"], wheels["width_mm"], wheels["rim_inches"]
    aspect = {axle: (wheels["tire_radius"] - inches * INCH / 2) / (width[axle] / 1000) * 100 for axle in width}
    axles = {}
    for axle in ("front", "rear"):
        left, right = centers[f"{axle}_left"], centers[f"{axle}_right"]
        axles[axle] = {"track": abs(left[0] - right[0]), "y": (left[1] + right[1]) / 2, "z": (left[2] + right[2]) / 2}
    tables: dict[str, list[dict[str, Any]]] = {
        "Data_Car": [{"Id": car_id, "MediaName": media_name, "FrontTireWidthMM": width["front"],
                      "FrontTireAspect": aspect["front"], "FrontWheelDiameterIN": inches, "RearTireWidthMM": width["rear"],
                      "RearTireAspect": aspect["rear"], "RearWheelDiameterIN": inches}],
        "List_UpgradeTireCompound": [{"Ordinal": car_id, "IsStock": 1, "TireModelName": TIRE_MODEL}],
        "List_UpgradeCarBody": [], "Data_CarBody": []}
    for body, shift in {car_id * 1000: {"front": 0.0, "rear": 0.0}, **wheels["kits"]}.items():
        tables["List_UpgradeCarBody"].append({"Ordinal": car_id, "CarBodyID": body})
        tables["Data_CarBody"].append({
            "Id": body, "ModelWheelbase": axles["front"]["z"] - axles["rear"]["z"],
            "ModelFrontTrackOuter": axles["front"]["track"] + shift["front"] * 2,
            "ModelRearTrackOuter": axles["rear"]["track"] + shift["rear"] * 2,
            "ModelFrontStockRideHeight": wheels["tire_radius"] - axles["front"]["y"],
            "ModelRearStockRideHeight": wheels["tire_radius"] - axles["rear"]["y"],
            "BottomCenterWheelbasePosx": 0.0, "BottomCenterWheelbasePosy": 0.0,
            "BottomCenterWheelbasePosZ": -(axles["front"]["z"] + axles["rear"]["z"]) / 2})
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.partial")
    partial.unlink(missing_ok=True)
    connection = sqlite3.connect(partial)
    try:
        for table, rows in tables.items():
            connection.execute(f"create table {table} ({', '.join(rows[0])})")
            connection.executemany(f"insert into {table} values ({','.join('?' * len(rows[0]))})",
                                   [tuple(row.values()) for row in rows])
        connection.commit()
    finally:
        connection.close()
    os.replace(partial, path)


def _given_up(path: Path) -> Path:
    return path.with_suffix(".unusable")


def give_up(path: Path) -> None:
    """推し量った値で車輪を作れなかった車に印を付ける（次からは簡易の車輪）。"""
    _given_up(path).write_bytes(b"")


def database_for(asset: Any) -> Path | None:
    """この車の推し量った値のファイル（車の ZIP が同じ間は使い回す）。求められない車は None。"""
    path = folder() / f"car-{asset.car_id}-{asset.archive_size}-{asset.archive_mtime_ns}-r{REVISION}.sqlite"
    if _given_up(path).exists():
        return None
    if not path.is_file():
        wheels = estimate(asset)
        if wheels is None:
            return None
        write_database(path, asset.car_id, asset.model_code, wheels)
        for old in path.parent.glob(f"car-{asset.car_id}-*.sqlite"):
            if old != path:
                old.unlink(missing_ok=True)
    return path
