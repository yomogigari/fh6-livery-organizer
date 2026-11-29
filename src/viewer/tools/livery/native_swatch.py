"""ゲームの画像（SwatchBin）の見出しの読み取りと復号を、自前の Rust の部品で行う（2026-11-22）。

Rust の部品（native/lo4fh6_native/src/swatch.rs）が、見出しの読み取り・一番上の段の復号（BC4・BC5・BC7・RGBA8）・
法線の作り直し・度数分布を行う。ここでは、その結果を今までの Python の処理と同じ形（辞書・PIL の画像・numpy の配列）に
するだけ。復号の値は、今までの「DDS の見出しを付けて Pillow で開き、convert する」処理と画素ごとに同じ
（tests/viewer/test_viewer_native_swatch.py で比べる）。

- 部品が無い・扱わない画像（形式・並べ替え・画素の範囲・大きさ）のときは None を返す。呼び出し側は今までの Python の
  処理で読み直す（エラーの文言もそのまま）。
- 公開のソースだけの配布（DLL が無い）では、いつも None（今までの処理）。
"""
from __future__ import annotations

from . import native_kernels

from fh_livery_preview_core.swatch_texture import DXGI_BY_ENCODING  # 情報の dxgi_format に入れる値

# Rust の部品が復号する SwatchBin の形式の番号（0 BC1、2 BC3、3 BC4、4 符号つき BC4、5 BC5、6 符号つき BC5、9 BC7、
# 13 RGBA8、19 R8。2026-11-29 に 0 を BC1 に直し、2・4・19 を足した）
DECODED_ENCODINGS = frozenset({0, 2, 3, 4, 5, 6, 9, 13, 19})
NORMAL_ENCODINGS = frozenset({5, 6})


def available() -> bool:
    return native_kernels.library() is not None


def _probe(data):
    info = native_kernels.swatch_probe(data)
    return info if isinstance(info, native_kernels.SwatchInfo) else None


def _surface_row(info, data, *, pixels: bool) -> dict:
    """fh6_swatch.read_swatch_surface と同じ辞書（同じ項目の順）。pixels が偽なら "pixels" の項目を作らない。"""
    in_range = bool(info.pixel_range_valid)
    row = {"supported_bundle": False, "width": None, "height": None, "encoding": None,
           "pixel_bytes": None, "pixels": None, "error": None}
    offset, size = int(info.pixel_offset), int(info.pixel_size)
    row.update({"supported_bundle": True, "version": [int(info.version_major), int(info.version_minor)],
                "blob_count": int(info.entry_count), "width": int(info.width), "height": int(info.height),
                "encoding": int(info.encoding), "pixel_bytes": size, "tiled_flag": int(info.tiled),
                "pixel_range_valid": in_range,
                "pixels": bytes(data[offset:offset + size]) if pixels and in_range else None})
    if not pixels:
        del row["pixels"]
    return row


def surface(data) -> dict | None:
    """read_swatch_surface と同じ辞書（"pixels" も）。部品が無い・見出しを読めないときは None。"""
    info = _probe(data)
    return None if info is None else _surface_row(info, data, pixels=True)


def size(data) -> tuple[int, int] | None:
    """一番上の段の (幅, 高さ)（surface の width・height と同じ。画素は写さない）。部品が無い・見出しを読めなければ None。"""
    info = _probe(data)
    return None if info is None else (int(info.width), int(info.height))


def _decodable(info) -> bool:
    return bool(info.pixel_range_valid) and not int(info.tiled) and int(info.encoding) in DECODED_ENCODINGS


def decode_image(data, mode: str = "RGB"):
    """fh6_swatch.decode_swatch_image と同じ (PIL の画像, 情報)。部品が無い・扱わない画像は None。

    mode="RGBA" なら透明度を残す（BC5 の法線は常に RGB）。
    """
    info = _probe(data)
    if info is None or not _decodable(info):
        return None
    decoded = native_kernels.swatch_decode(data, 4 if mode == "RGBA" else 3, normals=True)
    if decoded is None:
        return None
    raw, shape = decoded
    from PIL import Image
    image = Image.frombytes("RGBA" if int(shape.channels) == 4 else "RGB", (int(shape.width), int(shape.height)),
                            bytes(raw))
    meta = _surface_row(info, data, pixels=False)
    encoding = int(info.encoding)
    meta["preview_semantics"] = ("BC5 XY normal with reconstructed positive Z" if encoding in NORMAL_ENCODINGS
                                 else "decoded texture surface")
    meta["dxgi_format"] = DXGI_BY_ENCODING[encoding]
    return image, meta


def decode_pixels(data, mode: str = "RGB", *, normals: bool = True, encodings=DECODED_ENCODINGS):
    """一番上の段の画素 (mode, 幅, 高さ, バイト列)。mode は "RGB" か "RGBA"（BC5 の法線は常に "RGB"）。

    normals が偽なら BC5 を法線にしない（Pillow で開いて convert しただけの値。B は 0、符号つきは 128）。
    encodings に無い形式・扱わない画像は None。
    """
    info = _probe(data)
    if info is None or not _decodable(info) or int(info.encoding) not in encodings:
        return None
    decoded = native_kernels.swatch_decode(data, 4 if mode == "RGBA" else 3, normals=normals)
    if decoded is None:
        return None
    raw, shape = decoded
    return ("RGBA" if int(shape.channels) == 4 else "RGB"), int(shape.width), int(shape.height), raw


def rgb_histogram(data, *, normals: bool = True) -> tuple[list[int], int, int] | None:
    """一番上の段を RGB にした R・G・B の 0〜255 の個数（3 × 256 の一覧。Pillow の histogram と同じ並び）と幅・高さ。

    normals は decode_swatch_image と同じく BC5 を法線にする。扱わない画像は None。
    """
    info = _probe(data)
    if info is None or not _decodable(info):
        return None
    found = native_kernels.swatch_histogram(data, normals=normals)
    if found is None:
        return None
    counts, shape = found
    return counts, int(shape.width), int(shape.height)


# ---- 画素の集計（swatch_stats.rs。画素のバイト列を Python に渡さずに、復号しながら数える。2026-11-28） ----

# 部品が扱わない画像の印（呼び出し側は今までの Python の処理で求め直す）
UNHANDLED = object()
_STATS_LIBRARY = None


def _stats_library():
    """集計の関数の引数の形を決めた部品（無ければ None）。"""
    global _STATS_LIBRARY
    import ctypes
    lib = native_kernels.library()
    if lib is None:
        return None
    if _STATS_LIBRARY is not lib:
        lib.lo4_swatch_alpha_means.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p]
        lib.lo4_swatch_alpha_means.restype = ctypes.c_int
        lib.lo4_swatch_histogram_rgba.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_void_p,
                                                  ctypes.c_void_p]
        lib.lo4_swatch_histogram_rgba.restype = ctypes.c_int
        _STATS_LIBRARY = lib
    return lib


def linear_table(values):
    """線形の値の表（256 個の小数）を、部品へ渡す形にする（呼び出し側が 1 回だけ作って使い回す）。"""
    import ctypes
    return (ctypes.c_double * 256)(*[float(value) for value in values])


def alpha_weighted_means(data, table):
    """一番上の段（法線にしない RGBA。BC4・BC7・RGBA8）の、透明度で重みを付けた線形の平均と平均の不透明度。

    table は linear_table の表。戻り値：([R, G, B], 不透明度)。全部が透明なら None。部品が無い・扱わない画像は
    UNHANDLED。
    """
    import ctypes
    lib = _stats_library()
    if lib is None:
        return UNHANDLED
    data = native_kernels._bytes(data)
    out = (ctypes.c_double * 4)()
    code = lib.lo4_swatch_alpha_means(data, len(data), table, out)
    if code == 0:
        return [float(out[0]), float(out[1]), float(out[2])], float(out[3])
    return None if code == 20 else UNHANDLED


def rgba_histogram(data, *, normals: bool = True) -> tuple[list[int], int, int, str] | None:
    """一番上の段の R・G・B・A の 0〜255 の個数（4 × 256 の一覧）と、幅・高さ・並び（"RGBA"。BC5 は "RGB" で、A の個数は 0）。

    前の 3 × 256 は rgb_histogram と同じ値。並びは decode_pixels(data, "RGBA") と同じ。扱わない画像は None。
    """
    import ctypes
    info = _probe(data)
    if info is None or not _decodable(info):
        return None
    lib = _stats_library()
    if lib is None:
        return None
    data = native_kernels._bytes(data)
    counts = (ctypes.c_uint64 * 1024)()
    shape = (ctypes.c_uint32 * 3)()
    code = lib.lo4_swatch_histogram_rgba(data, len(data), 1 if normals else 0, counts, shape)
    if code != 0:
        return None
    return list(counts), int(shape[0]), int(shape[1]), ("RGBA" if int(shape[2]) == 4 else "RGB")
