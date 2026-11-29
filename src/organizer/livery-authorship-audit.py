"""Read-only FH6 C_livery authorship-audit heuristics used by Organizer.

This module evaluates structural signals that may indicate that a paint includes
algorithmically generated artwork.  It is an audit aid, not proof of authorship.
It deliberately never returns a positive "manual" classification.
"""
from __future__ import annotations

import array
import collections
import itertools
import math
import operator
import re
import struct
import sys
from typing import Iterable, Sequence

CALIBRATION_ID = "lo4fh6-2026-09-provisional-v1"
ALGORITHM_VERSION = "lo4fh6-authorship-audit-v1"
AUDIT_RULES = (
    ("dominant_shape_ratio_ge_0_90", "dominant_shape_ratio", ">=", 0.90, "単一形状の占有率が90%以上"),
    ("shape_entropy_bits_le_1_0", "shape_entropy_bits", "<=", 1.0, "形状の多様性が1.0以下"),
    ("color_entropy_bits_ge_11_0", "color_entropy_bits", ">=", 11.0, "色の多様性が11.0以上"),
    ("dominant_color_ratio_le_0_05", "dominant_color_ratio", "<=", 0.05, "最多色の占有率が5%以下"),
    ("mantissa_low8_zero_ratio_ge_0_28", "mantissa_low8_zero_ratio", ">=", 0.28, "変形値の量子化傾向が28%以上"),
)
# 内部bandは精度検証と将来の表示再検討用に保持します。
# 利用者向け結果は分類語ではなくスコアだけを表示します。


class AuditError(RuntimeError):
    pass


def _reasonable_float(value: float) -> bool:
    return math.isfinite(value) and abs(value) <= 10_000_000.0


def _parse_shape_at(blob: bytes, offset: int, end: int):
    if offset + 32 <= end and blob[offset:offset + 2] in (b"\x00\x02", b"\x01\x02"):
        prefix_len = 2
    elif offset + 31 <= end and blob[offset:offset + 1] == b"\x02":
        if offset > 0 and blob[offset - 1] in (0x00, 0x01):
            return None
        prefix_len = 1
    else:
        return None

    payload_off = offset + prefix_len
    if payload_off + 30 > end:
        return None
    shape_id = struct.unpack_from("<H", blob, payload_off)[0]
    values = struct.unpack_from("<6f", blob, payload_off + 2)
    if not all(_reasonable_float(v) for v in values):
        return None
    for scale in (values[3], values[4]):
        if scale != 0.0 and abs(scale) < 1e-12:
            return None
    color = struct.unpack_from("<4B", blob, payload_off + 26)
    return int(shape_id), tuple(float(v) for v in values), tuple(int(v) for v in color), (32 if prefix_len == 2 else 31)


# 1件の図形の記録の本体（接頭の後の30バイト）：shape_id(u16)・6つのfloat・RGBA。
_SHAPE_BODY = struct.Struct("<H6f4B")
# 2バイトの接頭（00/01 + 0x02）の記録32バイトを、接頭を飛ばして読む形です。
_RUN_RECORD = struct.Struct("<2xH6f4B")
_FLOAT_LIMIT = 10_000_000.0
# 2バイトの接頭の記録が隙間なく続き、値を1つずつ確かめなくても読めると分かる所を、正規表現でまとめて探します。
# float32 は上位のバイト（リトルエンディアンの4バイト目）の下7ビットが指数の上7ビットです。
#   _SAFE：下7ビットが75未満（0x00〜0x4A・0x80〜0xCA）。指数が149以下で |値| < 2**23 < 1000万なので、
#          有限で範囲の内です。
#   _SAFE_SCALE：さらに下7ビットが44以上（0x2C〜0x4A・0xAC〜0xCA）。指数が88以上で |値| >= 2**-39 > 1e-12 なので、
#          拡大率が小さすぎることもありません。
# どちらにも当たらない記録（0 の拡大率・大きい値など）は、ここでは読まずに1件ずつの判定に任せます。
_SAFE = rb"[\x00-\x4a\x80-\xca]"
_SAFE_SCALE = rb"[\x2c-\x4a\xac-\xca]"
_SAFE_RUN_OF_RECORDS = re.compile(
    rb"(?:[\x00\x01]\x02.." + (rb"..." + _SAFE) * 3 + (rb"..." + _SAFE_SCALE) * 2 + rb"..." + _SAFE + rb"....)*",
    re.DOTALL,
)


def _valid_values(v0: float, v1: float, v2: float, v3: float, v4: float, v5: float) -> bool:
    """_parse_shape_at と同じ判定です（6値が有限で |値| <= 1000万、拡大率の2値が0か1e-12以上）。"""
    limit = _FLOAT_LIMIT
    if not (
        -limit <= v0 <= limit and -limit <= v1 <= limit and -limit <= v2 <= limit
        and -limit <= v3 <= limit and -limit <= v4 <= limit and -limit <= v5 <= limit
    ):
        return False
    return not ((v3 != 0.0 and abs(v3) < 1e-12) or (v4 != 0.0 and abs(v4) < 1e-12))


def _scan_records(decompressed: bytes, artwork_start: int, artwork_end: int):
    """_parse_shape_at を1バイトずつずらして当てるのと同じ結果を、候補の位置だけを当てて返します。

    記録の始まりは、接頭の 0x02（1バイト）か 00/01 + 0x02（2バイト）なので、
    0x02 が無い位置では必ず読めません。次の 0x02 を bytes.find で探し、その位置と1つ前だけを調べます。
    2バイトの接頭の記録が続く所は、正規表現でまとめて見つけ、struct.iter_unpack でまとめて読みます。
    読めた・読めないの判定は _parse_shape_at と同じです（_reasonable_float と同じ範囲の比べ）。
    """
    records = []
    append = records.append
    blob = decompressed
    offset = max(0, artwork_start)
    end = min(len(blob), artwork_end)
    find = blob.find
    unpack_from = _SHAPE_BODY.unpack_from
    match_safe_run = _SAFE_RUN_OF_RECORDS.match
    iter_unpack = _RUN_RECORD.iter_unpack
    while offset < end:
        q = find(b"\x02", offset, end)
        if q < 0:
            break
        if q > offset and blob[q - 1] <= 1:
            # 00/01 + 0x02 の2バイトの接頭の候補です。
            offset = q - 1
            if offset + 32 > end:
                # 2バイトの接頭に足りず、0x02 の位置は前が 00/01 なので1バイトの接頭にもなりません。
                offset = q + 1
                continue
            run_end = match_safe_run(blob, offset, end).end()
            if run_end > offset:
                # 1件ずつ読んでも、どれも読めて32バイトずつ進む所です。まとめて読みます。
                records += [
                    (item[0], item[1:7], item[7:]) for item in iter_unpack(blob[offset:run_end])
                ]
                offset = run_end
                continue
            shape_id, v0, v1, v2, v3, v4, v5, c0, c1, c2, c3 = unpack_from(blob, q + 1)
            if not _valid_values(v0, v1, v2, v3, v4, v5):
                offset += 1
                continue
            append((shape_id, (v0, v1, v2, v3, v4, v5), (c0, c1, c2, c3)))
            offset += 32
            continue
        # 0x02 の1バイトの接頭の候補です（前が 00/01 なら _parse_shape_at と同じく読みません）。
        offset = q
        if offset + 31 > end or (offset > 0 and blob[offset - 1] <= 1):
            offset += 1
            continue
        shape_id, v0, v1, v2, v3, v4, v5, c0, c1, c2, c3 = unpack_from(blob, q + 1)
        if not _valid_values(v0, v1, v2, v3, v4, v5):
            offset += 1
            continue
        append((shape_id, (v0, v1, v2, v3, v4, v5), (c0, c1, c2, c3)))
        offset += 31
    return records


def _scan_records_bytewise(decompressed: bytes, artwork_start: int, artwork_end: int):
    """1バイトずつずらして _parse_shape_at を当てる元の読み取りです（試験で結果の一致を確かめるために残します）。"""
    records = []
    offset = max(0, artwork_start)
    end = min(len(decompressed), artwork_end)
    while offset < end:
        parsed = _parse_shape_at(decompressed, offset, end)
        if parsed is None:
            offset += 1
            continue
        records.append(parsed[:3])
        offset += parsed[3]
    return records


def scan_artwork_records(decompressed: bytes, artwork_start: int, artwork_end: int):
    """アートワーク範囲の直接shapeレコードを (shape_id, 6値, RGBA) の並びで返します。

    類似候補（ペイントの中身の近さ）も同じ読み取り結果を使うため、公開の入口にしています。
    """
    return _scan_records(decompressed, artwork_start, artwork_end)


def _entropy(values: Sequence[object]) -> float:
    if not values:
        return 0.0
    counter = collections.Counter(values)
    total = len(values)
    return -sum((count / total) * math.log2(count / total) for count in counter.values())


def _entropy_of_counts(counter: collections.Counter, total: int) -> float:
    """数え終えた Counter から、_entropy と同じ順・同じ式で多様性を求めます。"""
    return -sum((count / total) * math.log2(count / total) for count in counter.values())


def _dominant_ratio(values: Sequence[object]) -> float:
    if not values:
        return 0.0
    return max(collections.Counter(values).values()) / len(values)


_FLOAT32_MAX = 3.4028234663852886e38


def _mantissa_low8_zero_ratio_slow(values: Iterable[float]) -> float:
    hits = 0
    total = 0
    for value in values:
        if not math.isfinite(value) or value == 0.0:
            continue
        bits = struct.unpack("<I", struct.pack("<f", float(value)))[0]
        mantissa = bits & 0x7FFFFF
        total += 1
        if mantissa & 0xFF == 0:
            hits += 1
    return hits / total if total else 0.0


def _mantissa_low8_zero_ratio(values: Iterable[float]) -> float:
    """0でない有限の値のうち、float32 の仮数の下位8ビットが0の割合です。

    値を float32 の並び（array）にまとめ、リトルエンディアンの各4バイトの先頭（仮数の下位8ビット）が
    0 の数を bytes.count で数えます。±0.0 も先頭は0なので、その数を引きます。
    無限・NaN・float32 の範囲の外を含むときは、1つずつ数える元のやり方に任せます。
    """
    values = values if isinstance(values, list) else list(values)
    if not values:
        return 0.0
    total_sum = sum(values)
    if not (math.isfinite(total_sum) and -_FLOAT32_MAX <= min(values) and max(values) <= _FLOAT32_MAX):
        return _mantissa_low8_zero_ratio_slow(values)
    packed = array.array("f", values)
    if sys.byteorder != "little":
        packed.byteswap()
    zeros = values.count(0.0)
    total = len(values) - zeros
    if not total:
        return 0.0
    hits = packed.tobytes()[0::4].count(0) - zeros
    return hits / total


def _extract_features(records) -> dict[str, float | int]:
    if not records:
        return {
            "record_count": 0,
            "dominant_shape_ratio": 0.0,
            "shape_entropy_bits": 0.0,
            "color_entropy_bits": 0.0,
            "dominant_color_ratio": 0.0,
            "mantissa_low8_zero_ratio": 0.0,
        }
    total = len(records)
    # 形と色は、それぞれ1回だけ数えて、多様性と最多の割合の両方に使います（_entropy・_dominant_ratio と同じ値）。
    shape_counts = collections.Counter(map(operator.itemgetter(0), records))
    color_counts = collections.Counter(map(operator.itemgetter(2), records))
    transforms = list(itertools.chain.from_iterable(map(operator.itemgetter(1), records)))
    return {
        "record_count": total,
        "dominant_shape_ratio": round(max(shape_counts.values()) / total, 6),
        "shape_entropy_bits": round(_entropy_of_counts(shape_counts, total), 6),
        "color_entropy_bits": round(_entropy_of_counts(color_counts, total), 6),
        "dominant_color_ratio": round(max(color_counts.values()) / total, 6),
        "mantissa_low8_zero_ratio": round(_mantissa_low8_zero_ratio(transforms), 6),
    }


def _scan_quality(declared: int | None, recovered: int) -> tuple[str, float | None]:
    if declared is None or declared <= 0:
        return "unvalidated", None
    ratio = recovered / declared
    if ratio > 1.10:
        return "low", ratio
    if ratio >= 0.90:
        return "high", ratio
    if ratio >= 0.50:
        return "medium", ratio
    return "low", ratio


def _rule_details(features: dict[str, float | int]) -> tuple[list[str], list[str], list[dict[str, object]]]:
    matched: list[str] = []
    missed: list[str] = []
    details: list[dict[str, object]] = []
    for rule_id, feature_name, operator, threshold, label in AUDIT_RULES:
        raw = features.get(feature_name)
        number = float(raw) if isinstance(raw, (int, float)) and math.isfinite(float(raw)) else None
        ok = bool(number is not None and ((number >= threshold) if operator == ">=" else (number <= threshold)))
        (matched if ok else missed).append(rule_id)
        details.append({
            "id": rule_id,
            "label": label,
            "feature": feature_name,
            "operator": operator,
            "threshold": threshold,
            "value": number,
            "matched": ok,
        })
    return matched, missed, details


def empty_assessment(note: str = "監査に必要な解析情報がありません") -> dict[str, object]:
    return {
        "calibration": CALIBRATION_ID,
        "algorithm_version": ALGORITHM_VERSION,
        "eligible": False,
        "score": None,
        "max_score": len(AUDIT_RULES),
        "band": "not-assessable",
        "display": "—",
        "scan_quality": "unvalidated",
        "scan_ratio_vs_declared": None,
        "recovered_direct_records": 0,
        "matched_rules": [],
        "missed_rules": [item[0] for item in AUDIT_RULES],
        "rule_details": [],
        "features": _extract_features([]),
        "note": note,
    }


def assess_decompressed_c_livery(
    decompressed: bytes,
    *,
    gyvl_offset: int | None,
    counters_offset: int | None,
    section_counts: Sequence[int] | None,
    records=None,
) -> dict[str, object]:
    """Assess already-decompressed C_livery bytes without additional file I/O.

    ``records`` に同じ範囲を読んだ結果を渡すと、読み取りを繰り返しません。
    """
    if gyvl_offset is None or counters_offset is None or section_counts is None:
        return empty_assessment("C_liveryのアートワーク範囲またはセクション数を検証できませんでした")
    if records is None:
        artwork_start = gyvl_offset + 0x15
        if artwork_start > counters_offset:
            artwork_start = gyvl_offset + 4
        records = _scan_records(decompressed, artwork_start, counters_offset)
    features = _extract_features(records)
    declared = int(sum(section_counts))
    quality, ratio = _scan_quality(declared, len(records))
    matched, missed, details = _rule_details(features)
    eligible = quality in {"high", "medium"} and int(features.get("record_count") or 0) > 0
    if not eligible:
        band = "not-assessable"
        score = None
        note = "暫定監査スコアに必要な解析品質または復元レコード数が不足しています"
    else:
        score = len(matched)
        band = "automation-likely" if score >= 3 else ("review" if score == 2 else "inconclusive")
        note = "暫定的な構造監査シグナルです。制作方法を事実認定するものではありません"
    return {
        "calibration": CALIBRATION_ID,
        "algorithm_version": ALGORITHM_VERSION,
        "eligible": eligible,
        "score": score,
        "max_score": len(AUDIT_RULES),
        "band": band,
        "display": f"{score}/{len(AUDIT_RULES)}" if score is not None else "—",
        "scan_quality": quality,
        "scan_ratio_vs_declared": round(ratio, 6) if ratio is not None else None,
        "recovered_direct_records": len(records),
        "matched_rules": matched,
        "missed_rules": missed,
        "rule_details": details,
        "features": features,
        "note": note,
    }
