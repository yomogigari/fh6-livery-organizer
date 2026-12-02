"""バイナルグループの `header` を読む（題名・説明・作成者・日付・図形の数）。

形（手持ちの 51 件で、全部がこの並びで最後のバイトまで読めることを確かめた。2026-12-01。ペイントの header と
同じ並びで、後ろの 57 バイトだけがバイナルグループの物）：

    u32 版(=7)
    u32 題名の長さ（UTF-16 の単位）  題名
    u32 説明の長さ                  説明
    u16 年  u8 月  u8 予備
    16 バイト：u16 予備  u16 日  u16 時  u16 分  u16 秒  u16 ミリ秒  u32 種類
    8 バイト：作成者の印（中身は読まない・外へ出さない）
    u32 作成者の名前の長さ  作成者の名前
    12 バイト  16 バイト（識別）  u8  u8(=02)  7 バイト  u32 図形の数  16 バイト（識別）

並びが合わないときは、題名などを空にして `parsed=False` を返す（推測で埋めない）。
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any

HEADER_FILE_NAME = "header"
MAX_TEXT_UNITS = 4096
_TAIL_BYTES = 12 + 16 + 1 + 1 + 7 + 4 + 16


def _empty(reason: str) -> dict[str, Any]:
    return {"parsed": False, "reason": reason, "title": "", "description": "", "creator": "",
            "date": "", "time": "", "shape_count": None, "format_version": None}


def parse_header_bytes(data: bytes) -> dict[str, Any]:
    try:
        offset = 0
        version = struct.unpack_from("<I", data, offset)[0]
        offset += 4
        texts = []
        for _ in range(2):
            units = struct.unpack_from("<I", data, offset)[0]
            offset += 4
            if units > MAX_TEXT_UNITS or offset + units * 2 > len(data):
                return _empty("text-out-of-range")
            texts.append(data[offset:offset + units * 2].decode("utf-16le"))
            offset += units * 2
        year, month, _reserved = struct.unpack_from("<HBB", data, offset)
        _pad, day, hour, minute, second, _millisecond = struct.unpack_from("<6H", data, offset + 4)
        offset += 4 + 16 + 8
        units = struct.unpack_from("<I", data, offset)[0]
        offset += 4
        if units > MAX_TEXT_UNITS or offset + units * 2 > len(data):
            return _empty("creator-out-of-range")
        creator = data[offset:offset + units * 2].decode("utf-16le")
        offset += units * 2
    except (struct.error, UnicodeDecodeError):
        return _empty("unexpected-layout")
    shape_count = None
    tail = data[offset:]
    if len(tail) == _TAIL_BYTES and tail[29] == 0x02:
        shape_count = struct.unpack_from("<I", tail, 12 + 16 + 9)[0]
    date = ""
    time = ""
    if 1990 <= year <= 2200 and 1 <= month <= 12 and 1 <= day <= 31:
        date = f"{year:04d}-{month:02d}-{day:02d}"
        if hour < 24 and minute < 60 and second < 60:
            time = f"{hour:02d}:{minute:02d}:{second:02d}"
    return {"parsed": True, "reason": "", "title": texts[0], "description": texts[1], "creator": creator,
            "date": date, "time": time, "shape_count": shape_count, "format_version": version}


def parse_header_file(path: Path | str) -> dict[str, Any]:
    source = Path(path)
    if source.is_dir():
        source = source / HEADER_FILE_NAME
    try:
        data = source.read_bytes()
    except OSError:
        return _empty("missing")
    return parse_header_bytes(data)
