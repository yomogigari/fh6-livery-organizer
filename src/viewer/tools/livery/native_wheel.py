"""ホイールの位置合わせの数の処理を、自前の部品（Rust、convert_wheel.rs）で行う包み（2026-11-23）。

wheel_morph_internal の次の計算を部品に任せる。部品が無い・扱わない形のときは None を返し、呼び出し側は今までの
Python の処理を使う（例外とその文言は Python の処理が出す）。
- morph_geometries：_extract_morph_geometries（ModelBin の変形の形の読み取り）
- affine_fit・affine_errors・source_degenerate：_affine_fit・_affine_errors・_affine_source_degenerate
- morph_positions・morph_normals：POSITION・NORMAL の変形
- identity_matrices：_parse_carbin_instance_identity の行列の読み取り（まとめて）
- WheelStage：段の全体（wheel_stage.rs、2026-11-28）。部品が車体の GLB の文書を持ったまま、候補の選び・当てはめ・
  変形・書き戻し・GameDB の配置の移動・表示しないメッシュを除く処理・GLB の組み立てを行う。Python は決め方だけ。

大きな値は numpy の配列とバイト列でまとめて受け渡し、頂点ごとの Python の値は作らない。
"""
from __future__ import annotations

import ctypes
import json
import struct
import threading

import numpy as np

from . import native_kernels

_DOUBLE_P = ctypes.POINTER(ctypes.c_double)
_SIZE_P = ctypes.POINTER(ctypes.c_size_t)
_FUNCTIONS = {
    "lo4_wheel_morph_geometries": ([ctypes.c_char_p, ctypes.c_size_t, _SIZE_P], ctypes.c_void_p),
    "lo4_wheel_affine_fit": ([ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p], ctypes.c_int),
    "lo4_wheel_affine_errors": ([ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p],
                                ctypes.c_int),
    "lo4_wheel_source_degenerate": ([ctypes.c_void_p, ctypes.c_size_t], ctypes.c_int),
    "lo4_wheel_morph_positions": ([ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double,
                                   ctypes.c_double, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.POINTER(ctypes.c_uint64)], ctypes.c_int),
    "lo4_wheel_morph_normals": ([ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double,
                                 ctypes.c_double, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
    "lo4_wheel_identity_matrices": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                                     ctypes.c_void_p], ctypes.c_int),
    # 段の全体（wheel_stage.rs、2026-11-28。WheelStage が使う）
    "lo4_wheel_stage_open": ([ctypes.c_char_p, ctypes.c_size_t], ctypes.c_void_p),
    "lo4_wheel_stage_plan": ([ctypes.c_void_p], ctypes.c_int64),
    "lo4_wheel_stage_morph": ([ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_char_p),
                               _SIZE_P, ctypes.c_size_t], ctypes.c_int64),
    "lo4_wheel_stage_shift": ([ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t], ctypes.c_int64),
    "lo4_wheel_stage_finish": ([ctypes.c_void_p], ctypes.c_int64),
    "lo4_wheel_stage_take": ([ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P],
                             ctypes.c_int64),
    "lo4_wheel_stage_close": ([ctypes.c_void_p], None),
}
_LOCK = threading.Lock()
_STATE: dict = {"tried": False, "library": None}
# 部品で求めた回数（確かめ用。値は結果に使わない）
CALLS: dict[str, int] = {}
_HEADER = struct.Struct("<IIIiQIiII")


def _library():
    with _LOCK:
        if not _STATE["tried"]:
            _STATE["tried"] = True
            library = native_kernels.library()
            if library is not None:
                try:
                    for name, (argtypes, restype) in _FUNCTIONS.items():
                        function = getattr(library, name)
                        function.argtypes = argtypes
                        function.restype = restype
                except AttributeError:
                    library = None
            _STATE["library"] = library
        return _STATE["library"]


def available() -> bool:
    return _library() is not None


def _count(name: str) -> None:
    CALLS[name] = CALLS.get(name, 0) + 1


def _vec3(values) -> np.ndarray | None:
    """（n, 3）の連続した float64 の配列（写さずに済めば写さない）。形が違えば None。"""
    array = np.ascontiguousarray(values, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        return None
    return array


def _pointer(array: np.ndarray) -> int:
    return array.ctypes.data


def morph_geometries(payload) -> list[dict] | None:
    """_extract_morph_geometries と同じ形の一覧（_MorphGeometry の引数の辞書）。扱わなければ None。"""
    if not available():
        return None
    data = bytes(payload)
    library = _library()
    length = ctypes.c_size_t(0)
    handle = library.lo4_wheel_morph_geometries(data, len(data), ctypes.byref(length))
    if not handle:
        return None
    try:
        raw = bytearray(length.value)
        needed = ctypes.c_size_t(0)
        target = (ctypes.c_char * len(raw)).from_buffer(raw) if raw else None
        address = ctypes.addressof(target) if target is not None else None
        code = library.lo4_buffer_take(handle, address, len(raw), ctypes.byref(needed))
        del target
        if code != len(raw):
            return None
    finally:
        library.lo4_buffer_free(handle)
    _count("morph_geometries")
    count = struct.unpack_from("<I", raw, 0)[0]
    at = 8
    output = []
    for _ in range(count):
        (name_len, material_len, vertex_count, triangle_count, offset, bucket_flags, material_id, has_normals,
         clean_len) = _HEADER.unpack_from(raw, at)
        at += _HEADER.size
        name = bytes(raw[at:at + name_len]).decode("utf-8", errors="replace")
        at += name_len
        material_name = bytes(raw[at:at + material_len]).decode("utf-8", errors="replace")
        at += material_len
        at += (-at) % 8
        clean = np.frombuffer(raw, dtype="<i8", count=clean_len, offset=at)
        at += clean_len * 8

        def take() -> np.ndarray:
            nonlocal at
            array = np.frombuffer(raw, dtype="<f8", count=vertex_count * 3, offset=at).reshape(vertex_count, 3)
            at += vertex_count * 24
            return array

        base_positions, diameter_position, width_position = take(), take(), take()
        base_normals = diameter_normal = width_normal = None
        if has_normals:
            base_normals, diameter_normal, width_normal = take(), take(), take()
        output.append({
            "name": name,
            "vertex_count": int(vertex_count),
            "triangle_count": int(triangle_count),
            "source_mesh_offset": int(offset),
            "source_clean_indices": clean,
            "bucket_flags": int(bucket_flags),
            "material_id": int(material_id),
            "material_name": material_name,
            "base_positions": base_positions,
            "base_normals": base_normals,
            "diameter_position_delta": diameter_position,
            "width_position_delta": width_position,
            "diameter_normal_delta": diameter_normal,
            "width_normal_delta": width_normal,
        })
    return output


def affine_fit(source, target) -> tuple[np.ndarray, float, float] | None:
    """_affine_fit と同じ（行列 4×3・二乗平均の平方根・最大）。扱わなければ None。"""
    if not available():
        return None
    source, target = _vec3(source), _vec3(target)
    if source is None or target is None or len(source) != len(target) or len(source) < 4:
        return None
    out = np.empty(14, dtype=np.float64)
    if _library().lo4_wheel_affine_fit(_pointer(source), _pointer(target), len(source), _pointer(out)) != 0:
        return None
    _count("affine_fit")
    return out[:12].reshape(4, 3).copy(), float(out[12]), float(out[13])


def affine_errors(matrix, source, target) -> tuple[float, float] | None:
    """_affine_errors と同じ。扱わなければ None。"""
    if not available():
        return None
    matrix = np.ascontiguousarray(matrix, dtype=np.float64)
    source, target = _vec3(source), _vec3(target)
    if (matrix.shape != (4, 3) or source is None or target is None or len(source) != len(target)
            or len(source) == 0):
        return None
    out = np.empty(2, dtype=np.float64)
    if _library().lo4_wheel_affine_errors(_pointer(matrix), _pointer(source), _pointer(target), len(source),
                                          _pointer(out)) != 0:
        return None
    _count("affine_errors")
    return float(out[0]), float(out[1])


def source_degenerate(source) -> bool | None:
    """_affine_source_degenerate と同じ。扱わなければ None。"""
    if not available():
        return None
    source = _vec3(source)
    if source is None:
        return None
    code = _library().lo4_wheel_source_degenerate(_pointer(source), len(source))
    if code < 0:
        return None
    _count("source_degenerate")
    return bool(code)


def morph_positions(base, diameter, width, diameter_weight: float, width_weight: float, affine,
                    baseline) -> tuple[np.ndarray, int] | None:
    """変形した GLB の位置（float64）と、動いた頂点の数。扱わなければ None。"""
    if not available():
        return None
    arrays = [_vec3(value) for value in (base, diameter, width, baseline)]
    affine = np.ascontiguousarray(affine, dtype=np.float64)
    if any(value is None for value in arrays) or affine.shape != (4, 3):
        return None
    base, diameter, width, baseline = arrays
    count = len(base)
    if any(len(value) != count for value in (diameter, width, baseline)):
        return None
    out = np.empty((count, 3), dtype=np.float64)
    changed = ctypes.c_uint64(0)
    if _library().lo4_wheel_morph_positions(_pointer(base), _pointer(diameter), _pointer(width), count,
                                            float(diameter_weight), float(width_weight), _pointer(affine),
                                            _pointer(baseline), _pointer(out), ctypes.byref(changed)) != 0:
        return None
    _count("morph_positions")
    return out, int(changed.value)


def morph_normals(base, diameter, width, diameter_weight: float, width_weight: float,
                  baseline) -> np.ndarray | bool | None:
    """変形した GLB の法線（float64）。当てはまらず書き換えないときは False、扱わなければ None。"""
    if not available():
        return None
    arrays = [_vec3(value) for value in (base, diameter, width, baseline)]
    if any(value is None for value in arrays):
        return None
    base, diameter, width, baseline = arrays
    count = len(base)
    if count == 0 or any(len(value) != count for value in (diameter, width, baseline)):
        return None
    out = np.empty((count, 3), dtype=np.float64)
    code = _library().lo4_wheel_morph_normals(_pointer(base), _pointer(diameter), _pointer(width), count,
                                              float(diameter_weight), float(width_weight), _pointer(baseline),
                                              _pointer(out))
    if code < 0:
        return None
    _count("morph_normals")
    return out if code == 1 else False


def identity_matrices(identities: list[str]) -> list[list[float] | None] | None:
    """前後の空白を除いた識別の文字列ごとに、行列の 16 個の値（無い・有限でなければ None）。扱わなければ None。"""
    if not available():
        return None
    encoded = [identity.encode("utf-8", errors="surrogatepass") for identity in identities]
    offsets = np.zeros(len(encoded) + 1, dtype=np.uint32)
    if encoded:
        lengths = np.fromiter((len(item) for item in encoded), dtype=np.int64, count=len(encoded))
        total = int(lengths.sum())
        if total >= 1 << 32:
            return None
        offsets[1:] = np.cumsum(lengths)
    text = b"".join(encoded)
    out = np.empty((len(encoded), 17), dtype=np.float64)
    if _library().lo4_wheel_identity_matrices(text, len(text), _pointer(offsets), len(encoded),
                                              _pointer(out)) != 0:
        return None
    _count("identity_matrices")
    found = out[:, 0] == 1.0
    return [row[1:].tolist() if ok else None for row, ok in zip(out, found)]


class StageSkip(RuntimeError):
    """部品が文書を持つ道で扱わない形だった（呼び出し側は今までの処理でやり直す）。"""


class WheelStage:
    """車体の GLB の文書を部品に持たせて、ホイールの位置合わせの段を行う（wheel_stage.rs）。

    使い方::

        stage = WheelStage.open(data)            # 部品が無い・扱わない GLB は None
        document = stage.plan()                  # 決め方が読む所だけの文書
        results = stage.morph(params, payloads)  # 対象の primitive の変形（結果は対象ごとの辞書）
        stage.shift(…)                           # GameDB の配置（メッシュごと）
        glb, info = stage.finish()               # 表示しないメッシュを除いて組み立てた GLB と、除いた記録
        stage.close()

    扱わない形のときは StageSkip（文書は書きかけなので、その段を今までの処理でやり直すこと）。
    """

    def __init__(self, library, handle, data: bytes):
        self._library = library
        self._handle = handle
        self._data = data  # 部品が指すので、閉じるまで持つ

    @classmethod
    def open(cls, data) -> "WheelStage | None":
        if not available():
            return None
        library = _library()
        data = data if type(data) is bytes else bytes(data)
        handle = library.lo4_wheel_stage_open(data, len(data))
        if not handle:
            return None
        return cls(library, handle, data)

    def close(self) -> None:
        if self._handle:
            self._library.lo4_wheel_stage_close(self._handle)
            self._handle = None
            self._data = b""

    def __del__(self):
        try:
            self.close()
        except Exception:  # noqa: BLE001  終わりの片付けで例外を出さない
            pass

    def _json(self, size: int):
        text = native_kernels._buffer_call(self._library.lo4_wheel_stage_take, (self._handle, 2), max(int(size), 64))
        if text is None:
            raise StageSkip("部品の結果を受け取れない")
        return json.loads(text)

    @staticmethod
    def _params(value: dict) -> bytes:
        try:
            return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise StageSkip(f"部品に渡せない値（{exc}）") from exc

    def plan(self) -> dict:
        """決め方が読む所だけの文書（{"meshes": [{"name", "extras", "primitives"} か None]}）。"""
        size = self._library.lo4_wheel_stage_plan(self._handle)
        if size < 0:
            raise StageSkip("決め方の文書を作れない")
        _count("stage_plan")
        return self._json(size)

    def morph(self, params: dict, payloads: list[bytes]) -> list[dict]:
        """対象の primitive を変形する。payloads は原本の ModelBin（params の targets の payload が指す番号）。"""
        text = self._params(params)
        kept = [item if type(item) is bytes else bytes(item) for item in payloads]
        pointers = (ctypes.c_char_p * max(len(kept), 1))(*kept)
        sizes = (ctypes.c_size_t * max(len(kept), 1))(*[len(item) for item in kept])
        size = self._library.lo4_wheel_stage_morph(self._handle, text, len(text), pointers, sizes, len(kept))
        if size < 0:
            raise StageSkip("変形を部品で行えない形")
        _count("stage_morph")
        return self._json(size)

    def shift(self, mesh_index: int, delta: list[float], revision: int, source: str, source_wheel: str,
              wheel: str) -> int | None:
        """メッシュ 1 つの POSITION を delta だけ動かし、extras に記録する。動かした頂点の数（無ければ None）。"""
        text = self._params({"mesh": int(mesh_index), "delta": [float(value) for value in delta],
                             "revision": int(revision), "source": str(source), "source_wheel": str(source_wheel),
                             "wheel": str(wheel)})
        code = self._library.lo4_wheel_stage_shift(self._handle, text, len(text))
        if code == -1:
            return None
        if code < 0:
            raise StageSkip("配置の移動を部品で行えない形")
        _count("stage_shift")
        return int(code)

    def finish(self) -> tuple[bytes, dict]:
        """表示しないメッシュを除き、独立した名前に戻して組み立てた GLB と、除いた記録（glb_compact と同じ形）。"""
        from .native_glb import _take_bytes
        size = self._library.lo4_wheel_stage_finish(self._handle)
        if size < 0:
            raise StageSkip("GLB を部品で組み立てられない形")
        glb = _take_bytes(self._library.lo4_wheel_stage_take, (self._handle, 0), int(size))
        info_text = native_kernels._buffer_call(self._library.lo4_wheel_stage_take, (self._handle, 1), 4096)
        if glb is None or info_text is None:
            raise StageSkip("部品の結果を受け取れない")
        info = json.loads(info_text)
        info["mesh_map"] = {index: (None if value < 0 else value) for index, value in enumerate(info["mesh_map"])}
        _count("stage_finish")
        return glb, info
