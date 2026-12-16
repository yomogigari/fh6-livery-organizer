"""ペイント無しで車を見る（2026-12-08）：地の塗装の色・仕上げだけの、模様の無いペイントを作って、ふつうの道で開く。

準備・表示はペイント付きと同じ道を通す（並べる窓・6 方向の保存・開け閉め・運転席・ボディキット・部品の選択も同じ）。
ここでは、模様の層が 0 の C_livery（FH6 の vlrc の 2 版）と、題名だけの header を作業用のフォルダーに書く。

C_livery の作り（読む側 fh_livery_preview_core の parser・gyvl・yrvl と同じ並び。値の決め方は手持ちのペイントの
先頭の値と揃えた。持ち主の印は 0）：
- vlrc の頭（0x33 バイト）：版 2・車の番号・yrvl の印・gyvl の長さ。
- gyvl：11 の面ごとに、子の無い根のグループ（23 バイト：位置・大きさ・回転・印 0・子の数 0・状態 0）。
- yrvl：面ごとの層の数（すべて 0）、ペイントの記録（27 バイト）× 塗る場所の数、面の参照 0 件、終わりの印。
ペイントの記録（2026-12-09 に、ゲームの塗る場所と手持ちの 1,104 件のペイントの記録で調べて直した）：
- 独自の色（黒・赤・白・銀と、工場出荷色の見本の色を別の仕上げで塗る物）は、ゲームの「ボディをペイント」と同じく、
  GAME_BODY_GROUPS（Body・Hood・Mirror・Wing と、その 2 色目・3 色目、ウイングの 3 つ、その他 1〜10）に同じ色・
  仕上げを書く。手持ちのペイントでも、独自の色の Body_SecondaryColor の 804 件のうち 777 件が Body と同じ値。
- 工場出荷色の仕上げは、その工場出荷色の全部の項目のスロット（Body_SecondaryColor・Stripes・Trim1・Wheel1 等）に
  メーカー指定色の選択番号を書く。手持ちのメーカー指定色のペイント 198 件のうち 150 件が、この組と同じ（違う 48 件は、
  ミラー等を後から別の色にした物）。描き方は今の manufacturer_selector（塗る場所ごとに工場出荷色の項目を引く）。
- 2 色目（ゲームの言葉で「ボディ 2」＝ Body_SecondaryColor。ボンネット・ミラー・ウイングの 2 色目も同じにする）・
  リム（Rims・Rims2・Rims3・RimsInner・RimsLip の前後 10 か所）・ブレーキ（Brakes＝キャリパー）は、色を選べる
  （PART_KEYS）。既定の "auto" は、2 色目はボディに合わせ（工場出荷色の仕上げなら工場出荷色どおり）、リム・ブレーキは
  記録を書かない（原本の材質のまま＝工場出荷のまま。ゲームのリム・ブレーキはメーカー指定色を選べず「元に戻す」だけ）。
- ストライプ（Stripes・Stripes0〜9）は選べない。ゲームの塗る場所の一覧に無く、手持ちのペイントの記録でも独自の色の
  記録が 1 件も無い（メーカー指定色の 248 件だけ）。工場出荷色の項目の材質（ステッカーの板・車種の模様）として出る物で、
  利用者が描くストライプはバイナルの模様（ペイントの層）である。工場出荷色の仕上げでは、上の組に入る。
外側の入れ物は、8 バイトの長さ（圧縮後・元）と zlib の本文（fh_livery_preview_core.source_envelope と同じ形）。

仕上げの名前はゲームの言葉（文字列の表 List_LiveryMaterials の IDS_DisplayName_<仕上げの番号>）を使う。読めないときは
短い Viewer の言葉。色の名前（黒・赤・白）は Viewer の言葉。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import unicodedata
import zlib
from pathlib import Path
from typing import Any

SIDECAR_NAME = "lo4fh6-plain-paint.json"
SIDECAR_FORMAT = "lo4fh6.plain-paint.v1"
KEEP_FOLDERS = 20

# 地の塗装の色（sRGB）。画面の名前は locales の plain_paint.color.<鍵>（設定画面は viewer_gui の台本）。
COLORS: dict[str, tuple[int, int, int]] = {
    "black": (0x10, 0x10, 0x10),
    "red": (0xB4, 0x10, 0x14),
    "white": (0xF2, 0xF2, 0xF2),
    "silver": (0xB8, 0xBC, 0xC0),
}
# 車の工場出荷色（ManufacturerColors.bin の選択番号 N）は "factory:N"。ゲームに色の名前の表は無い（文字列の表・GameDB を
# 探した。2026-12-08）ので、画面は「工場出荷色 N+1」と色の見本を出す。
FACTORY_PREFIX = "factory:"
# 仕上げ（GameDB・文字列の表の仕上げの番号）。1＝光沢（NormalPaint）、4＝メタルフレーク（MetallicPaint、色の入力 2：
# ベースカラー・フレークカラー）、7＝カーボンファイバー (ツヤ有り)（CarbonFiberPolished、色の入力 1：ティント）。
FINISHES: dict[str, int] = {"gloss": 1, "metallic": 4, "carbon": 7}
# 工場出荷色の仕上げ：記録にメーカー指定色の選択番号を書き、色・材質（仕上げ）とも工場出荷色の記録どおりにする
# （ゲームでメーカー指定色を選んだときと同じ記録の形。今の描き方は _resolve_renderer_base_paint の manufacturer_selector）。
FACTORY_FINISH = "factory"
FINISH_KEYS = (FACTORY_FINISH, *FINISHES)
# 元のペイント（2026-12-08）：ペイント付きで開いた車を、ペイント無しに切り替える前のペイント。3D の画面の欄の最初の選択で、
# ペイント無しにした後に選ぶと元のペイントへ戻る（控えの original_source）。色・仕上げとも同じ鍵を使う。
ORIGINAL = "original"
# 文字列の表が読めないときの名前（工場出荷色の仕上げはゲームの言葉が無いので Viewer の言葉）
FALLBACK_FINISH_NAMES = {
    "ja": {FACTORY_FINISH: "工場出荷色の仕上げ", "gloss": "光沢", "metallic": "メタリック", "carbon": "カーボン",
           ORIGINAL: "元のペイント"},
    "en": {FACTORY_FINISH: "Factory finish", "gloss": "Gloss", "metallic": "Metallic", "carbon": "Carbon",
           ORIGINAL: "Original paint"},
}
TITLE_SUFFIX = {"ja": "（ペイント無し）", "en": " (no livery)"}
# 車体の色で塗る塗る場所（ManufacturerColors の先頭の項目のスロット。manufacturer_colors.slot_entry の説明）
BODY_PAINT_GROUPS = ("Body", "Hood", "Mirror", "Wing")
# ゲームの「ボディをペイント」で塗る塗る場所（ゲームの塗る場所の表の先頭の組と同じ。2026-12-09）。Body0〜Body9 は
# 「その他 1〜10」。記録の識別子は名前の FNV-1a 64（named_paint_groups）で、手持ちのペイントの記録と全部一致した。
GAME_BODY_GROUPS = ("Body", *(f"Body{index}" for index in range(10)), "p_WingEndPlates", "p_WingStruts", "p_WingPlane",
                    "Mirror", "Mirror_SecondaryColor", "Mirror_TertiaryColor", "Body_SecondaryColor",
                    "Body_TertiaryColor", "Hood", "Hood_SecondaryColor", "Hood_TertiaryColor", "Wing",
                    "Wing_SecondaryColor", "Wing_TertiaryColor")
# 塗っていないウイングの部品（u_WingEndPlates・u_WingPlane・u_WingStruts。ゲームの「ウィング」の組で p_Wing* と一緒に
# 塗る）。車によって、この塗る場所に結び付いた塗装の部品がある（4162 の大きなウイング）。記録が無いと、部品ごとの仕上げ
# （2 色目等）の道が「記録の無い塗装の部品がある」として全部止まり、車体の地の色だけで描かれる。今までも車体の地の色で
# 描かれていた部品なので、車体と同じ色で塗る（工場出荷色の仕上げでは、工場出荷色の項目に無いので見本の色の光沢）。
UNPAINTED_WING_GROUPS = ("u_WingEndPlates", "u_WingPlane", "u_WingStruts")
# 2 色目（ゲームの「ボディ 2」は Body_SecondaryColor。ボンネット・ミラー・ウイングの 2 色目も一緒に塗る）
SECONDARY_GROUPS = ("Body_SecondaryColor", "Hood_SecondaryColor", "Mirror_SecondaryColor", "Wing_SecondaryColor")
# リム（ゲームの「リム」＝前後の Rims・Rims2・Rims3・RimsInner・RimsLip。記録の識別子は wheel_paint_records の
# FrontWheelPaint1〜5・RearWheelPaint1〜5 と同じ値）とブレーキ（キャリパー）
RIM_GROUPS = tuple(f"{base}_{side}" for side in ("Front", "Rear")
                   for base in ("Rims", "Rims2", "Rims3", "RimsInner", "RimsLip"))
BRAKE_GROUPS = ("Brakes",)
# 2 色目・リム・ブレーキの選択（鍵 → 塗る場所）。値は AUTO か PART_COLORS。画面の名前は locales の plain_paint.part.<鍵>
AUTO = "auto"
PART_KEYS = {"secondary": SECONDARY_GROUPS, "wheel": RIM_GROUPS, "caliper": BRAKE_GROUPS}
PART_COLORS = ("black", "red", "white", "silver")
# リム・ブレーキの仕上げ（光沢。ページのホイール・キャリパーは記録の色だけを使う）
_PART_FINISH = "gloss"

# 純正のペイント（2026-12-13）：最初から純正のペイントが付いている車（工場出荷色の材質が車種の BaseLivery 等）は、
# 工場出荷色の仕上げで純正のペイント（地の模様・板）を描く。利用者が外すと（"off"）素の色で描く。既定は "on"。
STOCK_LIVERY_ON = "on"
STOCK_LIVERY_OFF = "off"
STOCK_LIVERY_VALUES = (STOCK_LIVERY_ON, STOCK_LIVERY_OFF)
# 純正のペイントの材質でない、汎用の模様の材質（ステッカーだけを載せる livery_sticker 等。画像を持たない）
_GENERIC_LIVERY_MATERIALS = ("livery_sticker", "livery_custom", "livery_transmissive")

_SURFACE_COUNT = 11
_VLRC_HEADER_SIZE = 0x33
_RECORD_VALUE_TYPE = 2
_CUSTOM_SELECTOR = 0xFFFFFFFF
_MAX_FACTORY_SELECTOR = 255


class PlainPaintError(ValueError):
    """ペイント無しの指定が正しくない（reason は画面の文の鍵）。"""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def work_root() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "Livery Organizer for FH6" / "PreviewBridge" / "plain-paint"


def factory_selector(color: Any) -> int | None:
    """"factory:N" なら N、ほかは None。"""
    text = str(color or "")
    if not text.startswith(FACTORY_PREFIX):
        return None
    number = text[len(FACTORY_PREFIX):]
    if not number.isascii() or not number.isdecimal() or len(number) > 3 or int(number) > _MAX_FACTORY_SELECTOR:
        return None
    return int(number)


def validate_choice(color: Any, finish: Any) -> tuple[str, str]:
    color, finish = str(color or ""), str(finish or "")
    selector = factory_selector(color)
    if color not in COLORS and selector is None:
        raise PlainPaintError("plainColorInvalid")
    if finish not in FINISH_KEYS or (finish == FACTORY_FINISH and selector is None):
        raise PlainPaintError("plainFinishInvalid")
    if selector is not None:
        color = f"{FACTORY_PREFIX}{selector}"
    return color, finish


def validate_stock_livery(value: Any = None) -> str:
    """純正のペイントの入・切（"on"・"off"）。無ければ "on"。違う値は plainPartInvalid。"""
    text = str(value or STOCK_LIVERY_ON)
    if text not in STOCK_LIVERY_VALUES:
        raise PlainPaintError("plainPartInvalid")
    return text


def stock_livery_from_parts(parts: Any) -> str:
    """ページ・設定画面から受け取る parts の stock_livery（無ければ "on"）。"""
    return validate_stock_livery(parts.get("stock_livery") if isinstance(parts, dict) else None)


def _is_stock_livery_material(path: str) -> bool:
    """工場出荷色の項目の材質が、その車の純正のペイントの材質（<車>_BaseLivery・<車>_livery_001 等）か。"""
    stem = path.replace("\\", "/").rsplit("/", 1)[-1].casefold()
    stem = stem[:-len(".materialbin")] if stem.endswith(".materialbin") else stem
    return "livery" in stem and stem not in _GENERIC_LIVERY_MATERIALS


def validate_parts(parts: Any = None) -> dict[str, str]:
    """2 色目・リム・ブレーキの選択（鍵 → AUTO か PART_COLORS）。無い鍵は AUTO。違う値は plainPartInvalid。"""
    values = parts if isinstance(parts, dict) else {}
    result = {}
    for key in PART_KEYS:
        value = str(values.get(key) or AUTO)
        if value != AUTO and value not in PART_COLORS:
            raise PlainPaintError("plainPartInvalid")
        result[key] = value
    return result


def _hex_rgb(value: Any) -> tuple[int, int, int] | None:
    text = str(value or "")
    if len(text) != 7 or not text.startswith("#"):
        return None
    try:
        return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]
    except ValueError:
        return None


# 車の ZIP ごとの工場出荷色の一覧（ZIP の場所・大きさ・更新日時が同じ間だけ使い回す。開くたびに 3 回読むため）
_FACTORY_MEMO: dict[tuple, list[dict[str, Any]]] = {}


def factory_colors(game_folder: Any, car_id: int) -> list[dict[str, Any]]:
    """車の工場出荷色の一覧（選べる物だけ。選択番号の順）。読めなければ空。

    hex は工場出荷色の見本の色（先頭の項目）。描くときの色は、工場出荷色の仕上げなら材質の値（ゲームと同じ）で、
    この見本は仕上げを替えたときの記録の色と、画面の見本にだけ使う。
    """
    if not game_folder:
        return []
    from tools.livery.manufacturer_colors import (ManufacturerColorError, read_vehicle_manufacturer_colors,
                                                  slot_entry)
    from tools.livery.vehicle_assets import VehicleAssetError, load_or_build_vehicle_asset_index
    from vinyl_groups.on_car import work_folder
    try:
        asset = load_or_build_vehicle_asset_index(Path(str(game_folder)),
                                                  work_folder() / "vehicle-index.json").get(int(car_id))
        if asset is None:
            return []
        stat = Path(asset.archive_path).stat()
        key = (str(asset.archive_path), stat.st_size, stat.st_mtime_ns)
        if key in _FACTORY_MEMO:
            return [dict(row) for row in _FACTORY_MEMO[key]]
        _member, palette = read_vehicle_manufacturer_colors(asset)
    except (OSError, ValueError, KeyError, ManufacturerColorError, VehicleAssetError):
        return []
    result = []
    for color in palette:
        data = color.public_metadata()
        if not color.enabled or not data.get("primary_unit_rgb_hex") or color.selector > _MAX_FACTORY_SELECTOR:
            continue
        material = color.material_path.replace("\\", "/").rsplit("/", 1)[-1]
        # 全部の項目のスロット（2 色目・ストライプ・トリム・ホイール等。ゲームはメーカー指定色をこの全部に書く）と、
        # 2 色目（Body_SecondaryColor の項目）の見本の色（2026-12-09）
        all_slots = list(dict.fromkeys(str(name) for names, _rgb, _path in color.slot_entries
                                       for name in names if str(name)))
        second = slot_entry(color, "Body_SecondaryColor")
        result.append({"key": f"{FACTORY_PREFIX}{color.selector}", "selector": color.selector,
                       "hex": data["primary_unit_rgb_hex"],
                       "secondary_hex": data["secondary_unit_rgb_hex"] if color.secondary_enabled else None,
                       "second_color_hex": (second or {}).get("unit_rgb_hex"),
                       "all_slots": all_slots,
                       # 先頭の項目（車体の色）のスロット。Body・Hood・Mirror・Wing のほか、車によって p_WingPlane 等がある
                       "slots": [str(name) for name in color.material_slots if str(name)],
                       "material": material[:-len(".materialbin")] if material.casefold().endswith(".materialbin")
                       else material,
                       # 純正のペイントの材質を持つ工場出荷色か（2026-12-13）
                       "stock_livery": any(_is_stock_livery_material(path) for _names, _rgb, path in color.slot_entries)})
    if len(_FACTORY_MEMO) > 32:
        _FACTORY_MEMO.clear()
    _FACTORY_MEMO[key] = [dict(row) for row in result]
    return result


# ---- C_livery・header を作る ----
def _paint_group_hash(name: str) -> bytes:
    from tools.livery.named_paint_groups import paint_group_hash
    return paint_group_hash(name).to_bytes(8, "little")


def _record(group: str, rgb: tuple[int, int, int], finish_id: int,
            secondary: tuple[int, int, int] | None) -> bytes:
    """独自の色の記録（色・2 色目・仕上げ、選択 0xFFFFFFFF）。"""
    def bgra(value: tuple[int, int, int]) -> bytes:
        return bytes((value[2], value[1], value[0], 0xFF))
    return (_paint_group_hash(group) + bytes((_RECORD_VALUE_TYPE, 1)) + bgra(rgb)
            + bytes((1 if secondary else 0,)) + (bgra(secondary) if secondary else bytes(4))
            + struct.pack("<II", _CUSTOM_SELECTOR, finish_id))


def _factory_record(group: str, selector: int) -> bytes:
    """メーカー指定色の記録（色は無効、選択番号、仕上げ 0。手持ちのペイントのメーカー指定色の記録と同じ形）。"""
    return (_paint_group_hash(group) + bytes((_RECORD_VALUE_TYPE, 0)) + bytes(4) + bytes(1) + bytes(4)
            + struct.pack("<II", selector, 0))


def _color_rgb(color: str, finish: str, factory: list[dict[str, Any]] | None
               ) -> tuple[tuple[int, int, int], tuple[int, int, int] | None]:
    """独自の色の記録に書く (色, 2 色目)。2 色目はメタルフレーク（色の入力 2）だけ。"""
    selector = factory_selector(color)
    if selector is None:
        rgb = COLORS[color]
        return rgb, (rgb if finish == "metallic" else None)
    row = next((item for item in factory or [] if item.get("selector") == selector), None)
    rgb = _hex_rgb(row.get("hex")) if row else None
    if rgb is None:
        raise PlainPaintError("plainColorInvalid")
    # 工場出荷色を別の仕上げで塗るとき、メタルフレークのフレークカラーは工場出荷色の 2 色目（無ければ同じ色）
    secondary = _hex_rgb(row.get("secondary_hex")) or rgb
    return rgb, (secondary if finish == "metallic" else None)


def body_groups(factory: list[dict[str, Any]] | None) -> list[str]:
    """車体の色で塗る塗る場所：Body・Hood・Mirror・Wing と、その車の工場出荷色の先頭の項目のスロット
    （3960 の p_WingEndPlates・p_WingPlane・p_WingStruts 等。ゲームはメーカー指定色でこの項目の材質を塗る）。"""
    slots = (factory or [{}])[0].get("slots") or [] if factory else []
    return list(dict.fromkeys([*BODY_PAINT_GROUPS, *(str(name) for name in slots if str(name))]))


def record_groups(color: str, finish: str, factory: list[dict[str, Any]] | None = None,
                  parts: dict[str, str] | None = None) -> dict[str, tuple]:
    """塗る場所 → 記録の中身（("factory", 選択番号) か ("custom", 色, 2 色目, 仕上げの番号)）。書く順に並べる。"""
    color, finish = validate_choice(color, finish)
    parts = validate_parts(parts)
    rows: dict[str, tuple] = {}
    if finish == FACTORY_FINISH:
        selector = factory_selector(color)
        row = next((item for item in factory or [] if item.get("selector") == selector), None)
        if factory is not None and row is None:
            raise PlainPaintError("plainColorInvalid")
        # その工場出荷色の全部の項目のスロット（無ければ車体の 4 つ）に選択番号を書く（ゲームのメーカー指定色と同じ）
        slots = (row or {}).get("all_slots") or (row or {}).get("slots") or []
        for group in dict.fromkeys([*BODY_PAINT_GROUPS, *(str(name) for name in slots if str(name))]):
            rows[group] = ("factory", selector)
        # 塗っていないウイングの部品（u_Wing*）は工場出荷色の項目に無いので、見本の色の光沢で塗る（下の UNPAINTED_WING_GROUPS）
        rgb = _hex_rgb((row or {}).get("hex"))
        for group in UNPAINTED_WING_GROUPS if rgb else ():
            rows.setdefault(group, ("custom", rgb, None, FINISHES[_PART_FINISH]))
    else:
        rgb, secondary = _color_rgb(color, finish, factory)
        for group in dict.fromkeys([*GAME_BODY_GROUPS, *body_groups(factory), *UNPAINTED_WING_GROUPS]):
            rows[group] = ("custom", rgb, secondary, FINISHES[finish])
    for key, groups in PART_KEYS.items():
        value = parts[key]
        if value == AUTO:
            continue
        # 2 色目は車体と同じ仕上げ（工場出荷色の仕上げのときは光沢）、リム・ブレーキは光沢
        part_finish = finish if key == "secondary" and finish in FINISHES else _PART_FINISH
        rgb = COLORS[value]
        for group in groups:
            rows[group] = ("custom", rgb, rgb if part_finish == "metallic" else None, FINISHES[part_finish])
    return rows


def build_payload(car_id: int, color: str, finish: str, factory: list[dict[str, Any]] | None = None,
                  parts: dict[str, str] | None = None) -> bytes:
    """模様の層が 0 の vlrc（圧縮前）。工場出荷色を別の仕上げで塗るときは factory（factory_colors）が要る。

    parts は 2 色目・リム・ブレーキの選択（validate_parts。無ければすべて AUTO）。
    """
    if not 0 < int(car_id) < 1 << 31:
        raise PlainPaintError("plainCarInvalid")
    rows = record_groups(color, finish, factory, parts)
    gyvl = b"gyvl" + struct.pack("<4fBHI", 0.0, 0.0, 1.0, 0.0, 0, 0, 0) * _SURFACE_COUNT
    records = b"".join(_factory_record(group, row[1]) if row[0] == "factory"
                       else _record(group, row[1], row[3], row[2]) for group, row in rows.items())
    counts = b"yrvl" + bytes(4 * _SURFACE_COUNT) + bytes(4)
    materials = (b"yrvl" + bytes((0, 2)) + struct.pack("<H", len(rows)) + bytes(6) + records
                 + struct.pack("<I", 0) + b"yrvl" + bytes(4))
    head = (b"vlrc" + struct.pack("<IIII", 2, 1, 0, int(car_id)) + struct.pack("<IH", 0, 0)
            + b"yrvl" + struct.pack("<I", 0x13) + bytes(8) + struct.pack("<I", 0) + bytes(1)
            + struct.pack("<I", len(gyvl)))
    assert len(head) == _VLRC_HEADER_SIZE
    return head + gyvl + counts + materials


def build_c_livery(car_id: int, color: str, finish: str, factory: list[dict[str, Any]] | None = None,
                   parts: dict[str, str] | None = None) -> bytes:
    payload = build_payload(car_id, color, finish, factory, parts)
    packed = zlib.compress(payload, 9)
    return struct.pack("<II", len(packed), len(payload)) + packed


def build_header(title: str) -> bytes:
    """題名だけの header（vinyl_groups.header_file と package の読み方に合う並び。日付・作成者は空）。"""
    text = str(title or "")[:200].encode("utf-16le")
    return (struct.pack("<II", 7, len(text) // 2) + text + struct.pack("<I", 0)
            + bytes(4) + bytes(16) + bytes(8) + struct.pack("<I", 0))


def title_for(car_name: str, language: str) -> str:
    return f"{car_name}{TITLE_SUFFIX.get(language, TITLE_SUFFIX['ja'])}"


def store(car_id: int, color: str, finish: str, title: str, factory: list[dict[str, Any]] | None = None,
          *, original_source: str = "", original_title: str = "",
          original_display: dict[str, Any] | None = None, parts: dict[str, str] | None = None,
          stock_livery: str = STOCK_LIVERY_ON) -> Path:
    """作業用のフォルダーに Livery_<車>_<印> を書き、その場所を返す。新しい KEEP_FOLDERS 件だけを残す。

    original_source・original_title は、ペイント付きで開いた車をペイント無しに切り替えたときの元のペイントの場所と
    題名（控えに残し、3D の画面の「元のペイント」で戻る）。original_display は元の依頼の表示の項目（題名・作成者・
    アップロード日・車名。Organizer から開いたとき。保存する画像の帯に使うので、戻すときに渡す）。
    parts は 2 色目・リム・ブレーキの選択（validate_parts。2026-12-09）。
    stock_livery は純正のペイントの入・切（validate_stock_livery。2026-12-13）。外したときだけ、フォルダーの名前の
    印を変える（準備の結果をペイントのフォルダーの名前で分けているため。入のときの印は今までと同じ）。
    """
    color, finish = validate_choice(color, finish)
    parts = validate_parts(parts)
    stock_livery = validate_stock_livery(stock_livery)
    files = {"C_livery": build_c_livery(car_id, color, finish, factory, parts), "header": build_header(title)}
    origin = f"{original_source}|{original_title}".encode("utf-8") if original_source else b""
    if stock_livery == STOCK_LIVERY_OFF:
        origin += b"|stock-livery-off"
    digest = hashlib.sha256(files["C_livery"] + files["header"] + origin).hexdigest()
    stamp = int(digest[:12], 16) % 10 ** 14
    root = work_root()
    folder = root / f"Livery_{int(car_id):04d}_{stamp:014d}"
    folder.mkdir(parents=True, exist_ok=True)
    sidecar = {"format": SIDECAR_FORMAT, "car_id": int(car_id), "color": color, "finish": finish,
               "finish_id": FINISHES.get(finish), "title": str(title), **parts, "stock_livery": stock_livery}
    if original_source:
        sidecar["original_source"] = str(original_source)
        sidecar["original_title"] = str(original_title or "")
        sidecar["original_display"] = display_fields(original_display)
    files[SIDECAR_NAME] = (json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    for name, data in files.items():
        partial = folder / (name + ".partial")
        partial.write_bytes(data)
        os.replace(partial, folder / name)
    os.utime(folder)
    try:
        old = sorted((item for item in root.iterdir() if item.is_dir() and item != folder
                      and (item / SIDECAR_NAME).is_file()),
                     key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        old = []
    for item in old[KEEP_FOLDERS - 1:]:
        shutil.rmtree(item, ignore_errors=True)
    return folder


DISPLAY_KEYS = ("title", "creator_name", "upload_date", "vehicle_name")


def display_fields(values: Any) -> dict[str, str]:
    """依頼の表示の項目（保存する画像の帯に書く物）を、文字だけに絞る（無い物は空、長すぎる物は切る）。"""
    values = values if isinstance(values, dict) else {}
    return {key: values[key].strip()[:200] if isinstance(values.get(key), str) else "" for key in DISPLAY_KEYS}


def read_sidecar(source: Any) -> dict[str, Any] | None:
    """ペイント無しのフォルダー（作業用のフォルダーの下）なら、その色・仕上げ・題名。違えば None。"""
    try:
        folder = Path(str(source or ""))
        if folder.name.casefold() == "c_livery":
            folder = folder.parent
        root = work_root().resolve()
        if folder.resolve().parent != root:
            return None
        data = json.loads((folder / SIDECAR_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("format") != SIDECAR_FORMAT:
        return None
    try:
        validate_choice(data.get("color"), data.get("finish"))
        # 2 色目・リム・ブレーキ（2026-12-09 より前の控えには無い。無ければ AUTO）
        data.update(validate_parts({key: data.get(key) for key in PART_KEYS}))
        # 純正のペイントの入・切（2026-12-13 より前の控えには無い。無ければ入）
        data["stock_livery"] = validate_stock_livery(data.get("stock_livery"))
    except PlainPaintError:
        return None
    return data


# ---- 名前 ----
def finish_names(game_folder: Any) -> dict[str, dict[str, str]]:
    """仕上げの名前（言語 → 仕上げの鍵 → 名前）。ゲームの文字列の表から引き、引けない物は Viewer の言葉。"""
    result = {language: dict(names) for language, names in FALLBACK_FINISH_NAMES.items()}
    if not game_folder:
        return result
    from tools.livery.game_string_table import GameStringTableError, load_named_strings
    from tools.livery.vehicle_assets import VehicleAssetError, normalize_fh6_game_folder
    try:
        root = normalize_fh6_game_folder(Path(str(game_folder)))
    except (OSError, ValueError, VehicleAssetError):
        return result
    for language in result:
        try:
            table = load_named_strings(root, language, "List_LiveryMaterials")
        except (OSError, ValueError, KeyError, GameStringTableError):
            continue
        for key, number in FINISHES.items():
            text = table.get(f"IDS_DisplayName_{number}")
            if text:
                result[language][key] = text
    return result


def finish_rows(game_folder: Any) -> list[dict[str, Any]]:
    """画面に出す仕上げの行（鍵・番号・日本語と英語の名前）。工場出荷色の仕上げは番号 0。元のペイントは入れない。"""
    names = finish_names(game_folder)
    return [{"key": key, "id": FINISHES.get(key, 0), "ja": names["ja"][key], "en": names["en"][key]}
            for key in FINISH_KEYS]


def color_rows(factory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """画面に出す色の行（黒・赤・白と、その車の工場出荷色。工場出荷色は選択番号と見本の色）。"""
    rows: list[dict[str, Any]] = [{"key": key, "hex": "#" + "".join(f"{v:02x}" for v in rgb)}
                                  for key, rgb in COLORS.items()]
    rows += [{"key": item["key"], "hex": item["hex"], "selector": item["selector"],
              **({"second_hex": item["second_color_hex"]} if item.get("second_color_hex") else {})}
             for item in factory]
    return rows


# 2 色目・リム・ブレーキの欄の名前。ゲームの言葉（文字列の表 PaintableGroups の IDS_Name_<番号>：200＝ボディ 2、
# 1700＝リム、1600＝ブレーキ）を使い、読めないときは Viewer の言葉（2026-12-09）
PART_NAME_IDS = {"secondary": 200, "wheel": 1700, "caliper": 1600}
FALLBACK_PART_NAMES = {
    "ja": {"secondary": "ボディ 2", "wheel": "リム", "caliper": "ブレーキ"},
    "en": {"secondary": "Body 2", "wheel": "Rims", "caliper": "Brakes"},
}


def part_rows(game_folder: Any) -> list[dict[str, Any]]:
    """画面に出す 2 色目・リム・ブレーキの欄（鍵・日本語と英語の名前）。"""
    names = {language: dict(values) for language, values in FALLBACK_PART_NAMES.items()}
    if game_folder:
        from tools.livery.game_string_table import GameStringTableError, load_named_strings
        from tools.livery.vehicle_assets import VehicleAssetError, normalize_fh6_game_folder
        try:
            root = normalize_fh6_game_folder(Path(str(game_folder)))
        except (OSError, ValueError, VehicleAssetError):
            root = None
        for language in names if root is not None else ():
            try:
                table = load_named_strings(root, language, "PaintableGroups")
            except (OSError, ValueError, KeyError, GameStringTableError):
                continue
            for key, number in PART_NAME_IDS.items():
                if table.get(f"IDS_Name_{number}"):
                    names[language][key] = table[f"IDS_Name_{number}"]
    return [{"key": key, "ja": names["ja"][key], "en": names["en"][key]} for key in PART_KEYS]


def part_color_rows() -> list[dict[str, Any]]:
    """2 色目・リム・ブレーキの色の行（AUTO と、黒・赤・白・銀）。"""
    return [{"key": AUTO}] + [{"key": key, "hex": "#" + "".join(f"{v:02x}" for v in COLORS[key])}
                              for key in PART_COLORS]


def original_of(sidecar: dict[str, Any] | None) -> str:
    """ペイント無しの控えに残した元のペイントの場所（まだあるときだけ）。無ければ空。"""
    source = str((sidecar or {}).get("original_source") or "")
    try:
        return source if source and Path(source).exists() else ""
    except OSError:
        return ""


def plain_paint_info(source: Any, game_folder: Any, car_id: Any = None) -> dict[str, Any]:
    """3D の画面に渡す、ペイント無しの今の色・仕上げと選べる物。

    ペイント無しで開いた車は、その色・仕上げ（元のペイントがあれば「元のペイント」も選べる）。ペイント付きで開いた車は、
    car_id（開いた車の番号）があれば「元のペイント」を選んだ形で返す（2026-12-08。色を選ぶとその車のペイント無しに
    切り替わる）。どちらでもなければ空（欄を出さない）。
    """
    sidecar = read_sidecar(source)
    parts = validate_parts(None)
    stock_livery = STOCK_LIVERY_ON
    if sidecar is not None:
        number = int(sidecar.get("car_id") or 0)
        color, finish = sidecar["color"], sidecar["finish"]
        parts = validate_parts({key: sidecar.get(key) for key in PART_KEYS})
        stock_livery = sidecar.get("stock_livery") or STOCK_LIVERY_ON
        has_original = bool(original_of(sidecar))
    else:
        try:
            number = int(str(car_id or ""))
        except ValueError:
            return {}
        # 元のペイントが無い（場所が無い）ときは、戻れないので欄を出さない
        if number <= 0 or not original_of({"original_source": str(source or "")}):
            return {}
        color = finish = ORIGINAL
        has_original = True
    original = [{"key": ORIGINAL}] if has_original else []
    finishes = finish_rows(game_folder)
    names = finish_names(game_folder)
    if has_original:
        finishes.append({"key": ORIGINAL, "id": 0, "ja": names["ja"][ORIGINAL], "en": names["en"][ORIGINAL]})
    factory = factory_colors(game_folder, number)
    selector = factory_selector(color)
    # 純正のペイント（2026-12-13）：今の工場出荷色が純正のペイントの材質を持つときだけ、入・切を渡す
    stock = ({"stock_livery_available": True, "stock_livery": stock_livery}
             if any(row.get("stock_livery") and row.get("selector") == selector for row in factory) else {})
    return {"car_id": number, "color": color, "finish": finish,
            "colors": original + color_rows(factory), "finishes": finishes, **stock,
            # 2 色目・リム・ブレーキ（2026-12-09）
            "parts": parts, "part_rows": part_rows(game_folder), "part_colors": part_color_rows()}


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text or "")).casefold()


class CarCatalog:
    """ペイント無しで開ける車（車の ZIP がある車）と、その名前。

    名前は GameDB（年・メーカー・車名。vinyl_groups.usage.CarNames）を先に使い、GameDB が無ければゲームの文字列の表
    （Data_Car の IDS_DisplayName_<車の番号>・IDS_ModelShort_<車の番号>）から引く。どちらも引けない車は車の ZIP の名前。
    GameDB が無いときの年・製造元は、文字列の表の課題の文などから引く（tools.livery.offline_car_names。2026-12-09。
    「2011 Koenigsegg Agera」の形。引けない車は年・製造元を付けない）。
    探す文字は、日本語・英語の名前・短い名前・ZIP の名前・車の番号をつないだ物（大文字小文字・全角半角を問わない）。
    """

    def __init__(self, game_folder: Any, language: str = "ja") -> None:
        self._game = Path(str(game_folder)) if game_folder else None
        self._language = language if language in ("ja", "en") else "ja"

    def _index(self) -> dict[int, Any]:
        from tools.livery.vehicle_assets import load_or_build_vehicle_asset_index
        from vinyl_groups.on_car import work_folder
        return load_or_build_vehicle_asset_index(self._game, work_folder() / "vehicle-index.json")

    def _string_names(self) -> dict[str, dict[str, str]]:
        from tools.livery.game_string_table import GameStringTableError, load_named_strings
        from tools.livery.vehicle_assets import VehicleAssetError, normalize_fh6_game_folder
        result: dict[str, dict[str, str]] = {}
        try:
            root = normalize_fh6_game_folder(self._game)
        except (OSError, ValueError, VehicleAssetError):
            return result
        for language in ("ja", "en"):
            try:
                result[language] = load_named_strings(root, language, "Data_Car")
            except (OSError, ValueError, KeyError, GameStringTableError):
                continue
        return result

    def _gamedb_names(self) -> dict[str, Any]:
        try:
            from organizer_preview_database import resolve_database_path
            from vinyl_groups.usage import CarNames
            found = resolve_database_path()
        except Exception:  # noqa: BLE001  GameDB が無い・使えないときは文字列の表だけ
            return {}
        if found is None:
            return {}
        return {language: CarNames(found.path, self._game, language) for language in ("ja", "en")}

    def _offline_names(self, index: dict[int, Any], strings: dict[str, dict[str, str]]) -> dict[int, dict[str, str]]:
        """GameDB が無いときの「年 製造元 車名」（言語 → 名前）。年・製造元のどちらも引けない車は入れない。"""
        from tools.livery import offline_car_names
        from tools.livery.vehicle_assets import VehicleAssetError, normalize_fh6_game_folder
        try:
            root = normalize_fh6_game_folder(self._game)
        except (OSError, ValueError, VehicleAssetError):
            return {}
        facts = offline_car_names.load(root, {int(car_id): asset.model_code for car_id, asset in index.items()})
        makes = {language: offline_car_names.make_names(root, language) for language in ("ja", "en")}
        result: dict[int, dict[str, str]] = {}
        for car_id, fact in facts.items():
            names = {}
            for language in ("ja", "en"):
                other = "en" if language == "ja" else "ja"
                model = (strings.get(language, {}).get(f"IDS_DisplayName_{car_id}")
                         or strings.get(other, {}).get(f"IDS_DisplayName_{car_id}") or "")
                make = makes[language].get(fact.get("make")) or makes[other].get(fact.get("make")) or ""
                if not model or _fold(model).startswith(_fold(make) + " "):
                    make = ""
                if model and (make or fact.get("year")):
                    names[language] = " ".join(str(part) for part in (fact.get("year"), make, model) if part)
            if names:
                result[int(car_id)] = names
        return result

    def cars(self) -> list[dict[str, Any]]:
        if self._game is None:
            return []
        index = self._index()
        strings = self._string_names()
        gamedb = self._gamedb_names()
        offline = {} if gamedb else self._offline_names(index, strings)
        cars = []
        for car_id, asset in index.items():
            row: dict[str, Any] = {"id": int(car_id)}
            found = {}
            for language in ("ja", "en"):
                full = gamedb[language].get(car_id) if language in gamedb else ""
                full = full or offline.get(int(car_id), {}).get(language, "")
                table = strings.get(language, {})
                found[language] = full or table.get(f"IDS_DisplayName_{car_id}") or ""
            for language in ("ja", "en"):
                other = "en" if language == "ja" else "ja"
                name = found[language] or found[other] or asset.model_code
                short = strings.get(language, {}).get(f"IDS_ModelShort_{car_id}", "")
                row[language] = name
                row[f"detail_{language}"] = " · ".join(dict.fromkeys(
                    part for part in (short, asset.model_code) if part and part != name))
            shorts = [strings.get(language, {}).get(f"IDS_ModelShort_{car_id}", "") for language in ("ja", "en")]
            row["search"] = " ".join(dict.fromkeys(_fold(part) for part in (*found.values(), *shorts, asset.model_code,
                                                                            str(car_id)) if part))
            cars.append(row)
        return sorted(cars, key=lambda car: (_fold(car[self._language]), car["id"]))

    def name(self, car_id: int, language: str | None = None) -> str:
        language = language if language in ("ja", "en") else self._language
        for car in self.cars():
            if car["id"] == int(car_id):
                return car[language]
        return ""


def search(cars: list[dict[str, Any]], query: str, limit: int = 60) -> list[dict[str, Any]]:
    """車の名前で探す（空白で分けた語をすべて含む物。大文字小文字・全角半角を問わない）。ページと同じ決まり（試験用）。"""
    words = [word for word in _fold(query).split() if word]
    found = [car for car in cars if all(word in car["search"] for word in words)]
    return found[:limit]
