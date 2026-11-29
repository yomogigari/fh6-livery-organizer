"""大きなバイト列を、数 MB ずつに分けてファイルへ書く。

Windows では、1 回の write で数十 MB を書くと、数 MB ずつ書くより 10 倍ほど遅いことがある
（30 MB の GLB で約 0.2〜0.3 秒 → 約 0.02 秒。2026-11-28 の測り）。書かれる中身は Path.write_bytes と同じ。
"""
from __future__ import annotations

from pathlib import Path

# 1 回分の大きさ（independent_chassis/standard_converter.py の WRITE_CHUNK_BYTES と同じ）
CHUNK_BYTES = 4 * 1024 * 1024


def write_bytes_chunked(path: Path | str, data: bytes | bytearray | memoryview) -> int:
    """Path.write_bytes と同じく、ファイルを作り直して data を書く。書いたバイト数を返す。"""
    view = memoryview(data)
    with open(path, "wb") as stream:
        for start in range(0, len(view), CHUNK_BYTES):
            stream.write(view[start:start + CHUNK_BYTES])
    return len(view)
