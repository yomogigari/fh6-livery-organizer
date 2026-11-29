"""FH6 の SwatchBin（テクスチャ）を、確認用の画像へ復号する。

SwatchBin の構造の読み取りは fh_livery_preview_core.swatch_texture（独自実装）を使う。
自前の Rust の部品があれば、見出しの読み取りと復号は部品で行う（native_swatch、2026-11-22。結果は同じ）。
部品が無い・部品が扱わない画像は、今までどおり Python と Pillow で読む。
"""
from __future__ import annotations

import io
import math
from pathlib import Path

from fh_livery_preview_core.swatch_texture import (DXGI_BY_ENCODING, SwatchFormatError, dds_bytes,
                                                   read_texture_surface)


def read_swatch_surface(data: bytes) -> dict:
    """SwatchBin の寸法・形式・画素を辞書で返す（読み取りは fh_livery_preview_core.swatch_texture）。

    自前の部品があれば、見出しは部品で読む（同じ辞書。読めない画像の理由の文言は今までどおり Python が作る）。
    """
    from . import native_swatch
    fast = native_swatch.surface(data)
    if fast is not None:
        return fast
    row = {"supported_bundle": False, "width": None, "height": None, "encoding": None,
           "pixel_bytes": None, "pixels": None, "error": None}
    try:
        surface = read_texture_surface(data)
    except Exception as exc:  # 構造の不一致・途中で切れたファイルは、理由を返して呼び出し側で判断する
        row["error"] = str(exc) if isinstance(exc, SwatchFormatError) else f"{type(exc).__name__}: {exc}"
        return row
    pixel_size = surface.pixel_size
    row.update({"supported_bundle": True, "version": list(surface.version),
                "blob_count": surface.entry_count, "width": surface.width, "height": surface.height,
                "encoding": surface.encoding, "pixel_bytes": pixel_size, "tiled_flag": surface.tiled,
                "pixel_range_valid": surface.pixels is not None, "pixels": surface.pixels})
    return row


def swatch_encoding(data: bytes | None) -> int | None:
    """SwatchBin の形式の番号（読めなければ None）。画素は写さない。"""
    if not data:
        return None
    from . import native_kernels
    info = native_kernels.swatch_probe(data)
    if isinstance(info, native_kernels.SwatchInfo):
        return int(info.encoding)
    try:
        return int(read_texture_surface(data).encoding)
    except Exception:  # noqa: BLE001  読めない画像
        return None


# 2026-11-29 まで形式の番号 0（BC1）を BC4 として復号していた。その頃に書いた PNG（名前は原本の SHA-256 から作る）を
# 使い回さないよう、形式 0 の画像から作る PNG の名前には、この印を混ぜる。
BC1_DECODE_REVISION = b"lo4fh6-bc1-decode-20261129\0"


def decode_revision(*datas: bytes | None) -> bytes:
    """PNG の名前に混ぜる印（形式 0 の画像を含めば BC1_DECODE_REVISION、無ければ空）。"""
    return BC1_DECODE_REVISION if any(swatch_encoding(data) == 0 for data in datas) else b""


def _dx10_dds(width: int, height: int, pixels: bytes, dxgi_format: int) -> bytes:
    return dds_bytes(width, height, pixels, dxgi_format)


# Pillow の DDS が開けない形式（符号つきの BC4＝81、非圧縮の R8＝61）。下の numpy の処理で 1 チャンネルの L にする
# （自前の Rust の部品 swatch.rs と同じ値。2026-11-29）。
_PILLOW_UNSUPPORTED_DXGI = frozenset({61, 81})


def _decode_bc4_signed(width: int, height: int, pixels: bytes):
    """符号つきの BC4 の一番上の段を、0〜255 の 1 チャンネルの numpy の配列（高さ × 幅）にする。

    符号つきの BC5 の Pillow の処理と同じく、端の値（-128〜127）に 128 を足してから、符号なしの BC4 と同じ整数の式で
    補う（-1〜1 を 0〜255 へ）。swatch.rs の decode_bc3_alpha（sign＝真）と同じ値。
    """
    import numpy as np
    blocks_x, blocks_y = (width + 3) // 4, (height + 3) // 4
    count = blocks_x * blocks_y
    raw = np.frombuffer(pixels, dtype=np.uint8, count=count * 8).reshape(count, 8)
    a0 = raw[:, 0].view(np.int8).astype(np.int32) + 128
    a1 = raw[:, 1].view(np.int8).astype(np.int32) + 128
    eight = a0 > a1
    table = np.zeros((count, 8), dtype=np.int32)
    table[:, 0], table[:, 1] = a0, a1
    for step in range(1, 7):  # 8 段：((7 - k) * a0 + k * a1) / 7
        table[:, step + 1] = np.where(eight, ((7 - step) * a0 + step * a1) // 7, 0)
    for step in range(1, 5):  # 6 段：((5 - k) * a0 + k * a1) / 5 と 0・255
        table[:, step + 1] = np.where(eight, table[:, step + 1], ((5 - step) * a0 + step * a1) // 5)
    table[:, 6] = np.where(eight, table[:, 6], 0)
    table[:, 7] = np.where(eight, table[:, 7], 255)
    bits = raw[:, 2:8].astype(np.uint64)
    lut = np.zeros(count, dtype=np.uint64)
    for index in range(6):
        lut |= bits[:, index] << np.uint64(8 * index)
    shifts = np.arange(16, dtype=np.uint64) * np.uint64(3)
    indices = ((lut[:, None] >> shifts[None, :]) & np.uint64(7)).astype(np.intp)
    values = np.take_along_axis(table, indices, axis=1).astype(np.uint8)
    tiles = values.reshape(blocks_y, blocks_x, 4, 4).transpose(0, 2, 1, 3).reshape(blocks_y * 4, blocks_x * 4)
    return tiles[:height, :width]


def _decode_without_pillow_dds(dxgi: int, width: int, height: int, pixels: bytes):
    """Pillow の DDS が開けない形式の一番上の段を、PIL の L の画像にする（R8 はそのまま、符号つきの BC4 は上の式）。"""
    from PIL import Image
    if dxgi == 61:
        size = width * height
        if len(pixels) < size:
            raise ValueError("R8 swatch pixels are truncated")
        return Image.frombytes("L", (width, height), bytes(pixels[:size]))
    blocks = ((width + 3) // 4) * ((height + 3) // 4)
    if len(pixels) < blocks * 8:
        raise ValueError("BC4 swatch pixels are truncated")
    return Image.fromarray(_decode_bc4_signed(width, height, pixels), mode="L")


# BC5 の XY から法線の RGB を作る対応表（符号つきか → (R・G の表 256, B の表 256×256)）。プロセスごとに 1 回作る。
_NORMAL_TABLES: dict[bool, tuple[bytes, bytes]] = {}


def _normal_tables(signed: bool) -> tuple[bytes, bytes]:
    """法線の対応表。画素の R・G だけで決まる値を、以前の画素ごとの式のまま 256×256 通り求めておく（2026-11-20）。

    R の表：x（R から）・y（G から）を 0〜255 にした値。B の表：r × 256 + g の位置に、正の z を 0〜255 にした値。
    """
    tables = _NORMAL_TABLES.get(signed)
    if tables is None:
        axis = [max(-1.0, min(1.0, (value - 128.0) / 127.0)) if signed else value / 127.5 - 1.0
                for value in range(256)]
        xy = bytes(int(round((v * .5 + .5) * 255)) for v in axis)
        z = bytearray(256 * 256)
        for r, x in enumerate(axis):
            row = r * 256
            for g, y in enumerate(axis):
                z[row + g] = int(round((math.sqrt(max(0.0, 1.0 - x * x - y * y)) * .5 + .5) * 255))
        tables = _NORMAL_TABLES[signed] = (xy, bytes(z))
    return tables


def _rebuild_normal_image(image, *, signed: bool):
    """BC5 の XY（R・G）から正の Z を作り直した RGB 画像。

    以前は画素ごとに Python で計算していた（1024×1024 で約 0.2 秒）。同じ式で作った対応表を、numpy で
    画素ごとに引く（結果は画素ごとに同じ。tests/viewer/test_viewer_swatch_normals.py で 256×256 通りを比べる）。
    """
    import numpy as np
    from PIL import Image
    xy, z = _normal_tables(signed)
    rgb = np.asarray(image, dtype=np.uint8)
    red = rgb[..., 0]
    green = rgb[..., 1]
    xy_table = np.frombuffer(xy, dtype=np.uint8)
    out = np.empty(rgb.shape[:2] + (3,), dtype=np.uint8)
    out[..., 0] = xy_table[red]
    out[..., 1] = xy_table[green]
    out[..., 2] = np.frombuffer(z, dtype=np.uint8)[red.astype(np.intp) * 256 + green]
    return Image.fromarray(out)


def decode_swatch_image(data: bytes, mode: str = "RGB") -> tuple[object | None, dict]:
    """SwatchBin を PIL 画像にする。mode="RGBA" なら α を残す（法線の Texture は常に RGB）。

    自前の部品があれば、部品で復号する（native_swatch.decode_image。画素と情報は下の処理と同じ）。部品が扱わない
    画像・読めない画像は、下の処理（DDS の見出しを付けて Pillow で開く）で復号し、理由も今までどおり返す。
    """
    from PIL import Image
    from . import native_swatch
    fast = native_swatch.decode_image(data, mode)
    if fast is not None:
        return fast
    surface = read_swatch_surface(data)
    pixels = surface.pop("pixels", None)
    meta = dict(surface)
    if not meta.get("supported_bundle") or not pixels:
        return None, meta
    if int(meta.get("tiled_flag") or 0):
        meta["decode_error"] = "tiled/Xbox swatch requires detiling"
        return None, meta
    # 形式の番号 → DXGI（表は fh_livery_preview_core.swatch_texture の 1 つだけ。0 は BC1、9 は BC7）
    dxgi = DXGI_BY_ENCODING.get(int(meta["encoding"]))
    if dxgi is None:
        meta["decode_error"] = f"encoding {meta['encoding']} has no local DDS mapping"
        return None, meta
    try:
        width, height = int(meta["width"]), int(meta["height"])
        if dxgi in _PILLOW_UNSUPPORTED_DXGI:
            image = _decode_without_pillow_dds(dxgi, width, height, pixels).convert("RGBA" if mode == "RGBA" else "RGB")
        else:
            with Image.open(io.BytesIO(_dx10_dds(width, height, pixels, dxgi))) as opened:
                image = opened.convert("RGBA" if mode == "RGBA" else "RGB")
        if int(meta.get("encoding") or -1) in (5, 6):
            image = _rebuild_normal_image(image.convert("RGB"), signed=int(meta.get("encoding")) == 6)
            meta["preview_semantics"] = "BC5 XY normal with reconstructed positive Z"
        else:
            meta["preview_semantics"] = "decoded texture surface"
        meta["dxgi_format"] = dxgi
        return image, meta
    except Exception as exc:
        meta["decode_error"] = f"{type(exc).__name__}: {exc}"
        return None, meta


def extract_swatch_preview_from_zip(archive: Path, member: str, output: Path) -> dict:
    """ZIP の中の Swatch を PNG に書き出す（同じ原本の PNG は同じプロセスで覚えて使い回す。derived_swatch_png）。"""
    import zipfile
    from tools.livery.material_runtime import derived_swatch_png
    result = {"archive": str(archive), "member": member, "output": str(output), "available": False}
    try:
        def load() -> bytes:
            with zipfile.ZipFile(archive) as zf:
                return zf.read(member)
        meta, png, _width, _height = derived_swatch_png(Path(archive), str(member), load, Path(output))
        result.update(meta)
        if png is None:
            return result
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(png)
        result["available"] = True
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
