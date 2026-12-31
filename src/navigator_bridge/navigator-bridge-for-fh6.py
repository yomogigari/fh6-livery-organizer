#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Navigator Bridge for FH6 v1.1.0

非公式・非営利のファンメイド操作支援ツールです。
Microsoft、Xbox、Turn 10 Studios、Playground Games、Forzaとの提携・承認・後援を
受けた公式ソフトウェアではありません。

このツールは、Forza Horizon 6 の「マイデザイン」画面内で、利用者が指定した位置まで
カーソルを移動しやすくするための補助Bridgeです。Organizer連携のBridgeモードでは、
(1) 前後の空白を除いたウィンドウタイトルが Forza Horizon 6 と完全一致し、
    ウィンドウ所有プロセスが forzahorizon6.exe で、候補が1つだけの場合にFH6として
    検出すること、
(2) 位置移動に必要なカーソルキーを送ること、の2点を担当します。
キーの送り方は2つあり、Bridge の画面で選びます（共通設定に保存）。
- FH6を前面に表示せずに送る（既定）：FH6 のウィンドウへキー入力（WM_KEYDOWN / WM_KEYUP）を PostMessage で送ります。
  FH6 はほかのウィンドウの後ろでも動作し、前面のウィンドウは変わりません。FH6 を最小化しているときは送りません。
- FH6を前面に表示して送る（予備）：FH6 を前面に切り替えてから、SendInput でキーを送ります。
任意設定の「画面の確認」がオンのときは、(3) マイデザインの左端の列だけをキャプチャして、開き直した後の待ちと、
着いた位置の確認・送り直しに使うこと、も行います（下の安全境界を見てください）。
任意設定の「その場から移動する」（初期値はオフ）がオンのときは、(4) 移動の前に今の選択の位置を同じ読み取りで特定し、
マイデザインを開き直さずに、行き先との差の分だけキーを送ります。

【固定された安全境界】
- 通常の位置移動でFH6へ送信可能なキーは、カーソル「左」「右」「下」の3種類だけです。
- 任意設定の「その場から移動する」がオンで、画面の選択枠が下の段にあると読めたときに限り、
  下の段から上の段へ移るためにカーソル「上」を送ります（1回の移動・1回の送り直しにつき1回まで）。
  #001U から数える今までの移動では、「上」は送りません。
- 任意設定の「#001Uへ戻す」がオンの場合に限り、移動開始前の固定シーケンスとして
  Escを1回、Return(RET/Enter)を1回、この順序で送信します。
- 初期位置リセットの標準待ち時間は、Esc後 500ms / Return後 1000ms です（2026-11-21 に 800ms から変更）。
- 上に書いた場合以外の「上」と、文字キー、ファンクションキー、その他のキーはFH6へ送信しません。
- キーは1回送るごとに、対象HWNDが現在もタイトル完全一致・forzahorizon6.exe 所有かを直前確認します。
  前面に表示して送るときは前面にあることも、前面に表示せずに送るときは最小化されていないことも確認します。
  前面に表示せずに送るときも、送り先は確認済みのFH6のウィンドウだけです（ほかのウィンドウへは送りません）。
- 外部連携URIから任意のキーコード・任意のキー名・任意のキー順序を指定する機能はありません。
- 標準のWindows入力APIを使用しますが、ゲームのメモリ・実行コード・ゲームファイル・
  セーブデータを変更しません。
- ゲーム内部のペイント位置・カーソル位置（メモリ）は読み取りません。
- 任意設定の「画面を見て待つ」「着いた位置を確認する」がオンの場合に限り、FH6のウィンドウのうち、マイデザインの
  左端の列（黄色の選択枠の付近）だけをキャプチャし、枠の位置と、枠の中の題名・作成者・日付を読み取ります。
  文字の読み取りは Windows に入っている機能（Windows.Media.Ocr）を Windows PowerShell から使い、
  キャプチャした画像は Bridge のデータ用フォルダーに一時的に置いて、読んだら消します。外部へは送りません。
  比べる相手（マイデザインの順の題名・作成者・日付）は、保存データの header を読むだけで作ります。
- 着いた位置が移動先と違うときは、差の分だけ「左」「右」「下」を送り直します（2回まで）。
  送り直しも、通常の移動と同じ関数・同じキー・同じ直前確認を通ります。「その場から移動する」がオンのときだけ、
  下の段にいると読めたら「上」と、#001 列と最終列の間の回り込み（左・右）も使います。
- 「その場から移動する」がオンで、FH6の画面がマイデザインだと確認できないとき（選択枠が見つからない・
  枠の文字は読めたのに日付が無い・保存データが無い）は、開き直しの Esc → Return も含め、
  キーを1つも送らずに止めます。同じ題名のペイントが並んで位置を決めきれないとき、選択枠はあるのに文字を
  読み直しても読み取れないとき、最初の移動キーで FH6 の画面が動かないとき（左右は 1 回だけ送り直す）は、開き直して #001U から数える
  今までの道に戻ります（ペイントを削除した直後の FH6 は、選択枠が出ていても移動キーを受け付けないことがあります）。
- 移動の間に届いた次の移動では、前の移動で確認して着いた位置を今の位置として使い、読み直しを省きます
  （選択枠の段が合うときだけ。着いた後の確認は行います）。
- 画面をキャプチャできない・枠が見つからない・文字を読めないときは、Organizerから渡された移動先と設定値に従い、
  指定された間隔で固定キー入力を送信するだけの動きに戻ります。そのためPCやFH6の処理負荷等で入力が
  取りこぼされると、指定位置からずれる場合があります。必要に応じてキー間隔や各待ち時間を長めに調整してください。
- ゲーム進行・経済・報酬・ランキング・競争行為・削除確定などの自動化を目的としません。
  最終的な確認・選択・削除などの操作は利用者自身が行います。

BridgeモードではOrganizerから呼び出された際にGUIを表示せず、既存インスタンスがあれば
そこへ移動指示だけを渡します。単独起動した場合は、連携登録・手動テスト用GUIを表示します。

Microsoft、Xbox、Forzaおよび関連する名称・商標・著作物は、それぞれの権利者に帰属します。
利用者は、Microsoft / Xbox / Forzaの各利用規約および適用される法令を確認し、
自己の責任で本ツールを利用してください。

参考: Xbox ゲーム コンテンツ利用規約
https://www.xbox.com/ja-JP/developers/rules

前提:
- 保存データの並びと FH6 のマイデザインの並びが一致していること（FH6で消したペイントは Organizer で
  「FH6で削除済み」にしておく）。#001U から数える移動も、その場からの移動も、同じ前提です。
- 「#001Uへ戻す」がオフの場合、FH6「マイデザイン」画面を開いた直後のカーソル位置が 001U。
- 「#001Uへ戻す」がオンの場合、Bridgeが Esc → RET でマイデザインを開き直してから移動します。
- 1列につき U/D の2スロット。
- 001列で左カーソルを押すと最終列へ循環する。
- 最終実スロット番号から最終列数を計算する。

標準ライブラリのみ使用:
- tkinter
- ctypes
- subprocess（Windows PowerShell を、文字の読み取りのためだけに起動します）
"""

from __future__ import annotations

import argparse
import ctypes
import difflib
import json
import ntpath
import os
import queue
from ctypes import wintypes
import re
import struct
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from pathlib import Path
import threading
import uuid
import time
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import ttk
import tkinter.font as tkfont

try:
    import winreg
except Exception:
    winreg = None

APP_NAME = "Navigator Bridge for FH6"
PACKAGED_EXE_FILENAME = "Navigator-Bridge-for-FH6.exe"
APP_VERSION = "v1.1.0"
FH6_WINDOW_TITLE = "Forza Horizon 6"
FH6_PROCESS_IMAGE_NAME = "forzahorizon6.exe"
APP_USER_MODEL_ID = "LiveryTools.NavigatorBridgeForFH6"
PROTOCOL_SCHEME = "navigatorbridgeforfh6"
PROTOCOL_ROOT = rf"Software\Classes\{PROTOCOL_SCHEME}"
LEGACY_PROTOCOL_SCHEMES = ("fh6navigator",)
SINGLE_INSTANCE_MUTEX = r"Local\NavigatorBridgeForFH6.SingleInstance.v2"
IPC_DIR_NAME = "ipc-v2"
IPC_COMMAND_PREFIX = "command-"
IPC_POLL_MS = 180
# 説明の文の折り返し幅：置かれた幅からこの余白を引く。狭すぎるときは変えない（2026-11-21）
WRAP_MARGIN = 8
WRAP_MIN = 120
# 設定の行の補足（「初期値500」など）を折り返す幅の上限。日本語は 1 行のまま、長い英語だけ折り返す（2026-11-21）
SETTING_NOTE_WRAP = 240

# Livery Organizer for FH6 のデスクトップGUIと同じ可読性基準を使います。
# Windows 11では Segoe UI Variable を優先し、利用できない環境では
# Segoe UI / Yu Gothic UI / Tk既定フォントへ順にフォールバックします。
GUI_FONT_CANDIDATES = ("Segoe UI Variable", "Segoe UI", "Yu Gothic UI")
GUI_FONT_FAMILY = GUI_FONT_CANDIDATES[0]
GUI_FONT_SIZE = 11
GUI_SMALL_FONT_SIZE = 10
# 見出しの大きさ（画面の題名・移動計画の操作・ダイアログの見出し）
GUI_TITLE_FONT_SIZE = 16
GUI_HEADING_FONT_SIZE = 14


def _load_desktop_suite():
    """Viewer・Organizer と共有する設定と見た目の部品（src/viewer/lo4fh6_desktop_suite）を読み込みます。

    通常の実行では src/viewer を検索の最後に足します。EXE では同梱した部品を読み込みます。
    見つからない場合は (None, None) を返し、共有せずに従来どおり動きます。
    """
    for attempt in range(2):
        try:
            from lo4fh6_desktop_suite import settings as suite_settings
            from lo4fh6_desktop_suite import tk_theme as suite_tk_theme
            return suite_settings, suite_tk_theme
        except ImportError:
            if attempt:
                return None, None
            viewer_dir = Path(__file__).resolve().parents[1] / "viewer"
            if not (viewer_dir / "lo4fh6_desktop_suite" / "__init__.py").is_file():
                return None, None
            if str(viewer_dir) not in sys.path:
                sys.path.append(str(viewer_dir))
    return None, None


SUITE_SETTINGS, SUITE_TK_THEME = _load_desktop_suite()
THEME_CODES = ("system", "light", "dark")
THEME_LABELS = {"system": "システム設定", "light": "ライト", "dark": "ダーク"}

# 画面・メッセージの言語。Viewer・Organizer と共有の設定（ui.language）から起動時に決めます。
# 日本語の文をそのまま鍵にして英語の表 BRIDGE_EN を引きます（表に無い文は日本語のまま）。
BRIDGE_LANGUAGES = (("ja", "日本語"), ("en", "English"))
BRIDGE_LANGUAGE = "ja"
# 待機中の状態の文（言語を変えたとき、この文のままなら新しい言語の文に差し替える）
WAITING_STATUS_TEXT = "待機中（タイトルが「Forza Horizon 6」と完全一致するウィンドウだけを検出します）"


def _(text: str) -> str:
    """日本語の文を、今の言語の文にします。"""
    if BRIDGE_LANGUAGE == "en":
        return BRIDGE_EN.get(text, text)
    return text


def load_suite_language() -> str:
    """共有設定の言語（ja・en）を返します。読めない・未対応の場合は ja。"""
    if SUITE_SETTINGS is None:
        return "ja"
    try:
        language = SUITE_SETTINGS.load_settings().get("ui", {}).get("language")
    except Exception:
        return "ja"
    return language if language in {code for code, _label in BRIDGE_LANGUAGES} else "ja"


def set_bridge_language(code: str) -> None:
    global BRIDGE_LANGUAGE
    BRIDGE_LANGUAGE = code if code in {c for c, _label in BRIDGE_LANGUAGES} else "ja"


def save_suite_language(code: str) -> str | None:
    """共有設定へ言語を保存します。失敗した場合は理由を返します。"""
    if SUITE_SETTINGS is None:
        return None
    try:
        SUITE_SETTINGS.update_settings({"ui": {"language": code}})
        return None
    except Exception as exc:
        return str(exc)


BRIDGE_EN = {
    " / 初期位置リセット ESC→RET（{0:g}ms / {1:g}ms）": " / Reset to start ESC→RET ({0:g}ms / {1:g}ms)",
    " / 初期位置リセット OFF": " / Reset to start OFF",
    " / 左循環後 +{0:g}ms": " / +{0:g}ms after wrapping left",
    "001→最終列の左循環後追加待ちms（default: {0:g}）": "Extra wait in ms after wrapping from 001 to the last column (default: {0:g})",
    "001→最終列の直後だけ。初期値400": "Only right after 001 → last column. Default 400",
    "ESC後の待ち時間": "Wait after ESC",
    "ESC後の待ち時間は 0～5000 ms の範囲で指定してください。": "Enter a wait after ESC between 0 and 5000 ms.",
    "ESC後の待ち時間は数値で入力してください。": "Enter the wait after ESC as a number.",
    "FH6として前面確認できないため、安全のため移動キーを送信しません。": "FH6 could not be confirmed as the foreground window, so no movement keys are sent for safety.",
    "FH6のタイトルとプロセス条件に一致するウィンドウが複数見つかりました。\n誤送信防止のため、Bridgeは移動先を自動選択しません。\nFH6以外の同名ウィンドウを閉じてから再実行してください。": "More than one window matches the FH6 title and process.\nTo avoid sending keys to the wrong window, Bridge does not choose one automatically.\nClose the other windows with the same name and try again.",
    "FH6の前面化に失敗したため、キー入力は行いませんでした。": "FH6 could not be brought to the front, so no keys were sent.",
    "FH6への移動を実行できませんでした。\n\n{0}": "Could not run the move in FH6.\n\n{0}",
    "FH6へ移動": "Move in FH6",
    "FH6を前面へ切り替えられませんでした。\n{0}": "Could not bring FH6 to the front.\n{0}",
    "FH6を前面化しました。{0:.0f}ms 待機しています…": "FH6 is in front. Waiting {0:.0f} ms…",
    "FH6を検出: {0}。前面へ切り替えています…": "Found FH6: {0}. Bringing it to the front…",
    "FH6ウィンドウのハンドルが無効です。": "The FH6 window handle is not valid.",
    "FH6ウィンドウの切り替えはWindows上でのみ利用できます。": "Switching to the FH6 window works only on Windows.",
    "FH6ウィンドウを一意に確認できなかったため、キー入力は行いませんでした。": "A single FH6 window could not be identified, so no keys were sent.",
    "FH6切替後の待ち時間": "Wait after switching to FH6",
    "FH6切替後の待ち時間は 0～5000 ms の範囲で指定してください。": "Enter a wait after switching to FH6 between 0 and 5000 ms.",
    "FH6切替後の待ち時間は数値で入力してください。": "Enter the wait after switching to FH6 as a number.",
    "FH6切替後の待機中にFH6として前面確認できなくなりました。\n安全のためキー入力は送信していません。": "FH6 stopped being the foreground window while waiting after the switch.\nNo keys were sent for safety.",
    "FH6前面化後の待ち時間ms（default: {0:g}）": "Wait in ms after bringing FH6 to the front (default: {0:g})",
    "Forza Horizon 6 をフォアグラウンドへ切り替えられませんでした。\n安全のためキー入力は送信していません。\n\n診断ログ: {0}": "Could not bring Forza Horizon 6 to the foreground.\nNo keys were sent for safety.\n\nDiagnostic log: {0}",
    "Livery Organizer for FH6 連携": "Livery Organizer for FH6 integration",
    "Livery Organizer for FH6 連携URI": "Livery Organizer for FH6 integration URI",
    "Navigator BridgeはWindows専用です。": "Navigator Bridge works only on Windows.",
    "Organizerから新しい移動指示を受信しました。現在の移動完了後に実行します。": "Received a new move request from the Organizer. It will run after the current move finishes.",
    "Organizer連携: Windows専用": "Organizer integration: Windows only",
    "Organizer連携: 再登録が必要": "Organizer integration: needs to be registered again",
    "Organizer連携: 旧スキーム登録あり（再登録が必要）": "Organizer integration: an old scheme is registered (register again)",
    "Organizer連携: 未登録": "Organizer integration: not registered",
    "Organizer連携: 登録済み": "Organizer integration: registered",
    "Organizer連携: 確認中": "Organizer integration: checking",
    "Organizer連携の引数を読み取れませんでした。\n{0}": "Could not read the Organizer integration arguments.\n{0}",
    "Organizer連携の登録はWindows専用です。": "Registering the Organizer integration works only on Windows.",
    "Organizer連携の解除はWindows専用です。": "Removing the Organizer integration works only on Windows.",
    "Organizer連携を登録しました。\nLivery Organizer for FH6 のHTMLで「FH6で選択デザインへ移動」を実行すると、このBridgeへ位置を渡せます。\n\nBridge本体を別フォルダへ移動・ファイル名変更した場合は、移動後の場所から再度「連携を登録」してください。": "The Organizer integration is registered.\nUse “Move to the selected design in FH6” in the Livery Organizer for FH6 HTML report to send the position to this Bridge.\n\nIf you move or rename Bridge, run “Register integration” again from the new location.",
    "Organizer連携を登録できませんでした。\n{0}": "Could not register the Organizer integration.\n{0}",
    "登録する Python が GUI 用の pythonw.exe ではないため、連携を登録できません（Organizer から移動するたびにコンソールウィンドウが表示されます）。\nPython: {0}\npythonw.exe のある Python（python.org などからインストールした本体）か、EXE から登録してください。": "The Python to register is not a windowed pythonw.exe, so the integration cannot be registered (a black console window would appear on every move from the Organizer).\nPython: {0}\nRegister from a Python that has pythonw.exe (a full installation, such as from python.org), or from the EXE.",
    "この Bridge は一時的な場所の Python で動いているため、連携を登録できません（この Python は Bridge を閉じると消えることがあり、Organizer からの移動が動かなくなります）。\nPython: {0}\n.venv など残る場所の Python か、EXE から登録してください。": "This Bridge is running on a Python in a temporary location, so the integration cannot be registered (this Python may be deleted when Bridge closes, and moves from the Organizer would stop working).\nPython: {0}\nRegister from a Python in a lasting location, such as a .venv, or from the EXE.",
    "Organizer連携を解除できませんでした。\n{0}": "Could not remove the Organizer integration.\n{0}",
    "RET後の待ち時間": "Wait after RET",
    "RET後の待ち時間は 0～5000 ms の範囲で指定してください。": "Enter a wait after RET between 0 and 5000 ms.",
    "RET後の待ち時間は数値で入力してください。": "Enter the wait after RET as a number.",
    "RET送信前にFH6として前面確認できなくなったため、安全のため中止しました。": "Stopped for safety: FH6 was no longer the foreground window before sending RET.",
    "SendInput が {0}/2 イベントしか送信できませんでした。": "SendInput sent only {0} of 2 events.",
    "schemeなし": "no scheme",
    "{0} {1}/{2}（全体 {3}/{4}）": "{0} {1}/{2} (total {3}/{4})",
    "{0} が許容範囲外です。": "{0} is out of range.",
    "◀ 1/{0}：最終列への循環後 {1:.0f}ms 追加待機": "◀ 1/{0}: extra {1:.0f} ms wait after wrapping to the last column",
    "「FH6へ移動」は、選んだ送り方でFH6へキーを送ります。「前面に表示せずに送る」（既定）では、FH6がほかのウィンドウの後ろにあっても動作します（FH6を最小化しているときは送れません）。「前面に表示して送る」では、FH6を前面化してから送ります。通常移動は左・右・下のみ、リセットオン時だけ固定の ESC → RET を移動前に1回実行します。\n「その場から移動する」がオンのときは、移動の前に今の位置を画面で読み、差の分だけ送ります。下の段から上の段へ移るときだけ上キーを1回送ります。FH6の画面がマイデザインだと確認できないときは、キーを1つも送らずに中止します。\n画面の確認がオンのときは、FH6のウィンドウの左端の列（選択枠の付近）だけをキャプチャし、タイトル・日付を読み取ります（FH6がほかのウィンドウの後ろにあってもキャプチャできます。外部へは送りません）。\n画面をキャプチャできない・読み取れないときは、設定された間隔でキー入力を送るだけになり、位置がずれることがあります。\n共通設定は自動保存されます: {0}": "“Move in FH6” sends keys to FH6 using the selected method. With “Send without bringing FH6 to the front” (default), FH6 keeps working even behind other windows (keys cannot be sent while FH6 is minimized). With “Bring FH6 to the front and send”, FH6 is brought to the front first. Normal moves use only Left, Right and Down; when reset is on, a fixed ESC → RET is sent once before moving.\nWhen “Move from the current position” is on, Bridge reads the current position on the screen before moving and sends only the difference. It sends Up once only to move from the lower row to the upper row. If Bridge cannot confirm that the FH6 screen is My Designs, it stops without sending any key.\nWhen the screen checks are on, Bridge captures only the leftmost column of the FH6 window (around the selection frame) and reads the title and date (this works even when FH6 is behind other windows; nothing is sent anywhere).\nIf the screen cannot be captured or read, Bridge only sends keys at the set intervals, and the cursor may end up in a different slot.\nShared settings are saved automatically: {0}",
    "お知らせ": "Information",
    "このユーティリティはWindows専用です。": "This utility works only on Windows.",
    "なし": "none",
    "エラー": "Error",
    "エラー: {0}": "Error: {0}",
    "キー送信はWindows上でのみ利用できます。": "Sending keys works only on Windows.",
    "キー間隔": "Key interval",
    "キー間隔ms（default: {0:g}）": "Key interval in ms (default: {0:g})",
    "キー間隔は 10～2000 ms の範囲で指定してください。": "Enter a key interval between 10 and 2000 ms.",
    "キー間隔は数値で入力してください。": "Enter the key interval as a number.",
    "タイトルが「Forza Horizon 6」と完全一致し、所有プロセスが forzahorizon6.exe のウィンドウが見つかりません。\nFH6を起動し、「マイデザイン」画面を開いてから再実行してください。": "No window titled exactly “Forza Horizon 6” and owned by forzahorizon6.exe was found.\nStart FH6, open the “My Designs” screen and try again.",
    "マイデザイン再入場後にFH6として前面確認できなくなったため、安全のため中止しました。": "Stopped for safety: FH6 was no longer the foreground window after reopening My Designs.",
    "リセットオフ時はFH6「マイデザイン」のカーソルを 001U にしてから実行してください。": "When reset is off, put the cursor on 001U in FH6 “My Designs” before running.",
    "一度登録すると、Organizerの「FH6で選択デザインへ移動」から現在位置と最終実スロット数を受け取れます。\nBridge本体を別フォルダへ移動・ファイル名変更した場合は、移動後の場所から「連携を登録」を再実行してください。": "Once registered, Bridge receives the position and the last used slot from the Organizer's “Move to the selected design in FH6”.\nIf you move or rename Bridge, run “Register integration” again from the new location.",
    "上下移動前にFH6として前面確認できなくなったため、安全のため中止しました。": "Stopped for safety: FH6 was no longer the foreground window before the up/down move.",
    "中止": "Stop",
    "中止しました。": "Stopped.",
    "中止しました。{0}/{1}キー送信済み。": "Stopped. {0} of {1} keys sent.",
    "中止要求を受け付けました…": "Stop requested…",
    "仮想キー 0x{0:02X} のスキャンコードを取得できませんでした。": "Could not get the scan code for virtual key 0x{0:02X}.",
    "例: 200": "e.g. 200",
    "例: 810（最大1000）": "e.g. 810 (up to 1000)",
    "入力・共通移動設定": "Input and shared move settings",
    "内部エラー: INPUT構造体サイズが不正です ({0} bytes / expected {1} bytes)。": "Internal error: wrong INPUT structure size ({0} bytes / expected {1} bytes).",
    "列番号は1以上で指定してください。": "Enter a column number of 1 or more.",
    "初期位置リセット: ESC を送信…": "Reset to start: sending ESC…",
    "初期位置リセット: RET を送信…": "Reset to start: sending RET…",
    "初期位置リセットのESC後待ち時間ms（default: {0:g}）": "Wait in ms after ESC when resetting to start (default: {0:g})",
    "初期位置リセットのRET後待ち時間ms（default: {0:g}）": "Wait in ms after RET when resetting to start (default: {0:g})",
    "初期位置リセットを行わない": "Do not reset to start",
    "初期位置リセット前にFH6として前面確認できなくなったため、安全のため中止しました。": "Stopped for safety: FH6 was no longer the foreground window before resetting to start.",
    "初期値500": "Default 500",
    "初期値1000。再入場後の待機": "Default 1000. Wait after reopening",
    "前面に表示して送るときだけ。初期値500": "Only when bringing FH6 to the front. Default 500",
    "FH6のウィンドウであることを確認できなくなったため（タイトルやプロセスが異なる、またはウィンドウが閉じられた）、安全のためキーを送らずに中止しました。": "Stopped for safety without sending keys: the window could no longer be confirmed as FH6 (the title or process is different, or the window was closed).",
    "FH6が最小化されているため、キーを送らずに中止しました。\nFH6のウィンドウを元のサイズに戻してから（ほかのウィンドウの後ろにあってもかまいません）、もう一度実行してください。": "Stopped without sending keys because FH6 is minimized.\nRestore the FH6 window (it can stay behind other windows) and try again.",
    "FH6のウィンドウへキーを送れませんでした。": "Could not send the key to the FH6 window.",
    "FH6を検出: {0}。FH6を前面に表示せずにキーを送ります…": "Found FH6: {0}. Sending keys without bringing FH6 to the front…",
    "キーの送り方": "How to send keys",
    "FH6を前面に表示せずに送る（既定）": "Send without bringing FH6 to the front (default)",
    "FH6を前面に表示して送る（予備）": "Bring FH6 to the front and send (fallback)",
    "キーの送り方。background: FH6を前面に表示せずに送る / foreground: FH6を前面に表示して送る（default: {0}）": "How to send keys. background: send without bringing FH6 to the front / foreground: bring FH6 to the front and send (default: {0})",
    "安全のため中止: RET送信前にFH6として前面確認できなくなりました。": "Stopped for safety: FH6 was no longer the foreground window before sending RET.",
    "安全のため中止: 「{0}」をFH6として前面確認できないためキー入力を送信しませんでした。": "Stopped for safety: “{0}” could not be confirmed as FH6 in the foreground, so no keys were sent.",
    "安全のため中止: マイデザイン再入場後にFH6として前面確認できなくなりました。": "Stopped for safety: FH6 was no longer the foreground window after reopening My Designs.",
    "安全のため中止: 初期位置リセット前にFH6として前面確認できなくなりました。": "Stopped for safety: FH6 was no longer the foreground window before resetting to start.",
    "安全境界により初期位置リセットでは送信できないキーです: {0}": "This key cannot be sent when resetting to start (safety limit): {0}",
    "安全境界により移動キーとして送信できません: 0x{0:02X}": "This key cannot be sent as a movement key (safety limit): 0x{0:02X}",
    "安全境界により移動キーとして送信できません: {0}": "This key cannot be sent as a movement key (safety limit): {0}",
    "安全境界により送信できない仮想キーです: 0x{0:02X}": "This virtual key cannot be sent (safety limit): 0x{0:02X}",
    "安定性を優先した初期値50": "Default 50 for stability",
    "完了: #{0} / #{1:03d}{2}（{3}キー送信）": "Done: #{0} / #{1:03d}{2} ({3} keys sent)",
    "実スロット番号は1以上で指定してください。": "Enter a slot number of 1 or more.",
    "実行形式: {0}": "Running as: {0}",
    "左循環後の追加待ち": "Extra wait after wrapping left",
    "左循環後の追加待ちは 0～5000 ms の範囲で指定してください。": "Enter an extra wait after wrapping left between 0 and 5000 ms.",
    "左循環後の追加待ちは数値で入力してください。": "Enter the extra wait after wrapping left as a number.",
    "待機中（タイトルが「Forza Horizon 6」と完全一致するウィンドウだけを検出します）": "Waiting (only a window titled exactly “Forza Horizon 6” is detected)",
    "操作: {0}{1}{2}": "Keys: {0}{1}{2}",
    "操作: —": "Keys: —",
    "最終実スロット番号": "Last used slot",
    "最終実スロット番号が指定されていません。": "The last used slot is not set.",
    "最終実スロット番号は 1～1000 の範囲で指定してください。": "Enter a last used slot between 1 and 1000.",
    "最終実スロット番号は整数で入力してください。": "Enter the last used slot as a whole number.",
    "最終実スロット番号（最大1000）": "Last used slot (up to 1000)",
    "未対応の連携URIです: {0}": "Unsupported integration URI: {0}",
    "未対応の連携操作です: {0}": "Unsupported integration action: {0}",
    "未指定": "not set",
    "未登録": "not registered",
    "横→上下の待ち時間": "Wait between sideways and up/down",
    "横→上下の待ち時間ms（default: {0:g}）": "Wait in ms between sideways and up/down moves (default: {0:g})",
    "横→上下の待ち時間は 0～5000 ms の範囲で指定してください。": "Enter a wait between sideways and up/down between 0 and 5000 ms.",
    "横→上下の待ち時間は数値で入力してください。": "Enter the wait between sideways and up/down as a number.",
    "横移動なし": "No sideways move",
    "横移動完了。上下移動まで待機中…": "Sideways move done. Waiting before the up/down move…",
    "移動中にFH6として前面確認できなくなったため、安全のため中止しました。": "Stopped for safety: FH6 was no longer the foreground window during the move.",
    "移動先": "Target",
    "移動先 #{0} / #{1:03d}{2} は、最終実スロット #{3} を超えています。": "Target #{0} / #{1:03d}{2} is past the last used slot #{3}.",
    "移動先: #{0} / #{1:03d}{2}\n最終位置: #{3} / {4}\n送信キー数: {5}回 / 推定入力時間: 約 {6:.2f} 秒{7}{8}": "Target: #{0} / #{1:03d}{2}\nLast slot: #{3} / {4}\nKeys to send: {5} / Estimated input time: about {6:.2f} s{7}{8}",
    "移動先。例: 537 / 269U": "Target, e.g. 537 / 269U",
    "移動先と最終実スロット番号を入力してください。": "Enter the target and the last used slot.",
    "移動先は 537 / #537 / 269U / #269D の形式で入力してください。": "Enter the target as 537, #537, 269U or #269D.",
    "移動先を入力してください。": "Enter the target.",
    "移動前にマイデザインを開き直して #001U へ戻す（ESC → RET）": "Reopen My Designs before moving to return to #001U (ESC → RET)",
    "移動前に固定の ESC → RET でマイデザインを開き直し #001U へ戻す": "Before moving, reopen My Designs with a fixed ESC → RET and return to #001U",
    "移動計画": "Move plan",
    "移動計画を確認": "Check move plan",
    "行は U または D で指定してください。": "Enter the row as U or D.",
    "表示テーマ": "Theme",
    "表示テーマを共有設定へ保存できませんでした: {0}": "Could not save the theme to the shared settings: {0}",
    "解除": "Remove",
    "起動中のNavigator Bridgeへ指示を渡せませんでした。\n{0}": "Could not pass the request to the running Navigator Bridge.\n{0}",
    "通常移動は左・右・下だけです（「その場から移動する」がオンで、画面で下の段にいると読めたときだけ上キーも送ります）。画面の確認がオフのとき、または画面を読み取れないときは、指定間隔でキー入力を送るだけなので、PC/FH6の負荷で位置がずれる場合があります。": "Normal moves use only Left, Right and Down (Up is also sent only when “Move from the current position” is on and the screen shows the selection on the lower row). When the screen checks are off, or the screen cannot be read, Bridge only sends keys at set intervals, so PC or FH6 load may shift the result.",
    "その場から移動する（マイデザインを開き直さない）": "Move from the current position (do not reopen My Designs)",
    "（「移動後に位置を確認して補正する」がオフのときは使えません）": "(Not available while “confirm and fix the position after moving” is off)",
    "その場から移動: 移動の前に FH6 の画面で今の位置を読み、差の分だけ送ります（位置だけ決めきれないときは上の計画。マイデザインだと確認できないときは中止します）。": "Move from the current position: Bridge reads the current position on the FH6 screen before moving and sends only the difference (the plan above is used only when the position cannot be narrowed down; Bridge stops if it cannot confirm My Designs).",
    "マイデザインを開き直さず、FH6 の画面で読んだ今の位置から移動する（位置の確認がオンのときだけ）": "Move from the current position read on the FH6 screen without reopening My Designs (only while the position check is on)",
    "いつも #001U から移動する": "Always move from #001U",
    "FH6 の画面で今の位置を読んでいます…": "Reading the current position on the FH6 screen…",
    "安全のため中止: 移動前にFH6として前面確認できなくなりました。": "Stopped for safety: FH6 could no longer be confirmed as the foreground window before moving.",
    "その場からの移動はオフになっています": "Moving from the current position is off",
    "同じタイトル・日付のペイントが並んでいて、今の位置を決められませんでした": "Designs with the same title and date are next to each other, so the current position could not be determined",
    "選択枠のタイトル・日付を読み取れませんでした": "the title and date in the selection frame could not be read",
    "画面で読み取った内容: {0}": "Text read on the screen: {0}",
    "（なし）": "(none)",
    "FH6 が移動キーに反応しませんでした": "FH6 did not respond to the movement key",
    "FH6 が移動キーに反応しなかったため、中止しました。\nFH6 でマイデザインを開き直してから、もう一度実行してください（「#001Uへ戻す」をオンにすると、Bridge が自動で開き直します）。": "Stopped because FH6 did not respond to the movement key.\nReopen My Designs in FH6 and try again (turn on “Return to #001U” and Bridge will reopen it for you).",
    "現在の位置から移動先への経路を作成できませんでした": "No route could be planned from the current position to the target",
    " / その場から移動（#{0} から）": " / Moved from the current position (from #{0})",
    " / その場から移動（#{0} から。前の移動で着いた位置）": " / Moved from the current position (from #{0}, where the previous move arrived)",
    "FH6 の画面でマイデザインの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開き、どれか 1 つを選んだ状態で、もう一度実行してください。": "No key was sent because the My Designs selection frame could not be found on the FH6 screen.\nOpen My Designs in FH6, select any design, and try again.",
    "保存データの場所が分からないか読めないため、FH6 の画面がマイデザインだと確認できず、キーは送信していません（Organizer でレポートを一度作ると設定されます）。": "No key was sent because the save data folder is unknown or unreadable, so Bridge could not confirm that the FH6 screen is My Designs (it is set once you create a report in Organizer).",
    "選択枠のタイトル・日付が、保存データのマイデザインのどれとも合わず（または読み取れず）、FH6 の画面がマイデザインだと確認できなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開いてから、もう一度実行してください。": "No key was sent because the title and date in the selection frame did not match any design in the save data (or could not be read), so Bridge could not confirm that the FH6 screen is My Designs.\nOpen My Designs in FH6 and try again.",
    " / 開き直して #001U から移動（その場から移動しなかった理由: {0}）": " / Reopened and moved from #001U (not moved from the current position: {0})",
    " / #001U から移動（その場から移動しなかった理由: {0}）": " / Moved from #001U (not moved from the current position: {0})",
    "移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n送り直しでは直せない位置（{2} 列より遠い、または段を読み取れない）のため、中止しました。FH6 の画面で位置を確認してください。": "The position after the move does not match the target design.\nPosition read from the screen: {0}\nTarget: {1}\nIt cannot be fixed by resending keys (more than {2} columns away, or the row could not be read), so Bridge stopped. Check the position on the FH6 screen.",
    "連携を登録": "Register integration",
    "連携登録先: Windows専用": "Registered to: Windows only",
    "連携登録先: {0}": "Registered to: {0}",
    "連携登録先: 確認中": "Registered to: checking",
    "システム設定": "Follow system",
    "ライト": "Light",
    "ダーク": "Dark",
    "言語": "Language",
    "言語の設定": "Language",
    "言語の設定を保存しました。移動が終わってから、画面の言語を切り替えます。": "The language setting was saved. The screen will switch languages when the move finishes.",
    "言語の設定を共有設定へ保存できませんでした: {0}": "Could not save the language to the shared settings: {0}",
    "マイデザインを開き直した後、FH6 の画面を見て、選択枠が表示されるまで待つ": "After reopening My Designs, watch the FH6 screen and wait until the selection frame appears",
    "画面を見ずに、RET後の待ち時間だけ待つ": "Do not watch the screen; only wait for the wait after RET",
    "移動の後、FH6 の画面で位置を確認し、違っていたら送り直す": "After moving, check the position on the FH6 screen and resend keys if it is wrong",
    "移動の後の確認をしない": "Do not check the position after moving",
    "画面の確認: RET後は選択枠が表示されるまで待つ": "Screen check: after RET, wait for the selection frame",
    "画面の確認: 移動後に位置を確認して補正する（2回まで）": "Screen check: confirm and fix the position after moving (up to 2 times)",
    "Organizer のレポートの件数（{0}件）と、保存データの件数（{1}件）が合っていません。レポートを作り直してください。": "The number of designs in the Organizer report ({0}) does not match the save data ({1}). Create the report again.",
    "位置の確認はオフになっています": "the check is turned off",
    "FH6 の画面から選択枠を見つけられませんでした": "the selection frame was not found on the FH6 screen",
    "保存データの場所が分からないか、読めませんでした（Organizer でレポートを一度作ると設定されます）": "the save data folder is not set or could not be read (it is set once you create a report in the Organizer)",
    "移動先のペイントが保存データの中に見つかりませんでした": "the target design was not found in the save data",
    "選択枠の文字を読み取れませんでした": "the text in the selection frame could not be read",
    "移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n{2}回送り直しましたが合わないため、中止しました。FH6 の画面で位置を確認してください。": "The position after the move does not match the target design.\nPosition read from the screen: {0}\nTarget: {1}\nKeys were resent {2} time(s) but it still does not match, so Bridge stopped. Check the position on the FH6 screen.",
    "移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n左・右・下の送り直しでは直せない位置（下段から上段、または {2} 列より遠い）のため、中止しました。FH6 の画面で位置を確認してください。": "The position after the move does not match the target design.\nPosition read from the screen: {0}\nTarget: {1}\nIt cannot be fixed by resending Left, Right or Down (lower row to upper row, or more than {2} columns away), so Bridge stopped. Check the position on the FH6 screen.",
    " / 画面で位置を確認しました": " / position confirmed on screen",
    " / 画面で位置を確認し、{0}回送り直して合わせました": " / position confirmed on screen after resending keys {0} time(s)",
    " / 画面での確認はしていません（{0}）": " / not checked on screen ({0})",
    "マイデザインの画面（#001U の選択枠）を {0:.0f} 秒待っても確認できなかったため、移動キーは送信していません。\nFH6 の画面を確認してから、もう一度実行してください。": "The My Designs screen (the selection frame on #001U) did not appear within {0:.0f} seconds, so no movement keys were sent.\nCheck the FH6 screen and try again.",
    "移動は行いましたが、画面での確認はできませんでした（{0}）。FH6 の画面で位置を確認してください。": "The move was sent, but the position could not be checked on screen ({0}). Check the position on the FH6 screen.",
    "FH6 の画面で位置を確認しています…": "Checking the position on the FH6 screen…",
    "マイデザインの画面を待っています…": "Waiting for the My Designs screen…",
    "FH6での位置の確認": "Position check in FH6",
    "未対応の画面の種類です: {0}": "Unsupported screen type: {0}",
    "マイバイナルグループへの移動には、「移動後に位置を確認して補正する」をオンにしてください（画面で確認せずには送りません）。": "To move in My Vinyl Groups, turn on \"check the position after moving\" (Bridge does not send keys there without checking the screen).",
    "FH6 の画面でマイバイナルグループの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイバイナルグループの画面を開き、どれか 1 つを選んだ状態で、もう一度実行してください。": "The selection frame of My Vinyl Groups was not found on the FH6 screen, so no keys were sent.\nOpen the My Vinyl Groups screen in FH6, select any group, and try again.",
    "開き直した後の選択が #1 ではありませんでした（画面で読み取った位置: {0}）。移動のキーは送信していません。\nマイバイナルグループは、開き直しても前の位置のままになるのかもしれません。FH6 の画面を確認してください。": "After reopening, the selection was not on #1 (position read from the screen: {0}). No movement keys were sent.\nMy Vinyl Groups may keep the previous position when reopened. Check the FH6 screen.",
    "マイバイナルグループの画面（#1 の選択枠）を {0:.0f} 秒待っても確認できなかったため、移動キーは送信していません。\nFH6 の画面を確認してから、もう一度実行してください。": "The My Vinyl Groups screen (the selection frame on #1) did not appear within {0:.0f} seconds, so no movement keys were sent.\nCheck the FH6 screen and try again.",
    "マイデザインの全件確認": "Check all My Designs",
    "閉じる": "Close",
    "FH6 のマイデザインを #1 から最後まで順に確認します。終わるまで FH6 を操作しないでください。": "Going through My Designs in FH6 from #1 to the end. Do not use FH6 until it finishes.",
    "{0} / {1} 件（残り約 {2} 分 {3} 秒）。終わるまで FH6 を操作しないでください。": "{0} / {1} (about {2} min {3} s left). Do not use FH6 until it finishes.",
    "中止しました。もう一度始めると、#1 からやり直します。": "Cancelled. Starting again begins from #1.",
    "全件確認が終わりました。": "The full check is finished.",
    "全件確認が途中で止まりました。": "The full check stopped partway.",
    "FH6 が前面にならないため、キーは送信していません。": "FH6 did not come to the front, so no keys were sent.",
    "FH6 が前面でなくなったため、中止しました。": "Stopped because FH6 is no longer in front.",
    "FH6 の画面でマイデザインの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開いてから、もう一度実行してください。": "The selection frame was not found on the My Designs screen, so no keys were sent.\nOpen My Designs in FH6 and try again.",
    "#{0} の辺りで、FH6 の画面のペイントを読み取れませんでした。": "Could not read the paints on the FH6 screen around #{0}.",
    "#{0} の辺りで、右キーを送っても FH6 の画面が進みませんでした。": "The FH6 screen did not move when the right key was sent around #{0}.",
    "途中で止まりました。": "Stopped partway.",
    "{0} 件を確認しました（{1} 分 {2} 秒）。": "Checked {0} paints ({1} min {2} s).",
    "並び：保存データと同じでした。": "Order: same as the save data.",
    "並びがずれた所：{0}": "Order shifts at: {0}",
    "画面で見つからなかったペイント（{0} 件）：{1}": "Paints not found on the screen ({0}): {1}",
    "タイトル・日付を読み取れなかったペイント（{0} 件）：{1}": "Paints whose title or date could not be read ({0}): {1}",
    "名前が変わった作成者（{0} 組）。Organizer の「作成者のまとめ」の候補に表示されます：": "Creators whose name changed ({0}). They appear as candidates in Organizer's Link Creator Names:",
    "名前が変わった作成者は見つかりませんでした。": "No creators with a changed name were found.",
}
# 今の画面の色（apply_gui_theme が設定）。ダイアログのタイトルバーに使います。
ACTIVE_GUI_PALETTE: dict | None = None


def load_suite_theme() -> tuple[str, bool]:
    """共有設定のテーマと、共有設定へ書き込めるか（壊れていないか）を返します。"""
    if SUITE_SETTINGS is None:
        return "system", False
    try:
        theme = SUITE_SETTINGS.load_settings().get("ui", {}).get("theme")
        return (theme if theme in THEME_CODES else "system"), True
    except Exception:
        return "system", False


def save_suite_theme(theme: str) -> str | None:
    """共有設定へテーマを保存します。失敗した場合は理由を返します。"""
    if SUITE_SETTINGS is None:
        return None
    try:
        SUITE_SETTINGS.update_settings({"ui": {"theme": theme}})
        return None
    except Exception as exc:
        return str(exc)


def apply_gui_theme(root, theme: str) -> dict | None:
    """Viewer・Organizer と同じ配色を画面へ当てます（共有の部品が無い場合は何もしません）。"""
    global ACTIVE_GUI_PALETTE
    if SUITE_TK_THEME is None:
        return None
    try:
        ACTIVE_GUI_PALETTE = SUITE_TK_THEME.apply_tk_theme(root, theme if theme in THEME_CODES else "system",
                                                           fonts=False)
    except Exception:
        ACTIVE_GUI_PALETTE = None
    return ACTIVE_GUI_PALETTE


def apply_child_window_theme(win) -> None:
    """ダイアログのタイトルバーを、今のテーマ（ライト・ダーク）に合わせます。"""
    if SUITE_TK_THEME is None or ACTIVE_GUI_PALETTE is None:
        return
    try:
        SUITE_TK_THEME.apply_title_bar(win, ACTIVE_GUI_PALETTE.get("name") == "dark")
    except Exception:
        pass


def show_main_window(root) -> None:
    """組み立てて中身に合わせたメインウィンドウを出す（2026-11-21）。

    起動時に小さい窓が一瞬見えてから大きくなるのを防ぐため、メインウィンドウは Tk() の直後から隠して組み立てる
    （配色を当てるときの update_idletasks で、中身の無い既定の大きさの窓が出ていた）。透明にして出し、
    タイトルバーの色を当ててから見えるようにする（白い枠が一瞬見えないように）。
    """
    try:
        root.attributes("-alpha", 0.0)
    except Exception:
        pass
    root.deiconify()
    root.update_idletasks()
    apply_child_window_theme(root)
    try:
        root.attributes("-alpha", 1.0)
    except Exception:
        pass


def _preferred_tk_font_family(root: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    try:
        available = {str(name).casefold(): str(name) for name in tkfont.families(root)}
        for candidate in candidates:
            match = available.get(candidate.casefold())
            if match:
                return match
    except Exception:
        pass
    return fallback


def configure_gui_fonts(root: tk.Misc) -> None:
    """Organizerと同等のSegoe UI Variable系・11ptをBridge GUIへ適用します。

    共有の部品がある場合は、Viewer・Organizer と同じ大きさ（本文 12px ≒ 9 ポイント）にします。
    """
    global GUI_FONT_FAMILY, GUI_FONT_SIZE, GUI_SMALL_FONT_SIZE, GUI_TITLE_FONT_SIZE, GUI_HEADING_FONT_SIZE
    if SUITE_TK_THEME is not None:
        GUI_FONT_SIZE = SUITE_TK_THEME.FONT_SIZE_BODY
        GUI_SMALL_FONT_SIZE = SUITE_TK_THEME.FONT_SIZE_SMALL
        # Viewer と同じ大きさ（2026-11-21 に約 2 割大きくした）
        GUI_TITLE_FONT_SIZE = 17
        GUI_HEADING_FONT_SIZE = 14
    try:
        default_family = str(tkfont.nametofont("TkDefaultFont", root=root).actual("family"))
    except Exception:
        default_family = GUI_FONT_CANDIDATES[-1]
    GUI_FONT_FAMILY = _preferred_tk_font_family(root, GUI_FONT_CANDIDATES, default_family)

    specs = {
        "TkDefaultFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "normal"),
        "TkTextFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "normal"),
        "TkMenuFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "normal"),
        "TkHeadingFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "bold"),
        "TkCaptionFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "bold"),
        "TkSmallCaptionFont": (GUI_FONT_FAMILY, GUI_SMALL_FONT_SIZE, "normal"),
        "TkIconFont": (GUI_FONT_FAMILY, GUI_FONT_SIZE, "normal"),
        "TkTooltipFont": (GUI_FONT_FAMILY, GUI_SMALL_FONT_SIZE, "normal"),
    }
    for name, (family, size, weight) in specs.items():
        try:
            tkfont.nametofont(name, root=root).configure(family=family, size=size, weight=weight)
        except Exception:
            pass

    try:
        style = ttk.Style(root)
        style.configure(".", font="TkDefaultFont")
        style.configure("TEntry", font="TkTextFont")
        style.configure("TButton", font="TkDefaultFont", padding=(9, 6))
        style.configure("TCheckbutton", font="TkDefaultFont")
        style.configure("TLabelframe.Label", font="TkDefaultFont")
    except Exception:
        pass


def position_app_dialog(win: tk.Toplevel, parent: tk.Misc | None, width: int, height: int) -> None:
    apply_child_window_theme(win)
    """Place a dialog near the parent window instead of letting Tk map it at the top-left.

    The dialog is kept withdrawn until this positioning is complete, which also prevents
    the brief top-left flash that can otherwise occur on Windows. Headless Bridge errors
    have no visible parent, so they are centered on the screen instead.
    """
    try:
        win.update_idletasks()
        screen_w = max(width + 48, int(win.winfo_screenwidth()))
        screen_h = max(height + 48, int(win.winfo_screenheight()))

        use_parent = False
        if parent is not None:
            try:
                parent.update_idletasks()
                parent_x = int(parent.winfo_rootx())
                parent_y = int(parent.winfo_rooty())
                parent_w = int(parent.winfo_width())
                parent_h = int(parent.winfo_height())
                # 隠した Tk の根の窓は、たいてい画面の左上にある 1x1 の大きさになる。
                # ウィンドウを表示しない Bridge の知らせの窓の位置の基準には使わない。
                use_parent = parent_w > 1 and parent_h > 1 and parent.winfo_viewable()
            except Exception:
                use_parent = False

        if use_parent:
            x = parent_x + (parent_w - width) // 2
            y = parent_y + (parent_h - height) // 2
        else:
            x = (screen_w - width) // 2
            y = (screen_h - height) // 2

        x = max(24, min(x, screen_w - width - 24))
        y = max(24, min(y, screen_h - height - 24))
        win.geometry(f"{width}x{height}+{x}+{y}")
    except Exception:
        # 代わりの位置も、意図して画面の左上から離す。
        win.geometry(f"{width}x{height}+80+60")


def show_app_dialog(parent: tk.Misc | None, title: str, text: str, *, kind: str = "error") -> None:
    """大きな文字の知らせの窓を、Bridge の窓に対して自然な位置に出す。

    大きさと位置を計算し終えるまで、Toplevel は隠しておく。そのため、
    登録・お知らせ・エラーの窓が、一瞬だけ画面の左上に出ることはない。
    ウィンドウを表示しない Bridge のエラーは、画面の中央に出す。Windows の MessageBox は、
    Tk が独自の知らせの窓を作れないときの、最後の手段としてだけ残す。
    """
    owns_root = False
    root = parent
    try:
        if root is None:
            root = tk.Tk()
            owns_root = True
            root.withdraw()
        configure_gui_fonts(root)

        win = tk.Toplevel(root)
        # 最後の位置を計算する前に、Windows・Tk が新しい Toplevel を
        # 既定の左上の位置に出さないようにする。
        win.withdraw()
        win.title(title)
        win.resizable(False, False)
        set_app_icon(win)
        try:
            if parent is not None:
                win.transient(parent)
        except Exception:
            pass

        frame = ttk.Frame(win, padding=(18, 16, 18, 14))
        frame.grid(sticky="nsew")
        heading = _("エラー") if kind == "error" else _("お知らせ")
        ttk.Label(
            frame,
            text=heading,
            font=(GUI_FONT_FAMILY, GUI_HEADING_FONT_SIZE, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Label(
            frame,
            text=str(text),
            justify="left",
            wraplength=620,
            font=(GUI_FONT_FAMILY, GUI_FONT_SIZE),
        ).grid(row=1, column=0, sticky="w")
        button = ttk.Button(frame, text="OK", command=win.destroy)
        button.grid(row=2, column=0, sticky="e", pady=(15, 0))

        win.bind("<Return>", lambda _event: win.destroy())
        win.bind("<Escape>", lambda _event: win.destroy())
        win.update_idletasks()
        width = max(430, min(720, win.winfo_reqwidth()))
        height = max(170, win.winfo_reqheight())
        position_app_dialog(win, parent, width, height)

        win.deiconify()
        win.lift()
        try:
            win.attributes("-topmost", True)
            win.after(120, lambda: win.attributes("-topmost", False))
        except Exception:
            pass
        button.focus_set()
        win.grab_set()
        win.wait_window()
    except Exception:
        # Tk が独自の知らせの窓を作れない環境での、最後の手段。
        if IS_WINDOWS:
            try:
                flags = 0x00000010 if kind == "error" else 0x00000040
                ctypes.windll.user32.MessageBoxW(None, str(text), title, flags | 0x00040000)
            except Exception:
                pass
    finally:
        if owns_root and root is not None:
            try:
                root.destroy()
            except Exception:
                pass

def show_app_error(parent: tk.Misc | None, text: str, title: str = APP_NAME) -> None:
    show_app_dialog(parent, title, text, kind="error")


def show_app_info(parent: tk.Misc | None, text: str, title: str = APP_NAME) -> None:
    show_app_dialog(parent, title, text, kind="info")

SHARED_MOVE_SETTINGS_DEFAULTS = {
    "interval_ms": 50.0,
    "switch_delay_ms": 500.0,
    "turn_delay_ms": 200.0,
    "wrap_delay_ms": 400.0,
    "reset_origin": False,
    "reset_esc_delay_ms": 500.0,
    # FH6 の更新でマイデザインを開き直す時間が延びたので 800 → 1000（2026-11-21。新しく入れたときの値）
    "reset_ret_delay_ms": 1000.0,
    # 画面を見て待つ・着いた位置を確認する（2026-12。Bridge の画面で入・切する）
    "screen_wait": True,
    "verify_position": True,
    # その場から移動する（マイデザインを開き直さず、画面で読んだ今の位置から差の分だけ送る）。既定は切
    "inplace_move": False,
    # キーの送り方（Bridge の画面で切り替える）。既定は FH6 を前面に表示せずに送る
    "send_mode": "background",
}
SHARED_MOVE_BOOLEAN_SETTINGS = ("reset_origin", "screen_wait", "verify_position", "inplace_move")

# キーの送り方
#   "background"：FH6 を前面に表示せずに、FH6 のウィンドウへキー入力（WM_KEYDOWN・WM_KEYUP）を PostMessage で送る。
#                 FH6 がほかのウィンドウの後ろにあっても届く。最小化されているときは送らない。
#   "foreground"：FH6 を前面に表示してから SendInput でキーを送る（予備）。
SEND_MODE_BACKGROUND = "background"
SEND_MODE_FOREGROUND = "foreground"
SEND_MODES = (SEND_MODE_BACKGROUND, SEND_MODE_FOREGROUND)
# 送り方の項目を持たない引数（前の版の形）は、前の版と同じ「前面に表示して送る」として扱う
LEGACY_SEND_MODE = SEND_MODE_FOREGROUND


def normalize_send_mode(value: object, default: str = SEND_MODE_BACKGROUND) -> str:
    """送り方の値を、決まった 2 つのどちらかにする。知らない値は default。"""
    text = str(value or "").strip().casefold()
    return text if text in SEND_MODES else default


def send_mode_from_args(args: argparse.Namespace) -> str:
    """引数の送り方。項目が無いときは前の版と同じ（前面に表示して送る）。"""
    return normalize_send_mode(getattr(args, "send_mode", None), LEGACY_SEND_MODE)

def shared_move_settings_path() -> Path:
    """OrganizerとBridgeが共通利用する移動設定ファイル。"""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Livery-Organizer-for-FH6" / "navigator-bridge-settings.json"
    return Path.home() / ".livery-organizer-for-fh6" / "navigator-bridge-settings.json"

def load_shared_move_settings() -> dict:
    settings = dict(SHARED_MOVE_SETTINGS_DEFAULTS)
    path = shared_move_settings_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        return settings

    def number(name: str, minimum: float, maximum: float) -> None:
        try:
            value = float(raw.get(name, settings[name]))
        except (TypeError, ValueError):
            return
        if minimum <= value <= maximum:
            settings[name] = value

    number("interval_ms", 10.0, 2000.0)
    number("switch_delay_ms", 0.0, 5000.0)
    number("turn_delay_ms", 0.0, 5000.0)
    number("wrap_delay_ms", 0.0, 5000.0)
    number("reset_esc_delay_ms", 0.0, 5000.0)
    number("reset_ret_delay_ms", 0.0, 5000.0)
    for name in SHARED_MOVE_BOOLEAN_SETTINGS:
        if isinstance(raw.get(name), bool):
            settings[name] = raw[name]
    # 前の版のファイルには送り方が無い。無い・知らない値のときは既定（前面に表示せずに送る）
    settings["send_mode"] = normalize_send_mode(raw.get("send_mode"), SHARED_MOVE_SETTINGS_DEFAULTS["send_mode"])
    return settings

def save_shared_move_settings(settings: dict) -> None:
    clean = dict(SHARED_MOVE_SETTINGS_DEFAULTS)
    clean.update(settings or {})
    # 保存直前にも許容範囲を固定し、壊れた設定を共通ファイルへ残しません。
    validators = {
        "interval_ms": (10.0, 2000.0),
        "switch_delay_ms": (0.0, 5000.0),
        "turn_delay_ms": (0.0, 5000.0),
        "wrap_delay_ms": (0.0, 5000.0),
        "reset_esc_delay_ms": (0.0, 5000.0),
        "reset_ret_delay_ms": (0.0, 5000.0),
    }
    for name, (minimum, maximum) in validators.items():
        value = float(clean[name])
        if not minimum <= value <= maximum:
            raise ValueError(_("{0} が許容範囲外です。").format(name))
        clean[name] = value
    for name in SHARED_MOVE_BOOLEAN_SETTINGS:
        clean[name] = bool(clean[name])
    send_mode = str(clean.get("send_mode") or "").strip().casefold()
    if send_mode not in SEND_MODES:
        raise ValueError(_("{0} が許容範囲外です。").format("send_mode"))
    clean["send_mode"] = send_mode

    path = shared_move_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    payload = {
        "schema_version": 1,
        "app": "Livery Organizer for FH6 / Navigator Bridge for FH6",
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        **clean,
    }
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)

def move_settings_from_args(args: argparse.Namespace) -> dict:
    return {
        "interval_ms": float(getattr(args, "interval_ms", 50.0)),
        "switch_delay_ms": float(getattr(args, "switch_delay_ms", 500.0)),
        "turn_delay_ms": float(getattr(args, "turn_delay_ms", 200.0)),
        "wrap_delay_ms": float(getattr(args, "wrap_delay_ms", 400.0)),
        "reset_origin": bool(getattr(args, "reset_origin", False)),
        "reset_esc_delay_ms": float(getattr(args, "reset_esc_delay_ms", 500.0)),
        "reset_ret_delay_ms": float(getattr(args, "reset_ret_delay_ms", SHARED_MOVE_SETTINGS_DEFAULTS["reset_ret_delay_ms"])),
        "screen_wait": bool(getattr(args, "screen_wait", SHARED_MOVE_SETTINGS_DEFAULTS["screen_wait"])),
        "verify_position": bool(getattr(args, "verify_position", SHARED_MOVE_SETTINGS_DEFAULTS["verify_position"])),
        "inplace_move": bool(getattr(args, "inplace_move", SHARED_MOVE_SETTINGS_DEFAULTS["inplace_move"])),
        "send_mode": send_mode_from_args(args),
    }

APP_ICON_B64 = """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"""

# Windows の仮想キーのコード
VK_ESCAPE = 0x1B
VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_UP = 0x26
VK_RETURN = 0x0D

# 安全の境界：
# - 移動の依頼は、左・右・下のキー だけ になる。
# - 上キーは、任意設定の「その場から移動する」が入で、FH6 の画面で「今は下の段にいる」と読めたときに、
#   下の段から上の段へ移るためだけに送る（key_name_to_vk に allow_up=True を渡したときだけ変換する）。
# - 始めの位置へ戻す操作は、決まった ESC → RETURN の並びだけ。どちらのキーも、
#   任意の移動の命令や、外から渡すキーとしては受け付けない。
ALLOWED_MOVEMENT_VKS = frozenset({VK_LEFT, VK_RIGHT, VK_DOWN, VK_UP})
ALLOWED_MOVEMENT_KEY_NAMES = frozenset({"LEFT", "RIGHT", "DOWN"})
ALLOWED_INTERNAL_SEND_VKS = frozenset({VK_ESCAPE, VK_LEFT, VK_RIGHT, VK_DOWN, VK_UP, VK_RETURN})

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC = 0
SW_RESTORE = 9
# 前面に表示せずに送るときに、ウィンドウへ送るキー入力のメッセージ
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
# 押してから離すまでの間。実機では 0.01 秒でも 200 回の移動を取りこぼさなかったが、
# FH6 が重くてコマ数が落ちたときにも読めるよう、余裕を見て 0.03 秒にする
POST_KEY_HOLD_S = 0.03
# キーを離してから次のキーを押すまでの間の下限（前面に表示せずに送るとき。設定のキー間隔がこれより短ければ、その値）。
# 実機では、0.02 秒だと 200 回に 1〜3 回の取りこぼしがあり、0.03 秒では約 2,000 回で 0 だった
POST_KEY_GAP_MIN_S = 0.03


IS_WINDOWS = sys.platform == "win32"

# ULONG_PTR は 32/64bit でサイズが変わる。
ULONG_PTR = wintypes.WPARAM


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    # SendInput の cbSize は Win32 INPUT 構造体全体のサイズを要求する。
    # KEYBDINPUT だけのUnionにすると x64 で32 bytesとなり、
    # 正しい40 bytesにならないため ERROR_INVALID_PARAMETER (87) になる。
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", INPUT_UNION),
    ]


if IS_WINDOWS:
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
    user32.MapVirtualKeyW.restype = wintypes.UINT
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
else:
    WNDENUMPROC = None
    user32 = None
    kernel32 = None



def set_windows_app_identity() -> None:
    if not IS_WINDOWS:
        return
    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        fn = shell32.SetCurrentProcessExplicitAppUserModelID
        fn.argtypes = [wintypes.LPCWSTR]
        fn.restype = ctypes.HRESULT
        fn(APP_USER_MODEL_ID)
    except Exception:
        pass


def set_app_icon(root: tk.Tk) -> None:
    try:
        icon = tk.PhotoImage(data=APP_ICON_B64)
        root.iconphoto(True, icon)
        root._fh6_navigator_icon = icon  # 参照を持っておく
    except Exception:
        pass


def get_window_title(hwnd: int) -> str:
    if not IS_WINDOWS or user32 is None or not hwnd:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, len(buf))
    return buf.value.strip(" ")


def is_fh6_window_title(title: str) -> bool:
    """FH6の既知タイトルと、前後空白を除いて完全一致する場合だけTrue。"""
    return str(title or "").strip(" ") == FH6_WINDOW_TITLE


def is_fh6_process_image_path(path: Path | str | None) -> bool:
    """公開されている FH6 のゲームの実行ファイルの名前のときだけ True を返す。

    Steam の公開の起動の設定でも、Xbox・Microsoft Store から入れた物でも、
    forzahorizon6.exe を使う。ファイル名だけを確認するので、
    入れた場所の違いは関係ない。
    """
    if path is None:
        return False
    basename = ntpath.basename(str(path).strip()).casefold()
    return basename == FH6_PROCESS_IMAGE_NAME.casefold()


def get_window_process_id(hwnd: int) -> int:
    """一番上の窓を持つプロセスの ID（取れる範囲で）。"""
    if not IS_WINDOWS or user32 is None or not hwnd:
        return 0
    pid = wintypes.DWORD(0)
    thread_id = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not thread_id:
        return 0
    return int(pid.value or 0)


def get_window_process_image_path(hwnd: int) -> Path | None:
    """hwnd を持つプロセスの実行ファイルのパス（取れる範囲で）。"""
    return _windows_process_image_path(get_window_process_id(hwnd))


def is_fh6_window_identity(hwnd: int) -> bool:
    """FH6 の題名の完全一致と、FH6 のプロセスの実行ファイル名の両方を求める。"""
    return is_fh6_window_title(get_window_title(hwnd)) and is_fh6_process_image_path(
        get_window_process_image_path(hwnd)
    )


def find_fh6_windows() -> list[tuple[int, str]]:
    """題名とプロセスの確認を通った、見えている一番上の窓を返す。"""
    if not IS_WINDOWS or user32 is None:
        return []

    found: list[tuple[int, str]] = []
    callback_type = WNDENUMPROC
    if callback_type is None:
        return []

    @callback_type
    def enum_proc(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = get_window_title(hwnd)
        if is_fh6_window_title(title) and is_fh6_process_image_path(
            get_window_process_image_path(hwnd)
        ):
            found.append((int(hwnd), title))
        return True

    user32.EnumWindows(enum_proc, 0)
    found.sort(key=lambda x: x[0])
    return found


def select_unique_fh6_window(windows: list[tuple[int, str]]) -> tuple[int, str]:
    """前面に表示する前に、題名が完全に一致する FH6 の候補が、ちょうど 1 つであることを求める。

    v0.0.28 は、題名の完全一致とプロセスの確認の決まりを保ち、さらに、
    正しい候補が 2 つ以上あるときは、任意の HWND を選ばない。選ぶと、
    キーを送る先があいまいになるため。
    """
    candidates = list(windows or [])
    if not candidates:
        raise RuntimeError(
            _("タイトルが「Forza Horizon 6」と完全一致し、所有プロセスが "
            "forzahorizon6.exe のウィンドウが見つかりません。\n"
            "FH6を起動し、「マイデザイン」画面を開いてから再実行してください。")
        )
    if len(candidates) != 1:
        raise RuntimeError(
            _("FH6のタイトルとプロセス条件に一致するウィンドウが複数見つかりました。\n"
            "誤送信防止のため、Bridgeは移動先を自動選択しません。\n"
            "FH6以外の同名ウィンドウを閉じてから再実行してください。")
        )
    return candidates[0]


def activate_fh6_window(hwnd: int) -> None:
    """取れる範囲で前面に表示する。呼び出し元は、SendInput の前に前面であることを確認すること。"""
    if not IS_WINDOWS or user32 is None or kernel32 is None:
        raise RuntimeError(_("FH6ウィンドウの切り替えはWindows上でのみ利用できます。"))
    if not hwnd:
        raise RuntimeError(_("FH6ウィンドウのハンドルが無効です。"))

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)

    current_tid = kernel32.GetCurrentThreadId()
    foreground = user32.GetForegroundWindow()
    foreground_tid = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    target_tid = user32.GetWindowThreadProcessId(hwnd, None)
    attached: list[int] = []

    try:
        # 前面の切り替えの制限は、入力の待ち行列を一時的につなぐと外しやすい。
        for tid in (foreground_tid, target_tid):
            if tid and tid != current_tid and tid not in attached:
                if user32.AttachThreadInput(current_tid, tid, True):
                    attached.append(tid)
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        for tid in reversed(attached):
            user32.AttachThreadInput(current_tid, tid, False)


def is_foreground_window(hwnd: int) -> bool:
    if not IS_WINDOWS or user32 is None:
        return False
    return int(user32.GetForegroundWindow() or 0) == int(hwnd)


def is_foreground_fh6_window(hwnd: int) -> bool:
    """前面の窓・題名の完全一致・持ち主のプロセスが、今も FH6 を指していること。"""
    return is_foreground_window(hwnd) and is_fh6_window_identity(hwnd)


def is_window_minimized(hwnd: int) -> bool:
    if not IS_WINDOWS or user32 is None or not hwnd:
        return False
    return bool(user32.IsIconic(hwnd))


def background_target_problem(hwnd: int) -> str:
    """前面に表示せずに送るときの、送る直前の確認。送ってよければ空文字、だめならメッセージを返す。

    ウィンドウが今も FH6（タイトルが完全一致し、forzahorizon6.exe のウィンドウ）であることと、最小化されていないことを確認する。
    前面かどうかは問わない。
    """
    if not is_fh6_window_identity(hwnd):
        return _("FH6のウィンドウであることを確認できなくなったため（タイトルやプロセスが異なる、またはウィンドウが閉じられた）、安全のためキーを送らずに中止しました。")
    if is_window_minimized(hwnd):
        return _("FH6が最小化されているため、キーを送らずに中止しました。\nFH6のウィンドウを元のサイズに戻してから（ほかのウィンドウの後ろにあってもかまいません）、もう一度実行してください。")
    return ""


def fh6_send_problem(hwnd: int, mode: str, foreground_message: str) -> str:
    """送り方ごとの、送る直前の確認。送ってよければ空文字、だめならメッセージを返す。

    前面に表示して送るときは、今までどおり前面・題名・プロセスを確認し、だめなら foreground_message を返す。
    """
    if mode == SEND_MODE_BACKGROUND:
        return background_target_problem(hwnd)
    if not is_foreground_fh6_window(hwnd):
        return foreground_message
    return ""

@dataclass(frozen=True)
class TargetPosition:
    slot: int
    column: int
    row: str  # U / D


@dataclass(frozen=True)
class MovePlan:
    target: TargetPosition
    last_slot: int
    last_column: int
    horizontal_key: str | None
    horizontal_presses: int
    vertical_key: str | None
    vertical_presses: int

    @property
    def total_presses(self) -> int:
        return self.horizontal_presses + self.vertical_presses


def slot_to_position(slot: int) -> TargetPosition:
    if slot < 1:
        raise ValueError(_("実スロット番号は1以上で指定してください。"))
    column = (slot + 1) // 2
    row = "U" if slot % 2 == 1 else "D"
    return TargetPosition(slot=slot, column=column, row=row)


def position_to_slot(column: int, row: str) -> int:
    if column < 1:
        raise ValueError(_("列番号は1以上で指定してください。"))
    row = row.upper()
    if row not in {"U", "D"}:
        raise ValueError(_("行は U または D で指定してください。"))
    return column * 2 - (1 if row == "U" else 0)


def format_last_position(slot: int) -> str:
    """実際のスロットの番号を、プレビューで使う FH6 の列・段の位置の形にする。

    slot_to_position() の薄い包みのままにして、画面のプレビューと
    移動の計算が、いつも同じスロットから位置への決まりを使うようにする。
    """
    position = slot_to_position(slot)
    return f"#{position.column:03d}{position.row}"


def running_as_packaged_executable() -> bool:
    """PyInstaller の形で固めたアプリと、Nuitka で作ったモジュールのとき True を返す。

    Nuitka は、意図して sys.frozen を付けない。説明されている実行時の
    目印は、モジュールの __compiled__ の属性。
    """
    return bool(getattr(sys, "frozen", False) or globals().get("__compiled__") is not None)


def _windows_process_image_path(pid: int) -> Path | None:
    """プロセスの実行ファイルのパスを、Windows の Unicode の API で読む。"""
    if os.name != "nt" or pid <= 0:
        return None

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    open_process = kernel32.OpenProcess
    open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    open_process.restype = wintypes.HANDLE

    query_image = kernel32.QueryFullProcessImageNameW
    query_image.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    query_image.restype = wintypes.BOOL

    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    handle = open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None

    try:
        capacity = 32768
        buffer = ctypes.create_unicode_buffer(capacity)
        size = wintypes.DWORD(capacity)
        if not query_image(handle, 0, buffer, ctypes.byref(size)):
            return None
        value = buffer.value.strip()
        return Path(value) if value else None
    finally:
        close_handle(handle)


def _windows_process_parent_map() -> dict[int, int]:
    """Windows の Unicode の Toolhelp のスナップショットから {pid: 親の pid} を返す。"""
    if os.name != "nt":
        return {}

    TH32CS_SNAPPROCESS = 0x00000002
    MAX_PATH = 260

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * MAX_PATH),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    snapshot_fn = kernel32.CreateToolhelp32Snapshot
    snapshot_fn.argtypes = [wintypes.DWORD, wintypes.DWORD]
    snapshot_fn.restype = wintypes.HANDLE

    first_fn = kernel32.Process32FirstW
    first_fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    first_fn.restype = wintypes.BOOL

    next_fn = kernel32.Process32NextW
    next_fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    next_fn.restype = wintypes.BOOL

    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    snapshot = snapshot_fn(TH32CS_SNAPPROCESS, 0)
    invalid_handle = ctypes.c_void_p(-1).value
    snapshot_value = ctypes.cast(snapshot, ctypes.c_void_p).value
    if snapshot_value == invalid_handle:
        return {}

    parents: dict[int, int] = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = bool(first_fn(snapshot, ctypes.byref(entry)))
        while ok:
            parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
            ok = bool(next_fn(snapshot, ctypes.byref(entry)))
    finally:
        close_handle(snapshot)

    return parents


def _windows_process_ancestry(max_depth: int = 8) -> list[dict[str, object]]:
    """Win32 のプロセスの API だけで、親のプロセスをたどった並びを返す。"""
    if os.name != "nt":
        return []

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcessId.restype = wintypes.DWORD

    parents = _windows_process_parent_map()
    pid = int(kernel32.GetCurrentProcessId())
    result: list[dict[str, object]] = []

    seen: set[int] = set()
    for _ in range(max(1, int(max_depth))):
        if pid in seen:
            break
        seen.add(pid)

        parent_pid = int(parents.get(pid, 0) or 0)
        if parent_pid <= 0 or parent_pid == pid:
            break

        image = _windows_process_image_path(parent_pid)
        result.append(
            {
                "pid": parent_pid,
                "image": str(image) if image is not None else "",
            }
        )
        pid = parent_pid

    return result


def _windows_find_packaged_executable_from_ancestry() -> Path | None:
    """親のプロセスをたどって、元の onefile の起動役の EXE を探す。"""
    wanted = PACKAGED_EXE_FILENAME.casefold()
    for item in _windows_process_ancestry():
        image_text = str(item.get("image", "") or "")
        if not image_text:
            continue
        image = Path(image_text)
        if image.name.casefold() == wanted:
            return image
    return None


def packaged_executable_path() -> Path:
    """元の配布の実行ファイルのパスを返す。

    正式の Windows 版は Nuitka の onefile を使う。展開された実行ファイルは、
    元の onefile の起動役の子になる。Win32 のプロセスの木をたどり、
    QueryFullProcessImageNameW を使って、元のパスを
    Windows から直に Unicode で取り戻す方を優先する（Nuitka・Python の argv やパスの
    変換に左右されない）。

    Nuitka に固有の値は、代わりの手段としてだけ使う。
    """
    ancestry_path = _windows_find_packaged_executable_from_ancestry()
    if ancestry_path is not None:
        return ancestry_path

    parent_pid_text = str(os.environ.get("NUITKA_ONEFILE_PARENT", "") or "").strip()
    if parent_pid_text:
        try:
            parent_path = _windows_process_image_path(int(parent_pid_text))
        except (TypeError, ValueError, OSError):
            parent_path = None
        if parent_path is not None and parent_path.name.casefold() == PACKAGED_EXE_FILENAME.casefold():
            return parent_path

    compiled = globals().get("__compiled__")
    containing_dir = getattr(compiled, "containing_dir", None) if compiled is not None else None
    if containing_dir:
        return Path(str(containing_dir)) / PACKAGED_EXE_FILENAME

    argv0 = str(sys.argv[0] if sys.argv else "").strip()
    if argv0:
        return Path(argv0).resolve()
    return Path(sys.executable).resolve()


def protocol_self_test_diagnostics() -> dict[str, object]:
    """連携の受け口のパスの、詳しい診断を返す（何も変えない）。"""
    compiled = globals().get("__compiled__")
    containing_dir = getattr(compiled, "containing_dir", None) if compiled is not None else None
    original_argv0 = getattr(compiled, "original_argv0", None) if compiled is not None else None

    ancestry = []
    try:
        ancestry = _windows_process_ancestry()
    except Exception as exc:
        ancestry = [{"error": f"{type(exc).__name__}: {exc}"}]

    parent_env = str(os.environ.get("NUITKA_ONEFILE_PARENT", "") or "")
    env_parent_image = ""
    if parent_env:
        try:
            env_image = _windows_process_image_path(int(parent_env))
            env_parent_image = str(env_image) if env_image is not None else ""
        except Exception as exc:
            env_parent_image = f"<error {type(exc).__name__}: {exc}>"

    try:
        packaged = str(packaged_executable_path())
    except Exception as exc:
        packaged = f"<error {type(exc).__name__}: {exc}>"

    return {
        "app_version": APP_VERSION,
        "os_name": os.name,
        "sys_executable": str(sys.executable),
        "argv0": str(sys.argv[0] if sys.argv else ""),
        "nuitka_onefile_parent": parent_env,
        "nuitka_parent_image": env_parent_image,
        "compiled_containing_dir": "" if containing_dir is None else str(containing_dir),
        "compiled_original_argv0": "" if original_argv0 is None else str(original_argv0),
        "process_ancestry": ancestry,
        "packaged_executable_path": packaged,
        "protocol_command": protocol_handler_command(),
    }


def protocol_handler_command() -> str:
    """この版の、利用者ごとの独自の URL の受け口の命令を返す。"""
    if running_as_packaged_executable():
        return f'"{packaged_executable_path()}" --uri "%1"'

    script = Path(__file__).resolve()
    return f'"{protocol_handler_python()}" "{script}" --uri "%1"'


PE_SUBSYSTEM_WINDOWS_GUI = 2


def windows_pe_subsystem(path: Path) -> int | None:
    """EXE の PE ヘッダーの subsystem（2 は窓のアプリ、3 はコンソール）。読めなければ None。"""
    try:
        with open(path, "rb") as handle:
            dos = handle.read(64)
            if len(dos) < 64 or dos[:2] != b"MZ":
                return None
            pe_offset = struct.unpack_from("<I", dos, 0x3C)[0]
            handle.seek(pe_offset)
            # PE の印（4）＋ COFF ヘッダー（20）の後が optional header。subsystem はその先頭から 68 バイト目
            # （PE32・PE32+ で同じ位置）。
            header = handle.read(24 + 70)
    except OSError:
        return None
    if len(header) < 24 + 70 or header[:4] != b"PE\0\0":
        return None
    return struct.unpack_from("<H", header, 24 + 68)[0]


def _python_candidates() -> list[Path]:
    """登録する Python の候補（先の物ほど良い）。

    venv の Scripts\\pythonw.exe は、本体の Python へ橋渡しする起動役で、uv が作った venv ではコンソールの
    プログラム（subsystem 3）になり、起動のたびにコンソールウィンドウが出る。Bridge は標準ライブラリ（と隣の
    src/viewer の部品）だけで動くので、本体の Python（sys._base_executable）の隣の pythonw.exe を先に選ぶ。
    """
    candidates: list[Path] = []
    for executable in (getattr(sys, "_base_executable", ""), sys.executable):
        if not executable:
            continue
        python_exe = Path(executable)
        candidates.append(python_exe.with_name("pythonw.exe"))
        candidates.append(python_exe)
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        # resolve しない：uv が入れた本体は版の小さい番号を含まない入口（cpython-3.14-…、ジャンクション）が
        # 本当の場所（cpython-3.14.7-…）を指していて、入口のまま登録すると、uv で本体を更新しても登録が切れない。
        candidate = Path(os.path.abspath(str(candidate)))
        key = os.path.normcase(str(candidate))
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


def protocol_handler_python() -> Path:
    """Python のまま動いているときに登録する Python。

    候補（_python_candidates）のうち、在って窓のアプリ（subsystem 2）の物を選ぶ。無ければ最初に在る物
    （登録の前の確認 ensure_protocol_handler_is_lasting で止める）。
    """
    existing = [candidate for candidate in _python_candidates() if candidate.is_file()]
    for candidate in existing:
        if windows_pe_subsystem(candidate) == PE_SUBSYSTEM_WINDOWS_GUI:
            return candidate
    if existing:
        return existing[0]
    return Path(sys.executable).resolve()


def _path_parts_casefold(path: Path) -> tuple[str, ...]:
    return tuple(part.casefold().rstrip("\\/") for part in Path(os.path.abspath(str(path))).parts)


def _path_is_under(path: Path, root: Path) -> bool:
    """path が root の下（root 自体を含む）にあるか。Windows に合わせて大文字・小文字を区別しない。"""
    parts = _path_parts_casefold(path)
    root_parts = _path_parts_casefold(root)
    return bool(root_parts) and parts[: len(root_parts)] == root_parts


def temporary_location_roots() -> list[tuple[str, Path]]:
    """消えることのある一時の場所の一覧（uv のキャッシュ・一時フォルダー）。

    - uv のキャッシュ（UV_CACHE_DIR、無ければ %LOCALAPPDATA%\\uv\\cache）：``uv run --with`` などが作る使い捨ての
      環境（builds-v0\\.tmp* など）が入り、uv が使い終わりに消す・``uv cache clean`` で消える。
      uv が入れた Python 本体（%APPDATA%\\uv\\python）と uv tool の環境（%APPDATA%\\uv\\tools）はキャッシュの外なので含めない。
    - 一時フォルダー（%TEMP%・%TMP%・tempfile.gettempdir()）：pip の build isolation の環境（pip-build-env-*）などが入る。
    """
    roots: list[tuple[str, Path]] = []
    uv_cache = os.environ.get("UV_CACHE_DIR", "").strip()
    if uv_cache:
        roots.append(("uv-cache", Path(uv_cache)))
    local_appdata = os.environ.get("LOCALAPPDATA", "").strip()
    if local_appdata:
        roots.append(("uv-cache", Path(local_appdata) / "uv" / "cache"))
    for name in ("TEMP", "TMP"):
        value = os.environ.get(name, "").strip()
        if value:
            roots.append(("temp", Path(value)))
    try:
        roots.append(("temp", Path(tempfile.gettempdir())))
    except Exception:
        pass
    unique: list[tuple[str, Path]] = []
    seen: set[tuple[str, ...]] = set()
    for kind, root in roots:
        key = _path_parts_casefold(root)
        if key and key not in seen:
            seen.add(key)
            unique.append((kind, root))
    return unique


def temporary_python_location(python_exe: Path) -> str:
    """python_exe が一時の場所にあれば、その場所の種類（uv-cache・temp・pip-build-env）を返す。残る場所なら空。

    実体の場所（resolve）と、見かけの場所の両方で調べる（ジャンクション越しでも見逃さない）。
    """
    candidates = [Path(python_exe)]
    try:
        candidates.append(Path(python_exe).resolve())
    except OSError:
        pass
    for candidate in candidates:
        parts = _path_parts_casefold(candidate)
        # 環境変数を変えて動かしていても、uv のキャッシュの形（…\uv\cache\…）と pip の build 環境の名前で分かるようにする
        for index in range(len(parts) - 1):
            if parts[index] == "uv" and parts[index + 1] == "cache":
                return "uv-cache"
        if any(part.startswith("pip-build-env-") for part in parts):
            return "pip-build-env"
        for kind, root in temporary_location_roots():
            if _path_is_under(candidate, root):
                return kind
    return ""


class TemporaryPythonError(RuntimeError):
    """一時の場所の Python で動いているため、連携を登録できない。"""


class ConsolePythonError(RuntimeError):
    """登録する Python が窓のアプリ（subsystem 2）でないため、連携を登録できない。"""


def ensure_protocol_handler_is_lasting() -> None:
    """登録する起動の命令が、コンソールウィンドウを出さず、Bridge を閉じた後も残る物か確認する。

    EXE（Nuitka など）は EXE の場所を登録するので調べない。Python のまま動いているときだけ、登録する Python が
    (1) 窓のアプリ（PE の subsystem 2）であること（違えば ConsolePythonError）、
    (2) 一時の場所（uv のキャッシュ・一時フォルダー）に無いこと（あれば TemporaryPythonError）を確認する。
    """
    if running_as_packaged_executable():
        return
    python_exe = protocol_handler_python()
    if windows_pe_subsystem(python_exe) != PE_SUBSYSTEM_WINDOWS_GUI:
        raise ConsolePythonError(
            _("登録する Python が GUI 用の pythonw.exe ではないため、連携を登録できません（Organizer から移動するたびにコンソールウィンドウが表示されます）。\n"
              "Python: {0}\n"
              "pythonw.exe のある Python（python.org などからインストールした本体）か、EXE から登録してください。").format(python_exe)
        )
    if temporary_python_location(python_exe):
        raise TemporaryPythonError(
            _("この Bridge は一時的な場所の Python で動いているため、連携を登録できません（この Python は Bridge を閉じると消えることがあり、Organizer からの移動が動かなくなります）。\n"
              "Python: {0}\n"
              ".venv など残る場所の Python か、EXE から登録してください。").format(python_exe)
        )


def protocol_root_for_scheme(scheme: str) -> str:
    return rf"Software\Classes\{scheme}"


def read_registered_protocol_command(scheme: str = PROTOCOL_SCHEME) -> str:
    if not IS_WINDOWS or winreg is None:
        return ""
    try:
        root = protocol_root_for_scheme(scheme)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root + r"\shell\open\command") as key:
            value, _ = winreg.QueryValueEx(key, None)
            return str(value or "")
    except OSError:
        return ""


def protocol_command_looks_like_our_legacy_tool(command: str) -> bool:
    """旧スキームを削除してよいのは、当ツール系列を指している場合だけです。"""
    text = str(command or "").casefold()
    if not text:
        return False
    markers = (
        "navigator-bridge-for-fh6",
        "fh6-my-designs-navigator",
    )
    return any(marker in text for marker in markers)


def protocol_is_registered_for_this_build() -> bool:
    actual = read_registered_protocol_command().strip()
    expected = protocol_handler_command().strip()
    return bool(actual and actual.casefold() == expected.casefold())


def execution_format_label() -> str:
    """今の起動の形を表す、画面向けの短い表示を返す。"""
    return "Windows EXE" if running_as_packaged_executable() else "Python"


def protocol_registration_target_display(command: str) -> str:
    """登録された受け口の命令から、Bridge のファイルの場所を取り出す。"""
    text = str(command or "").strip()
    if not text:
        return _("未登録")

    quoted = re.findall(r'"([^"]+)"', text)

    # 実際の Bridge のファイルを優先する。Python のままのときは、pythonw.exe が先で
    # Bridge の .py が 2 つ目なので、argv[0] をそのまま見せると誤解を招く。
    for candidate in quoted:
        lowered = candidate.casefold()
        if "navigator-bridge-for-fh6" in lowered and lowered.endswith((".exe", ".py")):
            return candidate

    # 無ければ、最初の引用符の中の実行ファイル・パス、その次は命令そのものを使う。
    if quoted:
        return quoted[0]
    return text


def _cli_write(text: str) -> None:
    """標準出力へ 1 行書く（窓だけの EXE で標準出力が無いときは書かない）。"""
    stream = sys.stdout
    if stream is None:
        return
    try:
        stream.write(text + "\n")
        stream.flush()
    except Exception:
        pass


def run_integration_command(unregister: bool) -> int:
    """Organizer 連携の登録・解除だけを行い、結果を標準出力に書く（窓は出さない。成功は 0、失敗は 1。2026-11-21）。

    Organizer の「まとめて登録・解除」が、この Bridge を --register-integration / --unregister-integration で動かす。
    登録の中身は、画面の「連携を登録」「解除」と同じ（register_protocol・unregister_protocol）。
    """
    try:
        if unregister:
            unregister_protocol()
            _cli_write(f"unregistered: {PROTOCOL_SCHEME}://")
        else:
            register_protocol()
            _cli_write(f"registered: {PROTOCOL_SCHEME}://")
            _cli_write(f"command: {protocol_handler_command()}")
        return 0
    except Exception as exc:  # noqa: BLE001  失敗は理由を書いて 1 を返す
        # Organizer は「error」を含む最後の行を結果として見せるので、理由を 1 行にまとめる
        _cli_write("error: " + " ".join(line.strip() for line in str(exc).splitlines() if line.strip()))
        return 1


def register_protocol() -> None:
    if not IS_WINDOWS or winreg is None:
        raise RuntimeError(_("Organizer連携の登録はWindows専用です。"))
    # 一時の場所の Python を登録すると、その Python が消えた後は Organizer からの移動が動かない（画面の「連携を登録」と
    # --register-integration の両方がここを通る）。
    ensure_protocol_handler_is_lasting()
    command = protocol_handler_command()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PROTOCOL_ROOT) as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, f"URL:{APP_NAME} Protocol")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PROTOCOL_ROOT + r"\shell\open\command") as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, command)

    # 開発中の旧スキームは、当ツール系列を指していると確認できた場合だけ削除します。
    for legacy_scheme in LEGACY_PROTOCOL_SCHEMES:
        legacy_command = read_registered_protocol_command(legacy_scheme)
        if protocol_command_looks_like_our_legacy_tool(legacy_command):
            _delete_registry_tree(winreg.HKEY_CURRENT_USER, protocol_root_for_scheme(legacy_scheme))


def _delete_registry_tree(root, subkey: str) -> None:
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            children = []
            index = 0
            while True:
                try:
                    children.append(winreg.EnumKey(key, index))
                    index += 1
                except OSError:
                    break
        for child in children:
            _delete_registry_tree(root, subkey + "\\" + child)
        winreg.DeleteKey(root, subkey)
    except FileNotFoundError:
        return


def unregister_protocol() -> None:
    if not IS_WINDOWS or winreg is None:
        raise RuntimeError(_("Organizer連携の解除はWindows専用です。"))
    _delete_registry_tree(winreg.HKEY_CURRENT_USER, PROTOCOL_ROOT)
    for legacy_scheme in LEGACY_PROTOCOL_SCHEMES:
        legacy_command = read_registered_protocol_command(legacy_scheme)
        if protocol_command_looks_like_our_legacy_tool(legacy_command):
            _delete_registry_tree(winreg.HKEY_CURRENT_USER, protocol_root_for_scheme(legacy_scheme))


def apply_protocol_uri(args: argparse.Namespace) -> argparse.Namespace:
    uri = str(getattr(args, "uri", "") or "").strip()
    if not uri:
        return args
    parsed = urllib.parse.urlparse(uri)
    if parsed.scheme.casefold() != PROTOCOL_SCHEME:
        raise ValueError(_("未対応の連携URIです: {0}").format(parsed.scheme or _('schemeなし')))
    action = (parsed.netloc or parsed.path.lstrip("/")).casefold()
    if action not in {"move", "open", "settings"}:
        raise ValueError(_("未対応の連携操作です: {0}").format(action or _('なし')))
    args.protocol_action = action
    query = urllib.parse.parse_qs(parsed.query)
    target = (query.get("target") or [""])[0].strip()
    last_slot_raw = (query.get("last_slot") or query.get("last-slot") or [""])[0].strip()
    if target:
        args.target = target
    if last_slot_raw:
        args.last_slot = int(normalize_ascii_digits(last_slot_raw))
    # 行き先のペイントのフォルダーの名前（着いた後の確認に使う。決まった形でなければ使わない）
    args.livery = normalize_livery_id((query.get("livery") or [""])[0])
    # 画面の種類（my-designs・vinyl-groups）。vinyl-groups は Viewer のバイナルグループの道具から届く
    screen_raw = (query.get("screen") or [""])[0].strip().casefold()
    if screen_raw and screen_raw not in SCREEN_PROFILES:
        raise ValueError(_("未対応の画面の種類です: {0}").format(screen_raw))
    args.screen = screen_raw or MY_DESIGNS_SCREEN.key
    # 行き先のバイナルグループのフォルダーの名前（決まった形でなければ使わない）
    args.group = normalize_group_id((query.get("group") or [""])[0]) if args.screen == VINYL_GROUPS_SCREEN.key else ""
    timing_fields = {
        "interval_ms": ("interval_ms", "interval-ms"),
        "switch_delay_ms": ("switch_delay_ms", "switch-delay-ms"),
        "turn_delay_ms": ("turn_delay_ms", "turn-delay-ms"),
        "wrap_delay_ms": ("wrap_delay_ms", "wrap-delay-ms"),
        "reset_esc_delay_ms": ("reset_esc_delay_ms", "reset-esc-delay-ms"),
        "reset_ret_delay_ms": ("reset_ret_delay_ms", "reset-ret-delay-ms"),
    }
    for attr, keys in timing_fields.items():
        raw = ""
        for key in keys:
            raw = (query.get(key) or [""])[0].strip()
            if raw:
                break
        if raw:
            setattr(args, attr, float(normalize_ascii_digits(raw)))

    auto_raw = (query.get("autostart") or query.get("auto") or ["0"])[0].strip().casefold()
    args.autostart = auto_raw in {"1", "true", "yes", "on"}
    reset_raw = (query.get("reset_origin") or query.get("reset-origin") or ["0"])[0].strip().casefold()
    args.reset_origin = reset_raw in {"1", "true", "yes", "on"}
    args.from_protocol = True

    # URI は、意図して、位置・時間と、決まった ESC → RETURN の始めの位置へ戻す並びを使うかどうかと、
    # 画面の種類と、行き先のペイント・バイナルグループのフォルダー名（読むだけの確認に使う）だけを受け付ける。
    # キー・キーのコード・キーの並びを渡す項目は無い。
    # 移動の計画は、左・右・下のキーだけになる（上キーは、その場から移動する設定で画面を読んだときだけ、Bridge が決める）。
    return args



def navigator_local_data_dir() -> Path:
    """同じ PC の中で起動中の Bridge へ依頼を渡すためだけに使う、利用者ごとの書き込めるフォルダー。"""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "Navigator-Bridge-for-FH6"
    return Path.home() / ".navigator-bridge-for-fh6"


def ipc_queue_dir() -> Path:
    return navigator_local_data_dir() / IPC_DIR_NAME


def clear_stale_ipc_commands(max_age_s: float = 60.0) -> None:
    """本当に古い受け渡しのファイルだけを消し、入れたばかりの依頼は失わない。"""
    queue = ipc_queue_dir()
    now = time.time()
    try:
        queue.mkdir(parents=True, exist_ok=True)
        for path in queue.glob(f"{IPC_COMMAND_PREFIX}*.json"):
            try:
                age = now - path.stat().st_mtime
                if age >= max_age_s:
                    path.unlink()
            except OSError:
                pass
    except OSError:
        pass


def _args_to_ipc_payload(args: argparse.Namespace) -> dict:
    has_move = bool(str(getattr(args, "target", "") or "").strip()) or bool(getattr(args, "autostart", False))
    return {
        "action": "check" if getattr(args, "check_all", False) else "move" if has_move else "activate",
        "target": str(getattr(args, "target", "") or ""),
        "last_slot": getattr(args, "last_slot", None),
        "livery": normalize_livery_id(getattr(args, "livery", "")),
        "screen": screen_profile(getattr(args, "screen", "")).key,
        "group": normalize_group_id(getattr(args, "group", "")),
        "interval_ms": float(getattr(args, "interval_ms", 50.0)),
        "switch_delay_ms": float(getattr(args, "switch_delay_ms", 500.0)),
        "turn_delay_ms": float(getattr(args, "turn_delay_ms", 200.0)),
        "wrap_delay_ms": float(getattr(args, "wrap_delay_ms", 400.0)),
        "reset_origin": bool(getattr(args, "reset_origin", False)),
        "reset_esc_delay_ms": float(getattr(args, "reset_esc_delay_ms", 500.0)),
        "reset_ret_delay_ms": float(getattr(args, "reset_ret_delay_ms", SHARED_MOVE_SETTINGS_DEFAULTS["reset_ret_delay_ms"])),
        "autostart": bool(getattr(args, "autostart", False)),
        "created_at": time.time(),
    }


def enqueue_ipc_command(args: argparse.Namespace) -> Path:
    queue = ipc_queue_dir()
    queue.mkdir(parents=True, exist_ok=True)
    target = queue / f"{IPC_COMMAND_PREFIX}{time.time_ns()}-{uuid.uuid4().hex}.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(_args_to_ipc_payload(args), ensure_ascii=False), encoding="utf-8")
    temp.replace(target)
    return target


def acquire_single_instance_mutex():
    """(handle, already_exists) を返す。Windows だけで、ほかでは何もしない。"""
    if not IS_WINDOWS:
        return None, False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, SINGLE_INSTANCE_MUTEX)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    # ERROR_ALREADY_EXISTS = 183。use_last_error=True なので、ctypes が最後のエラーの値を取っておく。
    already_exists = ctypes.get_last_error() == 183
    return handle, already_exists


def close_mutex_handle(handle) -> None:
    if not IS_WINDOWS or not handle:
        return
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle(handle)

def normalize_ascii_digits(text: str) -> str:
    # 全角数字・全角#も入力しやすいようASCIIへ寄せる。
    trans = str.maketrans("０１２３４５６７８９＃ｕｄＵＤ", "0123456789#udUD")
    return text.translate(trans)


def parse_target(text: str) -> TargetPosition:
    s = normalize_ascii_digits(text).strip().upper()
    s = re.sub(r"\s+", "", s)
    if not s:
        raise ValueError(_("移動先を入力してください。"))

    # 537 / #537 = 実スロット番号
    m = re.fullmatch(r"#?(\d+)", s)
    if m:
        return slot_to_position(int(m.group(1)))

    # 269U / #269D = FH6位置
    m = re.fullmatch(r"#?(\d+)([UD])", s)
    if m:
        column = int(m.group(1))
        row = m.group(2)
        slot = position_to_slot(column, row)
        return TargetPosition(slot=slot, column=column, row=row)

    raise ValueError(_("移動先は 537 / #537 / 269U / #269D の形式で入力してください。"))


def build_plan(target_text: str, last_slot: int) -> MovePlan:
    if not 1 <= last_slot <= 1000:
        raise ValueError(_("最終実スロット番号は 1～1000 の範囲で指定してください。"))

    target = parse_target(target_text)
    if target.slot > last_slot:
        raise ValueError(
            _("移動先 #{0} / #{1:03d}{2} は、最終実スロット #{3} を超えています。").format(target.slot, target.column, target.row, last_slot)
        )

    last_column = (last_slot + 1) // 2

    # 開始位置は 001U。
    # 右方向: 001 -> 002 -> ... -> target
    right_presses = target.column - 1

    # 左方向: 001 -> 最終列（1回）-> ... -> target
    # target が001列なら移動不要なので0。
    left_presses = 0 if target.column == 1 else (last_column - target.column + 1)

    if right_presses <= left_presses:
        horizontal_key = "RIGHT" if right_presses else None
        horizontal_presses = right_presses
    else:
        horizontal_key = "LEFT"
        horizontal_presses = left_presses

    # 起点がUなのでDだけ1回下へ。
    vertical_key = "DOWN" if target.row == "D" else None
    vertical_presses = 1 if target.row == "D" else 0

    return MovePlan(
        target=target,
        last_slot=last_slot,
        last_column=last_column,
        horizontal_key=horizontal_key,
        horizontal_presses=horizontal_presses,
        vertical_key=vertical_key,
        vertical_presses=vertical_presses,
    )


def key_name_to_vk(name: str, *, allow_up: bool = False) -> int:
    """はっきり許した FH6 の移動のキー（左・右・下）だけを対応させる。

    上キーは、allow_up=True のとき（その場から移動する設定で、画面で下の段にいると読めたとき）だけ対応させる。
    """
    key = str(name or "").upper()
    if key == "UP" and allow_up:
        return VK_UP
    if key not in ALLOWED_MOVEMENT_KEY_NAMES:
        raise ValueError(_("安全境界により移動キーとして送信できません: {0}").format(key or _('未指定')))
    return {
        "LEFT": VK_LEFT,
        "RIGHT": VK_RIGHT,
        "DOWN": VK_DOWN,
    }[key]


def _send_allowed_vk(vk: int) -> None:
    """中で許した 6 つの仮想キーだけを送る、低い段の送り手。"""
    if vk not in ALLOWED_INTERNAL_SEND_VKS:
        raise ValueError(_("安全境界により送信できない仮想キーです: 0x{0:02X}").format(int(vk)))
    if not IS_WINDOWS or user32 is None:
        raise RuntimeError(_("キー送信はWindows上でのみ利用できます。"))

    expected_input_size = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    actual_input_size = ctypes.sizeof(INPUT)
    if actual_input_size != expected_input_size:
        raise RuntimeError(
            _("内部エラー: INPUT構造体サイズが不正です ({0} bytes / expected {1} bytes)。").format(actual_input_size, expected_input_size)
        )

    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    if not scan:
        raise RuntimeError(_("仮想キー 0x{0:02X} のスキャンコードを取得できませんでした。").format(vk))

    extended = KEYEVENTF_EXTENDEDKEY if vk in ALLOWED_MOVEMENT_VKS else 0
    down = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(
            wVk=0,
            wScan=scan,
            dwFlags=KEYEVENTF_SCANCODE | extended,
            time=0,
            dwExtraInfo=0,
        ),
    )
    up = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(
            wVk=0,
            wScan=scan,
            dwFlags=KEYEVENTF_SCANCODE | extended | KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=0,
        ),
    )

    inputs = (INPUT * 2)(down, up)
    ctypes.set_last_error(0)
    sent = user32.SendInput(2, inputs, ctypes.sizeof(INPUT))
    if sent != 2:
        err = ctypes.get_last_error()
        if err:
            raise ctypes.WinError(err)
        raise RuntimeError(_("SendInput が {0}/2 イベントしか送信できませんでした。").format(sent))


def build_key_lparam(vk: int, scan: int, *, keyup: bool) -> int:
    """WM_KEYDOWN・WM_KEYUP の lParam を組み立てる。

    ビット 0〜15：繰り返しの回数（1）、ビット 16〜23：スキャンコード、
    ビット 24：拡張キー（矢印キーだけ立てる。ESC・RET は立てない）、
    ビット 30：前の状態（離すときは 1）、ビット 31：押す・離す（離すときは 1）。
    """
    value = 1 | ((int(scan) & 0xFF) << 16)
    if vk in ALLOWED_MOVEMENT_VKS:
        value |= 1 << 24
    if keyup:
        value |= (1 << 30) | (1 << 31)
    return value


def _lparam_value(value: int) -> int:
    """LPARAM（符号付き・ポインターの幅）に入る形にする（32 ビットではビット 31 が符号になる）。"""
    if ctypes.sizeof(ctypes.c_void_p) == 4 and value >= 1 << 31:
        return value - (1 << 32)
    return value


def _post_allowed_vk(hwnd: int, vk: int, *, hold_s: float = POST_KEY_HOLD_S) -> None:
    """許可した 6 つの仮想キーだけを、FH6 のウィンドウへ PostMessage で送る（前面に表示しない送り方）。

    WM_KEYDOWN を送った後は、途中で何があっても WM_KEYUP も送る（押したままにしない）。
    """
    if vk not in ALLOWED_INTERNAL_SEND_VKS:
        raise ValueError(_("安全境界により送信できない仮想キーです: 0x{0:02X}").format(int(vk)))
    if not IS_WINDOWS or user32 is None:
        raise RuntimeError(_("キー送信はWindows上でのみ利用できます。"))
    if not hwnd:
        raise RuntimeError(_("FH6ウィンドウのハンドルが無効です。"))
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    if not scan:
        raise RuntimeError(_("仮想キー 0x{0:02X} のスキャンコードを取得できませんでした。").format(vk))
    ctypes.set_last_error(0)
    if not user32.PostMessageW(hwnd, WM_KEYDOWN, vk, _lparam_value(build_key_lparam(vk, scan, keyup=False))):
        err = ctypes.get_last_error()
        raise ctypes.WinError(err) if err else RuntimeError(_("FH6のウィンドウへキーを送れませんでした。"))
    try:
        if hold_s > 0:
            time.sleep(hold_s)
    finally:
        ctypes.set_last_error(0)
        if not user32.PostMessageW(hwnd, WM_KEYUP, vk, _lparam_value(build_key_lparam(vk, scan, keyup=True))):
            err = ctypes.get_last_error()
            raise ctypes.WinError(err) if err else RuntimeError(_("FH6のウィンドウへキーを送れませんでした。"))


def key_gap_s(interval_s: float, mode: str) -> float:
    """設定のキー間隔から、1 つのキーを送り終えた後に待つ時間を求める。

    前面に表示せずに送るときは、押している時間（POST_KEY_HOLD_S）もキー間隔に含める。
    """
    if mode != SEND_MODE_BACKGROUND:
        return interval_s
    return min(interval_s, max(POST_KEY_GAP_MIN_S, interval_s - POST_KEY_HOLD_S))


def send_movement_key(vk: int) -> None:
    """位置の移動のキーとして、左・右・下（と、その場から移動するときの上）だけを送る。"""
    if vk not in ALLOWED_MOVEMENT_VKS:
        raise ValueError(_("安全境界により移動キーとして送信できません: 0x{0:02X}").format(int(vk)))
    _send_allowed_vk(vk)


def send_fh6_movement_key(hwnd: int, vk: int, mode: str = LEGACY_SEND_MODE) -> None:
    """送る直前に FH6 を確認し直してから、移動のキーを 1 つ送る。

    前面に表示して送るとき：前面・題名の完全一致・FH6 のプロセスを確認して SendInput。
    前面に表示せずに送るとき：題名の完全一致・FH6 のプロセス・最小化されていないことを確認して PostMessage。
    """
    if mode == SEND_MODE_BACKGROUND:
        if vk not in ALLOWED_MOVEMENT_VKS:
            raise ValueError(_("安全境界により移動キーとして送信できません: 0x{0:02X}").format(int(vk)))
        problem = background_target_problem(hwnd)
        if problem:
            raise RuntimeError(problem)
        _post_allowed_vk(hwnd, vk)
        return
    if not is_foreground_fh6_window(hwnd):
        raise RuntimeError(
            _("FH6として前面確認できないため、安全のため移動キーを送信しません。")
        )
    send_movement_key(vk)


def send_origin_reset_step(step: str, hwnd: int = 0, mode: str = LEGACY_SEND_MODE) -> None:
    """決まった ESC → RETURN の始めの位置へ戻す並びを、ちょうど 1 歩だけ送る。

    前面に表示せずに送るときは、送る直前に FH6 のウィンドウを確認し直してから、そのウィンドウへ送る。
    """
    key = str(step or "").upper()
    mapping = {"ESC": VK_ESCAPE, "RET": VK_RETURN}
    if key not in mapping:
        raise ValueError(_("安全境界により初期位置リセットでは送信できないキーです: {0}").format(key or _('未指定')))
    if mode == SEND_MODE_BACKGROUND:
        problem = background_target_problem(hwnd)
        if problem:
            raise RuntimeError(problem)
        _post_allowed_vk(hwnd, mapping[key])
        return
    _send_allowed_vk(mapping[key])


# =====================================================================
# 画面を見て待つ・着いた位置を確認する
# =====================================================================
# 移動を正確にするための、読むだけの補助です。FH6 のメモリ・ファイルには触れません。
#   (1) マイデザインを開き直した後、決まった時間ではなく、選択の黄色の枠が出て落ち着くまで待つ。
#   (2) 移動の後、選択枠の題名・日付を文字の読み取りで読み、行き先のペイントと比べる。
#       違っていたら、差の分だけ左・右・下を送り直す（2 回まで）。
#   (3) 「その場から移動する」が入なら、移動の前に今の選択を読んで並びの位置を特定し、差の分だけ送る
#       （開き直さない）。下の段から上の段へは上キーを 1 回。読めないときは (1) の道に戻る。
# 画面をキャプチャできない・枠が見つからない・文字を読めないときは、決まった待ち・確認なしの動きに戻ります。
#
# 【撮る範囲の決め方】
# FH6 の「マイデザイン」は、選んだペイントがいつも左端の列（上段か下段）に来るように並びが流れます
# （先頭でも、途中でも、最後のペイントでも同じ）。そのため、撮るのは左端の列の辺りだけです。
# 位置は、中身 1600×913 の窓で測った値を基準にします：
#   選択枠（黄色の外形）は 283×283 の正方形。上段は x 317〜599・y 221〜503、下段は 276 下。
# 枠が正方形なので、画面の部品は縦横同じ倍率で拡大されると見なし、16:9（1600×900）の箱を窓の中央に
# 置いた倍率（幅÷1600 と 高さ÷900 の小さい方）で位置を決めます。4K の全画面（3840×2160）は倍率 2.4 です。
# 16:9 から外れた窓は、箱が中央にある場合と、左（上）に寄っている場合の両方を試します。
# どの場合も、枠の大きさの 12% の余白を付けて撮り、その中で枠を探すので、数ピクセルの差は吸収します。
SCREEN_REF_WIDTH = 1600.0
SCREEN_REF_HEIGHT = 900.0
SCREEN_REF_FRAME_LEFT = 317.0
# 913 の高さで測った y 221 から、上下の余り（13 の半分）を引いた値
SCREEN_REF_FRAME_TOP = 214.5
SCREEN_REF_FRAME_SIZE = 283.0
SCREEN_REF_ROW_PITCH = 276.0
SCREEN_FRAME_MARGIN_RATIO = 0.12
# 題名・作成者の帯（枠の上から 22%）と、日付の帯（枠の下から 12%）
SCREEN_TITLE_BAND_RATIO = 0.22
SCREEN_DATE_BAND_RATIO = 0.12
SCREEN_FRAME_INSET_RATIO = 0.016
# 待ち方
SCREEN_POLL_S = 0.04
SCREEN_STABLE_COUNT = 3
SCREEN_WAIT_TIMEOUT_S = 5.0
SCREEN_READY_EXTRA_S = 0.15
SCREEN_SETTLE_TIMEOUT_S = 2.0
# 最後のキーの後、並びの流れが始まる・終わるのを待ってから見始める
VERIFY_SETTLE_DELAY_S = 0.25
# 行き先と違う位置に見えたとき、送り直す前に、もう一度読むまでの待ち
VERIFY_RECHECK_DELAY_S = 0.6
# 画面を見られないときの、RET の後の待ちの下限（実測で、枠が出るまで 1.17〜1.32 秒かかった）
SCREEN_FALLBACK_RET_DELAY_S = 1.5
# 補正
VERIFY_MAX_CORRECTIONS = 2
# その場から移動するとき、選択枠の文字を読めなければ、少し待って読み直す（始めの 1 回を含む回数）
INPLACE_READ_ATTEMPTS = 3
INPLACE_READ_RETRY_DELAY_S = 0.3
# その場から移動するとき、最初のキーで画面が動いたかを見る時間。FH6 でペイントを 1 つ削除した直後は、選択枠が出ていても
# 方向キーを受け付けないことがある。左右は 1 回だけ送り直し、それでも動かなければ、開き直す道へ戻る
FIRST_KEY_TIMEOUT_S = 0.5
FIRST_KEY_CHANGED_SHARE = 0.01  # 選択枠の中の画素のうち、この割合が変われば動いたとする
VERIFY_MAX_CORRECTION_COLUMNS = 60
# 同じ題名・日付の枠（取り直した物）を「同じ点」と見なす幅
LOCATE_TIE_MARGIN = 0.05
OCR_TARGET_WIDTH = 1400
OCR_MAX_SCALE = 5.0
OCR_READ_TIMEOUT_S = 4.0
OCR_START_TIMEOUT_S = 8.0
LIVERY_DIR_RE = re.compile(r"^Livery_(\d{4})_(\d{14})$", re.IGNORECASE)
GROUP_DIR_RE = re.compile(r"^LayerGroup_[0-9A-Za-z-]{1,80}$")
GROUP_DATA_FILE = "C_group"


@dataclass(frozen=True)
class FrameColor:
    """選択枠の色の決まり（R・G は下限と上限、B は上限。0〜255）。"""
    red_min: int
    green_min: int
    blue_max: int
    red_max: int = 255

    def tables(self) -> tuple[bytes, bytes, bytes]:
        red = bytes(1 if self.red_min < value <= self.red_max else 0 for value in range(256))
        green = bytes(1 if value > self.green_min else 0 for value in range(256))
        blue = bytes(1 if value < self.blue_max else 0 for value in range(256))
        return red, green, blue


@dataclass(frozen=True)
class ScreenProfile:
    """FH6 の 1 つの画面（マイデザイン・マイバイナルグループ）の、読み取りの決まり。

    位置は、中身 1600×900 の窓での値（ピクセル）。ほかの大きさの窓は、倍率を掛けて使います。
    """
    key: str
    ref_frame_left: float
    ref_frame_top: float
    ref_frame_size: float
    ref_row_pitch: float
    title_band_ratio: float  # 題名・作成者の帯（枠の上から）
    date_band_ratio: float  # 日付の帯（枠の下から）。0 なら日付の帯は無い
    frame_color: FrameColor
    # 画面で確認できないときに、キーを 1 つも送らずに止めるか（False ならマイデザインと同じく、決まった待ちで続ける）
    require_screen: bool
    # 開き直した（ESC → RET）後に、選択が #1 かを文字で確認するか
    confirm_origin_text: bool
    # 「その場から移動する」を使えるか（画面で読んだ今の位置から、差の分だけ送る）
    allow_inplace: bool = False


MY_DESIGNS_SCREEN = ScreenProfile(
    key="my-designs",
    ref_frame_left=SCREEN_REF_FRAME_LEFT,
    ref_frame_top=SCREEN_REF_FRAME_TOP,
    ref_frame_size=SCREEN_REF_FRAME_SIZE,
    ref_row_pitch=SCREEN_REF_ROW_PITCH,
    title_band_ratio=SCREEN_TITLE_BAND_RATIO,
    date_band_ratio=SCREEN_DATE_BAND_RATIO,
    # 黄色（R>200・G>200・B<90）
    frame_color=FrameColor(red_min=200, green_min=200, blue_max=90),
    require_screen=False,
    confirm_origin_text=False,
    allow_inplace=True,
)

# ---------------------------------------------------------------------
# マイバイナルグループの画面の値（合わせる値はここだけ）
# ---------------------------------------------------------------------
# 画面の作り：左上に「マイバイナルグループ」、左の端に作成者の欄、1 列に上・下の 2 枠。
# 各枠は灰色の題名の帯と暗い背景の縮小画像、選んだ枠は黄緑の太い枠。枠の位置・大きさはマイデザインと
# 同じ部品なので、同じ値を使う。枠の色は黄色と黄緑の両方を拾える幅にしてある（R 120〜255・G>180・B<110）。
# 合わせ方：本物の画面を撮り、tool の測りで枠の左上・大きさ・段の間・題名の帯の高さ・枠の色を読み、下の値を替える。
VINYL_GROUPS_SCREEN = ScreenProfile(
    key="vinyl-groups",
    ref_frame_left=317.0,  # 要合わせ
    ref_frame_top=214.5,  # 要合わせ
    ref_frame_size=283.0,  # 要合わせ
    ref_row_pitch=276.0,  # 要合わせ
    title_band_ratio=0.22,  # 要合わせ（灰色の題名の帯の高さ）
    date_band_ratio=0.0,  # 要合わせ（画面の枠に日付が無いので、帯は読まない）
    frame_color=FrameColor(red_min=120, green_min=180, blue_max=110),  # 要合わせ（黄緑）
    # 画面で枠を確認できないときは、違うバイナルグループの上で止まらないよう、キーを送らない
    require_screen=True,
    # 開き直した後は #1 へ戻る。題名を読む段は待ちが延びるので行わない。
    # 戻らない作りに変わったときは True にすると、題名で確認し、#1 でなければ移動のキーを送らずに止める。
    confirm_origin_text=False,
    # 読み取りの値がまだ本物の画面で合わせる前で、枠に日付も無いため、その場からの移動には使わない（いつも開き直す）
    allow_inplace=False,
)
SCREEN_PROFILES = {profile.key: profile for profile in (MY_DESIGNS_SCREEN, VINYL_GROUPS_SCREEN)}


def screen_profile(key: object) -> ScreenProfile:
    """URI・受け渡しの screen の値から、画面の決まりを返します。無い・知らない値はマイデザイン。"""
    return SCREEN_PROFILES.get(str(key or "").strip().casefold(), MY_DESIGNS_SCREEN)


_YELLOW_HIGH_TABLE = bytes(1 if value > 200 else 0 for value in range(256))
_YELLOW_LOW_TABLE = bytes(1 if value < 90 else 0 for value in range(256))
_LIGHT_TABLE = bytes(1 if value >= 128 else 0 for value in range(256))
_FRAME_COLOR_TABLES: dict[FrameColor, tuple[bytes, bytes, bytes]] = {}


class ScreenImage:
    """撮った画面の一部（上から下へ並ぶ BGRA の 32 ビット）。"""

    __slots__ = ("width", "height", "data")

    def __init__(self, width: int, height: int, data: bytes) -> None:
        if width < 0 or height < 0 or len(data) != width * height * 4:
            raise ValueError("ScreenImage: data size does not match width x height")
        self.width = int(width)
        self.height = int(height)
        self.data = data

    def crop(self, left: int, top: int, right: int, bottom: int) -> "ScreenImage":
        left = max(0, min(self.width, int(left)))
        right = max(left, min(self.width, int(right)))
        top = max(0, min(self.height, int(top)))
        bottom = max(top, min(self.height, int(bottom)))
        stride = self.width * 4
        rows = [self.data[y * stride + left * 4:y * stride + right * 4] for y in range(top, bottom)]
        return ScreenImage(right - left, bottom - top, b"".join(rows))

    def is_flat(self) -> bool:
        """全体が 1 色（真っ黒など）なら True。撮れていない画面の見分けに使います。"""
        if not self.data:
            return True
        return self.data == self.data[:4] * (self.width * self.height)

    def to_bmp(self) -> bytes:
        """24 ビットの BMP（下から上へ並ぶ形）にします。"""
        width, height = self.width, self.height
        stride = self.width * 4
        padding = b"\x00" * ((4 - (width * 3) % 4) % 4)
        rows = []
        for y in range(height - 1, -1, -1):
            source = self.data[y * stride:(y + 1) * stride]
            row = bytearray(width * 3)
            row[0::3] = source[0::4]
            row[1::3] = source[1::4]
            row[2::3] = source[2::4]
            rows.append(bytes(row) + padding)
        pixels = b"".join(rows)
        header = struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
        info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
        return header + info + pixels


def stack_images(upper: ScreenImage, lower: ScreenImage, gap: int) -> ScreenImage:
    """同じ幅の 2 枚を、白い帯をはさんで縦につなぎます（文字の読み取りを 1 回で済ませるため）。"""
    if upper.width != lower.width:
        raise ValueError("stack_images: widths differ")
    white = b"\xff\xff\xff\xff" * (upper.width * max(0, int(gap)))
    return ScreenImage(upper.width, upper.height + max(0, int(gap)) + lower.height, upper.data + white + lower.data)


def yellow_mask(image: ScreenImage, color: FrameColor | None = None) -> bytes:
    """選択枠の色（既定はマイデザインの黄色：R>200・G>200・B<90）の画素を 1、それ以外を 0 にした並び。"""
    count = image.width * image.height
    if count == 0:
        return b""
    color = color or MY_DESIGNS_SCREEN.frame_color
    tables = _FRAME_COLOR_TABLES.get(color)
    if tables is None:
        tables = _FRAME_COLOR_TABLES[color] = color.tables()
    data = image.data
    red = int.from_bytes(data[2::4].translate(tables[0]), "little")
    green = int.from_bytes(data[1::4].translate(tables[1]), "little")
    blue = int.from_bytes(data[0::4].translate(tables[2]), "little")
    return (red & green & blue).to_bytes(count, "little")


def find_selection_frame(image: ScreenImage, expected_size: float,
                         color: FrameColor | None = None) -> tuple[int, int, int, int] | None:
    """画像の中の、選択の黄色の枠の外形（左・上・右・下。右と下は枠の画素を含む）を返します。

    枠の上下の辺は「横に長く続く黄色の行」として探し、上の辺と下の辺の組で、幅・高さが想定に近く、
    左右の辺も黄色の物だけを枠と見なします（黄色い車の絵や、左の「人気」の帯を拾わないため）。
    """
    width, height = image.width, image.height
    if width <= 0 or height <= 0 or expected_size <= 4:
        return None
    mask = yellow_mask(image, color)
    min_run = max(4, int(expected_size * 0.7))
    if min_run > width:
        return None
    needle = b"\x01" * min_run
    tolerance = max(3, int(expected_size * 0.03))
    groups: list[list[int]] = []  # [最初の行, 最後の行, 左, 右]
    for y in range(height):
        row = mask[y * width:(y + 1) * width]
        if row.count(1) < min_run:
            continue
        start = row.find(needle)
        if start < 0:
            continue
        end = row.find(b"\x00", start)
        end = width if end < 0 else end
        last = groups[-1] if groups else None
        if last and y - last[1] <= 1 and abs(start - last[2]) <= tolerance and abs(end - 1 - last[3]) <= tolerance:
            last[1] = y
            last[2] = min(last[2], start)
            last[3] = max(last[3], end - 1)
        else:
            groups.append([y, y, start, end - 1])

    best: tuple[float, tuple[int, int, int, int]] | None = None
    low, high = expected_size * 0.8, expected_size * 1.25
    for index, top in enumerate(groups):
        for bottom in groups[index + 1:]:
            if abs(top[2] - bottom[2]) > tolerance or abs(top[3] - bottom[3]) > tolerance:
                continue
            left, right = min(top[2], bottom[2]), max(top[3], bottom[3])
            frame_width = right - left + 1
            frame_height = bottom[1] - top[0] + 1
            if not (low <= frame_width <= high and low <= frame_height <= high):
                continue
            middle = (top[0] + bottom[1]) // 2
            row = mask[middle * width:(middle + 1) * width]
            # 上下の辺は角の丸みの分だけ短いので、左右の辺は、中ほどの高さの行で少し外側まで探す
            side_left = row.find(b"\x01", max(0, left - tolerance), left + tolerance + 1)
            side_right = row.rfind(b"\x01", max(0, right - tolerance), min(width, right + tolerance + 1))
            if side_left < 0 or side_right < 0:
                continue
            left, right = min(left, side_left), max(right, side_right)
            frame_width = right - left + 1
            error = abs(frame_width - expected_size) + abs(frame_height - expected_size)
            if best is None or error < best[0]:
                best = (error, (left, top[0], right, bottom[1]))
    return best[1] if best else None


@dataclass(frozen=True)
class TileLayout:
    """窓の中身の大きさから決めた、左端の列の選択枠の位置（中身の左上からのピクセル）。"""
    name: str
    scale: float
    origin_x: float
    origin_y: float
    client_width: int
    client_height: int
    profile: ScreenProfile = MY_DESIGNS_SCREEN

    @property
    def frame_size(self) -> float:
        return self.profile.ref_frame_size * self.scale

    def frame_rect(self, row: str) -> tuple[float, float, float, float]:
        profile = self.profile
        left = self.origin_x + profile.ref_frame_left * self.scale
        top = self.origin_y + (profile.ref_frame_top + (profile.ref_row_pitch if row == "D" else 0.0)) * self.scale
        return left, top, left + self.frame_size, top + self.frame_size

    def _with_margin(self, left: float, top: float, right: float, bottom: float) -> tuple[int, int, int, int]:
        margin = max(8.0, self.frame_size * SCREEN_FRAME_MARGIN_RATIO)
        return (
            max(0, int(left - margin)),
            max(0, int(top - margin)),
            min(self.client_width, int(right + margin + 1)),
            min(self.client_height, int(bottom + margin + 1)),
        )

    def origin_rect(self) -> tuple[int, int, int, int]:
        """#001U の枠の辺りだけ（マイデザインを開き直した後の待ちで撮る範囲）。"""
        return self._with_margin(*self.frame_rect("U"))

    def column_rect(self) -> tuple[int, int, int, int]:
        """左端の列の上段と下段（着いた後の確認で撮る範囲）。"""
        left, top, right, _bottom = self.frame_rect("U")
        return self._with_margin(left, top, right, self.frame_rect("D")[3])

    def row_of(self, frame_top: float) -> str:
        """枠の上の辺の位置（中身の左上から）が、上段と下段のどちらに近いか。"""
        upper = self.frame_rect("U")[1]
        lower = self.frame_rect("D")[1]
        return "U" if abs(frame_top - upper) <= abs(frame_top - lower) else "D"


def tile_layouts(client_width: int, client_height: int, profile: ScreenProfile = MY_DESIGNS_SCREEN) -> list[TileLayout]:
    """窓の中身の大きさに対する、枠の位置の候補（1 つか 2 つ）。"""
    if client_width < 320 or client_height < 180:
        return []
    scale = min(client_width / SCREEN_REF_WIDTH, client_height / SCREEN_REF_HEIGHT)
    free_x = client_width - SCREEN_REF_WIDTH * scale
    free_y = client_height - SCREEN_REF_HEIGHT * scale
    layouts = [TileLayout("center", scale, free_x / 2.0, free_y / 2.0, client_width, client_height, profile)]
    margin = max(8.0, profile.ref_frame_size * scale * SCREEN_FRAME_MARGIN_RATIO)
    # 16:9 から外れていて、中央と端の差が余白を超えるときだけ、左（上）に寄せた候補を足す
    if max(free_x, free_y) / 2.0 > margin * 0.6:
        layouts.append(TileLayout("edge", scale, 0.0, 0.0, client_width, client_height, profile))
    return layouts


@dataclass
class SelectionSight:
    """撮った範囲の中で見つけた選択枠。"""
    layout: TileLayout
    row: str
    image: ScreenImage
    frame: tuple[int, int, int, int]  # 画像の中の位置
    client_frame: tuple[int, int, int, int]  # 窓の中身の中の位置

    def _band(self, top_ratio: float, bottom_ratio: float) -> ScreenImage:
        left, top, right, bottom = self.frame
        size = bottom - top + 1
        inset = max(4, int(round(size * SCREEN_FRAME_INSET_RATIO)))
        return self.image.crop(left + inset, top + int(size * top_ratio), right + 1 - inset, top + int(size * bottom_ratio))

    def title_band(self) -> ScreenImage:
        size = self.frame[3] - self.frame[1] + 1
        inset = max(4, int(round(size * SCREEN_FRAME_INSET_RATIO)))
        return self._band(inset / size, self.layout.profile.title_band_ratio)

    def date_band(self) -> ScreenImage:
        size = self.frame[3] - self.frame[1] + 1
        inset = max(4, int(round(size * SCREEN_FRAME_INSET_RATIO)))
        return self._band(1.0 - self.layout.profile.date_band_ratio, 1.0 - inset / size)

    def text_image(self) -> ScreenImage:
        """文字の読み取りに渡す画像（題名・作成者の帯と、日付の帯。日付の帯が無い画面は題名の帯だけ）。"""
        title = self.title_band()
        if self.layout.profile.date_band_ratio <= 0:
            return title
        return stack_images(title, self.date_band(), max(4, title.height // 6))

    def same_view(self, other: "SelectionSight | None") -> bool:
        """前に見た時と同じ中身か。止まっている画面でも文字の縁はわずかに揺れるので、明暗の違う画素が少なければ同じとする。"""
        if other is None or (self.row, self.client_frame) != (other.row, other.client_frame):
            return False
        mine, theirs = self._title_bits(), other._title_bits()
        return (mine ^ theirs).bit_count() <= self.title_band().width * 0.2

    def _title_bits(self) -> int:
        return int.from_bytes(self.title_band().data[1::4].translate(_LIGHT_TABLE), "little")


def selection_change(before: SelectionSight, after: SelectionSight) -> float:
    """選択枠の中身がどれだけ変わったか（0〜1）。段が変わっていれば 1。

    枠の位置は撮るたびに 1 ピクセルほど揺れるので、同じ場所どうし（枠の少し内側）の明るさを比べます。
    """
    if before.row != after.row or (before.image.width, before.image.height) != (after.image.width, after.image.height):
        return 1.0
    left, top, right, bottom = before.frame
    inset = max(4, round((right - left) * 0.04))
    left, top, right, bottom = left + inset, top + inset, right - inset, bottom - inset
    if right <= left or bottom <= top:
        return 0.0
    width = before.image.width
    changed = count = 0
    for y in range(top, bottom, 2):
        start, end = (y * width + left) * 4 + 1, (y * width + right) * 4 + 1
        for old, new in zip(before.image.data[start:end:8], after.image.data[start:end:8]):
            count += 1
            if abs(old - new) > 40:
                changed += 1
    return changed / count if count else 0.0


def look_for_selection(image: ScreenImage | None, layout: TileLayout, rect: tuple[int, int, int, int]) -> SelectionSight | None:
    """rect（窓の中身の中の範囲）を撮った image から、選択枠を探します。"""
    if image is None or image.width <= 0 or image.height <= 0 or image.is_flat():
        return None
    frame = find_selection_frame(image, layout.frame_size, layout.profile.frame_color)
    if frame is None:
        return None
    client_frame = (frame[0] + rect[0], frame[1] + rect[1], frame[2] + rect[0], frame[3] + rect[1])
    row = layout.row_of(client_frame[1])
    expected = layout.frame_rect(row)
    limit = max(8.0, layout.frame_size * SCREEN_FRAME_MARGIN_RATIO) + 2.0
    if abs(client_frame[0] - expected[0]) > limit or abs(client_frame[1] - expected[1]) > limit:
        return None
    return SelectionSight(layout=layout, row=row, image=image, frame=frame, client_frame=client_frame)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


if IS_WINDOWS:
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.ClientToScreen.restype = wintypes.BOOL
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    user32.PrintWindow.restype = wintypes.BOOL
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.BitBlt.restype = wintypes.BOOL
    gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                                ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT]
    gdi32.GetDIBits.restype = ctypes.c_int
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
else:
    gdi32 = None

SRCCOPY = 0x00CC0020
PW_CLIENTONLY_RENDERFULLCONTENT = 0x3
# 窓の中身の上限（これより大きい窓は撮らない。壊れた値からメモリを守る）
SCREEN_MAX_CLIENT_PIXELS = 7680 * 4320


class _ThreadDpiAwareness:
    """撮る間だけ、このスレッドを画面の実際のピクセルで数える設定にします（拡大表示の PC で位置がずれないように）。"""

    def __enter__(self):
        self._previous = None
        try:
            setter = user32.SetThreadDpiAwarenessContext
            setter.argtypes = [ctypes.c_void_p]
            setter.restype = ctypes.c_void_p
            self._previous = setter(ctypes.c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        except Exception:
            self._previous = None
        return self

    def __exit__(self, *_exc) -> None:
        if self._previous:
            try:
                user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(self._previous))
            except Exception:
                pass


class ScreenCapture:
    """FH6 のウィンドウの中身の一部をキャプチャします（読むだけ）。

    method "screen"：FH6 が前面のとき、画面のその範囲だけを写します（BitBlt。軽い）。
    method "window"：ウィンドウの中身を PrintWindow でキャプチャしてから切り出します（FH6 がほかのウィンドウの後ろにあってもキャプチャできる。
                     画面からコピーできないとき・FH6 が前面でないときに使う。最小化中はキャプチャできない）。
    "screen" に決めた後で FH6 が前面でなくなったときは、その回は "window" で撮ります。
    """

    METHODS = ("screen", "window")

    def __init__(self, hwnd: int) -> None:
        self.hwnd = int(hwnd)
        self.method: str | None = None

    def client_size(self) -> tuple[int, int]:
        if not IS_WINDOWS or user32 is None:
            return 0, 0
        with _ThreadDpiAwareness():
            rect = wintypes.RECT()
            if not user32.GetClientRect(self.hwnd, ctypes.byref(rect)):
                return 0, 0
            return int(rect.right), int(rect.bottom)

    def grab(self, rect: tuple[int, int, int, int], method: str | None = None) -> ScreenImage | None:
        method = method or self.method
        if method not in self.METHODS or not IS_WINDOWS or user32 is None or gdi32 is None:
            return None
        if method == "screen" and self.method == "screen" and not is_foreground_window(self.hwnd):
            # 始めは前面だったが、今は FH6 が前面でない（前面に表示せずに送るときなど）：ウィンドウの中身をキャプチャする
            method = "window"
        try:
            with _ThreadDpiAwareness():
                return self._grab(rect, method)
        except Exception:
            return None

    def _grab(self, rect: tuple[int, int, int, int], method: str) -> ScreenImage | None:
        left, top, right, bottom = (int(value) for value in rect)
        if right <= left or bottom <= top:
            return None
        client = wintypes.RECT()
        if not user32.GetClientRect(self.hwnd, ctypes.byref(client)):
            return None
        client_width, client_height = int(client.right), int(client.bottom)
        if client_width <= 0 or client_height <= 0 or client_width * client_height > SCREEN_MAX_CLIENT_PIXELS:
            return None
        left, top = max(0, left), max(0, top)
        right, bottom = min(client_width, right), min(client_height, bottom)
        if right <= left or bottom <= top:
            return None
        if method == "screen":
            # 画面から写すので、FH6 が前面のときだけ（他の窓が重なっていると、その窓が写る）
            if not is_foreground_window(self.hwnd):
                return None
            bitmap_width, bitmap_height = right - left, bottom - top
            source_window = None
        else:
            bitmap_width, bitmap_height = client_width, client_height
            source_window = self.hwnd
        source_dc = user32.GetDC(source_window)
        if not source_dc:
            return None
        memory_dc = bitmap = None
        try:
            memory_dc = gdi32.CreateCompatibleDC(source_dc)
            bitmap = gdi32.CreateCompatibleBitmap(source_dc, bitmap_width, bitmap_height)
            if not memory_dc or not bitmap:
                return None
            previous = gdi32.SelectObject(memory_dc, bitmap)
            if method == "screen":
                point = wintypes.POINT(left, top)
                if not user32.ClientToScreen(self.hwnd, ctypes.byref(point)):
                    return None
                done = gdi32.BitBlt(memory_dc, 0, 0, bitmap_width, bitmap_height, source_dc, point.x, point.y, SRCCOPY)
            else:
                done = user32.PrintWindow(self.hwnd, memory_dc, PW_CLIENTONLY_RENDERFULLCONTENT)
            gdi32.SelectObject(memory_dc, previous)
            if not done:
                return None
            header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), bitmap_width, -bitmap_height, 1, 32, 0, 0, 0, 0, 0, 0)
            buffer = ctypes.create_string_buffer(bitmap_width * bitmap_height * 4)
            lines = gdi32.GetDIBits(memory_dc, bitmap, 0, bitmap_height, buffer, ctypes.byref(header), 0)
            if lines != bitmap_height:
                return None
            image = ScreenImage(bitmap_width, bitmap_height, buffer.raw)
        finally:
            if bitmap:
                gdi32.DeleteObject(bitmap)
            if memory_dc:
                gdi32.DeleteDC(memory_dc)
            user32.ReleaseDC(source_window, source_dc)
        if method == "window":
            image = image.crop(left, top, right, bottom)
        return image


# ---------------------------------------------------------------------
# 文字の読み取り（Windows に入っている Windows.Media.Ocr を、Windows PowerShell から呼ぶ）
# ---------------------------------------------------------------------
# 1 回の移動の間、PowerShell を 1 つだけ立てておき、読みたい画像を順に渡します
# （毎回起動すると 1 回 0.5 秒ほどかかるため）。画像は Bridge のデータ用フォルダーに一時的に置き、読んだら消します。
# 外部へは何も送りません。
OCR_WORKER_SCRIPT = r'''# Navigator Bridge for FH6: reads text from small screen captures with Windows.Media.Ocr.
# Protocol (stdin, one request per line):  <id> TAB <file name in the current directory> TAB <width> TAB <height>
# Output: "L TAB id TAB language TAB text" per recognized line, then "E TAB id TAB OK" or "E TAB id TAB ERR message".
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $task.Wait() | Out-Null
    $task.Result
}
$engines = [ordered]@{}
foreach ($language in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
    if ($null -ne $engine) { $engines[$language.LanguageTag] = $engine }
}
$limit = [int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension
[Console]::Out.WriteLine("READY`t" + (@($engines.Keys) -join ','))
[Console]::Out.Flush()
while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line -or $line -eq 'QUIT') { break }
    $parts = $line.Split("`t")
    $id = $parts[0]
    try {
        $path = [System.IO.Path]::Combine([Environment]::CurrentDirectory, [System.IO.Path]::GetFileName($parts[1]))
        $width = [Math]::Min($limit, [Math]::Max(1, [int]$parts[2]))
        $height = [Math]::Min($limit, [Math]::Max(1, [int]$parts[3]))
        $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
        $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        try {
            $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
            $transform = New-Object Windows.Graphics.Imaging.BitmapTransform
            $transform.ScaledWidth = [uint32]$width
            $transform.ScaledHeight = [uint32]$height
            $transform.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
            $bitmap = Await ($decoder.GetSoftwareBitmapAsync(
                [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
                [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied,
                $transform,
                [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation,
                [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
            foreach ($tag in @($engines.Keys)) {
                $result = Await ($engines[$tag].RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
                foreach ($textLine in $result.Lines) {
                    $text = ($textLine.Text -replace "[`t`r`n]", ' ')
                    [Console]::Out.WriteLine("L`t$id`t$tag`t$text")
                }
            }
        } finally {
            $stream.Dispose()
        }
        [Console]::Out.WriteLine("E`t$id`tOK")
    } catch {
        $message = ($_.Exception.Message -replace "[`t`r`n]", ' ')
        [Console]::Out.WriteLine("E`t$id`tERR $message")
    }
    [Console]::Out.Flush()
}
'''


def screen_read_work_dir() -> Path:
    return navigator_local_data_dir() / "screen-read"


def windows_powershell_path() -> Path | None:
    """Windows に入っている Windows PowerShell（5.1）の場所。PATH は見ません。"""
    root = os.environ.get("SystemRoot") or os.environ.get("WINDIR")
    if not root:
        return None
    path = Path(root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return path if path.is_file() else None


class OcrWorker:
    """文字の読み取りの係（PowerShell を 1 つ立てて使い回す）。使えないときは、読み取りが None を返します。"""

    def __init__(self, work_dir: Path | None = None) -> None:
        self.work_dir = Path(work_dir) if work_dir else screen_read_work_dir()
        self.process: subprocess.Popen | None = None
        self.languages: list[str] = []
        self._lines: "queue.Queue[str | None]" = queue.Queue()
        self._ready = threading.Event()
        self._failed = False
        self._lock = threading.Lock()
        self._next_id = 0

    def start(self) -> bool:
        """係を立てます（待ちません）。立てられなければ False。"""
        if self.process is not None:
            return not self._failed
        powershell = windows_powershell_path() if IS_WINDOWS else None
        if powershell is None:
            self._failed = True
            return False
        try:
            self.work_dir.mkdir(parents=True, exist_ok=True)
            script = self.work_dir / "ocr-worker.ps1"
            # Windows PowerShell 5.1 が UTF-8 と分かるように、BOM を付けて書く
            script.write_text(OCR_WORKER_SCRIPT, encoding="utf-8-sig", newline="\r\n")
            self.process = subprocess.Popen(
                [str(powershell), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-File", str(script)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=str(self.work_dir),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception:
            self._failed = True
            self.process = None
            return False
        threading.Thread(target=self._pump, args=(self.process,), daemon=True).start()
        return True

    def _pump(self, process: subprocess.Popen) -> None:
        try:
            for raw in process.stdout:  # type: ignore[union-attr]
                line = raw.rstrip("\r\n")
                if not self._ready.is_set():
                    if line.startswith("READY\t"):
                        self.languages = [tag for tag in line.split("\t", 1)[1].split(",") if tag]
                        self._ready.set()
                    continue
                self._lines.put(line)
        except Exception:
            pass
        finally:
            self._lines.put(None)
            if not self._ready.is_set():
                self._failed = True
                self._ready.set()

    @property
    def usable(self) -> bool:
        """立ててあり、止まっていなければ True（立ち上がりの途中も含む）。"""
        return self.process is not None and not self._failed and self.process.poll() is None

    def wait_ready(self, timeout_s: float = OCR_START_TIMEOUT_S) -> bool:
        if self.process is None or self._failed:
            return False
        if not self._ready.wait(max(0.0, timeout_s)):
            return False
        return not self._failed and bool(self.languages)

    def read(self, image: ScreenImage, timeout_s: float = OCR_READ_TIMEOUT_S) -> list[str] | None:
        """画像の文字を、使える言語の全部で読み、行の並びを返します。読めなかったら None。"""
        if image.width < 8 or image.height < 8 or not self.wait_ready():
            return None
        scale = min(OCR_MAX_SCALE, max(1.0, OCR_TARGET_WIDTH / image.width))
        with self._lock:
            self._next_id += 1
            request_id = str(self._next_id)
            path = self.work_dir / f"read-{os.getpid()}-{request_id}.bmp"
            try:
                path.write_bytes(image.to_bmp())
                process = self.process
                if process is None or process.stdin is None:
                    return None
                process.stdin.write(f"{request_id}\t{path.name}\t{int(image.width * scale)}\t{int(image.height * scale)}\n")
                process.stdin.flush()
                lines: list[str] = []
                deadline = time.perf_counter() + max(0.1, timeout_s)
                while True:
                    remaining = deadline - time.perf_counter()
                    if remaining <= 0:
                        raise TimeoutError("ocr read timed out")
                    line = self._lines.get(timeout=remaining)
                    if line is None:
                        raise RuntimeError("ocr worker ended")
                    parts = line.split("\t", 3)
                    if len(parts) < 3 or parts[1] != request_id:
                        continue
                    if parts[0] == "L" and len(parts) == 4:
                        lines.append(parts[3])
                    elif parts[0] == "E":
                        return lines if parts[2] == "OK" else None
            except Exception:
                # 返事が来ない・係が終わったときは、係を止めて、以後は読み取りなしにする
                self._failed = True
                self._stop_process()
                return None
            finally:
                try:
                    path.unlink()
                except OSError:
                    pass

    def _stop_process(self) -> None:
        process, self.process = self.process, None
        if process is None:
            return
        try:
            if process.stdin is not None:
                try:
                    process.stdin.write("QUIT\n")
                    process.stdin.flush()
                    process.stdin.close()
                except Exception:
                    pass
            process.wait(timeout=1.0)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass

    def close(self) -> None:
        self._stop_process()


# ---------------------------------------------------------------------
# 保存のデータ（読むだけ）から、マイデザインの並びを作る
# ---------------------------------------------------------------------
@dataclass(frozen=True)
class DesignEntry:
    livery_id: str  # フォルダーの名前（Livery_<Car ID>_<取得日時>）
    title: str
    creator: str
    date: str  # FH6 の画面の形（dd/mm/yyyy）。読めなければ空


def read_design_header(path: Path) -> tuple[str, str, str]:
    """ペイントの header から、題名・作成者・日付（dd/mm/yyyy）を読みます（読むだけ）。読めなければ空の文字。"""
    try:
        with open(path, "rb") as handle:
            data = handle.read(65536)
    except OSError:
        return "", "", ""

    def text(offset: int) -> tuple[str, int]:
        (units,) = struct.unpack_from("<I", data, offset)
        offset += 4
        end = offset + units * 2
        if units > 4096 or end > len(data):
            raise ValueError("text out of range")
        return data[offset:end].decode("utf-16le"), end

    try:
        title, offset = text(4)
        _description, offset = text(offset)
        year, month = struct.unpack_from("<HB", data, offset)
        (day,) = struct.unpack_from("<H", data, offset + 6)
        creator, _end = text(offset + 28)
    except (struct.error, ValueError, UnicodeDecodeError):
        return "", "", ""
    date = ""
    if 2000 <= year <= 2200 and 1 <= month <= 12 and 1 <= day <= 31:
        date = f"{day:02d}/{month:02d}/{year:04d}"
    return title.strip(), creator.strip(), date


def current_livery_dirs(save_root: Path) -> list[Path]:
    """今のマイデザインのペイントのフォルダーを、FH6 のマイデザインの順に並べて返します。

    Organizer の「マイデザイン順」と同じです：今のスナップショット（current。無ければ番号の一番大きい物）の
    Livery_* を全部（同じペイントを取り直した物も別の枠として）、Car ID の小さい順 → 取得日時の古い順に並べます。
    """
    found: list[tuple[str, Path]] = []
    for dirpath, dirnames, _files in os.walk(save_root):
        for name in list(dirnames):
            if LIVERY_DIR_RE.match(name):
                parent = Path(dirpath)
                snapshot = parent.parent.name if parent.name.lower() == "containersroot" else ""
                found.append((snapshot, parent / name))
                dirnames.remove(name)
    snapshots = {snapshot for snapshot, _path in found if snapshot}
    current = [snapshot for snapshot in snapshots if snapshot.lower() == "current"]
    numbered = [snapshot for snapshot in snapshots if snapshot.isdigit()]
    if current:
        preferred = current[0]
    elif numbered:
        preferred = max(numbered, key=int)
    elif snapshots:
        preferred = max(snapshots)
    else:
        preferred = ""
    paths = [path for snapshot, path in found if not preferred or snapshot == preferred]

    def order(path: Path) -> tuple[int, str, str]:
        match = LIVERY_DIR_RE.match(path.name)
        return (int(match.group(1)), match.group(2), path.name) if match else (0, "", path.name)

    return sorted(paths, key=order)


def load_my_design_entries(save_root: Path | str | None) -> list[DesignEntry]:
    """保存のデータの場所から、マイデザインの順の題名・作成者・日付の並びを作ります。無い・読めないときは空。"""
    if not save_root:
        return []
    try:
        root = Path(save_root)
        if not root.is_dir():
            return []
        entries = []
        for path in current_livery_dirs(root):
            title, creator, date = read_design_header(path / "header")
            entries.append(DesignEntry(livery_id=path.name, title=title, creator=creator, date=date))
        return entries
    except OSError:
        return []


def current_group_dirs(save_root: Path) -> list[Path]:
    """今のマイバイナルグループのフォルダーを、FH6 のマイバイナルグループの順に並べて返します。

    Viewer のバイナルグループの道具と同じ決まりです：今のスナップショット（current。無ければ番号の一番大きい物）の
    LayerGroup_* のうち C_group がある物を、フォルダー名の ID（GUID の文字列）を小文字にした昇順に並べます。
    """
    found: list[tuple[str, Path]] = []
    for dirpath, dirnames, _files in os.walk(save_root):
        for name in list(dirnames):
            if GROUP_DIR_RE.match(name):
                parent = Path(dirpath)
                snapshot = parent.parent.name if parent.name.lower() == "containersroot" else ""
                found.append((snapshot, parent / name))
                dirnames.remove(name)
            elif LIVERY_DIR_RE.match(name):
                dirnames.remove(name)  # ペイントの中は見ない
    snapshots = {snapshot for snapshot, _path in found if snapshot}
    current = [snapshot for snapshot in snapshots if snapshot.lower() == "current"]
    numbered = [snapshot for snapshot in snapshots if snapshot.isdigit()]
    if current:
        preferred = current[0]
    elif numbered:
        preferred = max(numbered, key=int)
    elif snapshots:
        preferred = max(snapshots)
    else:
        preferred = ""
    paths = [path for snapshot, path in found
             if (not preferred or snapshot == preferred) and (path / GROUP_DATA_FILE).is_file()]
    return sorted(paths, key=lambda path: (path.name[len("LayerGroup_"):].lower(), path.name))


def load_vinyl_group_entries(save_root: Path | str | None) -> list[DesignEntry]:
    """保存のデータの場所から、マイバイナルグループの順の題名・作成者・日付の並びを作ります（読むだけ）。

    バイナルグループの header は、題名・説明・日付・作成者の並びがペイントと同じなので、同じ読み方を使います。
    livery_id には LayerGroup_* のフォルダーの名前を入れます。
    """
    if not save_root:
        return []
    try:
        root = Path(save_root)
        if not root.is_dir():
            return []
        entries = []
        for path in current_group_dirs(root):
            title, creator, date = read_design_header(path / "header")
            entries.append(DesignEntry(livery_id=path.name, title=title, creator=creator, date=date))
        return entries
    except OSError:
        return []


def load_screen_entries(profile: ScreenProfile, save_root: Path | str | None) -> list[DesignEntry]:
    if profile.key == VINYL_GROUPS_SCREEN.key:
        return load_vinyl_group_entries(save_root)
    return load_my_design_entries(save_root)


def normalize_group_id(value: object) -> str:
    """Viewer から渡されたバイナルグループのフォルダーの名前。決まった形（LayerGroup_ ＋ 英数字とハイフン）でなければ空。"""
    text = str(value or "").strip()
    return text if GROUP_DIR_RE.match(text) else ""


def suite_save_folder() -> str:
    """Organizer と共有の設定にある、保存のデータの場所。無ければ空。"""
    if SUITE_SETTINGS is None:
        return ""
    try:
        value = SUITE_SETTINGS.load_settings().get("paths", {}).get("save_folder")
    except Exception:
        return ""
    return value.strip() if isinstance(value, str) else ""


def normalize_livery_id(value: object) -> str:
    """Organizer から渡されたペイントのフォルダーの名前。決まった形（Livery_4桁_14桁）でなければ空にします。"""
    text = str(value or "").strip()
    return text if LIVERY_DIR_RE.match(text) else ""


# ---------------------------------------------------------------------
# 読んだ文字と、並びの照らし合わせ
# ---------------------------------------------------------------------
# 画面の日付は DD/MM/YYYY で桁の位置が決まっているので、「/」の所の字は何と読まれても（読まれなくても）無視し、
# 数字の部分だけを使う
_DATE_RE = re.compile(r"(\d{2}).?(\d{2}).?(20\d{2})")


def has_date_like_line(lines: list[str]) -> bool:
    """日付らしい行（数字が 6 つ以上）があるか。日付の形に読めなくても、日付のある枠だと言う手掛かりにします。"""
    return any(sum(ch.isdigit() for ch in unicodedata.normalize("NFKC", line)) >= 6 for line in lines)


@dataclass
class TileText:
    """選択枠から読んだ文字。"""
    lines: list[str]
    date: str  # dd/mm/yyyy。読めなければ空
    # 読み取りは言語ごとに行うので、同じ日付が違って読めることがある（片方だけの読み違い）。読めた物をすべて持つ
    dates: tuple[str, ...] = ()

    def has_date(self, date: str) -> bool:
        return bool(date) and (date == self.date or date in self.dates)


def normalize_match_text(text: str) -> str:
    """比べるための形：全角・半角と大文字・小文字をそろえ、空白・記号を除きます。"""
    folded = unicodedata.normalize("NFKC", str(text or "")).casefold()
    return "".join(ch for ch in folded if ch.isalnum())


def extract_tile_dates(lines: list[str]) -> list[str]:
    """読んだ行の中の日付（dd/mm/yyyy）を、後ろの行から順に、重なりを除いて返します。"""
    dates: list[str] = []
    for line in reversed(lines):
        compact = re.sub(r"\s+", "", unicodedata.normalize("NFKC", line))
        match = _DATE_RE.search(compact)
        if match and 1 <= int(match.group(1)) <= 31 and 1 <= int(match.group(2)) <= 12:
            date = f"{match.group(1)}/{match.group(2)}/{match.group(3)}"
            if date not in dates:
                dates.append(date)
    return dates


def extract_tile_date(lines: list[str]) -> str:
    """読んだ行の中から、日付（dd/mm/yyyy）を探します。"""
    dates = extract_tile_dates(lines)
    return dates[0] if dates else ""


def tile_text_from_lines(lines: list[str] | None) -> TileText | None:
    if lines is None:
        return None
    cleaned = [line.strip() for line in lines if line and line.strip()]
    dates = extract_tile_dates(cleaned)
    return TileText(lines=cleaned, date=dates[0] if dates else "", dates=tuple(dates))


def text_similarity(lines: list[str], expected: str) -> float:
    """読んだ行のどれかが、期待の文字にどれだけ近いか（0〜1）。画面で切れている題名は、前からの一致も見ます。"""
    target = normalize_match_text(expected)
    if not target:
        return 0.0
    best = 0.0
    for line in lines:
        candidate = normalize_match_text(line)
        if not candidate:
            continue
        ratio = difflib.SequenceMatcher(None, candidate, target).ratio()
        if len(candidate) >= 4 and (target.startswith(candidate) or candidate.startswith(target)):
            ratio = max(ratio, 0.9)
        best = max(best, ratio)
    return best


@dataclass(frozen=True)
class EntryScore:
    total: float
    date_match: bool
    title: float
    creator: float

    @property
    def confident(self) -> bool:
        """この枠だと言えるか：日付と題名を主に見ます。作成者は、画面と保存のデータで違うことがあるので補助です。"""
        if self.date_match and (self.title >= 0.5 or self.creator >= 0.8):
            return True
        return self.title >= 0.8


def score_entry(text: TileText, entry: DesignEntry) -> EntryScore:
    date_match = text.has_date(entry.date)
    title = text_similarity(text.lines, entry.title)
    creator = text_similarity(text.lines, entry.creator)
    return EntryScore(total=(2.0 if date_match else 0.0) + 1.5 * title + 0.5 * creator,
                      date_match=date_match, title=title, creator=creator)


@dataclass(frozen=True)
class Location:
    status: str  # "match"：行き先にいる / "elsewhere"：別の位置にいる / "unknown"：分からない
    index: int = -1  # 並びの中の位置（0 始まり）。elsewhere のとき
    detail: str = ""


def locate_selection(text: TileText | None, row: str, entries: list[DesignEntry], expected_index: int) -> Location:
    """読んだ文字と、画面の段（U・D）から、今の選択が並びのどこかを割り出します。

    段は枠の位置から確実に分かるので、段が合う位置（U は奇数番目、D は偶数番目）だけを候補にします。
    同じ題名・日付の枠（取り直した物など）が複数あるときは、行き先に一番近い物を選びます。
    """
    if not entries or not 0 <= expected_index < len(entries):
        return Location("unknown", detail="no-expected-entry")
    expected_row = "U" if expected_index % 2 == 0 else "D"
    if text is None or not text.lines:
        return Location("unknown", detail="no-text")
    # 段が合う位置を全部採点し、一番近い物を今の位置と見なす。題名が 1 文字だけ違うペイントが
    # 並んでいることがあるので、行き先が「言えるほど近い」だけでなく「一番近い」ときだけ、合っているとする。
    expected_score = score_entry(text, entries[expected_index])
    start = 0 if row == "U" else 1
    scored = [(score_entry(text, entries[index]), index) for index in range(start, len(entries), 2)]
    confident = [(score, index) for score, index in scored if score.confident]
    if not confident:
        return Location("unknown", detail=f"no-confident-entry expected={expected_score.total:.2f}")
    best = max(score.total for score, _index in confident)
    if row == expected_row and expected_score.confident and expected_score.total >= best - LOCATE_TIE_MARGIN:
        return Location("match", expected_index, detail=f"score={expected_score.total:.2f} best={best:.2f}")
    near = [index for score, index in confident if score.total >= best - LOCATE_TIE_MARGIN]
    index = min(near, key=lambda value: abs(value - expected_index))
    return Location("elsewhere", index, detail=f"best={best:.2f} expected={expected_score.total:.2f}")


def identify_selection(text: TileText | None, row: str, entries: list[DesignEntry], *,
                       require_date: bool = False) -> Location:
    """読んだ文字と画面の段から、今の選択が並びのどこかを、行き先を当てにせずに割り出します（その場から移動するとき）。

    段が合う位置だけを採点し、「言えるほど近い」物のうち一番近い物が 1 つに決まるときだけ "found" を返します。
    同じ題名・日付の枠（取り直した物など）が並んで決めきれないときは "ambiguous"、読めないときは "unknown"。
    require_date のときは、日付まで合う物だけを「言えるほど近い」と見なします（マイデザインの画面だと確認するため）。
    日付の数字を読み違えることがあるので、日付らしい行があり、題名と作成者の両方がよく合う物も含めます。
    """
    if not entries:
        return Location("unknown", detail="no-entries")
    if text is None or not text.lines:
        return Location("unknown", detail="no-text")
    start = 0 if row == "U" else 1
    scored = [(score_entry(text, entries[index]), index) for index in range(start, len(entries), 2)]
    dated = has_date_like_line(text.lines)
    confident = [(score, index) for score, index in scored
                 if score.confident and (score.date_match or not require_date
                                         or (dated and score.title >= 0.8 and score.creator >= 0.8))]
    if not confident:
        return Location("unknown", detail="no-confident-entry")
    best = max(score.total for score, _index in confident)
    near = [index for score, index in confident if score.total >= best - LOCATE_TIE_MARGIN]
    if len(near) != 1:
        return Location("ambiguous", detail=f"best={best:.2f} candidates={len(near)}")
    return Location("found", near[0], detail=f"best={best:.2f}")


# 回り込み（#001 列 ⇄ 最終列）を下の段のままで通ってよいか。
# 本物の FH6 で、下の段のまま回り込んで下の段に着くことをまだ確認していないので、いつも上の段で通る
# （上 → 回り込み → 下。キーは 2 つ増えるだけ）。最終列に下の段が無い（件数が奇数）ときは、どのみち上の段で通る。
WRAP_ON_LOWER_ROW = False


def _column_options(actual_column: int, expected_column: int, last_column: int | None) -> list[tuple[int, str, bool]]:
    """列の動かし方の候補（回数・キー・回り込むか）。右・左と、それぞれの回り込み（last_column が分かるとき）。"""
    options: list[tuple[int, str, bool]] = []
    if expected_column >= actual_column:
        options.append((expected_column - actual_column, "RIGHT", False))
    if expected_column <= actual_column:
        options.append((actual_column - expected_column, "LEFT", False))
    if last_column is not None and 0 <= expected_column <= last_column and 0 <= actual_column <= last_column:
        if expected_column < actual_column:
            # 右へ：最終列まで → #001 列へ回り込む → 行き先
            options.append((last_column - actual_column + 1 + expected_column, "RIGHT", True))
        if expected_column > actual_column:
            # 左へ：#001 列まで → 最終列へ回り込む → 行き先
            options.append((actual_column + 1 + last_column - expected_column, "LEFT", True))
    return options


def route_moves(actual_index: int, expected_index: int, total: int = 0, *, allow_up: bool = False,
                max_columns: int | None = None) -> list[tuple[str, int]] | None:
    """並びの中の位置（0 始まり）actual から expected までの、送るキー（名前・回数）の並び。行けないときは None。

    - 列は、右へ・左へ・右へ回り込む（最終列 → #001 列）・左へ回り込む（#001 列 → 最終列）の 4 通りから、
      回数の一番少ない物を選ぶ。同じ回数なら、回り込まない物、次に右。回り込みは total（並びの件数）が
      分かるときだけ使う。
    - 上キーは allow_up のときだけ、下の段から上の段へ移るために 1 回だけ使う（列を動く前に送る）。
    - 回り込みは上の段で通る（WRAP_ON_LOWER_ROW を見る）。下の段にいるときは 上 → 回り込み → 下。
    - max_columns を超える列数の移動は None。
    """
    if actual_index < 0 or expected_index < 0:
        return None
    actual_column, expected_column = actual_index // 2, expected_index // 2
    actual_row, expected_row = actual_index % 2, expected_index % 2
    if actual_row == 1 and expected_row == 0 and not allow_up:
        return None
    last_column = (total - 1) // 2 if total > 0 else None
    lower_wrap_ok = WRAP_ON_LOWER_ROW and total > 0 and total % 2 == 0
    candidates = []
    for columns, key, wraps in _column_options(actual_column, expected_column, last_column):
        if max_columns is not None and columns > max_columns:
            continue
        # 回り込みを下の段のまま通らないなら、上の段へ移る分（上・下）が要る
        via_upper = wraps and columns > 0 and actual_row == 1 and not lower_wrap_ok
        if via_upper and not allow_up:
            continue
        # 下の段どうしで上の段を通るときは、上と下の 2 つが増える（上の段へ行くときの上は、どのみち要る）
        cost = columns + (2 if via_upper and expected_row == 1 else 0)
        candidates.append((cost, wraps, key != "RIGHT", columns, key, via_upper))
    if not candidates:
        return None
    _cost, _wraps, _left, columns, key, via_upper = min(candidates)
    row_on_the_way = 0 if via_upper else actual_row
    moves: list[tuple[str, int]] = []
    if actual_row == 1 and (expected_row == 0 or via_upper):
        moves.append(("UP", 1))
        row_on_the_way = 0
    if columns:
        moves.append((key, columns))
    if row_on_the_way == 0 and expected_row == 1:
        moves.append(("DOWN", 1))
    return moves


def wrap_press_number(actual_index: int, moves: list[tuple[str, int]], total: int = 0) -> int:
    """moves の横の並びの中で、回り込む押下が何回目か（1 始まり）。回り込まなければ 0。

    左は #001 列から最終列へ、右は最終列から #001 列へ回り込む。右の回り込みは total が分かるときだけ数える。
    """
    column = actual_index // 2  # 0 始まりの列
    for name, count in moves:
        if name == "LEFT":
            return column + 1 if count >= column + 1 else 0
        if name == "RIGHT":
            if total <= 0:
                return 0
            to_wrap = (total - 1) // 2 - column + 1
            return to_wrap if count >= to_wrap else 0
    return 0


def correction_moves(actual_index: int, expected_index: int, total: int = 0, *,
                     allow_up: bool = False) -> list[tuple[str, int]] | None:
    """今の位置から行き先までの、送り直すキー（名前・回数）の並び。直せないときは None。

    送るのは左・右・下だけです。その場から移動する設定のとき（allow_up）だけ、画面で下の段にいると読めたら
    上キーも使い、回り込み（左・右）も使います（total を渡したとき）。それ以外で下段から上段へは直しません。
    """
    return route_moves(actual_index, expected_index, total if allow_up else 0, allow_up=allow_up,
                       max_columns=VERIFY_MAX_CORRECTION_COLUMNS)


class KeysIgnoredError(RuntimeError):
    """FH6 が移動のキーに反応しなかった（その場から移動するときの、最初のキーの確認）。"""

    def __init__(self, sent: int) -> None:
        super().__init__(_("FH6 が移動キーに反応しませんでした"))
        self.sent = sent


def send_moves(moves: list[tuple[str, int]], press, sleep, interval_s: float, turn_delay_s: float,
               wrap_delay_s: float = 0.0, wrap_at: int = 0, on_key=None, first_key=None) -> int | None:
    """moves を順に送ります。送った数を返し、中止されたら None。

    press(name) は 1 回送る係（FH6 の前面の確認は press の中で行う）。並びの切れ目では turn_delay_s、
    横の wrap_at 回目（#001 列と最終列の間の回り込み）の後は wrap_delay_s を足して待ちます。
    first_key(name) を渡すと、最初のキーの後に呼び、"ignored" なら KeysIgnoredError を出して止めます。
    """
    sent = 0
    for move_index, (name, count) in enumerate(moves):
        if move_index and turn_delay_s > 0 and not sleep(turn_delay_s):
            return None
        for step in range(count):
            press(name)
            sent += 1
            if on_key is not None:
                on_key(name, step + 1, count, sent)
            if first_key is not None and sent == 1:
                answer = first_key(name)
                if answer == "aborted":
                    return None
                if answer == "ignored":
                    raise KeysIgnoredError(sent)
            delay = interval_s
            if name in ("LEFT", "RIGHT") and wrap_at and step + 1 == wrap_at:
                delay += wrap_delay_s
            if not sleep(delay):
                return None
    return sent


# ---------------------------------------------------------------------
# 画面の作成者の名前（今のゲーマータグ）と header の名前の違いを書き留める
# ---------------------------------------------------------------------
# 画面の枠の作成者は、オンラインの今のゲーマータグです。保存のデータ（header）には、取得した時の名前が入っています。
# 違って見えたら「同じ作成者かもしれない：header の名前 → 画面の名前」として、Organizer と共有の場所に書き留めます。
# Organizer は、同じ組を何度か読んだときだけ、作成者のまとめの候補に出します（自動では結び付けない）。
CREATOR_SIGHTINGS_FILE = "navigator-bridge-creator-sightings.json"
CREATOR_SIGHTINGS_VERSION = 1
CREATOR_SIGHTINGS_LIMIT = 500
CREATOR_SIGHTING_ITEMS_LIMIT = 5
# 題名の行と見なす近さ・読み違いと見なす近さ（読み違えやすい字をそろえた後）
CREATOR_TITLE_LINE_MIN = 0.8
CREATOR_MISREAD_SIMILARITY = 0.75
# ゲーマータグの形（英数字と空白、3〜16 字。末尾の #1234 の印は許す）
_GAMERTAG_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9 ]{1,14})[A-Za-z0-9](?:#\d{1,4})?$")
# 文字の読み取りで取り違えやすい字（そろえてから比べる）
_CONFUSABLE = str.maketrans({
    "i": "1", "l": "1", "|": "1", "!": "1", "j": "1",
    "o": "0", "q": "0", "d": "0",
    "s": "5", "b": "8", "z": "2", "g": "9", "t": "7", "a": "4", "e": "3",
    "u": "v", "y": "v", "n": "m", "h": "m", "c": "0",
})


def confusable_fold(text: str) -> str:
    """読み違えやすい字をそろえた、比べるための形（I と 1、O と 0、rn と m など）。"""
    folded = normalize_match_text(text).replace("rn", "m").replace("vv", "w").replace("cl", "d")
    return folded.translate(_CONFUSABLE)


def likely_misread(screen_name: str, header_name: str) -> bool:
    """画面の名前が、header の名前の読み違いに見えるか（同じ名前を読み違えた物は候補にしない）。"""
    first, second = confusable_fold(screen_name), confusable_fold(header_name)
    if not first or not second or first == second:
        return True
    return difflib.SequenceMatcher(None, first, second).ratio() >= CREATOR_MISREAD_SIMILARITY


def screen_creator_name(lines: list[str], entry: DesignEntry) -> str:
    """読んだ行から、画面の作成者の名前を取り出します。header と違う名前と言えるときだけ返し、それ以外は空。

    枠の帯は「題名の行 → 作成者の行」の順なので、題名とはっきり合う行のすぐ次の行を作成者と見なします。
    日付の行・題名に近い行・ゲーマータグの形でない行・header の名前の読み違いに見える行は使いません。
    """
    cleaned = [unicodedata.normalize("NFKC", line).strip() for line in lines or [] if line and line.strip()]
    cleaned = [line for line in cleaned if not extract_tile_date([line])]
    if len(cleaned) < 2 or not entry.title or not entry.creator:
        return ""
    scores = [text_similarity([line], entry.title) for line in cleaned]
    title_index = max(range(len(cleaned)), key=lambda index: scores[index])
    if scores[title_index] < CREATOR_TITLE_LINE_MIN or title_index + 1 >= len(cleaned):
        return ""
    candidate = re.sub(r"\s+", " ", cleaned[title_index + 1])
    if not _GAMERTAG_RE.match(candidate):
        return ""
    if text_similarity([candidate], entry.title) >= 0.5:
        return ""
    if normalize_match_text(candidate) == normalize_match_text(entry.creator):
        return ""
    if likely_misread(candidate, entry.creator):
        return ""
    return candidate


def creator_sightings_path() -> Path:
    """Organizer と共有の場所（移動の設定と同じフォルダー）の、作成者の名前の記録。"""
    return shared_move_settings_path().with_name(CREATOR_SIGHTINGS_FILE)


def load_creator_sightings(path: Path | None = None) -> list[dict]:
    path = path or creator_sightings_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(raw, dict) or raw.get("version") != CREATOR_SIGHTINGS_VERSION:
        return []
    items = raw.get("sightings")
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def record_creator_sighting(header_name: str, screen_name: str, item_id: str = "", screen: str = "",
                            *, path: Path | None = None, now: str | None = None) -> None:
    """「header の名前 → 画面の名前」を 1 回読んだとして数えます（同じ組は回数を足す）。"""
    if not header_name or not screen_name:
        return
    path = path or creator_sightings_path()
    stamp = now or time.strftime("%Y-%m-%dT%H:%M:%S")
    sightings = load_creator_sightings(path)
    for item in sightings:
        if item.get("header") == header_name and item.get("screen") == screen_name:
            item["count"] = int(item.get("count") or 0) + 1
            item["last_seen"] = stamp
            break
    else:
        item = {"header": header_name, "screen": screen_name, "count": 1, "first_seen": stamp, "last_seen": stamp,
                "items": [], "screens": []}
        sightings.append(item)
    items = [value for value in item.get("items") or [] if isinstance(value, str)]
    if item_id and item_id not in items:
        items = (items + [item_id])[-CREATOR_SIGHTING_ITEMS_LIMIT:]
    item["items"] = items
    screens = [value for value in item.get("screens") or [] if isinstance(value, str)]
    if screen and screen not in screens:
        screens.append(screen)
    item["screens"] = screens
    sightings.sort(key=lambda value: str(value.get("last_seen") or ""), reverse=True)
    payload = {"version": CREATOR_SIGHTINGS_VERSION, "sightings": sightings[:CREATOR_SIGHTINGS_LIMIT]}
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)


@dataclass
class InplaceStart:
    """その場から移動する前に読んだ、今の位置。"""
    # "found"：今の位置が分かった
    # "fallback"：マイデザインの画面だとは確かに分かったが、位置を 1 つに決められない（開き直す道へ戻る）
    # "stop"：マイデザインの画面だと確認できない（キーを 1 つも送らずに止める）
    # "aborted"：中止
    status: str
    current: int = -1  # 並びの中の今の位置（0 始まり）
    expected: int = -1  # 行き先の位置（0 始まり）
    reason: str = ""  # fallback・stop のときの理由（利用者向けの文）
    known: bool = False  # 前の移動で着いた位置を使い、読み直しを省いたか
    read: str = ""  # 知らせに添える、画面で読み取った内容（unread のとき）
    unread: bool = False  # 文字を読み取れなかったための fallback か（開き直せないときは、キーを送らずに止める）


@dataclass
class VerifyOutcome:
    status: str  # "match" / "corrected" / "unverified" / "mismatch" / "aborted"
    corrections: int = 0
    keys_sent: int = 0
    reason: str = ""  # unverified のときの理由（利用者向けの文）
    message: str = ""  # mismatch のときの知らせ（利用者向けの文）


def describe_entry(entries: list[DesignEntry], index: int) -> str:
    if not 0 <= index < len(entries):
        return "—"
    entry = entries[index]
    name = entry.title or entry.livery_id
    return f"#{index + 1} / #{index // 2 + 1:03d}{'U' if index % 2 == 0 else 'D'}（{name}）"


class ScreenAssist:
    """1 回の移動の間の、画面の確認の道具（待ち・読み取り・照らし合わせ・送り直し）。"""

    def __init__(
        self,
        hwnd: int,
        plan: MovePlan,
        *,
        screen_wait: bool,
        verify: bool,
        livery_id: str = "",
        log=None,
        capture=None,
        ocr=None,
        entries_loader=None,
        clock=time.perf_counter,
        screen: ScreenProfile = MY_DESIGNS_SCREEN,
        sightings=None,
        inplace: bool = False,
    ) -> None:
        self.hwnd = hwnd
        self.plan = plan
        self.screen = screen
        self.screen_wait = bool(screen_wait)
        self.verify = bool(verify)
        # その場から移動する：位置を確認する設定が入で、その画面で使えるときだけ
        self.inplace = bool(inplace) and self.verify and screen.allow_inplace
        # 続けて届いた移動のとき、前の移動で確認して着いた位置（フォルダーの名前・並びの位置）。読み直しを省くのに使う
        self.known_start: tuple[str, int] | None = None
        # この移動で確認して着いた位置（確認で合ったときだけ）
        self.arrived: tuple[str, int] | None = None
        # 始めに見た選択枠の段（probe で見つけたとき）
        self.probe_row: str = ""
        # 行き先のフォルダーの名前（マイデザインは Livery_*、マイバイナルグループは LayerGroup_*）
        self.livery_id = (normalize_group_id(livery_id) if screen.key == VINYL_GROUPS_SCREEN.key
                          else normalize_livery_id(livery_id))
        self._log = log or (lambda _text: None)
        self.capture = capture if capture is not None else ScreenCapture(hwnd)
        self.ocr = ocr
        self._entries_loader = entries_loader or (lambda: load_screen_entries(screen, suite_save_folder()))
        self._clock = clock
        # 画面の作成者の名前と header の名前の違いを書き留める係（None なら共有の場所のファイルに書く）
        self._sightings = sightings if sightings is not None else record_creator_sighting
        self.layout: TileLayout | None = None
        self.entries: list[DesignEntry] = []
        self._entries_thread: threading.Thread | None = None
        self._owns_ocr = False

    # --- 用意 ---
    @property
    def enabled(self) -> bool:
        return self.screen_wait or self.verify

    def start_background(self) -> None:
        """並びの読み込みと、文字の読み取りの係の起動を、裏で始めます（確認を使うときだけ）。"""
        if not self.verify:
            return

        def load() -> None:
            try:
                self.entries = list(self._entries_loader() or [])
            except Exception:
                self.entries = []

        self._entries_thread = threading.Thread(target=load, daemon=True)
        self._entries_thread.start()
        if self.ocr is None:
            self.ocr = OcrWorker()
            self._owns_ocr = True
            self.ocr.start()

    def _wait_entries(self) -> list[DesignEntry]:
        thread = self._entries_thread
        if thread is not None:
            thread.join(timeout=5.0)
        return self.entries

    @property
    def can_see(self) -> bool:
        return self.layout is not None

    def probe(self, sleep=None, attempts: int = 4) -> bool:
        """今の画面で、選択枠を見つけられるかを試し、撮り方と位置の決め方を決めます。

        マイデザインが出ている時（キーを送る前）に呼びます。見つからなければ False（画面の確認は使いません）。
        """
        if not self.enabled:
            return False
        width, height = self.capture.client_size()
        layouts = tile_layouts(width, height, self.screen)
        if not layouts:
            self._log(f"screen: client size not usable ({width}x{height})")
            return False
        for attempt in range(max(1, attempts)):
            for method in getattr(self.capture, "METHODS", ("screen", "window")):
                for layout in layouts:
                    rect = layout.column_rect()
                    sight = look_for_selection(self.capture.grab(rect, method), layout, rect)
                    if sight is not None:
                        self.capture.method = method
                        self.layout = layout
                        self.probe_row = sight.row
                        self._log(
                            f"screen: selection frame found method={method} layout={layout.name} "
                            f"client={width}x{height} scale={layout.scale:.3f} row={sight.row} frame={sight.client_frame}"
                        )
                        return True
            if attempt + 1 < attempts and sleep is not None and not sleep(0.12):
                return False
        self._log(f"screen: selection frame not found (client={width}x{height}); using fixed waits")
        return False

    def screen_required_reason(self) -> str:
        """画面で確認できないと止める画面（マイバイナルグループ）で、確認できないときの理由。続けてよければ空。

        probe の後、キーを 1 つも送る前に呼びます。
        """
        if not self.screen.require_screen:
            return ""
        if not self.verify:
            return _("マイバイナルグループへの移動には、「移動後に位置を確認して補正する」をオンにしてください（画面で確認せずには送りません）。")
        if self.layout is None:
            return _("FH6 の画面でマイバイナルグループの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイバイナルグループの画面を開き、どれか 1 つを選んだ状態で、もう一度実行してください。")
        return ""

    def check_origin(self, sleep) -> str:
        """開き直した後の選択が、並びの #1 かを題名で確認します（confirm_origin_text の画面だけ）。

        "ok"（#1 だった・確認しない画面）・"unknown"（読めなかった）・"aborted"・それ以外は止める理由の文。
        """
        if not (self.screen.confirm_origin_text and self.verify and self.layout is not None):
            return "ok"
        entries = self._wait_entries()
        if not entries:
            return "unknown"
        sight = self._settle(sleep)
        if sight == "aborted":
            return "aborted"
        if sight is None:
            return "unknown"
        text = self._read(sight)
        location = locate_selection(text, sight.row, entries, 0)
        self._log(f"origin: row={sight.row} result={location.status} index={location.index} {location.detail}")
        if location.status == "match":
            return "ok"
        if location.status == "elsewhere":
            return _("開き直した後の選択が #1 ではありませんでした（画面で読み取った位置: {0}）。移動のキーは送信していません。\nマイバイナルグループは、開き直しても前の位置のままになるのかもしれません。FH6 の画面を確認してください。").format(
                describe_entry(entries, location.index))
        return "unknown"

    # --- (1) マイデザインを開き直した後の待ち ---
    def wait_for_origin(self, sleep, timeout_s: float = SCREEN_WAIT_TIMEOUT_S) -> str:
        """#001U に選択枠が出て落ち着くまで待ちます。"ready"・"timeout"・"aborted" を返します。"""
        layout = self.layout
        if layout is None:
            return "timeout"
        rect = layout.origin_rect()
        started = self._clock()
        stable = 0
        previous = None
        while True:
            sight = look_for_selection(self.capture.grab(rect), layout, rect)
            if sight is not None and sight.row == "U":
                stable = stable + 1 if previous == sight.client_frame else 1
                previous = sight.client_frame
                if stable >= SCREEN_STABLE_COUNT:
                    self._log(f"screen: origin frame ready after {self._clock() - started:.2f}s")
                    return "ready"
            else:
                stable = 0
                previous = None
            if self._clock() - started >= timeout_s:
                self._log(f"screen: origin frame did not appear within {timeout_s:.1f}s")
                return "timeout"
            if not sleep(SCREEN_POLL_S):
                return "aborted"

    # --- (2) 着いた後の確認と補正 ---
    def _settle(self, sleep, timeout_s: float = SCREEN_SETTLE_TIMEOUT_S) -> SelectionSight | None | str:
        """並びの流れが止まって、選択枠の中身が変わらなくなるまで待ち、その時の枠を返します。"""
        layout = self.layout
        if layout is None:
            return None
        rect = layout.column_rect()
        started = self._clock()
        stable = 0
        previous = None
        latest: SelectionSight | None = None
        while True:
            sight = look_for_selection(self.capture.grab(rect), layout, rect)
            if sight is not None:
                latest = sight
                stable = stable + 1 if sight.same_view(previous) else 1
                previous = sight
                if stable >= SCREEN_STABLE_COUNT:
                    return sight
            else:
                stable = 0
                previous = None
            if self._clock() - started >= timeout_s:
                return latest
            if not sleep(SCREEN_POLL_S):
                return "aborted"

    def _read(self, sight: SelectionSight) -> TileText | None:
        if self.ocr is None:
            return None
        try:
            return tile_text_from_lines(self.ocr.read(sight.text_image()))
        except Exception:
            return None

    def expected_index(self, entries: list[DesignEntry]) -> int:
        """行き先の、並びの中の位置（0 始まり）。分からなければ -1。

        Organizer がペイントのフォルダーの名前を渡していれば、その名前で探します
        （レポートを作った後に件数が変わっていても、行き先のペイントは変わらないため）。
        名前が無いときは、行き先の番号の位置を使います。
        """
        if self.livery_id:
            wanted = self.livery_id.casefold()
            for index, entry in enumerate(entries):
                if entry.livery_id.casefold() == wanted:
                    return index
            return -1
        index = self.plan.target.slot - 1
        return index if 0 <= index < len(entries) else -1

    def locate_current(self, sleep) -> InplaceStart:
        """キーを送る前に、今の選択の位置を画面で読みます（その場から移動する設定のとき）。

        マイデザインの画面だと確認する手掛かりは、(1) 左端の列の決まった位置・大きさに、選択の黄色の枠があること
        （probe）と、(2) 枠の題名と日付が、保存データのマイデザインのどれかと合うこと（日付まで合う物だけを数える）。
        枠が無いとき、読めた文字がどれとも合わないときは "stop"（キーを 1 つも送らない。開き直しの ESC → RET も、
        ほかの画面では別の操作になる）。位置を 1 つに決められないときと、枠はあるのに文字を読み直しても読めないときは
        "fallback"（開き直す道へ戻る）。
        続けて届いた移動で、前の移動で着いた位置が分かっているときは、文字の読み直しを省く（枠の段が合うときだけ）。
        """
        if not self.inplace:
            return InplaceStart("fallback", reason=_("その場からの移動はオフになっています"))
        if self.layout is None:
            return InplaceStart("stop", reason=_("FH6 の画面でマイデザインの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開き、どれか 1 つを選んだ状態で、もう一度実行してください。"))
        entries = self._wait_entries()
        if not entries:
            return InplaceStart("stop", reason=_("保存データの場所が分からないか読めないため、FH6 の画面がマイデザインだと確認できず、キーは送信していません（Organizer でレポートを一度作ると設定されます）。"))
        expected = self.expected_index(entries)
        known = self.known_start
        if known is not None and expected >= 0:
            wanted = known[0].casefold()
            index = next((i for i, entry in enumerate(entries) if entry.livery_id.casefold() == wanted), -1)
            if index >= 0 and self.probe_row == ("U" if index % 2 == 0 else "D"):
                self._log(f"inplace: known start index={index} expected={expected} (not read again)")
                return InplaceStart("found", current=index, expected=expected, known=True)
        for attempt in range(INPLACE_READ_ATTEMPTS):
            if attempt and not sleep(INPLACE_READ_RETRY_DELAY_S):
                return InplaceStart("aborted")
            sight = self._settle(sleep)
            if sight == "aborted":
                return InplaceStart("aborted")
            if sight is None:
                return InplaceStart("stop", expected=expected, reason=_("FH6 の画面でマイデザインの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開き、どれか 1 つを選んだ状態で、もう一度実行してください。"))
            text = self._read(sight)
            location = identify_selection(text, sight.row, entries, require_date=True)
            self._log(f"inplace: attempt={attempt} row={sight.row} date={'|'.join(text.dates) if text else ''!r} "
                      f"lines={len(text.lines) if text else 0} "
                      f"result={location.status} index={location.index} expected={expected} {location.detail}")
            if location.status != "unknown":
                break
        if location.status == "unknown":
            self._log(f"inplace: read lines={text.lines if text else []!r}")
            # 文字がほとんど読めない、または枠に日付があるときは、読み取りの失敗と見なして開き直す。
            # はっきり読めたのに日付が無いときは、ほかの画面なので止める
            readable = text is not None and any(normalize_match_text(line) for line in text.lines)
            if expected >= 0 and (not readable or has_date_like_line(text.lines)):
                return InplaceStart("fallback", expected=expected, unread=True, read=read_note(text),
                                    reason=_("選択枠のタイトル・日付を読み取れませんでした"))
            return InplaceStart("stop", expected=expected, reason=inplace_unknown_message(read_note(text)))
        # ここからは、マイデザインの画面だと確かに分かっている
        if expected < 0:
            return InplaceStart("fallback", reason=_("移動先のペイントが保存データの中に見つかりませんでした"))
        if location.status == "ambiguous":
            return InplaceStart("fallback", expected=expected, reason=_("同じタイトル・日付のペイントが並んでいて、今の位置を決められませんでした"))
        return InplaceStart("found", current=location.index, expected=expected)

    def first_key_watcher(self, press, sleep):
        """最初のキーで画面が動いたかを見る係を作ります（キーを送る前に呼ぶ）。今の選択枠を撮れなければ None。

        係は "moved"・"ignored"・"aborted" を返します。左右は、動かなければ 1 回だけ送り直します。上下は、行き過ぎると
        別の部品へ移るおそれがあるので、送り直さずに待つだけです。枠が見えなくなったときは、動いている途中と見なします。
        """
        layout = self.layout
        if layout is None:
            return None
        rect = layout.column_rect()
        before = look_for_selection(self.capture.grab(rect), layout, rect)
        if before is None:
            return None

        def watch(name: str) -> str:
            biggest = 0.0
            for attempt in range(2):
                if attempt and name in ("LEFT", "RIGHT"):
                    press(name)
                started = self._clock()
                while True:
                    sight = look_for_selection(self.capture.grab(rect), layout, rect)
                    if sight is None:
                        self._log(f"first key: {name} attempt={attempt} frame is not visible (moving)")
                        return "moved"
                    change = selection_change(before, sight)
                    biggest = max(biggest, change)
                    if change >= FIRST_KEY_CHANGED_SHARE:
                        self._log(f"first key: {name} moved attempt={attempt} change={change:.3f}")
                        return "moved"
                    if self._clock() - started >= FIRST_KEY_TIMEOUT_S:
                        break
                    if not sleep(SCREEN_POLL_S):
                        return "aborted"
            self._log(f"first key: {name} ignored by FH6 (change={biggest:.4f})")
            return "ignored"

        return watch

    def count_note(self, entries: list[DesignEntry] | None = None) -> str:
        """Organizer が渡した件数と、保存のデータの件数が違うときの知らせ。合っていれば空。"""
        entries = self.entries if entries is None else entries
        if not entries or len(entries) == self.plan.last_slot:
            return ""
        return _("Organizer のレポートの件数（{0}件）と、保存データの件数（{1}件）が合っていません。レポートを作り直してください。").format(
            self.plan.last_slot, len(entries))

    def verify_and_correct(self, press, sleep, interval_s: float, turn_delay_s: float = 0.2,
                           wrap_delay_s: float = 0.0) -> VerifyOutcome:
        """着いた位置を確認し、違っていたら送り直します。

        press(name)：キーを 1 回送る（"LEFT"・"RIGHT"・"DOWN"。その場から移動する設定のときだけ "UP" も）。
        FH6 の前面の確認は press の中で行う。上キーは、画面で下の段にいると読めたときだけ使う。
        sleep(seconds)：待つ。中止されたら False を返す。
        """
        outcome = VerifyOutcome("unverified")
        if not self.verify:
            outcome.reason = _("位置の確認はオフになっています")
            return outcome
        if self.layout is None:
            outcome.reason = _("FH6 の画面から選択枠を見つけられませんでした")
            return outcome
        entries = self._wait_entries()
        if not entries:
            outcome.reason = _("保存データの場所が分からないか、読めませんでした（Organizer でレポートを一度作ると設定されます）")
            return outcome
        expected = self.expected_index(entries)
        if expected < 0:
            outcome.reason = _("移動先のペイントが保存データの中に見つかりませんでした")
            return outcome
        if len(entries) != self.plan.last_slot:
            self._log(f"verify: count differs organizer={self.plan.last_slot} save={len(entries)}")
        expected_row = "U" if expected % 2 == 0 else "D"
        row_fix_used = False
        for attempt in range(VERIFY_MAX_CORRECTIONS + 1):
            for delay in (VERIFY_SETTLE_DELAY_S, VERIFY_RECHECK_DELAY_S):
                if not sleep(delay):
                    outcome.status = "aborted"
                    return outcome
                sight = self._settle(sleep)
                if sight == "aborted":
                    outcome.status = "aborted"
                    return outcome
                if sight is None:
                    outcome.reason = _("FH6 の画面から選択枠を見つけられませんでした")
                    return outcome
                text = self._read(sight)
                location = locate_selection(text, sight.row, entries, expected)
                self._log(
                    f"verify: attempt={attempt} row={sight.row} date={text.date if text else ''!r} "
                    f"lines={len(text.lines) if text else 0} result={location.status} index={location.index} {location.detail}"
                )
                if location.status != "elsewhere":
                    break  # 違う位置に見えたら、流れの途中かもしれないので、もう一度だけ読む
            if location.status == "match":
                outcome.status = "corrected" if outcome.corrections else "match"
                self.arrived = (entries[expected].livery_id, expected)
                self._note_creator(text, entries[expected])
                return outcome
            moves: list[tuple[str, int]] | None
            if location.status == "elsewhere":
                # 上キーと回り込みは、その場から移動する設定のときだけ。上キーは枠が下の段に見えたときだけ
                moves = correction_moves(location.index, expected, len(entries),
                                         allow_up=self.inplace and sight.row == "D")
            elif sight.row == "U" and expected_row == "D" and not row_fix_used:
                # 文字は読めないが、段が違うのは枠の位置から確かに分かる（下キーの取りこぼし）
                moves = [("DOWN", 1)]
                row_fix_used = True
            else:
                outcome.reason = _("選択枠の文字を読み取れませんでした")
                return outcome
            if attempt >= VERIFY_MAX_CORRECTIONS or not moves:
                outcome.status = "mismatch"
                actual = describe_entry(entries, location.index) if location.status == "elsewhere" else "—"
                if moves:
                    outcome.message = _("移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n{2}回送り直しましたが合わないため、中止しました。FH6 の画面で位置を確認してください。").format(
                        actual, describe_entry(entries, expected), outcome.corrections)
                elif self.inplace:
                    outcome.message = _("移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n送り直しでは直せない位置（{2} 列より遠い、または段を読み取れない）のため、中止しました。FH6 の画面で位置を確認してください。").format(
                        actual, describe_entry(entries, expected), VERIFY_MAX_CORRECTION_COLUMNS)
                else:
                    outcome.message = _("移動した位置が、移動先のペイントと合っていません。\n画面で読み取った位置: {0}\n移動先: {1}\n左・右・下の送り直しでは直せない位置（下段から上段、または {2} 列より遠い）のため、中止しました。FH6 の画面で位置を確認してください。").format(
                        actual, describe_entry(entries, expected), VERIFY_MAX_CORRECTION_COLUMNS)
                note = self.count_note(entries)
                if note:
                    outcome.message += "\n\n" + note
                return outcome
            outcome.corrections += 1
            actual_index = location.index if location.status == "elsewhere" else -1

            def counted(_name, _step, _count, _sent) -> None:
                outcome.keys_sent += 1

            sent = send_moves(moves, press, sleep, interval_s, turn_delay_s, wrap_delay_s,
                              wrap_press_number(actual_index, moves, len(entries)) if actual_index >= 0 else 0, counted)
            if sent is None:
                outcome.status = "aborted"
                return outcome
            self._log(f"verify: correction {outcome.corrections} sent {moves}")
        return outcome

    def _note_creator(self, text: TileText | None, entry: DesignEntry) -> None:
        """画面の作成者の名前が header と違って見えたら、同じ作成者かもしれない組として書き留めます（失敗しても続ける）。"""
        if text is None or not entry.creator:
            return
        try:
            screen_name = screen_creator_name(text.lines, entry)
            if screen_name:
                self._log(f"creator: header and screen differ ({len(entry.creator)} / {len(screen_name)} chars)")
                self._sightings(entry.creator, screen_name, entry.livery_id, self.screen.key)
        except Exception as exc:
            self._log(f"creator: not recorded ({type(exc).__name__})")

    def close(self) -> None:
        if self._owns_ocr and self.ocr is not None:
            try:
                self.ocr.close()
            except Exception:
                pass
            self.ocr = None


# =====================================================================
# マイデザインの全件確認（#1 から最後まで見て回り、保存データの並び・作成者の今の名前と比べる）
# =====================================================================
# 選んだペイントは左端の列に来て、その右にも 3 列が全部見える。1 画面で 4 列 × 上下 2 段＝8 枚を読み、
# 右キーを 4 回送って次の 8 枚へ進む。読んだ題名・日付から今の位置を割り出すので、キーの取りこぼしがあっても続けられる。
CHECK_COLUMNS = 4
CHECK_COLUMN_PITCH = 276.7  # 列の間（中身 1600 の幅の窓での値）
CHECK_BASE_WINDOW = 8  # 行き先の前後、この枚数までのずれは、いつも比べる
CHECK_WIDE_WINDOW = 80
CHECK_SPLIT_WINDOW = 3  # 画面の途中のずれとして見る枚数
CHECK_SPLIT_COST = 1.0
CHECK_RETRY_DELAY_S = 0.3
CHECK_MAX_STALLS = 3


@dataclass
class CheckResult:
    """全件確認の結果。番号は保存データの並びの位置（0 始まり）。"""
    total: int = 0
    seen: set[int] = field(default_factory=set)  # 画面の題名・日付が合ったペイント
    unread: set[int] = field(default_factory=set)  # 画面のその位置にあるが、文字が読めない・合わないペイント
    shifts: list[int] = field(default_factory=list)  # 画面の並びが保存データとずれた所
    renamed: list[tuple[str, str, str]] = field(default_factory=list)  # (header の名前, 画面の名前, フォルダーの名前)
    error: str = ""
    aborted: bool = False

    @property
    def missing(self) -> list[int]:
        """保存データにあるのに、画面で見つからなかったペイント。"""
        return [index for index in range(self.total) if index not in self.seen and index not in self.unread]

    @property
    def renamed_creators(self) -> list[tuple[str, str]]:
        # I と l のような読み違いは、多く読めたほうの 1 つにまとめる
        counts: dict[tuple[str, str], dict[str, int]] = {}
        for header, screen, _item in self.renamed:
            names = counts.setdefault((header, confusable_fold(screen)), {})
            names[screen] = names.get(screen, 0) + 1
        return sorted(((header, max(names, key=lambda name: names[name])) for (header, _fold), names in counts.items()),
                      key=lambda pair: (pair[0].casefold(), pair[1].casefold()))


def check_grid_rect(layout: TileLayout) -> tuple[int, int, int, int]:
    """左の 4 列（上下 2 段）の範囲。"""
    left, top, right, bottom = layout.column_rect()
    return left, top, min(layout.client_width, int(right + (CHECK_COLUMNS - 1) * CHECK_COLUMN_PITCH * layout.scale)), bottom


def check_tile_images(image: ScreenImage, layout: TileLayout, *, inset_ratio: float = 0.03,
                      with_date: bool = True) -> list[ScreenImage]:
    """check_grid_rect をキャプチャした画像から、8 枚の題名・作成者（と日付）の帯を、並びの順に切り出します。"""
    origin_x, origin_y, _right, _bottom = check_grid_rect(layout)
    size, profile = layout.frame_size, layout.profile
    inset = size * inset_ratio
    images = []
    for column in range(CHECK_COLUMNS):
        for row in ("U", "D"):
            left, top, _r, _b = layout.frame_rect(row)
            left += column * CHECK_COLUMN_PITCH * layout.scale - origin_x
            top -= origin_y
            title = image.crop(left + inset, top + inset, left + size - inset, top + size * profile.title_band_ratio)
            if with_date:
                date = image.crop(left + inset, top + size * (1.0 - profile.date_band_ratio),
                                  left + size - inset, top + size - inset)
                title = stack_images(title, date, max(4, title.height // 6))
            images.append(title)
    return images


def align_tiles(texts: list[TileText | None], entries: list[DesignEntry], expected: int) -> tuple[tuple[int, int] | None, dict[int, int]]:
    """読んだ 8 枚が、並びのどこから始まるか（画面の前半・後半。ずれが無ければ同じ）と、合った枚の {何枚目: 並びの位置}。

    分からなければ None。
    """
    scores: dict[tuple[int, int], EntryScore] = {}

    def score(number: int, index: int) -> EntryScore | None:
        text = texts[number]
        if text is None or not text.lines or not 0 <= index < len(entries):
            return None
        if (number, index) not in scores:
            scores[number, index] = score_entry(text, entries[index])
        return scores[number, index]

    def fit(base: int) -> tuple[int, float]:
        found = [value for value in (score(number, base + number) for number in range(len(texts)))
                 if value is not None and value.confident]
        return len(found), sum(value.total for value in found)

    # 後で出る候補より、行き先に近い物を選ぶ（同じ点のとき）
    def best_of(bases) -> int:
        return max(bases, key=lambda base: (round(fit(base)[1], 1), -abs(base - expected)))

    readable = sum(1 for text in texts if text is not None and text.lines)
    if not readable:
        return None, {}
    best = expected
    for window in (CHECK_BASE_WINDOW, CHECK_WIDE_WINDOW):
        best = best_of(range(expected - window, expected + window + 1))
        in_range = sum(1 for number in range(len(texts)) if score(number, best + number) is not None)
        if fit(best)[0] * 2 > min(readable, in_range or readable):
            break
    if not fit(best)[0]:
        return None, {}
    # 画面の途中から並びがずれていないか：前半と後半で違う始まりにしたほうが、はっきり良く合うなら分ける
    def points(base: int, numbers: range) -> float:
        values = (score(number, base + number) for number in numbers)
        return sum(value.total for value in values if value is not None and value.confident)

    count = len(texts)
    choices = [(points(best, range(count)), 0, best, best)]
    near = range(best - CHECK_SPLIT_WINDOW, best + CHECK_SPLIT_WINDOW + 1)
    choices += [(points(first, range(split)) + points(last, range(split, count)) - CHECK_SPLIT_COST, -split, first, last)
                for split in range(1, count) for first in near for last in near if first != last]
    _points, split, first, last = max(choices, key=lambda choice: (round(choice[0], 2), -abs(choice[2] - expected), choice[1]))
    matched: dict[int, int] = {}
    for number in range(count):
        index = (first if number < -split else last) + number
        value = score(number, index)
        if value is not None and value.confident and index not in matched.values():
            matched[number] = index
    return (first, last), matched


class FullCheck:
    """#1 が選ばれている状態から、最後のペイントまで見て回ります。送るのは左・右だけです。"""

    def __init__(self, assist: "ScreenAssist", press, sleep, interval_s: float, progress=None) -> None:
        self.assist = assist
        self.press = press
        self.sleep = sleep
        self.interval_s = interval_s
        self.progress = progress or (lambda _done, _total: None)

    def _read_tiles(self) -> list[TileText | None] | str | None:
        """並びの流れが止まるのを待って、8 枚を読みます。"aborted"・None（枠が見つからない）・読んだ文字。"""
        assist = self.assist
        sight = assist._settle(self.sleep)
        if sight == "aborted":
            return "aborted"
        layout = assist.layout
        image = assist.capture.grab(check_grid_rect(layout)) if sight is not None and sight.row == "U" else None
        if image is None:
            return None
        self._image = image
        return [tile_text_from_lines(assist.ocr.read(tile)) for tile in check_tile_images(image, layout)]

    def _note_names(self, texts, matched: dict[int, int], entries: list[DesignEntry], result: CheckResult) -> None:
        """画面の作成者の名前が header と違うとき、別の切り出し方でもう一度読み、同じ名前に読めた物だけを残します。"""
        again: list[ScreenImage] | None = None
        for number, index in matched.items():
            entry = entries[index]
            if index in result.seen or texts[number] is None:
                continue
            name = screen_creator_name(texts[number].lines, entry)
            if not name:
                continue
            if again is None:
                again = check_tile_images(self._image, self.assist.layout, inset_ratio=0.02, with_date=False)
            if screen_creator_name(self.assist.ocr.read(again[number]) or [], entry) == name:
                result.renamed.append((entry.creator, name, entry.livery_id))

    def run(self) -> CheckResult:
        entries = self.assist._wait_entries()
        result = CheckResult(total=len(entries))
        if not entries:
            result.error = _("保存データの場所が分からないか、読めませんでした（Organizer でレポートを一度作ると設定されます）")
            return result
        expected, previous, stalls, stepped_back = 0, None, 0, False
        while True:
            for attempt in range(2):
                texts = self._read_tiles()
                if texts == "aborted":
                    result.aborted = True
                    return result
                bases, matched = align_tiles(texts, entries, expected) if texts else (None, {})
                if bases == (expected, expected) and len(matched) >= min(len(texts), len(entries) - expected):
                    break
                # 流れの途中や、文字が出そろう前かもしれないので、1 回だけ読み直す
                if attempt == 0 and not self.sleep(CHECK_RETRY_DELAY_S):
                    result.aborted = True
                    return result
            if bases is None:
                result.error = _("#{0} の辺りで、FH6 の画面のペイントを読み取れませんでした。").format(expected + 1)
                return result
            base, last = bases
            self.assist._log(f"full check: expected={expected} base={base},{last} matched={len(matched)}")
            self._note_names(texts, matched, entries, result)
            result.seen.update(matched.values())
            for number in range(len(texts)):
                if number not in matched and 0 <= last + number < len(entries) and texts[number] is not None:
                    result.unread.add(last + number)
            result.unread -= result.seen
            self.progress(min(len(entries), last + len(texts)), len(entries))
            # 読んでいない所を飛び越えていたら、1 回だけ左へ戻って読み直す
            gap = [index for index in range(max(0, expected), min(base, len(entries)))
                   if index not in result.seen and index not in result.unread]
            if gap and not stepped_back:
                stepped_back = True
                key, presses = "LEFT", min(CHECK_COLUMNS, (base - gap[0] + 1) // 2)
                expected = base - presses * 2
            else:
                if (base - expected) % 2:
                    result.shifts.append(max(0, min(base, expected)))
                if base != last:
                    result.shifts.append(next((index for number, index in matched.items() if index - number == last), base))
                stepped_back = False
                if last + len(texts) >= len(entries):
                    return result
                stalls = stalls + 1 if last == previous else 0
                if stalls >= CHECK_MAX_STALLS:
                    result.error = _("#{0} の辺りで、右キーを送っても FH6 の画面が進みませんでした。").format(last + 1)
                    return result
                previous = last
                key, presses = "RIGHT", CHECK_COLUMNS
                expected = last + presses * 2
            for _step in range(presses):
                self.press(key)
                if not self.sleep(self.interval_s):
                    result.aborted = True
                    return result
            if not self.sleep(VERIFY_SETTLE_DELAY_S):
                result.aborted = True
                return result


def check_number_list(indexes: list[int], limit: int = 30) -> str:
    text = ", ".join(f"#{index + 1}" for index in indexes[:limit])
    return text + (" …" if len(indexes) > limit else "")


def check_report(result: CheckResult, seconds: float) -> str:
    """全件確認の結果の文。"""
    if result.error:
        return _("途中で止まりました。") + "\n" + result.error
    lines = [_("{0} 件を確認しました（{1} 分 {2} 秒）。").format(result.total, int(seconds) // 60, int(seconds) % 60), ""]
    missing, unread = result.missing, sorted(result.unread)
    if not missing and not result.shifts:
        lines.append(_("並び：保存データと同じでした。"))
    else:
        if result.shifts:
            lines.append(_("並びがずれた所：{0}").format(check_number_list(result.shifts)))
        if missing:
            lines.append(_("画面で見つからなかったペイント（{0} 件）：{1}").format(len(missing), check_number_list(missing)))
    if unread:
        lines.append(_("タイトル・日付を読み取れなかったペイント（{0} 件）：{1}").format(len(unread), check_number_list(unread)))
    renamed = result.renamed_creators
    lines.append("")
    if renamed:
        lines.append(_("名前が変わった作成者（{0} 組）。Organizer の「作成者のまとめ」の候補に表示されます：").format(len(renamed)))
        lines += [f"  {header} → {screen}" for header, screen in renamed]
    else:
        lines.append(_("名前が変わった作成者は見つかりませんでした。"))
    return "\n".join(lines)


def reopen_timeout_message(assist: "ScreenAssist | None") -> str:
    """開き直した後に選択枠が出なかったときの知らせ（画面ごと）。"""
    if assist is not None and assist.screen.key == VINYL_GROUPS_SCREEN.key:
        return _("マイバイナルグループの画面（#1 の選択枠）を {0:.0f} 秒待っても確認できなかったため、移動キーは送信していません。\nFH6 の画面を確認してから、もう一度実行してください。").format(SCREEN_WAIT_TIMEOUT_S)
    return _("マイデザインの画面（#001U の選択枠）を {0:.0f} 秒待っても確認できなかったため、移動キーは送信していません。\nFH6 の画面を確認してから、もう一度実行してください。").format(SCREEN_WAIT_TIMEOUT_S)


def wait_after_reopen(assist: "ScreenAssist | None", reset_ret_delay_s: float, sleep) -> str:
    """マイデザインを開き直す RET の後の待ち。"ok"・"aborted"・"timeout" を返します。

    画面を見て待つ設定で、枠を見つけられる窓なら、#001U に枠が出て落ち着くまで待ちます。
    画面を見られないときは、決まった待ち（設定の値と 1.5 秒の大きい方）を使います。設定がオフなら、設定の値のままです。
    """
    if assist is None or not assist.screen_wait:
        return "ok" if sleep(reset_ret_delay_s) else "aborted"
    if not assist.can_see:
        return "ok" if sleep(max(reset_ret_delay_s, SCREEN_FALLBACK_RET_DELAY_S)) else "aborted"
    result = assist.wait_for_origin(sleep)
    if result == "ready":
        return "ok" if sleep(SCREEN_READY_EXTRA_S) else "aborted"
    return result


def read_note(text: TileText | None) -> str:
    """知らせに添える、画面で読み取った内容（重なりを除いて、始めの数行だけ）。読めなければ空。"""
    lines: list[str] = []
    for line in text.lines if text else []:
        if line not in lines:
            lines.append(line)
    note = " / ".join(lines[:5])
    return note if len(note) <= 160 else note[:160] + "…"


def inplace_unknown_message(read: str = "") -> str:
    """選択枠の文字から、マイデザインの画面だと確認できなかったときの知らせ。"""
    shown = _("画面で読み取った内容: {0}").format(read or _("（なし）"))
    return shown + "\n\n" + _("選択枠のタイトル・日付が、保存データのマイデザインのどれとも合わず（または読み取れず）、FH6 の画面がマイデザインだと確認できなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開いてから、もう一度実行してください。")


def decide_inplace_route(assist: "ScreenAssist", sleep,
                         reset_origin: bool) -> tuple[InplaceStart, list[tuple[str, int]] | None]:
    """その場から移動するときの、今の位置と送るキーの並び。使えないときは並びが None（開き直す道へ戻る）。"""
    start = assist.locate_current(sleep)
    if start.unread and not reset_origin:
        # 開き直さない設定では #001U にいるとも限らないので、数えずに止める
        return InplaceStart("stop", expected=start.expected, reason=inplace_unknown_message(start.read)), None
    if start.status != "found":
        return start, None  # fallback・stop・aborted
    if start.current == start.expected:
        return start, []
    # 今の位置は、画面の枠の段と合う候補から決めたので、下の段と読めたときだけ上キーが入る
    moves = route_moves(start.current, start.expected, len(assist.entries), allow_up=True)
    if moves is None:
        return InplaceStart("fallback", start.current, start.expected,
                            _("現在の位置から移動先への経路を作成できませんでした")), None
    return start, moves


def keys_ignored_message() -> str:
    """FH6 がキーに反応せず、開き直す設定もオフのときの知らせ。"""
    return _("FH6 が移動キーに反応しなかったため、中止しました。\nFH6 でマイデザインを開き直してから、もう一度実行してください（「#001Uへ戻す」をオンにすると、Bridge が自動で開き直します）。")


def route_note(start: "InplaceStart | None", reset_origin: bool) -> str:
    """完了のメッセージに添える、どちらの道で移動したかの短い文。その場からの移動がオフなら空。"""
    if start is None:
        return ""
    if start.status == "found" and start.known:
        return _(" / その場から移動（#{0} から。前の移動で着いた位置）").format(start.current + 1)
    if start.status == "found":
        return _(" / その場から移動（#{0} から）").format(start.current + 1)
    if reset_origin:
        return _(" / 開き直して #001U から移動（その場から移動しなかった理由: {0}）").format(start.reason)
    return _(" / #001U から移動（その場から移動しなかった理由: {0}）").format(start.reason)


def verify_note(outcome: "VerifyOutcome | None") -> str:
    """完了のメッセージに添える、確認の結果の短い文。"""
    if outcome is None:
        return ""
    if outcome.status == "match":
        return _(" / 画面で位置を確認しました")
    if outcome.status == "corrected":
        return _(" / 画面で位置を確認し、{0}回送り直して合わせました").format(outcome.corrections)
    if outcome.status == "unverified":
        return _(" / 画面での確認はしていません（{0}）").format(outcome.reason)
    return ""


def play_alert_sound() -> None:
    """知らせの音（Windows の注意の音）。鳴らせなくても続けます。"""
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        pass


def _work_area_rect(win) -> tuple[int, int, int, int]:
    """作業領域（タスクバーを除いた主の画面）の (左, 上, 右, 下)。分からなければ画面全体。"""
    if sys.platform == "win32":
        try:
            from ctypes import wintypes
            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight()


def fit_window_to_content(win) -> tuple[int, int]:
    """窓の大きさを中身が求める大きさ（Tk の reqwidth・reqheight）に合わせ、作業領域の中に置く（2026-11-21）。

    収まるときは位置だけを決める（大きさは Tk に任せるので、中身の配置や文の長さが変わっても自動で合う）。
    作業領域より大きいときだけ、大きさを作業領域に合わせる。決めた大きさ（幅・高さ）を返す。
    """
    win.update_idletasks()
    required_width, required_height = win.winfo_reqwidth(), win.winfo_reqheight()
    left, top, right, bottom = _work_area_rect(win)
    work_width, work_height = right - left, bottom - top
    width, height = min(required_width, work_width), min(required_height, work_height)
    x = left + max(0, (work_width - width) // 2)
    y = top + max(0, (work_height - height) // 3)
    if (width, height) == (required_width, required_height):
        win.geometry(f"+{x}+{y}")
    else:
        win.geometry(f"{width}x{height}+{x}+{y}")
    return width, height


class NavigatorApp:
    def __init__(self, root: tk.Tk, args: argparse.Namespace) -> None:
        self.root = root
        self.root.title(f"{APP_NAME} {APP_VERSION}")
        self.root.resizable(False, False)
        # Viewer・Organizer と共有するテーマ（ライト・ダーク・システム設定）
        self._theme, self._suite_writable = load_suite_theme()
        apply_gui_theme(self.root, self._theme)

        self.running = False
        self.abort_requested = False
        self.pending_ipc_payload = None
        self._shared_settings_save_job = None

        self.target_var = tk.StringVar(value=args.target or "")
        self.last_slot_var = tk.StringVar(value=str(args.last_slot) if args.last_slot else "")
        self.interval_var = tk.StringVar(value=str(args.interval_ms))
        self.switch_delay_var = tk.StringVar(value=str(args.switch_delay_ms))
        self.turn_delay_var = tk.StringVar(value=str(args.turn_delay_ms))
        self.wrap_delay_var = tk.StringVar(value=str(args.wrap_delay_ms))
        self.reset_origin_var = tk.BooleanVar(value=bool(getattr(args, "reset_origin", False)))
        self.reset_esc_delay_var = tk.StringVar(value=str(getattr(args, "reset_esc_delay_ms", 500.0)))
        self.reset_ret_delay_var = tk.StringVar(value=str(getattr(args, "reset_ret_delay_ms", SHARED_MOVE_SETTINGS_DEFAULTS["reset_ret_delay_ms"])))
        self.screen_wait_var = tk.BooleanVar(value=bool(getattr(args, "screen_wait", SHARED_MOVE_SETTINGS_DEFAULTS["screen_wait"])))
        self.verify_position_var = tk.BooleanVar(value=bool(getattr(args, "verify_position", SHARED_MOVE_SETTINGS_DEFAULTS["verify_position"])))
        self.inplace_move_var = tk.BooleanVar(value=bool(getattr(args, "inplace_move", SHARED_MOVE_SETTINGS_DEFAULTS["inplace_move"])))
        # キーの送り方（共通設定。既定は FH6 を前面に表示せずに送る）
        self.send_mode_var = tk.StringVar(value=normalize_send_mode(
            getattr(args, "send_mode", None), SHARED_MOVE_SETTINGS_DEFAULTS["send_mode"]))
        # Organizer が渡した、行き先のペイントのフォルダーの名前（行き先の番号と組で持つ。手で番号を変えたら使わない）
        self._livery_hint: tuple[int, str] | None = None
        self._screen_hint: tuple[int, str] | None = None
        # 文字の読み取りの係。Bridge の画面を開いている間は 1 つを使い回し、閉じるときに終える
        self._ocr_worker: OcrWorker | None = None
        self._remember_livery_hint(args.target or "", getattr(args, "livery", ""),
                                   getattr(args, "screen", ""), getattr(args, "group", ""))
        self.plan_var = tk.StringVar(value=_("移動先と最終実スロット番号を入力してください。"))
        self.operation_var = tk.StringVar(value=_("操作: —"))
        self.status_var = tk.StringVar(value=_(WAITING_STATUS_TEXT))
        # 移動の途中で選んだ言語（移動が終わってから画面に反映する）
        self._pending_language: str | None = None
        # Organizer連携欄で _build_ui() 中に参照するため、UI構築前に初期化する。
        self.protocol_status_var = tk.StringVar(value=_("Organizer連携: 確認中"))
        self.execution_format_var = tk.StringVar(value=_("実行形式: {0}").format(execution_format_label()))
        self.protocol_target_var = tk.StringVar(value=_("連携登録先: 確認中"))

        self._build_ui()
        self._bind_events()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._center_window()
        self.refresh_protocol_status()
        self.update_preview()
        self.root.after(IPC_POLL_MS, self._poll_ipc_commands)
        if bool(getattr(args, "check_all", False)):
            self.root.after(350, self.start_full_check)
        elif bool(getattr(args, "autostart", False)):
            self.root.after(350, self.start_move)

    def _poll_ipc_commands(self) -> None:
        """短い間だけ起動した 2 つ目の Bridge が書いた依頼を受け取る。"""
        try:
            queue = ipc_queue_dir()
            if queue.exists():
                commands = sorted(queue.glob(f"{IPC_COMMAND_PREFIX}*.json"), key=lambda p: p.name)
                for path in commands[:20]:
                    try:
                        payload = json.loads(path.read_text(encoding="utf-8"))
                    except Exception:
                        payload = None
                    finally:
                        try:
                            path.unlink()
                        except OSError:
                            pass
                    if isinstance(payload, dict):
                        self._handle_ipc_payload(payload)
        finally:
            try:
                self.root.after(IPC_POLL_MS, self._poll_ipc_commands)
            except tk.TclError:
                pass

    def _handle_ipc_payload(self, payload: dict) -> None:
        action = str(payload.get("action") or "move").casefold()
        if action == "activate":
            try:
                self.root.deiconify()
                self.root.lift()
                self.root.focus_force()
            except tk.TclError:
                pass
            return

        if action == "check":
            # Organizer の「作成者のまとめ」から。動いている間は何もしない（ボタンと同じ）
            self.root.lift()
            self.start_full_check()
            return

        if self.running:
            # FH6 へ送っている途中の並びは止めない。依頼は一番新しい物だけを残す。
            self.pending_ipc_payload = payload
            self.status_var.set(_("Organizerから新しい移動指示を受信しました。現在の移動完了後に実行します。"))
            return
        self._apply_ipc_move_payload(payload)

    def _remember_livery_hint(self, target: str, livery: object, screen: object = "", group: object = "") -> None:
        profile = screen_profile(screen)
        livery_id = normalize_group_id(group) if profile.key == VINYL_GROUPS_SCREEN.key else normalize_livery_id(livery)
        self._livery_hint = None
        self._screen_hint = None
        try:
            slot = parse_target(str(target)).slot
        except ValueError:
            return
        if livery_id:
            self._livery_hint = (slot, livery_id)
        if profile.key != MY_DESIGNS_SCREEN.key:
            # 画面の種類は、受け渡しで届いた行き先のままのときだけ使う（手で番号を替えたらマイデザイン）
            self._screen_hint = (slot, profile.key)

    def _apply_ipc_move_payload(self, payload: dict) -> None:
        target = str(payload.get("target") or "").strip()
        last_slot = payload.get("last_slot")
        if target:
            self.target_var.set(target)
            self._remember_livery_hint(target, payload.get("livery"), payload.get("screen"), payload.get("group"))
        if last_slot not in (None, ""):
            self.last_slot_var.set(str(last_slot))
        self.reset_origin_var.set(bool(payload.get("reset_origin", False)))
        for key, variable in (
            ("interval_ms", self.interval_var),
            ("switch_delay_ms", self.switch_delay_var),
            ("turn_delay_ms", self.turn_delay_var),
            ("wrap_delay_ms", self.wrap_delay_var),
            ("reset_esc_delay_ms", self.reset_esc_delay_var),
            ("reset_ret_delay_ms", self.reset_ret_delay_var),
        ):
            value = payload.get(key)
            if value not in (None, ""):
                variable.set(f"{float(value):g}")
        self.update_preview()
        if bool(payload.get("autostart", True)):
            self.root.after(80, self.start_move)

    def _follow_width(self, label: ttk.Label) -> ttk.Label:
        """文の折り返し幅を、置かれた幅（枠の幅）に合わせる（2026-11-21）。

        窓の幅は、見出しなど折り返さない項目で決まる。説明の文はその幅いっぱいまで使い、
        枠の右側が空いたまま窓が縦に長くなるのを防ぐ。文が変わったときも、置かれた幅に合わせ直す。
        """
        self._wrapping_labels.append(label)
        label.bind("<Configure>", lambda event, widget=label: self._set_wrap_length(widget, event.width), add="+")
        return label

    @staticmethod
    def _horizontal_padding(label) -> int:
        """項目の左右の余白（padding）の合計。分からなければ 0。"""
        try:
            values = [int(float(str(value))) for value in label.tk.splitlist(label.cget("padding"))]
        except Exception:
            return 0
        if not values:
            return 0
        if len(values) < 4:
            return 2 * values[0]
        return values[0] + values[2]

    @classmethod
    def _set_wrap_length(cls, label, width: int) -> None:
        """折り返し幅を「置かれた幅 − 項目の左右の余白 − 縁の分」にする。

        項目の余白と縁の分を引くので、折り返した文が置かれた幅を超えず、窓を少しずつ広げ続けることはない。
        """
        target = int(width) - cls._horizontal_padding(label) - WRAP_MARGIN
        if target < WRAP_MIN:
            return
        try:
            current = int(float(str(label.cget("wraplength")) or 0))
        except (TypeError, ValueError, tk.TclError):
            current = 0
        if abs(current - target) > 2:
            label.configure(wraplength=target)

    def _build_ui(self) -> None:
        self._wrapping_labels: list[ttk.Label] = []
        outer = ttk.Frame(self.root, padding=14)
        outer.grid(sticky="nsew")
        # 言語を変えたときは、この枠ごと消して作り直す（入力の値は枠の外の変数に持つので残る）
        self._outer = outer

        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        try:
            small_icon = tk.PhotoImage(data=APP_ICON_B64).subsample(3, 3)
            self._header_icon = small_icon
            ttk.Label(header, image=small_icon).pack(side="left", padx=(0, 8))
        except Exception:
            pass
        header_text = ttk.Frame(header)
        header_text.pack(side="left", fill="x", expand=True)
        if SUITE_TK_THEME is not None:
            # 表示テーマ（Viewer・Organizer と共有。すぐに反映）
            theme_box = ttk.Frame(header)
            theme_box.pack(side="right", anchor="ne")
            # 言語（Viewer・Organizer と共有。選ぶとすぐに、この画面を新しい言語で作り直す）
            ttk.Label(theme_box, text=_("言語")).pack(side="left")
            self._language_labels = dict(BRIDGE_LANGUAGES)
            self.language_var = tk.StringVar(value=self._language_labels[BRIDGE_LANGUAGE])
            language_combo = ttk.Combobox(
                theme_box,
                textvariable=self.language_var,
                values=[label for _code, label in BRIDGE_LANGUAGES],
                state="readonly",
                width=9,
            )
            language_combo.pack(side="left", padx=(8, 12))
            language_combo.bind("<<ComboboxSelected>>", self._on_language_selected)
            ttk.Label(theme_box, text=_("表示テーマ")).pack(side="left")
            self.theme_var = tk.StringVar(value=_(THEME_LABELS[self._theme]))
            theme_combo = ttk.Combobox(
                theme_box,
                textvariable=self.theme_var,
                values=[_(THEME_LABELS[code]) for code in THEME_CODES],
                state="readonly",
                width=12,
            )
            theme_combo.pack(side="left", padx=(8, 0))
            theme_combo.bind("<<ComboboxSelected>>", self._on_theme_selected)
        ttk.Label(
            header_text,
            text=f"{APP_NAME} {APP_VERSION}",
            font=(GUI_FONT_FAMILY, GUI_TITLE_FONT_SIZE, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header_text,
            text=_("リセットオフ時はFH6「マイデザイン」のカーソルを 001U にしてから実行してください。"),
        ).pack(anchor="w", pady=(2, 0))

        settings = ttk.LabelFrame(outer, text=_("入力・共通移動設定"), padding=10)
        settings.grid(row=1, column=0, sticky="ew")
        # 設定は 2 つずつ横に並べる（2026-11-21。文字を大きくしても、窓が縦に長くなりすぎないように）。
        # 右の組の後ろを枠の幅まで広げる（区切り線と説明の文が、枠の幅いっぱいを使う）
        settings.columnconfigure(3, weight=1)

        def setting_row(row: int, pair: int, label: str, variable: tk.StringVar, width: int, unit: str, note: str):
            column = pair * 2
            ttk.Label(settings, text=label).grid(row=row, column=column, sticky="e",
                                                 padx=((24 if pair else 0), 10), pady=4)
            group = ttk.Frame(settings)
            group.grid(row=row, column=column + 1, sticky="w", pady=4)
            entry = ttk.Entry(group, textvariable=variable, width=width)
            entry.pack(side="left")
            if unit:
                ttk.Label(group, text=unit).pack(side="left", padx=(6, 0))
            if note:
                # 補足は長いとき（英語など）だけ折り返す（2 列にしても窓が横に広がりすぎないように）
                ttk.Label(group, text=note, style="Muted.TLabel", wraplength=SETTING_NOTE_WRAP,
                          justify="left").pack(side="left", padx=(8, 0))
            return entry

        self.target_entry = setting_row(0, 0, _("移動先"), self.target_var, 18, "", "537 / #269U")
        setting_row(0, 1, _("最終実スロット番号"), self.last_slot_var, 18, "", _("例: 810（最大1000）"))
        ttk.Separator(settings, orient="horizontal").grid(
            row=1, column=0, columnspan=4, sticky="ew", pady=8
        )
        setting_row(2, 0, _("FH6切替後の待ち時間"), self.switch_delay_var, 10, "ms", _("前面に表示して送るときだけ。初期値500"))
        setting_row(2, 1, _("キー間隔"), self.interval_var, 10, "ms", _("安定性を優先した初期値50"))
        setting_row(3, 0, _("横→上下の待ち時間"), self.turn_delay_var, 10, "ms", _("例: 200"))
        setting_row(3, 1, _("左循環後の追加待ち"), self.wrap_delay_var, 10, "ms", _("001→最終列の直後だけ。初期値400"))
        ttk.Separator(settings, orient="horizontal").grid(
            row=4, column=0, columnspan=4, sticky="ew", pady=8
        )
        reset_group = ttk.Frame(settings)
        reset_group.grid(row=5, column=0, columnspan=4, sticky="w", pady=(0, 3))
        ttk.Checkbutton(
            reset_group,
            text=_("移動前にマイデザインを開き直して #001U へ戻す（ESC → RET）"),
            variable=self.reset_origin_var,
        ).pack(side="left")
        setting_row(6, 0, _("ESC後の待ち時間"), self.reset_esc_delay_var, 10, "ms", _("初期値500"))
        setting_row(6, 1, _("RET後の待ち時間"), self.reset_ret_delay_var, 10, "ms", _("初期値1000。再入場後の待機"))
        # 画面を見て待つ・着いた位置を確認する（2026-12）
        # 窓が縦に長くなりすぎないように、2 つを 1 行に並べる
        screen_group = ttk.Frame(settings)
        screen_group.grid(row=7, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Checkbutton(
            screen_group,
            text=_("画面の確認: RET後は選択枠が表示されるまで待つ"),
            variable=self.screen_wait_var,
        ).pack(side="left")
        ttk.Checkbutton(
            screen_group,
            text=_("画面の確認: 移動後に位置を確認して補正する（2回まで）"),
            variable=self.verify_position_var,
        ).pack(side="left", padx=(18, 0))
        # その場から移動する（2026-12。位置を確認する設定が切のときは使えない）
        inplace_group = ttk.Frame(settings)
        inplace_group.grid(row=8, column=0, columnspan=4, sticky="w", pady=(3, 0))
        self.inplace_check = ttk.Checkbutton(
            inplace_group,
            text=_("その場から移動する（マイデザインを開き直さない）"),
            variable=self.inplace_move_var,
        )
        self.inplace_check.pack(side="left")
        self.inplace_note_var = tk.StringVar(value="")
        ttk.Label(inplace_group, textvariable=self.inplace_note_var, style="Muted.TLabel").pack(side="left", padx=(10, 0))
        self._refresh_inplace_state()
        # キーの送り方（2026-12。既定は前面に表示せずに送る。うまく届かないときの予備に、前面に表示して送る）
        send_group = ttk.Frame(settings)
        send_group.grid(row=9, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(send_group, text=_("キーの送り方")).pack(side="left")
        ttk.Radiobutton(
            send_group,
            text=_("FH6を前面に表示せずに送る（既定）"),
            value=SEND_MODE_BACKGROUND,
            variable=self.send_mode_var,
        ).pack(side="left", padx=(10, 0))
        ttk.Radiobutton(
            send_group,
            text=_("FH6を前面に表示して送る（予備）"),
            value=SEND_MODE_FOREGROUND,
            variable=self.send_mode_var,
        ).pack(side="left", padx=(18, 0))

        self._follow_width(ttk.Label(
            settings,
            text=(
                _("「FH6へ移動」は、選んだ送り方でFH6へキーを送ります。「前面に表示せずに送る」（既定）では、FH6がほかのウィンドウの後ろにあっても動作します（FH6を最小化しているときは送れません）。「前面に表示して送る」では、FH6を前面化してから送ります。通常移動は左・右・下のみ、リセットオン時だけ固定の ESC → RET を移動前に1回実行します。\n「その場から移動する」がオンのときは、移動の前に今の位置を画面で読み、差の分だけ送ります。下の段から上の段へ移るときだけ上キーを1回送ります。FH6の画面がマイデザインだと確認できないときは、キーを1つも送らずに中止します。\n画面の確認がオンのときは、FH6のウィンドウの左端の列（選択枠の付近）だけをキャプチャし、タイトル・日付を読み取ります（FH6がほかのウィンドウの後ろにあってもキャプチャできます。外部へは送りません）。\n画面をキャプチャできない・読み取れないときは、設定された間隔でキー入力を送るだけになり、位置がずれることがあります。\n共通設定は自動保存されます: {0}").format(shared_move_settings_path())
            ),
            style="Muted.TLabel",
            wraplength=650,
            anchor="w",
        )).grid(row=10, column=0, columnspan=4, sticky="ew", pady=(8, 0))

        integration = ttk.LabelFrame(outer, text=_("Livery Organizer for FH6 連携"), padding=9)
        integration.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        integration.columnconfigure(0, weight=1)
        ttk.Label(integration, textvariable=self.protocol_status_var).grid(row=0, column=0, sticky="w")
        integration_buttons = ttk.Frame(integration)
        integration_buttons.grid(row=0, column=1, sticky="e", padx=(10, 0))
        self.protocol_register_button = ttk.Button(integration_buttons, text=_("連携を登録"), command=self.register_organizer_integration)
        self.protocol_register_button.pack(side="left")
        self.protocol_unregister_button = ttk.Button(integration_buttons, text=_("解除"), command=self.unregister_organizer_integration)
        self.protocol_unregister_button.pack(side="left", padx=(6, 0))
        ttk.Label(
            integration,
            textvariable=self.execution_format_var,
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._follow_width(ttk.Label(
            integration,
            textvariable=self.protocol_target_var,
            style="Muted.TLabel",
            wraplength=650,
            anchor="w",
        )).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        self._follow_width(ttk.Label(
            integration,
            text=(
                _("一度登録すると、Organizerの「FH6で選択デザインへ移動」から現在位置と最終実スロット数を受け取れます。\n"
                "Bridge本体を別フォルダへ移動・ファイル名変更した場合は、移動後の場所から「連携を登録」を再実行してください。")
            ),
            style="Muted.TLabel",
            wraplength=650,
            anchor="w",
        )).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(5, 0))

        plan_frame = ttk.LabelFrame(outer, text=_("移動計画"), padding=10)
        plan_frame.grid(row=3, column=0, sticky="ew", pady=(12, 8))
        plan_frame.columnconfigure(0, weight=1)
        self._follow_width(
            ttk.Label(plan_frame, textvariable=self.plan_var, justify="left", wraplength=650, anchor="w")
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(
            plan_frame,
            textvariable=self.operation_var,
            justify="left",
            font=(GUI_FONT_FAMILY, GUI_HEADING_FONT_SIZE, "bold"),
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        btns = ttk.Frame(outer)
        btns.grid(row=4, column=0, sticky="ew", pady=(6, 6))
        btns.columnconfigure(0, weight=1)

        self.preview_button = ttk.Button(btns, text=_("移動計画を確認"), command=self.update_preview)
        self.preview_button.grid(row=0, column=0, sticky="w")
        self.check_button = ttk.Button(btns, text=_("マイデザインの全件確認"), command=self.start_full_check)
        self.check_button.grid(row=0, column=1, padx=(8, 0))
        self.start_button = ttk.Button(btns, text=_("FH6へ移動"), command=self.start_move)
        self.start_button.grid(row=0, column=2, padx=(8, 0))
        self.abort_button = ttk.Button(btns, text=_("中止"), command=self.request_abort, state="disabled")
        self.abort_button.grid(row=0, column=3, padx=(8, 0))

        # 状態の行も、長い知らせは窓を横に広げず折り返す
        self._follow_width(ttk.Label(
            outer,
            textvariable=self.status_var,
            relief="sunken",
            anchor="w",
            padding=(6, 4),
        )).grid(row=5, column=0, sticky="ew", pady=(8, 0))

        self._follow_width(ttk.Label(
            outer,
            text=_("通常移動は左・右・下だけです（「その場から移動する」がオンで、画面で下の段にいると読めたときだけ上キーも送ります）。画面の確認がオフのとき、または画面を読み取れないときは、指定間隔でキー入力を送るだけなので、PC/FH6の負荷で位置がずれる場合があります。"),
            style="Muted.TLabel",
            wraplength=650,
            anchor="w",
        )).grid(row=6, column=0, sticky="ew", pady=(8, 0))

    def _refresh_inplace_state(self) -> None:
        """「その場から移動する」は、位置を確認する設定がオンのときだけ選べる。オフのときは理由を横に出す。"""
        check = getattr(self, "inplace_check", None)
        if check is None:
            return
        usable = bool(self.verify_position_var.get())
        try:
            check.configure(state="normal" if usable else "disabled")
        except tk.TclError:
            return
        self.inplace_note_var.set("" if usable else _("（「移動後に位置を確認して補正する」がオフのときは使えません）"))

    def _on_language_selected(self, *_args) -> None:
        code = {label: code for code, label in BRIDGE_LANGUAGES}.get(self.language_var.get(), "ja")
        if self._suite_writable:
            error = save_suite_language(code)
            if error:
                self.status_var.set(_("言語の設定を共有設定へ保存できませんでした: {0}").format(error))
                return
        if code == BRIDGE_LANGUAGE:
            self._pending_language = None
            return
        if self.running:
            # FH6 へ送っている途中は、知らせの言語が混ざらないよう、移動が終わってから切り替える
            self._pending_language = code
            self.status_var.set(_("言語の設定を保存しました。移動が終わってから、画面の言語を切り替えます。"))
            return
        self.apply_language(code)

    def apply_language(self, code: str) -> None:
        """画面の言語をその場で変える（起動し直さない）。

        部品を新しい言語で作り直し、入力の値・チェックの状態は残す。移動計画・操作・連携の状態の文は
        新しい言語で作り直し、状態の行は待機中の文のときだけ差し替える（移動の結果などの知らせは残す）。
        """
        old_waiting = _(WAITING_STATUS_TEXT)
        status = self.status_var.get()
        set_bridge_language(code)
        self._pending_language = None
        try:
            self._outer.destroy()
        except tk.TclError:
            pass
        self._build_ui()
        if status == old_waiting:
            self.status_var.set(_(WAITING_STATUS_TEXT))
        self.set_running(self.running)
        self.refresh_protocol_status()
        self.update_preview()
        self._refit_window()

    def _refit_window(self) -> None:
        """作り直した中身に窓の大きさを合わせる。位置はそのままにし、作業領域からはみ出すときだけ寄せる。"""
        self.root.update_idletasks()
        for label in self._wrapping_labels:
            self._set_wrap_length(label, label.winfo_width())
        self.root.update_idletasks()
        required_width, required_height = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        left, top, right, bottom = _work_area_rect(self.root)
        if required_width > right - left or required_height > bottom - top:
            fit_window_to_content(self.root)
            return
        # 大きさの指定を外し、中身が求める大きさに戻す（日本語と英語で幅が変わる）
        self.root.geometry("")
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if left <= x < right and top <= y < bottom:
            new_x = min(x, right - required_width)
            new_y = min(y, bottom - required_height)
            if (new_x, new_y) != (x, y):
                self.root.geometry(f"+{max(left, new_x)}+{max(top, new_y)}")

    def _on_theme_selected(self, *_args) -> None:
        code = {_(label): code for code, label in THEME_LABELS.items()}.get(self.theme_var.get(), "system")
        if code == self._theme:
            return
        self._theme = code
        apply_gui_theme(self.root, self._theme)
        if self._suite_writable:
            error = save_suite_theme(self._theme)
            if error:
                self.status_var.set(_("表示テーマを共有設定へ保存できませんでした: {0}").format(error))

    def refresh_protocol_status(self) -> None:
        self.execution_format_var.set(_("実行形式: {0}").format(execution_format_label()))

        if not IS_WINDOWS:
            self.protocol_status_var.set(_("Organizer連携: Windows専用"))
            self.protocol_target_var.set(_("連携登録先: Windows専用"))
            self.protocol_register_button.configure(state="disabled")
            self.protocol_unregister_button.configure(state="disabled")
            return

        current = read_registered_protocol_command()
        self.protocol_target_var.set(
            _("連携登録先: {0}").format(protocol_registration_target_display(current))
        )

        if protocol_is_registered_for_this_build():
            self.protocol_status_var.set(_("Organizer連携: 登録済み"))
            self.protocol_register_button.configure(state="disabled")
            self.protocol_unregister_button.configure(state="normal")
        else:
            legacy_owned = any(
                protocol_command_looks_like_our_legacy_tool(read_registered_protocol_command(scheme))
                for scheme in LEGACY_PROTOCOL_SCHEMES
            )
            if current:
                status = _("Organizer連携: 再登録が必要")
            elif legacy_owned:
                status = _("Organizer連携: 旧スキーム登録あり（再登録が必要）")
            else:
                status = _("Organizer連携: 未登録")
            self.protocol_status_var.set(status)
            self.protocol_register_button.configure(state="normal")
            self.protocol_unregister_button.configure(state="normal" if (current or legacy_owned) else "disabled")

    def register_organizer_integration(self) -> None:
        try:
            register_protocol()
        except Exception as exc:
            show_app_error(self.root, _("Organizer連携を登録できませんでした。\n{0}").format(exc))
            return
        self.refresh_protocol_status()
        show_app_info(
            self.root,
            _("Organizer連携を登録しました。\n"
            "Livery Organizer for FH6 のHTMLで「FH6で選択デザインへ移動」を実行すると、このBridgeへ位置を渡せます。\n\n"
            "Bridge本体を別フォルダへ移動・ファイル名変更した場合は、移動後の場所から再度「連携を登録」してください。"),
        )

    def unregister_organizer_integration(self) -> None:
        try:
            unregister_protocol()
        except Exception as exc:
            show_app_error(self.root, _("Organizer連携を解除できませんでした。\n{0}").format(exc))
            return
        self.refresh_protocol_status()

    def _bind_events(self) -> None:
        for var in (
            self.target_var,
            self.last_slot_var,
            self.interval_var,
            self.switch_delay_var,
            self.turn_delay_var,
            self.wrap_delay_var,
            self.reset_origin_var,
            self.reset_esc_delay_var,
            self.reset_ret_delay_var,
            self.verify_position_var,
            self.inplace_move_var,
        ):
            var.trace_add("write", lambda *_: self._schedule_preview())
        for var in (
            self.interval_var,
            self.switch_delay_var,
            self.turn_delay_var,
            self.wrap_delay_var,
            self.reset_origin_var,
            self.reset_esc_delay_var,
            self.reset_ret_delay_var,
            self.screen_wait_var,
            self.verify_position_var,
            self.inplace_move_var,
            self.send_mode_var,
        ):
            var.trace_add("write", lambda *_: self._schedule_shared_settings_save())
        self.verify_position_var.trace_add("write", lambda *_: self._refresh_inplace_state())

    def _schedule_preview(self) -> None:
        self.root.after_idle(self.update_preview)

    def _schedule_shared_settings_save(self) -> None:
        if self._shared_settings_save_job is not None:
            try:
                self.root.after_cancel(self._shared_settings_save_job)
            except tk.TclError:
                pass
        self._shared_settings_save_job = self.root.after(350, self._save_shared_settings_now)

    def _save_shared_settings_now(self) -> None:
        self._shared_settings_save_job = None
        try:
            settings = {
                "interval_ms": float(normalize_ascii_digits(self.interval_var.get()).strip()),
                "switch_delay_ms": float(normalize_ascii_digits(self.switch_delay_var.get()).strip()),
                "turn_delay_ms": float(normalize_ascii_digits(self.turn_delay_var.get()).strip()),
                "wrap_delay_ms": float(normalize_ascii_digits(self.wrap_delay_var.get()).strip()),
                "reset_origin": bool(self.reset_origin_var.get()),
                "reset_esc_delay_ms": float(normalize_ascii_digits(self.reset_esc_delay_var.get()).strip()),
                "reset_ret_delay_ms": float(normalize_ascii_digits(self.reset_ret_delay_var.get()).strip()),
                "screen_wait": bool(self.screen_wait_var.get()),
                "verify_position": bool(self.verify_position_var.get()),
                "inplace_move": bool(self.inplace_move_var.get()),
                "send_mode": self._selected_send_mode(),
            }
            save_shared_move_settings(settings)
        except (ValueError, OSError):
            # 入力途中の一時的な空欄・範囲外は保存せず、確定後の次回traceで再試行します。
            return

    def on_close(self) -> None:
        self._save_shared_settings_now()
        if self._ocr_worker is not None:
            self._ocr_worker.close()
            self._ocr_worker = None
        self.root.destroy()

    def _center_window(self) -> None:
        # 説明の文の折り返し幅を枠の幅に合わせてから、窓の大きさを中身に合わせ、
        # 作業領域（タスクバーを除いた画面）の中に置く（2026-11-21）
        self.root.update_idletasks()
        for label in self._wrapping_labels:
            self._set_wrap_length(label, label.winfo_width())
        fit_window_to_content(self.root)

    def read_settings(self):
        try:
            last_slot = int(normalize_ascii_digits(self.last_slot_var.get()).strip())
        except ValueError:
            raise ValueError(_("最終実スロット番号は整数で入力してください。"))

        try:
            interval_ms = float(normalize_ascii_digits(self.interval_var.get()).strip())
        except ValueError:
            raise ValueError(_("キー間隔は数値で入力してください。"))

        try:
            switch_delay_ms = float(normalize_ascii_digits(self.switch_delay_var.get()).strip())
        except ValueError:
            raise ValueError(_("FH6切替後の待ち時間は数値で入力してください。"))

        try:
            turn_delay_ms = float(normalize_ascii_digits(self.turn_delay_var.get()).strip())
        except ValueError:
            raise ValueError(_("横→上下の待ち時間は数値で入力してください。"))

        try:
            wrap_delay_ms = float(normalize_ascii_digits(self.wrap_delay_var.get()).strip())
        except ValueError:
            raise ValueError(_("左循環後の追加待ちは数値で入力してください。"))
        try:
            reset_esc_delay_ms = float(normalize_ascii_digits(self.reset_esc_delay_var.get()).strip())
        except ValueError:
            raise ValueError(_("ESC後の待ち時間は数値で入力してください。"))
        try:
            reset_ret_delay_ms = float(normalize_ascii_digits(self.reset_ret_delay_var.get()).strip())
        except ValueError:
            raise ValueError(_("RET後の待ち時間は数値で入力してください。"))

        if not 10 <= interval_ms <= 2000:
            raise ValueError(_("キー間隔は 10～2000 ms の範囲で指定してください。"))
        if not 0 <= switch_delay_ms <= 5000:
            raise ValueError(_("FH6切替後の待ち時間は 0～5000 ms の範囲で指定してください。"))
        if not 0 <= turn_delay_ms <= 5000:
            raise ValueError(_("横→上下の待ち時間は 0～5000 ms の範囲で指定してください。"))
        if not 0 <= wrap_delay_ms <= 5000:
            raise ValueError(_("左循環後の追加待ちは 0～5000 ms の範囲で指定してください。"))
        if not 0 <= reset_esc_delay_ms <= 5000:
            raise ValueError(_("ESC後の待ち時間は 0～5000 ms の範囲で指定してください。"))
        if not 0 <= reset_ret_delay_ms <= 5000:
            raise ValueError(_("RET後の待ち時間は 0～5000 ms の範囲で指定してください。"))

        plan = build_plan(self.target_var.get(), last_slot)
        return (plan, interval_ms, switch_delay_ms, turn_delay_ms, wrap_delay_ms,
                bool(self.reset_origin_var.get()), reset_esc_delay_ms, reset_ret_delay_ms)

    def update_preview(self) -> None:
        if self.running:
            return
        try:
            plan, interval_ms, _switch_delay_ms, turn_delay_ms, wrap_delay_ms, reset_origin, reset_esc_delay_ms, reset_ret_delay_ms = self.read_settings()
        except Exception as exc:
            self.plan_var.set(str(exc))
            self.operation_var.set(_("操作: —"))
            return

        direction = {
            None: _("横移動なし"),
            "LEFT": f"◀ × {plan.horizontal_presses}",
            "RIGHT": f"▶ × {plan.horizontal_presses}",
        }[plan.horizontal_key]
        vertical = "　▼ × 1" if plan.vertical_presses else ""

        estimated_ms = 0.0
        if plan.horizontal_presses > 1:
            estimated_ms += (plan.horizontal_presses - 1) * interval_ms
        # 001列からLEFTを選ぶ場合、最初の1回は必ず最終列への循環。
        # 実機ではこの遷移だけ通常より時間がかかるため追加待ちを入れる。
        uses_left_wrap = plan.horizontal_key == "LEFT" and plan.horizontal_presses > 0
        if uses_left_wrap and plan.horizontal_presses > 1:
            estimated_ms += wrap_delay_ms
        if plan.horizontal_presses and plan.vertical_presses:
            estimated_ms += turn_delay_ms
        if reset_origin:
            estimated_ms += reset_esc_delay_ms + reset_ret_delay_ms

        wrap_note = _(" / 左循環後 +{0:g}ms").format(wrap_delay_ms) if uses_left_wrap and plan.horizontal_presses > 1 else ""
        reset_note = (
            _(" / 初期位置リセット ESC→RET（{0:g}ms / {1:g}ms）").format(reset_esc_delay_ms, reset_ret_delay_ms)
            if reset_origin else _(" / 初期位置リセット OFF")
        )
        reset_keys = 2 if reset_origin else 0
        self.plan_var.set(
            _("移動先: #{0} / #{1:03d}{2}\n最終位置: #{3} / {4}\n送信キー数: {5}回 / 推定入力時間: 約 {6:.2f} 秒{7}{8}").format(plan.target.slot, plan.target.column, plan.target.row, plan.last_slot, format_last_position(plan.last_slot), plan.total_presses + reset_keys, estimated_ms / 1000, wrap_note, reset_note)
        )
        if bool(self.inplace_move_var.get()) and bool(self.verify_position_var.get()):
            self.plan_var.set(self.plan_var.get() + "\n" + _("その場から移動: 移動の前に FH6 の画面で今の位置を読み、差の分だけ送ります（位置だけ決めきれないときは上の計画。マイデザインだと確認できないときは中止します）。"))
        prefix = "ESC → RET　" if reset_origin else ""
        self.operation_var.set(_("操作: {0}{1}{2}").format(prefix, direction, vertical))

    def set_running(self, running: bool) -> None:
        self.running = running
        state = "disabled" if running else "normal"
        self.start_button.configure(state=state)
        self.preview_button.configure(state=state)
        self.check_button.configure(state=state)
        self.abort_button.configure(state="normal" if running else "disabled")

    def request_abort(self) -> None:
        if self.running:
            self.abort_requested = True
            self.status_var.set(_("中止要求を受け付けました…"))

    def start_move(self) -> None:
        if self.running:
            return
        if not IS_WINDOWS:
            show_app_error(self.root, _("このユーティリティはWindows専用です。"))
            return

        try:
            plan, interval_ms, switch_delay_ms, turn_delay_ms, wrap_delay_ms, reset_origin, reset_esc_delay_ms, reset_ret_delay_ms = self.read_settings()
            save_shared_move_settings({
                "interval_ms": interval_ms,
                "switch_delay_ms": switch_delay_ms,
                "turn_delay_ms": turn_delay_ms,
                "wrap_delay_ms": wrap_delay_ms,
                "reset_origin": reset_origin,
                "reset_esc_delay_ms": reset_esc_delay_ms,
                "reset_ret_delay_ms": reset_ret_delay_ms,
                "screen_wait": bool(self.screen_wait_var.get()),
                "verify_position": bool(self.verify_position_var.get()),
                "inplace_move": bool(self.inplace_move_var.get()),
                "send_mode": self._selected_send_mode(),
            })
        except Exception as exc:
            show_app_error(self.root, str(exc))
            return

        send_mode = self._selected_send_mode()
        windows = find_fh6_windows()
        try:
            hwnd, title = select_unique_fh6_window(windows)
        except RuntimeError as exc:
            show_app_error(self.root, str(exc))
            self.status_var.set(_("FH6ウィンドウを一意に確認できなかったため、キー入力は行いませんでした。"))
            return
        if send_mode == SEND_MODE_BACKGROUND:
            # 前面に表示しない：最小化などで送れないときは、キーを 1 つも送らずに知らせる
            problem = background_target_problem(hwnd)
            if problem:
                show_app_error(self.root, problem)
                self.status_var.set(problem)
                return
        self.abort_requested = False
        self.set_running(True)
        if send_mode == SEND_MODE_BACKGROUND:
            self.status_var.set(_("FH6を検出: {0}。FH6を前面に表示せずにキーを送ります…").format(title))
        else:
            self.status_var.set(_("FH6を検出: {0}。前面へ切り替えています…").format(title))
            try:
                activate_fh6_window(hwnd)
            except Exception as exc:
                self.set_running(False)
                show_app_error(self.root, _("FH6を前面へ切り替えられませんでした。\n{0}").format(exc))
                self.status_var.set(_("FH6の前面化に失敗したため、キー入力は行いませんでした。"))
                return

        hint = self._livery_hint
        screen_hint = getattr(self, "_screen_hint", None)
        profile = screen_profile(screen_hint[1] if screen_hint and screen_hint[0] == plan.target.slot else "")
        verify = bool(self.verify_position_var.get())
        assist = ScreenAssist(
            hwnd,
            plan,
            screen_wait=bool(self.screen_wait_var.get()) and reset_origin,
            verify=verify,
            livery_id=hint[1] if hint and hint[0] == plan.target.slot else "",
            log=bridge_log,
            ocr=self._shared_ocr_worker() if verify else None,
            screen=profile,
            inplace=bool(self.inplace_move_var.get()),
        )
        # 前の移動の間に届いた移動なら、前の移動で確認して着いた位置を渡す（文字の読み直しを省く）
        assist.known_start = getattr(self, "_queued_start", None)
        self._queued_start = None
        threading.Thread(
            target=self._move_worker,
            args=(
                assist,
                hwnd,
                title,
                plan,
                key_gap_s(interval_ms / 1000.0, send_mode),
                switch_delay_ms / 1000.0,
                turn_delay_ms / 1000.0,
                wrap_delay_ms / 1000.0,
                reset_origin,
                reset_esc_delay_ms / 1000.0,
                reset_ret_delay_ms / 1000.0,
            ),
            kwargs={"send_mode": send_mode},
            daemon=True,
        ).start()

    def _selected_send_mode(self) -> str:
        """画面で選んでいるキーの送り方。"""
        return normalize_send_mode(self.send_mode_var.get(), SHARED_MOVE_SETTINGS_DEFAULTS["send_mode"])

    def _shared_ocr_worker(self) -> OcrWorker:
        worker = self._ocr_worker
        if worker is None or not worker.usable:
            if worker is not None:
                worker.close()
            worker = self._ocr_worker = OcrWorker()
            worker.start()
        return worker

    def _should_abort(self) -> bool:
        return self.abort_requested

    def _sleep_abortable(self, seconds: float, chunk: float = 0.02) -> bool:
        end = time.perf_counter() + max(0.0, seconds)
        while time.perf_counter() < end:
            if self._should_abort():
                return False
            time.sleep(min(chunk, max(0.0, end - time.perf_counter())))
        return not self._should_abort()

    def _move_worker(self, assist: ScreenAssist, *args, **kwargs) -> None:
        try:
            self._move_worker_keys(assist, *args, **kwargs)
        finally:
            assist.close()

    def _move_worker_keys(
        self,
        assist: ScreenAssist,
        hwnd: int,
        title: str,
        plan: MovePlan,
        interval_s: float,
        switch_delay_s: float,
        turn_delay_s: float,
        wrap_delay_s: float,
        reset_origin: bool,
        reset_esc_delay_s: float,
        reset_ret_delay_s: float,
        *,
        send_mode: str = LEGACY_SEND_MODE,
    ) -> None:
        try:
            self._last_arrival = None

            # 送る係。上キーは、その場から移動する設定のときだけ（どこで使うかは道の組み立てが決める）
            def press(name: str) -> None:
                send_fh6_movement_key(hwnd, key_name_to_vk(name, allow_up=assist.inplace), send_mode)

            def stop_reason(foreground_message: str) -> str:
                """送る直前の確認。送ってよければ空文字、だめならメッセージを返す。"""
                return fh6_send_problem(hwnd, send_mode, foreground_message)

            # 並びの読み込みと文字の読み取りの係は、待ちの間に裏で用意する
            assist.start_background()
            if switch_delay_s > 0 and send_mode != SEND_MODE_BACKGROUND:
                self._set_status_threadsafe(
                    _("FH6を前面化しました。{0:.0f}ms 待機しています…").format(switch_delay_s * 1000)
                )
                if not self._sleep_abortable(switch_delay_s):
                    self._finish(_("中止しました。"))
                    return

            # 安全の確認：前面に表示して送るときは、FH6 が本当に前面にならなければ、キーは送らない。
            # 前面に表示せずに送るときは、ウィンドウが FH6 で、最小化されていないことを確認する。
            problem = stop_reason(
                _("安全のため中止: 「{0}」をFH6として前面確認できないためキー入力を送信しませんでした。").format(title))
            if problem:
                self._finish(problem, error=True)
                return

            if self._should_abort():
                self._finish(_("中止しました。"))
                return

            # キーを送る前（マイデザインが出ている時）に、選択枠を見つけられる窓かを確認する
            assist.probe(self._sleep_abortable)
            if self._should_abort():
                self._finish(_("中止しました。"))
                return
            required = assist.screen_required_reason()
            if required:
                # マイバイナルグループ：画面で確認できないときは、キーを 1 つも送らずに止める
                self._finish(required, error=True, alert=True)
                return

            # その場から移動する：開き直さずに、画面で読んだ今の位置から差の分だけ送る
            inplace_start: InplaceStart | None = None
            inplace_moves: list[tuple[str, int]] | None = None
            if assist.inplace:
                self._set_status_threadsafe(_("FH6 の画面で今の位置を読んでいます…"))
                inplace_start, inplace_moves = decide_inplace_route(assist, self._sleep_abortable, reset_origin)
                if inplace_start.status == "aborted":
                    self._finish(_("中止しました。"))
                    return
                if inplace_start.status == "stop":
                    # マイデザインの画面だと確認できない：開き直しの ESC → RET も含め、キーは 1 つも送らない
                    bridge_log("route: stopped (" + inplace_start.reason.replace("\n", " ") + ")")
                    self._finish(inplace_start.reason, error=True, alert=True)
                    return
                if inplace_moves is None:
                    bridge_log("route: reopen (inplace not used: " + inplace_start.reason + ")")

            done = 0
            total = plan.total_presses + (2 if reset_origin else 0)
            if inplace_moves is not None:
                total = sum(count for _name, count in inplace_moves)
                bridge_log(f"route: inplace from={inplace_start.current} to={inplace_start.expected} moves={inplace_moves}")
                problem = stop_reason(_("安全のため中止: 移動前にFH6として前面確認できなくなりました。"))
                if problem:
                    self._finish(problem, error=True)
                    return
                symbols = {"LEFT": "◀", "RIGHT": "▶", "DOWN": "▼", "UP": "▲"}

                def on_key(name: str, step: int, count: int, sent: int) -> None:
                    self._set_status_threadsafe(
                        _("{0} {1}/{2}（全体 {3}/{4}）").format(symbols[name], step, count, sent, total))

                try:
                    sent = send_moves(inplace_moves, press, self._sleep_abortable, interval_s, turn_delay_s, wrap_delay_s,
                                      wrap_press_number(inplace_start.current, inplace_moves, len(assist.entries)), on_key,
                                      assist.first_key_watcher(press, self._sleep_abortable))
                except KeysIgnoredError as exc:
                    if not reset_origin:
                        bridge_log("route: stopped (keys ignored by FH6)")
                        self._finish(keys_ignored_message(), error=True, alert=True)
                        return
                    # FH6 がキーを受け付けない（ペイントを削除した直後など）：その場からの移動はあきらめ、開き直す
                    bridge_log("route: reopen (inplace not used: keys ignored by FH6)")
                    inplace_start = InplaceStart("fallback", inplace_start.current, inplace_start.expected, str(exc))
                    inplace_moves = None
                    total = plan.total_presses + 2
                    sent = 0
                if sent is None:
                    self._finish(_("中止しました。"))
                    return
                done = sent
            if inplace_moves is None:
                if reset_origin:
                    problem = stop_reason(_("安全のため中止: 初期位置リセット前にFH6として前面確認できなくなりました。"))
                    if problem:
                        self._finish(problem, error=True)
                        return
                    self._set_status_threadsafe(_("初期位置リセット: ESC を送信…"))
                    send_origin_reset_step("ESC", hwnd, send_mode)
                    done += 1
                    if not self._sleep_abortable(reset_esc_delay_s):
                        self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                        return
                    problem = stop_reason(_("安全のため中止: RET送信前にFH6として前面確認できなくなりました。"))
                    if problem:
                        self._finish(problem, error=True)
                        return
                    self._set_status_threadsafe(_("初期位置リセット: RET を送信…"))
                    send_origin_reset_step("RET", hwnd, send_mode)
                    done += 1
                    if assist.screen_wait and assist.can_see:
                        self._set_status_threadsafe(_("マイデザインの画面を待っています…"))
                    waited = wait_after_reopen(assist, reset_ret_delay_s, self._sleep_abortable)
                    if waited == "aborted":
                        self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                        return
                    if waited == "timeout":
                        self._finish(reopen_timeout_message(assist), error=True, alert=True)
                        return
                    origin = assist.check_origin(self._sleep_abortable)
                    if origin == "aborted":
                        self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                        return
                    if origin not in ("ok", "unknown"):
                        self._finish(origin, error=True, alert=True)
                        return
                    problem = stop_reason(_("安全のため中止: マイデザイン再入場後にFH6として前面確認できなくなりました。"))
                    if problem:
                        self._finish(problem, error=True)
                        return

                if plan.horizontal_key and plan.horizontal_presses:
                    vk = key_name_to_vk(plan.horizontal_key)
                    symbol = "◀" if plan.horizontal_key == "LEFT" else "▶"
                    for i in range(plan.horizontal_presses):
                        if self._should_abort():
                            self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                            return

                        send_fh6_movement_key(hwnd, vk, send_mode)
                        done += 1
                        self._set_status_threadsafe(
                            _("{0} {1}/{2}（全体 {3}/{4}）").format(symbol, i + 1, plan.horizontal_presses, done, total)
                        )

                        if i + 1 < plan.horizontal_presses:
                            delay_s = interval_s
                            if plan.horizontal_key == "LEFT" and i == 0:
                                delay_s += wrap_delay_s
                                if wrap_delay_s > 0:
                                    self._set_status_threadsafe(
                                        _("◀ 1/{0}：最終列への循環後 {1:.0f}ms 追加待機").format(plan.horizontal_presses, wrap_delay_s * 1000)
                                    )
                            if not self._sleep_abortable(delay_s):
                                self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                                return

                if plan.horizontal_presses and plan.vertical_presses and turn_delay_s > 0:
                    self._set_status_threadsafe(_("横移動完了。上下移動まで待機中…"))
                    if not self._sleep_abortable(turn_delay_s):
                        self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                        return

                if plan.vertical_key and plan.vertical_presses:
                    if self._should_abort():
                        self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total))
                        return
                    send_fh6_movement_key(hwnd, key_name_to_vk(plan.vertical_key), send_mode)
                    done += 1

            outcome = None
            if assist.verify:
                self._set_status_threadsafe(_("FH6 の画面で位置を確認しています…"))
                # 送り直しも、移動と同じ関数（送る直前に FH6 を確認する）を通す
                outcome = assist.verify_and_correct(
                    press,
                    self._sleep_abortable,
                    interval_s,
                    turn_delay_s,
                    wrap_delay_s,
                )
                done += outcome.keys_sent
                if outcome.status == "aborted":
                    self._finish(_("中止しました。{0}/{1}キー送信済み。").format(done, total + outcome.keys_sent))
                    return
                if outcome.status == "mismatch":
                    self._finish(outcome.message, error=True, alert=True)
                    return
                if outcome.status == "unverified" and assist.screen.require_screen:
                    self._finish(_("移動は行いましたが、画面での確認はできませんでした（{0}）。FH6 の画面で位置を確認してください。").format(outcome.reason),
                                 error=True, alert=True)
                    return

            text = _("完了: #{0} / #{1:03d}{2}（{3}キー送信）").format(plan.target.slot, plan.target.column, plan.target.row, done)
            self._last_arrival = assist.arrived
            text += route_note(inplace_start, reset_origin)
            text += verify_note(outcome)
            note = assist.count_note() if outcome is not None else ""
            if note:
                text += "\n" + note
            self._finish(text)

        except Exception as exc:
            self._finish(_("エラー: {0}").format(exc), error=True)

    # --- マイデザインの全件確認 ---
    def _open_check_window(self) -> None:
        """全件確認の進み具合と結果の窓（閉じても、確認は続く）。"""
        window = getattr(self, "_check_window", None)
        if window is not None and window.winfo_exists():
            window.destroy()
        win = self._check_window = tk.Toplevel(self.root)
        win.withdraw()
        win.title(_("マイデザインの全件確認"))
        set_app_icon(win)
        frame = ttk.Frame(win, padding=14)
        frame.pack(fill="both", expand=True)
        self._check_status = tk.StringVar(value=_("FH6 のマイデザインを #1 から最後まで順に確認します。終わるまで FH6 を操作しないでください。"))
        ttk.Label(frame, textvariable=self._check_status, wraplength=560, justify="left").pack(anchor="w")
        self._check_bar = ttk.Progressbar(frame, length=560, maximum=100)
        self._check_bar.pack(fill="x", pady=10)
        holder = ttk.Frame(frame)
        holder.pack(fill="both", expand=True)
        text = self._check_text = tk.Text(holder, height=14, width=70, wrap="word", state="disabled",
                                          font="TkTextFont", padx=8, pady=8)
        bar = ttk.Scrollbar(holder, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text=_("閉じる"), command=win.destroy).pack(side="right")
        self._check_abort = ttk.Button(buttons, text=_("中止"), command=self.request_abort)
        self._check_abort.pack(side="right", padx=(0, 8))
        win.update_idletasks()
        position_app_dialog(win, self.root, win.winfo_reqwidth(), win.winfo_reqheight())
        win.deiconify()

    def _update_check_window(self, status: str, percent: float | None = None, report: str | None = None) -> None:
        def update() -> None:
            self.status_var.set(status)
            if not self._check_window.winfo_exists():
                return
            self._check_status.set(status)
            if percent is not None:
                self._check_bar.configure(value=percent)
            if report is not None:
                self._check_abort.configure(state="disabled")
                self._check_text.configure(state="normal")
                self._check_text.delete("1.0", "end")
                self._check_text.insert("1.0", report)
                self._check_text.configure(state="disabled")
                self._check_window.deiconify()
                self._check_window.lift()
        self.root.after(0, update)

    def start_full_check(self) -> None:
        if self.running:
            return
        if not IS_WINDOWS:
            show_app_error(self.root, _("このユーティリティはWindows専用です。"))
            return
        self._save_shared_settings_now()
        try:
            hwnd, _title = select_unique_fh6_window(find_fh6_windows())
        except RuntimeError as exc:
            show_app_error(self.root, str(exc))
            return
        settings = load_shared_move_settings()
        send_mode = normalize_send_mode(settings.get("send_mode"), SHARED_MOVE_SETTINGS_DEFAULTS["send_mode"])
        if send_mode == SEND_MODE_BACKGROUND:
            problem = background_target_problem(hwnd)
            if problem:
                show_app_error(self.root, problem)
                return
        self.abort_requested = False
        self.set_running(True)
        self._open_check_window()
        if send_mode != SEND_MODE_BACKGROUND:
            try:
                activate_fh6_window(hwnd)
            except Exception as exc:
                self._check_window.destroy()
                self.set_running(False)
                show_app_error(self.root, _("FH6を前面へ切り替えられませんでした。\n{0}").format(exc))
                return
        assist = ScreenAssist(hwnd, build_plan("1", 1), screen_wait=True, verify=True, log=bridge_log,
                              ocr=self._shared_ocr_worker())
        threading.Thread(target=self._full_check_worker, args=(assist, hwnd, settings), daemon=True).start()

    def _full_check_worker(self, assist: ScreenAssist, hwnd: int, settings: dict) -> None:
        started = time.perf_counter()

        def progress(done: int, total: int) -> None:
            elapsed = time.perf_counter() - started
            remaining = int(elapsed * (total - done) / max(1, done))
            self._update_check_window(
                _("{0} / {1} 件（残り約 {2} 分 {3} 秒）。終わるまで FH6 を操作しないでください。").format(
                    done, total, remaining // 60, remaining % 60), 100.0 * done / max(1, total))

        result = CheckResult()
        try:
            result = self._run_full_check(assist, hwnd, settings, progress)
        except Exception as exc:
            result.error = str(exc) or type(exc).__name__
        finally:
            assist.close()
        if result.aborted:
            status, report = _("中止しました。"), _("中止しました。もう一度始めると、#1 からやり直します。")
        else:
            status = _("全件確認が終わりました。") if not result.error else _("全件確認が途中で止まりました。")
            report = check_report(result, time.perf_counter() - started)
            if not result.error:
                for header, screen, item in result.renamed:
                    # 2 通りの切り出し方で同じ名前に読めた物なので、2 回読んだとして数える
                    for _time in range(2):
                        record_creator_sighting(header, screen, item, assist.screen.key)
        bridge_log(f"full check finished: {time.perf_counter() - started:.0f}s total={result.total} seen={len(result.seen)} "
                   f"missing={len(result.missing)} unread={len(result.unread)} shifts={len(result.shifts)} "
                   f"renamed={len(result.renamed_creators)} aborted={result.aborted} error={bool(result.error)}")
        self._update_check_window(status, None if result.error or result.aborted else 100.0, report)
        self._finish(status, alert=not result.aborted)

    def _run_full_check(self, assist: ScreenAssist, hwnd: int, settings: dict, progress) -> CheckResult:
        """マイデザインを開き直して #1 に戻し、最後まで見て回ります。

        キーは、前面に表示して送るときは FH6 が前面のときだけ、前面に表示せずに送るときは FH6 のウィンドウが
        最小化されていないときだけ送ります。
        """
        sleep = self._sleep_abortable
        send_mode = normalize_send_mode(settings.get("send_mode"), LEGACY_SEND_MODE)

        def stopped(error: str = "") -> CheckResult:
            return CheckResult(error=error, aborted=not error)

        assist.start_background()
        if send_mode != SEND_MODE_BACKGROUND and not sleep(settings["switch_delay_ms"] / 1000.0):
            return stopped()
        problem = fh6_send_problem(hwnd, send_mode, _("FH6 が前面にならないため、キーは送信していません。"))
        if problem:
            return stopped(problem)
        if not assist.probe(sleep):
            return stopped() if self._should_abort() else stopped(
                _("FH6 の画面でマイデザインの選択枠を見つけられなかったため、キーは送信していません。\nFH6 でマイデザインの画面を開いてから、もう一度実行してください。"))
        for key, wait in (("ESC", settings["reset_esc_delay_ms"] / 1000.0), ("RET", 0.0)):
            problem = fh6_send_problem(hwnd, send_mode, _("FH6 が前面でなくなったため、中止しました。"))
            if problem:
                return stopped(problem)
            send_origin_reset_step(key, hwnd, send_mode)
            if not sleep(wait):
                return stopped()
        waited = wait_after_reopen(assist, settings["reset_ret_delay_ms"] / 1000.0, sleep)
        if waited != "ok":
            return stopped() if waited == "aborted" else stopped(reopen_timeout_message(assist))
        return FullCheck(assist, lambda name: send_fh6_movement_key(hwnd, key_name_to_vk(name), send_mode), sleep,
                         key_gap_s(settings["interval_ms"] / 1000.0, send_mode), progress).run()

    def _set_status_threadsafe(self, text: str) -> None:
        self.root.after(0, self.status_var.set, text)

    def _finish(self, text: str, error: bool = False, alert: bool = False) -> None:
        def finish_ui() -> None:
            self.status_var.set(text)
            self.set_running(False)
            if alert:
                # 画面の確認で止めたときは、音でも知らせる
                play_alert_sound()
            if error:
                show_app_error(self.root, text)
            if self._pending_language is not None:
                # 移動の途中で選ばれた言語を、ここで画面に反映する
                self.apply_language(self._pending_language)
            pending = self.pending_ipc_payload
            self.pending_ipc_payload = None
            # 続けて届いた移動にだけ、今の移動で着いた位置を引き継ぐ（間に FH6 を操作されていない前提が立つため）
            self._queued_start = getattr(self, "_last_arrival", None) if pending else None
            if pending:
                self.root.after(120, lambda payload=pending: self._apply_ipc_move_payload(payload))
        self.root.after(0, finish_ui)



def bridge_log_path() -> Path:
    return navigator_local_data_dir() / "navigator-bridge-for-fh6.log"


def bridge_log(text: str) -> None:
    """ウィンドウを表示しない Organizer からの起動の、診断の記録（取れる範囲で）。"""
    try:
        path = bridge_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with path.open("a", encoding="utf-8") as fp:
            fp.write(f"[{stamp}] {text}\n")
    except Exception:
        pass


def show_bridge_error(text: str, title: str = APP_NAME) -> None:
    """ウィンドウを表示しない Bridge が安全に移動できないとき、大きな文字の読みやすいエラーを出す。"""
    bridge_log("ERROR: " + text.replace("\n", " / "))
    show_app_error(None, text, title=title)


def validate_headless_args(args: argparse.Namespace) -> tuple[MovePlan, float, float, float, float, bool, float, float]:
    if getattr(args, "last_slot", None) is None:
        raise ValueError(_("最終実スロット番号が指定されていません。"))
    plan = build_plan(str(getattr(args, "target", "") or ""), int(args.last_slot))
    interval_ms = float(getattr(args, "interval_ms", 50.0))
    switch_delay_ms = float(getattr(args, "switch_delay_ms", 500.0))
    turn_delay_ms = float(getattr(args, "turn_delay_ms", 200.0))
    wrap_delay_ms = float(getattr(args, "wrap_delay_ms", 400.0))
    reset_origin = bool(getattr(args, "reset_origin", False))
    reset_esc_delay_ms = float(getattr(args, "reset_esc_delay_ms", 500.0))
    reset_ret_delay_ms = float(getattr(args, "reset_ret_delay_ms", SHARED_MOVE_SETTINGS_DEFAULTS["reset_ret_delay_ms"]))
    if not 10 <= interval_ms <= 2000:
        raise ValueError(_("キー間隔は 10～2000 ms の範囲で指定してください。"))
    if not 0 <= switch_delay_ms <= 5000:
        raise ValueError(_("FH6切替後の待ち時間は 0～5000 ms の範囲で指定してください。"))
    if not 0 <= turn_delay_ms <= 5000:
        raise ValueError(_("横→上下の待ち時間は 0～5000 ms の範囲で指定してください。"))
    if not 0 <= wrap_delay_ms <= 5000:
        raise ValueError(_("左循環後の追加待ちは 0～5000 ms の範囲で指定してください。"))
    if not 0 <= reset_esc_delay_ms <= 5000:
        raise ValueError(_("ESC後の待ち時間は 0～5000 ms の範囲で指定してください。"))
    if not 0 <= reset_ret_delay_ms <= 5000:
        raise ValueError(_("RET後の待ち時間は 0～5000 ms の範囲で指定してください。"))
    return (plan, interval_ms / 1000.0, switch_delay_ms / 1000.0, turn_delay_ms / 1000.0,
            wrap_delay_ms / 1000.0, reset_origin, reset_esc_delay_ms / 1000.0, reset_ret_delay_ms / 1000.0)


def activate_fh6_window_confirmed(hwnd: int, timeout_s: float = 1.2) -> bool:
    """余計なキーの入力を作らずに、Win32 の前面への切り替えをやり直す。"""
    deadline = time.perf_counter() + max(0.2, timeout_s)
    while True:
        activate_fh6_window(hwnd)
        if is_foreground_fh6_window(hwnd):
            return True
        if time.perf_counter() >= deadline:
            return False
        time.sleep(0.08)


def execute_headless_move(args: argparse.Namespace, chain: dict | None = None) -> str:
    """Tk のアプリの窓を作らず・隠さずに、Organizer からの依頼を 1 つ行う。"""
    if not IS_WINDOWS:
        raise RuntimeError(_("Navigator BridgeはWindows専用です。"))
    plan, interval_s, switch_delay_s, turn_delay_s, wrap_delay_s, reset_origin, reset_esc_delay_s, reset_ret_delay_s = validate_headless_args(args)
    save_shared_move_settings(move_settings_from_args(args))
    windows = find_fh6_windows()
    hwnd, title = select_unique_fh6_window(windows)
    profile = screen_profile(getattr(args, "screen", ""))
    bridge_log(
        f"request screen={profile.key} target={plan.target.slot} position={plan.target.column:03d}{plan.target.row} "
        f"last_slot={plan.last_slot} interval_ms={interval_s*1000:g} reset_origin={int(reset_origin)} "
        f"inplace={int(bool(getattr(args, 'inplace_move', False)))} send_mode={send_mode_from_args(args)} title={title!r}"
    )
    target_id = getattr(args, "group", "") if profile.key == VINYL_GROUPS_SCREEN.key else getattr(args, "livery", "")
    assist = ScreenAssist(
        hwnd,
        plan,
        screen_wait=bool(getattr(args, "screen_wait", True)) and reset_origin,
        verify=bool(getattr(args, "verify_position", True)),
        livery_id=str(target_id or ""),
        log=bridge_log,
        screen=profile,
        inplace=bool(getattr(args, "inplace_move", False)),
    )
    # 続けて届いた移動なら、前の移動で確認して着いた位置を渡す（文字の読み直しを省く）
    if chain is not None:
        assist.known_start = chain.get("arrived")
        chain["arrived"] = None
    try:
        return _execute_headless_move_keys(
            hwnd, plan, assist, key_gap_s(interval_s, send_mode_from_args(args)), switch_delay_s, turn_delay_s, wrap_delay_s,
            reset_origin, reset_esc_delay_s, reset_ret_delay_s,
            send_mode=send_mode_from_args(args),
        )
    finally:
        assist.close()
        if chain is not None:
            chain["arrived"] = assist.arrived


class PositionCheckError(RuntimeError):
    """移動のキーは送ったが、着いた位置を確認できなかった・合わなかったときの知らせ。"""


def _plain_sleep(seconds: float) -> bool:
    if seconds > 0:
        time.sleep(seconds)
    return True


def _execute_headless_move_keys(
    hwnd: int,
    plan: MovePlan,
    assist: ScreenAssist,
    interval_s: float,
    switch_delay_s: float,
    turn_delay_s: float,
    wrap_delay_s: float,
    reset_origin: bool,
    reset_esc_delay_s: float,
    reset_ret_delay_s: float,
    *,
    send_mode: str = LEGACY_SEND_MODE,
) -> str:
    # 送る係。上キーは、その場から移動する設定のときだけ（どこで使うかは道の組み立てが決める）
    def press(name: str) -> None:
        send_fh6_movement_key(hwnd, key_name_to_vk(name, allow_up=assist.inplace), send_mode)

    def ensure_target(foreground_message: str) -> None:
        problem = fh6_send_problem(hwnd, send_mode, foreground_message)
        if problem:
            raise RuntimeError(problem)

    # 並びの読み込みと文字の読み取りの係は、待ちの間に裏で用意する
    assist.start_background()
    if send_mode == SEND_MODE_BACKGROUND:
        # 前面に表示しない：FH6 のウィンドウであること・最小化されていないことだけを確認する（切り替え後の待ちも無い）
        ensure_target("")
        bridge_log("FH6 window confirmed (send without bringing to front)")
    else:
        if not activate_fh6_window_confirmed(hwnd):
            raise RuntimeError(
                _("Forza Horizon 6 をフォアグラウンドへ切り替えられませんでした。\n安全のためキー入力は送信していません。\n\n診断ログ: {0}").format(bridge_log_path())
            )
        bridge_log("FH6 foreground confirmed")
        if switch_delay_s > 0:
            time.sleep(switch_delay_s)
        if not is_foreground_fh6_window(hwnd):
            raise RuntimeError(
                _("FH6切替後の待機中にFH6として前面確認できなくなりました。\n"
                "安全のためキー入力は送信していません。")
            )
    # キーを送る前（マイデザインが出ている時）に、選択枠を見つけられる窓かを確認する
    assist.probe(_plain_sleep)
    required = assist.screen_required_reason()
    if required:
        # マイバイナルグループ：画面で確認できないときは、キーを 1 つも送らずに止める
        raise PositionCheckError(required)

    # その場から移動する：開き直さずに、画面で読んだ今の位置から差の分だけ送る
    inplace_start: InplaceStart | None = None
    inplace_moves: list[tuple[str, int]] | None = None
    if assist.inplace:
        inplace_start, inplace_moves = decide_inplace_route(assist, _plain_sleep, reset_origin)
        if inplace_start.status == "stop":
            # マイデザインの画面だと確認できない：開き直しの ESC → RET も含め、キーは 1 つも送らない
            bridge_log("route: stopped (" + inplace_start.reason.replace("\n", " ") + ")")
            raise PositionCheckError(inplace_start.reason)
        if inplace_moves is None:
            bridge_log("route: reopen (inplace not used: " + inplace_start.reason + ")")

    done = 0
    if inplace_moves is not None:
        bridge_log(f"route: inplace from={inplace_start.current} to={inplace_start.expected} moves={inplace_moves}")
        try:
            done = send_moves(inplace_moves, press, _plain_sleep, interval_s, turn_delay_s, wrap_delay_s,
                              wrap_press_number(inplace_start.current, inplace_moves, len(assist.entries)),
                              first_key=assist.first_key_watcher(press, _plain_sleep)) or 0
        except KeysIgnoredError:
            if not reset_origin:
                bridge_log("route: stopped (keys ignored by FH6)")
                raise PositionCheckError(keys_ignored_message())
            # FH6 がキーを受け付けない（ペイントを削除した直後など）：その場からの移動はあきらめ、開き直す
            bridge_log("route: reopen (inplace not used: keys ignored by FH6)")
            inplace_moves = None
    if inplace_moves is None:
        if reset_origin:
            ensure_target(_("初期位置リセット前にFH6として前面確認できなくなったため、安全のため中止しました。"))
            bridge_log("origin reset: ESC")
            send_origin_reset_step("ESC", hwnd, send_mode)
            done += 1
            if reset_esc_delay_s > 0:
                time.sleep(reset_esc_delay_s)
            ensure_target(_("RET送信前にFH6として前面確認できなくなったため、安全のため中止しました。"))
            bridge_log("origin reset: RET")
            send_origin_reset_step("RET", hwnd, send_mode)
            done += 1
            if wait_after_reopen(assist, reset_ret_delay_s, _plain_sleep) == "timeout":
                raise RuntimeError(reopen_timeout_message(assist))
            origin = assist.check_origin(_plain_sleep)
            if origin not in ("ok", "unknown", "aborted"):
                raise PositionCheckError(origin)
            ensure_target(_("マイデザイン再入場後にFH6として前面確認できなくなったため、安全のため中止しました。"))

        if plan.horizontal_key and plan.horizontal_presses:
            vk = key_name_to_vk(plan.horizontal_key)
            for i in range(plan.horizontal_presses):
                ensure_target(_("移動中にFH6として前面確認できなくなったため、安全のため中止しました。"))
                send_fh6_movement_key(hwnd, vk, send_mode)
                done += 1
                if i + 1 < plan.horizontal_presses:
                    delay_s = interval_s
                    if plan.horizontal_key == "LEFT" and i == 0:
                        delay_s += wrap_delay_s
                    if delay_s > 0:
                        time.sleep(delay_s)

        if plan.horizontal_presses and plan.vertical_presses and turn_delay_s > 0:
            time.sleep(turn_delay_s)

        if plan.vertical_key and plan.vertical_presses:
            ensure_target(_("上下移動前にFH6として前面確認できなくなったため、安全のため中止しました。"))
            # #001U からの計画は、key_name_to_vk() が左・右・下だけに限る（上キーは使わない）。
            send_fh6_movement_key(hwnd, key_name_to_vk(plan.vertical_key), send_mode)
            done += 1

    outcome = None
    if assist.verify:
        # 送り直しも、移動と同じ関数（送る直前に FH6 を確認する）を通す
        outcome = assist.verify_and_correct(
            press,
            _plain_sleep,
            interval_s,
            turn_delay_s,
            wrap_delay_s,
        )
        done += outcome.keys_sent
    status = outcome.status if outcome else "off"
    route = "inplace" if inplace_moves is not None else ("reopen" if reset_origin else "origin")
    result = (f"complete target=#{plan.target.slot}/#{plan.target.column:03d}{plan.target.row} keys={done} "
              f"route={route} verify={status}")
    bridge_log(result)
    if outcome is not None:
        if outcome.status == "mismatch":
            raise PositionCheckError(outcome.message)
        note = assist.count_note()
        if outcome.status == "unverified":
            bridge_log("verify skipped: " + outcome.reason)
            if assist.screen.require_screen:
                # マイバイナルグループ：確認できなかったことを、黙らずに知らせる
                raise PositionCheckError(_("移動は行いましたが、画面での確認はできませんでした（{0}）。FH6 の画面で位置を確認してください。").format(outcome.reason))
            if note:
                # 件数が合っていないのに確認もできなかったときは、ずれているおそれがあるので知らせる
                raise PositionCheckError(note + "\n" + _("移動は行いましたが、画面での確認はできませんでした（{0}）。FH6 の画面で位置を確認してください。").format(outcome.reason))
        elif note:
            bridge_log("count note: " + note)
    return result


def payload_to_args(payload: dict) -> argparse.Namespace:
    shared = load_shared_move_settings()
    return argparse.Namespace(
        target=str(payload.get("target") or ""),
        last_slot=payload.get("last_slot"),
        livery=normalize_livery_id(payload.get("livery")),
        screen=screen_profile(payload.get("screen")).key,
        group=normalize_group_id(payload.get("group")),
        screen_wait=bool(shared["screen_wait"]),
        verify_position=bool(shared["verify_position"]),
        inplace_move=bool(shared["inplace_move"]),
        # 送り方は Bridge の画面で選ぶ共通設定だけから決める（受け渡しの中身では変えられない）
        send_mode=shared["send_mode"],
        interval_ms=float(payload.get("interval_ms", 50.0)),
        switch_delay_ms=float(payload.get("switch_delay_ms", 500.0)),
        turn_delay_ms=float(payload.get("turn_delay_ms", 200.0)),
        wrap_delay_ms=float(payload.get("wrap_delay_ms", 400.0)),
        reset_origin=bool(payload.get("reset_origin", False)),
        reset_esc_delay_ms=float(payload.get("reset_esc_delay_ms", 500.0)),
        reset_ret_delay_ms=float(payload.get("reset_ret_delay_ms", SHARED_MOVE_SETTINGS_DEFAULTS["reset_ret_delay_ms"])),
        autostart=bool(payload.get("autostart", True)),
        from_protocol=True,
        uri=None,
    )


def pop_latest_ipc_move() -> argparse.Namespace | None:
    """待っている受け渡しを受け取り、一番新しい移動の依頼だけを返す。"""
    queue = ipc_queue_dir()
    if not queue.exists():
        return None
    newest = None
    for path in sorted(queue.glob(f"{IPC_COMMAND_PREFIX}*.json"), key=lambda p: p.name):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and str(payload.get("action") or "").casefold() == "move":
                newest = payload
        except Exception:
            pass
        finally:
            try:
                path.unlink()
            except OSError:
                pass
    return payload_to_args(newest) if isinstance(newest, dict) else None


def run_headless_bridge(args: argparse.Namespace) -> None:
    """Organizer からの Bridge の動きを直に行い、その後、移動の間に届いた依頼を処理する。"""
    current = args
    # 移動の間に届いた次の移動へ、着いた位置を引き継ぐ（その場から移動するときの読み直しを省く）
    chain: dict = {}
    while current is not None:
        try:
            execute_headless_move(current, chain)
        except PositionCheckError as exc:
            play_alert_sound()
            show_bridge_error(str(exc), title=_("FH6での位置の確認"))
        except Exception as exc:
            chain["arrived"] = None
            show_bridge_error(_("FH6への移動を実行できませんでした。\n\n{0}").format(exc))
        # 少し待って、ほぼ同時にブラウザーから起動した物が、依頼を書き終えられるようにする。
        time.sleep(0.18)
        current = pop_latest_ipc_move()

def parse_args() -> argparse.Namespace:
    shared = load_shared_move_settings()
    p = argparse.ArgumentParser(description=f"{APP_NAME} {APP_VERSION}")
    p.add_argument("--target", help=_("移動先。例: 537 / 269U"))
    p.add_argument("--last-slot", type=int, help=_("最終実スロット番号（最大1000）"))
    p.add_argument("--interval-ms", type=float, default=shared["interval_ms"], help=_("キー間隔ms（default: {0:g}）").format(shared['interval_ms']))
    p.add_argument("--switch-delay-ms", type=float, default=shared["switch_delay_ms"], help=_("FH6前面化後の待ち時間ms（default: {0:g}）").format(shared['switch_delay_ms']))
    p.add_argument("--turn-delay-ms", type=float, default=shared["turn_delay_ms"], help=_("横→上下の待ち時間ms（default: {0:g}）").format(shared['turn_delay_ms']))
    p.add_argument("--wrap-delay-ms", type=float, default=shared["wrap_delay_ms"], help=_("001→最終列の左循環後追加待ちms（default: {0:g}）").format(shared['wrap_delay_ms']))
    reset_group = p.add_mutually_exclusive_group()
    reset_group.add_argument("--reset-origin", dest="reset_origin", action="store_true", help=_("移動前に固定の ESC → RET でマイデザインを開き直し #001U へ戻す"))
    reset_group.add_argument("--no-reset-origin", dest="reset_origin", action="store_false", help=_("初期位置リセットを行わない"))
    p.set_defaults(reset_origin=bool(shared["reset_origin"]))
    p.add_argument("--reset-esc-delay-ms", type=float, default=shared["reset_esc_delay_ms"], help=_("初期位置リセットのESC後待ち時間ms（default: {0:g}）").format(shared['reset_esc_delay_ms']))
    p.add_argument("--reset-ret-delay-ms", type=float, default=shared["reset_ret_delay_ms"], help=_("初期位置リセットのRET後待ち時間ms（default: {0:g}）").format(shared['reset_ret_delay_ms']))
    screen_group = p.add_mutually_exclusive_group()
    screen_group.add_argument("--screen-wait", dest="screen_wait", action="store_true", help=_("マイデザインを開き直した後、FH6 の画面を見て、選択枠が表示されるまで待つ"))
    screen_group.add_argument("--no-screen-wait", dest="screen_wait", action="store_false", help=_("画面を見ずに、RET後の待ち時間だけ待つ"))
    verify_group = p.add_mutually_exclusive_group()
    verify_group.add_argument("--verify-position", dest="verify_position", action="store_true", help=_("移動の後、FH6 の画面で位置を確認し、違っていたら送り直す"))
    verify_group.add_argument("--no-verify-position", dest="verify_position", action="store_false", help=_("移動の後の確認をしない"))
    inplace_group = p.add_mutually_exclusive_group()
    inplace_group.add_argument("--inplace-move", dest="inplace_move", action="store_true", help=_("マイデザインを開き直さず、FH6 の画面で読んだ今の位置から移動する（位置の確認がオンのときだけ）"))
    inplace_group.add_argument("--no-inplace-move", dest="inplace_move", action="store_false", help=_("いつも #001U から移動する"))
    p.set_defaults(screen_wait=bool(shared["screen_wait"]), verify_position=bool(shared["verify_position"]),
                   inplace_move=bool(shared["inplace_move"]))
    p.add_argument("--send-mode", choices=SEND_MODES, default=shared["send_mode"],
                   help=_("キーの送り方。background: FH6を前面に表示せずに送る / foreground: FH6を前面に表示して送る（default: {0}）").format(shared["send_mode"]))
    p.add_argument("--uri", help=_("Livery Organizer for FH6 連携URI"))
    # 画面の種類と、行き先のバイナルグループのフォルダー名（URI の screen・group と同じ。確認の bat から使う）
    p.add_argument("--screen", choices=tuple(SCREEN_PROFILES), default=MY_DESIGNS_SCREEN.key, help=argparse.SUPPRESS)
    p.add_argument("--group", default="", help=argparse.SUPPRESS)
    p.add_argument("--autostart", action="store_true", help=argparse.SUPPRESS)
    # Organizer の「作成者のまとめ」から：窓を出して、マイデザインの全件確認を始める
    p.add_argument("--check-all", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--protocol-self-test-output", help=argparse.SUPPRESS)
    p.add_argument("--protocol-self-test-diagnostics-output", help=argparse.SUPPRESS)
    # Organizer の「まとめて登録・解除」から使う（ウィンドウを表示しない。2026-11-21）
    p.add_argument("--register-integration", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--unregister-integration", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args()
    args.from_protocol = False
    args.protocol_action = ""
    args.livery = ""
    args.screen = screen_profile(args.screen).key
    args.group = normalize_group_id(args.group) if args.screen == VINYL_GROUPS_SCREEN.key else ""
    return apply_protocol_uri(args)


def main() -> None:
    set_bridge_language(load_suite_language())
    try:
        args = parse_args()
    except Exception as exc:
        show_bridge_error(_("Organizer連携の引数を読み取れませんでした。\n{0}").format(exc))
        return

    # ビルドキットの退行の確認：作った EXE で、受け口の命令の組み立てを、
    # レジストリに触れず、Tk も起動せずに、そのまま試す。
    self_test_output = str(getattr(args, "protocol_self_test_output", "") or "").strip()
    self_test_diag_output = str(getattr(args, "protocol_self_test_diagnostics_output", "") or "").strip()
    if self_test_output or self_test_diag_output:
        try:
            if self_test_output:
                Path(self_test_output).write_text(protocol_handler_command(), encoding="utf-8")
            if self_test_diag_output:
                Path(self_test_diag_output).write_text(
                    json.dumps(protocol_self_test_diagnostics(), ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
        except Exception as exc:
            raise RuntimeError(f"protocol self-test output failed: {exc}") from exc
        return

    # Organizer の「まとめて登録・解除」から、窓を出さずに Organizer 連携を登録・解除する（2026-11-21）。
    # 起動中の Bridge へ受け渡さないよう、二重起動の確認より前に行う。
    if bool(getattr(args, "register_integration", False)) or bool(getattr(args, "unregister_integration", False)):
        raise SystemExit(run_integration_command(bool(getattr(args, "unregister_integration", False))))

    mutex_handle = None
    try:
        mutex_handle, already_exists = acquire_single_instance_mutex()
        if already_exists:
            # 起動中の画面の Bridge か、ウィンドウを表示しない Bridge がミューテックスを持っている。確認した
            # 位置・時間のデータだけを、ローカルの待ち行列で渡し、この短い間のプロセスは終える。
            try:
                enqueue_ipc_command(args)
            except Exception as exc:
                show_bridge_error(_("起動中のNavigator Bridgeへ指示を渡せませんでした。\n{0}").format(exc))
            return

        clear_stale_ipc_commands()
        set_windows_app_identity()

        if bool(getattr(args, "from_protocol", False)) and getattr(args, "protocol_action", "") == "settings":
            # HTMLからの明示的な共通設定保存。任意キーや移動先は受け付けず、
            # 許容範囲を検証したタイミング設定だけを永続化して終了します。
            save_shared_move_settings(move_settings_from_args(args))
            bridge_log(f"{APP_NAME} {APP_VERSION} shared settings synced from Organizer")
            return

        bridge_mode = bool(getattr(args, "from_protocol", False) and getattr(args, "autostart", False))
        if bridge_mode:
            # 大事：Organizer からの起動では、Tk の窓をまったく作らない。こうして、
            # 隠した窓と前面への切り替えが絡んで、v0.0.10 の失敗の理由が分からなくなった問題を避ける。
            bridge_log(f"{APP_NAME} {APP_VERSION} headless start")
            run_headless_bridge(args)
            return

        root = tk.Tk()
        root.withdraw()  # 組み立てて大きさを合わせるまで隠す（2026-11-21。show_main_window で出す）
        configure_gui_fonts(root)
        set_app_icon(root)
        app = NavigatorApp(root, args)
        show_main_window(root)
        app.target_entry.focus_set()
        root.mainloop()
    finally:
        close_mutex_handle(mutex_handle)


if __name__ == "__main__":
    main()
