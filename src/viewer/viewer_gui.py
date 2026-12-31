# /// script
# requires-python = ">=3.12"
# dependencies = ["Pillow>=10,<13", "numpy>=1.26,<3", "psutil>=5.9,<8", "pywebview>=5.4,<7"]
# ///
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

# 本Viewerの第一者デスクトップ共通設定。旧rM026の保存ファイルとは別管理。
from lo4fh6_desktop_suite.settings import (load_settings as load_suite_settings,
    update_settings as update_suite_settings, viewer_appearance_options, viewer_wheel_source)
from lo4fh6_desktop_suite.theme import PALETTES
from lo4fh6_desktop_suite.runtime import is_packaged, self_command
from lo4fh6_desktop_suite.date_format import format_display_date_text
from lo4fh6_desktop_suite.user_folders import app_folder, documents_dir, follow_documents
import viewer_window_reuse as window_reuse

ROOT = Path(__file__).resolve().parent
BRIDGE = ROOT / "organizer_preview_bridge.py"
DEMO_BRIDGE = ROOT / "original_demo_preview_bridge.py"
VIEWER_FIXTURE_MARKER = "lo4fh6-viewer-fixture.json"
VIEWER_FIXTURE_FORMAT = "lo4fh6_viewer_livery_fixture_v1"
LIVERY_NAME_RE = re.compile(r"^Livery_(\d+)(?:_|$)", re.IGNORECASE)
CONFIG_FORMAT = "lo4fh6_preview_viewer_gui_v1"
SHARED_UI_CSS = ROOT / "tools" / "livery-inspector" / "lo4fh6-ui.css"
# 短いヘルプ（2026-12-02）：3D の画面と同じ部品と文（locales の help.*）を、設定画面の中に埋め込む
HELP_SCRIPT = ROOT / "tools" / "livery-inspector" / "viewer-help.js"
# 縮小画像からペイントを選ぶ画面（2026-12-04。設定画面に埋め込む）
PICKER_SCRIPT = ROOT / "tools" / "livery-inspector" / "livery-picker.js"
CREATOR_SNS_SCRIPT = ROOT / "tools" / "livery-inspector" / "creator-sns.mjs"
CREATOR_SNS_EXPORT_LINE = "export {creatorSnsNode};\n"
# ペイントを窓へドラッグする部品（3D の画面と同じ物）
DROP_SCRIPT = ROOT / "tools" / "livery-inspector" / "livery-drop.js"
# 日付の形（3D の画面と同じ部品。最後の export の行だけを外して、ペイントを選ぶ画面の前に埋め込む。2026-12-09）
DATE_FORMAT_SCRIPT = ROOT / "tools" / "livery-inspector" / "date-format.mjs"
DATE_FORMAT_EXPORT_LINE = "export {dateOrder, formatDisplayDate, formatDisplayDateTime, formatDisplayDateText};"
HELP_LOCALES = ROOT / "tools" / "livery-inspector" / "locales"
HELP_EXPORT_LINE = "export {installViewerHelp, HELP_SECTIONS, HELP_ORDERS};"

BUILD_IDENTITY_PATH = ROOT / "tools" / "livery-inspector" / "lo4fh6-build-identity.json"
BUILD_IDENTITY_SCHEMA = "lo4fh6.viewer.private-build-identity.v1"


def _git_source_revision() -> str:
    """ソースの版（写しの札、または作業ツリーの .git）。git は起動しない（以前は版の表示のためだけに git を
    起動し、黒い窓が出ていた。2026-11-20）。分からなければ空（配布 ZIP へ偽の版を付けない）。"""
    from tools.livery.source_version import source_revision
    try:
        revision = source_revision(ROOT)
    except OSError:
        return ""
    return revision["commit"] if revision else ""


def _build_source_revision() -> str:
    try:
        identity = json.loads(BUILD_IDENTITY_PATH.read_text(encoding="utf-8"))
        revision = identity.get("source_commit", "")
        if (identity.get("schema") == BUILD_IDENTITY_SCHEMA and
                isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision)):
            return revision
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        pass
    return _git_source_revision()


def _build_identity_label() -> str:
    """GUI内の表示は製品基盤と実行ソースを区別する。"""
    try:
        identity = json.loads(BUILD_IDENTITY_PATH.read_text(encoding="utf-8"))
        label = identity.get("display_label")
        if (identity.get("schema") == BUILD_IDENTITY_SCHEMA
                and isinstance(label, str) and 0 < len(label) <= 240):
            return label
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        pass
    revision = _git_source_revision()
    if revision:
        return f"バージョン: Git開発ソース {revision[:12]}｜PRIVATE配布ビルド情報なし（未受入）"
    return "バージョン: 配布ビルド情報なし｜実行ソース未識別（確認が必要）"


def _build_identity_label_en() -> str:
    """設定画面の版の欄の英語の文（_build_identity_label と同じ場合分け。言語を English にしたときに出す。2026-11-29）。
    配布の記録の display_label は日本語の文なので、英語では番号と構築の時刻から組み立てる。"""
    try:
        identity = json.loads(BUILD_IDENTITY_PATH.read_text(encoding="utf-8"))
        label = identity.get("display_label")
        if (identity.get("schema") == BUILD_IDENTITY_SCHEMA
                and isinstance(label, str) and 0 < len(label) <= 240):
            commit = identity.get("source_commit", "")
            built = identity.get("built_at_jst", "")
            if isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit):
                suffix = f" | built {built}" if isinstance(built, str) and re.fullmatch(r"[0-9A-Za-z:-]{1,40}", built) else ""
                return f"Version: PRIVATE build | Git {commit[:12]}{suffix}"
            return "Version: PRIVATE build (running source not identified)"
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        pass
    revision = _git_source_revision()
    if revision:
        return f"Version: Git development source {revision[:12]} | no PRIVATE build information (not accepted)"
    return "Version: no release build information | running source not identified (needs checking)"


def _source_commit_time_jst(revision: str = "") -> str:
    """窓の題名に出すコミットの日時（日本時間の「YYYY-MM-DD HH:MM JST」）。分からなければ空。

    PRIVATE組立の版の記録（組立時に取得した実HEADコミット日時。ZIPのビルド日と混同しない）を先に使い、無ければ
    題名に出す番号（revision）のコミットの日時を、ソースの版（写しの札、または作業ツリーの .git。git は起動しない）から読む（2026-12-09。ソースから動かすときは
    版の記録が無く、日時が出ていなかった）。
    """
    try:
        identity = json.loads(BUILD_IDENTITY_PATH.read_text(encoding="utf-8"))
        committed = identity.get("source_commit_at_jst", "")
        if identity.get("schema") == BUILD_IDENTITY_SCHEMA and isinstance(committed, str) and re.fullmatch(
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} JST", committed
        ):
            return committed
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        pass
    from tools.livery.source_version import source_commit_time_jst
    try:
        return source_commit_time_jst(ROOT, revision) if revision else ""
    except (OSError, ValueError, TypeError, AttributeError):
        return ""


def _window_title(language: str = "ja") -> str:
    """窓の題名。language が en なら英語の文（設定画面の言語に合わせる。2026-11-29）。"""
    # 配布の EXE は名前だけにする（版は設定画面と 3D の画面の版の表示に出る。2026-11-18）。
    if is_packaged():
        return "Livery Viewer for FH6"
    english = language == "en"
    revision = _build_source_revision()
    suffix = ("Git " + revision[:12]) if revision else ("source not identified" if english else "ソース識別なし")
    committed = _source_commit_time_jst(revision)
    if committed:
        # 日時は言語の形（日本語 YYYY/MM/DD HH:MM JST、英語 DD/MM/YYYY HH:MM JST。2026-12-09）
        committed = format_display_date_text(committed, language)
        suffix += f" | commit [{committed}]" if english else f"｜commit【{committed}】"
    if english:
        return f"Livery Viewer for FH6 | {suffix} | PRIVATE"
    return f"Livery Viewer for FH6｜{suffix}｜PRIVATE"



def _shared_ui_css() -> str:
    return SHARED_UI_CSS.read_text(encoding="utf-8")


def _picker_inline_script() -> str:
    """ペイントを選ぶ画面の台本。読めないときは空（「参照...」は今までのフォルダーの選択になる）。"""
    try:
        dates = DATE_FORMAT_SCRIPT.read_text(encoding="utf-8")
        if dates.count(DATE_FORMAT_EXPORT_LINE) != 1:
            return ""
        dates = dates.replace(DATE_FORMAT_EXPORT_LINE, "")
        sns = CREATOR_SNS_SCRIPT.read_text(encoding="utf-8")
        if sns.count(CREATOR_SNS_EXPORT_LINE) != 1:
            return ""
        return dates + sns.replace(CREATOR_SNS_EXPORT_LINE, "") + DROP_SCRIPT.read_text(encoding="utf-8") + PICKER_SCRIPT.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


# 「ペイント無しで車を見る」の欄（2026-12-08）。車名で探して選び、地の塗装の色・仕上げを選んで開く。
# 車の一覧は欄を初めて使うときに Python（plain_cars）から受け取る。探し方は plain_paint.search と同じ（空白で分けた語を
# すべて含む物。大文字小文字・全角半角を問わない）。f 文字列の外に置く（JS の波かっこをそのまま書くため）。
PLAIN_SCRIPT = r"""(() => {
const TEXT = {
  ja: {search: '車名で探す（例：2011 Koenigsegg Agera）', loading: '車の一覧を読み込んでいます...',
    failed: '車の一覧を読み込めませんでした', none: '見つかりません', more: 'ほか {n} 台（検索語を追加して絞り込んでください）',
    pick: '上の一覧から車を選んでください', black: '黒', red: '赤', white: '白', silver: '銀', factory: '工場出荷色 {n}', opening: 'ペイント無しで開いています...',
    autoBody: 'ボディに合わせる', autoFactory: '工場出荷色どおり',
    done: 'ペイント無しで開きました', openFailed: 'ペイント無しで開けませんでした', noGame: 'FH6フォルダーを確認してください'},
  en: {search: 'Search by car name (e.g. 2011 Koenigsegg Agera)', loading: 'Loading the car list...',
    failed: 'Could not load the car list', none: 'No matches', more: '{n} more (type more words to narrow down)',
    pick: 'Choose a car from the list above', black: 'Black', red: 'Red', white: 'White', silver: 'Silver', factory: 'Factory color {n}', opening: 'Opening without a livery...',
    autoBody: 'Match the body', autoFactory: 'As from the factory',
    done: 'Opened without a livery', openFailed: 'Could not open without a livery', noGame: 'Check the FH6 folder'},
};
const LIMIT = 60;
const input = document.getElementById('plain-search');
const results = document.getElementById('plain-results');
const chosenLabel = document.getElementById('plain-chosen');
const colorSelect = document.getElementById('plain-color');
const finishSelect = document.getElementById('plain-finish');
const openButton = document.getElementById('plain-open');
const swatch = document.getElementById('plain-swatch');
// 2 色目（ボディ 2）・リム・ブレーキ（2026-12-09）。名前はゲームの言葉（plain_cars の parts）
const partSelects = {secondary: document.getElementById('plain-secondary'), wheel: document.getElementById('plain-wheel'),
  caliper: document.getElementById('plain-caliper')};
const PART_COLORS = ['auto', 'black', 'red', 'white', 'silver'];
const lang = () => document.getElementById('suite-language')?.value === 'en' ? 'en' : 'ja';
const text = key => (TEXT[lang()] || TEXT.ja)[key] || TEXT.ja[key] || key;
const fold = value => String(value || '').normalize('NFKC').toLowerCase();
let data = null;
let loadingFor = '';
let chosen = null;
// 選んだ車の工場出荷色（plain_factory_colors。車を選ぶたびに受け取る）
let factory = [];
const isFactory = key => /^factory:\d+$/.test(String(key || ''));

function colorLabel(row) {
  if (isFactory(row.key)) return text('factory').replace('{n}', String(row.selector + 1)) + '  ' + row.hex
    + (row.second_hex ? ' / ' + row.second_hex : '');
  return text(row.key);
}
// 2 色目・リム・ブレーキの欄。既定（auto）は、2 色目はボディに合わせる（工場出荷色の仕上げなら工場出荷色どおり）、
// リム・ブレーキは工場出荷のまま（記録を書かない）
function fillParts() {
  for (const [key, select] of Object.entries(partSelects)) {
    if (!select) continue;
    const value = PART_COLORS.includes(select.value) ? select.value : 'auto';
    const auto = key === 'secondary' && finishSelect.value !== 'factory' ? text('autoBody') : text('autoFactory');
    select.replaceChildren(...PART_COLORS.map(color => new Option(color === 'auto' ? auto : text(color), color)));
    select.value = value;
    const name = (data?.parts || []).find(row => row.key === key);
    const label = document.getElementById('plain-' + key + '-label');
    if (label && name) label.textContent = name[lang()] || name.en || name.ja;
  }
}
function partValues() {
  return Object.fromEntries(Object.entries(partSelects).map(([key, select]) => [key, select?.value || 'auto']));
}
// 色・仕上げの欄。工場出荷色の仕上げ（factory）は工場出荷色を選んでいるときだけ出す。
function fillOptions() {
  const rows = [...(data?.colors || [{key: 'black'}, {key: 'red'}, {key: 'white'}, {key: 'silver'}]), ...factory];
  const color = rows.some(row => row.key === colorSelect.value) ? colorSelect.value : rows[0].key;
  colorSelect.replaceChildren(...rows.map(row => new Option(colorLabel(row), row.key)));
  colorSelect.value = color;
  const all = data?.finishes || [{key: 'gloss', ja: '光沢', en: 'Gloss'},
    {key: 'metallic', ja: 'メタリック', en: 'Metallic'}, {key: 'carbon', ja: 'カーボン', en: 'Carbon'}];
  const finishes = all.filter(row => isFactory(color) || row.key !== 'factory');
  const finish = finishes.some(row => row.key === finishSelect.value) ? finishSelect.value : finishes[0].key;
  finishSelect.replaceChildren(...finishes.map(row => new Option(row[lang()] || row.en || row.key, row.key)));
  finishSelect.value = finish;
  const current = rows.find(row => row.key === color);
  swatch.style.background = current?.hex || 'transparent';
  swatch.hidden = !current?.hex;
  fillParts();
}
// 車を選んだら、その車の工場出荷色を受け取り、既定を工場出荷色の 1 番目・工場出荷色の仕上げにする
async function loadFactory(car) {
  factory = [];
  try {
    const r = await pywebview.api.plain_factory_colors(car.id, document.getElementById('game')?.value || '');
    if (chosen === car && r && r.ok) factory = r.colors || [];
  } catch (error) { factory = []; }
  if (chosen !== car) return;
  fillOptions();
  if (factory.length) {
    colorSelect.value = factory[0].key;
    fillOptions();
    finishSelect.value = 'factory';
  }
  lastColor = colorSelect.value;
  fillParts();
}
function showChosen() {
  chosenLabel.textContent = chosen ? (chosen[lang()] || chosen.en) : text('pick');
  openButton.disabled = !chosen;
}
function render() {
  const words = fold(input.value).split(/\s+/).filter(Boolean);
  if (!data || !words.length) {
    results.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    return;
  }
  const found = data.cars.filter(car => words.every(word => car.search.includes(word)));
  const rows = found.slice(0, LIMIT).map(car => {
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('role', 'option');
    button.dataset.id = String(car.id);
    button.classList.toggle('selected', chosen?.id === car.id);
    const name = document.createElement('b');
    name.textContent = car[lang()] || car.en;
    const detail = document.createElement('span');
    detail.textContent = car['detail_' + lang()] || '';
    button.append(name, detail);
    button.addEventListener('click', () => {
      chosen = car;
      input.value = car[lang()] || car.en;
      results.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      showChosen();
      void loadFactory(car);
    });
    return button;
  });
  if (!found.length) rows.push(Object.assign(document.createElement('p'), {textContent: text('none')}));
  else if (found.length > LIMIT) rows.push(Object.assign(document.createElement('p'),
    {textContent: text('more').replace('{n}', String(found.length - LIMIT))}));
  results.replaceChildren(...rows);
  results.hidden = false;
  input.setAttribute('aria-expanded', 'true');
}
async function load() {
  const game = document.getElementById('game')?.value || '';
  if ((data && data.game === game) || loadingFor === game) return;
  loadingFor = game;
  status(text('loading'));
  try {
    const r = await pywebview.api.plain_cars(game);
    if (!(r && r.ok)) { status(text('failed'), true); loadingFor = ''; return; }
    data = {...r, game};
    fillOptions();
    status(tr('ready'));
    render();
  } catch (error) {
    loadingFor = '';
    status(text('failed'), true);
  }
}
window.openPlain = async () => {
  if (!chosen) { status(text('pick'), true); return; }
  status(text('opening'));
  try {
    const r = await pywebview.api.open_plain(chosen.id, colorSelect.value, finishSelect.value,
      document.getElementById('game').value, document.getElementById('output').value, partValues());
    log((r && r.output) || '');
    status(r && r.ok ? text('done') : failureText(r, 'openFailed'), !(r && r.ok));
  } catch (error) {
    log(String(error));
    status(text('openFailed'), true);
  }
};
// 言語を変えたら、欄の文を今の言語にする
function relabel() {
  input.placeholder = text('search');
  fillOptions();
  showChosen();
  if (!results.hidden) render();
}
input.addEventListener('focus', () => { void load(); });
input.addEventListener('input', () => {
  if (chosen && input.value !== (chosen[lang()] || chosen.en)) { chosen = null; factory = []; fillOptions(); showChosen(); }
  void load();
  render();
});
input.addEventListener('keydown', event => {
  if (event.key === 'Escape') { results.hidden = true; input.setAttribute('aria-expanded', 'false'); }
  if (event.key === 'Enter') { const first = results.querySelector('button'); if (first && !results.hidden) first.click(); }
});
document.getElementById('game')?.addEventListener('change', () => { data = null; loadingFor = ''; });
document.getElementById('suite-language')?.addEventListener('change', () => setTimeout(relabel, 0));
// 黒・赤・白から工場出荷色に替えたら、仕上げを工場出荷色の仕上げ（既定）にする
let lastColor = colorSelect.value;
colorSelect.addEventListener('change', () => {
  const fromBasic = !isFactory(lastColor);
  fillOptions();
  if (isFactory(colorSelect.value) && fromBasic) finishSelect.value = 'factory';
  lastColor = colorSelect.value;
  fillParts();
});
finishSelect.addEventListener('change', fillParts);
relabel();
})();"""


def _plain_inline_script() -> str:
    # 台本の中の "</" で、HTML の <script> が途中で終わらないようにする
    return PLAIN_SCRIPT.replace("</", "<\\/")


def _help_inline_script() -> str:
    """設定画面に埋め込むヘルプの台本（2026-12-02）。

    3D の画面の viewer-help.js（最後の export の行だけを外す）と、locales の ja.js・en.js の中身（export default の
    後の物）を 1 つの台本にする。設定画面はファイルを import できないため。読めないときは空を返し、
    設定画面はヘルプのボタンを出さない（設定画面そのものは止めない）。
    """
    try:
        module = HELP_SCRIPT.read_text(encoding="utf-8")
        if module.count(HELP_EXPORT_LINE) != 1:
            return ""
        module = module.replace(HELP_EXPORT_LINE, "")
        texts = {}
        for language in ("ja", "en"):
            source = (HELP_LOCALES / f"{language}.js").read_text(encoding="utf-8")
            _head, found, body = source.partition("export default")
            if not found:
                return ""
            texts[language] = body.strip().rstrip(";")
    except (OSError, UnicodeError):
        return ""
    script = "\n".join((
        "(() => {",
        module,
        "const helpTexts = {ja: " + texts["ja"] + ", en: " + texts["en"] + "};",
        "const helpButton = document.getElementById('gui-help');",
        "const helpLanguage = () => document.getElementById('suite-language')?.value === 'en' ? 'en' : 'ja';",
        "if (helpButton) {",
        "  helpButton.hidden = false;",
        "  installViewerHelp({button: helpButton, screen: 'settings',",
        "    text: key => helpTexts[helpLanguage()][key] ?? helpTexts.en[key] ?? key});",
        "}",
        "})();",
    ))
    # 台本の中の "</" で、HTML の <script> が途中で終わらないようにする（JS の文字列では同じ意味）
    return script.replace("</", "<\\/")


def _local_appdata() -> Path:
    raw = os.environ.get("LOCALAPPDATA")
    if raw:
        return Path(raw)
    return Path.home() / "AppData" / "Local"


def config_path() -> Path:
    return _local_appdata() / "Livery Organizer for FH6" / "PreviewBridge" / "viewer-gui.json"


def log_path() -> Path:
    return _local_appdata() / "Livery Organizer for FH6" / "PreviewBridge" / "viewer-gui.log"


def default_output_root() -> Path:
    return app_folder("preview-cache")


def default_game_folder() -> Path:
    candidates = (
        Path(r"C:\XboxGames\Forza Horizon 6\Content"),
        Path(r"C:\XboxGames\Forza Horizon 6"),
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def normalize_livery_source(value: str | Path) -> Path:
    source = Path(value).expanduser()
    if source.name.casefold() == "c_livery":
        source = source.parent
    return source


def prefer_current_livery_source(value: str | Path) -> Path:
    """変わる番号の行き先でなく、使っている GameSave の ``current`` の別名を保存する。

    確かめた、プロファイルごとの GameSave のリンクだけを対象にする。ふつうに写した
    Livery のフォルダー、リンクでない ``current`` のフォルダー、プロファイルの外を指すリンクは
    決して書き換えない。アカウントの ID やセーブのスロットの番号は決め打ちしない。
    """
    source = normalize_livery_source(value)
    if not LIVERY_NAME_RE.match(source.name):
        return source
    containers_root = source.parent
    slot = containers_root.parent
    profile = slot.parent
    if not (
        containers_root.name.casefold() == "containersroot"
        and slot.name.isascii() and slot.name.isdecimal()
        and profile.name.casefold().startswith("u_")
        and profile.parent.name.casefold() == "pgs"
    ):
        return source
    current = profile / "current"
    try:
        is_link = current.is_symlink() or bool(getattr(current, "is_junction", lambda: False)())
        if not is_link:
            return source
        link_target = current.resolve(strict=True)
        # 動く別名は、このプロファイルの、隣にある番号のスロットを指すこと。
        if link_target.parent != profile.resolve(strict=True) or not link_target.name.isdecimal():
            return source
        candidate = current / "ContainersRoot" / source.name
        if candidate.is_dir() and (candidate / "C_livery").is_file():
            return candidate
    except (OSError, RuntimeError):
        return source
    return source


def _portable_path_name(value: str | Path) -> str:
    raw = str(value).rstrip("\\/")
    parts = [part for part in re.split(r"[\\/]", raw) if part]
    if parts and parts[-1].casefold() == "c_livery":
        parts.pop()
    return parts[-1] if parts else normalize_livery_source(value).name


def infer_car_id(value: str | Path) -> int | None:
    match = LIVERY_NAME_RE.match(_portable_path_name(value))
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


class LauncherInputError(ValueError):
    """設定画面の入力の確かめの失敗。文は日本語、reason は画面が今の言語の文を選ぶ識別子、detail は場所（2026-11-29）。"""

    def __init__(self, reason: str, message: str, detail: str = "") -> None:
        super().__init__(message)
        self.reason = reason
        self.detail = detail


def validate_livery_source(value: str | Path) -> tuple[Path, int]:
    source = prefer_current_livery_source(value)
    c_livery = source / "C_livery"
    if not source.is_dir():
        raise LauncherInputError("liveryNotFound", f"Livery_* フォルダーが見つかりません: {source}", str(source))
    if not c_livery.is_file():
        raise LauncherInputError("cLiveryNotFound", f"C_livery が見つかりません: {source}", str(source))
    car_id = infer_car_id(source)
    if car_id is None:
        raise LauncherInputError("carIdNotFound",
                                 "フォルダー名からCar IDを取得できません。Livery_<Car ID>_* を選択してください。")
    # abspath は、GameSave/current をたどらずに、相対の入力を正規化する。
    return Path(os.path.abspath(source)), car_id


ZIP_MESSAGES = {
    "zipNoLivery": "この ZIP にはペイント（C_livery）がありません",
    "zipManyLiveries": "ペイントが 2 つ以上入った ZIP は開けません",
    "zipTooDeep": "ペイントが 2 階層以上のフォルダーの中にある ZIP は開けません",
    "zipUnreadable": "この ZIP を読めませんでした",
    "fileNoLivery": "ペイント（C_livery）がありません",
}


def _livery_from_zip(value: str) -> tuple[Path, int]:
    """ZIP（と、名前から車が分からないフォルダー）のペイントを作業用のフォルダーに写し、(フォルダー, 車の番号) を返す。"""
    import livery_picker
    try:
        return livery_picker.extract(value)
    except livery_picker.LiveryZipError as exc:
        raise LauncherInputError(exc.reason, ZIP_MESSAGES[exc.reason]) from exc


def _remembered_livery(value: str) -> str:
    """設定に覚えるペイントの場所。ZIP・控えなどは覚えず、前に覚えた値のままにする（ほかの道具が保存のデータの場所として使うため）。"""
    import livery_keep
    import livery_picker
    other = livery_picker.needs_copy(value) or livery_keep.is_kept(value)
    return load_config().get("last_livery_folder", "") if other else str(value or "")


def validate_game_folder(value: str | Path) -> Path:
    root = Path(value).expanduser()
    direct = root / "media" / "livery" / "Vinyls.zip"
    nested = root / "Content" / "media" / "livery" / "Vinyls.zip"
    if direct.is_file() or nested.is_file():
        return root.resolve()
    raise LauncherInputError("gameFolderInvalid",
                             "FH6フォルダーを確認できません。インストール先または Content フォルダーを選択してください。")


def _gamesave_root(path: Path) -> Path | None:
    """パスの祖先のうち、名前が GameSave のフォルダー（無ければ None）。"""
    for candidate in (path, *path.parents):
        if candidate.name.casefold() == "gamesave":
            return candidate
    return None


def output_root_problem(output_value: str | Path, source: str | Path | None = None,
                        game: str | Path | None = None) -> str:
    """preview-cache の置き場が GameSave の中・FH6 のフォルダーの中なら、画面の対訳の名前を返す（問題が無ければ空）。

    GameSave（ペイントのセーブデータ）とゲームのフォルダーには書かない決まり（2026-11-22）。Organizer のレポートの
    出力先と同じく、GameSave という名前のフォルダーは丸ごと守る。GameSave の名前が無い構成では、ペイントの
    ContainersRoot（無ければペイントの親のフォルダー）を守る。比べるときはジャンクション（current など）をたどる。
    """
    text = str(output_value or "").strip()
    if not text:
        return ""
    output = Path(os.path.realpath(Path(text).expanduser()))
    if _gamesave_root(output) is not None:
        return "outputInGameSave"
    if source:
        livery = Path(os.path.realpath(Path(str(source)).expanduser()))
        protected = _gamesave_root(livery) or next(
            (candidate for candidate in (livery, *livery.parents) if candidate.name.casefold() == "containersroot"),
            livery.parent)
        if output == protected or protected in output.parents:
            return "outputInGameSave"
    if game:
        game_root = Path(os.path.realpath(Path(str(game)).expanduser()))
        install = game_root.parent if game_root.name.casefold() == "content" else game_root
        if output == install or install in output.parents:
            return "outputInGameFolder"
    return ""


OUTPUT_PROBLEM_MESSAGES = {
    "outputInGameSave": "preview-cache を GameSave（ペイントの保存データ）の中には置けません。ほかの場所を選んでください。",
    "outputInGameFolder": "preview-cache を FH6 のフォルダーの中には置けません。ほかの場所を選んでください。",
}


def _suite_preferences() -> dict[str, Any]:
    """共有設定の読込失敗は元データを保持し、旧GUIを起動可能にする。"""
    try:
        data = load_suite_settings()
        return {'ui': data['ui'], 'paths': data['paths'], 'appearance': {**viewer_appearance_options(data), 'wheel_source': viewer_wheel_source(data)}, 'warning': ''}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return {'ui': {'language': 'ja', 'theme': 'system'}, 'paths': {},
                'appearance': {'source_material_enabled': True, 'neutral_livery_grade_enabled': True, 'wheel_source': 'source-verified'},
                'warning': '共通設定の読込に失敗しました。既存ファイルは変更していません: ' + str(exc),
                'warning_reason': 'suiteLoadFailed'}


def _save_suite_paths(source: str, game: str, output: str) -> str:
    """旧GUI設定保存後、共有パスだけを更新。失敗しても旧画面の起動は妨げない。"""
    try:
        update_suite_settings({'paths': {
            'game_folder': str(game),
            'livery_folder': str(prefer_current_livery_source(source)) if source else '',
            'output_directory': str(output),
        }})
        return ''
    except (OSError, ValueError, TypeError, TimeoutError) as exc:
        return '共通設定を更新できませんでした（旧Viewer設定は保存済み）: ' + str(exc)


def load_config(path: Path | None = None) -> dict[str, str]:
    target = path or config_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        data = {}
    if not isinstance(data, dict) or data.get("format") != CONFIG_FORMAT:
        data = {}
    # GUIの読み込み時のみ共通設定値を優先し、旧設定とGameSaveを変更しない。
    paths = _suite_preferences()['paths'] if path is None else {}
    return {
        "game_folder": str(paths.get('game_folder') or data.get("game_folder") or default_game_folder()),
        "output_root": follow_documents(paths.get('output_directory') or data.get("output_root")) or str(default_output_root()),
        "last_livery_folder": str(prefer_current_livery_source(paths.get('livery_folder') or data.get('last_livery_folder')))
                              if (paths.get('livery_folder') or data.get('last_livery_folder')) else "",
        # ペイントを選ぶ一覧に利用者が足した場所（2026-12-13。Viewer だけの設定なので共通設定には書かない）。
        # 12-12 の形の zip_folder は 1 件目へ引き継ぐ
        "places": _config_places(data),
        # 検索で、登録した場所（ゲームの保存・控え・足した場所）すべてから探すか（2026-12-26）
        "search_all": data.get("search_all") is True,
    }


def _config_places(data: dict[str, Any]) -> list[str]:
    """設定の places（文字の並び）。無ければ 12-12 の形の zip_folder を 1 件目に。同じ場所は 1 つにまとめる。"""
    raw = data.get("places")
    if not isinstance(raw, list):
        raw = [data.get("zip_folder")] if data.get("zip_folder") else []
    places: list[str] = []
    for value in raw:
        text = str(value or "").strip()
        if text and os.path.normcase(os.path.normpath(text)) not in {os.path.normcase(os.path.normpath(x)) for x in places}:
            places.append(text)
    return places


def save_config(values: dict[str, Any], path: Path | None = None) -> None:
    target = path or config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format": CONFIG_FORMAT,
        "game_folder": str(values.get("game_folder") or ""),
        "output_root": str(values.get("output_root") or ""),
        "last_livery_folder": str(prefer_current_livery_source(values["last_livery_folder"])) if values.get("last_livery_folder") else "",
        # 渡されなければ、前に覚えた場所のまま（ほかの保存で消さない）
        "places": _config_places(values) if "places" in values else load_config(target).get("places", []),
        "search_all": (values if "search_all" in values else load_config(target)).get("search_all") is True,
    }
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, target)


def bridge_command(*args: str) -> list[str]:
    # ソースは今の Python と organizer_preview_bridge.py、EXE は EXE 自身（lo4fh6_desktop_suite.runtime）
    return self_command('bridge', *args)


def load_viewer_fixture_marker(source: Path) -> dict[str, Any] | None:
    marker_path = source / VIEWER_FIXTURE_MARKER
    if not marker_path.is_file():
        return None
    try:
        payload = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Viewer fixture markerを読み取れません: {marker_path}") from exc
    if not isinstance(payload, dict) or payload.get("format") != VIEWER_FIXTURE_FORMAT:
        raise ValueError(f"未対応のViewer fixture markerです: {marker_path}")
    return payload


def preview_command(source: Path, game_folder: Path, output_root: Path, car_id: int, wheel_source: str = "source-verified") -> list[str]:
    fixture = load_viewer_fixture_marker(source)
    if fixture is not None:
        fixture_car_id = int(fixture.get("car_id") or 0)
        if fixture_car_id and fixture_car_id != int(car_id):
            raise ValueError(
                f"Viewer fixtureのCar IDがフォルダー名と一致しません: folder={car_id} fixture={fixture_car_id}"
            )
        return self_command(
            'demo-bridge',
            "--demo-root", str(source),
            "--game-folder", str(game_folder),
            "--car-id", str(car_id),
            "--output-root", str(output_root),
            "--window-mode", "standalone",
        )
    wheel_arg = ("--wheel-source", wheel_source)
    return bridge_command(
        "--source", str(source),
        "--game-folder", str(game_folder),
        "--car-id", str(car_id),
        "--output-root", str(output_root),
        "--window-mode", "standalone",
        *wheel_arg,
    )


def vinyl_groups_command(source_value: str | Path, game_value: str | Path, language: str = "ja") -> list[str]:
    """バイナルグループを見る道具を起動する命令。

    設定画面の欄の値を渡す（空・無い場所は渡さず、道具が共通の設定と既定の場所から決める）。Livery_* フォルダーは、
    その親（保存のデータの ContainersRoot）を探す場所として渡す。
    """
    args: list[str] = []
    source = normalize_livery_source(source_value) if str(source_value or "").strip() else None
    if source is not None and source.is_dir():
        is_livery = (source / "C_livery").is_file() or bool(LIVERY_NAME_RE.match(source.name))
        args += ["--save-root", str(source.parent if is_livery else source)]
    game = Path(str(game_value)).expanduser() if str(game_value or "").strip() else None
    if game is not None and game.is_dir():
        args += ["--game-folder", str(game)]
    args += ["--language", "en" if language == "en" else "ja"]
    return self_command('vinyl-groups', *args)


def _creationflags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if os.name == "nt" else 0


def _child_env() -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    return env


def _windows_file_dialog(title: str, initial: str = "", file_filter: str = "GameDB (SQLite)|*.sqlite;*.sqlite3;*.db|*.*|*.*") -> str:
    """GameDB の SQLite を選ぶ（2026-11-21）。フォルダーの選択と同じく、別の PowerShell の STA の窓で開く。"""
    script = "\n".join([
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)",
        "Add-Type -AssemblyName System.Windows.Forms",
        "$dialog = New-Object System.Windows.Forms.OpenFileDialog",
        "$dialog.Title = $env:LO4FH6_FILE_DIALOG_TITLE",
        "$dialog.Filter = $env:LO4FH6_FILE_DIALOG_FILTER",
        "$dialog.CheckFileExists = $true",
        "if ($env:LO4FH6_FILE_DIALOG_INITIAL_DIR -and [System.IO.Directory]::Exists($env:LO4FH6_FILE_DIALOG_INITIAL_DIR)) "
        "{ $dialog.InitialDirectory = $env:LO4FH6_FILE_DIALOG_INITIAL_DIR }",
        "$owner = New-Object System.Windows.Forms.Form",
        "$owner.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen",
        "$owner.ShowInTaskbar = $false",
        "$owner.TopMost = $true",
        "$owner.Width = 1",
        "$owner.Height = 1",
        "$owner.Opacity = 0",
        "try {",
        "  $owner.Show()",
        "  $owner.Activate()",
        "  $result = $dialog.ShowDialog($owner)",
        "  if ($result -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Write($dialog.FileName) }",
        "}",
        "finally {",
        "  $dialog.Dispose()",
        "  $owner.Close()",
        "  $owner.Dispose()",
        "}",
    ])
    env = _child_env()
    env["LO4FH6_FILE_DIALOG_TITLE"] = title
    env["LO4FH6_FILE_DIALOG_FILTER"] = file_filter
    initial_dir = Path(initial).parent if initial else documents_dir()
    env["LO4FH6_FILE_DIALOG_INITIAL_DIR"] = str(initial_dir) if initial_dir.is_dir() else ""
    result = subprocess.run(
        ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
         "-Command", script],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, creationflags=_creationflags(),
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"Windows file dialog failed (exit {result.returncode}): {detail}")
    return result.stdout.strip()


def _gamedb_reason(error: Exception) -> str:
    """GameDB として使えない理由（organizer_preview_database の英語の知らせ）を、画面に出す言葉の鍵にする。"""
    text = str(error)
    if "not found" in text:
        return "gamedbNotFound"
    if "not a decrypted SQLite" in text or "Unable to open" in text:
        return "gamedbNotSqlite"
    if "missing required" in text:
        return "gamedbMissingTables"
    return "gamedbInvalid"


def gamedb_state() -> dict[str, Any]:
    """設定画面に出す GameDB の今の状態（2026-11-21）。

    設定した物（共有の設定 paths.gamedb_file）と、実際に使う物（探す順で見つかった物）と、その出どころを返す。
    使えない物を設定していれば、その理由も返す。
    """
    from organizer_preview_database import (
        GAMEDB_ENV_VAR, gamedb_enabled, load_suite_gamedb, resolve_database_path, validate_fh6_database)
    configured = load_suite_gamedb()
    state: dict[str, Any] = {"enabled": gamedb_enabled(), "configured": configured, "path": "", "source": "", "reason": ""}
    if configured:
        try:
            validate_fh6_database(configured)
        except ValueError as exc:
            state["reason"] = _gamedb_reason(exc)
    try:
        resolution = resolve_database_path()
    except ValueError as exc:  # 環境変数に使えない物を指定しているとき
        state["source"] = "environment"
        state["path"] = os.environ.get(GAMEDB_ENV_VAR, "")
        state["reason"] = _gamedb_reason(exc)
        return state
    if resolution is not None:
        state["path"] = str(resolution.path)
        state["source"] = resolution.source
    return state


def _windows_folder_dialog(title: str, directory: str = "") -> str:
    # pywebview の知らせの窓を、JS の API の呼び戻しから呼ぶ代わりに、
    # STA の Windows Forms の選ぶ窓を使う。こうして、WebView2・pywebview の組み合わせで、
    # JS の呼び出しはうまくいくのに、フォルダーを選ぶ窓が出てこないことを避ける。
    script = "\n".join([
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)",
        "Add-Type -AssemblyName System.Windows.Forms",
        "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog",
        "$dialog.Description = $env:LO4FH6_FOLDER_DIALOG_TITLE",
        "$dialog.ShowNewFolderButton = $true",
        "if ($env:LO4FH6_FOLDER_DIALOG_INITIAL -and [System.IO.Directory]::Exists($env:LO4FH6_FOLDER_DIALOG_INITIAL)) { $dialog.SelectedPath = $env:LO4FH6_FOLDER_DIALOG_INITIAL }",
        "$owner = New-Object System.Windows.Forms.Form",
        "$owner.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen",
        "$owner.ShowInTaskbar = $false",
        "$owner.TopMost = $true",
        "$owner.Width = 1",
        "$owner.Height = 1",
        "$owner.Opacity = 0",
        "try {",
        "  $owner.Show()",
        "  $owner.Activate()",
        "  $result = $dialog.ShowDialog($owner)",
        "  if ($result -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Write($dialog.SelectedPath) }",
        "}",
        "finally {",
        "  $dialog.Dispose()",
        "  $owner.Close()",
        "  $owner.Dispose()",
        "}",
    ])
    env = _child_env()
    env["LO4FH6_FOLDER_DIALOG_TITLE"] = title
    env["LO4FH6_FOLDER_DIALOG_INITIAL"] = directory if Path(directory).is_dir() else ""
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-STA",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=_creationflags(),
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"Windows folder dialog failed (exit {result.returncode}): {detail}")
    return (result.stdout or "").strip()


def run_bridge_capture(command: list[str]) -> tuple[int, str]:
    result = subprocess.run(
        command,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_child_env(),
        creationflags=_creationflags(),
    )
    text = ((result.stdout or "") + (result.stderr or "")).strip()
    log = log_path()
    log.parent.mkdir(parents=True, exist_ok=True)
    if text:
        with log.open("a", encoding="utf-8", errors="replace") as handle:
            handle.write(text + "\n")
    return int(result.returncode), text


def _launcher_html(config: dict[str, str]) -> str:
    initial = json.dumps(config, ensure_ascii=False).replace('<', '\\u003c')
    suite = _suite_preferences()
    initial_suite = json.dumps({'language': suite['ui'].get('language', 'ja'),
                                'theme': suite['ui'].get('theme', 'system'),
                                'warning': suite['warning'], 'warningReason': suite.get('warning_reason', ''),
                                'appearance': suite['appearance'],
                                'standby': window_reuse.standby_enabled(window_reuse.read_preview_settings())},
                               ensure_ascii=False).replace('<', '\\u003c')
    palette_json = json.dumps(PALETTES, ensure_ascii=True)
    shared_css = _shared_ui_css()
    help_script = _help_inline_script()
    picker_script = _picker_inline_script()
    plain_script = _plain_inline_script()
    # 既存lo4fh6-ui.cssの変数だけを上書きし、rendererやGUIイベント構造は維持。
    def palette(name: str) -> str:
        t = PALETTES[name]
        values = {
            '--lo4-bg': t['background'], '--lo4-panel': t['surface'],
            '--lo4-panel-solid': t['surface'], '--lo4-control': t['surface'],
            '--lo4-line': t['outline'], '--lo4-line-control': t['outline'],
            '--lo4-text': t['text'], '--lo4-text-control': t['text'],
            '--lo4-text-muted': t['muted'], '--lo4-accent': t['accent'],
            '--lo4-accent-border': t['accent'], '--lo4-accent-text': t['accent_text'],
            '--lo4-danger-text': t['error'],
        }
        values['color-scheme'] = name
        return ';'.join(k + ':' + v for k, v in values.items()) + ';'
    light, dark = palette('light'), palette('dark')
    theme_css = ('.lo4-ui[data-suite-theme="light"]{' + light + '}'
                 '.lo4-ui[data-suite-theme="dark"]{' + dark + '}'
                 '.lo4-ui[data-suite-theme="system"]{' + light + '}'
                 '@media(prefers-color-scheme:dark){.lo4-ui[data-suite-theme="system"]{' + dark + '}}')
    return f'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>{shared_css}</style>
<style>{theme_css}</style>
<style>
body{{margin:0}}
main{{max-width:1040px;margin:0 auto;padding:10px 16px 8px;box-sizing:border-box}}h1{{font-size:23px;margin:0 0 4px}}
.title-row{{display:flex;align-items:center;justify-content:space-between;gap:8px}}.title-row .lo4-help-button{{min-height:28px;min-width:28px;margin:0 0 4px}}p{{color:var(--lo4-text-muted);line-height:1.4;margin:0 0 5px}}
.card{{padding:8px 12px;margin-top:7px}}.row{{display:grid;grid-template-columns:150px minmax(0,1fr) 66px;gap:8px;align-items:center;margin:5px 0}}.row>.lo4-button{{width:66px;min-width:66px;padding-left:7px;padding-right:7px}}
label{{color:var(--lo4-text-control)}}input{{width:100%;min-width:0;box-sizing:border-box}}input[type=checkbox]{{width:auto;min-width:0}}
.checkrow{{display:flex;gap:8px;align-items:center;margin:8px 0 2px}}
.primary{{font-weight:700}}#status{{min-height:24px;color:var(--lo4-text-control)}}#status.error{{color:var(--lo4-danger-text)}}
pre{{height:calc(10 * 1.45em);font-size:14px;line-height:1.45;overflow:auto;background:var(--lo4-panel-solid);border:1px solid var(--lo4-line);border-radius:var(--lo4-radius-panel);padding:10px;color:var(--lo4-text-muted);white-space:pre-wrap;margin:6px 0}}
.small{{font-size:14px;color:var(--lo4-text-muted)}}
.gamedb-state{{display:flex;gap:8px;align-items:center;justify-content:space-between;margin:-1px 0 4px 158px;min-height:28px}}
.gamedb-state .lo4-button{{min-height:0;padding:3px 10px;white-space:nowrap}}
.livery-info{{display:flex;gap:10px;align-items:center;margin:2px 0 6px 158px}}.livery-info[hidden]{{display:none}}.livery-info img{{height:64px;border-radius:4px}}
.livery-picker{{position:fixed;inset:0;z-index:50;display:flex;flex-direction:column;background:var(--lo4-bg);color:var(--lo4-text)}}
.livery-picker-head{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--lo4-line)}}.livery-picker-head .lo4-input{{flex:1 1 180px;width:auto}}
.livery-picker-grid{{flex:1;overflow:auto;padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px;align-content:start}}
.livery-picker-card{{position:relative;display:flex;background:var(--lo4-panel-solid);border:1px solid var(--lo4-line);border-radius:6px;min-width:0}}
.livery-picker-body{{flex:1;display:flex;flex-direction:column;gap:2px;padding:6px 6px 40px;text-align:left;font:inherit;color:inherit;cursor:pointer;background:none;border:0;border-radius:6px;min-width:0}}
.creator-sns{{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:28px;height:28px;padding:0;border:0;border-radius:6px;background:none;color:var(--lo4-text-muted);cursor:pointer;vertical-align:middle}}.creator-sns:hover,.creator-sns:focus-visible{{background:var(--lo4-control);color:var(--lo4-text)}}.creator-sns svg{{width:15px;height:15px;fill:currentColor}}.creator-sns.link svg{{width:19px;height:19px}}.creator-sns.bluesky{{color:#1185fe}}.livery-picker-card>.creator-sns{{position:absolute;left:6px;bottom:6px}}#paint-results .creator-sns{{width:26px;height:18px;margin:-1px 0}}
.livery-picker-open{{position:absolute;right:6px;bottom:6px;min-height:28px;padding:3px 14px}}
.livery-picker-note{{padding:6px 16px;border-bottom:1px solid var(--lo4-line)}}.livery-picker-note:empty{{display:none}}.livery-picker-note.error{{color:var(--lo4-danger-text)}}
.livery-picker-all{{display:flex;gap:6px;align-items:center;white-space:nowrap}}.paint-search-all{{margin:-1px 0 6px 158px;width:fit-content}}
.livery-picker-mark.last{{display:none;left:4px;right:auto;background:var(--lo4-accent);color:var(--lo4-bg);font-weight:700}}.livery-picker-card.opened .livery-picker-mark.last{{display:block}}
.livery-picker-card:hover,.livery-picker-card:focus-within,.livery-picker-card.selected,.livery-picker-card.opened{{border-color:var(--lo4-accent)}}.livery-picker-card.opened{{box-shadow:0 0 0 1px var(--lo4-accent)}}.livery-picker-card img{{width:100%;aspect-ratio:670/376;object-fit:contain}}
.livery-picker-card b,.livery-picker-card span{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.livery-picker-thumb{{position:relative;display:block}}.livery-picker-mark{{position:absolute;right:4px;bottom:4px;padding:0 4px;border-radius:3px;font-size:10px;line-height:16px;background:rgba(0,0,0,.6);color:#fff;pointer-events:none}}.livery-picker-places{{grid-column:1/-1;max-width:860px}}.livery-picker-place-list{{list-style:none;margin:8px 0;padding:0}}.livery-picker-place-row{{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:6px 0;border-bottom:1px solid var(--lo4-line)}}.livery-picker-place-name{{flex:1 1 300px;display:flex;flex-direction:column;min-width:0}}.livery-picker-place-name .small{{overflow-wrap:anywhere}}.livery-picker-place-ask{{flex:1 1 100%}}.livery-picker-place-foot{{display:flex;gap:8px}}.lo4-button-danger{{border-color:#c0392b;color:#c0392b}}.livery-picker-mark.group{{right:auto;left:4px;bottom:auto;top:4px;background:rgba(40,70,120,.75)}}
.livery-picker-menu{{position:relative}}.livery-picker-menu:empty{{display:none}}.livery-picker-menu-list{{position:absolute;top:100%;left:0;z-index:2;margin-top:4px;min-width:220px;padding:4px 0;background:var(--lo4-panel-solid);border:1px solid var(--lo4-line);border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,.25)}}.livery-picker-menu-list[hidden]{{display:none}}
.livery-picker-menu-list button{{display:block;width:100%;padding:6px 12px;border:0;background:none;color:inherit;font:inherit;text-align:left;cursor:pointer;white-space:nowrap}}.livery-picker-menu-list button:hover,.livery-picker-menu-list button:focus-visible{{background:var(--lo4-control)}}.livery-picker-skipped:empty{{display:none}}
.plain-results{{margin:-2px 74px 6px 158px;max-height:220px;overflow:auto;border:1px solid var(--lo4-line);border-radius:6px;background:var(--lo4-panel-solid)}}.plain-results[hidden]{{display:none}}
.plain-results button{{display:flex;gap:8px;align-items:baseline;width:100%;padding:5px 9px;border:0;border-bottom:1px solid var(--lo4-line);background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}}
.plain-results button:hover,.plain-results button:focus-visible,.plain-results button.selected{{background:var(--lo4-control);outline:1px solid var(--lo4-accent)}}.plain-results button span{{color:var(--lo4-text-muted);font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.plain-results button .paint-mark{{flex:none;padding:0 5px;border-radius:3px;font-size:11px;line-height:17px;background:rgba(0,0,0,.6);color:#fff}}.plain-results button .paint-mark.group{{background:rgba(40,70,120,.9)}}
.plain-results p{{margin:6px 9px}}
.plain-options{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:flex-end;margin:6px 0 2px}}.plain-options label{{display:flex;gap:6px;align-items:center;white-space:nowrap}}.plain-options select{{width:auto}}.plain-head{{margin:2px 0 4px}}.plain-swatch{{display:inline-block;width:20px;height:20px;border-radius:4px;border:1px solid var(--lo4-line)}}.plain-swatch[hidden]{{display:none}}.plain-chosen{{flex:1 1 200px;min-width:0}}
@media(max-width:700px){{.row{{grid-template-columns:1fr}}.gamedb-state,.livery-info,.plain-results,.paint-search-all{{margin-left:0;margin-right:0}}}}
</style></head><body class="lo4-ui"><main><div class="title-row"><h1>Livery Viewer for FH6</h1><button class="lo4-help-button" id="gui-help" type="button" title="ヘルプ（? キー）" aria-label="ヘルプ（? キー）" hidden>?</button></div>
<div class="small" id="lo4fh6-gui-build-id" style="font-weight:700;margin:0 0 8px" data-label-ja="{html.escape(_build_identity_label())}" data-label-en="{html.escape(_build_identity_label_en())}">{html.escape(_build_identity_label())}</div>
<p data-i18n="description">Organizerと連携して、ペイントを3Dで表示します。ペイントを選んでください。</p>
<div class="card lo4-card"><div class="toolbar lo4-toolbar"><button class="lo4-button" onclick="registerIntegration()" data-i18n="register">Organizer連携を登録</button><button class="lo4-button" onclick="unregisterIntegration()" data-i18n="unregister">連携登録を解除</button></div>
<label class="checkrow" for="standby"><input type="checkbox" id="standby"><span data-i18n="standby">Organizerの起動時に3Dプレビューを準備しておく（最初の表示が速くなります。バックグラウンドでメモリーを使います）</span></label></div>
<div class="card lo4-card"><div class="row"><label for="suite-language" data-i18n="language">言語</label><select class="lo4-select" id="suite-language"><option value="ja">日本語</option><option value="en">English</option></select><span></span></div>
<div class="row"><label for="suite-theme" data-i18n="theme">表示テーマ</label><select class="lo4-select" id="suite-theme"><option value="system" data-i18n="system">システム設定</option><option value="light" data-i18n="light">ライト</option><option value="dark" data-i18n="dark">ダーク</option></select><span></span></div>
</div>
<div class="card lo4-card">
<div class="row"><label data-i18n="game">FH6フォルダー</label><input class="lo4-input" id="game"><button class="lo4-button" onclick="chooseGame()" data-i18n="browse">参照...</button></div>
<div class="row"><label data-i18n="livery">ペイント</label><input class="lo4-input" id="source"><button class="lo4-button" onclick="chooseLivery()" data-i18n="choosePaint">選ぶ...</button></div>
<div class="row"><span></span><input class="lo4-input" id="paint-search" autocomplete="off" spellcheck="false" role="combobox" aria-controls="paint-results" aria-expanded="false" aria-label="ペイントを探す" placeholder="タイトル・作成者・車で探す"><span></span></div>
<label class="checkrow paint-search-all" for="paint-search-all"><input type="checkbox" id="paint-search-all"><span data-i18n="searchAll">登録した場所すべてから探す</span></label>
<div class="plain-results" id="paint-results" role="listbox" hidden></div>
<div class="livery-info" id="livery-info" hidden></div>
<div class="row"><label data-i18n="output">preview-cache</label><input class="lo4-input" id="output"><button class="lo4-button" onclick="chooseOutput()" data-i18n="browse">参照...</button></div>
<div class="row"><label for="gamedb" data-i18n="gamedb">GameDB</label><input class="lo4-input" id="gamedb" spellcheck="false"><button class="lo4-button" onclick="chooseGamedb()" data-i18n="browse">参照...</button></div>
<div class="gamedb-state small"><label style="white-space:nowrap"><input type="checkbox" id="gamedb-enabled" checked> <span data-i18n="gamedbEnabled">GameDB を使う</span></label><span id="gamedb-state" style="flex:1"></span><button class="lo4-button" id="gamedb-clear" onclick="clearGamedb()" data-i18n="gamedbClear" hidden>設定を解除</button></div>
<div class="row"><label for="kept" data-i18n="kept">コピーの保存先</label><input class="lo4-input" id="kept" readonly><button class="lo4-button" onclick="chooseKept()" data-i18n="browse">参照...</button></div>
<div class="gamedb-state small"><span id="kept-state" style="flex:1"></span><button class="lo4-button" id="kept-reset" onclick="resetKept()" data-i18n="keptReset" hidden>既定に戻す</button></div>
<div class="toolbar lo4-toolbar" style="justify-content:flex-end;margin-top:16px"><button class="lo4-button" onclick="openVinylGroups()" data-i18n="vinylGroups">バイナルグループを見る</button><button class="primary lo4-button lo4-button-primary" onclick="openPreview()" data-i18n="open">3Dプレビューを開く</button></div>
</div>
<div class="card lo4-card" id="plain-card">
<div class="plain-head"><b data-i18n="plainHeading">ペイント無しで車を見る</b> <span class="small" data-i18n="plainDescription">ペイントが無い車も、地の塗装の色と仕上げを選んで見られます。</span></div>
<div class="row"><label for="plain-search" data-i18n="plainCar">車名</label><input class="lo4-input" id="plain-search" autocomplete="off" spellcheck="false" role="combobox" aria-controls="plain-results" aria-expanded="false" placeholder="車名で探す（例：2011 Koenigsegg Agera）"><span></span></div>
<div class="plain-results" id="plain-results" role="listbox" hidden></div>
<div class="plain-options"><span class="plain-chosen small" id="plain-chosen"></span><label><span data-i18n="plainColor">色</span> <span class="plain-swatch" id="plain-swatch" hidden></span><select class="lo4-select" id="plain-color"></select></label><label><span data-i18n="plainFinish">仕上げ</span> <select class="lo4-select" id="plain-finish"></select></label><label><span id="plain-secondary-label" data-i18n="plainSecondary">ボディ 2</span> <select class="lo4-select" id="plain-secondary"></select></label><label><span id="plain-wheel-label" data-i18n="plainWheel">リム</span> <select class="lo4-select" id="plain-wheel"></select></label><label><span id="plain-caliper-label" data-i18n="plainCaliper">ブレーキ</span> <select class="lo4-select" id="plain-caliper"></select></label><button class="primary lo4-button lo4-button-primary" id="plain-open" onclick="openPlain()" data-i18n="plainOpen" disabled>ペイント無しで開く</button></div>
</div>
<div class="card lo4-card"><div id="status" data-i18n="ready">準備完了</div><pre id="log"></pre><div class="small"><span data-i18n="log">ログ</span>: {html.escape(str(log_path()))}</div></div>
</main><script>
const INITIAL={initial};
const INITIAL_SUITE={initial_suite};
const I18N={{
 ja: {{liveryNotFound:'Livery_* フォルダーが見つかりません',cLiveryNotFound:'C_livery が見つかりません',carIdNotFound:'フォルダー名からCar IDを取得できません。Livery_<Car ID>_* を選択してください。',gameFolderInvalid:'FH6フォルダーを確認できません。インストール先または Content フォルダーを選択してください。',openFailed:'3Dプレビューを開始できませんでした',unsupportedSetting:'未対応の設定です',suiteSaveFailed:'共通表示設定を保存できません',suiteLoadFailed:'共通設定の読込に失敗しました。既存ファイルは変更していません',description:'Organizerと連携して、ペイントを3Dで表示します。ペイントを選んでください。',language:'言語',theme:'表示テーマ',system:'システム設定',light:'ライト',dark:'ダーク',register:'Organizer連携を登録',unregister:'連携登録を解除',game:'FH6フォルダー',livery:'ペイント',searchAll:'登録した場所すべてから探す',choosePaint:'選ぶ...',zipNoLivery:'この ZIP にはペイント（C_livery）がありません',zipManyLiveries:'ペイントが 2 つ以上入った ZIP は開けません',zipTooDeep:'ペイントが 2 階層以上のフォルダーの中にある ZIP は開けません',zipUnreadable:'この ZIP を読めませんでした',fileNoLivery:'ペイント（C_livery）がありません',output:'preview-cache',browse:'参照...',ready:'準備完了',log:'ログ',open:'3Dプレビューを開く',vinylGroups:'バイナルグループを見る',vinylGroupsOpening:'バイナルグループの画面を開いています...',vinylGroupsDone:'バイナルグループの画面を起動しました',vinylGroupsFailed:'バイナルグループの画面を開始できませんでした',chooseGame:'FH6フォルダーを選択してください...',chooseLivery:'Livery_* フォルダーを選択してください...',chooseOutput:'preview-cache フォルダーを選択してください...',selectFailed:'フォルダー選択に失敗しました',registering:'連携を登録しています...',unregistering:'連携登録を解除しています...',opening:'3Dプレビューを開始しています...',registerFailed:'Organizer連携を登録できませんでした',unregisterFailed:'Organizer連携を解除できませんでした',registerDone:'Organizer連携を登録しました',unregisterDone:'Organizer連携を解除しました',openDone:'3Dプレビューを起動しました',saveDone:'共通表示設定を保存しました',sourceMaterial:'原本材質',neutralGrade:'色補正中立化',wheelMode:'車輪・タイヤ',wheelProxy:'従来の車輪',wheelStock:'原本車輪（タイヤ補完）',wheelVerified:'原本4輪＋タイヤ（ローカル原本・研究比較）',appearanceError:'描画設定を保存できませんでした',standby:'Organizerの起動時に3Dプレビューを準備しておく（最初の表示が速くなります。バックグラウンドでメモリーを使います）',standbyDone:'Organizerの起動時の準備の設定を保存しました',standbyError:'設定を保存できませんでした',gamedb:'GameDB',gamedbEnabled:'GameDB を使う',gamedbOff:'GameDB を使わずに表示します（場所の設定は残ります）',gamedbTurnedOn:'GameDB を使います。次に開くプレビューから反映します',gamedbTurnedOff:'GameDB を使いません。次に開くプレビューから反映します',gamedbClear:'設定を解除',chooseGamedb:'GameDB のファイルを選択してください...',gamedbInUse:'この GameDB を使います（ロゴのステッカーと、ホイール・タイヤの位置・寸法をより正確に表示します）',gamedbFoundDefault:'既定の場所で見つけた GameDB を使います',gamedbEnvironment:'環境変数 LO4FH6_GAMEDB の GameDB を使います（この欄より優先されます）',gamedbNone:'GameDB は未設定です（無くても表示できます。あると、ロゴのステッカーと、ホイール・タイヤをより正確に表示します）',gamedbUnusable:'GameDB として使えません：',gamedbNotFound:'ファイルが見つかりません',gamedbNotSqlite:'SQLite のデータベースとして読めません',gamedbMissingTables:'車の表（data_car など）がそろっていません',gamedbInvalid:'内容を確認できません',gamedbSaveFailed:'GameDB の設定を保存できませんでした',gamedbSaved:'GameDB を設定しました',gamedbCleared:'GameDB の設定を解除しました',kept:'コピーの保存先',chooseKept:'コピーの保存先を選択してください...',keptReset:'既定に戻す',keptDefault:'既定の保存先です（Organizer の「選択→コピーを保存」で使います）',keptCustom:'選んだ保存先を使います（以前の保存先のコピーも「選ぶ」の一覧に表示されます）',keptMissing:'この保存先が見つかりません。取り外したドライブの場合は、接続すると使えます',keptSaved:'コピーの保存先を変更しました。以前のコピーは移動していません',keptResetDone:'コピーの保存先を既定に戻しました。以前のコピーは移動していません',keptSaveFailed:'コピーの保存先を保存できませんでした',keptInGameSave:'コピーを GameSave（ペイントの保存データ）の中には保存できません。ほかの場所を選んでください。',keptInGameFolder:'コピーを FH6 のフォルダーの中には保存できません。ほかの場所を選んでください。',outputInGameSave:'preview-cache を GameSave（ペイントの保存データ）の中には置けません。ほかの場所を選んでください。',outputInGameFolder:'preview-cache を FH6 のフォルダーの中には置けません。ほかの場所を選んでください。',plainHeading:'ペイント無しで車を見る',plainDescription:'ペイントが無い車も、地の塗装の色と仕上げを選んで見られます。',plainCar:'車名',plainColor:'色',plainFinish:'仕上げ',plainOpen:'ペイント無しで開く',plainCarInvalid:'この車は開けません',plainColorInvalid:'この車では選べない色です',plainFinishInvalid:'未対応の仕上げです',plainSecondary:'ボディ 2',plainWheel:'リム',plainCaliper:'ブレーキ',plainPartInvalid:'選べない色です'}},
 en: {{liveryNotFound:'The Livery_* folder was not found',cLiveryNotFound:'C_livery was not found',carIdNotFound:'The Car ID could not be read from the folder name. Choose a Livery_<Car ID>_* folder.',gameFolderInvalid:'The FH6 folder could not be confirmed. Choose the install folder or its Content folder.',openFailed:'Could not start the 3D preview',unsupportedSetting:'This setting is not supported',suiteSaveFailed:'Could not save the shared appearance settings',suiteLoadFailed:'Could not read the shared settings. The existing file was not changed',description:'Preview liveries in 3D and connect with Organizer. Choose a paint to start.',language:'Language',theme:'Theme',system:'Follow system',light:'Light',dark:'Dark',register:'Register Organizer integration',unregister:'Remove Organizer integration',game:'FH6 folder',livery:'Paint',searchAll:'Search all locations',choosePaint:'Choose',zipNoLivery:'This ZIP does not contain a paint (C_livery)',zipManyLiveries:'ZIP files with more than one paint cannot be opened',zipTooDeep:'The paint in this ZIP is more than one folder deep',zipUnreadable:'This ZIP could not be read',fileNoLivery:'There is no paint (C_livery) here',output:'preview-cache',browse:'Browse...',ready:'Ready',log:'Log',open:'Open 3D preview',vinylGroups:'View vinyl groups',vinylGroupsOpening:'Opening the vinyl group window...',vinylGroupsDone:'Vinyl group window launched',vinylGroupsFailed:'Could not start the vinyl group window',chooseGame:'Choose your FH6 folder...',chooseLivery:'Choose a Livery_* folder...',chooseOutput:'Choose preview-cache folder...',selectFailed:'Folder selection failed',registering:'Registering Organizer integration...',unregistering:'Removing Organizer integration...',opening:'Launching 3D preview...',registerFailed:'Could not register Organizer integration',unregisterFailed:'Could not remove Organizer integration',registerDone:'Organizer integration registered',unregisterDone:'Organizer integration removed',openDone:'3D preview launched',saveDone:'Shared appearance saved',sourceMaterial:'Source materials',neutralGrade:'Neutral livery grade',wheelMode:'Wheels / tires',wheelProxy:'Legacy wheels',wheelStock:'Recovered wheel with neutral tire',wheelVerified:'Local original wheels + tires (research comparison)',appearanceError:'Could not save rendering settings',standby:'Prepare the 3D preview when Organizer starts (faster first preview; uses memory in the background)',standbyDone:'Organizer startup preparation setting saved',standbyError:'Could not save the setting',gamedb:'GameDB',gamedbEnabled:'Use GameDB',gamedbOff:'Previews are shown without GameDB (the location setting is kept).',gamedbTurnedOn:'GameDB is on. It applies from the next preview you open.',gamedbTurnedOff:'GameDB is off. It applies from the next preview you open.',gamedbClear:'Clear',chooseGamedb:'Choose the GameDB file...',gamedbInUse:'This GameDB is used (logo stickers and wheel/tire placement and size are shown more accurately).',gamedbFoundDefault:'Using the GameDB found in the default folder.',gamedbEnvironment:'Using the GameDB from the LO4FH6_GAMEDB environment variable (it takes priority over this field).',gamedbNone:'No GameDB is set (previews still work; with a GameDB, logo stickers and wheels/tires are shown more accurately).',gamedbUnusable:'Cannot use this as a GameDB: ',gamedbNotFound:'the file was not found',gamedbNotSqlite:'it cannot be read as an SQLite database',gamedbMissingTables:'the vehicle tables (data_car, etc.) are missing',gamedbInvalid:'its contents could not be verified',gamedbSaveFailed:'Could not save the GameDB setting',gamedbSaved:'GameDB set',gamedbCleared:'GameDB setting cleared',kept:'Saved copies',chooseKept:'Choose the folder for saved copies...',keptReset:'Use default',keptDefault:'Default folder (used by Selected -> Save copies in Organizer).',keptCustom:'Using the folder you chose (copies in earlier folders are still listed under Choose).',keptMissing:'This folder was not found. If it is on a removed drive, connect the drive to use it.',keptSaved:'The folder for saved copies was changed. Existing copies were not moved.',keptResetDone:'The folder for saved copies is back to the default. Existing copies were not moved.',keptSaveFailed:'Could not save the folder for saved copies',keptInGameSave:'Saved copies cannot be inside GameSave (the paint save data). Choose another folder.',keptInGameFolder:'Saved copies cannot be inside the FH6 folder. Choose another folder.',outputInGameSave:'preview-cache cannot be inside GameSave (the paint save data). Choose another folder.',outputInGameFolder:'preview-cache cannot be inside the FH6 folder. Choose another folder.',plainHeading:'View a car without a livery',plainDescription:'Pick a base paint color and finish to view any car, even one without a paint.',plainCar:'Car',plainColor:'Color',plainFinish:'Finish',plainOpen:'Open without a livery',plainCarInvalid:'This car cannot be opened',plainColorInvalid:'This color is not available for this car',plainFinishInvalid:'This finish is not supported',plainSecondary:'Body 2',plainWheel:'Rims',plainCaliper:'Brakes',plainPartInvalid:'This color is not available'}}
}};
const languageInput=document.getElementById('suite-language');
const themeInput=document.getElementById('suite-theme');
function tr(key){{return (I18N[languageInput.value]||I18N.ja)[key]||I18N.ja[key]||key;}}
// Python が返した失敗の文（2026-11-29）。日本語では今までどおり Python の文。ほかの言語では、reason があれば
// その言語の文（detail は場所・終了コードなど言語に依らない値）、無ければ Python の文、それも無ければ fallback の文。
function failureText(r,fallback){{
  if(languageInput.value!=='ja'&&r&&r.reason&&(I18N[languageInput.value]||{{}})[r.reason])return tr(r.reason)+(r.detail?' ('+r.detail+')':'');
  return (r&&r.message)||tr(fallback);
}}
function applySuiteUi(language,theme){{
  const lang=language==='en'?'en':'ja';
  document.documentElement.lang=lang;
  document.body.dataset.suiteTheme=theme;
  for(const node of document.querySelectorAll('[data-i18n]'))node.textContent=I18N[lang][node.dataset.i18n]||node.textContent;
  // 版の欄は Python が作った日本語・英語の文から選ぶ（2026-11-29）
  const buildId=document.getElementById('lo4fh6-gui-build-id');
  if(buildId)buildId.textContent=(lang==='en'?buildId.dataset.labelEn:buildId.dataset.labelJa)||buildId.textContent;
  showGamedb(gamedbLast);
  showKept(keptLast);
  requestAnimationFrame(fitWindow);
}}
// 窓の大きさを中身に合わせる（2026-11-21）。中身の下の端を測って Python に渡し、Python が枠の分を足して窓を変える。
// 読み終わったとき・文字が読み込まれたとき・言語を変えたとき（文の長さで折り返しが変わる）に合わせ直す。
async function fitWindow(){{
  try{{
    if(!(window.pywebview&&window.pywebview.api&&window.pywebview.api.fit_window))return;
    const main=document.querySelector('main');
    const needHeight=Math.ceil(main.getBoundingClientRect().bottom+window.scrollY);
    const needWidth=Math.max(document.documentElement.scrollWidth,window.innerWidth);
    await window.pywebview.api.fit_window(needWidth,needHeight,window.innerWidth,window.innerHeight);
  }}catch(e){{}}
}}
window.addEventListener('pywebviewready',()=>{{(document.fonts?document.fonts.ready:Promise.resolve()).then(()=>requestAnimationFrame(fitWindow))}});
languageInput.value=INITIAL_SUITE.language==='en'?'en':'ja';
themeInput.value=['light','dark','system'].includes(INITIAL_SUITE.theme)?INITIAL_SUITE.theme:'system';
applySuiteUi(languageInput.value,themeInput.value);
async function persistSuiteUi(){{
  const previous={{language:INITIAL_SUITE.language,theme:INITIAL_SUITE.theme}};
  const lang=languageInput.value,theme=themeInput.value;
  const response=await pywebview.api.save_suite_ui(lang,theme);
  if(!response.ok){{
    languageInput.value=previous.language==='en'?'en':'ja';
    themeInput.value=['light','dark','system'].includes(previous.theme)?previous.theme:'system';
    applySuiteUi(languageInput.value,themeInput.value);
    status(failureText(response,'appearanceError'),true);
    return;
  }}
  INITIAL_SUITE.language=lang;INITIAL_SUITE.theme=theme;
  applySuiteUi(lang,theme);
  status(tr('saveDone'));
}}
languageInput.addEventListener('change',()=>persistSuiteUi().catch(e=>status(String(e),true)));
themeInput.addEventListener('change',()=>persistSuiteUi().catch(e=>status(String(e),true)));
// Organizer の起動時に Viewer を温めておくか（共有の設定 viewer_standby_with_organizer、既定はオン。2026-11-21）
const standbyInput=document.getElementById('standby');
standbyInput.checked=INITIAL_SUITE.standby!==false;
standbyInput.addEventListener('change',async()=>{{
  const wanted=standbyInput.checked;
  try {{
    const r=await pywebview.api.save_standby(wanted);
    if(!(r&&r.ok)){{standbyInput.checked=!wanted;status(failureText(r,'standbyError'),true);return;}}
    status(tr('standbyDone'));
  }} catch(e) {{standbyInput.checked=!wanted;status(String(e),true)}}
}});
// 原本材質と色補正中立化は標準機能。GUIから切替えず、古い設定は読み取り専用で保全。
const game=document.getElementById('game'), source=document.getElementById('source'), output=document.getElementById('output'), statusEl=document.getElementById('status'), logEl=document.getElementById('log');
game.value=INITIAL.game_folder||'';source.value=INITIAL.last_livery_folder||'';output.value=INITIAL.output_root||'';
if(INITIAL_SUITE.warning)statusEl.textContent=(languageInput.value!=='ja'&&INITIAL_SUITE.warningReason)?tr(INITIAL_SUITE.warningReason):INITIAL_SUITE.warning;
function status(msg, err=false){{statusEl.textContent=msg;statusEl.className=err?'error':''}}
function log(msg){{if(!msg)return;logEl.textContent+=(logEl.textContent?String.fromCharCode(10):'')+msg;logEl.scrollTop=logEl.scrollHeight}}
async function chooseGame(){{try{{status(tr('chooseGame'));const r=await pywebview.api.choose_game_folder();if(r&&r.path)game.value=r.path;status(tr('ready'))}}catch(e){{log(String(e));status(tr('selectFailed'),true)}}}}
async function chooseLivery(){{try{{status(tr('chooseLivery'));const r=await pywebview.api.choose_livery_folder();if(r&&r.path){{source.value=r.path}}status(tr('ready'))}}catch(e){{log(String(e));status(tr('selectFailed'),true)}}}}
async function chooseOutput(){{try{{status(tr('chooseOutput'));const r=await pywebview.api.choose_output_folder();if(r&&r.reason){{status(tr(r.reason),true);return;}}if(r&&r.path)output.value=r.path;status(tr('ready'))}}catch(e){{log(String(e));status(tr('selectFailed'),true)}}}}
async function registerIntegration(){{
  status(tr('registering'));
  try {{
    const r=await pywebview.api.register_integration();
    log((r&&r.output)||'');
    status(r&&r.ok?tr('registerDone'):failureText(r,'registerFailed'),!(r&&r.ok));
  }} catch(e) {{log(String(e));status(tr('registerFailed'),true)}}
}}
async function unregisterIntegration(){{
  status(tr('unregistering'));
  try {{
    const r=await pywebview.api.unregister_integration();
    log((r&&r.output)||'');
    status(r&&r.ok?tr('unregisterDone'):failureText(r,'unregisterFailed'),!(r&&r.ok));
  }} catch(e) {{log(String(e));status(tr('unregisterFailed'),true)}}
}}
async function openPreview(){{status(tr('opening'));const r=await pywebview.api.open_preview(source.value,game.value,output.value,window.chosenLiveryOrder?.(source.value)??null);if(r.source)source.value=r.source;log(r.output||'');status(r.ok?tr('openDone'):failureText(r,'openFailed'),!r.ok)}}
// バイナルグループを見る道具を別の窓で開く（2026-12-01）。保存のデータの場所は Livery_* フォルダーの親から決める。
async function openVinylGroups(){{status(tr('vinylGroupsOpening'));try{{const r=await pywebview.api.open_vinyl_groups(source.value,game.value);log((r&&r.output)||'');status(r&&r.ok?tr('vinylGroupsDone'):failureText(r,'vinylGroupsFailed'),!(r&&r.ok))}}catch(e){{log(String(e));status(tr('vinylGroupsFailed'),true)}}}}
window.addEventListener('beforeunload',()=>{{pywebview.api.save_settings(source.value,game.value,output.value)}});
// GameDB（2026-11-21）：参照で選ぶか、場所を書いて確定すると、使えるかを確かめてから覚える。下の行に今の状態を出す。
var gamedbLast={{}};
function showGamedb(state){{
  gamedbLast=state||{{}};
  const input=document.getElementById('gamedb'),label=document.getElementById('gamedb-state'),clear=document.getElementById('gamedb-clear');
  if(!input||!label)return;
  const configured=gamedbLast.configured||'';
  if(document.activeElement!==input)input.value=configured||(gamedbLast.source==='stable-user-data'?(gamedbLast.path||''):'');
  const enabled=gamedbLast.enabled!==false;
  document.getElementById('gamedb-enabled').checked=enabled;
  let text;
  if(!enabled)text=tr('gamedbOff');
  else if(gamedbLast.reason&&!gamedbLast.rejected)text=tr('gamedbUnusable')+tr(gamedbLast.reason);
  else if(gamedbLast.source==='environment')text=tr('gamedbEnvironment');
  else if(gamedbLast.path&&gamedbLast.source==='stable-user-data')text=tr('gamedbFoundDefault');
  else if(gamedbLast.path)text=tr('gamedbInUse');
  else text=tr('gamedbNone');
  label.textContent=text;
  if(clear)clear.hidden=!configured;
  requestAnimationFrame(fitWindow);
}}
function afterGamedb(r){{
  if(!r){{status(tr('gamedbSaveFailed'),true);return}}
  showGamedb(r);
  if(r.cancelled){{status(tr('ready'));return}}
  if(r.ok&&r.toggled)status(tr(r.enabled?'gamedbTurnedOn':'gamedbTurnedOff'));
  else if(r.ok)status(r.configured?tr('gamedbSaved'):tr('gamedbCleared'));
  else if(r.reason==='gamedbSaveFailed')status(tr('gamedbSaveFailed'),true);
  else status(tr('gamedbUnusable')+tr(r.reason||'gamedbInvalid'),true);
}}
// ペイントの控えの置き場（2026-12-27）：選ぶとその場で覚える。前の控えは動かさない。
var keptLast={{}};
function showKept(state){{
  keptLast=state||{{}};
  const input=document.getElementById('kept'),label=document.getElementById('kept-state'),reset=document.getElementById('kept-reset');
  if(!input||!label)return;
  input.value=keptLast.path||'';input.title=keptLast.path||'';
  label.textContent=!keptLast.path?'':tr(keptLast.missing?'keptMissing':keptLast.custom?'keptCustom':'keptDefault');
  reset.hidden=!keptLast.custom;
  requestAnimationFrame(fitWindow);
}}
function afterKept(r,done){{
  if(!r||!r.ok){{if(r&&r.message)log(r.message);status(tr((r&&r.reason)||'keptSaveFailed'),true);return}}
  showKept(r);status(r.cancelled?tr('ready'):tr(done));
}}
async function chooseKept(){{status(tr('chooseKept'));try{{afterKept(await pywebview.api.choose_kept_folder(),'keptSaved')}}catch(e){{log(String(e));status(tr('selectFailed'),true)}}}}
async function resetKept(){{try{{afterKept(await pywebview.api.reset_kept_folder(),'keptResetDone')}}catch(e){{log(String(e));status(tr('keptSaveFailed'),true)}}}}
async function chooseGamedb(){{status(tr('chooseGamedb'));try{{afterGamedb(await pywebview.api.choose_gamedb_file())}}catch(e){{status(tr('selectFailed'),true)}}}}
async function saveGamedb(){{try{{afterGamedb(await pywebview.api.set_gamedb(document.getElementById('gamedb').value))}}catch(e){{status(tr('gamedbSaveFailed'),true)}}}}
async function clearGamedb(){{try{{afterGamedb(await pywebview.api.clear_gamedb())}}catch(e){{status(tr('gamedbSaveFailed'),true)}}}}
document.getElementById('gamedb-enabled').addEventListener('change',async e=>{{try{{afterGamedb(await pywebview.api.set_gamedb_enabled(e.target.checked))}}catch(error){{status(tr('gamedbSaveFailed'),true)}}}});
document.getElementById('gamedb').addEventListener('change',()=>{{void saveGamedb()}});
window.addEventListener('pywebviewready',()=>{{pywebview.api.gamedb_state().then(showGamedb).catch(()=>{{}});pywebview.api.kept_state().then(showKept).catch(()=>{{}})}});
</script><script>{picker_script}</script><script>{plain_script}</script><script>{help_script}</script></body></html>'''


def _work_area_logical() -> tuple[int, int]:
    """作業領域（タスクバーを除いた主の画面）の大きさ。pywebview と同じ、拡大率を掛ける前の値。分からなければ (0, 0)。"""
    if sys.platform != "win32":
        return 0, 0
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        rect = wintypes.RECT()
        if not user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
            return 0, 0
        hdc = user32.GetDC(0)
        try:
            dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88) or 96  # LOGPIXELSX
        finally:
            user32.ReleaseDC(0, hdc)
        scale = max(1.0, dpi / 96.0)
        return int((rect.right - rect.left) / scale), int((rect.bottom - rect.top) / scale)
    except Exception:  # noqa: BLE001
        return 0, 0


class ViewerOpener:
    """Viewer で開く依頼を 1 本の順番で渡す（2026-12-26）。

    一覧の「開く」は続けて押せるので、押すたびに Viewer を起動すると、届く順が入れ替わる・ウィンドウが 2 つ開くことが
    ある。開いている Viewer があれば、受付（viewer_window_reuse）へ直接渡し、同じウィンドウの中で切り替える。無ければ起動し、
    受付ができるまで次の依頼を渡さずに待つ。待つ間に続けて届いた依頼は、最後に押した 1 件だけを残す。
    """

    HOST_WAIT_SECONDS = 60.0
    POLL_SECONDS = 0.1

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tickets = 0
        self._latest = 0
        self._pending: list[str] | None = None
        self._thread: threading.Thread | None = None

    def ticket(self) -> int:
        """押した順の番号。ZIP の読み取りなどで準備の時間が違っても、後に押した物を先の物で上書きしないために使う。"""
        with self._lock:
            self._tickets += 1
            return self._tickets

    def submit(self, ticket: int, command: list[str]) -> bool:
        """依頼を渡す。もっと後に押した依頼が先に届いていれば、何もせずに False。"""
        with self._lock:
            if ticket < self._latest:
                return False
            self._latest = ticket
            self._pending = command
            if self._thread is None:
                # 設定画面をすぐ閉じても渡し終えるように、daemon にしない
                self._thread = threading.Thread(target=self._run, name="lo4fh6-viewer-opener")
                self._thread.start()
        return True

    def wait_idle(self, timeout: float | None = None) -> None:
        """渡し終えるまで待つ（試験で使う）。"""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def _run(self) -> None:
        while True:
            with self._lock:
                command, self._pending = self._pending, None
                if command is None:
                    self._thread = None
                    return
            try:
                self._deliver(command)
            except Exception as exc:  # noqa: BLE001  渡せなくても次の依頼は受ける。理由はログに残す
                window_reuse.append_log(f"viewer gui: could not open the viewer: {type(exc).__name__}: {exc}")

    def _deliver(self, command: list[str]) -> None:
        forwardable = command[:2] == bridge_command()
        if forwardable and window_reuse.forward(command[2:], str(ROOT)):
            return
        log = log_path()
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8", errors="replace") as handle:
            # 子の Viewer は自分で始まりと終わりを持つ。設定画面は起動するだけ
            process = subprocess.Popen(command, cwd=str(ROOT), stdout=handle, stderr=subprocess.STDOUT, text=True,
                                       encoding="utf-8", errors="replace", env=_child_env(), creationflags=_creationflags())
        deadline = time.monotonic() + self.HOST_WAIT_SECONDS
        while forwardable and time.monotonic() < deadline and process.poll() is None and not window_reuse.host_running():
            time.sleep(self.POLL_SECONDS)


class LauncherApi:
    def __init__(self) -> None:
        # pywebview の Window は非公開に保つ。pywebview は、公開の
        # js_api の項目を奥までたどる。Window を出すと、
        # ネイティブの WebView2・Accessibility の COM の物を、作業の糸からたどってしまう。
        self._window: Any = None
        self._opener = ViewerOpener()
        # 一覧に出した物（一覧の元の鍵 → {場所: バイナルグループか}）。縮小画像・バイナルグループ・前後の並びは、
        # ここにある場所だけを扱う（ページからの任意の場所は受けない）
        self._listed: dict[str, dict[str, bool]] = {}
        # この設定画面を開いた時刻。前に使ったときの「最後に開いた」は出さない
        self._started = time.time()

    def fit_window(self, need_width: Any, need_height: Any, inner_width: Any, inner_height: Any) -> dict[str, Any]:
        """窓の大きさを、ページが測った中身の大きさ（CSS の px）に合わせる（2026-11-21）。

        枠の分は「今の窓の大きさ − ページの見える大きさ」で求める（pywebview の大きさは、拡大率を掛ける前の値で、
        CSS の px と同じ尺度）。作業領域（タスクバーを除いた画面）より大きくしない。差が小さければ変えない。
        """
        window = self._window
        if window is None:
            return {"ok": False, "message": "window is not ready"}
        try:
            numbers = [int(round(float(value))) for value in (need_width, need_height, inner_width, inner_height)]
        except (TypeError, ValueError):
            return {"ok": False, "message": "invalid size"}
        if min(numbers) <= 0 or max(numbers) > 20000:
            return {"ok": False, "message": "invalid size"}
        need_w, need_h, inner_w, inner_h = numbers
        try:
            outer_w, outer_h = int(window.width), int(window.height)
        except Exception as exc:  # noqa: BLE001  大きさを読めなければ変えない
            return {"ok": False, "message": str(exc)}
        target_w = need_w + max(0, outer_w - inner_w)
        target_h = need_h + max(0, outer_h - inner_h)
        work_w, work_h = _work_area_logical()
        if work_w > 0 and work_h > 0:
            target_w, target_h = min(target_w, work_w), min(target_h, work_h)
        if abs(target_w - outer_w) <= 2 and abs(target_h - outer_h) <= 2:
            return {"ok": True, "resized": False, "width": outer_w, "height": outer_h}
        try:
            window.resize(target_w, target_h)
        except Exception as exc:  # noqa: BLE001  変えられなければ今の大きさのまま
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "resized": True, "width": target_w, "height": target_h}

    @staticmethod
    def _folder_dialog_type(webview_module: Any) -> Any:
        file_dialog = getattr(webview_module, "FileDialog", None)
        if file_dialog is not None and hasattr(file_dialog, "FOLDER"):
            return file_dialog.FOLDER
        legacy = getattr(webview_module, "FOLDER_DIALOG", None)
        if legacy is not None:
            return legacy
        raise RuntimeError("pywebview folder dialog API is unavailable")

    def _folder(self, title: str, directory: str = "") -> str:
        if os.name == "nt":
            return _windows_folder_dialog(title, directory)

        import webview  # type: ignore
        kwargs: dict[str, Any] = {
            "dialog_type": self._folder_dialog_type(webview),
            "allow_multiple": False,
        }
        if directory:
            kwargs["directory"] = directory
        if self._window is None:
            raise RuntimeError("GUI window is not ready")
        result = self._window.create_file_dialog(**kwargs)
        if not result:
            return ""
        if isinstance(result, (list, tuple)):
            return str(result[0]) if result else ""
        return str(result)

    def choose_game_folder(self) -> dict[str, Any]:
        cfg = load_config()
        return {"path": self._folder("FH6フォルダー", cfg.get("game_folder", ""))}

    def choose_livery_folder(self) -> dict[str, Any]:
        cfg = load_config()
        selected = self._folder("Livery_* フォルダー", cfg.get("last_livery_folder", ""))
        path = str(prefer_current_livery_source(selected)) if selected else ""
        return {"path": path, "car_id": infer_car_id(path) if path else None}

    # ---- 縮小画像からペイントを選ぶ（livery-picker.js。2026-12-04） ----
    def _livery_cars(self) -> Any:
        import livery_picker
        return livery_picker.Cars(load_config().get("game_folder", ""), _suite_preferences()['ui'].get('language', 'ja'))

    def _remember_listed(self, key: str, liveries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """一覧に出した場所の控え。読み直しの間も画面は前の一覧を出しているので、読み終わったときに入れ替える。"""
        self._listed[key] = {str(item["path"]): item.get("kind") == "group" for item in liveries}
        return liveries

    def _listed_kind(self, path: Any) -> bool | None:
        """一覧に出した場所なら、バイナルグループか（真偽）。出していなければ None。"""
        text = str(path or "")
        return next((items[text] for items in list(self._listed.values()) if text in items), None)

    def list_liveries(self, kept: bool = False) -> dict[str, Any]:
        import livery_keep
        import livery_picker
        cfg = load_config()
        key = "kept" if kept else "saved"
        try:
            if kept:
                root = livery_keep.kept_root()
                cars = self._livery_cars()
                found = livery_keep.list_kept(lambda folder: livery_picker.list_liveries(folder, cars))
                return {"ok": True, "root": str(root), "liveries": self._remember_listed(key, found)}
            last = Path(cfg["last_livery_folder"]).parent if cfg.get("last_livery_folder") else None
            root = livery_picker.find_root(_suite_preferences()['paths'].get('save_folder'), last)
            if root is None:
                self._remember_listed(key, [])
                return {"ok": False, "empty": True}
            found = livery_picker.list_liveries(root, self._livery_cars())
            return {"ok": True, "root": str(root), "liveries": self._remember_listed(key, found)}
        except Exception as exc:  # noqa: BLE001  一覧が読めなくても、フォルダーの選択は使える
            self._remember_listed(key, [])
            return {"ok": False, "message": str(exc)}

    def item_thumb(self, path: str) -> str:
        """一覧に出した 1 件（フォルダーか ZIP）の縮小画像。"""
        import livery_picker
        return livery_picker.read_place_thumb(Path(str(path))) if self._listed_kind(path) is not None else ""

    def last_opened(self) -> dict[str, Any]:
        """一覧から開いた件のうち、今 Viewer に出ている物（一覧の「最後に開いた」の印。2026-12-26）。

        Viewer の「前のペイント」「次のペイント」で替わった物も入る。まだ無ければ空。at は新しい知らせかを見分ける時刻。
        """
        import livery_picker
        path, at = livery_picker.load_last_opened()
        return {"path": path, "at": at} if path and at >= self._started else {}

    def set_search_all(self, enabled: bool) -> dict[str, Any]:
        """検索の「登録した場所すべてから探す」のオン・オフを覚える（2026-12-26）。"""
        try:
            save_config({**load_config(), "search_all": enabled is True})
        except OSError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True}

    # ---- 一覧の元に利用者が足した場所（2026-12-12。12-13 に ZIP とフォルダーを分けない形へ）。----
    # 直下と 1 階層下のペイントのフォルダー・ZIP を並べ、選ぶと今の道筋（フォルダーはそのまま、ZIP は read_zip → store）で開く。
    def picker_places(self) -> dict[str, Any]:
        """一覧の元の選択に出す、足した場所（名前はフォルダー名、title にパス）。"""
        return {"places": [{"index": index, "name": Path(path).name or path, "path": path, "exists": Path(path).is_dir()}
                           for index, path in enumerate(load_config().get("places", []))]}

    def _place(self, index: Any) -> Path | None:
        places = load_config().get("places", [])
        return Path(places[index]) if isinstance(index, int) and 0 <= index < len(places) else None

    def list_place(self, index: int) -> dict[str, Any]:
        import livery_picker
        root = self._place(index)
        if root is None:
            return {"ok": False, "gone": True}
        if not root.is_dir():
            self._remember_listed(str(root), [])
            return {"ok": False, "missing": True, "root": str(root)}
        try:
            found = livery_picker.list_place(root, self._livery_cars())
        except Exception as exc:  # noqa: BLE001  一覧が読めなくても、ほかの選び方は使える
            self._remember_listed(str(root), [])
            return {"ok": False, "message": str(exc), "root": str(root)}
        self._remember_listed(str(root), found["liveries"])
        return {"ok": True, "root": str(root), **found}

    def add_place(self) -> dict[str, Any]:
        """フォルダーを選んで場所を足す。もう足してある場所なら、その場所の番号を返す。取り消したときは path が空。"""
        cfg = load_config()
        places = cfg.get("places", [])
        path = self._folder("場所を追加", places[-1] if places else "")
        if not path:
            return {"path": ""}
        updated = _config_places({"places": [*places, str(Path(path))]})
        if len(updated) != len(places):
            save_config({**cfg, "places": updated})
        key = os.path.normcase(os.path.normpath(path))
        index = next(i for i, value in enumerate(updated) if os.path.normcase(os.path.normpath(value)) == key)
        return {"path": updated[index], "index": index}

    def remove_place(self, index: int) -> dict[str, Any]:
        """足した場所を一覧から外す（フォルダーの中身には触れない）。"""
        cfg = load_config()
        places = list(cfg.get("places", []))
        if not isinstance(index, int) or not 0 <= index < len(places):
            return {"ok": False}
        del places[index]
        save_config({**cfg, "places": places})
        return {"ok": True}

    def move_place(self, index: int, step: int) -> dict[str, Any]:
        """足した場所の並びを 1 つ上・下へ動かす（場所の管理。2026-12-13）。"""
        cfg = load_config()
        places = list(cfg.get("places", []))
        if not isinstance(index, int) or step not in (-1, 1) or not 0 <= index < len(places) \
                or not 0 <= index + step < len(places):
            return {"ok": False}
        places[index], places[index + step] = places[index + step], places[index]
        save_config({**cfg, "places": places})
        return {"ok": True}

    def open_place_folder(self, index: int) -> None:
        root = self._place(index)
        if root is not None and root.is_dir():
            os.startfile(root)

    def choose_livery_other(self) -> dict[str, Any]:
        """「ほかから開く...」：ZIP はその ZIP、ペイントのフォルダーの中のファイルはそのフォルダーを開く。"""
        import livery_picker
        if os.name != "nt":
            return {"path": ""}
        chosen = _windows_file_dialog("ほかから開く", "", "ペイント|*.zip;C_livery;header;bigThumb.webp|*.*|*.*")
        if not chosen:
            return {"path": ""}
        try:
            return {"path": livery_picker.other_source(chosen)}
        except livery_picker.LiveryZipError as exc:
            return {"path": "", "reason": exc.reason, "message": ZIP_MESSAGES.get(exc.reason, "")}

    def open_kept_folder(self) -> None:
        import livery_keep
        root = livery_keep.kept_root()
        root.mkdir(parents=True, exist_ok=True)
        os.startfile(root)

    def livery_info(self, value: str) -> dict[str, Any]:
        """選んだペイント（フォルダーか ZIP）の題名・車・縮小画像。"""
        import livery_picker
        value = str(value or "").strip().strip('"')
        try:
            info = livery_picker.describe(value, self._livery_cars()) if value else {}
        except livery_picker.LiveryZipError as exc:
            return {"ok": False, "reason": exc.reason}
        except Exception:  # noqa: BLE001  出せなくても選べる
            return {"ok": False}
        return {"ok": bool(info), **info}

    def creator_sns(self) -> dict[str, Any]:
        """作成者の SNS のリンク（X・Bluesky）。Organizer の設定のフォルダーの creator-sns.json を読むだけ。"""
        import creator_sns
        return {"links": creator_sns.load(), "groups": creator_sns.load_groups()}

    def open_creator_sns(self, name: str) -> bool:
        """登録済みの作成者の SNS をブラウザーで開く。ページからは作成者名だけを受け取り、URL は受けない。"""
        import webbrowser

        import creator_sns
        link = creator_sns.find(str(name or ""), creator_sns.load(), creator_sns.load_groups())
        return bool(link) and webbrowser.open_new_tab(link["url"])

    def open_vinyl_group_item(self, value: str) -> dict[str, Any]:
        """一覧で選んだバイナルグループ（2026-12-13）を、「バイナルグループを車に貼って見る」の画面（バイナルグループの道具）で開く。

        開けるのは、一覧に出した物だけ（ページからの任意のパスは受けない）。ZIP と、名前が LayerGroup_* でないフォルダーは
        作業用のフォルダーへ LayerGroup_* の形で写して渡す。車に貼るときの下地のペイントは、ゲームの保存から選ぶ。
        """
        import livery_picker
        text = str(value or "").strip()
        if self._listed_kind(text) is None or not livery_picker.is_group_source(text):
            return {"ok": False, "reason": "vinylGroupsFailed"}
        try:
            folder = livery_picker.group_folder_for(text)
            cfg = load_config()
            command = vinyl_groups_command("", cfg.get("game_folder", ""), _suite_preferences()['ui'].get('language', 'ja'))
            command += ["--group", str(folder)]
            paint_root = livery_picker.find_root(_suite_preferences()['paths'].get('save_folder'))
            if paint_root is not None:
                command += ["--paint-root", str(paint_root)]
            log = log_path()
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8", errors="replace") as handle:
                subprocess.Popen(command, cwd=str(ROOT), stdout=handle, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace", env=_child_env(), creationflags=_creationflags())
        except livery_picker.LiveryZipError as exc:
            return {"ok": False, "reason": exc.reason}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "reason": "vinylGroupsFailed", "detail": type(exc).__name__}
        return {"ok": True, "output": subprocess.list2cmdline(command)}

    def drop_livery(self, name: str, files: Any = None) -> dict[str, Any]:
        """窓へドラッグされたペイントの場所（livery-drop.js。場所が分からなければ、中身を付けて呼び直してもらう）。"""
        import livery_picker
        try:
            path = livery_picker.dropped_source(name, files)
        except livery_picker.LiveryZipError as exc:
            return {"ok": False, "reason": exc.reason}
        return {"ok": True, "path": path} if path else {"ok": False, "retry": files is None}

    def choose_livery_zip(self) -> dict[str, Any]:
        return {"path": _windows_file_dialog("ZIP", "", "ZIP (*.zip)|*.zip") if os.name == "nt" else ""}

    def choose_output_folder(self) -> dict[str, Any]:
        cfg = load_config()
        path = self._folder("preview-cache", cfg.get("output_root", ""))
        # GameSave の中・FH6 のフォルダーの中を選んだときは、欄に入れずに理由を返す
        problem = output_root_problem(path, cfg.get("last_livery_folder", ""), cfg.get("game_folder", "")) if path else ""
        if problem:
            return {"path": "", "reason": problem}
        return {"path": path}

    # ---- ペイントの控えの置き場（2026-12-27） ----
    def kept_state(self) -> dict[str, Any]:
        import livery_keep
        root = livery_keep.kept_root()
        custom = bool(livery_keep.configured_root())
        # 選んだ置き場は、選んだときにはあった場所。既定の置き場は、初めて控えるときに作るので、無くてよい
        return {"ok": True, "path": str(root), "custom": custom, "missing": custom and not root.is_dir()}

    def choose_kept_folder(self) -> dict[str, Any]:
        import livery_keep
        try:
            root = livery_keep.kept_root()
            path = self._folder("コピーの保存先", str(root) if root.is_dir() else "")
            if not path:
                return {**self.kept_state(), "cancelled": True}
            cfg = load_config()
            problem = output_root_problem(path, cfg.get("last_livery_folder", ""), cfg.get("game_folder", ""))
            if problem:
                return {"ok": False, "reason": problem.replace("output", "kept", 1)}
            livery_keep.set_kept_root(str(path))
        except Exception as exc:  # noqa: BLE001  選べない・設定を書けないときは、今の置き場のまま
            return {"ok": False, "message": str(exc)}
        return self.kept_state()

    def reset_kept_folder(self) -> dict[str, Any]:
        import livery_keep
        try:
            livery_keep.set_kept_root("")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc)}
        return self.kept_state()

    # ---- GameDB（2026-11-21。使うのは Viewer だけなので、Viewer の設定画面で設定する） ----
    def gamedb_state(self) -> dict[str, Any]:
        try:
            return {"ok": True, **gamedb_state()}
        except Exception as exc:  # noqa: BLE001  状態が読めなくても画面は止めない
            return {"ok": False, "message": str(exc)}

    def choose_gamedb_file(self) -> dict[str, Any]:
        if os.name != "nt":
            return {"ok": False, "message": "Windows only"}
        try:
            current = gamedb_state()
            selected = _windows_file_dialog("GameDB", current.get("configured") or current.get("path") or "")
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc)}
        if not selected:
            return {"ok": True, "cancelled": True, **gamedb_state()}
        return self.set_gamedb(selected)

    def set_gamedb(self, value: str) -> dict[str, Any]:
        """GameDB を確かめてから覚える（3 つのツールの共有の設定と Viewer の設定）。使えなければ覚えずに理由を返す。"""
        from organizer_preview_database import remember_database
        value = str(value or "").strip().strip('"')
        if not value:
            return self.clear_gamedb()
        try:
            remember_database(value)
        except ValueError as exc:
            return {**gamedb_state(), "ok": False, "reason": _gamedb_reason(exc), "rejected": value}
        except Exception as exc:  # noqa: BLE001  設定を書けなかったとき
            return {**gamedb_state(), "ok": False, "reason": "gamedbSaveFailed", "message": str(exc), "rejected": value}
        return {"ok": True, **gamedb_state()}

    def set_gamedb_enabled(self, enabled: bool) -> dict[str, Any]:
        """「GameDB を使う」の入・切を覚える（場所の設定は残す）。"""
        from organizer_preview_database import save_gamedb_enabled
        try:
            save_gamedb_enabled(enabled is True)
        except Exception as exc:  # noqa: BLE001  設定を書けなかったとき
            return {**gamedb_state(), "ok": False, "reason": "gamedbSaveFailed", "message": str(exc), "rejected": "enabled"}
        return {"ok": True, "toggled": True, **gamedb_state()}

    def clear_gamedb(self) -> dict[str, Any]:
        from organizer_preview_database import forget_database
        try:
            forget_database()
        except Exception as exc:  # noqa: BLE001
            return {**gamedb_state(), "ok": False, "reason": "gamedbSaveFailed", "message": str(exc), "rejected": "clear"}
        return {"ok": True, **gamedb_state()}

    def _integration(self, unregister: bool = False) -> dict[str, Any]:
        # 前にうまくいった登録の命令は変えない。強くしたのは、画面の例外の
        # 境目だけ。固めた EXE では、URI からの別の入口の
        # 振り分けを、公開の承認の前に Windows で確かめる必要がある。
        option = "--unregister-uri-scheme" if unregister else "--register-uri-scheme"
        try:
            code, output = run_bridge_capture(bridge_command(option))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            # pywebview は dict の結果を確かに送れる。例外を出すと、
            # JS の Promise が失敗のままになり、画面が 'registering' のまま止まる。
            verb = "解除" if unregister else "登録"
            return {"ok": False, "message": f"Organizer連携の{verb}に失敗しました ({type(exc).__name__})",
                    "reason": "unregisterFailed" if unregister else "registerFailed", "detail": type(exc).__name__,
                    "output": str(exc)}
        return {
            "ok": code == 0,
            # 画面は reason から今の言語の文を選ぶ（2026-11-29）。detail は言語に依らない値（終了コード）
            **({} if code == 0 else {"reason": "unregisterFailed" if unregister else "registerFailed",
                                     "detail": f"exit {code}"}),
            "message": "Organizer連携を解除しました" if unregister and code == 0 else (
                "Organizer連携を登録しました" if code == 0 else (
                    f"連携処理に失敗しました (exit {code}): " +
                    next((line.strip()[:280] for line in reversed(output.splitlines())
                          if any(word in line.casefold()
                                 for word in ("error", "exception", "failed", "not found"))),
                         (output.splitlines()[-1][:280] if output.splitlines() else "詳細はGUIログを参照"))
                )
            ),
            "output": output,
        }

    def register_integration(self) -> dict[str, Any]:
        return self._integration(False)

    def unregister_integration(self) -> dict[str, Any]:
        return self._integration(True)

    def save_suite_ui(self, language: str, theme: str) -> dict[str, Any]:
        """共有UI設定だけを保存。旧rM026設定やGameSaveを書き換えない。"""
        if language not in ('ja', 'en') or theme not in ('light', 'dark', 'system'):
            return {'ok': False, 'message': '未対応の表示設定です', 'reason': 'unsupportedSetting'}
        try:
            update_suite_settings({'ui': {'language': language, 'theme': theme}})
        except (OSError, ValueError, TypeError, TimeoutError) as exc:
            return {'ok': False, 'message': '共通表示設定を保存できません: ' + str(exc), 'reason': 'suiteSaveFailed',
                    'detail': type(exc).__name__}
        # 窓の題名も言語に合わせる（2026-11-29）。変えられなくても設定の保存は済んでいる
        window = self._window
        if window is not None:
            try:
                window.set_title(_window_title(language))
            except Exception:  # noqa: BLE001
                pass
        return {'ok': True}

    def save_standby(self, enabled: bool) -> dict[str, Any]:
        """Organizer の起動時に Viewer を温めておくか（共有の設定 viewer_standby_with_organizer。2026-11-21）。"""
        if not isinstance(enabled, bool):
            return {'ok': False, 'message': '未対応の設定です', 'reason': 'unsupportedSetting'}
        try:
            from organizer_preview_database import update_shared_settings
            update_shared_settings({window_reuse.STANDBY_SETTING: enabled})
            return {'ok': True}
        except (OSError, ValueError, TypeError) as exc:
            return {'ok': False, 'message': '設定を保存できません: ' + str(exc), 'reason': 'standbyError',
                    'detail': type(exc).__name__}

    def save_settings(self, source: str, game_folder: str, output_root: str) -> dict[str, Any]:
        # GameSave の中・FH6 のフォルダーの中の preview-cache は覚えない（前に覚えた値のまま）
        if output_root_problem(output_root, source, game_folder):
            output_root = load_config().get("output_root", "")
        save_config({
            "game_folder": game_folder,
            "output_root": output_root,
            "last_livery_folder": _remembered_livery(source),
        })
        warning = _save_suite_paths(_remembered_livery(source), game_folder, output_root)
        return {'ok': not bool(warning), 'warning': warning}

    def _open_order_arguments(self, order: Any, source_value: str) -> list[str]:
        """一覧・検索から開いたときの並び（ページが渡す場所の並び）を、Viewer に渡す引数にする（2026-12-26）。

        一覧に出したペイントだけを使う（バイナルグループは別の画面で開くので外す）。2 件に満たない・開く物が並びに
        無いときは空（Viewer は「前のペイント」「次のペイント」を出さない）。
        """
        import livery_picker
        paths = [path for path in order if self._listed_kind(path) is False] if isinstance(order, list) else []
        if len(paths) < 2 or source_value not in paths:
            return []
        try:
            saved = livery_picker.save_open_order(paths)
        except OSError:  # 並びを書けなくても、ペイントは開く
            return []
        return ["--open-order", str(saved), "--open-order-index", str(paths.index(source_value))]

    def open_preview(self, source_value: str, game_value: str, output_value: str, order: Any = None) -> dict[str, Any]:
        """ペイントを Viewer で開く。order は、一覧・検索から開いたときの、そのときの絞り込みと並びの順の場所。"""
        ticket = self._opener.ticket()
        try:
            source_value = str(source_value or "").strip().strip('"')
            import livery_picker
            copied = livery_picker.needs_copy(source_value)
            source, car_id = (_livery_from_zip if copied else validate_livery_source)(source_value)
            remembered = _remembered_livery(source_value if copied else source)
            game = validate_game_folder(game_value)
            # GameSave の中・FH6 のフォルダーの中には準備の結果を書かない（フォルダーも作らない）
            problem = output_root_problem(output_value, source, game)
            if problem:
                return {"ok": False, "message": OUTPUT_PROBLEM_MESSAGES[problem], "reason": problem, "output": ""}
            output = Path(output_value).expanduser().resolve()
            output.mkdir(parents=True, exist_ok=True)
            save_config({
                "game_folder": str(game),
                "output_root": str(output),
                "last_livery_folder": remembered,
            })
            shared_warning = _save_suite_paths(remembered, str(game), str(output))
        except LauncherInputError as exc:
            return {"ok": False, "message": str(exc), "reason": exc.reason, "detail": exc.detail, "output": ""}
        except Exception as exc:
            return {"ok": False, "message": str(exc), "reason": "openFailed", "detail": type(exc).__name__, "output": ""}

        command = preview_command(source, game, output, car_id, viewer_wheel_source())
        if command[:2] == bridge_command():
            command += self._open_order_arguments(order, source_value)
        # 裏の糸から pywebview の Window に触れない（画面の糸でない所から WebView2 の COM に触れるのを避ける）
        self._opener.submit(ticket, command)
        return {
            "ok": True,
            "source": source_value if copied else str(source),
            "message": "3Dプレビューを起動しました",
            "output": subprocess.list2cmdline(command),
            "car_id": car_id,
            "shared_settings_warning": shared_warning,
        }


    # ---- ペイント無しで車を見る（2026-12-08） ----
    def plain_cars(self, game_value: str = "") -> dict[str, Any]:
        """開ける車の一覧（日本語・英語の名前と探す文字）と、色・仕上げの選べる物（仕上げの名前はゲームの言葉）。"""
        import plain_paint
        try:
            game = validate_game_folder(game_value or load_config().get("game_folder", ""))
            language = _suite_preferences()['ui'].get('language', 'ja')
            cars = plain_paint.CarCatalog(game, language).cars()
            names = plain_paint.finish_rows(game)
            # 2 色目・リム・ブレーキの欄の名前（ゲームの言葉。2026-12-09）
            parts = plain_paint.part_rows(game)
        except LauncherInputError as exc:
            return {"ok": False, "reason": exc.reason}
        except Exception as exc:  # noqa: BLE001  一覧が読めなくても、ほかの欄は使える
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "cars": cars, "colors": [{"key": key} for key in plain_paint.COLORS], "finishes": names,
                "parts": parts}

    def plain_factory_colors(self, car_id: Any, game_value: str = "") -> dict[str, Any]:
        """選んだ車の工場出荷色（選択番号と見本の色）。読めなければ空の一覧（黒・赤・白は選べる）。"""
        import plain_paint
        try:
            if isinstance(car_id, bool) or not str(car_id).isdecimal():
                return {"ok": False, "reason": "plainCarInvalid"}
            game = validate_game_folder(game_value or load_config().get("game_folder", ""))
            rows = plain_paint.factory_colors(game, int(car_id))
        except LauncherInputError as exc:
            return {"ok": False, "reason": exc.reason}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "colors": [{"key": row["key"], "selector": row["selector"], "hex": row["hex"],
                                        **({"second_hex": row["second_color_hex"]} if row.get("second_color_hex") else {})}
                                       for row in rows]}

    def open_plain(self, car_id: Any, color: str, finish: str, game_value: str, output_value: str,
                   parts: Any = None) -> dict[str, Any]:
        """ペイント無し（地の塗装の色・仕上げだけ）で車を開く。準備・表示はペイントを開くときと同じ道を通す。

        parts は 2 色目・リム・ブレーキの選択（plain_paint.validate_parts。2026-12-09）。
        """
        import plain_paint
        ticket = self._opener.ticket()
        try:
            color, finish = plain_paint.validate_choice(color, finish)
            # 純正のペイントの入・切（parts の stock_livery。無ければ入。2026-12-13）
            stock_livery = plain_paint.stock_livery_from_parts(parts)
            parts = plain_paint.validate_parts(parts)
            if isinstance(car_id, bool) or not isinstance(car_id, (int, str)) or not str(car_id).isdecimal():
                raise plain_paint.PlainPaintError("plainCarInvalid")
            car_id = int(car_id)
            game = validate_game_folder(game_value)
            language = _suite_preferences()['ui'].get('language', 'ja')
            name = plain_paint.CarCatalog(game, language).name(car_id)
            if not name:
                raise plain_paint.PlainPaintError("plainCarInvalid")
            problem = output_root_problem(output_value, None, game)
            if problem:
                return {"ok": False, "message": OUTPUT_PROBLEM_MESSAGES[problem], "reason": problem, "output": ""}
            output = Path(output_value).expanduser().resolve()
            output.mkdir(parents=True, exist_ok=True)
            config = load_config()
            save_config({"game_folder": str(game), "output_root": str(output),
                         "last_livery_folder": config.get("last_livery_folder", "")})
            title = plain_paint.title_for(name, language)
            source = plain_paint.store(car_id, color, finish, title, plain_paint.factory_colors(game, car_id),
                                       parts=parts, stock_livery=stock_livery)
        except plain_paint.PlainPaintError as exc:
            return {"ok": False, "message": exc.reason, "reason": exc.reason, "output": ""}
        except LauncherInputError as exc:
            return {"ok": False, "message": str(exc), "reason": exc.reason, "detail": exc.detail, "output": ""}
        except Exception as exc:
            return {"ok": False, "message": str(exc), "reason": "openFailed", "detail": type(exc).__name__, "output": ""}
        command = preview_command(source, game, output, car_id, viewer_wheel_source()) + ["--title", title]
        self._opener.submit(ticket, command)
        return {"ok": True, "message": "ペイント無しで開きました", "output": subprocess.list2cmdline(command),
                "car_id": car_id, "source": str(source)}

    def open_vinyl_groups(self, source_value: str, game_value: str) -> dict[str, Any]:
        """バイナルグループを見る道具を、別のプロセス・別の窓で開く（2026-12-01）。"""
        try:
            command = vinyl_groups_command(source_value, game_value, _suite_preferences()['ui'].get('language', 'ja'))
            log = log_path()
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8", errors="replace") as handle:
                subprocess.Popen(command, cwd=str(ROOT), stdout=handle, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace", env=_child_env(), creationflags=_creationflags())
        except Exception as exc:
            return {"ok": False, "message": "バイナルグループの画面を開始できませんでした", "reason": "vinylGroupsFailed",
                    "detail": type(exc).__name__, "output": ""}
        return {"ok": True, "message": "バイナルグループの画面を起動しました", "output": subprocess.list2cmdline(command)}


def main() -> int:
    try:
        import webview  # type: ignore
    except Exception as exc:
        raise SystemExit(f"pywebview is required for the Viewer GUI: {exc}")

    import livery_picker
    livery_picker.accept_dropped_paths()
    api = LauncherApi()
    window = webview.create_window(
        _window_title(_suite_preferences()['ui'].get('language', 'ja')),
        html=_launcher_html(load_config()),
        # 最初の大きさは目安（日本語・拡大率 100% で合わせた後の高さ 約 774 より少し大きい値。最初に中身が切れて
        # 見えず、起動直後に窓が大きく縮んで見えないように）。読み終わったら、ページが中身に合わせ直す（fit_window、2026-11-21）
        width=1040,
        height=780,
        min_size=(720, 480),
        js_api=api,
        text_select=True,
    )
    api._window = window
    from viewer_app_icon import start_options as icon_options
    webview.start(gui="edgechromium", debug=False, private_mode=True, **icon_options(webview.start))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
