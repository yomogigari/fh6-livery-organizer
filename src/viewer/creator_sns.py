"""作成者のリンク（X・Bluesky・そのほかのページ）を 1 人 1 つ覚えます。

保存先は Organizer の設定と同じフォルダーの creator-sns.json です。HTML レポートと Viewer が同じファイルを読みます。
  {"version": 1, "links": {"作成者名": "https://x.com/名前"}}
X と Bluesky は、投稿などの URL からも名前を取り出し、プロフィールの URL にします。それ以外は http・https の普通のリンクです。
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import SplitResult, quote, unquote, urlsplit

FILE_NAME = "creator-sns.json"
REPORT_FILE_NAME = "creator-sns.js"  # レポートの隣に置く写し。登録を変えたとき、レポートを作り直さずに表示へ反映する
VERSION = 1
SERVICE_NAMES = {"x": "X", "bluesky": "Bluesky", "link": "Web"}  # link は、X でも Bluesky でもない普通の URL
_X_HOSTS = {"x.com", "www.x.com", "mobile.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}
_X_NAME = re.compile(r"[A-Za-z0-9_]{1,15}")
_X_PAGES = {"home", "explore", "search", "i", "intent", "share", "settings", "messages", "notifications", "hashtag", "login", "compose"}
_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
_DID = re.compile(r"did:(?:plc|web):[A-Za-z0-9._:%-]{1,200}")


def parse(text: object) -> Optional[dict[str, str]]:
    """入力（URL・@名前・名前.bsky.social）から {"service", "handle", "url"} を作ります。見分けられなければ None です。"""
    value = str(text or "").strip()
    if not value or len(value) > 1000 or any(ch.isspace() for ch in value):
        return None
    if "/" not in value:
        name = value.removeprefix("@")
        if value.startswith("@") and _X_NAME.fullmatch(name):
            return _x(name)
        if _DOMAIN.fullmatch(name.lower()) and (value.startswith("@") or name.lower().endswith(".bsky.social")):
            return _bluesky(name)
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"}:
        return None
    path = [unquote(part) for part in parts.path.split("/") if part]
    name = path[0].removeprefix("@") if path else ""
    if host in _X_HOSTS and _X_NAME.fullmatch(name) and name.lower() not in _X_PAGES:
        return _x(name)
    if host in {"bsky.app", "www.bsky.app"} and len(path) >= 2 and path[0] == "profile":
        return _bluesky(path[1].removeprefix("@"))
    return _page(parts, host)


def _page(parts: SplitResult, host: str) -> Optional[dict[str, str]]:
    """普通のリンクです。利用者名の入った URL（https://x.com@別の場所/ など）は、行き先を見誤るので受けません。"""
    try:
        host, port = host.encode("idna").decode("ascii"), parts.port
    except (UnicodeError, ValueError):
        return None
    if "@" in parts.netloc or not _DOMAIN.fullmatch(host):
        return None
    safe = "/%:@!$&()*+,;=~-._?"
    path, query = quote(parts.path, safe=safe), quote(parts.query, safe=safe)
    place = host + (f":{port}" if port else "")
    url = f"{parts.scheme.lower()}://{place}{path or '/'}{'?' + query if query else ''}{'#' + quote(parts.fragment, safe=safe) if parts.fragment else ''}"
    shown = place.removeprefix("www.") + (path if path != "/" else "")
    return {"service": "link", "handle": shown if len(shown) <= 48 else shown[:47] + "…", "url": url}


def _x(name: str) -> dict[str, str]:
    return {"service": "x", "handle": "@" + name, "url": "https://x.com/" + name}


def _bluesky(name: str) -> Optional[dict[str, str]]:
    if _DID.fullmatch(name):
        return {"service": "bluesky", "handle": name, "url": "https://bsky.app/profile/" + name}
    name = name.lower()
    return {"service": "bluesky", "handle": "@" + name, "url": "https://bsky.app/profile/" + name} if _DOMAIN.fullmatch(name) else None


def config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) / "Livery-Organizer-for-FH6" if appdata else Path.home() / ".livery-organizer-for-fh6"
    return base / FILE_NAME


def load(path: Optional[Path] = None) -> dict[str, dict[str, str]]:
    """{作成者名: parse の結果}。無い・読めないときは空です。"""
    try:
        data = json.loads((path or config_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    links = data.get("links") if isinstance(data, dict) and data.get("version") == VERSION else None
    found = {name: parse(url) for name, url in links.items() if isinstance(name, str)} if isinstance(links, dict) else {}
    return {name: link for name, link in found.items() if name.strip() and link}


def save(links: dict[str, dict[str, str]], path: Optional[Path] = None) -> None:
    path = path or config_path()
    if path.exists():  # 読めないファイル・新しい版のファイルを、空の中身で上書きしない
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != VERSION:
            raise ValueError(f"unsupported version: {path}")
    _write(path, json.dumps({"version": VERSION, "links": {name: links[name]["url"] for name in sorted(links)}}, ensure_ascii=False, indent=2) + "\n")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def load_groups(path: Optional[Path] = None) -> list[list[str]]:
    """Organizer の設定（settings.json）の「作成者のまとめ」です。無い・読めないときは空です。"""
    try:
        raw = json.loads((path or config_path().with_name("settings.json")).read_text(encoding="utf-8")).get("creator_links")
        groups = raw["groups"] if raw["version"] == 1 else []
        return [[name for name in group if isinstance(name, str)] for group in groups if isinstance(group, list)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def same_person(name: str, groups: Iterable[Iterable[str]] = ()) -> list[str]:
    """その名前と、「作成者のまとめ」で同じ人にした名前です。"""
    for group in groups:
        names = list(group)
        if name in names:
            return [name, *[other for other in names if other != name]]
    return [name]


def find(name: str, links: dict[str, dict[str, str]], groups: Iterable[Iterable[str]] = ()) -> Optional[dict[str, str]]:
    return next((links[other] for other in same_person(name, groups) if other in links), None)


def register(name: str, text: str, links: dict[str, dict[str, str]], groups: Iterable[Iterable[str]] = ()) -> dict[str, dict[str, str]]:
    """1 人 1 つにします（同じ人の別の名前に付いていた物は外します）。空の入力なら登録を消します。"""
    link = parse(text)
    if str(text or "").strip() and link is None:
        raise ValueError("unsupported link")
    names = set(same_person(name, groups))
    result = {other: value for other, value in links.items() if other not in names}
    if link:
        result[name] = link
    return result


def script_json(value: object) -> str:
    """<script> の中へ安全に入れられる JSON です。"""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def write_report_file(folder: Path, links: dict[str, dict[str, str]]) -> None:
    _write(Path(folder) / REPORT_FILE_NAME, "window.LO4FH6_CREATOR_SNS = " + script_json(links) + ";\n")
