"""診断の JSON など、表示に要らないファイルの書き出しを、裏の糸で順に行う（2026-11-23）。

準備の本体は、ペイントの材質の記録・仕上げの候補・図柄の層・ホイールの振り分けの診断を、その場で JSON にして
書いていた（1 台 約 0.1 秒。表示はこれらを読まない）。ここに預けると、1 本の裏の糸が預けた順に、文を作って
一時の名前に書き、置き換える（途中で止まっても半端なファイルは残らない）。

- 文を作る関数（make_text）も裏の糸で呼ぶ（json.dumps も表示の後に回る）。失敗は捨てる（診断が無いだけ）。
- flush() で、預けた物が全部書き終わるまで待つ（準備だけのとき・プロセスの終わり（atexit）・診断を読む所の前）。
- 同じ場所へ 2 回預けたときは、預けた順に書く（後の方が残る）。
"""
from __future__ import annotations

import atexit
import os
import threading
from collections import deque
from pathlib import Path
from typing import Callable

_LOCK = threading.Lock()
_QUEUE: deque = deque()
_IDLE = threading.Event()
_IDLE.set()
_THREAD: threading.Thread | None = None


def queue_text(path: Path | str, make_text: Callable[[], str], *, encoding: str = "utf-8") -> None:
    """path へ書く文（make_text() の戻り値）を預ける。裏の糸が順に書く。"""
    global _THREAD
    with _LOCK:
        _QUEUE.append((Path(path), make_text, encoding))
        _IDLE.clear()
        if _THREAD is None:
            _THREAD = threading.Thread(target=_run, name="lo4fh6-deferred-writes", daemon=True)
            _THREAD.start()


def _write(path: Path, text: str, encoding: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.partial")
    try:
        partial.write_text(text, encoding=encoding)
        os.replace(partial, path)
    finally:
        try:
            partial.unlink()
        except OSError:
            pass


def _run() -> None:
    global _THREAD
    while True:
        with _LOCK:
            if not _QUEUE:
                _THREAD = None  # 次に預けた物は新しい糸が書く（この糸はもう取り出さない）
                _IDLE.set()
                return
            path, make_text, encoding = _QUEUE.popleft()
        try:
            _write(path, make_text(), encoding)
        except Exception:  # noqa: BLE001  診断の書き出しの失敗で、表示を止めない
            pass


def flush(timeout: float | None = None) -> bool:
    """預けた物が全部書き終わるまで待つ。timeout 秒で待ちを切る（終わっていれば True）。"""
    return _IDLE.wait(timeout)


def pending() -> int:
    with _LOCK:
        return len(_QUEUE)


atexit.register(flush, 30.0)
