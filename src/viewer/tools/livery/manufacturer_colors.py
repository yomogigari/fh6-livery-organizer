"""車両の工場出荷色（ManufacturerColors.bin）から、選択番号の色と材質を返す。

形式の読み取りは independent_chassis/source_manufacturer_palette_stage.py
（FH6 原本の全 691 車種で、推測なし・余りバイトなしで読み切れることを確認した独自の読み取り）を使う。
ここでは、車両 ZIP の中から使うファイルを選び、選択番号ごとの色・材質を整えて返すだけを行う。
ゲーム原本は読み取りのみで、書き出さない。
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any
import zipfile

from .independent_chassis.source_manufacturer_palette_stage import (
    SourceManufacturerPaletteError,
    decode_original_manufacturer_colors,
)
from .vehicle_assets import VehicleAsset

PALETTE_FILE_NAME = "manufacturercolors.bin"


class ManufacturerColorError(RuntimeError):
    """工場出荷色を読めない、または使うファイルが決まらない。"""


def _unit_rgb_hex(rgb: tuple[float, float, float] | None) -> str | None:
    """0〜1 の RGB を #rrggbb にする（範囲外は切り詰める）。"""
    if rgb is None:
        return None
    return "#" + "".join(f"{round(min(1.0, max(0.0, float(value))) * 255):02x}" for value in rgb)


def _rgb_tuple(values: Any) -> tuple[float, float, float] | None:
    if values is None:
        return None
    return (float(values[0]), float(values[1]), float(values[2]))


@dataclass(frozen=True)
class ManufacturerColor:
    """選択番号 1 つ分の工場出荷色。primary_* は先頭の項目（車体）、group_* は記録末尾の色。"""

    selector: int
    enabled: bool
    entry_count: int
    primary_rgb: tuple[float, float, float] | None
    group_primary_rgb: tuple[float, float, float] | None
    group_primary_enabled: bool
    secondary_rgb: tuple[float, float, float] | None
    secondary_enabled: bool
    material_path: str
    material_slots: tuple[str, ...]
    material_index_mask: int | None
    # 項目ごとの (材質のスロット名, 色, 材質の場所)。先頭の項目以外（2 色目・3 色目・ホイール・飾りなど）も持つ
    # （2026-12-06。slot_entry で塗る場所の名前から引く）
    slot_entries: tuple[tuple[tuple[str, ...], tuple[float, float, float] | None, str], ...] = ()
    # 先頭の項目の色の出所（2026-12-15）。"palette"＝原本の見本の色。ほかは見本の色が仮の値（#ff00ff）で代わりにした色
    # （fill_placeholder_previews の (1)〜(3)）
    preview_source: str = "palette"

    def public_metadata(self) -> dict[str, Any]:
        return {
            "selector": self.selector,
            "enabled": self.enabled,
            "entry_count": self.entry_count,
            "primary_rgb": list(self.primary_rgb) if self.primary_rgb is not None else None,
            "primary_unit_rgb_hex": _unit_rgb_hex(self.primary_rgb),
            "group_primary_rgb": list(self.group_primary_rgb) if self.group_primary_rgb is not None else None,
            "group_primary_unit_rgb_hex": _unit_rgb_hex(self.group_primary_rgb),
            "group_primary_enabled": self.group_primary_enabled,
            "secondary_rgb": list(self.secondary_rgb) if self.secondary_rgb is not None else None,
            "secondary_unit_rgb_hex": _unit_rgb_hex(self.secondary_rgb),
            "secondary_enabled": self.secondary_enabled,
            "material_path": self.material_path,
            "material_slots": list(self.material_slots),
            "material_index_mask": self.material_index_mask,
            **({"preview_source": self.preview_source} if self.preview_source != "palette" else {}),
        }


def _color_from_group(group: dict) -> ManufacturerColor:
    entries = list(group.get("source_entries") or [])
    first = entries[0] if entries else None
    return ManufacturerColor(
        selector=int(group["source_selector_index"]),
        enabled=bool(entries),
        entry_count=len(entries),
        primary_rgb=_rgb_tuple(first["source_preview_rgb_f32"]) if first else None,
        group_primary_rgb=_rgb_tuple(group.get("source_group_preview_primary_f32")),
        group_primary_enabled=bool(group.get("source_group_preview_primary_present")),
        secondary_rgb=_rgb_tuple(group.get("source_group_preview_secondary_f32")),
        secondary_enabled=bool(group.get("source_group_preview_secondary_present")),
        material_path=str(first["source_material_path"]) if first else "",
        material_slots=tuple(first.get("material_slot_names") or ()) if first else (),
        material_index_mask=first.get("material_index_mask") if first else None,
        slot_entries=tuple(
            (tuple(entry.get("material_slot_names") or ()), _rgb_tuple(entry.get("source_preview_rgb_f32")),
             str(entry.get("source_material_path") or ""))
            for entry in entries),
    )


# 色でない項目の材質のうち、ページが描き方を変えられる物（2026-12-07）。材質の場所の最後の名前（小文字・拡張子なし）→ 種類。
# - livery_sticker（carpaint_default）：シェーダー car_livery で、材質に画像の割当が無い（Roughness_Shift だけ）。
#   塗る場所の部品にはペイントのステッカーだけが載り、下地の色は描かない（全車で 506 項目。Stripes に 422）。
# - nodraw（specialcase）：シェーダー car_nodraw。部品を描かない（181 項目）。
# 車種ごとの模様の材質（dod_superbee_livery_001_gen9 等、画像の割当あり）・livery_transmissive は、まだ扱わない
# （今までどおり先頭の項目の色）。
NON_COLOR_SLOT_MATERIALS = {"livery_sticker": "livery", "nodraw": "nodraw"}


def _material_stem(path: str) -> str:
    stem = path.replace("\\", "/").rsplit("/", 1)[-1].casefold()
    return stem[:-len(".materialbin")] if stem.endswith(".materialbin") else stem


def slot_entry(color: ManufacturerColor, slot: str = "", *, binding_hex: str = "",
               non_color: bool = False) -> dict[str, Any] | None:
    """工場出荷色 1 つの項目のうち、材質のスロット名が slot（塗る場所の名前。大小を区別しない）の物。

    原本の ManufacturerColors.bin は、色ごとに項目（材質のスロット名の並び・見本の色・材質）を持つ。先頭の項目は
    Body・Hood・Mirror・Wing、ほかの項目は Body_SecondaryColor・Stripes・Trim1・Wheel1・Override1 などで、
    ゲームはメーカー指定色を選んだ塗る場所に、その名前のスロットの項目の材質を使う。
    binding_hex を渡すと、名前の代わりに GLB の結び付けの値（塗る場所の名前の FNV-1a 64、大文字 16 桁）で引く。
    見つからない・2 つ以上の項目にあるときは None。
    non_color を真にすると、色でない項目のうち NON_COLOR_SLOT_MATERIALS の材質（livery_sticker・nodraw）は
    None でなく slot_material_kind（"livery"・"nodraw"）を付けて返す（2026-12-07。塗装の部品の描き方を変える）。
    """
    from .named_paint_groups import paint_group_binding_hex
    wanted = slot.casefold()
    binding = binding_hex.upper()

    def matches(name: str) -> bool:
        return paint_group_binding_hex(name) == binding if binding else name.casefold() == wanted

    found = [(rgb, path) for names, rgb, path in color.slot_entries if any(matches(name) for name in names)]
    if len(found) != 1 or found[0][0] is None or not found[0][1]:
        return None
    rgb, path = found[0]
    # 材質が色でない項目（純正の模様のステッカー livery_sticker・*_livery_custom、描かない NoDraw）は、見本の色で
    # 塗ると違う物になるので使わない（Stripes 等。2026-12-06 の撮影で 3960 の Stripes が #140014 になった）
    stem = _material_stem(path)
    if "livery" in stem or "nodraw" in stem:
        kind = NON_COLOR_SLOT_MATERIALS.get(stem) if non_color else None
        if kind is None:
            return None
        return {"unit_rgb_hex": _unit_rgb_hex(rgb), "material_path": path, "slot_material_kind": kind}
    return {"unit_rgb_hex": _unit_rgb_hex(rgb), "material_path": path}


def decode_manufacturer_colors(data: bytes) -> list[ManufacturerColor]:
    """ManufacturerColors.bin の中身を、選択番号順の色の一覧にする。"""
    try:
        palette = decode_original_manufacturer_colors(data)
    except SourceManufacturerPaletteError as exc:
        raise ManufacturerColorError(str(exc)) from exc
    return [_color_from_group(group) for group in palette["source_selector_groups"]]


def _member_key(name: str) -> PurePosixPath:
    return PurePosixPath(name.replace("\\", "/").lstrip("/"))


def _palette_members(names: list[str]) -> list[str]:
    """使う ManufacturerColors.bin の候補を、優先順に並べる。

    1. 車両の .carbin と同じフォルダーにあるもの
    2. ZIP の最上位にあるもの
    3. それ以外（同じ名前のファイル）
    """
    palettes = [name for name in names if _member_key(name).name.casefold() == PALETTE_FILE_NAME]
    carbin_folders = {
        str(_member_key(name).parent).casefold()
        for name in names
        if _member_key(name).suffix.casefold() == ".carbin"
    }

    def rank(name: str) -> int:
        folder = str(_member_key(name).parent).casefold()
        if folder in carbin_folders:
            return 0
        if folder == ".":
            return 1
        return 2

    ordered: list[str] = []
    seen: set[str] = set()
    for name in sorted(palettes, key=lambda item: (rank(item), palettes.index(item))):
        key = str(_member_key(name)).casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(name)
    return ordered


def read_vehicle_manufacturer_colors(asset: VehicleAsset) -> tuple[str, list[ManufacturerColor]]:
    """車両 ZIP の ManufacturerColors.bin を読み、(ZIP 内の名前, 色の一覧) を返す。

    見本の色が仮の値（#ff00ff）の項目は、fill_placeholder_previews で代わりの色にする（2026-12-15）。
    """
    with zipfile.ZipFile(asset.archive_path) as bundle:
        members = _palette_members(bundle.namelist())
        if not members:
            raise ManufacturerColorError(f"{asset.archive_name} has no manufacturercolors.bin")
        failures: list[str] = []
        for member in members:
            try:
                colors = decode_manufacturer_colors(bundle.read(member))
            except ManufacturerColorError as exc:
                failures.append(f"{_member_key(member)}: {exc}")
                continue
            return str(_member_key(member)), fill_placeholder_previews(Path(asset.archive_path), colors)
    raise ManufacturerColorError(
        f"{asset.archive_name} has no decodable manufacturercolors.bin: " + "; ".join(failures[:4])
    )


# ---------------------------------------------------------------------------------------------------------------
# 見本の色が仮の値（#ff00ff）の項目の代わりの色（2026-12-15）
#
# 原本の 3 車種（PG_BoxTruck_Traffic_14・PG_Bus_Traffic_14・PG_FlatbedTruck_Traffic_18。ゲーム独自の汎用の交通の車）は、
# ManufacturerColors.bin の全部の選択番号で、見本の色（項目の色・記録の末尾の色）が (1, 0, 1)。全 705 車種でこの値は
# この 3 車種の先頭の項目だけ。項目の材質はきちんと書かれていて（_fmnext/pg_trafficcarcolors_pbc/<メーカー>/<色>.materialbin、
# シェーダー car_traffic_paint_pbc）、ゲームはその材質の値（PaintColorColorParam・FlakeColorColorParam・FlakeAmount）で
# 車体を描く。見本の色は画面の色見本だけに使う値で、この 3 車種では埋められていない仮の値と見なす。
# 代わりの色は次の順に決める（根拠と撮影は docs/quality/change-records/RENDER-CLAUDE-PG-TRAFFIC-COLOR-20261215.json）。
#   (1) 同じ材質（場所が完全に一致）を使う、ほかの交通の車（同じフォルダーの *_Traffic_* の ZIP）の見本の色。
#       ゲーム自身がその材質に付けた色見本（例：frozen_white_solid_for は TOY_JPNTaxi_Traffic_17 の #e1e6e6）。
#   (2) 材質の値から：sRGB(PaintColor × (1 − FlakeAmount) + FlakeColor × FlakeAmount)。見本の色が入っている
#       同じシェーダーの 67 の組で、試した簡単な式の中で見本との差（中央値）が一番小さかった（0.150。地の色だけ 0.182）。
#   (3) どちらも無ければ白（frozen_white 等、交通の車の選択 0 は白）。
PLACEHOLDER_PREVIEW_RGB = (1.0, 0.0, 1.0)
TRAFFIC_PAINT_FAMILY = "car_traffic_paint_pbc"
PLACEHOLDER_FALLBACK_RGB = (1.0, 1.0, 1.0)


def is_placeholder_preview(rgb: tuple[float, float, float] | None) -> bool:
    """見本の色が仮の値（#ff00ff）か。"""
    return rgb is not None and all(abs(float(a) - b) < 1e-6 for a, b in zip(rgb, PLACEHOLDER_PREVIEW_RGB))


def _linear_to_srgb(value: float) -> float:
    value = min(1.0, max(0.0, float(value)))
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1.0 / 2.4) - 0.055


def _content_root_of(archive: Path) -> Path:
    """車両 ZIP（<Content>/media/cars/<名前>.zip）の Content。"""
    return archive.resolve().parent.parent.parent


def _sibling_traffic_previews(archive: Path) -> dict[str, tuple[float, float, float]]:
    """同じフォルダーのほかの交通の車（*_Traffic_*）の、材質の場所（小文字）→ 見本の色（仮の値でない物、名前順で最初）。"""
    found: dict[str, tuple[float, float, float]] = {}
    folder = archive.resolve().parent
    try:
        siblings = sorted(p for p in folder.iterdir()
                          if p.suffix.casefold() == ".zip" and "_traffic_" in p.name.casefold()
                          and p.name.casefold() != archive.name.casefold())
    except OSError:
        return found
    for path in siblings:
        try:
            with zipfile.ZipFile(path) as bundle:
                members = _palette_members(bundle.namelist())
                if not members:
                    continue
                palette = decode_manufacturer_colors(bundle.read(members[0]))
        except (OSError, zipfile.BadZipFile, ManufacturerColorError):
            continue
        for color in palette:
            for _names, rgb, material in color.slot_entries:
                key = material.replace("/", "\\").casefold()
                if material and rgb is not None and not is_placeholder_preview(rgb) and key not in found:
                    found[key] = rgb
    return found


def _material_derived_preview(content: Path, material_path: str) -> tuple[float, float, float] | None:
    """交通の塗装の材質（car_traffic_paint_pbc）の値から、見本に相当する色（0〜1 の sRGB）。読めなければ None。"""
    try:
        from .finish_materials import _values
        from .material_runtime import inspect_game_material_runtime
        runtime = inspect_game_material_runtime(content, material_path)
        family = str(runtime.get("shader_family") or "")
        if not runtime.get("available") or family.casefold() != TRAFFIC_PAINT_FAMILY:
            return None
        values, _bindings = _values(runtime, content, family)
        paint = values.get("PaintColorColorParam")
        flake = values.get("FlakeColorColorParam")
        amount = values.get("FlakeAmount_floatVal")
        if (not isinstance(paint, (list, tuple)) or len(paint) < 3 or not isinstance(flake, (list, tuple))
                or len(flake) < 3 or not isinstance(amount, (int, float))):
            return None
        amount = min(1.0, max(0.0, float(amount)))
        return tuple(_linear_to_srgb(float(p) * (1.0 - amount) + float(f) * amount)
                     for p, f in zip(paint[:3], flake[:3]))
    except Exception:  # noqa: BLE001  原本を読めなければ次の決め方へ
        return None


_PLACEHOLDER_MEMO: dict[tuple, list[ManufacturerColor]] = {}


def fill_placeholder_previews(archive: Path, colors: list[ManufacturerColor]) -> list[ManufacturerColor]:
    """見本の色が仮の値（#ff00ff）の項目を、代わりの色にした一覧（上の (1)〜(3)）。仮の値が無ければそのまま返す。

    代わりにした色の選択番号は preview_source（"same_material_preview"・"material_paint_flake"・"fallback_white"）を持つ。
    """
    if not any(is_placeholder_preview(rgb) for color in colors for _n, rgb, _m in color.slot_entries) and \
            not any(is_placeholder_preview(color.group_primary_rgb) for color in colors):
        return colors
    try:
        stat = archive.stat()
        key = (str(archive.resolve()).casefold(), stat.st_size, stat.st_mtime_ns)
    except OSError:
        key = None
    if key is not None and key in _PLACEHOLDER_MEMO:
        return list(_PLACEHOLDER_MEMO[key])
    content = _content_root_of(archive)
    siblings: dict[str, tuple[float, float, float]] | None = None
    derived: dict[str, tuple[tuple[float, float, float], str]] = {}

    def substitute(material: str) -> tuple[tuple[float, float, float], str]:
        nonlocal siblings
        mkey = material.replace("/", "\\").casefold()
        if mkey in derived:
            return derived[mkey]
        if siblings is None:
            siblings = _sibling_traffic_previews(archive)
        if material and mkey in siblings:
            result = (siblings[mkey], "same_material_preview")
        else:
            rgb = _material_derived_preview(content, material) if material else None
            result = (rgb, "material_paint_flake") if rgb is not None else (PLACEHOLDER_FALLBACK_RGB, "fallback_white")
        derived[mkey] = result
        return result

    filled: list[ManufacturerColor] = []
    for color in colors:
        entries = []
        source = color.preview_source
        for names, rgb, material in color.slot_entries:
            if is_placeholder_preview(rgb):
                rgb, entry_source = substitute(material)
                if not entries:
                    source = entry_source
            entries.append((names, rgb, material))
        primary = entries[0][1] if entries else color.primary_rgb
        group_primary = color.group_primary_rgb
        if is_placeholder_preview(group_primary):
            group_primary = primary if not is_placeholder_preview(primary) else PLACEHOLDER_FALLBACK_RGB
        secondary = color.secondary_rgb
        if is_placeholder_preview(secondary):
            secondary = entries[1][1] if len(entries) > 1 else group_primary
        filled.append(replace(color, primary_rgb=primary, group_primary_rgb=group_primary, secondary_rgb=secondary,
                              slot_entries=tuple(entries), preview_source=source))
    if key is not None:
        _PLACEHOLDER_MEMO[key] = list(filled)
    return filled


def resolve_vehicle_manufacturer_slot_color(asset: VehicleAsset, selector: int, *, slot: str = "",
                                            binding_hex: str = "", non_color: bool = False) -> dict[str, Any] | None:
    """選択番号の工場出荷色のうち、塗る場所（スロット名か結び付けの値）の項目の色と材質（slot_entry）。無ければ None。"""
    _member, palette = read_vehicle_manufacturer_colors(asset)
    if not 0 <= selector < len(palette) or not palette[selector].enabled:
        return None
    return slot_entry(palette[selector], slot, binding_hex=binding_hex, non_color=non_color)


def resolve_vehicle_manufacturer_color(asset: VehicleAsset, selector: int) -> dict[str, Any]:
    """選択番号の工場出荷色を返す。番号が範囲外・無効なら resolved=False。"""
    member, palette = read_vehicle_manufacturer_colors(asset)
    selected = palette[selector] if 0 <= selector < len(palette) and palette[selector].enabled else None
    return {
        "archive_name": asset.archive_name,
        "model_code": asset.model_code,
        "member": member,
        "palette_size": len(palette),
        "selector": int(selector),
        "resolved": selected is not None,
        "color": selected.public_metadata() if selected is not None else None,
    }
