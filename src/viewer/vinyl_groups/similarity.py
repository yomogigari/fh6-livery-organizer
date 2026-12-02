"""バイナルグループどうしの「中身が近い」組（重複・手直し版の候補）を見つける。

考え方は Organizer のペイントの「中身が近い」と同じ（作りはこちらの部品で独自に書いた）：
- 図形 1 つを、記録の値を丸めた鍵（形の番号・位置・大きさ・色）にする。
  位置は 4 単位、大きさは 1/8、色は 16 段（各 4 ビット）に丸める。回転・傾きは鍵に入れない（Organizer と同じ）。
- 1 件の鍵の多重集合どうしの Jaccard（共通の数 / 合わせた数。同じ鍵が何個あるかも数える）を一致の割合にする。
- 一致の割合が `SIMILARITY_THRESHOLD`（70%）以上の組を候補にする。

値は図形の記録そのもの（親のグループに対する位置・大きさ）を使う。グループを動かしただけの手直しでは、中の図形の
記録は変わらないので、近いと出る。全体を作り直した（位置を全部ずらした）物は近いと出ない。
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .group_file import DecodedGroup, VinylGroupError, decode_group_file

SIMILARITY_THRESHOLD = 0.70
POSITION_STEP = 4.0
SCALE_STEPS = 8.0
COLOR_SHIFT = 4


def shape_key(shape: dict[str, Any]) -> tuple:
    """図形 1 つの丸めた鍵（形の番号・位置・大きさ・色）。"""
    x, y, scale_x, scale_y = shape["local"][:4]
    word = (0x8000 | int(shape["raster_id"] or 0)) if shape["is_raster_logo"] else int(shape["type_word"])
    red, green, blue, alpha = (int(value) >> COLOR_SHIFT for value in shape["color"])
    return (word, round(x / POSITION_STEP), round(y / POSITION_STEP),
            round(scale_x * SCALE_STEPS), round(scale_y * SCALE_STEPS), red, green, blue, alpha)


def content_keys(decoded: DecodedGroup) -> Counter:
    """1 件の鍵の多重集合。"""
    return Counter(shape_key(shape) for shape in decoded.shapes)


def multiset_jaccard(left: Counter, right: Counter) -> float:
    """多重集合の Jaccard（共通 / 合わせた数）。どちらも空なら 0。"""
    if not left or not right:
        return 0.0
    small, large = (left, right) if len(left) <= len(right) else (right, left)
    common = sum(min(count, large.get(key, 0)) for key, count in small.items())
    union = sum(left.values()) + sum(right.values()) - common
    return common / union if union else 0.0


def similar_pairs(keys: dict[str, Counter], threshold: float = SIMILARITY_THRESHOLD) -> dict[str, list[dict[str, Any]]]:
    """各件の、一致の割合がしきい値以上の相手（割合の高い順）。

    Jaccard は「小さい方の数 / 大きい方の数」を超えないので、図形の数が大きく違う組は比べずに飛ばす。
    """
    names = sorted(keys, key=lambda name: sum(keys[name].values()))
    sizes = {name: sum(keys[name].values()) for name in names}
    result: dict[str, list[dict[str, Any]]] = {name: [] for name in names}
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            if sizes[right] and sizes[left] / sizes[right] < threshold:
                break
            ratio = multiset_jaccard(keys[left], keys[right])
            if ratio >= threshold:
                result[left].append({"id": right, "ratio": round(ratio, 4)})
                result[right].append({"id": left, "ratio": round(ratio, 4)})
    for items in result.values():
        items.sort(key=lambda item: (-item["ratio"], item["id"]))
    return result


def group_keys(folders: Iterable[Path]) -> dict[str, Counter]:
    """フォルダーごとの鍵の多重集合（読めない件は入れない）。"""
    found: dict[str, Counter] = {}
    for folder in folders:
        try:
            found[folder.name] = content_keys(decode_group_file(folder))
        except VinylGroupError:
            continue
    return found
