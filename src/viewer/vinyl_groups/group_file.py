"""バイナルグループの `C_group`（単体の gyvl）を、グループの木と図形の一覧にする。

形（手持ちの 51 件で全部のバイトを使い切ることを確かめた。2026-12-01）：

    0x00  'gyvl'  u32 版(=1)  u32 予約
    0x0C  根のグループ

    グループ := 03  f32 x  f32 y  f32 倍率  f32 回転(度)  u8 印
                [u64 持ち主の印      印 & 0x01 のとき]
                [f32 縦の倍率(符号つき) 印 & 0x10 のとき]
                u16 子の数  u16 子の種類の表のバイト数  u16 制御
                子の種類の表（下の位から。1 ＝ グループ、0 ＝ 図形。表より後ろの子は図形）
                子…  u8 終わり(00 か 01)
    図形     := 02  u16 図形の番号  f32 回転  f32 x  f32 y  f32 横の倍率  f32 縦の倍率  f32 傾き
                u8 青  u8 緑  u8 赤  u8 不透明度  u8 後ろの状態(01 ＝ 切り抜き)

- グループの印 0x60 は切り抜きのグループ（中の図形は全部切り抜き）。0x20 はふつうのグループ。
- グループの終わりのバイトは、ファイルごとに 00 か 01 のどちらか（51 件のうち 6 件が 00）。意味は読まない。
- 図形の変換（グループの位置・倍率・回転の重ね方、傾き、反転）と切り抜きの決まりは、ペイントの模様
  （`native_canonical_layers`）と同じ式を使う。面ごとの向きの回転は「Front」（回転なし）にする。
- 持ち主の印（印 & 0x01）は、手持ちに例が無い。並びはペイントの読み取り（`native_structure`）と同じにしてあり、
  中身は読み飛ばす。

読めない入力は推測で補わず、`VinylGroupError` で止める。
"""
from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fh_livery_preview_core.first_party_affine_bridge import _candidate_components
from fh_livery_preview_core.native_affine_trial import Affine, AffineTrialError, group_basis
from fh_livery_preview_core.native_skew_candidate import SkewCandidateError, shape_shear_candidate
from fh_livery_preview_core.native_structure import GroupField, ShapeField
from fh_livery_preview_core.source_leaf_records import reference_word_alias

GROUP_FILE_NAME = "C_group"
MAGIC = b"gyvl"
SUPPORTED_VERSION = 1
GROUP_TAG = 3
SHAPE_TAG = 2
# ペイントの読み取り（native_structure）と同じ上限
MAX_UNPACKED_BYTES = 128 * 1024 * 1024
MAX_NODES = 200_000
MAX_DEPTH = 120
MAX_CHILDREN = 15_000
SUPPORTED_FLAGS = 0x71
MASK_GROUP_FLAGS = 0x60
# ロゴ（ラスター画像）の図形に付ける、描画用の図形の番号（canonical.RASTER_LOGO_WORD と同じ）
RASTER_LOGO_WORD = 0x0065
# 変換の面の名前（回転なし）
FLAT_SECTION = "Front"

_GROUP_HEAD = struct.Struct("<4fB")
_GROUP_COUNT = struct.Struct("<HHH")
_SHAPE = struct.Struct("<H6f4BB")


class VinylGroupError(ValueError):
    """バイナルグループを読めない（壊れている・知らない形）。"""


@dataclass
class GroupNode:
    """グループ 1 つ。children は GroupNode か図形の番号（shapes の位置）。"""
    index: int
    offset: int
    depth: int
    x: float
    y: float
    scale_x: float
    scale_y: float
    rotation: float
    flags: int
    mask_group: bool
    close_byte: int
    children: list[Any] = field(default_factory=list)
    shape_count: int = 0


@dataclass
class DecodedGroup:
    """読み取りの結果。shapes は描く順（先頭が一番下）。"""
    root: GroupNode
    shapes: list[dict[str, Any]]
    group_count: int
    max_depth: int
    payload_bytes: int
    close_byte_values: tuple[int, ...]
    owner_mark_count: int

    @property
    def mask_count(self) -> int:
        return sum(1 for shape in self.shapes if shape["mask"])

    @property
    def raster_count(self) -> int:
        return sum(1 for shape in self.shapes if shape["is_raster_logo"])


def read_group_payload(path: Path | str) -> bytes:
    """`C_group`（またはそのフォルダー）を展開して、gyvl の本文を返す。"""
    source = Path(path)
    if source.is_dir():
        source = source / GROUP_FILE_NAME
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise VinylGroupError(f"C_group を読めません: {type(exc).__name__}") from exc
    return unpack_group_bytes(data)


def unpack_group_bytes(data: bytes) -> bytes:
    """8 バイトの包み＋ zlib を展開する。包みの長さと中身が合わなければ止める。"""
    if len(data) < 8:
        raise VinylGroupError("C_group が短すぎます")
    packed_length, plain_length = struct.unpack_from("<II", data, 0)
    if packed_length != len(data) - 8:
        raise VinylGroupError("C_group の圧縮後の長さが包みと合いません")
    if plain_length > MAX_UNPACKED_BYTES:
        raise VinylGroupError("C_group の展開後の長さが上限を超えています")
    try:
        stream = zlib.decompressobj()
        payload = stream.decompress(data[8:], plain_length + 1)
        if stream.unconsumed_tail or not stream.eof or stream.unused_data:
            raise VinylGroupError("C_group の zlib の終わりが包みと合いません")
    except zlib.error as exc:
        raise VinylGroupError("C_group の zlib を展開できません") from exc
    if len(payload) != plain_length:
        raise VinylGroupError("C_group の展開後の長さが包みと合いません")
    if payload[:4] != MAGIC:
        raise VinylGroupError("C_group の中身が gyvl ではありません")
    return payload


class _Reader:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload
        self.shapes: list[dict[str, Any]] = []
        self.group_count = 0
        self.node_count = 0
        self.max_depth = 0
        self.close_bytes: set[int] = set()
        self.owner_marks = 0

    def read_group(self, offset: int, depth: int, parent: Affine, mask_depth: int, path: tuple[int, ...]) -> tuple[int, GroupNode]:
        data = self.payload
        if depth > MAX_DEPTH:
            raise VinylGroupError("グループの入れ子が深すぎます")
        if offset + 1 + _GROUP_HEAD.size > len(data) or data[offset] != GROUP_TAG:
            raise VinylGroupError(f"グループの先頭の印がありません（0x{offset:X}）")
        x, y, scale, rotation, flags = _GROUP_HEAD.unpack_from(data, offset + 1)
        if not all(map(math.isfinite, (x, y, scale, rotation))):
            raise VinylGroupError(f"グループの変換が数値ではありません（0x{offset:X}）")
        if flags & ~SUPPORTED_FLAGS:
            raise VinylGroupError(f"知らないグループの印 0x{flags:02X} です（0x{offset:X}）")
        cursor = offset + 1 + _GROUP_HEAD.size
        optional_eight = b""
        optional_four = b""
        if flags & 0x01:
            optional_eight = data[cursor:cursor + 8]
            cursor += 8
            self.owner_marks += 1
        if flags & 0x10:
            optional_four = data[cursor:cursor + 4]
            cursor += 4
        if cursor + _GROUP_COUNT.size > len(data) or len(optional_eight) not in (0, 8) or len(optional_four) not in (0, 4):
            raise VinylGroupError(f"グループの見出しが途中で切れています（0x{offset:X}）")
        child_count, bitmap_bytes, _control = _GROUP_COUNT.unpack_from(data, cursor)
        cursor += _GROUP_COUNT.size
        if child_count > MAX_CHILDREN or bitmap_bytes > (child_count + 7) // 8:
            raise VinylGroupError(f"グループの子の数・表の長さが不正です（0x{offset:X}）")
        bitmap = data[cursor:cursor + bitmap_bytes]
        if len(bitmap) != bitmap_bytes:
            raise VinylGroupError(f"グループの子の種類の表が途中で切れています（0x{offset:X}）")
        cursor += bitmap_bytes
        field_ = GroupField(offset, None, x, y, scale, rotation, flags, 0, child_count, bitmap,
                            optional_four, optional_eight, cursor - offset, depth)
        try:
            # ペイントの模様と同じ式（保存された向きのまま回す）
            world = parent.then_local(group_basis(field_, rotation_sign=1))
        except AffineTrialError as exc:
            raise VinylGroupError(f"グループの変換が範囲の外です（0x{offset:X}）") from exc
        scale_y = struct.unpack("<f", optional_four)[0] if optional_four else scale
        is_mask_group = flags == MASK_GROUP_FLAGS
        node = GroupNode(self.group_count, offset, depth, x, y, scale, scale_y, rotation, flags, is_mask_group, 0)
        self.group_count += 1
        self.max_depth = max(self.max_depth, depth)
        own_path = path + (node.index,)
        child_mask_depth = mask_depth + int(is_mask_group)
        before = len(self.shapes)
        for slot in range(child_count):
            self.node_count += 1
            if self.node_count > MAX_NODES:
                raise VinylGroupError("図形とグループの数が上限を超えています")
            is_group = slot // 8 < len(bitmap) and bool(bitmap[slot // 8] & (1 << (slot % 8)))
            if is_group:
                cursor, child = self.read_group(cursor, depth + 1, world, child_mask_depth, own_path)
                node.children.append(child)
            else:
                cursor = self.read_shape(cursor, world, child_mask_depth, own_path, flags)
                node.children.append(len(self.shapes) - 1)
        if cursor >= len(data) or data[cursor] not in (0, 1):
            raise VinylGroupError(f"グループの終わりの印がありません（0x{cursor:X}）")
        node.close_byte = data[cursor]
        self.close_bytes.add(node.close_byte)
        node.shape_count = len(self.shapes) - before
        return cursor + 1, node

    def read_shape(self, offset: int, parent: Affine, mask_depth: int, path: tuple[int, ...], parent_flags: int) -> int:
        data = self.payload
        if offset + 1 + _SHAPE.size > len(data) or data[offset] != SHAPE_TAG:
            raise VinylGroupError(f"図形の先頭の印がありません（0x{offset:X}）")
        (word, rotation, x, y, scale_x, scale_y, skew,
         blue, green, red, alpha, trailing) = _SHAPE.unpack_from(data, offset + 1)
        if word == 0:
            raise VinylGroupError(f"図形の番号が 0 です（0x{offset:X}）")
        if trailing not in (0, 1):
            raise VinylGroupError(f"図形の後ろの状態が 00・01 ではありません（0x{offset:X}）")
        leaf = ShapeField(FLAT_SECTION, offset, 1 + _SHAPE.size, word, x, y, scale_x, scale_y, rotation, skew,
                          (red, green, blue, alpha), None, path, 0, False)
        try:
            world = parent.then_local(shape_shear_candidate(leaf, rotation_sign=1))
        except SkewCandidateError as exc:
            raise VinylGroupError(f"図形の変換が範囲の外です（0x{offset:X}）") from exc
        if not math.isfinite(world.determinant) or abs(world.determinant) < 1e-20:
            raise VinylGroupError(f"図形の変換がつぶれています（0x{offset:X}）")
        _matrix, components = _candidate_components(world, FLAT_SECTION)
        if not all(math.isfinite(value) for value in components):
            raise VinylGroupError(f"図形の変換が数値ではありません（0x{offset:X}）")
        # 切り抜きの決まりはペイントの模様と同じ：切り抜きのグループ（0x60）の中は全部、
        # 記録の後ろの状態が 01 の図形は色を問わず切り抜き。
        record_mask = trailing == 1
        is_mask = bool(mask_depth or record_mask)
        mask_source = ("group+record" if mask_depth and record_mask else
                       "group" if mask_depth else "record" if record_mask else "none")
        raw_word = reference_word_alias(word) & 0xFFFF
        raster = bool(word & 0x8000)
        type_word = RASTER_LOGO_WORD if raster else raw_word
        self.shapes.append({
            "type": 0x100000 + type_word,
            "type_word": type_word,
            "type_word_hex": f"0x{type_word:04x}",
            "data": [*(float(value) for value in components), 1.0 if is_mask else 0.0],
            "color": [red, green, blue, alpha],
            "mask": is_mask,
            "mask_source": mask_source,
            "mask_group_depth": mask_depth,
            "group_depth": len(path) - 1,
            "source_offset": offset,
            "is_raster_logo": raster,
            "raster_id": (word & 0x7FFF) if raster else None,
            "source_raw_type_word": raw_word,
            "group_path": list(path),
            "local": [x, y, scale_x, scale_y, rotation, skew],
        })
        return offset + 1 + _SHAPE.size


def decode_group_payload(payload: bytes) -> DecodedGroup:
    """gyvl の本文を、グループの木と図形の一覧にする。最後のバイトまで使い切らなければ止める。"""
    if type(payload) is not bytes:
        raise TypeError("payload must be bytes")
    if len(payload) < 12 or payload[:4] != MAGIC:
        raise VinylGroupError("gyvl の見出しがありません")
    version = struct.unpack_from("<I", payload, 4)[0]
    if version != SUPPORTED_VERSION:
        raise VinylGroupError(f"知らない gyvl の版 {version} です")
    reader = _Reader(payload)
    try:
        end, root = reader.read_group(12, 0, Affine(), 0, ())
    except (struct.error, IndexError) as exc:
        raise VinylGroupError("C_group が途中で切れています") from exc
    if end != len(payload):
        raise VinylGroupError(f"C_group の後ろに読めないバイトが {len(payload) - end} あります")
    return DecodedGroup(root, reader.shapes, reader.group_count, reader.max_depth, len(payload),
                        tuple(sorted(reader.close_bytes)), reader.owner_marks)


def decode_group_file(path: Path | str) -> DecodedGroup:
    return decode_group_payload(read_group_payload(path))


def tree_summary(node: GroupNode) -> dict[str, Any]:
    """ページに渡す木（グループと、図形の番号）。"""
    return {
        "g": node.index,
        "flags": node.flags,
        "mask": node.mask_group,
        "shapes": node.shape_count,
        "t": [node.x, node.y, node.scale_x, node.scale_y, node.rotation],
        "c": [tree_summary(child) if isinstance(child, GroupNode) else child for child in node.children],
    }
