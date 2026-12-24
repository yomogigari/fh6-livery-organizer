"""ゲームのガレージの映り込み（立方体の環境マップ）を、利用者の PC のゲームの原本から読んでページへ渡す（2026-12-13）。

原本：`media/_library/Textures.zip` の `lighting/cubemaps/pgc3291_garage_cubemap_01/swatches/cubespec_main.swatchbin`
（ガレージの鏡面の映り込み。8,389,748 バイト）。SwatchBin（burG）の BCXT の画像 1 枚で、調べた形は次のとおり：
- 寸法 1024×1024、断面の形式 7（BC6H の符号なし。Pillow で DXGI 95 として復号すると倉庫の内装・天井の照明の帯が
  出て、96（符号つき）では白く飛ぶ）、並べ替えなし。
- 6 面（+X・−X・+Y・−Y・+Z・−Z の順。+Y が天井）で、面ごとに 1024 から 1×1 までの全段が続く
  （1 面 1,398,128 バイト × 6 ＝ 本体の大きさ 8,388,768 バイト）。
- 同じ場所の cubediff_main（64×64）も同じ形。ページは鏡面の方から PMREM で粗さごとのぼかしを作るので、使わない。

ページへは 512 の段から 1×1 までを BC6H のまま渡す（GPU が BPTC を受け取れるときだけページが求める）。原本の画像は
配布物・リポジトリ・キャッシュに入れない。同じプロセスでは 1 回読んだ物を覚える（約 2 MB）。
原本が無い・形が違うときは None を返し、ページは今までの映り込み（Xbox風 の部屋）のまま描く。

スタジオ（2026-12-23）：照明の「スタジオ（ゲーム）」は、同じ Textures.zip の `lighting/cubemaps/pgc3001_autoshow_cubemap_01`
（オートショーのスタジオ。天井の大きな白い明かり・クリーム色の折れた壁とオレンジの線・HORIZON の看板。Xbox の見本の
背景と同じ部屋）を使う。形はガレージと同じ（BC6H 符号なし・1024・6 面・11 段）で、見える背景にも貼るので 1024 の段から渡す。同じ場所の _02〜_05 は同じ部屋の
紫・赤・桃の色違いで、見本の色（クリームとオレンジ）は _01。
"""
from __future__ import annotations

import struct
import threading
import zipfile
from pathlib import Path

ARCHIVE = Path("media") / "_library" / "Textures.zip"
MEMBER = "lighting/cubemaps/pgc3291_garage_cubemap_01/swatches/cubespec_main.swatchbin"
# 渡せる立方体の名前と原本の場所（名前はページが求める受け口の名前）
CUBE_MEMBERS = {
    "garage": MEMBER,
    "autoshow": "lighting/cubemaps/pgc3001_autoshow_cubemap_01/swatches/cubespec_main.swatchbin",
}
BC6H_UNSIGNED = 7
FACES = 6
BLOCK_BYTES = 16
# 渡す一番大きい段の一辺（PMREM の元と背景に足りる大きさ。ガレージは 1024 の段を渡さない）
MAX_SERVED_SIZE = 512
# 立方体ごとの、渡す一番大きい段の一辺。スタジオは見える背景にも貼るので 1024 の段から渡す（約 8 MB）
MAX_SERVED_SIZES = {"garage": MAX_SERVED_SIZE, "autoshow": 1024}
# 渡す形：印と版（8 バイト）・一辺・段の数（各 4 バイト）、続いて面ごとに大きい段から順の BC6H の塊
MAGIC = b"LO4CUBE\0"
VERSION = 1

_lock = threading.Lock()
_cache: dict[str, bytes | None] = {}


def _level_bytes(size: int) -> int:
    blocks = max(1, (size + 3) // 4)
    return blocks * blocks * BLOCK_BYTES


def _chain_sizes(size: int) -> list[int]:
    sizes = [size]
    while sizes[-1] > 1:
        sizes.append(max(1, sizes[-1] // 2))
    return sizes


def pack_cube(data: bytes, max_size: int = MAX_SERVED_SIZE) -> bytes | None:
    """cubespec_main.swatchbin のバイト列から、ページへ渡す形を作る（max_size の段から）。形が違えば None。"""
    from fh_livery_preview_core.swatch_texture import SwatchFormatError, read_texture_surface
    try:
        surface = read_texture_surface(data)
    except (SwatchFormatError, struct.error, ValueError):
        return None
    size = surface.width
    if (surface.encoding != BC6H_UNSIGNED or surface.tiled or size != surface.height or size < 4
            or size & (size - 1) or surface.pixels is None):
        return None
    sizes = _chain_sizes(size)
    face_bytes = sum(_level_bytes(item) for item in sizes)
    if len(surface.pixels) != face_bytes * FACES:
        return None
    skip = 0
    while sizes[skip] > max_size:
        skip += 1
    head = sum(_level_bytes(item) for item in sizes[:skip])
    served = face_bytes - head
    body = b"".join(surface.pixels[face * face_bytes + head:(face + 1) * face_bytes] for face in range(FACES))
    if len(body) != served * FACES:
        return None
    return MAGIC + struct.pack("<III", VERSION, sizes[skip], len(sizes) - skip) + body


def garage_cube(content_root: Path | str | None, name: str = "garage") -> bytes | None:
    """ゲームのフォルダー（Content）から映り込みの立方体（既定はガレージ）を読んで渡す形にする。読めなければ None。"""
    member = CUBE_MEMBERS.get(name)
    if not content_root or not member:
        return None
    archive = Path(content_root) / ARCHIVE
    key = f"{str(archive).casefold()}|{name}"
    with _lock:
        if key in _cache:
            return _cache[key]
    try:
        with zipfile.ZipFile(archive) as opened:
            data = opened.read(member)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        data = None
    packed = pack_cube(data, MAX_SERVED_SIZES.get(name, MAX_SERVED_SIZE)) if data else None
    with _lock:
        _cache[key] = packed
    return packed
