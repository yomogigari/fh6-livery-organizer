"""人に見せる日付・日時の形（2026-12-09）。Python の側の表示（設定画面の窓の題名など）はここを使う。

- 日本語（ja）：日付 YYYY/MM/DD、日時 YYYY/MM/DD HH:MM
- 英語（ja 以外）：日付 DD/MM/YYYY、日時 DD/MM/YYYY HH:MM
秒・タイムゾーン（JST など）は、元にある所だけ残す。読めない文字は、そのまま返す。
ページ（JavaScript）の側は tools/livery-inspector/date-format.mjs が同じ決まりで形を作る（試験で同じ結果を確かめる）。
ログ・JSON・ファイル名の日時と、Organizer から届く値は変えない。
"""
from __future__ import annotations

import re
from datetime import date

_TAIL = r"(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:\s*([A-Z]{2,5}))?)?"
_YEAR_FIRST = re.compile(r"(\d{4})[-/](\d{2})[-/](\d{2})" + _TAIL)
_DAY_FIRST = re.compile(r"(\d{2})/(\d{2})/(\d{4})" + _TAIL)


def date_order(language: str | None) -> str:
    """日付の並び。日本語は "ymd"、ほかは "dmy"。"""
    return "ymd" if language == "ja" else "dmy"


def _join(year: int, month: int, day: int, language: str | None) -> str:
    if date_order(language) == "dmy":
        return f"{day:02d}/{month:02d}/{year:04d}"
    return f"{year:04d}/{month:02d}/{day:02d}"


def format_display_date_text(text: object, language: str | None) -> str:
    """日付・日時の文字（2026-11-01、01/11/2026、2026-12-08 23:38 JST など）を言語の形に書き直す。"""
    raw = "" if text is None else str(text)
    stripped = raw.strip()
    match = _YEAR_FIRST.fullmatch(stripped)
    if match:
        year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    else:
        match = _DAY_FIRST.fullmatch(stripped)
        if not match:
            return raw
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        date(year, month, day)
    except ValueError:
        return raw
    result = _join(year, month, day, language)
    if match.group(4) is not None:
        hour, minute, second = match.group(4), match.group(5), match.group(6)
        if int(hour) > 23 or int(minute) > 59 or (second is not None and int(second) > 59):
            return raw
        result += f" {hour}:{minute}" + (f":{second}" if second is not None else "")
        if match.group(7):
            result += f" {match.group(7)}"
    return result
