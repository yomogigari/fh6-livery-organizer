"""タイヤの段で、同じ GLB のバイト列の SHA-256 と、書いたばかりのファイルの中身を、同じプロセスの中で覚える
（2026-11-21、FH6 に近づける案 ⑤ の A）。

- タイヤの段では、同じ 25 MB の GLB の SHA-256 を、確かめ・証拠・差分・置き場で何度も求めていた（1 回 約 15 ms）。
  sha256_digest は、書き換えられない bytes のオブジェクトだけを覚え、同じオブジェクト（is）のときだけ覚えた値を使う。
  中身が同じでも別のオブジェクトなら求め直す（取り違えない）。bytearray などの書き換えられる物は覚えない。
- 書いたばかりの GLB（途中の GLB）を次の段がファイルから読み直していた。remember_file で覚えた物は、read_file が、
  場所・大きさ・更新日時が同じときだけ、同じバイト列を返す（違えばファイルから読む）。
- 覚えるのは直近の数件だけ。release でまとめて捨てる（Viewer は窓を閉じても残るので、タイヤの段の後に捨てる）。
- ファイル全体の SHA-256（16 進）は、ファイルの識別（場所・大きさ・更新日時・番号）を鍵に 1 か所で覚える
  （file_sha256_hex。2026-11-23）。車体の GLB の SHA を、部品の色の解析・段の検査・材質の証拠・タイヤの段の鍵・
  消した印の照合がそれぞれ求め直していた（25 MB を 1 台で 5 回）。鍵は小さいので release では捨てない（ファイルが
  変われば大きさか更新日時が変わるので、古い値は使われない）。
- 車体の形の GLB と差分だけで持つ GLB（<名前>.deltaglb、delta_glb_file。2026-11-28）の場所を受け取ったら、
  read_file・peek_file・file_sha256_hex・remember_file は delta_glb_file へ回す（組み立てた GLB の中身と SHA）。
- gzip で圧縮して置いたキャッシュのファイル（cache_gzip。2026-11-29）は、read_file が展開した中身を返し、
  file_sha256_hex は展開した中身の SHA を返す。remember_file は、ファイルの大きさが圧縮した大きさでも、中身の長さ
  （gzip の末尾の ISIZE）が data と同じなら覚える。識別（場所・大きさ・更新日時）は置いたファイルの物のまま。
"""
from __future__ import annotations

import hashlib
import os
import threading
from collections import OrderedDict
from pathlib import Path

SHA_LIMIT = 4
FILE_LIMIT = 3  # 車体の GLB・元の車体＋原本タイヤの GLB・標準タイヤの GLB（2026-11-23。以前は 2）
# 鍵（場所と 64 文字）だけなので多めに持つ。16 件では同じ窓で 8 台を回すと車体の GLB の SHA が外れ、入れ替えのたびに
# 12〜30 MB を読んで求め直していた（1 台 約 0.025 秒。2026-11-28）
FILE_SHA_LIMIT = 256
SMALL_BYTES = 1 << 20  # これより小さい物は覚えない（求め直す方が速い）
_DELTA_SUFFIX = ".deltaglb"  # delta_glb_file.SUFFIX
_LOCK = threading.Lock()
_SHA_BY_OBJECT: "OrderedDict[int, tuple[bytes, bytes]]" = OrderedDict()
_FILES: "OrderedDict[str, tuple[tuple[int, int, int, int], bytes]]" = OrderedDict()
_FILE_SHA: "OrderedDict[str, tuple[tuple[int, int, int, int], str]]" = OrderedDict()


def _is_delta(path) -> bool:
    """車体の形の GLB と差分だけで持つ GLB の場所か（delta_glb_file.is_delta_glb と同じ）。"""
    text = os.fspath(path)
    return text[-len(_DELTA_SUFFIX):].casefold() == _DELTA_SUFFIX and len(text) > len(_DELTA_SUFFIX)


def sha256_digest(data) -> bytes:
    """data の SHA-256（digest）。大きな bytes のオブジェクトは、同じオブジェクトなら覚えた値を使う。"""
    if type(data) is not bytes or len(data) < SMALL_BYTES:
        return hashlib.sha256(data).digest()
    key = id(data)
    with _LOCK:
        found = _SHA_BY_OBJECT.get(key)
        if found is not None and found[0] is data:
            _SHA_BY_OBJECT.move_to_end(key)
            return found[1]
    value = hashlib.sha256(data).digest()
    with _LOCK:
        _SHA_BY_OBJECT[key] = (data, value)
        _SHA_BY_OBJECT.move_to_end(key)
        while len(_SHA_BY_OBJECT) > SHA_LIMIT:
            _SHA_BY_OBJECT.popitem(last=False)
    return value


def sha256_hex(data) -> str:
    return sha256_digest(data).hex()


def _identity(path: Path) -> tuple[str, tuple[int, int, int, int]] | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return os.path.normcase(os.path.abspath(path)), (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def _put_file_sha(identity: tuple[str, tuple[int, int, int, int]], value: str) -> None:
    with _LOCK:
        _FILE_SHA[identity[0]] = (identity[1], value)
        _FILE_SHA.move_to_end(identity[0])
        while len(_FILE_SHA) > FILE_SHA_LIMIT:
            _FILE_SHA.popitem(last=False)


def _length_matches(path: Path, identity: tuple[str, tuple[int, int, int, int]] | None, length: int) -> bool:
    """ファイルの中身の長さが length か（大きさが違えば、圧縮して置いた物の中身の長さで比べる）。"""
    if identity is None:
        return False
    if identity[1][2] == length:
        return True
    from . import cache_gzip
    try:
        return cache_gzip.content_length(path) == length and cache_gzip.is_compressed(path)
    except OSError:
        return False


def _read_content(path: Path) -> bytes:
    from . import cache_gzip
    return cache_gzip.read(path)


def remember_file(path: Path, data: bytes, *, sha256_hex: str | None = None) -> None:
    """書いたばかりのファイル（path）の中身として data を覚える（大きさが違えば覚えない）。

    sha256_hex を渡すと、そのファイルの SHA-256 としても覚える（求め直さない。中身の SHA であること）。
    差分だけで持つ GLB の場所なら、組み立てた GLB の中身として覚える（SHA は差分の目録の値を使う）。
    """
    if type(data) is not bytes or len(data) < SMALL_BYTES:
        return
    if _is_delta(path):
        from . import delta_glb_file
        delta_glb_file.remember(path, data)
        return
    identity = _identity(Path(path))
    if not _length_matches(Path(path), identity, len(data)):
        return
    if identity[1][2] != len(data):
        # 詰めた GLB（cache_gzip。2026-12-05）なら、詰める前の中身としても覚える（表示のサーバーなどが戻し直さない）
        from . import cache_gzip
        cache_gzip.remember_plain(path, data)
    with _LOCK:
        _FILES[identity[0]] = (identity[1], data)
        _FILES.move_to_end(identity[0])
        while len(_FILES) > FILE_LIMIT:
            _FILES.popitem(last=False)
    if isinstance(sha256_hex, str) and len(sha256_hex) == 64:
        _put_file_sha(identity, sha256_hex.lower())


def moved(old: Path, new: Path) -> None:
    """覚えたファイルの名前を付け替える（一時の名前に書いてから置き換えたとき）。中身の識別が同じときだけ。"""
    old_key = os.path.normcase(os.path.abspath(old))
    identity = _identity(Path(new))
    with _LOCK:
        found = _FILES.pop(old_key, None)
        sha = _FILE_SHA.pop(old_key, None)
        if identity is None:
            return
        if found is not None and found[0][2:] == identity[1][2:]:
            _FILES[identity[0]] = (identity[1], found[1])
            while len(_FILES) > FILE_LIMIT:
                _FILES.popitem(last=False)
        if sha is not None and sha[0][2:] == identity[1][2:]:
            _FILE_SHA[identity[0]] = (identity[1], sha[1])


def read_file(path: Path) -> bytes:
    """ファイルの中身。remember_file で覚えた物と場所・大きさ・更新日時が同じなら、覚えたバイト列を返す。

    差分だけで持つ GLB の場所なら、組み立てた GLB（土台が無い・違えば delta_glb_file.DeltaGlbBaseMissing）。
    """
    if _is_delta(path):
        from . import delta_glb_file
        return delta_glb_file.compose(path)
    identity = _identity(Path(path))
    if identity is not None:
        with _LOCK:
            found = _FILES.get(identity[0])
        if found is not None and found[0] == identity[1]:
            return found[1]
    data = _read_content(Path(path))
    if identity is not None and len(data) != identity[1][2]:
        # 圧縮して置いたファイルは、展開した中身を覚える（同じ準備の中で、検査・塗装の振り分け・差分の組み立てが
        # 同じ車体の GLB を読む。1 回の展開は 15 MB で数十 ms。2026-11-29）
        remember_file(Path(path), data)
    return data


def peek_file(path: Path) -> bytes | None:
    """remember_file で覚えた中身（場所・大きさ・更新日時が今のファイルと同じときだけ）。覚えていなければ None。

    ファイルからは読まない（2026-11-23。表示のサーバーへ、書いたばかりの GLB をディスクから読み直さずに渡す）。
    差分だけで持つ GLB の場所なら、覚えた組み立てた GLB（組み立てない）。
    """
    if _is_delta(path):
        from . import delta_glb_file
        return delta_glb_file.peek(path)
    identity = _identity(Path(path))
    if identity is None:
        return None
    with _LOCK:
        found = _FILES.get(identity[0])
    return found[1] if found is not None and found[0] == identity[1] else None


def known_file_sha256_hex(path: Path) -> str | None:
    """覚えたファイル全体の SHA-256（場所・大きさ・更新日時・番号が今のファイルと同じときだけ）。無ければ None（読まない）。

    差分だけで持つ GLB の場所なら、差分の目録の値（目録が読めなければ None）。
    """
    if _is_delta(path):
        from . import delta_glb_file
        try:
            return delta_glb_file.target_sha256(path)
        except OSError:
            return None
    identity = _identity(Path(path))
    if identity is None:
        return None
    with _LOCK:
        found = _FILE_SHA.get(identity[0])
    return found[1] if found is not None and found[0] == identity[1] else None


def file_sha256_hex(path: Path, data: bytes | None = None) -> str:
    """ファイル全体の SHA-256（16 進）。同じファイル（場所・大きさ・更新日時・番号）のあいだ、覚えた値を使う。

    data を渡すと、それをファイルの中身として使う（読まない。大きさが違えば読む）。渡さなければ、覚えた中身
    （remember_file）か、ファイルから読んだ中身で求める（中身は覚えない。ZIP など大きな物を持ち続けない）。
    ファイルが無いときは覚えず、読んで例外になる。
    差分だけで持つ GLB の場所なら、組み立てた GLB の SHA-256（差分の目録の値。組み立てない）。
    """
    if _is_delta(path):
        from . import delta_glb_file
        return delta_glb_file.target_sha256(path)
    target = Path(path)
    identity = _identity(target)
    if identity is not None:
        with _LOCK:
            found = _FILE_SHA.get(identity[0])
        if found is not None and found[0] == identity[1]:
            return found[1]
    if identity is not None and identity[1][2] != (len(data) if data is not None else -1):
        # 詰めて置いた車体の GLB（cache_gzip。2026-12-05）は、見出しに書いた中身の SHA を使う（戻さない）
        from . import cache_gzip
        stored = cache_gzip.stored_sha256(target)
        if stored is not None:
            _put_file_sha(identity, stored)
            return stored
    if data is None or (identity is not None and not _length_matches(target, identity, len(data))):
        data = peek_file(target) if identity is not None else None
        if data is None:
            data = _read_content(target)
    value = sha256_hex(data)
    if _length_matches(target, identity, len(data)):
        _put_file_sha(identity, value)
    return value


def release() -> None:
    """覚えた物（バイト列）を捨てる。ファイルの SHA の鍵は小さいので残す。"""
    with _LOCK:
        _SHA_BY_OBJECT.clear()
        _FILES.clear()


def release_all() -> None:
    """覚えた物を、ファイルの SHA の鍵も含めて全部捨てる（Viewer の窓を隠したとき。2026-11-28）。"""
    release()
    with _LOCK:
        _FILE_SHA.clear()
