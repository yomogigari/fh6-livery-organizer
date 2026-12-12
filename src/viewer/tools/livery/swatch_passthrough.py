"""ゲームの画像（SwatchBin）を PNG にせず、BC のまま Viewer の GPU へ渡すための記録（2026-11-23）。

以前は、タイヤの法線・複合の画像、ホイールの画像を準備で PNG にして GLB に埋め込み、同じ物をキャッシュ
（wheel-tire/Shared-Blobs・Materialized-GLB）にも置いていた（1 台 約 5〜8 MB）。ここでは GLB の texture に
拡張 LO4FH6_swatch_texture（原本の SHA-256・参照・ZIP の中の位置・形式・大きさ・作り方）を付け、image は 1×1 の
PNG（glTF として正しく保つための置き換え）にする。ページは GLTFLoader の拡張で受け、サーバーから原本の画素を
（LO4TEX の形で）受け取り、GPU の 1 回の描画で今までの PNG と同じ RGBA の画像にしてから材質に渡す。BC を
受け取れない GPU では、サーバーに今までと同じ PNG を作らせる（api/local-render/swatch-png）。
部品の材質の画像（法線・光り方の模様・切り抜き・織り目）も、部品の色の記録の swatch に同じ形の記録を入れて渡す。

作り方（kind）：
- rgba：画像をそのまま RGBA にする（タイヤの複合の画像。BC4・R8 は R を RGB に写し、α は 1。Pillow の convert と同じ）。
- normal：法線の RGB（BC5 は XY から正の Z を作り直す。BC7・RGBA8 は RGB のまま、α は 1）。
- wheel：ホイールのベースカラー（RGBA）の α に、透明の画像の明るさ（BC4 は R、ほかは ITU-R 601 の輝度）を掛ける。
- rgb：画像の明るさ（ITU-R 601 の輝度）の灰色（α は 1）。部品の材質の光り方の模様（形の画像が無いとき）。
- emission：画像の明るさの灰色に、形の画像の R を掛ける（α は 1）。部品の材質の光り方の模様。色は記録の発光の色で
  決めるので、模様は明るさの形だけに使う（2026-11-23。赤の 1 チャンネルのマスクの模様で、前照灯が赤く光った）。
- mask-r・mask-a：画像の R か α を、灰色（RGB に同じ値、α は 1）にする。部品の材質の切り抜き・カーボンの織り目。
部品の材質の画像（rgb・emission・normal・mask-*）は、以前の PNG と同じく小さくした大きさ（width・height）で作る。

形を決める関数（descriptor・placeholder_png・pack_lo4tex）は入力のバイト列だけから決まる純粋な関数にする（後で
自前の部品へ移す境目）。
"""
from __future__ import annotations

import struct
import zlib

EXTENSION = "LO4FH6_swatch_texture"
VERSION = 1
KINDS = ("rgba", "normal", "wheel", "rgb", "emission", "mask-r", "mask-a")
# 原本を 2 枚使う作り方
TWO_SOURCE_KINDS = ("wheel", "emission")
# SwatchBin の形式の番号 → LO4TEX の形の番号・塊の大きさ（バイト。None は塊でない）。
# BC4 は 3（符号なし）、BC5 は 5（符号なし）、BC7 は 9、RGBA8 は 13。2026-11-29：形式 0 は BC1（以前は BC4 と
# 取り違えていた）、BC3（2）・符号つきの BC4（4）・非圧縮の R8（19）を足した。符号つきの BC5（6）は渡さない（PNG）。
# LO4TEX の形の番号：1 BC7、2 BC4、3 RGBA8、4 BC5、5 BC1、6 BC3、7 R8、8 符号つきの BC4（ページの viewer.js と同じ）。
LO4TEX_FORMATS = {9: (1, 16), 3: (2, 8), 13: (3, None), 5: (4, 16), 0: (5, 8), 2: (6, 16), 19: (7, None),
                  4: (8, 8)}
# 塊でない形の 1 画素のバイト数（一番上の段だけを渡す）
LO4TEX_PIXEL_BYTES = {3: 4, 7: 1}
# 飾りのラベルの画像の形の名前（body_trim_default_color.passthrough_part_surface）→ LO4TEX の形の番号
LO4TEX_CODES_BY_NAME = {"bc7": 1, "bc4": 2, "rgba8": 3, "bc5": 4, "bc1": 5, "bc3": 6, "r8": 7, "bc4s": 8}
# 渡す画像の大きさの上限（Viewer の GPU の画像の大きさの上限より小さく）
MAX_SIZE = 4096
LO4TEX_MAGIC = b"LO4TEX\0\1"


def chain_bytes(width: int, height: int, block_bytes: int) -> int:
    """4×4 の塊の形の、1×1 までの全段の大きさ。"""
    total, w, h = 0, int(width), int(height)
    while True:
        total += max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * block_bytes
        if w == 1 and h == 1:
            return total
        w, h = max(1, w // 2), max(1, h // 2)


def surface_of(data: bytes) -> dict | None:
    """BC のまま渡せる画像なら {encoding, format, width, height, pixels}（BC は 1×1 までの全段、RGBA8 は一番上の段）。
    渡せない形（符号つきの BC5・並べ替えあり・段が欠けている・大きすぎる）なら None。"""
    from .fh6_swatch import read_swatch_surface
    try:
        surface = read_swatch_surface(data)
    except Exception:  # noqa: BLE001  読めない画像は渡さない（今までどおり PNG）
        return None
    pixels = surface.get("pixels")
    encoding = surface.get("encoding")
    if not surface.get("supported_bundle") or not pixels or int(surface.get("tiled_flag") or 0) or encoding is None:
        return None
    found = LO4TEX_FORMATS.get(int(encoding))
    width, height = int(surface.get("width") or 0), int(surface.get("height") or 0)
    if found is None or width < 1 or height < 1 or max(width, height) > MAX_SIZE:
        return None
    code, block = found
    if block is not None:
        if len(pixels) != chain_bytes(width, height, block):
            return None
        body = bytes(pixels)
    else:
        size = width * height * LO4TEX_PIXEL_BYTES[code]
        if len(pixels) < size:
            return None
        body = bytes(pixels[:size])
    return {"encoding": int(encoding), "format": code, "width": width, "height": height, "pixels": body}


def source_entry(data: bytes, reference: str, location: dict | None, sha256: str) -> dict | None:
    """原本 1 枚の記録（sha256・reference・location・encoding・width・height）。渡せない画像は None。"""
    surface = surface_of(data)
    if surface is None:
        return None
    entry = {"sha256": sha256, "reference": str(reference), "encoding": surface["encoding"],
             "width": surface["width"], "height": surface["height"]}
    if isinstance(location, dict):
        entry["location"] = dict(location)
    return entry


def scaled_size(width: int, height: int, max_size: int | None) -> tuple[int, int]:
    """長い辺が max_size 以下になるよう縮めた大きさ（PIL の resize の前と同じ丸め）。max_size が None なら同じ。"""
    if max_size is None or max(width, height) <= max_size:
        return int(width), int(height)
    scale = max_size / max(width, height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def descriptor(kind: str, sources: list[dict], max_size: int | None = None) -> dict:
    """texture の拡張の中身。出来上がりの大きさは 1 枚目の大きさ（max_size があれば、長い辺をそれ以下に縮める）。"""
    two = kind in TWO_SOURCE_KINDS
    if kind not in KINDS or not sources or len(sources) > 2 or (kind == "wheel" and len(sources) != 2) or (
            not two and len(sources) != 1):
        raise ValueError("BC のまま渡す画像の作り方・原本の数が不正")
    width, height = scaled_size(int(sources[0]["width"]), int(sources[0]["height"]), max_size)
    return {"version": VERSION, "kind": kind, "width": width, "height": height,
            "sources": [dict(source) for source in sources]}


def pack_lo4tex(surface: dict) -> bytes:
    """サーバーがページへ渡す形：LO4TEX の印と版（8 バイト）・形（LO4TEX_FORMATS の番号）・幅・高さ・画素。"""
    return LO4TEX_MAGIC + struct.pack("<III", surface["format"], surface["width"], surface["height"]) + surface["pixels"]


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def placeholder_png() -> bytes:
    """GLB の image に置く 1×1 の灰色の PNG（RGBA 128,128,255,255。拡張を読めない場合も法線として平らに見える色）。"""
    header = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    raw = b"\0" + bytes((128, 128, 255, 255))
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", header) + _png_chunk(b"IDAT", zlib.compress(raw, 9))
            + _png_chunk(b"IEND", b""))


PLACEHOLDER_PNG = placeholder_png()


def zip_location(archive_path, info) -> dict:
    """ZIP の項目の位置（サーバーが ZIP の目次を読まずに直接読むため。飾りの画像の source_location と同じ形）。"""
    from pathlib import Path
    return {"archive": str(Path(archive_path).resolve()), "offset": int(info.header_offset),
            "method": int(info.compress_type), "compressed": int(info.compress_size), "size": int(info.file_size)}


def add_texture(doc: dict, binary: bytearray, desc: dict, *, image_extras: dict | None = None,
                image_name: str | None = None, texture_name: str | None = None) -> int:
    """GLB の文書と BIN に、置き換えの PNG の image と、拡張つきの texture を足し、texture の番号を返す。"""
    binary.extend(b"\0" * (-len(binary) % 4))
    offset = len(binary)
    binary.extend(PLACEHOLDER_PNG)
    view = len(doc.setdefault("bufferViews", []))
    doc["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(PLACEHOLDER_PNG)})
    image = {"bufferView": view, "mimeType": "image/png"}
    if image_name:
        image["name"] = image_name
    if image_extras:
        image["extras"] = dict(image_extras)
    index = len(doc.setdefault("images", []))
    doc["images"].append(image)
    texture = {"source": index, "extensions": {EXTENSION: desc}}
    if texture_name:
        texture["name"] = texture_name
    textures = doc.setdefault("textures", [])
    textures.append(texture)
    used = doc.setdefault("extensionsUsed", [])
    if EXTENSION not in used:
        used.append(EXTENSION)
    return len(textures) - 1


def record_swatches(groups: object) -> list[dict]:
    """部品の色の記録（body_trim_colors.groups）にある、BC のまま渡す画像の記録（swatch）を集める。"""
    found: list[dict] = []
    if not isinstance(groups, dict):
        return found
    for record in groups.values():
        if not isinstance(record, dict):
            continue
        weave = record.get("carbon_weave")
        rmao = record.get("part_rmao")
        for entry in (record.get("normal_texture"), record.get("emission_texture"), record.get("alpha_texture"),
                      record.get("alpha_texture_2"), weave.get("mask") if isinstance(weave, dict) else None,
                      weave.get("normal") if isinstance(weave, dict) else None,
                      # 部品の光り方の画像（RoughMetalAO。2026-11-29）
                      rmao.get("texture") if isinstance(rmao, dict) else None):
            desc = entry.get("swatch") if isinstance(entry, dict) else None
            if isinstance(desc, dict):
                found.append(desc)
    return found


def desc_sources(descs: list[dict]) -> dict[str, dict]:
    """記録の一覧から、渡してよい原本（sha256 → {reference, location}）。"""
    found: dict[str, dict] = {}
    for desc in descs:
        for source in desc.get("sources") or []:
            sha = str((source or {}).get("sha256") or "")
            ref = (source or {}).get("reference")
            if len(sha) == 64 and isinstance(ref, str) and ref:
                found[sha] = {"reference": ref, "location": source.get("location")}
    return found


def texture_sources(doc: dict) -> dict[str, dict]:
    """GLB の文書の拡張から、渡してよい原本（sha256 → {reference, location}）を集める（サーバーが使う）。"""
    descs = [((texture or {}).get("extensions") or {}).get(EXTENSION) for texture in doc.get("textures") or []]
    return desc_sources([desc for desc in descs if isinstance(desc, dict)])


def part_ao_sources(scene_extras: object) -> dict[str, dict]:
    """車体の GLB の場面の extras の部品の陰の記録（lo4fh6_part_ao。source_stock_glb.part_ao_record）から、渡してよい原本
    （sha256 → {reference, location}）を集める（サーバーが使う。2026-11-29）。"""
    record = scene_extras.get("lo4fh6_part_ao") if isinstance(scene_extras, dict) else None
    maps = record.get("maps") if isinstance(record, dict) else None
    if not isinstance(maps, list):
        return {}
    return desc_sources([desc for desc in maps if isinstance(desc, dict)])


def part_png(kind: str, datas: list[bytes]) -> bytes | None:
    """部品の材質の画像（rgb・emission・normal・mask-*）を、以前の準備と同じ作り方の PNG にする（大きさは原本のまま）。
    BC を受け取れない GPU のため、サーバーが使う。作れなければ None。"""
    import io
    from PIL import Image, ImageChops
    from .fh6_swatch import decode_swatch_image
    from .png_settings import PNG_COMPRESS_LEVEL
    image, _meta = decode_swatch_image(datas[0], mode="RGBA" if kind == "mask-a" else "RGB")
    if image is None:
        return None
    if kind in ("mask-r", "mask-a"):
        image = image.getchannel("A" if kind == "mask-a" else "R")
    else:
        # 光り方の模様は明るさの形だけ（色は記録の発光の色）
        image = image.convert("L").convert("RGB")
        if kind == "emission" and len(datas) > 1:
            mask, _mask_meta = decode_swatch_image(datas[1])
            if mask is not None:
                channel = mask.convert("RGB").getchannel("R").resize(image.size, Image.BILINEAR)
                image = ImageChops.multiply(image, Image.merge("RGB", (channel, channel, channel)))
    output = io.BytesIO()
    image.save(output, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
    return output.getvalue()


def finish_swatches(finish_materials: object) -> list[dict]:
    """仕上げの材質の表（finish_materials.finishes）にある、BC のまま渡す画像の記録（模様・光り方・凹凸・ゆず肌。2026-11-29）。"""
    found: list[dict] = []
    finishes = finish_materials.get("finishes") if isinstance(finish_materials, dict) else None
    if not isinstance(finishes, dict):
        return found
    for row in finishes.values():
        # weave：カーボンの糸の向きのマスク（2026-12-07）
        for key in ("pattern", "rmao", "normal", "orange_peel", "weave"):
            entry = row.get(key) if isinstance(row, dict) else None
            desc = entry.get("swatch") if isinstance(entry, dict) else None
            if isinstance(desc, dict):
                found.append(desc)
    return found
