"""ホイールの大きさ（前後のリムの径・タイヤの幅）の選択肢と、選んだ値を車輪の組み立てに入れる処理（2026-12-06）。

選べる値の出どころ：
- 原本の車の ZIP・Carbin・_library には、リムの径・タイヤの幅の選択肢が無い（Carbin のアップグレードの部品の種類は
  2・9・34〜37・40・41 だけ。2026-12-06 に全 707 車の Carbin で確かめた）。
- ゲームの中で選べる値は GameDB の表にある：リムの径は List_UpgradeRimSizeFront / Rear（Ordinal が Car ID、
  FrontWheelDiameter / RearWheelDiameter がインチ）、タイヤの幅は List_UpgradeCarBodyTireWidthFront / Rear
  （CarBodyId ごと、FrontTireWidth / RearTireWidth が mm）。どちらも IsStock の行が 1 つで、Data_Car の標準の値と同じ。
- GameDB が無い・使わない・この車が入っていない（推し量った車輪の小さな表を含む）ときは、選択肢を返さない
  （推測で値を埋めず、画面では選べなくする）。

選んだ値の形：
- タイヤの外径は標準のまま（車輪の中心・フェンダーとの隙間・車高を変えない）。リムを大きくすると扁平を下げ、
  幅を変えたときも外径が変わらない扁平にする。
- 形は今までの処理で作る：ホイールは wheel_morph_internal（径と幅の Morph の重み）、タイヤは source_tire_*
  （ビードの径・外径・幅）。どちらも組み立ての wheel_dimensions を読むので、ここではその値だけを変える。
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

INCH_M = 0.0254
# 選択の文字列（URL・依頼・設定の受け渡しに使う）。並びは決まった順、標準の値は書かない
KEYS = ("front_rim", "rear_rim", "front_width", "rear_width")
_VALUE = re.compile(r"^(front_rim|rear_rim|front_width|rear_width):(\d{1,4})$")
# 外径を保ったときに残す、タイヤの側面の最小の高さ（m）。リムがタイヤの外径に近すぎる組は作らない
MIN_SIDEWALL_M = 0.02


class WheelSizeChoiceError(ValueError):
    """選んだ大きさが、この車の選択肢に無い・組み立てられない。"""


def parse(text: Any) -> dict[str, int]:
    """選択の文字列（例 "front_rim:18,rear_width:245"）を {鍵: 値}。空・読めない物は空の辞書。"""
    if not isinstance(text, str) or not text.strip():
        return {}
    found: dict[str, int] = {}
    for item in text.split(","):
        match = _VALUE.match(item.strip())
        if match is None:
            raise WheelSizeChoiceError(f"ホイールの大きさの指定が読めません: {item.strip()[:40]}")
        found[match.group(1)] = int(match.group(2))
    return found


def canonical(sizes: dict[str, int]) -> str:
    """{鍵: 値} を決まった順の文字列にする（同じ選択なら同じ文字列。空なら空）。"""
    return ",".join(f"{key}:{int(sizes[key])}" for key in KEYS if sizes.get(key) is not None)


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {str(row[0]).casefold() for row in connection.execute("select name from sqlite_master where type='table'")}


def read_options(database: Path | str | None, car_id: int, bodies: list[int]) -> dict[str, Any] | None:
    """この車の選べる値。GameDB が無い・表が無い・この車の行が無いときは None。

    戻り値：{"rim_in": {"front": [..], "rear": [..]}, "stock_rim_in": {"front", "rear"},
             "width_mm_by_body": {"<CarBodyID>": {"front": [..], "rear": [..], "stock": {"front", "rear"}}}}
    """
    if database is None:
        return None
    path = Path(database)
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
            tables = _tables(connection)
            wanted = {"list_upgraderimsizefront", "list_upgraderimsizerear",
                      "list_upgradecarbodytirewidthfront", "list_upgradecarbodytirewidthrear"}
            if not wanted <= tables:
                return None
            rims: dict[str, list[int]] = {}
            stock_rim: dict[str, int] = {}
            for axle, table, column in (("front", "List_UpgradeRimSizeFront", "FrontWheelDiameter"),
                                        ("rear", "List_UpgradeRimSizeRear", "RearWheelDiameter")):
                rows = connection.execute(f"select {column}, IsStock from {table} where Ordinal=?", (int(car_id),)).fetchall()
                values = sorted({int(value) for value, _stock in rows if isinstance(value, (int, float)) and value > 0})
                stocks = [int(value) for value, stock in rows if stock == 1 and isinstance(value, (int, float)) and value > 0]
                if not values or len(stocks) != 1:
                    return None
                rims[axle], stock_rim[axle] = values, stocks[0]
            widths: dict[str, dict[str, Any]] = {}
            for body in sorted({int(body) for body in bodies}):
                entry: dict[str, Any] = {"stock": {}}
                for axle, table, column in (("front", "List_UpgradeCarBodyTireWidthFront", "FrontTireWidth"),
                                            ("rear", "List_UpgradeCarBodyTireWidthRear", "RearTireWidth")):
                    rows = connection.execute(f"select {column}, IsStock from {table} where CarBodyId=?", (body,)).fetchall()
                    values = sorted({int(value) for value, _stock in rows if isinstance(value, (int, float)) and value > 0})
                    stocks = [int(value) for value, stock in rows if stock == 1 and isinstance(value, (int, float)) and value > 0]
                    if values and len(stocks) == 1:
                        entry[axle], entry["stock"][axle] = values, stocks[0]
                if "front" in entry and "rear" in entry:
                    widths[str(body)] = entry
    except sqlite3.Error:
        return None
    return {"rim_in": rims, "stock_rim_in": stock_rim, "width_mm_by_body": widths}


def selectable(options: dict[str, Any] | None) -> bool:
    """選べる値が 1 つでもあるか（標準のほかに選べる値がある軸があるか）。"""
    if not options:
        return False
    if any(len(values) > 1 for values in options["rim_in"].values()):
        return True
    return any(len(body.get(axle) or []) > 1 for body in options["width_mm_by_body"].values() for axle in ("front", "rear"))


def validated(sizes: dict[str, int], options: dict[str, Any] | None) -> tuple[dict[str, int], list[str]]:
    """選択肢にある値だけを残す（無い値は理由を返して外す）。リムの径が標準と同じなら外す（標準のままと同じ）。

    タイヤの幅は、この車のどれかの車体（ボディキット）で選べる値なら残す（キットの切り替えはページの中で行い、
    準備し直さないため）。標準の車体の幅と同じ値でも残す：キットを選んでいるときは、ページがキットの標準の幅へ
    広げる処理を、選んだ幅の軸では行わない（明示した幅を使う）ため。
    """
    kept: dict[str, int] = {}
    dropped: list[str] = []
    if not sizes:
        return kept, dropped
    if not options:
        return kept, [f"{key}:{value}（この車は選べません）" for key, value in sizes.items()]
    for key, value in sizes.items():
        axle, kind = key.split("_")
        if kind == "rim":
            allowed = set(options["rim_in"].get(axle) or [])
            if int(value) == int(options["stock_rim_in"].get(axle) or 0):
                continue
        else:
            allowed = {width for body in options["width_mm_by_body"].values() for width in (body.get(axle) or [])}
        if int(value) in allowed:
            kept[key] = int(value)
        else:
            dropped.append(f"{key}:{value}")
    return kept, dropped


def apply(assembly: dict[str, Any], sizes: dict[str, int]) -> dict[str, Any]:
    """組み立て（fh6_gamedb.assembly_from_row の形）に選んだ大きさを入れた写しを返す。sizes が空なら写しだけ。

    外径（tire_radius）は変えない。リムの半径・幅・扁平・径を変える。組み立てられない組は WheelSizeChoiceError。
    """
    result = dict(assembly)
    if not sizes:
        return result
    dimensions = {name: dict(value) for name, value in (assembly.get("wheel_dimensions") or {}).items()}
    for name, value in dimensions.items():
        axle = name.split("_")[0]
        if axle == "middle":
            axle = "rear"
        diameter = sizes.get(f"{axle}_rim")
        width_mm = sizes.get(f"{axle}_width")
        if diameter is None and width_mm is None:
            continue
        outer = float(value["tire_radius"])
        if diameter is not None:
            value["wheel_diameter_in"] = float(diameter)
            value["rim_radius"] = float(diameter) * INCH_M / 2.0
        if width_mm is not None:
            value["tire_width"] = float(width_mm) / 1000.0
        if outer - float(value["rim_radius"]) < MIN_SIDEWALL_M:
            raise WheelSizeChoiceError(
                f"{axle} のリム {value['wheel_diameter_in']} インチは、タイヤの外径 {outer * 2 / INCH_M:.1f} インチに対して大きすぎます")
        value["tire_aspect"] = (outer - float(value["rim_radius"])) / float(value["tire_width"]) * 100.0
    result["wheel_dimensions"] = dimensions
    # 古い読み手のための前後の大きいほうの値（assembly_from_row と同じ）
    if dimensions:
        result["tire_width"] = max(float(item["tire_width"]) for item in dimensions.values())
        result["rim_radius"] = max(float(item["rim_radius"]) for item in dimensions.values())
    return result


def contract_block(options: dict[str, Any] | None, applied: dict[str, int], *, dropped: list[str] | None = None,
                   reason: str = "") -> dict[str, Any]:
    """目録に入れる「ホイールの大きさ」の記録（ページが選ぶ欄を作る）。"""
    block: dict[str, Any] = {
        "format": "lo4fh6_wheel_size_choices_v1",
        "selectable": selectable(options),
        "applied": dict(applied),
        "applied_text": canonical(applied),
        "keeps_outer_diameter": True,
    }
    if options:
        block["options"] = options
    if dropped:
        block["dropped"] = list(dropped)
    if reason:
        block["unavailable_reason"] = reason
    return block
