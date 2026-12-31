"""並びの次のペイント（「前のペイント」「次のペイント」で開く 1 件）を、表示中に別のプロセスで準備しておく（2026-12-31）。

準備は、Viewer と同じ準備の処理（organizer_preview_bridge の --prepare-only --prepare-ahead）を低い優先度の子プロセスで
動かすだけで、結果はいつものキャッシュ（ペイントの準備のフォルダーと車のキャッシュ）に残る。押したときは普通の経路で開き、
前のプロセスで準備した出力を使い回す判定（_prepared_on_disk）が、依頼・原本・ゲームのファイル・コードが今のままかを
確認してから使う。準備の後に設定が変わっていれば判定が外れ、いつもどおり準備し直す。

- 別のプロセスにする理由：同じプロセスでは、表示中のページへの返事と Python の実行の権利（GIL）を取り合い、途中で中止も
  できない。子プロセスなら、いつでも終わらせられる（準備の途中で Viewer を終えたときと同じ状態になり、書きかけは使われない）。
- 子は Windows のジョブ（閉じたら中のプロセスを終わらせる）に入れる。Viewer が終わる・落ちると、子も終わる。
- 見ていないペイントの準備で、よく使う物を追い出さない：子は「最後に使った」印を付けず、キャッシュの整理もしない。新しく
  作ったペイントのフォルダーと車体の形には、開くまで外さない印（MARKER・chassis_store.AHEAD_SUFFIX）を付け、残す数に数えない。
- キャッシュの容量の上限を設定していて、使用量が上限の LIMIT_SHARE を超えていれば準備しない（新しい物が古い物を追い出すため）。
- 環境変数 LO4FH6_PAINT_PREFETCH=0 で使わない。
"""
from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

# 子プロセスの印（この間は、使った印を付けず、キャッシュを整理しない）
CHILD_ENVIRONMENT = "LO4FH6_PREPARE_AHEAD"
# 先に準備して、まだ開いていないペイントのフォルダーの印
MARKER = "prepared-ahead.json"
# 全部そろった知らせから準備を始めるまでの秒（表示の直後の仕上げ・続けて押す操作と重ねない）
START_DELAY_SECONDS = 0.6
# 開くペイントを準備している途中のとき、終わりを待つ最長の秒（待つのは、残りがホイール・タイヤの組み立てだけのとき）
ADOPT_WAIT_SECONDS = 6.0
# 準備の最長の秒（過ぎたら中止する）
RUN_LIMIT_SECONDS = 120.0
LIMIT_SHARE = 0.75

_BELOW_NORMAL = 0x00004000
_NORMAL = 0x00000020


def enabled() -> bool:
    return os.environ.get("LO4FH6_PAINT_PREFETCH", "1") != "0"


def in_child() -> bool:
    """先に準備する子プロセスの中か。"""
    return os.environ.get(CHILD_ENVIRONMENT) == "1"


class _Run:
    def __init__(self, key: tuple[str, str], process: subprocess.Popen, job: Any) -> None:
        self.key, self.process, self.job = key, process, job
        self.started = time.monotonic()

    def running(self) -> bool:
        return self.process.poll() is None

    def seconds(self) -> float:
        return time.monotonic() - self.started

    def raise_priority(self) -> None:
        """待たれているので、普通の優先度に上げる。"""
        if sys.platform == "win32":
            with contextlib.suppress(Exception):
                import ctypes
                from ctypes import wintypes
                ctypes.windll.kernel32.SetPriorityClass(wintypes.HANDLE(int(self.process._handle)), _NORMAL)

    def close(self) -> None:
        """終わっていなければ終わらせる（子が始めたプロセスも一緒に）。"""
        if self.job is not None:
            self.job.close()
            self.job = None
        if self.running():
            with contextlib.suppress(OSError):
                self.process.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.process.wait(5)


def _spawn(command: list[str]) -> tuple[subprocess.Popen, Any]:
    from chassis_worker_client import _KillOnCloseJob
    flags = subprocess.CREATE_NO_WINDOW | _BELOW_NORMAL if sys.platform == "win32" else 0
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", CHILD_ENVIRONMENT: "1"}
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=flags, env=env, cwd=str(Path(__file__).resolve().parent), close_fds=True)
    job = _KillOnCloseJob()
    if not job.assign(process):
        job.close()
        job = None
    return process, job


class PaintPrefetcher:
    """先に準備する 1 件の子プロセス。同時に動くのは 1 つだけ。key は（ペイントのフォルダー, 依頼の印）。"""

    def __init__(self, log: Callable[[str], None] = lambda _text: None,
                 spawn: Callable[[list[str]], tuple[Any, Any]] = _spawn) -> None:
        self._log, self._spawn = log, spawn
        self._lock = threading.Lock()
        self._run: _Run | None = None
        self._done_key: tuple[str, str] | None = None
        self._closed = False

    def _finish(self, run: _Run) -> None:
        """子が終わるのを待って記録する（子ごとの別のスレッド）。"""
        try:
            code = run.process.wait(RUN_LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            code = None
        with self._lock:
            if self._run is not run:
                return  # 中止した
            self._run, self._done_key = None, run.key
        run.close()
        self._log(f"paint prefetch: exit={code} {run.seconds():.2f}s")

    def start(self, key: tuple[str, str], command: list[str]) -> bool:
        """準備を始める。同じ件を準備中・準備済みなら何もしない。別の件を準備中なら、それを中止してから始める。"""
        with self._lock:
            if self._closed or key == self._done_key or (self._run is not None and self._run.key == key):
                return False
        self.cancel("replaced")
        with self._lock:
            if self._closed:
                return False
            try:
                process, job = self._spawn(command)
            except OSError as exc:
                self._log(f"paint prefetch: could not start: {type(exc).__name__}: {exc}")
                return False
            run = self._run = _Run(key, process, job)
            self._done_key = None
        threading.Thread(target=self._finish, args=(run,), name="lo4fh6-paint-prefetch", daemon=True).start()
        return True

    def cancel(self, reason: str) -> bool:
        """準備中なら中止し、子プロセスが終わってから返る。準備が済んだ物はそのまま残す。"""
        with self._lock:
            run, self._run = self._run, None
        if run is None:
            return False
        run.close()
        self._log(f"paint prefetch: cancelled ({reason}) {run.seconds():.2f}s")
        return True

    def take(self, key: tuple[str, str], nearly_done: Callable[[], bool] = lambda: True,
             closed: Callable[[], bool] = lambda: False) -> str:
        """key の件をこれから開く。準備中の同じ件は、もうすぐ終わるなら待つ。まだ途中なら中止する（いつもの段階に分けた表示で
        開く方が早い。途中までに出来たキャッシュは使える）。違う件は中止する。

        返すのは done（準備済み）・waited（待って終わった）・cancelled・none。どれでも、呼んだ側は普通の経路で開く。
        """
        with self._lock:
            run = self._run
            if run is None:
                done, self._done_key = self._done_key == key, None
                return "done" if done else "none"
        if run.key == key and nearly_done():
            run.raise_priority()
            started = time.monotonic()
            while run.running() and not closed() and time.monotonic() - started < ADOPT_WAIT_SECONDS:
                time.sleep(0.02)
            if not run.running():
                with self._lock:
                    if self._run is run:
                        self._run = None
                    self._done_key = None
                run.close()
                self._log(f"paint prefetch: waited {time.monotonic() - started:.2f}s of {run.seconds():.2f}s")
                return "waited"
        return "cancelled" if self.cancel("opening" if run.key == key else "another paint") else "none"

    def close(self) -> None:
        with self._lock:
            self._closed = True
        self.cancel("closing")


# ---- 子プロセスの側 ----


def cache_limit_reached(output_root: Path, settings: dict[str, Any]) -> bool:
    """キャッシュの容量の上限が設定されていて、使用量が上限に近いか。"""
    from tools.livery import vehicle_cache_limit as limit
    limit_bytes = limit.limit_bytes_from_settings(settings)
    if limit_bytes is None:
        return False
    return limit._measure([output_root / limit.VEHICLE_CACHE_DIR])[0] >= limit_bytes * LIMIT_SHARE


def write_marker(output_dir: Path) -> None:
    """新しく作るペイントのフォルダーに、まだ開いていない印を付ける（前からあるフォルダーには付けない）。"""
    if not (output_dir / "vehicle-preview-summary.json").is_file():
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / MARKER).write_text("{}\n", encoding="utf-8")


def clear_marker(output_dir: Path) -> None:
    with contextlib.suppress(OSError):
        (output_dir / MARKER).unlink(missing_ok=True)
