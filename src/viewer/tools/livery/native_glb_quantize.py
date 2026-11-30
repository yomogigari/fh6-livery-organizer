"""車体の形の GLB の頂点の数値を詰める処理を、自前の部品（Rust、glb_quantize.rs）で行う包み（2026-11-28）。

glb_quantize.quantize_glb_python と同じバイト列を返す。部品が無い・古い・扱わない形（Python と同じ結果を保てない
形）は NOT_HANDLED を返し、呼び出し側は Python の処理で行う。詰める物が無いときは None。
環境変数 LO4FH6_NATIVE=0 で部品を使わない（native_kernels が読み込まない）。
"""
from __future__ import annotations

import ctypes

from . import native_kernels

NOT_HANDLED = object()
_DECLARED: dict = {}


def _function(name: str = "lo4_glb_quantize"):
    lib = native_kernels.library()
    if lib is None:
        return None
    key = (id(lib), name)
    found = _DECLARED.get(key)
    if found is not None and found[0] is lib:
        return found
    try:
        function = getattr(lib, name)
    except AttributeError:
        return None
    function.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t),
                         ctypes.POINTER(ctypes.c_int32)]
    function.restype = ctypes.c_void_p
    found = (lib, function)
    _DECLARED[key] = found
    return found


def quantize(glb: bytes, wheel_pass: bool = False):
    """詰めた GLB（bytes）・詰める物が無い（None）・部品で扱わない（NOT_HANDLED）。wheel_pass はホイールの段
    （glb_quantize.quantize_wheel_glb。部品の lo4_glb_quantize_wheel）。"""
    found = _function("lo4_glb_quantize_wheel" if wheel_pass else "lo4_glb_quantize")
    if found is None or type(glb) is not bytes or not glb:
        return NOT_HANDLED
    lib, function = found
    from .native_glb import _take_bytes
    size = ctypes.c_size_t(0)
    status = ctypes.c_int32(-1)
    buffer = function(glb, len(glb), ctypes.byref(size), ctypes.byref(status))
    if not buffer:
        return None if status.value == 1 else NOT_HANDLED
    try:
        out = _take_bytes(lib.lo4_buffer_take, (buffer,), int(size.value))
    finally:
        lib.lo4_buffer_free(buffer)
    return NOT_HANDLED if out is None else out
