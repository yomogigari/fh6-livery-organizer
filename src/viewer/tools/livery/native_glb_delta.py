"""GLB の差分（glb_delta）の計算の部分を、自前の部品（Rust、native_kernels）で行う包み（2026-11-23）。

- 部品（glb_delta.rs）が行うのは、make_delta の区切りの計算（_chunks・_views・_prefix_delta と区画の照らし合わせ）と、
  apply_delta の組み立て直し。ファイルの読み書き・共有の置き場・SHA-256・zlib・目録（JSON）は glb_delta.py に残す。
- ここの関数は、部品が使えない・部品が扱わない入力のときは None を返す。呼び出し側は今までの Python の処理を使う
  （結果は同じ。例外とその文言も今までの Python の処理が出す）。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（突き合わせの試験で使う）。
"""
from __future__ import annotations

import ctypes
import struct

from . import native_kernels
from .native_glb import _take_bytes

_HEADER = struct.Struct("<QQ")
_KINDS = {0: "o", 1: "b", 2: "s"}
_KIND_CODES = {"o": 0, "b": 1, "s": 2}


def _bytes(data) -> bytes:
    return data if type(data) is bytes else bytes(data)


def plan_delta(target, base, shared_min: int) -> tuple[bool, list[list], memoryview] | None:
    """make_delta の区切り（近道を使ったか、区画 [種類, 位置, 長さ] の一覧、自前のバイト列）。扱えなければ None。

    区画の種類 "s"（共有の区画）の位置は target の中の位置。呼び出し側が共有の置き場に置いて名前に差し替える。
    shared_min が 0 なら共有の区画を作らない。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    target, base = _bytes(target), _bytes(base)
    size = ctypes.c_size_t(0)
    buffer = lib.lo4_glb_delta_plan(target, len(target), base, len(base), int(shared_min), ctypes.byref(size))
    if not buffer:
        return None
    try:
        data = _take_bytes(lib.lo4_buffer_take, (buffer,), int(size.value))
    finally:
        lib.lo4_buffer_free(buffer)
    if data is None or len(data) < _HEADER.size:
        return None
    prefix, count = _HEADER.unpack_from(data)
    body = _HEADER.size + 24 * count
    if len(data) < body:
        return None
    values = struct.unpack_from(f"<{3 * count}q", data, _HEADER.size)
    segments = []
    for index in range(count):
        kind = _KINDS.get(values[3 * index])
        if kind is None:
            return None
        segments.append([kind, values[3 * index + 1], values[3 * index + 2]])
    return bool(prefix), segments, memoryview(data)[body:]


def assemble(base, own, segments: list, blobs: list[bytes], total: int) -> bytes | None:
    """apply_delta の組み立て直し。segments は [種類, 位置, 長さ]（種類 "s" の位置は blobs の番号）。

    出来上がりは total バイトのはず。扱えない（参照が範囲の外・長さが合わない）なら None。
    """
    lib = native_kernels.library()
    if lib is None:
        return None
    base, own = _bytes(base), _bytes(own)
    count = len(segments)
    values = []
    for kind, position, length in segments:
        code = _KIND_CODES.get(kind)
        if code is None:
            return None
        values.extend((code, int(position), int(length)))
    array = (ctypes.c_int64 * max(3 * count, 1))(*values)
    pointers = (ctypes.c_char_p * max(len(blobs), 1))(*blobs)
    lengths = (ctypes.c_size_t * max(len(blobs), 1))(*[len(blob) for blob in blobs])
    return _take_bytes(lib.lo4_glb_delta_assemble,
                       (base, len(base), own, len(own), pointers, lengths, len(blobs), array, count), int(total))
