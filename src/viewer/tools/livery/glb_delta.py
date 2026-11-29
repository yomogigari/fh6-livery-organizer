"""GLB の差分の保存（キャッシュの容量を減らす。2026-11-20）。

標準タイヤ付きの車体などの GLB は、車体の形の GLB とほとんど同じ中身を持つ（4212 で 36.3 MB のうち 29.0 MB が同じ）。
丸ごと保存せず、土台の GLB との差分だけを保存し、使うときに組み立て直す。組み立てた GLB は元の GLB と 1 バイトも
違わない（SHA-256 で確かめる。違えば使わない）。

差分の形（.glbdelta）：
- 先頭 8 バイト：b"LO4GLBD1"
- 4 バイト：目録の長さ（little endian）、続けて目録（UTF-8 の JSON を zlib で圧縮したもの）
- 残り：自前のバイト列（zlib で圧縮）
目録：
- format・target_sha256・target_length・base_sha256・base_length
- header：GLB の先頭 12 バイトとチャンクの見出しを含む、BIN チャンクより前の全部（JSON チャンクを含む）は自前のバイト列に入れる
- segments：組み立ての順に [種類, 位置, 長さ]。種類 "b" は土台の GLB のバイト（位置は土台の中）、"o" は自前のバイト列
土台の GLB の中から同じバイト列を探す単位は、比べる GLB の bufferView（データの区画）。土台の bufferView と
バイト列が同じものを参照にし、ほかは自前のバイト列に入れる。区画の間の詰め物・BIN より後ろのチャンクも自前。

共有の区画（v2、2026-11-20）：
- 差分の大半はタイヤの画像で、同じ種類のタイヤを使う車どうしで中身が同じ（全件の撮影の 359 台で、延べ 1430 MB の
  画像の中身は 537 種類・27 MB）。共有の置き場（shared_store）を渡すと、画像の区画（SHARED_MIN_BYTES 以上で、土台に
  無いもの）を、中身の SHA-256 の名前（<SHA-256>.bin）で共有の置き場に置き、差分には種類 "s"（位置の代わりに
  SHA-256）として書く。
- 組み立てるときは、共有の置き場から読み、大きさと SHA-256 を確かめる。無い・壊れているときは
  GlbDeltaSharedMissing（GlbDeltaBaseMismatch の一種。差分を作り直せばよい）。
- 共有の区画を使う差分の目録の format は SHARED_FORMAT。今までの FORMAT の差分もそのまま読める。
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path

from .chunked_write import write_bytes_chunked
from . import bytes_memo, native_glb_delta

MAGIC = b"LO4GLBD1"
FORMAT = "lo4fh6.glb-delta.v1"
SHARED_FORMAT = "lo4fh6.glb-delta.v2-shared"
_FORMATS = (FORMAT, SHARED_FORMAT)
SHARED_DIR = "Shared-Blobs"
SHARED_MIN_BYTES = 4096
_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942


class GlbDeltaError(ValueError):
    """差分を作れない・組み立てた結果が元と一致しない。"""


class GlbDeltaBaseMismatch(GlbDeltaError):
    """差分の土台が、作ったときの土台と違う（土台が作り直された）。差分を作り直せばよい。"""


class GlbDeltaSharedMissing(GlbDeltaBaseMismatch):
    """共有の区画が無い・壊れている。差分を作り直せばよい（作り直すと共有の区画も置き直す）。"""


def shared_store_beside(materialized_store: Path) -> Path:
    """組み立てた GLB の置き場（…/wheel-tire/Materialized-GLB）の隣の共有の置き場（…/wheel-tire/Shared-Blobs）。"""
    return Path(materialized_store).parent / SHARED_DIR


def _put_shared(store: Path, data: bytes) -> str:
    """共有の区画を置き場に置き（同じ中身があれば置かない）、名前の SHA-256 を返す。"""
    digest = hashlib.sha256(data).hexdigest()
    path = store / f"{digest}.bin"
    try:
        if path.stat().st_size == len(data):
            return digest
    except OSError:
        pass
    store.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.partial")
    write_bytes_chunked(partial, data)
    partial.replace(path)
    return digest


def _get_shared(store: Path | None, digest: str, length: int) -> bytes:
    """共有の区画を読む。無い・大きさか SHA-256 が違えば GlbDeltaSharedMissing（壊れたものは消す）。"""
    if store is None:
        raise GlbDeltaSharedMissing("共有の区画の置き場が分からない")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise GlbDeltaError("GLB の差分の共有の区画の名前が不正")
    path = Path(store) / f"{digest}.bin"
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise GlbDeltaSharedMissing("共有の区画が無い") from exc
    if len(data) != length or hashlib.sha256(data).hexdigest() != digest:
        with contextlib.suppress(OSError):
            path.unlink()
        raise GlbDeltaSharedMissing("共有の区画が壊れている")
    return data


def _chunks(data: bytes) -> list[tuple[int, int, int]]:
    """GLB のチャンクの一覧 [(種類, データの開始位置, 長さ)]。GLB でなければ例外。"""
    if len(data) < 12:
        raise GlbDeltaError("GLB が短すぎる")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise GlbDeltaError("GLB の見出しが不正")
    chunks = []
    offset = 12
    while offset < length:
        if offset + 8 > length:
            raise GlbDeltaError("GLB のチャンクの見出しが途中で切れている")
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        start = offset + 8
        if start + chunk_length > length:
            raise GlbDeltaError("GLB のチャンクが途中で切れている")
        chunks.append((chunk_type, start, chunk_length))
        offset = start + chunk_length
    return chunks


def _views(data: bytes) -> tuple[int, int, list[tuple[int, int]], set[tuple[int, int]]]:
    """BIN チャンクの開始位置・長さと、bufferView の [(BIN の中の位置, 長さ)]（buffer 0 のものだけ）、
    そのうち画像（images[].bufferView）の区画の集合。"""
    chunks = _chunks(data)
    json_chunk = next((c for c in chunks if c[0] == _JSON_CHUNK), None)
    bin_chunk = next((c for c in chunks if c[0] == _BIN_CHUNK), None)
    if json_chunk is None:
        raise GlbDeltaError("GLB に JSON チャンクが無い")
    if bin_chunk is None:
        return 0, 0, [], set()
    doc = json.loads(data[json_chunk[1]:json_chunk[1] + json_chunk[2]])
    views = []
    by_index: dict[int, tuple[int, int]] = {}
    for index, view in enumerate(doc.get("bufferViews", []) or []):
        if int(view.get("buffer", 0)) != 0:
            continue
        start = int(view.get("byteOffset", 0))
        size = int(view.get("byteLength", 0))
        if size > 0 and 0 <= start and start + size <= bin_chunk[2]:
            views.append((start, size))
            by_index[index] = (start, size)
    images = set()
    for image in doc.get("images", []) or []:
        if isinstance(image, dict) and isinstance(image.get("bufferView"), int) and image["bufferView"] in by_index:
            images.add(by_index[image["bufferView"]])
    return bin_chunk[1], bin_chunk[2], views, images


def _prefix_delta(target: bytes, base: bytes,
                  shared_store: Path | None) -> tuple[list[list], bytearray] | None:
    """target の BIN が base の BIN をそのまま先頭に持つときの近道（2026-11-21、FH6 に近づける案 ⑤ の A）。

    タイヤの段の出来上がりはいつもこの形（各段が「入力の BIN が出力の先頭にそのまま残る」ことを確かめている）。
    区画ごとの照らし合わせ（土台と出来上がりの全区画の SHA-1）をせずに、[自前（BIN の見出しまで）, 土台の BIN 全体,
    後ろの分] にする。後ろの分の画像の区画は、今までどおり共有の置き場に置く。当てはまらなければ None。
    組み立てると target と同じバイト列になる（区画が target を隙間なく覆う）。
    """
    try:
        target_bin = next((c for c in _chunks(target) if c[0] == _BIN_CHUNK), None)
        base_bin = next((c for c in _chunks(base) if c[0] == _BIN_CHUNK), None)
    except GlbDeltaError:
        return None
    if target_bin is None or base_bin is None or base_bin[2] == 0 or target_bin[2] < base_bin[2]:
        return None
    bin_start, base_start, base_length = target_bin[1], base_bin[1], base_bin[2]
    # bytes に写して比べる（memoryview の比べは 1 バイトずつで、25 MB で約 3 倍遅かった）
    if target[bin_start:bin_start + base_length] != base[base_start:base_start + base_length]:
        return None
    # 区画の一覧は、自前の部品（native_glb、部品の版 6）があれば JSON を Python の辞書にせずに読む（2026-11-22）
    from .native_glb import glb_views
    native_views = glb_views(target)
    _, _, views, image_views = native_views if native_views is not None else _views(target)
    own = bytearray()
    segments: list[list] = []

    def add_own(start: int, end: int) -> None:
        if end <= start:
            return
        if segments and segments[-1][0] == "o" and segments[-1][1] + segments[-1][2] == len(own):
            segments[-1][2] += end - start
        else:
            segments.append(["o", len(own), end - start])
        own.extend(target[start:end])

    add_own(0, bin_start)  # BIN より前（GLB の見出し・JSON チャンク・BIN の見出し）
    segments.append(["b", base_start, base_length])
    cursor = bin_start + base_length
    for start, size in sorted(views):
        absolute = bin_start + start
        if absolute < cursor:
            continue  # 土台の BIN の中の区画（と、それに重なる区画）は、土台の分で入れ済み
        add_own(cursor, absolute)
        if shared_store is not None and size >= SHARED_MIN_BYTES and (start, size) in image_views:
            segments.append(["s", _put_shared(Path(shared_store), target[absolute:absolute + size]), size])
        else:
            add_own(absolute, absolute + size)
        cursor = absolute + size
    add_own(cursor, len(target))
    return segments, own


def make_delta(target: bytes, base: bytes, shared_store: Path | None = None) -> bytes:
    """target（GLB）を base（GLB）との差分にする。組み立て直すと target と同じバイト列になる。

    shared_store を渡すと、土台に無い画像の区画を共有の置き場に置き、差分には名前だけを書く。
    target の BIN が base の BIN をそのまま先頭に持つときは、近道（_prefix_delta）で作る。近道で作った差分は、
    ここでは組み立て直して確かめない（区画が target を隙間なく覆うことだけ確かめる。組み立てるときは、今までどおり
    出来上がりの SHA-256 で確かめる）。

    区切りの計算（_chunks・_views・_prefix_delta・区画の照らし合わせ）は、自前の部品（native_glb_delta、glb_delta.rs）が
    あればそちらで行う（2026-11-23）。部品が無い・扱わない形のときは、下の Python の処理で作る。
    """
    planned = native_glb_delta.plan_delta(target, base, SHARED_MIN_BYTES if shared_store is not None else 0)
    if planned is not None:
        prefix, segments, own = planned
        for segment in segments:
            if segment[0] == "s":  # 部品は target の中の位置を書く。共有の置き場に置いて名前に差し替える
                absolute = segment[1]
                segment[1] = _put_shared(Path(shared_store), target[absolute:absolute + segment[2]])
        if prefix:
            if sum(int(segment[2]) for segment in segments) != len(target):
                raise GlbDeltaError("GLB の差分の区画が出来上がりを覆っていない")
            return _pack_delta(target, base, segments, own)
        delta = _pack_delta(target, base, segments, own)
        if apply_delta(delta, base, shared_store) != target:
            raise GlbDeltaError("差分から組み立てた GLB が元と一致しない")
        return delta
    fast = _prefix_delta(target, base, shared_store)
    if fast is not None:
        segments, own = fast
        if sum(int(segment[2]) for segment in segments) != len(target):
            raise GlbDeltaError("GLB の差分の区画が出来上がりを覆っていない")
        return _pack_delta(target, base, segments, own)
    bin_start, bin_length, target_views, image_views = _views(target)
    base_bin_start, _, base_views, _ = _views(base)
    # 土台の区画を (長さ, SHA-1) で引けるようにする（同じ中身の区画が複数あれば最初のもの）
    index: dict[tuple[int, bytes], int] = {}
    for start, size in base_views:
        index.setdefault((size, hashlib.sha1(base[base_bin_start + start:base_bin_start + start + size]).digest()),
                         base_bin_start + start)
    own = bytearray()
    segments: list[list] = []

    def add_own(start: int, end: int) -> None:
        if end <= start:
            return
        if segments and segments[-1][0] == "o" and segments[-1][1] + segments[-1][2] == len(own):
            segments[-1][2] += end - start
        else:
            segments.append(["o", len(own), end - start])
        own.extend(target[start:end])

    def add_base(position: int, size: int) -> None:
        if segments and segments[-1][0] == "b" and segments[-1][1] + segments[-1][2] == position:
            segments[-1][2] += size
        else:
            segments.append(["b", position, size])

    cursor = 0
    if bin_length:
        add_own(0, bin_start)  # BIN より前（GLB の見出し・JSON チャンク・BIN の見出し）
        cursor = bin_start
        for start, size in sorted(target_views):
            absolute = bin_start + start
            if absolute < cursor:
                continue  # 重なる区画は、前の区画で入れ済み
            add_own(cursor, absolute)
            chunk = target[absolute:absolute + size]
            found = index.get((size, hashlib.sha1(chunk).digest()))
            if found is not None and base[found:found + size] == chunk:
                add_base(found, size)
            elif shared_store is not None and size >= SHARED_MIN_BYTES and (start, size) in image_views:
                segments.append(["s", _put_shared(Path(shared_store), chunk), size])
            else:
                add_own(absolute, absolute + size)
            cursor = absolute + size
    add_own(cursor, len(target))
    delta = _pack_delta(target, base, segments, own)
    if apply_delta(delta, base, shared_store) != target:
        raise GlbDeltaError("差分から組み立てた GLB が元と一致しない")
    return delta


def _pack_delta(target: bytes, base: bytes, segments: list[list], own, *, target_sha256: str | None = None,
                base_sha256: str | None = None, level: int = 6, extra: dict | None = None) -> bytes:
    """目録と自前のバイト列（bytearray か memoryview）から、差分のバイト列を作る。

    target_sha256・base_sha256 を渡すと、その値を目録に書く（求め直さない。中身の SHA であること）。
    level は自前のバイト列の圧縮の強さ。extra は目録に足す項目（読む側が使う。形の項目は上書きしない）。
    """
    manifest = dict(extra or {})
    manifest.update({
        "format": SHARED_FORMAT if any(s[0] == "s" for s in segments) else FORMAT,
        "target_sha256": target_sha256 or bytes_memo.sha256_hex(target),
        "target_length": len(target),
        "base_sha256": base_sha256 or bytes_memo.sha256_hex(base),
        "base_length": len(base),
        "segments": segments,
    })
    packed_manifest = zlib.compress(json.dumps(manifest, separators=(",", ":")).encode("utf-8"), 9)
    return MAGIC + struct.pack("<I", len(packed_manifest)) + packed_manifest + zlib.compress(own, level)


def make_prefix_delta(target: bytes, base: bytes, *, target_sha256: str | None = None,
                      base_sha256: str | None = None, level: int = 1, extra: dict | None = None) -> bytes | None:
    """target の BIN が base の BIN をそのまま先頭に持つときだけ、差分を作る（当てはまらなければ None）。

    タイヤの段の出来上がり（車体の形の GLB に原本のタイヤを足した物）を、車体の形の GLB との差分で保存するのに使う
    （2026-11-28）。共有の置き場は使わない（差分だけで閉じる）。SHA は分かっていれば渡す（求め直さない）。
    圧縮は既定で弱く（level 1）する（1 台 約 2 MB の自前のバイト列で、6 は約 35 ms、1 は約 17 ms。大きさは 1 割増し）。
    """
    planned = native_glb_delta.plan_delta(target, base, 0)
    if planned is not None:
        prefix, segments, own = planned
        if not prefix:
            return None
    else:
        fast = _prefix_delta(target, base, None)
        if fast is None:
            return None
        segments, own = fast
    if sum(int(segment[2]) for segment in segments) != len(target):
        raise GlbDeltaError("GLB の差分の区画が出来上がりを覆っていない")
    return _pack_delta(target, base, segments, own, target_sha256=target_sha256, base_sha256=base_sha256,
                       level=level, extra=extra)


def read_manifest(delta: bytes) -> dict:
    if not delta.startswith(MAGIC) or len(delta) < len(MAGIC) + 4:
        raise GlbDeltaError("GLB の差分ではない")
    (size,) = struct.unpack_from("<I", delta, len(MAGIC))
    start = len(MAGIC) + 4
    manifest = json.loads(zlib.decompress(delta[start:start + size]))
    if manifest.get("format") not in _FORMATS:
        raise GlbDeltaError("GLB の差分の版が違う")
    return manifest


def apply_delta(delta: bytes, base: bytes, shared_store: Path | None = None, *, base_sha256: str | None = None,
                verify_target: bool = True) -> bytes:
    """差分と土台から GLB を組み立てる。土台が違う・組み立てた結果の SHA-256 が記録と違えば例外。

    共有の区画（種類 "s"）は shared_store から読む。無い・壊れていれば GlbDeltaSharedMissing。
    base_sha256 を渡すと、土台の SHA としてその値を使う（ファイルの識別で覚えた値。求め直さない）。
    verify_target=False なら、組み立てた結果の SHA を確かめない（大きさだけ確かめる。土台の SHA が記録と同じで、
    差分のファイルが壊れていないときに使う。2026-11-28）。
    """
    manifest = read_manifest(delta)
    if len(base) != manifest["base_length"] or (
            base_sha256 or bytes_memo.sha256_hex(base)) != manifest["base_sha256"]:
        raise GlbDeltaBaseMismatch("GLB の差分の土台が違う")
    (size,) = struct.unpack_from("<I", delta, len(MAGIC))
    own = zlib.decompress(delta[len(MAGIC) + 4 + size:])
    # 区画の参照を順に確かめ、共有の区画を読む（例外は今までと同じ順・同じ文言）。組み立て直しは自前の部品
    # （native_glb_delta、glb_delta.rs）があればそちらで行い、無ければ Python で行う（2026-11-23）
    blobs: list[bytes] = []
    segments: list[list] = []
    for kind, position, length in manifest["segments"]:
        if kind == "s":
            blobs.append(_get_shared(shared_store, position, length))
            segments.append(["s", len(blobs) - 1, length])
            continue
        if kind not in ("b", "o"):
            raise GlbDeltaError("GLB の差分の区画の種類が不正")
        source = base if kind == "b" else own
        if position < 0 or position + length > len(source):
            raise GlbDeltaError("GLB の差分の参照が範囲の外")
        segments.append([kind, position, length])
    total = sum(int(segment[2]) for segment in segments)
    data = native_glb_delta.assemble(base, own, segments, blobs, total) if total == manifest["target_length"] else None
    if data is None:
        out = bytearray()
        for kind, position, length in segments:
            source = blobs[position] if kind == "s" else (base if kind == "b" else own)
            out.extend(source if kind == "s" else source[position:position + length])
        data = bytes(out)
    if len(data) != manifest["target_length"] or (
            verify_target and bytes_memo.sha256_hex(data) != manifest["target_sha256"]):
        raise GlbDeltaError("差分から組み立てた GLB の SHA が記録と違う")
    return data


def write_delta_file(path: Path, target: bytes, base: bytes, shared_store: Path | None = None) -> dict:
    """差分のファイルを書く（一時の名前に書いてから置き換える）。目録を返す。

    shared_store を渡すと、画像の区画を共有の置き場に置く（shared_store_beside で組み立ての置き場の隣を渡す）。
    """
    delta = make_delta(target, base, shared_store)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    write_bytes_chunked(partial, delta)
    partial.replace(path)
    return read_manifest(delta)


# ---- 組み立てた GLB の置き場（差分から組み立てた GLB を、表示の間だけファイルとして置く） ----
MATERIALIZED_DIR = "Materialized-GLB"
MATERIALIZED_KEEP = 4  # 側面の文字のある車は、標準タイヤと側面の文字の 2 つを使う
_VERIFIED_MATERIALIZED: set[tuple[str, int, int, int, int]] = set()


def _verified_identity(path: Path, stat: os.stat_result) -> tuple[str, int, int, int, int]:
    """確かめた GLB の識別。場所は resolve せず（Windows ではファイルを開いて閉じ、さらに stat する）abspath にし、
    どのファイルかは stat の機器と番号で見分ける（2026-11-20）。"""
    return (os.path.normcase(os.path.abspath(path)), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def _remember_verified(path: Path) -> None:
    _VERIFIED_MATERIALIZED.add(_verified_identity(path, path.stat()))


def _already_verified(path: Path, expected_sha: str) -> bool:
    """置き場の GLB が記録の SHA と同じか（同じプロセスで一度確かめたものは、大きさと時刻が同じなら確かめ直さない）。"""
    try:
        stat = path.stat()
    except OSError:
        return False
    if _verified_identity(path, stat) in _VERIFIED_MATERIALIZED:
        return True
    if bytes_memo.file_sha256_hex(path) != expected_sha:  # ファイルの識別で覚えた SHA（2026-11-23）
        return False
    _remember_verified(path)
    return True


def _mark_recently_used(path: Path) -> None:
    """最近使ったものとして、最終アクセスの時刻だけを今にする（更新日時は変えない）。

    更新日時を変えると、ファイルの識別（場所・大きさ・更新日時）が準備のたびに変わる。すると、照合済みの記録が
    外れて毎回 SHA を計算し直し、同じ車の次のペイントの差し替え（サーバーが渡す GLB の識別が前と同じときだけ
    働く）も効かなくなる（2026-11-20 に確認）。最終アクセスの時刻は明示して書くので、OS の自動更新の設定に依らない。
    """
    # 時刻を書く間は GIL を外す（vehicle_analysis_cache.set_access_time_now。2026-11-23）
    from .vehicle_analysis_cache import set_access_time_now
    set_access_time_now(path)


def _trim_store(store: Path, keep: Path) -> None:
    """置き場に残すのは、最近使った MATERIALIZED_KEEP 個まで（今使うものは残す）。"""
    try:
        entries = [p for p in store.iterdir() if p.is_file() and p.suffix == ".glb" and p != keep]
    except OSError:
        return
    entries.sort(key=lambda p: max(p.stat().st_atime, p.stat().st_mtime), reverse=True)
    for old in entries[MATERIALIZED_KEEP - 1:]:
        try:
            old.unlink()
        except OSError:
            pass


def place_materialized(store: Path, data: bytes, expected_sha: str, base: Path | None = None) -> Path:
    """組み立てた GLB（バイト列）を置き場に置いて場所を返す。SHA が記録と違えば例外。

    base を渡すと、置いた GLB の名前にも同じ土台を登録する（次の段がこの GLB を入力にして差分で保存できる）。
    """
    if bytes_memo.sha256_hex(data) != expected_sha:
        raise GlbDeltaError("組み立てた GLB の SHA が記録と違う")
    store.mkdir(parents=True, exist_ok=True)
    path = store / f"{expected_sha}.glb"
    if not _already_verified(path, expected_sha):
        partial = path.with_name(path.name + ".partial")
        write_bytes_chunked(partial, data)
        partial.replace(path)
        _remember_verified(path)
    # 置いた GLB の中身と SHA を同じプロセスで覚える（次の段と表示のサーバーが読み直さない・求め直さない。中身は
    # SHA で確かめ済み。2026-11-23）
    bytes_memo.remember_file(path, data, sha256_hex=expected_sha)
    _trim_store(store, path)
    if base is not None:
        register_delta_base(path.name, base)
    return path


def materialize(delta_path: Path, base_path: Path, store: Path, expected_sha: str) -> Path:
    """差分のファイルと土台の GLB から GLB を組み立てて置き場に置き、場所を返す。

    置き場にすでに同じ GLB があれば組み立てない。土台が違う・SHA が違えば GlbDeltaError。
    共有の区画は、置き場の隣の共有の置き場（shared_store_beside(store)）から読む。
    """
    store.mkdir(parents=True, exist_ok=True)
    path = store / f"{expected_sha}.glb"
    if _already_verified(path, expected_sha):
        _mark_recently_used(path)
        _trim_store(store, path)
        register_delta_base(path.name, base_path)
        return path
    delta = delta_path.read_bytes()
    if read_manifest(delta).get("target_sha256") != expected_sha:
        raise GlbDeltaError("GLB の差分の出来上がりの SHA が記録と違う")
    data = apply_delta(delta, bytes_memo.read_file(base_path), shared_store_beside(store))  # gzip の土台は展開した中身
    return place_materialized(store, data, expected_sha, base_path)


# ---- 差分の土台の登録（同じプロセスの中で、作った GLB の名前から土台の GLB を引く） ----
# 元の車体＋原本タイヤの GLB の名前（original-tire-<鍵>.glb）は、車体の形の GLB の SHA などから決まる。標準タイヤの段は
# その名前だけを受け取るので、鍵を決めた所（source_tire_local_runtime.local_tire_cache_paths）が土台を登録しておく。
_DELTA_BASES: dict[str, Path] = {}


def register_delta_base(name: str, base: Path) -> None:
    _DELTA_BASES[str(name)] = Path(base)


def delta_base_for(name: str) -> Path | None:
    base = _DELTA_BASES.get(str(name))
    return base if base is not None and base.is_file() else None
