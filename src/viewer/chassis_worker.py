"""車体の形の変換の係（2026-11-23）。ブリッジの窓（chassis_worker_client）が裏で立て、変換を頼む。

- 依頼ごとに vehicle_preview.convert_chassis_files を、準備と同じ原本の共有の読み（shared_archive_reads）の中で行う。
  依頼に first_stage_base（場所）があれば、ホイールの位置合わせの前の GLB を残した知らせを、返事の前に
  {"partial": {"path", "validation"}} の 1 件で送る（2026-11-28。頼んだ側は形の段を先に出す）。
  変換の表示（print）は返事の lines に入れて返す（やり取りの行と混ぜない）。
- 変換の中の例外は、そのまま返す（受け渡せない例外なら、受け渡せないことだけを返し、頼んだ側が同じプロセスで変換し直す）。
- 依頼の後に、このプロセスの覚え（GLB の中身・ファイルの読み）を捨てる（持ち続けない）。変換の依頼に keep_memos が
  あれば、変換の範囲の覚えを次の依頼まで残し、次が部品の色の解析（body_trim）なら使い回す（2026-11-28）。
- body_trim：cached_body_trim_colors を行い、結果（colors・cache_hit・location）を返す（頼んだ側は、その間に
  ホイールの塗装の振り分け等を進め、タイヤの段の糸と GIL を取り合わない。2026-11-28）。
- warm：部品の色の解析の初めの 1 回だけの準備（読み込み・`_library` の ZIP の目次）を済ませる（2026-11-28）。
- 立ち上がり（ready を返す前）に、最初の変換と部品の色の解析が初めて読み込む部品・画像の読み書きの準備・Rust の部品を
  済ませる。環境変数 LO4FH6_CHASSIS_WORKER_WARM_ROOT（ゲームの場所）があれば、warm と同じ ZIP の目次も読む
  （2026-11-28。頼んだ側は、Viewer の起動の初めに係を立てる）。
- 標準入力が閉じたら（頼んだプロセスが終わったら）終わる。頼んだ側は、このプロセスを Windows のジョブにも入れる。
- やり取り：標準入力・標準出力に、4 バイトの長さ（little endian）と pickle の 1 件ずつ（chassis_worker_client と同じ）。
- 書いた GLB の中身と SHA-256 は、返事と一緒に共有メモリー（multiprocessing.shared_memory）で渡す（2026-11-23。
  頼んだ側は書いたばかりの GLB を読み直さず・SHA を求め直さずに使う）。共有メモリーは次の依頼か終わりまで持ち、
  頼んだ側が写し終えてから解放される。作れなければ返事に中身を入れて渡す（遅いだけで結果は同じ）。
"""
from __future__ import annotations

import contextlib
import io
import os
import pickle
import struct
import sys
import time
from pathlib import Path

_FRAME = struct.Struct("<I")


def _read_exact(stream, size: int) -> bytes | None:
    chunks, remaining = [], size
    while remaining:
        chunk = stream.read(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _normal_priority() -> None:
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00000020)  # NORMAL_PRIORITY_CLASS


def main() -> int:
    viewer = Path(__file__).resolve().parent
    if str(viewer) not in sys.path:
        sys.path.insert(0, str(viewer))
    requests = sys.stdin.buffer
    replies = sys.stdout.buffer
    # やり取りに使う標準出力へ、ほかの表示が混ざらないようにする
    sys.stdout = sys.stderr

    def send(message) -> None:
        try:
            data = pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception as exc:  # noqa: BLE001  受け渡せない例外など
            data = pickle.dumps({"ok": False, "error": None, "unpicklable": f"{type(exc).__name__}: {exc}"},
                                protocol=pickle.HIGHEST_PROTOCOL)
        replies.write(_FRAME.pack(len(data)) + data)
        replies.flush()

    import vehicle_preview
    from tools.livery import bytes_memo, native_kernels, process_file_memo
    from tools.livery.material_runtime import current_scoped_memos, shared_archive_reads
    native_kernels.library()  # 部品を先に読み込む
    _warm_first_convert()
    warm_root = os.environ.get("LO4FH6_CHASSIS_WORKER_WARM_ROOT") or ""
    _warm_body_trim(Path(warm_root) if warm_root else None)
    if warm_root:
        _WARMED_ROOTS.add(warm_root)
    _normal_priority()
    send({"ready": True})
    shared = None  # 前の依頼の GLB を渡した共有メモリー（頼んだ側が写し終えているので、次の依頼で解放する）
    # 変換の後の部品の色の解析（body_trim）のために残した、変換の範囲の覚え（展開した ModelBin 等。2026-11-28）。
    # 次の依頼で使うか捨てる
    held: dict | None = None

    def release_memos() -> None:
        with contextlib.suppress(Exception):
            bytes_memo.release()
            process_file_memo.clear()

    while True:
        head = _read_exact(requests, _FRAME.size)
        if head is None:
            return 0
        body = _read_exact(requests, _FRAME.unpack(head)[0])
        if body is None:
            return 0
        message = pickle.loads(body)
        if not isinstance(message, dict) or message.get("op") == "quit":
            _release_shared(shared)
            return 0
        memos, held = held, None
        if message.get("op") == "body_trim":
            send(_body_trim(message.get("args") or {}, memos))
            release_memos()
            continue
        if message.get("op") == "warm":
            # 部品の色の解析の初めの 1 回だけの準備を、空いている間に済ませる（2026-11-28）
            if memos is not None:
                release_memos()
            root = str((message.get("args") or {}).get("content_root") or "")
            if root and root not in _WARMED_ROOTS:
                _warm_body_trim(Path(root))
                _WARMED_ROOTS.add(root)
            send({"ok": True})
            continue
        if memos is not None:
            release_memos()
        if message.get("op") != "convert":
            continue
        _release_shared(shared)
        shared = None
        started = time.perf_counter()
        lines = io.StringIO()
        keep = bool(message["spec"].get("keep_memos"))
        try:
            with contextlib.redirect_stdout(lines), shared_archive_reads():
                result = vehicle_preview.convert_chassis_files(
                    message["spec"], on_base=lambda info: send({"partial": info}))
                reply, shared = _attach_glb({"ok": True, "result": result}, Path(message["spec"]["mesh_path"]))
                if keep:
                    held = current_scoped_memos()
            result["lines"] = [line for line in lines.getvalue().splitlines() if line]
            result["seconds_in_worker"] = round(time.perf_counter() - started, 6)
            send(reply)
        except Exception as exc:  # noqa: BLE001  頼んだ側で同じ例外を出す
            held = None
            send({"ok": False, "error": exc})
        finally:
            if held is None:
                release_memos()


# 最初の変換が初めて読み込む部品（vehicle_preview の読み込みで入らない物。2026-11-28）
_FIRST_CONVERT_MODULES = (
    "tools.livery.portable_mesh_converter", "tools.livery.independent_chassis.standard_converter",
    "tools.livery.chassis_store", "tools.livery.glb_delta", "tools.livery.viewer_glb_slim",
    "tools.livery.glb_view_pack",
)


def _warm_first_convert() -> None:
    """最初の変換が初めて読み込む部品を先に読み込む（失敗は無視する。変換が同じ読み込みを行う）。"""
    for name in _FIRST_CONVERT_MODULES:
        with contextlib.suppress(Exception):
            __import__(name)


# 部品の色の解析の準備（_warm_body_trim）を済ませたゲームの場所
_WARMED_ROOTS: set[str] = set()


def _warm_body_trim(content_root: Path | None = None) -> None:
    """部品の色の解析の初めの 1 回だけにかかる準備（モジュールの読み込み・画像の書き出しの準備・`_library` の ZIP の
    目次）を先に済ませる（2026-11-28）。失敗は無視する（解析が同じ処理を行う）。"""
    with contextlib.suppress(Exception):
        from tools.livery import body_trim_default_color  # noqa: F401  解析が使うモジュールを一緒に読み込む
        from PIL import Image
        Image.init()
    if content_root is None:
        return
    from tools.livery import material_runtime
    for name in ("Textures.zip", "Materials.zip"):
        with contextlib.suppress(Exception):
            material_runtime._zip_file(Path(content_root) / "media" / "cars" / "_library" / name).close()


def _body_trim(args: dict, memos: dict | None) -> dict:
    """部品の色の解析（cached_body_trim_colors）を、このプロセスで行って返事にする（2026-11-28）。

    頼んだ側（準備の本体）は、変換の後にこれを頼み、その間にホイールの塗装の振り分け等を進める（同じプロセスで行うと
    GIL を取り合う）。memos（直前の変換の範囲の覚え）があれば、展開した ModelBin 等を使い回す。例外はそのまま返す。
    """
    from tools.livery.body_trim_default_color import cached_body_trim_colors
    from tools.livery.material_runtime import shared_archive_reads
    started = time.perf_counter()
    root = str(args.get("content_root") or "")
    if root and root not in _WARMED_ROOTS:
        # 準備を頼まれる前の初めての解析：ZIP の目次を糸に分ける前に 1 回だけ読む（糸ごとに同時に読み直さない）
        _warm_body_trim(Path(root))
        _WARMED_ROOTS.add(root)
    lines = io.StringIO()
    try:
        location: dict = {}
        with contextlib.redirect_stdout(lines), shared_archive_reads(memos=memos):
            colors, cache_hit = cached_body_trim_colors(
                Path(args["mesh_path"]), content_root=Path(args["content_root"]),
                vehicle_archive=Path(args["vehicle_archive"]), cache_root=Path(args["cache_root"]),
                texture_dir=Path(args["texture_dir"]), location=location)
        return {"ok": True, "result": {
            "colors": colors, "cache_hit": bool(cache_hit),
            "location": str(location["path"]) if location.get("path") else None,
            "lines": [line for line in lines.getvalue().splitlines() if line],
            "seconds_in_worker": round(time.perf_counter() - started, 6)}}
    except Exception as exc:  # noqa: BLE001  頼んだ側で同じ例外を出す
        return {"ok": False, "error": exc}


def _attach_glb(reply: dict, mesh_path: Path):
    """書いた GLB の中身と SHA-256 を返事に付ける（共有メモリーで。作れなければ中身をそのまま入れる）。

    中身が無い・読めないときは付けない（頼んだ側はファイルから読む）。戻り値は (返事, 共有メモリー or None)。
    """
    from tools.livery import bytes_memo
    try:
        data = bytes_memo.read_file(mesh_path)
        stat = mesh_path.stat()
        if len(data) != stat.st_size:
            # gzip で置いた車体の GLB（cache_gzip。2026-11-29）は、中身の長さで確かめる
            from tools.livery import cache_gzip
            if len(data) != cache_gzip.content_length(mesh_path):
                return reply, None
        sha = bytes_memo.file_sha256_hex(mesh_path, data)
    except (OSError, ValueError):
        return reply, None
    reply["glb_sha256"] = sha
    reply["glb_identity"] = (stat.st_size, stat.st_mtime_ns)
    try:
        from multiprocessing import shared_memory
        block = shared_memory.SharedMemory(create=True, size=len(data))
        block.buf[:len(data)] = data
        reply["glb_shared"] = {"name": block.name, "size": len(data)}
        return reply, block
    except Exception:  # noqa: BLE001  共有メモリーが作れなければ中身を返事に入れる
        reply["glb"] = data
        return reply, None


def _release_shared(block) -> None:
    if block is None:
        return
    with contextlib.suppress(Exception):
        block.close()
    with contextlib.suppress(Exception):
        block.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
