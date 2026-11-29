"""原本タイヤの UV の合わせを、自前の部品（Rust、tire_uv.rs、native_kernels）で行う包み（2026-11-23）。

- source_tire_mesh_uv_affine.mesh_affines が、原本 ModelBin の MeshBlob と車体の GLB のタイヤの primitive が同じ物か
  （UV 4 ch が頂点ごとに |差| <= 1e-6 で合うか）を決めるときに使う。今までは source_tire_uv_bridge._attrs が
  頂点ごとに Python で読んでいた（タイヤ 12 個 × 4 ch × 数千頂点で 1 台あたり約 30 ms）。
- ModelBin の束・頂点レイアウト・バッファーの見出しの解読は、今までと同じ wheel_morph_internal の処理で行い、
  部品には位置と長さだけを渡す。_attrs が例外を出す入力（索引バッファーが一意でない・TEXCOORD の形式が
  未解析など）では None を返し、呼び出し側が今までの Python の処理を使う（例外とその文言も今までどおり）。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（突き合わせの試験で使う）。
"""
from __future__ import annotations

import ctypes

import numpy as np

from . import native_kernels
from . import wheel_morph_internal as wm

# R16G16_UNORM（DXGI 35）。_attrs が受け付ける TEXCOORD の形式はこれだけ
_TEXCOORD_FORMAT = 35
# np.allclose(..., atol=1e-6, rtol=0) と同じ許す差
TOLERANCE = 1e-6


class TireUvChannel(ctypes.Structure):
    """UV の ch 1 つ分（Rust の tire_uv.rs の TireUvChannel と同じ並び）。"""
    _fields_ = [("data", ctypes.c_void_p), ("len", ctypes.c_uint64), ("stride", ctypes.c_uint64),
                ("base", ctypes.c_int64), ("expected", ctypes.c_void_p)]


class TireUvParams(ctypes.Structure):
    """メッシュ 1 つ分（Rust の TireUvParams と同じ並び）。"""
    _fields_ = [("index_offset", ctypes.c_uint64), ("index_count", ctypes.c_uint64), ("index_width", ctypes.c_uint32),
                ("channel_count", ctypes.c_uint32), ("indexed_vertex_offset", ctypes.c_int64),
                ("expected_count", ctypes.c_uint64), ("tolerance", ctypes.c_float), ("reserved", ctypes.c_uint32)]


class TireUvResult(ctypes.Structure):
    """結果（Rust の TireUvResult と同じ並び）。"""
    _fields_ = [("matched", ctypes.c_uint32), ("mismatched_channel", ctypes.c_int32), ("first", ctypes.c_uint64),
                ("count", ctypes.c_uint64)]


def _texcoord_elements(blobs: list, mesh) -> list | None:
    """_attrs と同じ手順で頂点レイアウトを決め、TEXCOORD 0〜3 の要素（形式 35）を返す。決められなければ None。"""
    layouts = [b for b in blobs if b.tag in {wm._TAG_VLAY, wm._TAG_ILAY}]
    layout_by_id = {int(b.identifier): wm._parse_layout(b) for b in layouts if b.identifier is not None}
    layout = layout_by_id.get(mesh.vertex_layout_index)
    if layout is None and 0 <= mesh.vertex_layout_index < len(layouts):
        layout = wm._parse_layout(layouts[mesh.vertex_layout_index])
    if layout is None:
        return None
    elements = []
    for channel in range(4):
        found = [e for e in layout if e.semantic == "TEXCOORD" and e.semantic_index == channel]
        if len(found) != 1 or found[0].fmt != _TEXCOORD_FORMAT:
            return None
        elements.append(found[0])
    return elements


def _vertex_buffer(blobs: list, buffers: dict, usage):
    """_read_vertex_components と同じ手順で頂点バッファーを決める。無ければ None。"""
    buffer = buffers.get(usage.index)
    if buffer is None and 0 <= usage.index < len(blobs) and blobs[usage.index].tag == wm._TAG_VERB:
        buffer = wm._parse_buffer(blobs[usage.index])
    return buffer


def mesh_uv_matches(blobs: list, mesh, expected_uvs: dict) -> bool | None:
    """原本 MeshBlob の UV 4 ch が、GLB の UV（expected_uvs[ch]：float32 の (頂点数, 2)）と合うか。

    True・False は判定できたとき（_attrs の結果と np.allclose で比べたのと同じ）。None は部品が無い・部品が扱わない
    入力で、呼び出し側は今までの Python の処理を使う。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    try:
        expected = [np.ascontiguousarray(expected_uvs[channel], dtype=np.float32) for channel in range(4)]
    except (KeyError, TypeError, ValueError):
        return None
    shape = expected[0].shape
    if len(shape) != 2 or shape[1] != 2 or any(array.shape != shape for array in expected):
        # ch ごとに頂点数が違う GLB は、今までの処理（np.allclose の例外）に任せる
        return None
    try:
        index_blobs = [b for b in blobs if b.tag == wm._TAG_INDB]
        if len(index_blobs) != 1:
            return None
        index_buffer = wm._parse_buffer(index_blobs[0])
        elements = _texcoord_elements(blobs, mesh)
        if elements is None:
            return None
        buffers = {int(b.identifier): wm._parse_buffer(b) for b in blobs if b.tag == wm._TAG_VERB and b.identifier is not None}
        channels = (TireUvChannel * 4)()
        keep: list = []  # 部品を呼んでいる間、バイト列を生かしておく
        for channel, element in enumerate(elements):
            usage = next((u for u in mesh.usages if u.input_slot == element.input_slot), None)
            if usage is None:
                return None
            buffer = _vertex_buffer(blobs, buffers, usage)
            if buffer is None:
                return None
            stride = buffer.stride or usage.stride
            if stride <= 0:
                return None
            raw = np.frombuffer(buffer.raw, dtype=np.uint8)
            keep.append(raw)
            channels[channel] = TireUvChannel(raw.ctypes.data, len(raw), int(stride),
                                              int(usage.offset) + int(element.offset), expected[channel].ctypes.data)
    except wm.WheelMorphInternalError:
        return None
    width = 4 if mesh.is_32bit_indices else 2
    start = int(mesh.index_buffer_offset) + int(mesh.index_draw_offset) * width
    if mesh.index_count <= 0 or start < 0:
        return None
    index_raw = np.frombuffer(index_buffer.raw, dtype=np.uint8)
    params = TireUvParams(start, int(mesh.index_count), width, 4, int(mesh.indexed_vertex_offset), int(shape[0]),
                          TOLERANCE, 0)
    result = TireUvResult()
    code = lib.lo4_tire_uv_match(index_raw.ctypes.data, len(index_raw), ctypes.byref(params), channels,
                                 ctypes.byref(result))
    del keep
    if code != 0:
        return None
    return bool(result.matched)
