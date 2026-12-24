"""自前の部品（native/lo4fh6_native.dll。Rust で作る。ソースは native/lo4fh6_native）を読み込んで使う（2026-11-20、FH6 に近づける案 ④）。

- DLL は、下の DLL_SHA256 と中身が同じときだけ読み込む（公開のソースには DLL を入れず、配布の EXE を作るときに、
  native/lo4fh6_native の Rust のソースから同じバイト列に作る）。
- 公開の fh6-livery-organizer（ソースだけ）には DLL が無いので、Python で同じ計算をする。
- 無い・SHA が合わない・読み込めない・Windows でない・環境変数 LO4FH6_NATIVE=0 のときは None を返す。呼び出し側は
  今までの Python の処理を使う（結果は同じ）。
- 結果は Python の処理と同じ（tests/viewer/test_viewer_native_kernels.py で比べる）。ただしメッシュの処理（部品の版 4 の
  mesh_geometry、2026-11-21）は、0.0 と -0.0 の違いや、1e-16 より小さい値の下の桁の違いが出ることがある（目で見て同じ）。
- 部品の版 5（2026-11-22）：ゲームの画像（SwatchBin）の見出し・復号・法線・度数分布（native_swatch.py が使う）と、
  材質の値の読み取り（MatI の束・XML の引数・引数の番号・上書きの位置・材質の参照・MTPR・DFPR。native_material.py が
  使う）。ここは生の結果（構造体・バイト列）を返すだけで、値にするのは呼び出し側の Python。
- 部品の版 6（2026-11-22）：GLB の文書（JSON）を Python の json と同じ値・同じバイト列で読み書きし、車体の GLB の
  検査・変換の後の書き換え・差分の区画・ホイールとタイヤの段の GLB の組み立てを行う（native_glb.py が使う）。
- 部品の版 7（2026-11-23）：標準タイヤの法線と複合の書き換えを 1 つの文書に続けて行い、1 回だけ組み立てた GLB を
  確かめる（lo4_doc_check の mode 3。法線の段の確かめと、複合の段の材質の確かめ）。
- 部品の版 8（2026-11-23）：準備の段の Python の処理をまとめて移した（GLB の文書の一部だけを取り出す
  lo4_json_project など。native_glb.project_json が使う）。
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import os
import random
import struct
import sys
import threading
from pathlib import Path

DLL_NAME = "lo4fh6_native.dll"
NATIVE_VERSION = 19  # 1 は C の版、2 は Rust の BC4 だけの版、3 は C_livery の解読を足した版（2026-11-20）、
#                     4 は車体の変換のメッシュ 1 つ分の数値の処理を足した版（2026-11-21）、
#                     5 は画像（SwatchBin）と材質の値の読み取りを足した版（2026-11-22）、
#                     6 は GLB の文書（JSON）の読み書きと、車体・ホイール・タイヤの段の GLB の処理を足した版（2026-11-22）、
#                     7 は標準タイヤを 1 回にまとめて組み立てた GLB の確かめを足した版（2026-11-23）、
#                     8 は準備の段の Python の処理をまとめて移した版（2026-11-23）、
#                     9 は車体の変換の流れ・車体の形の GLB の組み立て・ホイールの位置合わせの段を移した版（2026-11-28）、
#                     10 は部品の色の画像の平均と、車体の形の GLB の頂点の詰め（量子化）を足した版（2026-11-28）、
#                     11 は車体の形の GLB の頂点の位置も詰める版（2026-11-28）、
#                     12 は頂点を詰める段で読み手の無い UV の組を外し、同じ中身の組をまとめる版（2026-11-29）、
#                     13 は材質の上書きの記録（lo4_material_overrides・lo4_material_resolve）で、別名の付いた記録も
#                     読む版（2026-11-30）、
#                     14 はホイールの位置合わせの後にホイールの部品の頂点を詰める段（lo4_glb_quantize_wheel）を足した版
#                     （2026-11-30）、
#                     15 はページへ渡す GLB の文書を小さくする処理（lo4_glb_slim_json）を足した版（2026-12-04）、
#                     16 は車体の形の GLB の区画を EXT_meshopt_compression の形に詰める・戻す処理（lo4_glb_view_pack・
#                     lo4_glb_view_unpack）を足した版（2026-12-05）、
#                     17 は車の動きの記録（clipd）の圧縮した骨の動きの塊の展開（lo4_clip_decode）を足した版（2026-12-07）、
#                     18 は変換の場の記録の骨の名前を塊ごとに差し替える関数（lo4_stock_bone_alias）を足した版（2026-12-08）、
#                     19 は車体の変換のメッシュの姿勢で法線を PositionScale で割らないようにした版（2026-12-22）
# C_livery の解読の出力の図形 1 つ（Rust の RECORD_SIZE と同じ並び）
LIVERY_RECORD = struct.Struct("<6dIIIHBB4B")
# 作った DLL の SHA-256（build_lo4fh6_native.py が書き込む）。違う DLL は読み込まない。
DLL_SHA256 = "bef5cd9266259e2a13023a658fdc2842a005af87ded1669aea8dd62ff2dc1a8f"
# 上の DLL を作ったときの Rust のソース（native/lo4fh6_native の中の全部）の照合値（2026-12-10。build_lo4fh6_native.py が
# 書き込む）。試験で今のソースの照合値と比べ、ソースだけ直して DLL を作り直していないことを見つける。読み込みには使わない。
DLL_SOURCE_SHA256 = "1488e34ed08e01790dad49bbafb0d8ad2d700869a00a29ed7433efdcc44582ac"

# 車体の変換のメッシュ 1 つ分の入力（Rust の mesh.rs の MeshParams・MeshElement と同じ並び。2026-11-21）
class MeshElement(ctypes.Structure):
    _fields_ = [("semantic", ctypes.c_uint32), ("semantic_index", ctypes.c_int32), ("format", ctypes.c_uint32),
                ("stride", ctypes.c_uint32), ("base", ctypes.c_int64), ("buffer_offset", ctypes.c_uint64),
                ("buffer_length", ctypes.c_uint64)]


class MeshParams(ctypes.Structure):
    _fields_ = [("index_offset", ctypes.c_uint64), ("index_count", ctypes.c_uint64), ("index_width", ctypes.c_uint32),
                ("flags", ctypes.c_uint32), ("scale", ctypes.c_float * 4), ("translate", ctypes.c_float * 4),
                ("bone", ctypes.c_double * 16), ("instance", ctypes.c_double * 16), ("uv_affine", ctypes.c_double * 20)]


MESH_HEADER = struct.Struct("<8I6f2I")  # Rust の mesh.rs の見出し（64 バイト）


# ゲームの画像の見出しと復号の結果（Rust の swatch.rs の SwatchInfo・DecodeInfo と同じ並び。2026-11-22）
class SwatchInfo(ctypes.Structure):
    _fields_ = [("version_major", ctypes.c_uint32), ("version_minor", ctypes.c_uint32), ("entry_count", ctypes.c_uint32),
                ("width", ctypes.c_uint32), ("height", ctypes.c_uint32), ("tiled", ctypes.c_uint32),
                ("encoding", ctypes.c_int64), ("pixel_offset", ctypes.c_uint64), ("pixel_size", ctypes.c_uint64),
                ("pixel_range_valid", ctypes.c_uint32), ("reserved", ctypes.c_uint32)]


class SwatchDecodeInfo(ctypes.Structure):
    _fields_ = [("width", ctypes.c_uint32), ("height", ctypes.c_uint32), ("channels", ctypes.c_uint32),
                ("kind", ctypes.c_uint32)]

_LOCK = threading.Lock()
_STATE: dict[str, object] = {"tried": False, "library": None, "math_ok": None}


def dll_path() -> Path:
    return Path(__file__).resolve().parent / "native" / DLL_NAME


def _load() -> ctypes.CDLL | None:
    if os.environ.get("LO4FH6_NATIVE", "").strip() == "0" or sys.platform != "win32":
        return None
    path = dll_path()
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not DLL_SHA256 or hashlib.sha256(data).hexdigest() != DLL_SHA256:
        return None
    try:
        library = ctypes.CDLL(str(path))
        version = library.lo4_native_version
        version.argtypes = []
        version.restype = ctypes.c_int
        if version() != NATIVE_VERSION:
            return None
        decode = library.lo4_decode_bc4_unorm
        decode.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
        decode.restype = ctypes.c_int
        layers = library.lo4_decode_livery_layers
        layers.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_uint32), ctypes.c_char_p,
                           ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64)]
        layers.restype = ctypes.c_int
        mesh = library.lo4_mesh_geometry
        mesh.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(MeshParams), ctypes.POINTER(MeshElement),
                         ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
        mesh.restype = ctypes.c_int
        evaluate = library.lo4_math_eval
        evaluate.argtypes = [ctypes.c_int, ctypes.c_double, ctypes.c_double]
        evaluate.restype = ctypes.c_double
        _declare_readers(library)
    except (OSError, AttributeError):
        return None
    return library


# 部品の版 6 の関数の引数と戻り値の形（2026-11-22）。出力の大きさが前もって分からない物は (出力, 容量, 要る大きさ)。
_SIZE_P = ctypes.POINTER(ctypes.c_size_t)
_V6_FUNCTIONS = {
    "lo4_json_roundtrip": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_float_repr": ([ctypes.c_double, ctypes.c_char_p], ctypes.c_int),
    "lo4_glb_validate_chassis": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int32, ctypes.c_void_p],
                                 ctypes.c_int),
    "lo4_doc_open": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(ctypes.c_size_t)], ctypes.c_void_p),
    "lo4_doc_view": ([ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_doc_commit": ([ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                        ctypes.c_uint32], ctypes.c_int64),
    "lo4_doc_take": ([ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_doc_check": ([ctypes.c_void_p, ctypes.c_uint32], ctypes.c_int),
    "lo4_doc_close": ([ctypes.c_void_p], None),
    "lo4_glb_wheel_texture_check": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p], ctypes.c_int),
    "lo4_glb_section": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                         ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_glb_views": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_glb_functional_preview": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, _SIZE_P],
                                   ctypes.c_void_p),
    "lo4_buffer_take": ([ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    "lo4_buffer_free": ([ctypes.c_void_p], None),
    # 部品の版 8（2026-11-23）
    "lo4_json_project": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                          ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    # 部品の版 17（2026-12-07）：車の動きの記録の塊の展開（clip_decode.rs。clip_pose_decode.py が使う）
    "lo4_clip_decode": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    # 部品の版 15（2026-12-04）
    "lo4_glb_slim_json": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                           ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    # 車体の変換の車の読みと解読（convert_decode.rs、2026-11-23）
    "lo4_modelbin_scan": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    # GLB の差分の区切りの計算と組み立て直し（glb_delta.rs、2026-11-23。native_glb_delta.py が使う）
    "lo4_glb_delta_plan": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, _SIZE_P],
                           ctypes.c_void_p),
    "lo4_glb_delta_assemble": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t,
                                ctypes.POINTER(ctypes.c_char_p), _SIZE_P, ctypes.c_size_t, ctypes.POINTER(ctypes.c_int64),
                                ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
    # 原本タイヤの UV の合わせ（tire_uv.rs、2026-11-23。native_tire_uv.py が使う。引数の構造体はそちらで定義）
    "lo4_tire_uv_match": ([ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p],
                          ctypes.c_int),
    # 材質 1 つの引数とテクスチャの割当の解き方（material_resolve.rs、2026-11-23。native_material.ShaderPlan.resolve が使う）
    "lo4_material_resolve": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t,
                              ctypes.POINTER(ctypes.c_char_p), _SIZE_P, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_void_p,
                              ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                              ctypes.c_size_t, _SIZE_P], ctypes.c_int64),
}


def _declare_readers(library: ctypes.CDLL) -> None:
    """部品の版 5 の読み取りの関数の引数と戻り値の形（2026-11-22）。"""
    size_p = ctypes.POINTER(ctypes.c_size_t)
    table = {
        "lo4_swatch_probe": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(SwatchInfo)], ctypes.c_int),
        "lo4_swatch_decode": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                               ctypes.c_size_t, ctypes.POINTER(SwatchDecodeInfo)], ctypes.c_int),
        "lo4_swatch_histogram": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_void_p,
                                  ctypes.POINTER(SwatchDecodeInfo)], ctypes.c_int),
        "lo4_swatch_normal_tables": ([ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
        "lo4_grub_table": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                            ctypes.c_size_t, size_p], ctypes.c_int64),
        "lo4_xml_elements": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, size_p], ctypes.c_int64),
        "lo4_shader_ids": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                            ctypes.c_size_t, size_p], ctypes.c_int64),
        "lo4_material_overrides": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.c_uint32, ctypes.c_void_p], ctypes.c_int64),
        "lo4_material_refs": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, size_p], ctypes.c_int64),
        "lo4_mtpr_records": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t, size_p],
                             ctypes.c_int64),
        "lo4_dfpr_records": ([ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, size_p], ctypes.c_int64),
        "lo4_crc32": ([ctypes.c_char_p, ctypes.c_size_t], ctypes.c_uint32),
    }
    table.update(_V6_FUNCTIONS)
    for name, (argtypes, restype) in table.items():
        function = getattr(library, name)
        function.argtypes = argtypes
        function.restype = restype


def library() -> ctypes.CDLL | None:
    with _LOCK:
        if not _STATE["tried"]:
            _STATE["tried"] = True
            _STATE["library"] = _load()
        return _STATE["library"]  # type: ignore[return-value]


def reset_for_tests() -> None:
    with _LOCK:
        _STATE["tried"] = False
        _STATE["library"] = None
        _STATE["math_ok"] = None


def decode_bc4_unorm(payload: bytes, width: int, height: int):
    """符号なしの BC4 を 8 ビットの画像（numpy の uint8、高さ×幅）に戻す。自前の部品が使えなければ None。"""
    lib = library()
    if lib is None:
        return None
    import numpy as np
    out = np.empty((int(height), int(width)), dtype=np.uint8)
    code = lib.lo4_decode_bc4_unorm(bytes(payload), len(payload), int(width), int(height), out.ctypes.data)
    return out if code == 0 else None


def _math_matches(lib: ctypes.CDLL) -> bool:
    """部品の三角関数などが、この Python の math と同じ値を返すか（プロセスごとに 1 回、約 600 個の値で確かめる）。

    部品は Python の math と同じ Windows の関数（ucrtbase.dll）と、CPython 3.12 の hypot と同じ手順を使う。
    Python の版や作り方が違って 1 つでも合わなければ、C_livery の解読には部品を使わない。
    """
    with _LOCK:
        cached = _STATE["math_ok"]
    if cached is not None:
        return bool(cached)
    rng = random.Random(20261120)
    angles = [0.0, -0.0, 1e-300, math.pi, -math.pi, math.pi / 2, -math.pi / 2, 1e-9, 3.0, -2.5]
    angles += [rng.uniform(-200.0, 200.0) for _ in range(160)]
    pairs = [(0.0, 1.0), (-0.0, 1.0), (0.0, -1.0), (-0.0, -1.0), (1.0, 0.0), (1.0, -0.0), (-1.0, -0.0),
             (1e-9, 3.0), (-2.0, -0.0), (3.0, 4.0), (0.0, 0.0)]
    pairs += [(rng.uniform(-3000.0, 3000.0), rng.uniform(-3000.0, 3000.0)) for _ in range(160)]
    pairs += [(rng.uniform(-1.0, 1.0) * 10 ** rng.uniform(-9.0, 5.0),
               rng.uniform(-1.0, 1.0) * 10 ** rng.uniform(-9.0, 5.0)) for _ in range(160)]
    pack = struct.Struct("<d").pack
    evaluate = lib.lo4_math_eval
    ok = all(pack(evaluate(0, x, 0.0)) == pack(math.cos(x)) and pack(evaluate(1, x, 0.0)) == pack(math.sin(x))
             and pack(evaluate(4, x, 0.0)) == pack(math.degrees(x) % 360.0) for x in angles)
    ok = ok and all(pack(evaluate(2, y, x)) == pack(math.atan2(y, x)) and pack(evaluate(3, y, x)) == pack(math.hypot(y, x))
                    for y, x in pairs)
    with _LOCK:
        _STATE["math_ok"] = ok
    return ok


def decode_livery_layers(body: bytes, counts, turns: bytes) -> tuple[bytes, tuple[int, ...]] | None:
    """C_livery の描画本体を、図形ごとの値（LIVERY_RECORD の並び）と覆いの文脈の件数 7 つにする。

    fh_livery_preview_core.native_canonical_layers の速い道から使う。部品が使えない・数の関数が合わない・
    部品が扱わない入力のときは None（呼び出し側は今までの Python の処理で解読する）。
    """
    lib = library()
    if lib is None or not _math_matches(lib):
        return None
    counts = tuple(int(value) for value in counts)
    if len(counts) != 11 or len(turns) != 11 or any(value < 0 or value > 0xFFFFFFFF for value in counts):
        return None
    total = sum(counts)
    out = ctypes.create_string_buffer(max(total, 1) * LIVERY_RECORD.size)
    evidence = (ctypes.c_uint64 * 7)()
    code = lib.lo4_decode_livery_layers(bytes(body), len(body), (ctypes.c_uint32 * 11)(*counts), bytes(turns),
                                        total, out, evidence)
    if code != 0:
        return None
    return out.raw[:total * LIVERY_RECORD.size], tuple(int(value) for value in evidence)


def mesh_geometry(raw: bytes, params: MeshParams, elements, capacity: int) -> bytearray | None:
    """車体の変換のメッシュ 1 つ分を、Rust の部品で処理する（mesh.rs の lo4_mesh_geometry）。

    戻り値は「見出し（MESH_HEADER）・位置・法線・UV・番号」を書いた bytearray。部品が使えない・部品が扱わない入力の
    ときは None（呼び出し側は今までの Python の処理で作る）。
    """
    lib = library()
    if lib is None:
        return None
    out = bytearray(max(int(capacity), MESH_HEADER.size))
    target = (ctypes.c_char * len(out)).from_buffer(out)
    array = (MeshElement * max(len(elements), 1))(*elements)
    code = lib.lo4_mesh_geometry(raw, len(raw), ctypes.byref(params), array, len(elements), ctypes.addressof(target), len(out))
    del target
    return out if code == 0 else None


# ---- 部品の版 5：ゲームの画像と材質の値の読み取り（2026-11-22） ----

def _bytes(data) -> bytes:
    """ctypes へそのまま渡せるバイト列（bytes でなければ写す）。"""
    return data if type(data) is bytes else bytes(data)


def swatch_probe(data) -> SwatchInfo | int | None:
    """SwatchBin の見出し（swatch.rs の lo4_swatch_probe）。部品が無ければ None、読めなければ状態の番号（1・2）。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    info = SwatchInfo()
    code = lib.lo4_swatch_probe(data, len(data), ctypes.byref(info))
    return info if code == 0 else int(code)


def swatch_decode(data, channels: int, normals: bool) -> tuple[bytearray, SwatchDecodeInfo] | None:
    """SwatchBin の一番上の段を復号する（channels 3＝RGB・4＝RGBA、normals なら BC5 を法線の RGB にする）。

    部品が無い・扱わない画像は None（呼び出し側は今までの Python の処理で復号する）。
    """
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    info = SwatchDecodeInfo()
    flags = 1 if normals else 0
    code = lib.lo4_swatch_decode(data, len(data), int(channels), flags, None, 0, ctypes.byref(info))
    if code != 15:
        return None
    size = int(info.width) * int(info.height) * int(info.channels)
    out = bytearray(size)
    target = (ctypes.c_char * size).from_buffer(out)
    code = lib.lo4_swatch_decode(data, len(data), int(channels), flags, ctypes.addressof(target), size,
                                 ctypes.byref(info))
    del target
    return (out, info) if code == 0 else None


def swatch_histogram(data, normals: bool) -> tuple[list[int], SwatchDecodeInfo] | None:
    """SwatchBin の一番上の段を RGB にした R・G・B の 0〜255 の個数（3 × 256 の一覧）。扱えなければ None。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    info = SwatchDecodeInfo()
    counts = (ctypes.c_uint64 * 768)()
    code = lib.lo4_swatch_histogram(data, len(data), 1 if normals else 0, counts, ctypes.byref(info))
    return (list(counts), info) if code == 0 else None


def swatch_normal_tables(signed: bool) -> tuple[bytes, bytes] | None:
    """試験用：Rust の法線の表（R・G の表 256、B の表 65536）。"""
    lib = library()
    if lib is None:
        return None
    xy = ctypes.create_string_buffer(256)
    z = ctypes.create_string_buffer(65536)
    code = lib.lo4_swatch_normal_tables(1 if signed else 0, xy, z)
    return (xy.raw, z.raw) if code == 0 else None


# _buffer_call の出力の入れ物（糸ごとに使い回す。2026-11-23）。以前は呼ぶたびに容量の分を 0 で埋めて作り、結果を
# 取り出すときに容量の全部を写してから切っていた（XML の引数などは 1 回 数百 KB。部品の色の解析で 1 台 約 0.05 秒）。
# 部品は書いた分（戻り値のバイト数）だけを返すので、写すのはその分だけにする。大きすぎる物は使い回さない。
_SCRATCH = threading.local()
_SCRATCH_LIMIT = 4 << 20


def _scratch_buffer(capacity: int):
    if capacity > _SCRATCH_LIMIT:
        return ctypes.create_string_buffer(capacity)
    buffer = getattr(_SCRATCH, "buffer", None)
    if buffer is None or len(buffer) < capacity:
        buffer = ctypes.create_string_buffer(max(capacity, 1 << 16))
        _SCRATCH.buffer = buffer
    return buffer


def _buffer_call(function, args: tuple, initial: int) -> bytes | None:
    """出力の大きさが前もって分からない関数を呼ぶ（足りなければ、知らされた大きさで 1 回だけ呼び直す）。"""
    needed = ctypes.c_size_t(0)
    capacity = max(int(initial), 64)
    for _attempt in range(2):
        out = _scratch_buffer(capacity)
        code = function(*args, out, capacity, ctypes.byref(needed))
        if code >= 0:
            return ctypes.string_at(out, code)
        if code == -3 and int(needed.value) > capacity:
            capacity = int(needed.value)
            continue
        return None
    return None


def grub_table(data, *, metadata: bool, max_count: int) -> bytes | None:
    """ModelBin・MatI の束の項目の表（material.rs の lo4_grub_table の出力のバイト列）。扱えなければ None。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    return _buffer_call(lib.lo4_grub_table, (data, len(data), 1 if metadata else 0, int(max_count)),
                        16 + 32 * min(len(data) // 24 + 1, 4096))


def xml_elements(xml) -> bytes | None:
    """シェーダーの XML の要素と属性の位置（lo4_xml_elements の出力）。扱えない形なら None。"""
    lib = library()
    if lib is None:
        return None
    xml = _bytes(xml)
    return _buffer_call(lib.lo4_xml_elements, (xml, len(xml)), 4 * len(xml) + 64)


def shader_ids(shader, xml) -> bytes | None:
    """XML の要素の表と、Parameter・Texture の番号の位置（lo4_shader_ids の出力）。扱えない形なら None。"""
    lib = library()
    if lib is None:
        return None
    shader, xml = _bytes(shader), _bytes(xml)
    return _buffer_call(lib.lo4_shader_ids, (shader, len(shader), xml, len(xml)), 5 * len(xml) + 64)


def material_overrides(data, ids: bytes, sizes: list[int], mode: int) -> list[int] | None:
    """材質の上書きの記録の位置（lo4_material_overrides）。mode 0 は番号ごとに 1 つ、1 は 8 つの i64。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    count = len(sizes)
    width = 1 if mode == 0 else 8
    out = (ctypes.c_int64 * max(count * width, 1))()
    size_array = (ctypes.c_int32 * max(count, 1))(*[int(value) for value in sizes])
    code = lib.lo4_material_overrides(data, len(data), bytes(ids), size_array, count, int(mode), out)
    return list(out)[:count * width] if code == 0 else None


def material_refs(data) -> bytes | None:
    """材質の中の文字列から、シェーダーの系統と Game: の参照の位置（lo4_material_refs の出力）。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    return _buffer_call(lib.lo4_material_refs, (data, len(data)), 1024)


def mtpr_records(raw, *, strict: bool) -> bytes | None:
    """MTPR の記録（lo4_mtpr_records の出力）。形式が想定と違えば None（呼び出し側の Python がエラーを出す）。"""
    lib = library()
    if lib is None:
        return None
    raw = _bytes(raw)
    return _buffer_call(lib.lo4_mtpr_records, (raw, len(raw), 1 if strict else 0), 4 + 26 * (raw[0] if raw else 0))


def dfpr_records(raw) -> bytes | None:
    """ShaderBin の DFPR 2.1 の記録（lo4_dfpr_records の出力）。形式が想定と違えば None。"""
    lib = library()
    if lib is None:
        return None
    raw = _bytes(raw)
    count = int.from_bytes(raw[:2], "little") if len(raw) >= 2 else 0
    return _buffer_call(lib.lo4_dfpr_records, (raw, len(raw)), 4 + 22 * count)


def material_resolve(shader: bytes, base: bytes, blobs: list[bytes], param_ids: bytes, param_sizes, param_records,
                     param_count: int, texture_ids: bytes, texture_count: int) -> bytes | None:
    """材質 1 つの引数とテクスチャの割当を 1 回で解く（lo4_material_resolve の出力のバイト列）。扱えなければ None。

    param_sizes・param_records は ctypes の配列（c_int32・c_uint32 の param_count 個。ShaderPlan が表ごとに 1 回作る）。
    blobs は MTPR の本体（bytes）。呼び出しの間は引数の bytes が生きているので、指す先は有効。
    """
    lib = library()
    if lib is None:
        return None
    count = len(blobs)
    pointers = (ctypes.c_char_p * max(count, 1))(*blobs) if count else None
    lengths = (ctypes.c_size_t * max(count, 1))(*[len(blob) for blob in blobs]) if count else None
    return _buffer_call(lib.lo4_material_resolve,
                        (shader, len(shader), base, len(base), pointers, lengths, count, param_ids, param_sizes,
                         param_records, int(param_count), texture_ids, int(texture_count)),
                        52 * int(param_count) + 24 * int(texture_count) + 64)


def crc32(data) -> int | None:
    """試験用：Rust の CRC32（zlib.crc32 と同じ値のはず）。"""
    lib = library()
    if lib is None:
        return None
    data = _bytes(data)
    return int(lib.lo4_crc32(data, len(data)))
