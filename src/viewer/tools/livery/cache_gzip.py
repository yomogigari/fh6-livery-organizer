"""キャッシュのファイルを gzip で圧縮した形で置き、読むときに展開する（2026-11-29）。

車体の形の GLB（_fh6-vehicle-cache/meshes の *-wheelmorph-internal-*.glb）は 1 台 9〜20 MB で、キャッシュの 9 割近くを
占めていた。中身は量子化した頂点・番号の配列で、deflate で約 46% になる（8 台で 127 MB → 約 60 MB）。
部品の色の解析の記録（vehicle-analysis/body-trim-colors の JSON、1 台 約 0.6 MB）は約 18% になる。

- 形：ふつうの gzip（RFC 1952）の 1 つの塊。名前は今までと同じ（.glb・.json）にし、先頭の 3 バイト（1f 8b 08）で
  見分ける。GLB は「glTF」、JSON は「{」「[」で始まるので取り違えない。圧縮していない以前の形のファイルも、そのまま読める
  （作り直さない）。
- 速さ：deflate を 1 MiB ずつの独立した塊に分け、糸で並べて圧縮する（zlib は圧縮・展開の間 GIL を外す）。各塊は
  同期の印（Z_SYNC_FLUSH、最後だけ Z_FINISH）で終わるので、つなげると 1 つの deflate の流れになり、ふつうの gzip として
  ブラウザー・zlib・gzip の命令が読む。見出しの余りの欄（FEXTRA、副欄 "L4"）に各塊の圧縮した長さを書いておき、この
  プロセスで読むときは塊ごとに糸で並べて展開する（1 本で 15 MB 約 70 ms → 約 15 ms）。目次の無い gzip も読む（1 本で展開）。
  同じ中身・同じ強さなら同じバイト列になる。塊ごとに辞書を引き継がないので、引き継ぐより大きさが約 1% 増える。
- 強さ：LEVEL（6）。13.3 MB の車体で 1・3・6 を比べると、大きさは 46%・46%・45%、並べない圧縮の時間は 約 220・235・306 ms
  （8 台の平均）。はじめは準備の時間の短い 1 にした。2026-11-30 にホイールの部品も詰めた車体の形（10 台、塊を糸で
  並べる今の形）で測り直すと、1・3・6・9 で 66.9・66.2・64.8・64.7 MB（6 で −3.2%）、圧縮の時間は 1 台 約 48・53・67・73 ms、
  展開の時間は同じ（約 45 ms）だったので、6 にした。
- SHA-256 などの記録は、すべて展開した中身（GLB・JSON そのもの）の値にする（content_sha256）。ファイルのバイト列の
  SHA は記録に使わない（圧縮の有無・強さで変わるため）。
- ファイルの識別（場所・大きさ・更新日時）を鍵にするキャッシュは、置いたファイルの大きさ（圧縮した大きさ）を使う。
  中身の長さと比べる所は content_length を使う（gzip の末尾の ISIZE。4 GiB 未満の物だけを扱う）。
"""
from __future__ import annotations

import gzip
import hashlib
import os
import struct
import threading
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .chunked_write import write_bytes_chunked

MAGIC = b"\x1f\x8b\x08"
FORMAT = "lo4fh6.cache-gzip.v1"
LEVEL = 6
BLOCK_BYTES = 1 << 20
# gzip の見出し：印・deflate・旗 FEXTRA（4）・更新日時 0（同じ中身なら同じバイト列）・余りの旗 0・OS 不明（255）
_HEADER_FIXED = MAGIC + b"\x04" + b"\x00\x00\x00\x00" + b"\x00" + b"\xff"
_INDEX_ID = b"L4"
_MAX_PARTS = (0xFFFF - 4) // 4
_MAX_CONTENT = (1 << 32) - 1
_POOL: ThreadPoolExecutor | None = None
_POOL_LOCK = threading.Lock()


def _pool() -> ThreadPoolExecutor:
    global _POOL
    with _POOL_LOCK:
        if _POOL is None:
            _POOL = ThreadPoolExecutor(max_workers=max(2, min(8, (os.cpu_count() or 2))),
                                       thread_name_prefix="lo4fh6-cache-gzip")
        return _POOL


def _deflate_part(view: memoryview, start: int, end: int, last: bool, level: int) -> bytes:
    packer = zlib.compressobj(level, zlib.DEFLATED, -15)
    return packer.compress(view[start:end]) + packer.flush(zlib.Z_FINISH if last else zlib.Z_SYNC_FLUSH)


def compress(data: bytes | bytearray | memoryview, level: int = LEVEL) -> bytes:
    """data を gzip の 1 つの塊にする（1 MiB ずつの独立した塊を糸で並べて圧縮し、見出しに目次を書く）。"""
    view = memoryview(data).cast("B")
    size = len(view)
    if size > _MAX_CONTENT:
        raise ValueError("4 GiB 以上は圧縮して置かない")
    bounds = [(start, min(size, start + BLOCK_BYTES)) for start in range(0, size, BLOCK_BYTES)] or [(0, 0)]
    if len(bounds) > _MAX_PARTS:
        raise ValueError("塊が多すぎる")
    if len(bounds) == 1:
        parts = [_deflate_part(view, 0, size, True, level)]
        crc = zlib.crc32(view)
    else:
        pool = _pool()
        futures = [pool.submit(_deflate_part, view, start, end, index == len(bounds) - 1, level)
                   for index, (start, end) in enumerate(bounds)]
        crc = zlib.crc32(view)
        parts = [future.result() for future in futures]
    index = struct.pack(f"<{len(parts)}I", *(len(part) for part in parts))
    extra = _INDEX_ID + struct.pack("<H", len(index)) + index
    header = _HEADER_FIXED + struct.pack("<H", len(extra)) + extra
    return b"".join([header, *parts, struct.pack("<II", crc & 0xFFFFFFFF, size & 0xFFFFFFFF)])


def _parts_index(blob: bytes | memoryview) -> tuple[int, list[int]] | None:
    """この形の見出し（FEXTRA の副欄 L4）なら、deflate の始まりの位置と各塊の長さ。違えば None。"""
    if len(blob) < 12 or blob[3] != 0x04:
        return None
    xlen, = struct.unpack_from("<H", blob, 10)
    if 12 + xlen > len(blob) or xlen < 4 or bytes(blob[12:14]) != _INDEX_ID:
        return None
    length, = struct.unpack_from("<H", blob, 14)
    if length % 4 or 4 + length != xlen:
        return None
    sizes = list(struct.unpack_from(f"<{length // 4}I", blob, 16))
    start = 12 + xlen
    if start + sum(sizes) + 8 != len(blob):
        return None
    return start, sizes


def _inflate_part(view: memoryview, start: int, end: int) -> bytes:
    unpacker = zlib.decompressobj(-15)
    return unpacker.decompress(view[start:end]) + unpacker.flush()


def is_compressed_bytes(head: bytes | bytearray | memoryview) -> bool:
    return bytes(head[:3]) == MAGIC


def decompress(blob: bytes | bytearray | memoryview) -> bytes:
    """gzip の塊を展開する（gzip でなければそのまま bytes にして返す）。目次があれば塊ごとに糸で並べて展開する。"""
    if not is_compressed_bytes(blob):
        return bytes(blob)
    view = memoryview(blob).cast("B")
    found = _parts_index(view)
    if found is None or len(found[1]) < 2:
        return zlib.decompress(blob, 31)
    start, sizes = found
    offsets = []
    for size in sizes:
        offsets.append((start, start + size))
        start += size
    pool = _pool()
    futures = [pool.submit(_inflate_part, view, begin, end) for begin, end in offsets]
    out = b"".join(future.result() for future in futures)
    crc, isize = struct.unpack_from("<II", view, len(view) - 8)
    if len(out) & 0xFFFFFFFF != isize or zlib.crc32(out) & 0xFFFFFFFF != crc:
        raise zlib.error("gzip の中身の長さか CRC が違う")
    return out


def is_compressed(path: Path | str) -> bool:
    """ファイルが gzip の形で置いてあるか（先頭の 3 バイトだけを読む）。読めなければ OSError。"""
    with open(path, "rb") as handle:
        return handle.read(3) == MAGIC


def stored_bytes(path: Path | str) -> bytes:
    """置いてあるままのバイト列（圧縮していれば圧縮したまま）。"""
    return Path(path).read_bytes()


def read(path: Path | str) -> bytes:
    """中身（圧縮して置いてあれば展開した物、以前の形ならそのまま）。"""
    return decompress(Path(path).read_bytes())


def read_text(path: Path | str, encoding: str = "utf-8") -> str:
    return read(path).decode(encoding)


def read_prefix(path: Path | str, size: int) -> bytes:
    """中身の先頭 size バイト（圧縮していれば、その分だけ展開する）。中身が短ければ短いまま。"""
    with open(path, "rb") as handle:
        head = handle.read(3)
        if head != MAGIC:
            return head[:size] + handle.read(max(0, size - len(head)))
        handle.seek(0)
        unpacker = zlib.decompressobj(31)
        out = bytearray()
        while len(out) < size:
            block = handle.read(1 << 16)
            if not block:
                break
            out += unpacker.decompress(block, size - len(out))
            while unpacker.unconsumed_tail and len(out) < size:
                out += unpacker.decompress(unpacker.unconsumed_tail, size - len(out))
            if unpacker.eof:
                break
        return bytes(out[:size])


def open_content(path: Path | str):
    """中身を先頭から読むファイル（圧縮していれば展開しながら読む gzip のファイル、以前の形ならそのまま開く）。"""
    if is_compressed(path):
        return gzip.open(path, "rb")
    return open(path, "rb")


def content_length(path: Path | str, stat: os.stat_result | None = None) -> int:
    """中身の長さ（圧縮していれば gzip の末尾の ISIZE、以前の形ならファイルの大きさ）。読めなければ OSError。"""
    with open(path, "rb") as handle:
        head = handle.read(3)
        if head != MAGIC:
            return (stat or os.fstat(handle.fileno())).st_size
        handle.seek(-4, os.SEEK_END)
        return struct.unpack("<I", handle.read(4))[0]


def content_sha256(path: Path | str) -> str:
    """中身（展開した物）の SHA-256（16 進）。"""
    return hashlib.sha256(read(path)).hexdigest()


def write(path: Path | str, data: bytes | bytearray | memoryview, level: int = LEVEL) -> bytes:
    """data を圧縮して path に書く（数 MB ずつ書く）。書いた（圧縮した）バイト列を返す。"""
    packed = compress(data, level)
    write_bytes_chunked(path, packed)
    return packed


def write_text_atomic(path: Path | str, text: str, *, encoding: str = "utf-8", level: int = LEVEL) -> None:
    """文を圧縮して一時の名前に書き、置き換える（途中で止まっても半端なファイルは残らない）。"""
    target = Path(path)
    partial = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.partial")
    try:
        write(partial, text.encode(encoding), level)
        os.replace(partial, target)
    finally:
        try:
            partial.unlink()
        except OSError:
            pass
