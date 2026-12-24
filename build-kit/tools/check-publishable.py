"""キットのフォルダー（と作成の記録）に、公開してはいけない物が入っていないかを調べる（読むだけ）。

使い方：
    python tools/check-publishable.py [<調べるフォルダーかファイル> ...] [--deny-list <一覧のファイル>]

- 場所を省くと、このキットのフォルダー全体を調べる（out・__pycache__・.git・.venv は除く）。
  作成の記録（<出力>\\release\\BUILD-INPUTS.json）も、場所に渡せば同じ型で調べる。
- 型はこの道具に持つ一般の物（下の CHECKS）と、--deny-list のファイルの物（1 行に 1 つの正規表現。大文字と小文字は
  区別しない。# で始まる行と空の行は読まない）。製品ごと・人ごとの語（ほかの製品の名前・人の名前など）は、
  この道具に書かずに --deny-list のファイルに書く（道具そのものも公開するため）。
- ファイルの名前（場所）も同じ型で調べる。
- licenses/ の第三者のライセンスの本文（*.txt）は、元の本文のまま収める物なので、メールアドレスの型だけを当てない。
- 文字として読めないファイルは、決まった拡張子（.ico）だけを許し、ほかは見つけた物として出す。
- 終わりのコード：見つけた物が 0 件なら 0、1 件以上なら 1、引数の誤りなら 2。

型の文字列は、この道具の本文がその型に当たらないように書いている（[a] のような書き方）。
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

KIT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"out", "__pycache__", ".git", ".venv", ".pytest_cache"}
BINARY_OK = {".ico"}
# （名前、型、ライセンスの本文にも当てるか）
CHECKS: list[tuple[str, re.Pattern[str], bool]] = [
    ("PC の絶対パス（ドライブ）", re.compile(r"(?<![\w%])[A-Za-z]:[\\/]"), True),
    ("PC の絶対パス（利用者のフォルダー）", re.compile(r"[\\/](?:U[s]ers|h[o]me)[\\/]+[^\\/\s<>%$]+", re.IGNORECASE), True),
    ("メールアドレス", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}"), False),
    ("非公開のリポジトリの名前（-internal）", re.compile(r"[\w.]-inter[n]al\b", re.IGNORECASE), True),
    ("長い数字の番号（利用者の番号のおそれ）", re.compile(r"(?<![\w.#-])\d{15,20}(?![\w.-])"), True),
    ("秘密の値（GitHub のトークン）", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|githu[b]_pat_[A-Za-z0-9_]{20,})"), True),
    ("秘密の値（AWS のキー）", re.compile(r"\bAK[I]A[0-9A-Z]{16}\b"), True),
    ("秘密の値（秘密鍵）", re.compile(r"-----BEGIN [A-Z ]*PRIVAT[E] KEY-----"), True),
    ("秘密の値（値の書き込み）",
     re.compile(r"(?:api[_-]?key|secre[t]|passwor[d]|toke[n])\s*[:=]\s*['\"][^'\"\s]{8,}['\"]", re.IGNORECASE), True),
    ("AI の名前・AI に向けた文",
     re.compile(r"\b(?:cl[a]ude|chat[g]pt|cod[e]x|anthrop[i]c|open[a]i)\b|AI ?への指[示]", re.IGNORECASE), True),
    ("誰かが決めた体の経緯", re.compile(r"利用者の(?:指[示]|依[頼]|案|報[告]|要[望]|指[摘]|決[定]|承[認]|撮[影])|指摘[で]"), True),
]


def load_deny_list(path: Path) -> list[tuple[str, re.Pattern[str], bool]]:
    checks = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        try:
            checks.append((f"一覧の {number} 行目", re.compile(text, re.IGNORECASE), True))
        except re.error as error:
            raise SystemExit(f"{path} の {number} 行目の正規表現が読めません: {error}")
    return checks


def iter_files(target: Path):
    if target.is_file():
        yield target
        return
    for path in sorted(target.rglob("*")):
        if path.is_file() and not (SKIP_DIRS & set(path.relative_to(target).parts)):
            yield path


def is_third_party_license(path: Path) -> bool:
    return path.parent.name == "licenses" and path.suffix.lower() == ".txt"


def main() -> int:
    parser = argparse.ArgumentParser(description="公開してはいけない物が入っていないかを調べる（読むだけ）")
    parser.add_argument("targets", nargs="*", type=Path, help="調べるフォルダーかファイル（省くとキットのフォルダー）")
    parser.add_argument("--deny-list", type=Path, action="append", default=[],
                        help="製品ごと・人ごとの語の一覧（1 行に 1 つの正規表現）。何度でも渡せる")
    args = parser.parse_args()

    checks = list(CHECKS)
    for path in args.deny_list:
        if not path.is_file():
            print(f"一覧のファイルがありません: {path}", file=sys.stderr)
            return 2
        checks += load_deny_list(path)
    targets = args.targets or [KIT]
    found: list[str] = []
    count = 0
    for target in targets:
        if not target.exists():
            print(f"調べる場所がありません: {target}", file=sys.stderr)
            return 2
        base = target if target.is_dir() else target.parent
        for path in iter_files(target):
            count += 1
            rel = path.relative_to(base).as_posix()
            third_party = is_third_party_license(path)
            for label, pattern, on_license in checks:
                if pattern.search(rel) and (on_license or not third_party):
                    found.append(f"{rel}（ファイルの名前）: {label}")
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                if path.suffix.lower() not in BINARY_OK:
                    found.append(f"{rel}: 文字として読めないファイル（許すのは {', '.join(sorted(BINARY_OK))} だけ）")
                continue
            for number, line in enumerate(text.splitlines(), 1):
                for label, pattern, on_license in checks:
                    if third_party and not on_license:
                        continue
                    match = pattern.search(line)
                    if match:
                        found.append(f"{rel}:{number}: {label}「{match.group(0)[:60]}」")
    for line in found:
        print(line)
    print(f"調べたファイル: {count}、型: {len(checks)}（一覧から {len(checks) - len(CHECKS)}）、見つけた物: {len(found)}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
