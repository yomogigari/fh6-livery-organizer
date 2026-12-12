"""車体の形の GLB の組み立てを、自前の部品（Rust、convert_stock.rs）の「変換の場」でまとめて行う包み（2026-11-28）。

source_stock_glb.build_research_stock_geometry_glb の製品の道（静止の部品・変形の入力なし・Shader の照合なし）で、
置き場所ごとに Python で回していた次の流れを、置き場所 1 つにつき 1 回の呼び出しにする。
- 選んだ Mesh の見出しの解読、IndB・VerB・VLay の解決と確かめ（native_mesh_geometry.NativeMeshPlanner と同じ）
- メッシュの形（mesh.rs）、役割・隠す面・材質・記録（convert_select.rs）
- BIN・bufferView・accessor・node・mesh の記録（_Writer.append_native と同じ）、数え上げ
最後に、数え上げと除いた Mesh の記録を 1 回で受け取り、GLB（文書の JSON と BIN）を部品が組み立てる。
Mesh ごとの辞書・バイト列・JSON を Python で作らない。

- 部品が無い・扱えない入力（Python の処理が例外を出す入力、部品が扱わないメッシュ）は None を返す。呼び出し側は、
  車 1 台を今までの処理（native_convert_select・native_mesh_geometry・native_convert_glb、無ければ Python）でやり直す。
  出来上がり・例外とその文言は、今までの処理と同じになる。
- pack で組み立てた GLB は、native_convert_glb.functional_from_research が同じ場から書き換えて組み立て直す
  （場面の extras と作り手の名前だけを変える）。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（native_kernels が読み込まない）。
"""
from __future__ import annotations

import ctypes
import json
from array import array

import numpy as np

from . import native_convert_glb, native_kernels

_DECLARED: dict = {}
_FUNCTIONS = ("lo4_stock_new", "lo4_stock_free", "lo4_stock_model", "lo4_stock_instance", "lo4_stock_report",
              "lo4_stock_pack", "lo4_stock_take", "lo4_stock_bone_alias")


def _library():
    """変換の場の関数を宣言した部品（無い・古い部品なら None）。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    found = _DECLARED.get(id(lib))
    if found is not None and found is lib:
        return lib
    if not all(hasattr(lib, name) for name in _FUNCTIONS):
        return None
    size_p = ctypes.POINTER(ctypes.c_size_t)
    lib.lo4_stock_new.argtypes = [ctypes.c_uint64]
    lib.lo4_stock_new.restype = ctypes.c_void_p
    lib.lo4_stock_free.argtypes = [ctypes.c_void_p]
    lib.lo4_stock_free.restype = None
    lib.lo4_stock_model.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    lib.lo4_stock_model.restype = ctypes.c_int64
    lib.lo4_stock_instance.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t,
                                       ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.c_size_t]
    lib.lo4_stock_instance.restype = ctypes.c_int64
    lib.lo4_stock_report.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, size_p]
    lib.lo4_stock_report.restype = ctypes.c_int64
    lib.lo4_stock_pack.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_int32,
                                   ctypes.c_uint64]
    lib.lo4_stock_pack.restype = ctypes.c_int64
    lib.lo4_stock_take.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, size_p]
    lib.lo4_stock_take.restype = ctypes.c_int64
    lib.lo4_stock_bone_alias.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_int32]
    lib.lo4_stock_bone_alias.restype = ctypes.c_int64
    _DECLARED[id(lib)] = lib
    return lib


def available() -> bool:
    return _library() is not None


class StockSession:
    """1 台の変換の間だけ生きる、部品の中の変換の場。"""

    def __init__(self, lib, handle, select, limit: int) -> None:
        self._lib = lib
        self._handle = handle
        self._select = select  # native_convert_select.NativeSelectPlanner（入力の前半を詰める）
        self._limit = limit
        self._feow = 0
        self.mesh_count = 0

    def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle:
            try:
                self._lib.lo4_stock_free(handle)
            except Exception:  # noqa: BLE001  終了の途中で部品が外れていても、何もしない
                pass

    def __del__(self) -> None:
        self.close()

    def model(self, raw, bones) -> int | None:
        """ModelBin 1 つを場に覚えさせる。bones は骨の世界の行列（4×4）の一覧。戻り値は ModelBin の番号。"""
        if self._handle is None or type(raw) is not bytes:
            return None
        try:
            world = np.ascontiguousarray(bones, dtype="<f8")
        except (TypeError, ValueError):
            return None
        if world.size:
            if world.ndim != 3 or world.shape[1:] != (4, 4):
                return None
            count, pointer = world.shape[0], world.ctypes.data
        else:
            count, pointer = 0, None
        index = self._lib.lo4_stock_model(self._handle, raw, len(raw), pointer, count)
        return index if index >= 0 else None

    def bone_alias(self, model: int, blob: int, bone: int) -> bool:
        """覚えた ModelBin の塊 blob の、記録の骨の名前（lo4fh6_original_rigid_bone_name）に使う骨の番号を bone にする
        （根に載りスキンで動くメッシュの付け先の骨。2026-12-08）。扱えなければ False。"""
        if self._handle is None:
            return False
        return self._lib.lo4_stock_bone_alias(self._handle, model, blob, bone) == 0

    def instance(self, model: int, raw, picks: array, instance_matrix, **head) -> tuple[int, int] | None:
        """置き場所 1 つ分。picks は描く Mesh の塊の番号（array("I")、描く順）。head は NativeSelectPlanner.head_parts の引数。

        戻り値は (GLB に書いた Mesh の数, 有効な三角形が無く除いた Mesh の数)。扱えなければ None（場は使えなくなる）。
        """
        if self._handle is None or type(raw) is not bytes:
            return None
        parts = self._select.head_parts(**head)
        if parts is None:
            return None
        parts.append(b"\0\0\0\0")  # Mesh の数（0。Mesh は部品が ModelBin から読む）
        data = b"".join(parts)
        try:
            matrix = np.ascontiguousarray(instance_matrix, dtype=np.float64).reshape(16)
        except (TypeError, ValueError):
            return None
        count = len(picks)
        code = self._lib.lo4_stock_instance(self._handle, model, raw, len(raw), data, len(data), matrix.ctypes.data,
                                            picks.buffer_info()[0] if count else None, count)
        if code < 0:
            return None
        represented, skipped = code & 0xFFFFFFFF, code >> 32
        self.mesh_count += represented
        return represented, skipped

    def report(self) -> tuple[dict, list] | None:
        """全部の置き場所の数え上げ（Counter.update で足す辞書）と、除いた Mesh の記録の一覧。"""
        if self._handle is None:
            return None
        out = native_kernels._buffer_call(self._lib.lo4_stock_report, (self._handle,), 8192)
        if out is None:
            return None
        try:
            result = json.loads(out)
        except ValueError:
            return None
        if (not isinstance(result, dict) or not isinstance(result.get("counts"), dict)
                or not isinstance(result.get("skipped"), list)):
            return None
        return result["counts"], result["skipped"]

    def _assemble(self, head: bytes, generator_len: int, limit: int) -> bytes | None:
        total = self._lib.lo4_stock_pack(self._handle, head, len(head), generator_len, self._feow, limit)
        if total < 0:
            return None
        from .native_glb import _take_bytes
        return _take_bytes(self._lib.lo4_stock_take, (self._handle,), int(total))

    def pack(self, scene_options, *, original_source_options=None, static_undeformed=False, part_option_overlay=None,
             feow=None, loose: bool = False, part_ao=None) -> bytes | None:
        """_Writer.pack と同じ GLB。feow は、ホイールの Mesh の記録に足す「標準の 4 輪か」（None は足さない）。

        扱えなければ None（今までの処理が、同じ結果か同じ例外を出す）。
        """
        if self._handle is None or not self.mesh_count:
            return None
        self._feow = 0 if feow is None else (2 if feow else 1)
        try:
            generator = native_convert_glb._ENCODE(native_convert_glb.RESEARCH_GENERATOR).encode("utf-8")
            scene_extras = native_convert_glb._ENCODE(native_convert_glb._scene_extras(
                scene_options, original_source_options, static_undeformed, part_option_overlay,
                part_ao)).encode("utf-8")
        except (TypeError, ValueError, OverflowError, RecursionError, UnicodeEncodeError):
            return None
        glb = self._assemble(generator + scene_extras, len(generator), self._limit)
        if glb is None:
            return None
        # 同じ糸で続く standard_converter の書き換え（functional_from_research）が、この場から組み立て直す
        native_convert_glb._LOCAL.research = {"glb": glb, "session": self, "scene_extras": scene_extras,
                                              "mesh_count": self.mesh_count, "loose_verified": bool(loose)}
        return glb

    def repack(self, head: bytes, generator_len: int, limit: int) -> bytes | None:
        """作り手の名前と場面の extras だけを変えて、同じ Mesh・BIN の GLB を組み立て直す。"""
        if self._handle is None:
            return None
        return self._assemble(head, generator_len, limit)


def open_session(select, *, limit: int) -> StockSession | None:
    """変換の場を開く。select は native_convert_select.NativeSelectPlanner。部品が無ければ None。"""
    lib = _library()
    if lib is None or select is None or not select.available:
        return None
    handle = lib.lo4_stock_new(int(limit))
    if not handle:
        return None
    return StockSession(lib, handle, select, int(limit))
