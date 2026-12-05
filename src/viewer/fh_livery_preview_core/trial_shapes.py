"""仮のペイント（バイナルグループを車に貼って見る）の、足す図形の記録の読み書き（2026-12-04）。

展開した C_livery の本文の末尾に、縮めた JSON・その長さ・印を付ける。FH6 の本物のペイントにはこの印が無い。
"""
from __future__ import annotations

import json
import struct
import zlib
from typing import Any

MARKER = b"LO4T"
MAX_TRIAL_BYTES = 64 * 1024 * 1024


def append_trial(payload: bytes, trial: dict[str, Any]) -> bytes:
    data = zlib.compress(json.dumps(trial, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 1)
    return payload + data + struct.pack("<I", len(data)) + MARKER


def read_trial(payload: bytes) -> dict[str, Any] | None:
    if payload[-4:] != MARKER:
        return None
    length = struct.unpack_from("<I", payload, len(payload) - 8)[0]
    if length > len(payload) - 8:
        return None
    reader = zlib.decompressobj()
    text = reader.decompress(payload[len(payload) - 8 - length:len(payload) - 8], MAX_TRIAL_BYTES)
    return json.loads(text) if reader.eof else None


def apply_trial(design: dict[str, Any], payload: bytes) -> dict[str, Any]:
    """解読した面ごとの図形に、仮のペイントの図形を足す（記録が無ければ何もしない）。"""
    trial = read_trial(payload)
    if trial is None:
        return design
    raster_ids: set[int] = set()
    rasters = total = 0
    for surface in design["surfaces"]:
        if trial.get("blank"):
            surface["shapes"] = []
        for shape in trial["sections"].get(surface["source_section"], []):
            surface["shapes"].append({**shape, "record_mask_authoritative": False, "source_offset": 0, "source_marker": "02"})
        surface["shape_count"] = len(surface["shapes"])
        total += surface["shape_count"]
        for shape in surface["shapes"]:
            if shape["is_raster_logo"]:
                rasters += 1
                if shape["raster_id"]:
                    raster_ids.add(shape["raster_id"])
    design.update(shape_count=total, raster_logo_count=rasters, raster_ids=sorted(raster_ids))
    return design
