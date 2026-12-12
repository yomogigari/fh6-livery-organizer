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
- 詰めた GLB（2026-12-05、glb_view_pack）：車体の形の GLB は、区画を glTF の標準の拡張 EXT_meshopt_compression の形に
  詰めてから gzip で置く（write の pack_glb。gzip だけのときの約 74%）。見出しの余りの欄に副欄 "LP"（詰める前の
  中身の長さ、4 バイト）を足し、詰めた物であることの印にする。読む関数（read・decompress・read_prefix・open_content・
  content_length・content_sha256）は、詰める前とまったく同じ中身（長さ・SHA も詰める前の物）を返す。詰めたままの
  GLB が要る所（試験・確かめ）は decompress(..., expand=False) を使う。
"""
from __future__ import annotations

import gzip
import hashlib
import io
import os
import struct
import threading
import zlib
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .chunked_write import write_bytes_chunked

MAGIC = b"\x1f\x8b\x08"
FORMAT = "lo4fh6.cache-gzip.v1"
LEVEL = 6
# 詰めた GLB（glb_view_pack）の強さ（2026-12-05）。詰めた形は差分を取った後なので、強さによる大きさの差が小さい
# （6 台で 1：24.93 MB・3：24.62・6：23.93、+4%）。圧縮の時間は 1 台 約 48 対 67 ms（11-30 の記録）なので 1 にする。
PACKED_LEVEL = 1
BLOCK_BYTES = 1 << 20
# gzip の見出し：印・deflate・旗 FEXTRA（4）・更新日時 0（同じ中身なら同じバイト列）・余りの旗 0・OS 不明（255）
_HEADER_FIXED = MAGIC + b"\x04" + b"\x00\x00\x00\x00" + b"\x00" + b"\xff"
_INDEX_ID = b"L4"
# 詰めた GLB の印（副欄 "LP"：詰める前の中身の長さ。2026-12-05）
_PACKED_ID = b"LP"
# 詰めた GLB の、詰める前の中身の SHA-256（副欄 "LS"、32 バイト。2026-12-05）。中身の SHA を求める所が戻さずに読む
_PACKED_SHA_ID = b"LS"
_MAX_PARTS = (0xFFFF - 4) // 4
_MAX_CONTENT = (1 << 32) - 1
_POOL: ThreadPoolExecutor | None = None
_POOL_LOCK = threading.Lock()
# 詰めた GLB の、詰める前の中身の覚え（ファイルの識別 (dev, ino, 大きさ, 更新日時) → 中身。2026-12-05）。
# 書いたばかりの物・変換の係から受け取った物・一度戻した物を、同じプロセスの中で戻し直さない。
# 名前の付け替え（一時の名前から置き換え）では識別が変わらないので、そのまま使える。
_PLAIN: "OrderedDict[tuple[int, int, int, int], bytes]" = OrderedDict()
_PLAIN_LIMIT = 2
_PLAIN_LOCK = threading.Lock()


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


def compress(data: bytes | bytearray | memoryview, level: int = LEVEL, *, plain_length: int | None = None,
             plain_sha256: bytes | None = None) -> bytes:
    """data を gzip の 1 つの塊にする（1 MiB ずつの独立した塊を糸で並べて圧縮し、見出しに目次を書く）。

    plain_length を渡すと、data は詰めた GLB で、詰める前の中身の長さが plain_length であることを見出しに書く。"""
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
    if plain_length is not None:
        if not 0 <= plain_length <= _MAX_CONTENT:
            raise ValueError("4 GiB 以上は圧縮して置かない")
        extra += _PACKED_ID + struct.pack("<HI", 4, plain_length)
        if plain_sha256 is not None:
            if len(plain_sha256) != 32:
                raise ValueError("SHA-256 の長さが違う")
            extra += _PACKED_SHA_ID + struct.pack("<H", 32) + plain_sha256
    if len(extra) > 0xFFFF:
        raise ValueError("塊が多すぎる")
    header = _HEADER_FIXED + struct.pack("<H", len(extra)) + extra
    return b"".join([header, *parts, struct.pack("<II", crc & 0xFFFFFFFF, size & 0xFFFFFFFF)])


def _header_fields(blob: bytes | memoryview) -> tuple[int, dict[bytes, bytes]] | None:
    """見出しの余りの欄（FEXTRA）の副欄。deflate の始まりの位置と {副欄の名前: 中身}。余りの欄が無い・壊れていれば None。"""
    if len(blob) < 12 or bytes(blob[:3]) != MAGIC or blob[3] != 0x04:
        return None
    xlen, = struct.unpack_from("<H", blob, 10)
    if 12 + xlen > len(blob):
        return None
    fields: dict[bytes, bytes] = {}
    at = 12
    while at + 4 <= 12 + xlen:
        name = bytes(blob[at:at + 2])
        length, = struct.unpack_from("<H", blob, at + 2)
        if at + 4 + length > 12 + xlen or name in fields:
            return None
        fields[name] = bytes(blob[at + 4:at + 4 + length])
        at += 4 + length
    if at != 12 + xlen:
        return None
    return 12 + xlen, fields


def _packed_length(fields: dict[bytes, bytes] | None) -> int | None:
    """詰めた GLB の印（副欄 LP）があれば、詰める前の中身の長さ。"""
    value = (fields or {}).get(_PACKED_ID)
    if value is None or len(value) != 4:
        return None
    return struct.unpack("<I", value)[0]


def _parts_index(blob: bytes | memoryview) -> tuple[int, list[int]] | None:
    """この形の見出し（FEXTRA の副欄 L4）なら、deflate の始まりの位置と各塊の長さ。違えば None。"""
    found = _header_fields(blob)
    if found is None or _INDEX_ID not in found[1]:
        return None
    start, fields = found
    index = fields[_INDEX_ID]
    if len(index) % 4:
        return None
    sizes = list(struct.unpack(f"<{len(index) // 4}I", index))
    if start + sum(sizes) + 8 != len(blob):
        return None
    return start, sizes


def _head_fields(handle) -> dict[bytes, bytes] | None:
    """開いたファイルの見出しの副欄（先頭から読む。読んだ後の位置は決めない）。"""
    handle.seek(0)
    head = handle.read(12)
    if len(head) < 12 or head[:3] != MAGIC or head[3] != 0x04:
        return None
    xlen, = struct.unpack_from("<H", head, 10)
    found = _header_fields(head + handle.read(xlen))
    return found[1] if found is not None else None


def _inflate_part(view: memoryview, start: int, end: int) -> bytes:
    unpacker = zlib.decompressobj(-15)
    return unpacker.decompress(view[start:end]) + unpacker.flush()


def is_compressed_bytes(head: bytes | bytearray | memoryview) -> bool:
    return bytes(head[:3]) == MAGIC


def decompress(blob: bytes | bytearray | memoryview, *, expand: bool = True) -> bytes:
    """gzip の塊を展開する（gzip でなければそのまま bytes にして返す）。目次があれば塊ごとに糸で並べて展開する。

    詰めた GLB（副欄 LP）は、expand が真なら詰める前の中身に戻して返す。偽なら詰めたままの GLB を返す。"""
    if not is_compressed_bytes(blob):
        return bytes(blob)
    view = memoryview(blob).cast("B")
    header = _header_fields(view)
    plain_length = _packed_length(header[1] if header is not None else None)
    out = _inflate(blob, view)
    if plain_length is None or not expand:
        return out
    from .glb_view_pack import ViewPackError, unpack
    try:
        plain = unpack(out)
    except ViewPackError as exc:
        raise zlib.error(f"詰めた GLB を戻せない：{exc}") from exc
    if len(plain) != plain_length:
        raise zlib.error("詰めた GLB を戻した長さが違う")
    return plain


def is_packed_bytes(blob: bytes | bytearray | memoryview) -> bool:
    """詰めた GLB を gzip で置いた物か（見出しの副欄 LP）。"""
    if not is_compressed_bytes(blob):
        return False
    header = _header_fields(memoryview(blob).cast("B")[:12 + 0xFFFF])
    return _packed_length(header[1] if header is not None else None) is not None


def _inflate(blob: bytes | bytearray | memoryview, view: memoryview) -> bytes:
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


class _PackedContent(io.RawIOBase):
    """詰めた GLB を gzip で置いたファイルの中身（詰める前の GLB）を先頭から読むファイル（2026-12-05）。

    先頭（GLB の見出しと JSON のチャンク）は、gzip の先頭だけを展開し、JSON に足した記述を外して作る（区画は戻さない）。
    JSON だけを読む所（材質・部品の記録の読み取りなど）は、これで全体を戻さずに済む。それより先を読まれたら、全体を
    戻した中身（read）から読む。"""

    def __init__(self, path: Path | str) -> None:
        super().__init__()
        self._path = path
        self._at = 0
        self._whole: bytes | None = None
        self._prefix = self._make_prefix()

    def _make_prefix(self) -> bytes:
        from .glb_view_pack import ViewPackError, restore_json
        with open(self._path, "rb") as handle:
            plain_length = _packed_length(_head_fields(handle))
            handle.seek(0)
            unpacker = zlib.decompressobj(31)
            head = bytearray()
            need = 20
            while len(head) < need:
                block = handle.read(1 << 16)
                if not block:
                    break
                head += unpacker.decompress(block)
                if len(head) >= 20 and need == 20:
                    if bytes(head[:4]) != b"glTF" or bytes(head[16:20]) != b"JSON":
                        raise zlib.error("詰めた GLB の見出しが違う")
                    need = 20 + struct.unpack_from("<I", head, 12)[0]
        if len(head) < need or plain_length is None:
            raise zlib.error("詰めた GLB が短い")
        body = bytes(head[20:need]).rstrip(b" ")
        try:
            original = restore_json(body)
        except ViewPackError as exc:
            raise zlib.error(f"詰めた GLB を戻せない：{exc}") from exc
        original += b" " * (-len(original) % 4)
        return (b"glTF" + struct.pack("<II", 2, plain_length) + struct.pack("<I", len(original)) + b"JSON"
                + original)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        view = memoryview(buffer).cast("B")
        if self._at < len(self._prefix):
            source = self._prefix
        else:
            if self._whole is None:
                self._whole = read(self._path)
                if self._whole[:len(self._prefix)] != self._prefix:
                    raise zlib.error("詰めた GLB の先頭が戻した中身と違う")
            source = self._whole
        chunk = source[self._at:self._at + len(view)]
        view[:len(chunk)] = chunk
        self._at += len(chunk)
        return len(chunk)


def is_compressed(path: Path | str) -> bool:
    """ファイルが gzip の形で置いてあるか（先頭の 3 バイトだけを読む）。読めなければ OSError。"""
    with open(path, "rb") as handle:
        return handle.read(3) == MAGIC


def stored_bytes(path: Path | str) -> bytes:
    """置いてあるままのバイト列（圧縮していれば圧縮したまま）。"""
    return Path(path).read_bytes()


def _file_key(path: Path | str) -> tuple[int, int, int, int] | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def _put_plain(key: tuple[int, int, int, int] | None, data: bytes) -> None:
    if key is None or type(data) is not bytes:
        return
    with _PLAIN_LOCK:
        _PLAIN[key] = data
        _PLAIN.move_to_end(key)
        while len(_PLAIN) > _PLAIN_LIMIT:
            _PLAIN.popitem(last=False)


def _get_plain(key: tuple[int, int, int, int] | None) -> bytes | None:
    if key is None:
        return None
    with _PLAIN_LOCK:
        found = _PLAIN.get(key)
        if found is not None:
            _PLAIN.move_to_end(key)
        return found


def remember_plain(path: Path | str, data: bytes) -> None:
    """詰めた GLB を置いたファイル（path）の、詰める前の中身として data を覚える（大きさが違えば覚えない）。
    詰めていないファイルでは何もしない（bytes_memo.remember_file が呼ぶ）。"""
    if type(data) is not bytes:
        return
    key = _file_key(path)
    try:
        if key is None or content_length(path) != len(data) or not is_packed_file(path):
            return
    except OSError:
        return
    if _file_key(path) == key:
        _put_plain(key, data)


def is_packed_file(path: Path | str) -> bool:
    """詰めた GLB を gzip で置いたファイルか（見出しだけを読む）。読めなければ OSError。"""
    with open(path, "rb") as handle:
        if handle.read(3) != MAGIC:
            return False
        return _packed_length(_head_fields(handle)) is not None


def read(path: Path | str) -> bytes:
    """中身（圧縮して置いてあれば展開した物、以前の形ならそのまま）。

    詰めた GLB は、同じプロセスで覚えた詰める前の中身があれば、それを返す（戻し直さない）。"""
    key = _file_key(path)
    found = _get_plain(key)
    if found is not None:
        return found
    blob = Path(path).read_bytes()
    out = decompress(blob)
    if out is not blob and len(out) != len(blob) and is_packed_bytes(blob) and _file_key(path) == key:
        _put_plain(key, out)
    return out


def read_text(path: Path | str, encoding: str = "utf-8") -> str:
    return read(path).decode(encoding)


def read_prefix(path: Path | str, size: int) -> bytes:
    """中身の先頭 size バイト（圧縮していれば、その分だけ展開する）。中身が短ければ短いまま。
    詰めた GLB は、全部を戻してから先頭を返す。"""
    with open(path, "rb") as handle:
        head = handle.read(3)
        if head != MAGIC:
            return head[:size] + handle.read(max(0, size - len(head)))
        if _packed_length(_head_fields(handle)) is not None:
            with io.BufferedReader(_PackedContent(path), 1 << 20) as content:
                return content.read(size)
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
    """中身を先頭から読むファイル（圧縮していれば展開しながら読む gzip のファイル、以前の形ならそのまま開く）。
    詰めた GLB は、詰める前の中身に戻した物を読むファイル（メモリーの上）。"""
    if is_compressed(path):
        with open(path, "rb") as handle:
            packed = _packed_length(_head_fields(handle)) is not None
        if packed:
            return io.BufferedReader(_PackedContent(path), 1 << 20)
        return gzip.open(path, "rb")
    return open(path, "rb")


def content_length(path: Path | str, stat: os.stat_result | None = None) -> int:
    """中身の長さ（圧縮していれば gzip の末尾の ISIZE、以前の形ならファイルの大きさ）。読めなければ OSError。
    詰めた GLB は、詰める前の中身の長さ（見出しの副欄 LP）。"""
    with open(path, "rb") as handle:
        head = handle.read(3)
        if head != MAGIC:
            return (stat or os.fstat(handle.fileno())).st_size
        plain_length = _packed_length(_head_fields(handle))
        if plain_length is not None:
            return plain_length
        handle.seek(-4, os.SEEK_END)
        return struct.unpack("<I", handle.read(4))[0]


def stored_sha256(path: Path | str) -> str | None:
    """詰めた GLB の見出しに書いた、詰める前の中身の SHA-256（16 進）。書いていなければ None。"""
    try:
        with open(path, "rb") as handle:
            if handle.read(3) != MAGIC:
                return None
            fields = _head_fields(handle)
    except OSError:
        return None
    if _packed_length(fields) is None:
        return None
    value = (fields or {}).get(_PACKED_SHA_ID)
    return value.hex() if value is not None and len(value) == 32 else None


def content_sha256(path: Path | str) -> str:
    """中身（展開した物）の SHA-256（16 進）。詰めた GLB は見出しに書いた値（戻さない）。"""
    stored = stored_sha256(path)
    if stored is not None:
        return stored
    return hashlib.sha256(read(path)).hexdigest()


def write(path: Path | str, data: bytes | bytearray | memoryview, level: int = LEVEL, *,
          pack_glb: bool = False) -> bytes:
    """data を圧縮して path に書く（数 MB ずつ書く）。書いた（圧縮した）バイト列を返す。

    pack_glb が真なら、data（GLB）の区画を詰めてから、強さ PACKED_LEVEL で圧縮する（glb_view_pack。詰められない形・
    自前の部品が無いときは詰めずに level で圧縮する）。読む関数は、どちらでも data と同じ中身を返す。"""
    packed_glb = None
    if pack_glb:
        from .glb_view_pack import pack
        plain = data if type(data) is bytes else bytes(data)
        # 中身の SHA-256 は、詰める処理（自前の部品。GIL を外す）と並べて求める（hashlib も GIL を外す）
        digest = _pool().submit(lambda: hashlib.sha256(plain).digest())
        packed_glb = pack(plain)
        sha = digest.result()
    if packed_glb is not None:
        blob = compress(packed_glb, min(level, PACKED_LEVEL), plain_length=len(data), plain_sha256=sha)
    else:
        blob = compress(data, level)
    write_bytes_chunked(path, blob)
    if packed_glb is not None:
        # 書いたばかりの中身を覚える（すぐ後の読み手が、ファイルから戻し直さない）
        _put_plain(_file_key(path), plain)
    return blob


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
