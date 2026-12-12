"""車の動きの記録（carclips_<ID>.clipd）の中の、圧縮した骨の動きの塊を展開する（2026-12-07）。

塊は、骨ごとの回転・位置・大きさを一様の間隔の標本で持つ形（形式の版 10、型 12）。ここでは、ゲームの原本に
現れる形だけを扱う。
- 回転：w を落とした 3 成分を、塊の範囲と区切りの範囲で縮めた可変のビット幅で持つ（回転の形式 3）
- 位置・大きさ：同じく可変のビット幅（形式 1）
- 区切り（segment）は 1 つ以上。外のデータベース・間引いた標本の形は扱わない（ClipDecodeError）

標本 s の骨 t の値は、区切りを選び、ビットの並び（上位のビットから）から取り出し、区切りの範囲（8 ビット）と
塊の範囲（32 ビットの小数）を順に戻して求める。回転は w を √|1 − x² − y² − z²| で戻し、長さ 1 に直す。
計算は 32 ビットの小数でなく Python の小数（64 ビット）で行う（展開の結果との差は 1e-6 より小さい）。

自前の部品（lo4fh6_native の clip_decode.rs、lo4_clip_decode）が同じ計算をする。部品が無いときはこちらを使う。
形の調べの出典は src/viewer の外（変更の記録）に書く。
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass

CLIP_TAG = 0xAC11AC11
CLIP_VERSION = 10
TRACK_TYPE_TRANSFORM = 12
_ROTATION_VARIABLE = 3
_VECTOR_VARIABLE = 1
# 生の 32 ビットの小数で持つ印（ビット幅の値が 31）
_RAW_BITS = 31
_HEADER = struct.Struct("<IIIHBBIIfI")  # 大きさ・照合値・印・版・方式・型・骨の数・標本の数・標本の速さ・旗
_TRANSFORM = struct.Struct("<8I5i")
_SEGMENT = struct.Struct("<3Ii")
_TRANSFORM_AT = 32
_TRANSFORM_SIZE = 52
# 骨の種類（2 ビット）：既定の値・一定・動く
_DEFAULT, _CONSTANT, _ANIMATED = 0, 1, 2


class ClipDecodeError(ValueError):
    """展開できない塊（形が違う・扱わない形式・壊れている）。"""


@dataclass(frozen=True)
class ClipPoses:
    tracks: int
    samples: int
    rate: float
    # values[s][t] = (qx, qy, qz, qw, tx, ty, tz, sx, sy, sz)
    values: list


def fnv1a_32(data: bytes) -> int:
    value = 0x811C9DC5
    for byte in data:
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return value


def fnv1a_64(text: str) -> int:
    """骨の名前の照合値（動きの記録が骨を指す値）。"""
    value = 0xCBF29CE484222325
    for byte in text.encode("utf-8"):
        value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def _align(value: int, size: int) -> int:
    return (value + size - 1) // size * size


def _f32s(data: bytes, at: int, count: int) -> tuple:
    if at < 0 or at + 4 * count > len(data):
        raise ClipDecodeError("塊の外を読む位置です")
    return struct.unpack_from(f"<{count}f", data, at)


def _bits(data: bytes, bit_offset: int, count: int) -> int:
    """上位のビットから並んだビット列の、bit_offset から count ビットの値。"""
    end = bit_offset + count
    first, last = bit_offset >> 3, (end + 7) >> 3
    if last > len(data):
        raise ClipDecodeError("動きのデータの外を読む位置です")
    chunk = int.from_bytes(data[first:last], "big")
    return (chunk >> ((last << 3) - end)) & ((1 << count) - 1)


def _unpack3(data: bytes, bit_offset: int, bits: int) -> tuple[float, float, float]:
    scale = 1.0 / float((1 << bits) - 1)
    return tuple(_bits(data, bit_offset + bits * k, bits) * scale for k in range(3))  # type: ignore[return-value]


def _raw3(data: bytes, bit_offset: int) -> tuple[float, float, float]:
    return tuple(struct.unpack("<f", struct.pack("<I", _bits(data, bit_offset + 32 * k, 32)))[0]
                 for k in range(3))  # type: ignore[return-value]


def _quat_from_xyz(x: float, y: float, z: float) -> tuple[float, float, float, float]:
    w = math.sqrt(abs(1.0 - x * x - y * y - z * z))
    length = math.sqrt(x * x + y * y + z * z + w * w)
    if not length > 0.0:
        raise ClipDecodeError("回転の長さが 0 です")
    return x / length, y / length, z / length, w / length


def decode_clip(blob: bytes) -> ClipPoses:
    """塊（大きさの 4 バイトから）を展開し、全標本・全骨の回転・位置・大きさを返す。"""
    data = bytes(blob)
    if len(data) < _TRANSFORM_AT + _TRANSFORM_SIZE:
        raise ClipDecodeError("塊が短すぎます")
    size, digest, tag, version, algorithm, track_type, tracks, samples, rate, misc = _HEADER.unpack_from(data, 0)
    if tag != CLIP_TAG:
        raise ClipDecodeError("塊の印が違います")
    if size > len(data) or size < _TRANSFORM_AT + _TRANSFORM_SIZE:
        raise ClipDecodeError("塊の大きさが合いません")
    data = data[:size]
    if fnv1a_32(data[8:]) != digest:
        raise ClipDecodeError("塊の照合値が合いません")
    if version != CLIP_VERSION or algorithm != 0 or track_type != TRACK_TYPE_TRANSFORM:
        raise ClipDecodeError(f"扱わない形式です（版 {version}・方式 {algorithm}・型 {track_type}）")
    has_scale = bool(misc & 1)
    default_scale = float((misc >> 1) & 1)
    scale_format = (misc >> 2) & 1
    translation_format = (misc >> 3) & 1
    rotation_format = (misc >> 4) & 15
    if (rotation_format != _ROTATION_VARIABLE or translation_format != _VECTOR_VARIABLE
            or (has_scale and scale_format != _VECTOR_VARIABLE) or misc & (1 << 8) or misc & (1 << 10)):
        raise ClipDecodeError(f"扱わない詰め方です（旗 0x{misc:08x}）")
    if not 1 <= tracks <= 4096 or not 1 <= samples <= 100000 or not (rate > 0.0 and math.isfinite(rate)):
        raise ClipDecodeError("骨・標本の数が範囲の外です")
    (segments, variable_count, rotation_count, translation_count, scale_count, constant_rotations,
     constant_translations, constant_scales, database_at, segment_headers_at, types_at, constant_at,
     range_at) = _TRANSFORM.unpack_from(data, _TRANSFORM_AT)
    if not has_scale:
        scale_count = constant_scales = 0
    if not 1 <= segments <= samples or database_at not in (0, -1):
        raise ClipDecodeError("区切りの数が合いません")
    base = _TRANSFORM_AT
    if segments > 1:
        starts = list(struct.unpack_from(f"<{segments}I", data, base + _TRANSFORM_SIZE))
        if starts[0] != 0 or any(b <= a for a, b in zip(starts, starts[1:])) or starts[-1] >= samples:
            raise ClipDecodeError("区切りの始まりが合いません")
    else:
        starts = [0]
    headers = []
    for index in range(segments):
        at = base + segment_headers_at + _SEGMENT.size * index
        if at < 0 or at + _SEGMENT.size > size:
            raise ClipDecodeError("区切りの見出しの位置が外です")
        headers.append(_SEGMENT.unpack_from(data, at))
    # 骨の種類（回転・位置・大きさの順に、16 本ずつ 32 ビットに詰めてある。上位のビットから）
    entries = (tracks + 15) // 16
    kinds_count = entries * (3 if has_scale else 2)
    at = base + types_at
    if at < 0 or at + 4 * kinds_count > size:
        raise ClipDecodeError("骨の種類の位置が外です")
    packed = struct.unpack_from(f"<{kinds_count}I", data, at)

    def kinds(group: int) -> list[int]:
        return [(packed[group * entries + t // 16] >> (30 - 2 * (t % 16))) & 3 for t in range(tracks)]

    rotation_kinds = kinds(0)
    translation_kinds = kinds(1)
    scale_kinds = kinds(2) if has_scale else [_DEFAULT] * tracks
    if (rotation_kinds.count(_ANIMATED) != rotation_count or translation_kinds.count(_ANIMATED) != translation_count
            or scale_kinds.count(_ANIMATED) != scale_count or rotation_kinds.count(_CONSTANT) != constant_rotations
            or translation_kinds.count(_CONSTANT) != constant_translations
            or scale_kinds.count(_CONSTANT) != constant_scales or 3 in rotation_kinds + translation_kinds + scale_kinds):
        raise ClipDecodeError("骨の種類の数が見出しと合いません")
    # 一定の値：回転は 4 本ずつ x・y・z の並び、位置・大きさは 1 本ずつ x・y・z
    at = base + constant_at
    constant_rotation_values = []
    left = constant_rotations
    while left:
        group = min(4, left)
        values = _f32s(data, at, 3 * group)
        for k in range(group):
            constant_rotation_values.append(_quat_from_xyz(values[k], values[group + k], values[2 * group + k]))
        at += 12 * group
        left -= group
    constant_translation_values = [_f32s(data, at + 12 * k, 3) for k in range(constant_translations)]
    at += 12 * constant_translations
    constant_scale_values = [_f32s(data, at + 12 * k, 3) for k in range(constant_scales)]
    # 塊の範囲：回転は 4 本ずつ（最小 x・y・z、幅 x・y・z の並び）、位置・大きさは 1 本ずつ（最小 3・幅 3）
    at = base + range_at
    rotation_ranges = []
    left = rotation_count
    while left:
        group = min(4, left)
        values = _f32s(data, at, 6 * group)
        for k in range(group):
            rotation_ranges.append(((values[k], values[group + k], values[2 * group + k]),
                                    (values[3 * group + k], values[4 * group + k], values[5 * group + k])))
        at += 24 * group
        left -= group
    translation_ranges = []
    for _ in range(translation_count):
        values = _f32s(data, at, 6)
        translation_ranges.append((values[:3], values[3:]))
        at += 24
    scale_ranges = []
    for _ in range(scale_count):
        values = _f32s(data, at, 6)
        scale_ranges.append((values[:3], values[3:]))
        at += 24
    rotation_padded = _align(rotation_count, 4)
    if variable_count < rotation_padded + translation_count + scale_count:
        raise ClipDecodeError("可変の骨の数が合いません")
    multiple = segments > 1
    segment_views = []
    for pose_bits, rotation_bits, translation_bits, data_at in headers:
        start = base + data_at
        formats_at = start
        ranges_at = _align(formats_at + variable_count, 2)
        animated_at = _align(ranges_at + (6 * variable_count if multiple else 0), 4)
        if start < 0 or animated_at > size:
            raise ClipDecodeError("区切りのデータの位置が外です")
        segment_views.append((pose_bits, rotation_bits, translation_bits, formats_at, ranges_at, animated_at))

    values = []
    for sample in range(samples):
        segment = max(index for index, first in enumerate(starts) if first <= sample)
        view = segment_views[segment]
        pose_bits, rotation_bits, translation_bits, formats_at, ranges_at, animated_at = view
        animated = data[animated_at:size]
        bit = (sample - starts[segment]) * pose_bits
        rotations = []
        for index in range(rotation_count):
            bits = data[formats_at + index]
            group, lane = divmod(index, 4)
            seg = ranges_at + 24 * group + lane
            if bits == 0:
                if not multiple:
                    raise ClipDecodeError("区切りが 1 つの塊に一定のビット幅があります")
                xyz = ((data[seg] << 8 | data[seg + 4]) / 65535.0, (data[seg + 8] << 8 | data[seg + 12]) / 65535.0,
                       (data[seg + 16] << 8 | data[seg + 20]) / 65535.0)
                use_segment, use_clip = False, True
            elif bits == _RAW_BITS:
                xyz = _raw3(animated, bit)
                bit += 96
                use_segment, use_clip = False, False
            elif bits > 23:
                raise ClipDecodeError("ビット幅が範囲の外です")
            else:
                xyz = _unpack3(animated, bit, bits)
                bit += 3 * bits
                use_segment, use_clip = multiple, True
            if use_segment:
                xyz = tuple(xyz[k] * (data[seg + 12 + 4 * k] / 255.0) + data[seg + 4 * k] / 255.0 for k in range(3))
            if use_clip:
                low, wide = rotation_ranges[index]
                xyz = tuple(xyz[k] * wide[k] + low[k] for k in range(3))
            rotations.append(_quat_from_xyz(*xyz))
        bit = (sample - starts[segment]) * pose_bits + rotation_bits
        translations = []
        for index in range(translation_count):
            bits = data[formats_at + rotation_padded + index]
            segment_range_at = ranges_at + 6 * (rotation_padded + index)
            value, raw, skip_segment, used = _vector_sample(data, animated, bit, bits, segment_range_at, multiple)
            bit += used
            if not raw:
                low, wide = translation_ranges[index]
                value = tuple(value[k] * wide[k] + low[k] for k in range(3))
            translations.append(value)
        bit = (sample - starts[segment]) * pose_bits + rotation_bits + translation_bits
        scales = []
        for index in range(scale_count):
            bits = data[formats_at + rotation_padded + translation_count + index]
            segment_range_at = ranges_at + 6 * (rotation_padded + translation_count + index)
            value, raw, skip_segment, used = _vector_sample(data, animated, bit, bits, segment_range_at, multiple)
            bit += used
            if not raw:
                low, wide = scale_ranges[index]
                value = tuple(value[k] * wide[k] + low[k] for k in range(3))
            scales.append(value)
        row = []
        counters = [0, 0, 0, 0, 0, 0]
        for track in range(tracks):
            kind = rotation_kinds[track]
            if kind == _ANIMATED:
                q = rotations[counters[0]]
                counters[0] += 1
            elif kind == _CONSTANT:
                q = constant_rotation_values[counters[1]]
                counters[1] += 1
            else:
                q = (0.0, 0.0, 0.0, 1.0)
            kind = translation_kinds[track]
            if kind == _ANIMATED:
                t = translations[counters[2]]
                counters[2] += 1
            elif kind == _CONSTANT:
                t = constant_translation_values[counters[3]]
                counters[3] += 1
            else:
                t = (0.0, 0.0, 0.0)
            kind = scale_kinds[track]
            if kind == _ANIMATED:
                sc = scales[counters[4]]
                counters[4] += 1
            elif kind == _CONSTANT:
                sc = constant_scale_values[counters[5]]
                counters[5] += 1
            else:
                sc = (default_scale, default_scale, default_scale)
            row.append(tuple(q) + tuple(t) + tuple(sc))
        values.append(row)
    for row in values:
        for item in row:
            if not all(math.isfinite(v) for v in item):
                raise ClipDecodeError("展開した値が有限でありません")
    return ClipPoses(tracks=tracks, samples=samples, rate=float(rate), values=values)


def _vector_sample(data: bytes, animated: bytes, bit: int, bits: int, segment_range_at: int, multiple: bool):
    """位置・大きさの動く骨 1 本の標本（値・生か・区切りの範囲を飛ばしたか・使ったビット数）。"""
    if bits == 0:
        if not multiple:
            raise ClipDecodeError("区切りが 1 つの塊に一定のビット幅があります")
        return tuple(v / 65535.0 for v in struct.unpack_from("<3H", data, segment_range_at)), False, True, 0
    if bits == _RAW_BITS:
        return _raw3(animated, bit), True, True, 96
    if bits > 23:
        raise ClipDecodeError("ビット幅が範囲の外です")
    value = _unpack3(animated, bit, bits)
    if multiple:
        low = data[segment_range_at:segment_range_at + 3]
        wide = data[segment_range_at + 3:segment_range_at + 6]
        value = tuple(value[k] * (wide[k] / 255.0) + low[k] / 255.0 for k in range(3))
    return value, False, False, 3 * bits


def _native_decode(blob: bytes) -> ClipPoses | None:
    """自前の部品（lo4_clip_decode）で展開する。部品が無い・扱わない形なら None。"""
    from . import native_kernels
    library = native_kernels.library()
    if library is None:
        return None
    data = bytes(blob)
    out = native_kernels._buffer_call(library.lo4_clip_decode, (data, len(data)), 16 + 40 * 64 * 64)
    if out is None or len(out) < 16:
        return None
    tracks, samples, rate, _zero = struct.unpack_from("<IIfI", out, 0)
    if len(out) != 16 + 40 * tracks * samples:
        return None
    flat = struct.unpack_from(f"<{10 * tracks * samples}f", out, 16)
    values = [[flat[(s * tracks + t) * 10:(s * tracks + t) * 10 + 10] for t in range(tracks)] for s in range(samples)]
    return ClipPoses(tracks=tracks, samples=samples, rate=rate, values=values)


def clip_poses(blob: bytes) -> ClipPoses:
    """塊を展開する（部品があれば部品、無ければ decode_clip）。展開できなければ ClipDecodeError。"""
    result = _native_decode(blob)
    return result if result is not None else decode_clip(blob)
