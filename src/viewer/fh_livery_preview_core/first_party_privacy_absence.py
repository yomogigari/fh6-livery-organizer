"""FH6 の保護されたグループが *無い* ことだけを調べる、独立した検出（不確かなら閉じる）。

これは、保護されたグループの包みの文法を実装した物ではない。本当に
保護されたグループがあるか、文法が不確かなら None を返す。そのとき呼び出し元は、
前から動いている r485 の調べを使う。推測で privacy=false を返すことはない。
"""
from __future__ import annotations
import struct
from .native_structure import decode_livery_structure, ParsedLivery
from .source_structure import read_section_envelope


# (lead & ~0x50) == 0x21 となる 1 バイト（0x50 のビットを除いて 0x21 と同じ）。
_PROTECTED_LEADS = tuple(bytes([value]) for value in range(256) if (value & ~0x50) == 0x21)


def _lead_outside_intervals(body: bytes, intervals: list[tuple[int, int]]) -> bool:
    """検証済みの区間（並べ済み・重なりなし）の外に、保護ラッパーの先頭のバイトがあるか。

    以前は本体を 1 バイトずつ Python で回していた（4212 で約 38 万回・1 件 約 0.1 秒）。区間の外（すき間）ごとに
    C の bytes.find で探す（同じ判定。2026-11-20）。長さ 0 の区間は何も覆わない。
    """
    position = 0
    for start, end in intervals:
        if start > position and any(body.find(lead, position, start) >= 0 for lead in _PROTECTED_LEADS):
            return True
        position = max(position, end)
    return position < len(body) and any(body.find(lead, position) >= 0 for lead in _PROTECTED_LEADS)


def inspect_absent_protected_groups(payload: bytes, *, parsed: ParsedLivery | None = None) -> dict | None:
    """葉の記録の外に、グループの包みの頭の印が残っていないことを示す。

    これで示せるのは *無い* ことだけ。元データの持ち主は、元データの頭の
    u32 の項目。外の読み取り器・ライセンスで縛られたコード・車ごとの決まりは使わない。
    先に、構造の読み取りで 11 の部位をすべて読み終えていること。
    """
    if type(payload) is not bytes or len(payload) < 20 or payload[:4] != b'vlrc':
        return None
    try:
        tree = parsed if parsed is not None else decode_livery_structure(payload)
        env = read_section_envelope(payload)
        if tree.drawing_body_bytes != len(env.body) or tree.drawing_bytes_consumed < 0:
            return None
        shapes = [shape for section in tree.sections for shape in section.shapes]
        if len(shapes) != sum(env.section_counts):
            return None
        intervals = [(shape.source_offset, shape.source_offset + shape.byte_length) for shape in shapes]
        # グループの頭は、メタデータと子のビットマップも含めて、すべて
        # 独立した構造の文法で読み終えている。*新しい* 節の境目にある
        # 保護された包みの先頭は、これらの確かめた頭の中にはありえない。
        # 読んでいない本体のバイトは、引き続き疑う。
        intervals += [(g.start, g.start + g.byte_length)
                      for section in tree.sections for g in section.groups]
        intervals.sort()
        if any(a < 0 or b > len(env.body) or (i and a < intervals[i-1][1]) for i,(a,b) in enumerate(intervals)):
            return None
        # FH6 の保護された包みの種類は、先頭のバイトの 0x50 以外の
        # ビットが 0x21 になる。*確かめた完全な描ける物の中* のそのようなバイトは、
        # 数値や絵のデータで、グループの境目ではない。それ以外の場所にあるときは、
        # 無いと決めつけず、古い確かめを使う。
        if _lead_outside_intervals(env.body, intervals):
            return None
        return {
            'source_owned': struct.unpack_from('<I', payload, 8)[0] != 1,
            'foreign_group_count': 0,
            'contains_foreign_groups': False,
            'protected_group_offsets': [],
        }
    except (ValueError, TypeError, IndexError, RecursionError, OverflowError, struct.error):
        return None
