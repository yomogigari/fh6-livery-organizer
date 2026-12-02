"""バイナルグループ 1 件を、ページの描画（WebGL2）に渡す入力にする。

ペイントの模様のアトラスと同じ入力の形を使う：
- 図形の列（`tools.livery.gpu_vector_stream`。面は 1 つ目だけを使う）
- 図形の形の束（`tools.livery.gpu_vector_geometry`。利用者のゲームの Vinyls.zip から、使う図形だけを解く）
- ロゴの画像の束（`tools.livery.gpu_raster_decal_pack`。ロゴの図形があるときだけ。ゲームの Decals.zip と GameDB）

図形の形・ロゴの画像はその場で作ってメモリで渡し、ファイルに書かない。
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from .catalog import THUMBNAIL_FILE_NAME
from .group_file import DecodedGroup, VinylGroupError, decode_group_file, tree_summary
from .header_file import parse_header_file

INPUT_FORMAT = "lo4fh6_vinyl_group_render_input_v1"
# 図形の列で使う面（1 つ目）
STREAM_SECTION = "front"
# 描画の指定はペイントの模様の製品の値と同じ（fh6_gpu_livery_production の adapter）
ADAPTER = {
    "solid_raster_mode": "pillow-grid-centers",
    "solid_mask_raster_mode": "pillow-grid-centers",
    "solid_mask_placement_alpha_mode": "placement-alpha",
    "supersample": 2,
}


# バイナルグループ 1 件の図形（層）の数の上限。FH のバイナルグループ・ペイントの編集の画面の上限 3,000 層
# （参考製品の文書・編集の画面の上限が 3,000 層で、3,000 層のバイナルグループを作る手順がある。手持ち 51 件の最大は 2,958）。
# ゲームの原本からは読んでいないので、目安として出す。
SHAPE_LIMIT = 3000
# 情報の欄に出す色の数（多い順）
PALETTE_LIMIT = 48


class RenderInputError(RuntimeError):
    """描画の入力を作れない。reason はページが今の言語で文を選ぶための識別子。"""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def content_root(game_folder: Path | str) -> Path:
    """ゲームのフォルダー（インストール先・Content のどちらでも）から、Content の場所を決める。"""
    root = Path(game_folder).expanduser()
    if (root / "media" / "livery" / "Vinyls.zip").is_file():
        return root
    if (root / "Content" / "media" / "livery" / "Vinyls.zip").is_file():
        return root / "Content"
    raise RenderInputError("game-folder", f"FH6 の Vinyls.zip が見つかりません: {root}")


def _layer_rows(decoded: DecodedGroup) -> list[list[Any]]:
    """図形ごとの表示用の値（ページの層の一覧）。[図形の番号, 赤, 緑, 青, 不透明度, 切り抜きの出どころ, ロゴの番号]。"""
    codes = {"none": 0, "record": 1, "group": 2, "group+record": 3}
    return [[shape["source_raw_type_word"], *shape["color"], codes[shape["mask_source"]], shape["raster_id"] or 0]
            for shape in decoded.shapes]


def build_render_input(group_folder: Path | str, game_folder: Path | str, *,
                       gamedb_path: Path | str | None = None) -> dict[str, Any]:
    """バイナルグループ 1 件の、目録（JSON にできる値）とバイト列（図形の列・形の束・ロゴの束）を作る。"""
    from fh6_vinyl_local_geometry import ModelbinGeometryError, extract_selected_zip
    from tools.livery.gpu_vector_geometry import build_gpu_geometry_pack
    from tools.livery.gpu_vector_stream import build_gpu_vector_stream_from_design

    folder = Path(group_folder)
    try:
        decoded = decode_group_file(folder)
    except VinylGroupError as exc:
        raise RenderInputError("decode", str(exc)) from exc
    header = parse_header_file(folder)
    design = {"shape_count": len(decoded.shapes),
              "surfaces": [{"name": STREAM_SECTION, "shapes": decoded.shapes}]}
    try:
        vector_stream, stream = build_gpu_vector_stream_from_design(design)
    except ValueError as exc:
        raise RenderInputError("stream", str(exc)) from exc
    if int(stream.get("stream_record_count") or 0) != len(decoded.shapes):
        raise RenderInputError("stream", "図形の列の件数が、読み取った図形の数と合いません")

    content = content_root(game_folder)
    words = list(stream.get("unique_shape_words") or [])
    payloads: dict[tuple[str, int], dict[str, Any]] = {}
    try:
        with tempfile.TemporaryDirectory(prefix="lo4fh6-vinyl-group-") as scratch:
            vinyl_root, _report = extract_selected_zip(
                content / "media" / "livery" / "Vinyls.zip", Path(scratch), words,
                payloads_out=payloads, write_files=False)
            geometry_pack, geometry = build_gpu_geometry_pack(
                vinyl_root, words, strict_assets=True, payloads=payloads)
    except (FileNotFoundError, ModelbinGeometryError, ValueError) as exc:
        raise RenderInputError("geometry", str(exc)) from exc

    raster_ids = sorted({int(shape["raster_id"]) for shape in decoded.shapes if shape["is_raster_logo"]})
    raster_pack: bytes | None = None
    raster_omitted: list[dict[str, Any]] = []
    if raster_ids:
        from tools.livery.gpu_raster_decal_pack import build_gpu_raster_decal_pack
        try:
            raster_pack, raster_summary = build_gpu_raster_decal_pack(
                content / "media" / "livery" / "Decals.zip", raster_ids,
                gamedb_path=gamedb_path, omit_missing=True)
        except (OSError, ValueError, RuntimeError) as exc:
            raise RenderInputError("raster", str(exc)) from exc
        raster_omitted = list(raster_summary.get("omitted") or [])

    manifest = {
        "format": INPUT_FORMAT,
        "id": folder.name,
        "header": {key: header[key] for key in ("title", "description", "creator", "date", "shape_count", "parsed")},
        "has_thumbnail": (folder / THUMBNAIL_FILE_NAME).is_file(),
        "counts": {
            "shapes": len(decoded.shapes),
            "groups": decoded.group_count,
            "nested_groups": decoded.group_count - 1,
            "max_depth": decoded.max_depth,
            "masks": decoded.mask_count,
            "mask_groups": _count_mask_groups(decoded),
            "rasters": decoded.raster_count,
            "shape_kinds": len(words),
            "payload_bytes": decoded.payload_bytes,
        },
        "header_shape_count_matches": header["shape_count"] in (None, len(decoded.shapes)),
        "adapter": dict(ADAPTER),
        "stream_section_index": 0,
        "tree": tree_summary(decoded.root),
        "layers": _layer_rows(decoded),
        "kinds": _shape_kinds(decoded),
        "breakdown": shape_breakdown(decoded),
        "raster": {"ids": raster_ids, "omitted": raster_omitted},
        "geometry": {"entry_count": int(geometry.get("entry_count") or 0), "pack_bytes": len(geometry_pack)},
    }
    return {"manifest": manifest, "vector_stream": vector_stream, "geometry_pack": geometry_pack,
            "raster_decal_pack": raster_pack}


def _shape_kinds(decoded: DecodedGroup) -> dict[str, list[Any]]:
    """図形の番号ごとの、ゲームの図形の系統の名前と系統の中の番号（ページの層の一覧に出す）。"""
    from fh_livery_preview_core.livery_preview import resource_location_key
    kinds: dict[str, list[Any]] = {}
    for word in sorted({int(shape["source_raw_type_word"]) for shape in decoded.shapes if not shape["is_raster_logo"]}):
        key = resource_location_key(word)
        if key is not None:
            kinds[str(word)] = [key[0], key[1]]
    return kinds


def shape_breakdown(decoded: DecodedGroup) -> dict[str, Any]:
    """図形の内訳（系統ごとの数）・使っている色（多い順）・図形の数の上限に対する割合。

    - 系統：ゲームの図形の系統（`resource_location_key` の名前）ごとの図形の数と、その中の形の種類の数。ロゴは "logo"。
    - 色：切り抜きでない図形の 赤・緑・青 ごとの数（不透明度は数えない。切り抜きの図形の色は絵に出ないので除く）。
    - 上限：`SHAPE_LIMIT`（3,000）。根拠は定数の注を見る。
    """
    from fh_livery_preview_core.livery_preview import resource_location_key
    families: dict[str, list[Any]] = {}
    palette: dict[tuple[int, int, int], int] = {}
    for shape in decoded.shapes:
        if shape["is_raster_logo"]:
            family, word = "logo", 0x8000 | int(shape["raster_id"] or 0)
        else:
            word = int(shape["source_raw_type_word"])
            key = resource_location_key(word)
            family = key[0] if key is not None else "unknown"
        entry = families.setdefault(family, [0, set()])
        entry[0] += 1
        entry[1].add(word)
        if not shape["mask"]:
            color = tuple(int(value) for value in shape["color"][:3])
            palette[color] = palette.get(color, 0) + 1
    count = len(decoded.shapes)
    return {
        "families": sorted(([name, number, len(words)] for name, (number, words) in families.items()),
                           key=lambda item: (-item[1], item[0])),
        "palette": [["#%02x%02x%02x" % color, number] for color, number in
                    sorted(palette.items(), key=lambda item: (-item[1], item[0]))[:PALETTE_LIMIT]],
        "palette_total": len(palette),
        "limit": SHAPE_LIMIT,
        "limit_ratio": round(count / SHAPE_LIMIT, 4),
    }


def _count_mask_groups(decoded: DecodedGroup) -> int:
    from .group_file import GroupNode
    count = 0
    stack = [decoded.root]
    while stack:
        node = stack.pop()
        count += int(node.mask_group)
        stack.extend(child for child in node.children if isinstance(child, GroupNode))
    return count
