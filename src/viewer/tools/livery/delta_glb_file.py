"""車体の形の GLB と差分だけで持つ GLB のファイル（<名前>.deltaglb。2026-11-28）。

タイヤの段の出来上がり（ページへ渡す GLB）は、車体の形の GLB（キャッシュの meshes、1 台 12〜30 MB）の BIN をそのまま
先頭に持ち、違うのは JSON の文書と BIN の後ろに足した分（1 台 約 2 MB）だけ。これを丸ごと書くと、車体の形と同じ物を
2 回持つ（8 台で 88 MB）。ここでは、差分（glb_delta の形。目録に土台の場所と識別を足す）だけをディスクに書き、
GLB が要るときにメモリーで組み立てる（ディスクには書かない）。

- ファイルの中身は glb_delta の差分（自前のバイト列は弱い圧縮）。目録の "base" に、土台（車体の形の GLB）の場所
  （差分のファイルからの相対の場所。別のドライブなら絶対の場所）・大きさ・更新日時を書く。土台の SHA-256 と出来上がりの
  SHA-256・大きさは glb_delta の目録の項目（base_sha256・target_sha256・target_length）。
- 土台の確かめ：大きさと更新日時が記録と同じならそのまま使う（土台の SHA は記録の値）。更新日時が違えば SHA-256 を
  求めて比べる（同じなら使う）。土台が無い・違うときは DeltaGlbBaseMissing（タイヤの段を作り直す）。
- 組み立てた結果の SHA は、開発用（LO4FH6_EVIDENCE=1）のときだけ確かめる（今までの丸ごとの写しも、大きさだけを
  確かめて使っていた）。
- bytes_memo（read_file・peek_file・file_sha256_hex・remember_file）は、この形の場所（is_delta_glb）を受け取ると
  ここへ回す。GLB を読む確かめ（材質の照合・段の検査）は、場所を変えずにそのまま組み立てた GLB を読む。
- 組み立てた GLB は 1 つだけ覚える（remember・compose）。表示のサーバーがページへ渡すときに取り出して（take）手放す。
- compose_soon は、組み立てを別の糸で先に始める（同じ窓での入れ替えで、URL をページへ渡すまでを待たせない。
  2026-11-28）。組み立ての途中に読み手（compose・take）が来たら、出来上がりを待って同じ中身を使う。
"""
from __future__ import annotations

import contextlib
import os
import struct
import threading
import zlib
from pathlib import Path

from .chunked_write import write_bytes_chunked
from . import bytes_memo, cache_gzip, glb_delta

SUFFIX = ".deltaglb"
BASE_FORMAT = "lo4fh6.delta-glb-base.v1"
_LOCK = threading.Lock()
# 差分のファイルの識別 → (目録, 差分のバイト列)。小さいので数件まで覚える
_MANIFESTS: dict[tuple, tuple[dict, bytes]] = {}
_MANIFEST_LIMIT = 8
# 組み立てた GLB（差分のファイルの識別, 中身）。1 つだけ
_COMPOSED: list = [None]
# 別の糸で組み立てている途中の差分のファイルの識別 → 終わりの知らせ（compose_soon）
_PENDING: dict[tuple, threading.Event] = {}
PENDING_WAIT_SECONDS = 60.0


class DeltaGlbError(OSError):
    """差分の GLB を読めない・組み立てられない（ファイルを読めないときと同じく OSError の一種。GLB のファイルを読む
    確かめは OSError を「読めない」として扱う）。"""


class DeltaGlbBaseMissing(DeltaGlbError):
    """土台（車体の形の GLB）が無い・作ったときと違う。差分を作り直せばよい。"""


def is_delta_glb(path) -> bool:
    text = os.fspath(path)
    return len(text) > len(SUFFIX) and text[-len(SUFFIX):].casefold() == SUFFIX


def _identity(path: Path) -> tuple | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return (os.path.normcase(os.path.abspath(path)), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def write(path: Path, target: bytes, base_path: Path, *, target_sha256: str | None = None) -> dict | None:
    """target（GLB）を土台（base_path の GLB）との差分にして path に書き、目録を返す。

    target の BIN が土台の BIN をそのまま先頭に持たないときは書かずに None（呼ぶ側が丸ごと書く）。
    書いたら、組み立てた GLB として target を覚える（同じプロセスで組み立て直さない）。
    """
    path, base_path = Path(path), Path(base_path)
    base = bytes_memo.read_file(base_path)
    stat = os.stat(base_path)
    # 土台は gzip で置いた車体の GLB のことがある（cache_gzip。2026-11-29）。記録の size は置いたファイルの大きさ、
    # base_length（glb_delta の目録）は中身の長さ
    if stat.st_size != len(base) and cache_gzip.content_length(base_path) != len(base):
        return None  # 読む間に変わった
    base_sha = bytes_memo.file_sha256_hex(base_path, base)
    target_sha = target_sha256 or bytes_memo.sha256_hex(target)
    try:
        location = os.path.relpath(os.path.abspath(base_path), os.path.abspath(path.parent))
    except ValueError:
        location = os.path.abspath(base_path)
    extra = {"base": {"format": BASE_FORMAT, "path": location, "size": stat.st_size,
                      "mtime_ns": stat.st_mtime_ns}}
    delta = glb_delta.make_prefix_delta(target, base, target_sha256=target_sha, base_sha256=base_sha, extra=extra)
    if delta is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.partial")
    write_bytes_chunked(partial, delta)
    partial.replace(path)
    manifest = glb_delta.read_manifest(delta)
    identity = _identity(path)
    if identity is not None:
        with _LOCK:
            _put_manifest(identity, manifest, delta)
            _COMPOSED[0] = (identity, target)
    return manifest


def _put_manifest(identity: tuple, manifest: dict, delta: bytes) -> None:
    while len(_MANIFESTS) >= _MANIFEST_LIMIT:
        _MANIFESTS.pop(next(iter(_MANIFESTS)))
    _MANIFESTS[identity] = (manifest, delta)


def _load(path: Path) -> tuple[tuple, dict, bytes]:
    """差分のファイルの識別・目録・中身（同じファイルなら覚えた物）。読めなければ DeltaGlbError。"""
    identity = _identity(path)
    if identity is None:
        raise DeltaGlbError("差分の GLB のファイルが無い")
    with _LOCK:
        found = _MANIFESTS.get(identity)
    if found is not None:
        return identity, found[0], found[1]
    try:
        delta = Path(path).read_bytes()
        manifest = glb_delta.read_manifest(delta)
    except (OSError, ValueError, zlib.error, struct.error) as exc:
        raise DeltaGlbError("差分の GLB を読めない") from exc
    base = manifest.get("base")
    if (not isinstance(base, dict) or base.get("format") != BASE_FORMAT or not isinstance(base.get("path"), str)
            or len(delta) != identity[3] or not isinstance(manifest.get("target_length"), int)):
        raise DeltaGlbError("差分の GLB の目録が不正")
    with _LOCK:
        _put_manifest(identity, manifest, delta)
    return identity, manifest, delta


def manifest(path) -> dict:
    """差分の目録（glb_delta の項目と base）。"""
    return _load(Path(path))[1]


def base_path(path) -> Path:
    location = manifest(path)["base"]["path"]
    return Path(location) if os.path.isabs(location) else Path(path).parent / location


def _base_sha(path: Path, recorded: dict) -> str | None:
    """土台の SHA-256（大きさと更新日時が記録と同じなら記録の値。違えば求める）。土台が無い・大きさが違えば None。"""
    base = base_path(path)
    try:
        stat = os.stat(base)
    except OSError:
        return None
    info = recorded["base"]
    if stat.st_size != info.get("size"):
        return None
    if stat.st_size != recorded.get("base_length"):
        try:  # gzip で置いた土台は中身の長さで比べる（2026-11-29）
            if cache_gzip.content_length(base, stat) != recorded.get("base_length"):
                return None
        except OSError:
            return None
    if stat.st_mtime_ns == info.get("mtime_ns"):
        return recorded["base_sha256"]
    try:
        return bytes_memo.file_sha256_hex(base)
    except OSError:
        return None


def base_ok(path) -> bool:
    """土台が今もあり、作ったときと同じ中身か（同じ大きさ・更新日時、または同じ SHA-256）。"""
    try:
        recorded = manifest(path)
    except DeltaGlbError:
        return False
    return _base_sha(Path(path), recorded) == recorded["base_sha256"]


def target_length(path) -> int:
    return int(manifest(path)["target_length"])


def target_sha256(path) -> str:
    return str(manifest(path)["target_sha256"])


def compose(path, *, keep: bool = True) -> bytes:
    """組み立てた GLB（覚えていればその中身）。土台が無い・違えば DeltaGlbBaseMissing。

    keep=True なら組み立てた中身を覚える（次の読み手が組み立て直さない）。別の糸で同じファイルを組み立てている
    途中（compose_soon）なら、終わるのを待ってから覚えた中身を使う（失敗していれば、ここで組み立て直す）。
    """
    target = Path(path)
    identity = _identity(target)
    with _LOCK:
        pending = _PENDING.get(identity) if identity is not None else None
    if pending is not None:
        pending.wait(PENDING_WAIT_SECONDS)
    return _compose(target, keep=keep)


def compose_soon(path) -> None:
    """組み立てを別の糸で先に始める（組み立てた中身は覚える。覚えていれば・組み立て中なら何もしない）。

    読み手（compose・take・bytes_memo.read_file）は、組み立てが終わるのを待って同じ中身を使う。組み立てに失敗したら
    何も覚えず、読み手が組み立て直す（同じ失敗なら同じ例外になる）。
    """
    target = Path(path)
    identity = _identity(target)
    if identity is None:
        return
    with _LOCK:
        held = _COMPOSED[0]
        if (held is not None and held[0] == identity) or identity in _PENDING:
            return
        done = threading.Event()
        _PENDING[identity] = done

    def run() -> None:
        try:
            _compose(target, keep=True)
        except Exception:  # noqa: BLE001  読み手が組み立て直して、同じ理由で止まる
            pass
        finally:
            with _LOCK:
                _PENDING.pop(identity, None)
            done.set()

    threading.Thread(target=run, name="lo4fh6-delta-glb-compose", daemon=True).start()


def _compose(target: Path, *, keep: bool) -> bytes:
    identity, recorded, delta = _load(target)
    with _LOCK:
        held = _COMPOSED[0]
    if held is not None and held[0] == identity:
        return held[1]
    base_sha = _base_sha(target, recorded)
    if base_sha != recorded["base_sha256"]:
        raise DeltaGlbBaseMissing("差分の GLB の土台（車体の形の GLB）が無い・作ったときと違う")
    base = bytes_memo.read_file(base_path(target))
    from .evidence_mode import evidence_enabled
    try:
        data = glb_delta.apply_delta(delta, base, base_sha256=base_sha, verify_target=evidence_enabled())
    except glb_delta.GlbDeltaBaseMismatch as exc:
        raise DeltaGlbBaseMissing(str(exc)) from exc
    except (glb_delta.GlbDeltaError, zlib.error, struct.error) as exc:
        raise DeltaGlbError(str(exc)) from exc
    if keep:
        with _LOCK:
            _COMPOSED[0] = (identity, data)
    return data


def remember(path, data: bytes) -> None:
    """組み立てた GLB として data を覚える（大きさが目録と同じときだけ）。"""
    try:
        identity, recorded, _ = _load(Path(path))
    except DeltaGlbError:
        return
    if type(data) is bytes and len(data) == recorded["target_length"]:
        with _LOCK:
            _COMPOSED[0] = (identity, data)


def peek(path) -> bytes | None:
    """覚えた組み立てた GLB（今の差分のファイルと同じときだけ）。組み立てない。"""
    identity = _identity(Path(path))
    with _LOCK:
        held = _COMPOSED[0]
    return held[1] if held is not None and identity is not None and held[0] == identity else None


def take(path) -> bytes:
    """組み立てた GLB を返し、覚えた中身を手放す（表示のサーバーがページへ渡すとき）。"""
    data = compose(path, keep=False)
    identity = _identity(Path(path))
    with _LOCK:
        held = _COMPOSED[0]
        if held is not None and held[0] == identity:
            _COMPOSED[0] = None
    return data


def forget(path) -> None:
    """覚えた組み立てた GLB が path の物なら手放す（表示のサーバーが、預かった中身をページへ渡した後）。"""
    identity = _identity(Path(path))
    with _LOCK:
        held = _COMPOSED[0]
        if held is not None and held[0] == identity:
            _COMPOSED[0] = None


def json_chunk(path) -> bytes:
    """組み立てた GLB の JSON の区画（土台を読まずに、差分の自前のバイト列から取り出す）。"""
    held = peek(path)
    if held is not None:
        source = held
    else:
        _, recorded, delta = _load(Path(path))
        segments = recorded.get("segments") or []
        if not segments or segments[0][0] != "o" or segments[0][1] != 0:
            source = compose(path)
        else:
            (size,) = struct.unpack_from("<I", delta, len(glb_delta.MAGIC))
            source = zlib.decompress(delta[len(glb_delta.MAGIC) + 4 + size:])
    if len(source) < 20 or source[:4] != b"glTF" or source[16:20] != b"JSON":
        raise DeltaGlbError("差分の GLB の JSON の区画が無い")
    (length,) = struct.unpack_from("<I", source, 12)
    if 20 + length > len(source):
        raise DeltaGlbError("差分の GLB の JSON の区画が途中で切れている")
    return bytes(source[20:20 + length])


def release() -> None:
    """覚えた組み立てた GLB を手放す（目録は小さいので残す）。"""
    with _LOCK:
        _COMPOSED[0] = None


def release_all() -> None:
    """覚えた組み立てた GLB と、目録・差分のバイト列（1 件 約 2 MB）を全部手放す（Viewer の窓を隠したとき。2026-11-28）。"""
    with _LOCK:
        _COMPOSED[0] = None
        _MANIFESTS.clear()


def remove(path) -> None:
    """差分のファイルを消す（覚えた物も捨てる）。"""
    target = Path(path)
    identity = _identity(target)
    with _LOCK:
        if identity is not None:
            _MANIFESTS.pop(identity, None)
            held = _COMPOSED[0]
            if held is not None and held[0] == identity:
                _COMPOSED[0] = None
    with contextlib.suppress(OSError):
        target.unlink()


__all__ = ["BASE_FORMAT", "DeltaGlbBaseMissing", "DeltaGlbError", "SUFFIX", "base_ok", "base_path", "compose",
           "compose_soon",
           "forget", "is_delta_glb", "json_chunk", "manifest", "peek", "release", "release_all", "remember", "remove", "take",
           "target_length", "target_sha256", "write"]
