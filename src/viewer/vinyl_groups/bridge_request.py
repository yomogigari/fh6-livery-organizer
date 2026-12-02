"""バイナルグループの道具から、Navigator Bridge for FH6 へ「マイバイナルグループ」の位置への移動を頼む。

- 依頼は Bridge の連携の URI（`navigatorbridgeforfh6://move?...`）で渡す。Organizer の「FH6 で移動」と同じ形に、
  `screen=vinyl-groups`（マイバイナルグループの画面）と `group=<LayerGroup_ のフォルダー名>`（着いた後の確かめに使う）を足す。
- 位置（通し番号）と件数は、一覧（`catalog.list_groups`）を読み直して決める（ページが持っている古い一覧は使わない）。
- 時間と開き直しの設定は、Organizer・Bridge の共有の移動設定（`navigator-bridge-settings.json`）を読むだけで使う。
  書き込みはしない。無い・読めない・範囲外の値は、Bridge の既定の値にする。
- 送るキーを決めるのは Bridge（左・右・下・ESC・RET だけ）。ここからキーや並びは渡さない。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Callable

from . import catalog

PROTOCOL_SCHEME = "navigatorbridgeforfh6"
SCREEN_NAME = "vinyl-groups"
MAX_SLOTS = 1000
# Bridge の既定の値と、受け付ける範囲（Bridge の SHARED_MOVE_SETTINGS_DEFAULTS・load_shared_move_settings と同じ）
TIMING_DEFAULTS: dict[str, float] = {
    "interval_ms": 50.0,
    "switch_delay_ms": 500.0,
    "turn_delay_ms": 200.0,
    "wrap_delay_ms": 400.0,
    "reset_esc_delay_ms": 500.0,
    "reset_ret_delay_ms": 1000.0,
}
TIMING_RANGES: dict[str, tuple[float, float]] = {
    "interval_ms": (10.0, 2000.0),
    "switch_delay_ms": (0.0, 5000.0),
    "turn_delay_ms": (0.0, 5000.0),
    "wrap_delay_ms": (0.0, 5000.0),
    "reset_esc_delay_ms": (0.0, 5000.0),
    "reset_ret_delay_ms": (0.0, 5000.0),
}
RESET_ORIGIN_DEFAULT = False


def shared_move_settings_path() -> Path:
    """Organizer・Bridge の共有の移動設定のファイル（Bridge の shared_move_settings_path と同じ場所）。"""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Livery-Organizer-for-FH6" / "navigator-bridge-settings.json"
    return Path.home() / ".livery-organizer-for-fh6" / "navigator-bridge-settings.json"


def load_move_settings(path: Path | None = None) -> dict[str, Any]:
    """共有の移動設定を読む（読むだけ）。無い・壊れている・範囲外の項目は既定の値。"""
    settings: dict[str, Any] = dict(TIMING_DEFAULTS)
    settings["reset_origin"] = RESET_ORIGIN_DEFAULT
    source = path if path is not None else shared_move_settings_path()
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return settings
    if not isinstance(raw, dict):
        return settings
    for name, (low, high) in TIMING_RANGES.items():
        value = raw.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        number = float(value)
        if low <= number <= high:
            settings[name] = number
    if isinstance(raw.get("reset_origin"), bool):
        settings["reset_origin"] = raw["reset_origin"]
    return settings


def _number_text(value: float) -> str:
    return f"{float(value):g}"


def build_move_uri(*, target: int, last_slot: int, group_id: str, settings: dict[str, Any]) -> str:
    """Bridge へ渡す URI を作る。値が決まった形・範囲でなければ ValueError。"""
    if not catalog.is_group_folder_name(group_id):
        raise ValueError("group id is not a LayerGroup_ folder name")
    if not 1 <= int(last_slot) <= MAX_SLOTS:
        raise ValueError("last_slot out of range")
    if not 1 <= int(target) <= int(last_slot):
        raise ValueError("target out of range")
    params = [
        ("screen", SCREEN_NAME),
        ("target", str(int(target))),
        ("last_slot", str(int(last_slot))),
        ("group", group_id),
    ]
    for name in ("interval_ms", "switch_delay_ms", "turn_delay_ms", "wrap_delay_ms"):
        params.append((name, _number_text(settings.get(name, TIMING_DEFAULTS[name]))))
    params.append(("reset_origin", "1" if settings.get("reset_origin") else "0"))
    for name in ("reset_esc_delay_ms", "reset_ret_delay_ms"):
        params.append((name, _number_text(settings.get(name, TIMING_DEFAULTS[name]))))
    params.append(("autostart", "1"))
    return f"{PROTOCOL_SCHEME}://move?{urllib.parse.urlencode(params)}"


def position_text(entry: dict[str, Any]) -> str:
    """一覧の 1 件の FH6 での位置（ページと同じ `#3 / #2U` の形）。"""
    return f"#{entry['fh6_index']} / #{entry['fh6_column']}{entry['fh6_row']}"


def _default_launcher(uri: str) -> None:
    os.startfile(uri)  # type: ignore[attr-defined]  # Windows だけ。登録された Bridge が開く


def request_move(save_root: Path | None, group_id: str, *, settings_path: Path | None = None,
                 launcher: Callable[[str], None] | None = None, platform: str | None = None) -> dict[str, Any]:
    """選んだバイナルグループの位置への移動を Bridge に頼む。

    返り値：{"ok", "target", "position", "reason"}（reason は not-found・too-many・not-windows・launch-failed）。
    """
    result: dict[str, Any] = {"ok": False, "target": 0, "position": "", "reason": ""}
    if save_root is None or not catalog.is_group_folder_name(str(group_id or "")):
        result["reason"] = "not-found"
        return result
    groups = catalog.list_groups(save_root) if Path(save_root).is_dir() else []
    entry = next((item for item in groups if item["id"] == group_id), None)
    if entry is None:
        result["reason"] = "not-found"
        return result
    result["target"] = int(entry["fh6_index"])
    result["position"] = position_text(entry)
    if len(groups) > MAX_SLOTS:
        result["reason"] = "too-many"
        return result
    if (platform or sys.platform) != "win32" and launcher is None:
        result["reason"] = "not-windows"
        return result
    uri = build_move_uri(target=entry["fh6_index"], last_slot=len(groups), group_id=group_id,
                         settings=load_move_settings(settings_path))
    try:
        (launcher or _default_launcher)(uri)
    except OSError as exc:
        result["reason"] = "launch-failed"
        result["detail"] = type(exc).__name__
        return result
    result["ok"] = True
    return result
