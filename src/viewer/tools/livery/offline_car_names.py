"""GameDB が無いときに、車の年・製造元をゲームの文字列の表から引く（読み取りのみ。2026-12-09）。

GameDB があれば、年（Data_Car の Year）・製造元（MakeID）は GameDB から引く（vinyl_groups.usage.CarNames）。
GameDB が無いときは、ゲームの文字列の表に次の物しか無い：
- Data_Car：車の番号ごとの名前（`IDS_DisplayName_<車>` 例 "Agera"）と短い名前（`IDS_ModelShort_<車>` 例
  "Koenigsegg Agera"・"Ford Mustang '00"）。年・製造元の番号は無い。
- List_CarMake：製造元の番号ごとの名前（`IDS_DisplayName_<製造元>` 例 "Koenigsegg"）。車と製造元を結ぶ物は無い。
- 車を集める・写す課題の文（ChallengeCarCollectionObjective・ChallengeData・ChallengeTakePhotoObjective の英語。
  例 "Own the 2011 Koenigsegg Agera"）。「年 製造元 車名」の形で、ほぼ全部の車がある。

そこで、英語の課題の文から「4 桁の年・製造元の名前・車名」を拾い、車名（英語の IDS_DisplayName）が同じ車に当てる。
同じ車名の車・年が 2 つ以上あるときは、車の ZIP の名前の末尾の 2 桁（例 KOE_Agera_11 の 11）と 1 年以内の物だけを
使い、それでも 1 つに決まらない年は使わない（製造元だけ使う）。課題の文に無い車は、短い名前（IDS_ModelShort）が
製造元の名前で始まれば製造元、末尾の 'YY が車の ZIP の名前の末尾の 2 桁と同じなら年に使う。
FH6 の 705 車種で GameDB の Year・MakeID と比べた（2026-12-09）：両方引けた車 621・片方だけ 61・どちらも無し 23、年の誤り 0、
製造元の誤り 1（短い名前の製造元が GameDB の製造元と違う車）。引けない車は年・製造元を付けない（今までどおりの名前）。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable

# 年・製造元・車名を含む課題の文の表（英語）。車を集める課題は 1 台に 1 つある。
CHALLENGE_TABLES = ("ChallengeCarCollectionObjective", "ChallengeData", "ChallengeTakePhotoObjective")
_FULL_NAME = re.compile(r"\b((?:19|20)\d\d) ([^\n.,!?:;()\"]+)")
_SHORT_YEAR = re.compile(r"\s'(\d\d)$")
_MEMO: dict[tuple, dict[int, dict[str, Any]]] = {}


def code_year(model_code: str, this_year: int = 2026) -> int | None:
    """車の ZIP の名前の末尾の 2 桁を年にする（KOE_Agera_11 → 2011、SUB_VivioRXR_94 → 1994）。無ければ None。

    2 桁が今年の下 2 桁 + 1 以下なら 2000 年代、ほかは 1900 年代。ゲームの年と 1 年ずれる車がある（LAM_Bellissima_17 は
    2016 年）ので、これだけでは年に使わない（課題の文・短い名前の年を確かめるのに使う）。
    """
    tail = str(model_code or "").rsplit("_", 1)[-1]
    if len(tail) != 2 or not tail.isascii() or not tail.isdigit():
        return None
    value = int(tail)
    return 2000 + value if value <= this_year % 100 + 1 else 1900 + value


def _makes(table: dict[str, str]) -> dict[int, str]:
    result = {}
    for key, text in table.items():
        prefix, _, number = key.rpartition("_")
        if prefix == "IDS_DisplayName" and number.isdigit() and text:
            result[int(number)] = text
    return result


def _starts_with_make(text: str, makes: dict[int, str], *, fold: bool = False) -> int | None:
    """文が製造元の名前（長い物から）と空白で始まれば、その製造元の番号。"""
    value = text.casefold() if fold else text
    for number, name in sorted(makes.items(), key=lambda item: -len(item[1])):
        name = name.casefold() if fold else name
        if value.startswith(name + " "):
            return number
    return None


def collect_full_names(texts: Iterable[str], makes: dict[int, str]) -> dict[str, set[tuple[int, int]]]:
    """課題の文から、車名 → {(年, 製造元の番号)} を作る。"""
    result: dict[str, set[tuple[int, int]]] = {}
    for text in texts:
        for match in _FULL_NAME.finditer(str(text)):
            rest = match.group(2).strip()
            make = _starts_with_make(rest, makes)
            if make is None:
                continue
            model = rest[len(makes[make]) + 1:].strip()
            if model:
                result.setdefault(model, set()).add((int(match.group(1)), make))
    return result


def resolve(cars: dict[int, dict[str, str]], makes: dict[int, str],
            full_names: dict[str, set[tuple[int, int]]]) -> dict[int, dict[str, Any]]:
    """車の番号 → {"year": 年 か None, "make": 製造元の番号 か None}（どちらも引けない車は入れない）。

    cars は 車の番号 → {"display": 英語の IDS_DisplayName, "short": 英語の IDS_ModelShort, "code": 車の ZIP の名前}。
    """
    same_name: dict[str, list[int]] = {}
    for car_id, row in cars.items():
        if row.get("display"):
            same_name.setdefault(row["display"], []).append(car_id)
    result: dict[int, dict[str, Any]] = {}
    for car_id, row in cars.items():
        display, short = row.get("display") or "", row.get("short") or ""
        expected = code_year(row.get("code") or "")
        year = make = None
        candidates = full_names.get(display) or set()
        if candidates:
            makes_found = {item[1] for item in candidates}
            if len(makes_found) == 1:
                make = next(iter(makes_found))
            years = {item[0] for item in candidates
                     if expected is None or abs(item[0] - expected) <= 1}
            if len(same_name.get(display, ())) > 1:
                # 同じ車名の車が 2 台以上：ZIP の名前の年と同じ年だけ（WRX STI の 2004 年・2008 年に 2005 年を当てない）
                years = {value for value in years if value == expected}
            if len(years) == 1:
                year = next(iter(years))
        else:
            make = _starts_with_make(short, makes, fold=True)
            found = _SHORT_YEAR.search(short)
            if found and expected is not None and expected % 100 == int(found.group(1)):
                year = expected
        if year is not None or make is not None:
            result[car_id] = {"year": year, "make": make}
    return result


def load(content_root: Path | str, codes: dict[int, str]) -> dict[int, dict[str, Any]]:
    """ゲームの Content から、車の番号 → {"year", "make"}（製造元の番号）。codes は 車の番号 → 車の ZIP の名前。

    英語の文字列の表を使う（日本語の表の課題の文は語の並びが違うため）。表が読めなければ空。同じ表・同じ車の一覧の間は
    使い回す。
    """
    from .game_string_table import GameStringTableError, load_named_strings, load_string_table
    archive = Path(content_root) / "media" / "stripped" / "stringtables" / "EN.zip"
    try:
        stat = archive.stat()
    except OSError:
        return {}
    key = (str(archive), stat.st_size, stat.st_mtime_ns, tuple(sorted(codes.items())))
    if key in _MEMO:
        return _MEMO[key]
    try:
        names = load_named_strings(content_root, "en", "Data_Car")
        makes = _makes(load_named_strings(content_root, "en", "List_CarMake"))
    except (OSError, ValueError, KeyError, GameStringTableError):
        return {}
    texts: list[str] = []
    for table in CHALLENGE_TABLES:
        try:
            texts += load_string_table(content_root, "en", table).values()
        except (OSError, ValueError, KeyError, GameStringTableError):
            continue
    cars = {int(car_id): {"display": names.get(f"IDS_DisplayName_{car_id}", ""),
                          "short": names.get(f"IDS_ModelShort_{car_id}", ""), "code": str(code or "")}
            for car_id, code in codes.items()}
    result = resolve(cars, makes, collect_full_names(texts, makes))
    if len(_MEMO) > 4:
        _MEMO.clear()
    _MEMO[key] = result
    return result


def make_names(content_root: Path | str, language: str) -> dict[int, str]:
    """製造元の番号 → 名前（言語の文字列の表 List_CarMake）。読めなければ空。"""
    from .game_string_table import GameStringTableError, load_named_strings
    try:
        return _makes(load_named_strings(content_root, language, "List_CarMake"))
    except (OSError, ValueError, KeyError, GameStringTableError):
        return {}
