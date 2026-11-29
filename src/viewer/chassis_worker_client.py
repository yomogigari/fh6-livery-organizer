"""車体の形の変換を、別のプロセス（変換の係、chassis_worker.py）で行うための窓口（2026-11-23）。

初めて開く車では、車体の形の変換（1 台 約 1.5 秒の CPU、そのうち約 0.6 秒は GIL を持つ）が、同じプロセスのペイントの段・
タイヤの段の下ごしらえと GIL を取り合っていた。係のプロセスで変換すれば取り合わない。

- 係は、ブリッジの窓で開く起動の初め（Organizer の起動で待たせる Viewer では待つ前。2026-11-28）と、窓が件を始める
  とき（_open_standalone_job）に、裏の糸で立てる（ensure_started。立っていれば何もしない）。ゲームの場所を渡せば、係は
  立ち上がりの中で部品の色の解析の初めの準備も済ませる。
- 係が立ち上がる途中に変換を頼まれたら、立ち上がるのを START_WAIT_SECONDS まで待ってから係に頼む（2026-11-28。
  起動して最初の 1 台で、このプロセスで変換して GIL を取り合うより早い）。待っても立たない件、係が使えない・別の件を
  変換中のときは、今までどおり同じプロセスで変換する（convert が None を返す）。
- 係が落ちた・返事が期限（CONVERT_TIMEOUT_SECONDS）までに来ない・返事が読めないときは、係を終わらせて None を返す
  （呼び出し側は同じプロセスで変換し直す。係が書きかけた GLB は、変換の候補の一時ファイルなので使われない）。次の件の
  前に係を立て直す。
- 変換の中の例外（原本の不適合など）は、係から同じ例外として受け取って出す（同じプロセスで変換したときと同じ）。
  例外を受け渡せないときは None（同じプロセスで変換し直して、同じ例外を出す）。
- 係は Windows のジョブ（閉じたら中のプロセスを終わらせる）に入れる。このプロセスが終わる・落ちると、係も終わる。
  普通に終わるときは、atexit で係に終わりを頼み、待ってから終わらせる。
- 環境変数 LO4FH6_CHASSIS_WORKER=0 で使わない。
- やり取り：係の標準入力・標準出力に、4 バイトの長さ（little endian）と pickle の 1 件ずつ。
"""
from __future__ import annotations

import atexit
import os
import pickle
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

CONVERT_TIMEOUT_SECONDS = 120.0
START_TIMEOUT_SECONDS = 60.0
# 立ち上がる途中の係を、変換の依頼が待つ秒（係の立ち上がりは 約 0.7〜1 秒。2026-11-28）
START_WAIT_SECONDS = 2.5
_FRAME = struct.Struct("<I")


class _WorkerFailed(Exception):
    """係とのやり取りの失敗（同じプロセスの変換に戻る）。"""


def enabled() -> bool:
    return os.environ.get("LO4FH6_CHASSIS_WORKER", "1") != "0"


def _command() -> list[str]:
    from lo4fh6_desktop_suite.runtime import self_command
    return self_command("chassis-worker")


class _KillOnCloseJob:
    """Windows のジョブ（閉じたとき、またはこのプロセスが終わったときに、入れたプロセスを終わらせる）。"""

    def __init__(self) -> None:
        self.handle = None
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        class _Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class _Counters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ("ReadOperationCount", "WriteOperationCount",
                                                              "OtherOperationCount", "ReadTransferCount",
                                                              "WriteTransferCount", "OtherTransferCount")]

        class _Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", _Basic), ("IoInfo", _Counters),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            return
        info = _Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            kernel32.CloseHandle(handle)
            return
        self._kernel32 = kernel32
        self.handle = handle

    def assign(self, process: subprocess.Popen) -> bool:
        if self.handle is None:
            return False
        return bool(self._kernel32.AssignProcessToJobObject(self.handle, int(process._handle)))

    def close(self) -> None:
        if self.handle is not None:
            self._kernel32.CloseHandle(self.handle)
            self.handle = None


class _Worker:
    def __init__(self) -> None:
        self.process: subprocess.Popen | None = None
        self.job: _KillOnCloseJob | None = None
        self.ready = threading.Event()
        self.failed = False

    def start(self, content_root: str | None = None) -> None:
        creationflags = 0
        if sys.platform == "win32":
            # 窓を出さず、立ち上がりの間は低い優先度（最初の表示を遅らせない。立ち上がったら係が普通に戻す）
            creationflags = subprocess.CREATE_NO_WINDOW | 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "LO4FH6_CHASSIS_WORKER_CHILD": "1"}
        env.pop("LO4FH6_CHASSIS_WORKER_WARM_ROOT", None)
        if content_root:
            # 係が立ち上がりの中で済ませる、部品の色の解析の初めの準備（chassis_worker._warm_body_trim）のゲームの場所
            env["LO4FH6_CHASSIS_WORKER_WARM_ROOT"] = str(content_root)
        self.process = subprocess.Popen(_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, creationflags=creationflags, env=env,
                                        cwd=str(Path(__file__).resolve().parent), close_fds=True)
        self.job = _KillOnCloseJob()
        if not self.job.assign(self.process):
            self.job.close()
            self.job = None
        try:
            message = self.read(START_TIMEOUT_SECONDS)
        except _WorkerFailed:
            self.stop()
            raise
        if not (isinstance(message, dict) and message.get("ready")):
            self.stop()
            raise _WorkerFailed("係が立ち上がりませんでした")
        self.ready.set()

    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None and self.ready.is_set()

    def write(self, message) -> None:
        data = pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL)
        try:
            self.process.stdin.write(_FRAME.pack(len(data)) + data)
            self.process.stdin.flush()
        except (OSError, ValueError) as exc:
            raise _WorkerFailed(f"係へ送れません: {exc}") from exc

    def read(self, timeout: float):
        """1 件を読む（期限までに来なければ _WorkerFailed）。読みは別の糸で行い、期限で待ちを打ち切る。"""
        box: dict = {}

        def reader() -> None:
            try:
                head = self._read_exact(_FRAME.size)
                box["value"] = pickle.loads(self._read_exact(_FRAME.unpack(head)[0]))
            except BaseException as exc:  # noqa: BLE001  下で失敗として扱う
                box["error"] = exc

        thread = threading.Thread(target=reader, name="lo4fh6-chassis-worker-read", daemon=True)
        thread.start()
        thread.join(timeout)
        if thread.is_alive():
            raise _WorkerFailed(f"係の返事が {timeout:.0f} 秒来ません")
        if "error" in box:
            raise _WorkerFailed(f"係の返事が読めません: {type(box['error']).__name__}: {box['error']}")
        return box["value"]

    def _read_exact(self, size: int) -> bytes:
        chunks, remaining = [], size
        while remaining:
            chunk = self.process.stdout.read(remaining)
            if not chunk:
                raise EOFError("係が終わりました")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def stop(self, *, polite: bool = False) -> None:
        process = self.process
        if process is None:
            return
        if polite and process.poll() is None:
            try:
                self.write({"op": "quit"})
                process.wait(timeout=3)
            except Exception:  # noqa: BLE001  終わらなければ下で終わらせる
                pass
        if process.poll() is None:
            try:
                process.kill()
                process.wait(timeout=5)
            except Exception:  # noqa: BLE001
                pass
        for stream in (process.stdin, process.stdout):
            try:
                if stream is not None:
                    stream.close()
            except Exception:  # noqa: BLE001
                pass
        if self.job is not None:
            self.job.close()
            self.job = None
        self.process = None
        self.ready.clear()


_LOCK = threading.Lock()  # 係の立て直し・終わり
_BUSY = threading.Lock()  # 変換の依頼（1 件ずつ）
_WORKER: _Worker | None = None
_STARTING = False
_CLOSED = False
_STARTED = threading.Event()  # 立ち上げの試みが終わった（立った・立たなかった）。立ち上げを始めると消す


def ensure_started(content_root=None) -> None:
    """係がいなければ、裏の糸で立てる（待たない）。使わない設定・終わった後は何もしない。

    content_root（ゲームの場所）を渡すと、係は立ち上がりの中で部品の色の解析の初めの準備も済ませる（2026-11-28）。
    """
    global _STARTING
    if not enabled() or os.environ.get("LO4FH6_CHASSIS_WORKER_CHILD") == "1":
        return
    with _LOCK:
        if _CLOSED or _STARTING or (_WORKER is not None and _WORKER.alive()):
            return
        _STARTING = True
        _STARTED.clear()
    root = str(content_root) if content_root else None
    threading.Thread(target=_start_worker, args=(root,), name="lo4fh6-chassis-worker-start", daemon=True).start()


def _start_worker(content_root: str | None = None) -> None:
    global _WORKER, _STARTING
    worker = _Worker()
    try:
        worker.start(content_root)
    except Exception:  # noqa: BLE001  立てられなければ、同じプロセスで変換する
        worker.stop()
        worker = None
    with _LOCK:
        _STARTING = False
        if _CLOSED:
            if worker is not None:
                worker.stop(polite=True)
            _STARTED.set()
            return
        _WORKER = worker
        if worker is not None and content_root and worker.process is not None:
            # 立ち上がりの中で準備を済ませた（warm_body_trim で頼み直さない）
            _WARM_SENT.add((worker.process.pid, content_root))
        _STARTED.set()


def _wait_for_starting(timeout: float = START_WAIT_SECONDS) -> None:
    """係が立ち上がる途中なら、立ち上がる（または立たないと分かる）まで、timeout 秒まで待つ（2026-11-28）。"""
    with _LOCK:
        starting = _STARTING and not _CLOSED
    if starting:
        _STARTED.wait(timeout)


def ready() -> bool:
    worker = _WORKER
    return worker is not None and worker.alive()


def convert(spec: dict, timeout: float = CONVERT_TIMEOUT_SECONDS, on_partial=None) -> dict | None:
    """係で convert_chassis_files(spec) を行い、その戻り値を返す。係を使えなければ None（同じプロセスで変換する）。

    係の中で変換が例外を出したときは、同じ例外を出す。返事の前に係が送る途中の知らせ（{"partial": ...}。ホイールの
    位置合わせの前の GLB を残した。2026-11-28）は on_partial へ渡す（受け手の失敗で変換は止めない）。
    """
    global _WORKER
    if _WORKER is None:
        _wait_for_starting()
    worker = _WORKER
    if worker is not None and not worker.alive():
        # 落ちた係を片付け、次の件のために立て直す（この件は同じプロセスで変換する）
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        ensure_started()
        return None
    if worker is None or not _BUSY.acquire(blocking=False):
        return None
    started = time.perf_counter()
    try:
        worker.write({"op": "convert", "spec": spec})
        reply = worker.read(timeout)
        while isinstance(reply, dict) and "partial" in reply:
            if on_partial is not None:
                try:
                    on_partial(reply["partial"])
                except Exception:  # noqa: BLE001  途中の知らせは表示を早めるための物
                    pass
            reply = worker.read(timeout)
    except _WorkerFailed:
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        ensure_started()  # 次の件のために立て直す
        return None
    finally:
        _BUSY.release()
    if not isinstance(reply, dict):
        return None
    if reply.get("ok"):
        result = reply["result"]
        result["worker_seconds"] = round(time.perf_counter() - started, 6)
        # 係が書いた GLB の中身と SHA-256（共有メモリーか返事の中。無い・読めないときは None で、呼び出し側が
        # ファイルから読む。2026-11-23）
        result["glb"] = _take_glb(reply)
        result["glb_sha256"] = reply.get("glb_sha256") if isinstance(reply.get("glb_sha256"), str) else None
        result["glb_identity"] = reply.get("glb_identity")
        return result
    error = reply.get("error")
    if isinstance(error, BaseException):
        raise error
    return None


BODY_TRIM_TIMEOUT_SECONDS = 120.0


class BodyTrimJob:
    """係で行う部品の色の解析（cached_body_trim_colors）の 1 件（start_body_trim。2026-11-28）。

    返事は裏の糸で読み、読み終えたら係を次の依頼に空ける（結果を受け取らずに準備が止まっても、係は空く）。
    """

    def __init__(self, worker: _Worker, timeout: float) -> None:
        self._worker = worker
        self._timeout = timeout
        self._reply = None
        self._failed = False
        self._done = threading.Event()
        self.started = time.perf_counter()
        self.seconds: float | None = None
        self._thread = threading.Thread(target=self._read, name="lo4fh6-chassis-worker-body-trim", daemon=True)
        self._thread.start()

    def _read(self) -> None:
        global _WORKER
        try:
            self._reply = self._worker.read(self._timeout)
        except _WorkerFailed:
            self._failed = True
            with _LOCK:
                if _WORKER is self._worker:
                    _WORKER = None
            self._worker.stop()
            ensure_started()  # 次の件のために立て直す
        finally:
            self.seconds = time.perf_counter() - self.started
            _BUSY.release()
            self._done.set()

    def result(self) -> dict | None:
        """係の結果（colors・cache_hit・location・lines・seconds_in_worker）を待って返す。係が使えなかった・返事が
        読めないときは None（呼び出し側は同じプロセスで求める）。解析の例外は、同じ例外として出す。"""
        self._done.wait()
        reply = self._reply
        if self._failed or not isinstance(reply, dict):
            return None
        if reply.get("ok") and isinstance(reply.get("result"), dict):
            return reply["result"]
        error = reply.get("error")
        if isinstance(error, BaseException):
            raise error
        return None


def start_body_trim(args: dict, timeout: float = BODY_TRIM_TIMEOUT_SECONDS) -> BodyTrimJob | None:
    """係に部品の色の解析を頼み、待たずに 1 件を返す（BodyTrimJob.result で受け取る）。係が使えない・ほかの依頼の
    途中なら None（呼び出し側は今までどおり同じプロセスで求める）。

    args：mesh_path・content_root・vehicle_archive・cache_root・texture_dir（cached_body_trim_colors と同じ）。
    変換の直後（keep_memos を付けた依頼の後）に頼むと、係は変換で展開した ModelBin 等を使い回す。
    """
    global _WORKER
    worker = _WORKER
    if worker is None or not worker.alive() or not _BUSY.acquire(blocking=False):
        return None
    try:
        worker.write({"op": "body_trim", "args": {key: str(value) for key, value in args.items()}})
    except _WorkerFailed:
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        _BUSY.release()
        ensure_started()
        return None
    try:
        return BodyTrimJob(worker, timeout)
    except Exception:  # noqa: BLE001  糸が立てられない（返事は読まれないので係を立て直す）
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        _BUSY.release()
        ensure_started()
        return None


_WARM_SENT: set[tuple[int, str]] = set()  # 準備（warm）を頼んだ (係のプロセスの番号, ゲームの場所)


def warm_body_trim(content_root) -> bool:
    """係が空いていれば、部品の色の解析の初めの 1 回だけの準備（モジュールの読み込み・`_library` の ZIP の目次）を
    頼む（待たない。2026-11-28）。同じ係・同じ場所には 1 回だけ。頼んだら True。

    係が立ち上がる前に始まった最初の件は、このプロセスで変換と解析を行う。その件の解析の時に頼んでおくと、係で行う
    次の件の解析が、初めての準備を待たない。
    """
    global _WORKER
    worker = _WORKER
    if worker is None or not worker.alive() or worker.process is None:
        return False
    key = (worker.process.pid, str(content_root))
    if key in _WARM_SENT or not _BUSY.acquire(blocking=False):
        return False
    try:
        worker.write({"op": "warm", "args": {"content_root": str(content_root)}})
    except _WorkerFailed:
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        _BUSY.release()
        ensure_started()
        return False
    _WARM_SENT.add(key)
    try:
        BodyTrimJob(worker, START_TIMEOUT_SECONDS)  # 返事は裏の糸で読み捨て、読んだら係を空ける
    except Exception:  # noqa: BLE001
        with _LOCK:
            if _WORKER is worker:
                _WORKER = None
        worker.stop()
        _BUSY.release()
        ensure_started()
        return False
    return True


def _take_glb(reply: dict) -> bytes | None:
    """係の返事から、書いた GLB の中身を取る（共有メモリーなら写してすぐ閉じる）。無い・読めなければ None。"""
    shared = reply.get("glb_shared")
    if isinstance(shared, dict):
        try:
            from multiprocessing import shared_memory
            size = int(shared["size"])
            block = shared_memory.SharedMemory(name=str(shared["name"]))
            try:
                return bytes(block.buf[:size])
            finally:
                block.close()
        except Exception:  # noqa: BLE001  共有メモリーが読めなければ、呼び出し側がファイルから読む
            return None
    data = reply.get("glb")
    return data if type(data) is bytes else None


def close() -> None:
    """係を終わらせる（ブリッジが終わるとき。これより後は係を立てない）。"""
    global _WORKER, _CLOSED
    with _LOCK:
        _CLOSED = True
        worker, _WORKER = _WORKER, None
    if worker is not None:
        worker.stop(polite=True)


atexit.register(close)
