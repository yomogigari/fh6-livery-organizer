from __future__ import annotations
from .png_settings import PNG_COMPRESS_LEVEL

import hashlib
import json
import struct
import math
import mimetypes
import re
import secrets
import threading
import time
import zlib
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client as _http_client
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .evidence_mode import evidence_enabled


@lru_cache(maxsize=4096)
def _resolved_path(value: str) -> Path:
    """場所の文字列を正規化した Path（同じプロセスでは覚える）。

    Windows の Path.resolve は場所ごとにファイルを開いて本当の名前を問い合わせるので、ゲームのフォルダー
    （C:/XboxGames の下）では 1 回が重い。画像を 1 枚渡すたびに同じ ZIP の場所を正規化していた（2026-11-28 の測りで、
    初めて開く車 1 台あたり 1 秒近く）。同じプロセスの中で、ゲームのフォルダーの中の場所の結び付きは変わらない。
    """
    return Path(value).resolve()
from .package import FullLiveryPackageError, read_package_member, validate_livery_inspection_artifact
from .render_contract import MASK_PAGE_COUNT, RENDER_CONTRACT_FORMAT

# 部品の画像の束（api/local-render/texture-bundle）の形：印と版（8 バイト）・数（4 バイト）、続けて項目ごとに
# 名前の長さ（2 バイト）・名前（ASCII）・中身の長さ（4 バイト）・中身（1 枚ごとの受け口が返すのと同じバイト列）。
TEXTURE_BUNDLE_MAGIC = b"LO4BDL\0\1"
TEXTURE_BUNDLE_LIMIT = 512  # 1 回の束に入れる最大の数（1 台は 約 250 枚）
TEXTURE_BUNDLE_THREADS = 4  # 束 1 つの原本を並行に読む糸の数（ページは束を 24 枚ずつに分けて最大 6 つ同時に頼む）
_SHA256_NAME = re.compile(r"[0-9a-f]{64}")


def original_matches(data: bytes, sha256: str) -> bool:
    """記録した位置から読んだ原本が記録と同じか。普段は、位置から読めた（大きさが合った）ことで足りるとし、SHA-256 の
    照合は開発用（LO4FH6_EVIDENCE=1）のときだけ行う（1 台で原本 約 16 MB を毎回照合していた。2026-11-23）。"""
    if not evidence_enabled():
        return True
    return hashlib.sha256(data).hexdigest() == sha256



def git_checkout_identity(static_root: Path) -> dict | None:
    """Viewer のソースの版（写しの札、または作業ツリーの .git）。PRIVATE 受入済みの配布物を偽装しない。

    固定の Viewer の入口に一致したときだけ返す。git は起動しない（tools.livery.source_version。以前は版の表示の
    ためだけに git を 4 回起動し、Viewer の窓から黒い窓が出ていた。2026-11-20）。
    ユーザー・ゲームの場所、remote の URL、Git の設定は WebView2 へ出さない。
    """
    from .source_version import safe_branch, source_revision
    repo = Path(__file__).resolve().parents[4]
    if static_root.resolve() != (repo / "src/viewer/tools/livery-inspector").resolve():
        return None
    revision = source_revision(repo / "src" / "viewer")
    if revision is None:
        return None
    commit = revision["commit"]
    date = ""
    if revision["source_type"] == "git-archive":
        branch = ""
        date = revision["committed"][:10]
        label = f"バージョン: ソース {commit[:12]}" + (f"（{date}）" if date else "")
    else:
        # branch 名は利用者が付けられるので、画面には安全な限られた文字だけを出す。
        branch = safe_branch(revision["branch"])
        label = f"バージョン: Git開発ソース {commit[:12]}｜branch {branch}｜PRIVATE配布版ではありません（製品承認は別）"
    return {
        "schema": "lo4fh6.viewer.runtime-source-identity.v1",
        "display_label": label,
        "source_commit": commit,
        "source_branch": branch,
        # display_label は日本語の文。ページは言語に合わせて、番号・ブランチ・日付から文を組み立て直す（2026-11-29）。
        "source_committed_date": date,
        "source_type": revision["source_type"],
        # 作業ツリーの変更の有無は git に比べさせないと分からないので出さない。
        "worktree_modified": None,
        "private_release_approved": False,
        "release_approval_claimed": False,
    }


# 段階に分けた表示で、ページが次の段を 1 回の問い合わせで待つ最長の秒（来なければページがもう一度求める）。
PROGRESSIVE_WAIT_SECONDS = 20.0
# 開く部品の記録を後から渡すとき、1 回の求めで待つ秒（来なければページはもう一度求める。2026-12-12）
OPEN_PARTS_WAIT_SECONDS = 15.0


class _InspectorHTTPServer(ThreadingHTTPServer):
    # ページは viewer.js と数十の部品を同時に読み込む。段階に分けた表示では、その間も準備の計算が続き、受付の糸が
    # GIL を待つので、受付の待ち行列を広げる（既定の 5 件では接続が断られ、viewer.js の読み込みが失敗した。2026-11-22）。
    request_queue_size = 128



# ---- 要求の見出しの速い読み（2026-11-23） ----
# http.server は要求の見出しを email のパーサー（Python で書かれた物）で読み、ページが画像・GLB を頼むたびに 1 回
# 約 0.2 ms、初めて開く車で 1 台 約 0.05 秒、GIL を持っていた。この窓口の糸の要求だけ、1 行ずつ「名前: 値」に分けて
# 同じ HTTPMessage を作る（名前はそのまま、値は compat32 の header_source_parse と同じく前の空白と後ろの改行を除く）。
# 続きの行・名前に使えない文字・行の途中の改行など、見慣れない形の見出しは今までどおり email のパーサーで読む。
_FAST_HEADER_THREAD = threading.local()
_HEADER_NAME = re.compile(r"[\x21-\x39\x3b-\x7e]+")
_ORIGINAL_PARSE_HEADERS = _http_client.parse_headers


def _fast_header_message(lines: list[bytes], message_class):
    pairs = []
    for raw in lines:
        if raw in (b"\r\n", b"\n", b""):
            break
        line = raw.decode("iso-8859-1")
        body = line[:-2] if line.endswith("\r\n") else line[:-1] if line.endswith("\n") else None
        if body is None or "\r" in body or "\n" in body:
            return None
        name, colon, value = body.partition(":")
        if not colon or not _HEADER_NAME.fullmatch(name):
            return None
        pairs.append((name, value.lstrip(" \t\r\n").rstrip("\r\n")))
    message = message_class()
    for name, value in pairs:
        message[name] = value
    message.set_payload("")
    return message


def _parse_headers(fp, _class=_http_client.HTTPMessage):
    if not getattr(_FAST_HEADER_THREAD, "active", False):
        return _ORIGINAL_PARSE_HEADERS(fp, _class)
    lines = _http_client._read_headers(fp)  # 同じ行の長さ・数の上限と例外
    message = _fast_header_message(lines, _class)
    return message if message is not None else _http_client._parse_header_lines(lines, _class)


if _http_client.parse_headers is _ORIGINAL_PARSE_HEADERS:
    _http_client.parse_headers = _parse_headers

def _plain_paint_for_page(value: object) -> dict:
    """ペイント無しの今の色・仕上げと選べる物（plain_paint.plain_paint_info の形）を、ページへ渡す値だけに絞る（2026-12-08）。

    形の合わない物は空（ページは「ペイント無し」の欄を出さない）。文字は短く切る。
    """
    if not isinstance(value, dict):
        return {}

    def text(item: object, limit: int = 80) -> str:
        return item.strip()[:limit] if isinstance(item, str) else ""

    colors = []
    for row in value.get("colors") or []:
        if isinstance(row, dict) and text(row.get("key"), 16):
            color = {"key": text(row.get("key"), 16)}
            if re.fullmatch(r"#[0-9a-fA-F]{6}", text(row.get("hex"), 7)):
                color["hex"] = text(row.get("hex"), 7).lower()
            if type(row.get("selector")) is int:
                color["selector"] = row["selector"]
            # 工場出荷色の 2 色目（ボディ 2）の見本の色（2026-12-09）
            if re.fullmatch(r"#[0-9a-fA-F]{6}", text(row.get("second_hex"), 7)):
                color["second_hex"] = text(row.get("second_hex"), 7).lower()
            colors.append(color)
    colors = colors[:40]
    finishes = []
    for row in value.get("finishes") or []:
        if isinstance(row, dict) and text(row.get("key"), 16) and type(row.get("id")) is int:
            finishes.append({"key": text(row.get("key"), 16), "id": row["id"],
                             "ja": text(row.get("ja")), "en": text(row.get("en"))})
    color, finish, car_id = text(value.get("color"), 16), text(value.get("finish"), 16), value.get("car_id")
    if (type(car_id) is not int or color not in {row["key"] for row in colors}
            or finish not in {row["key"] for row in finishes[:8]}):
        return {}
    result = {"car_id": car_id, "color": color, "finish": finish, "colors": colors, "finishes": finishes[:8]}
    # 2 色目・リム・ブレーキ（2026-12-09）。欄の名前・色の行・今の値が全部そろったときだけ渡す
    part_rows = [{"key": text(row.get("key"), 16), "ja": text(row.get("ja")), "en": text(row.get("en"))}
                 for row in value.get("part_rows") or [] if isinstance(row, dict) and text(row.get("key"), 16)][:4]
    part_colors = []
    for row in value.get("part_colors") or []:
        if isinstance(row, dict) and text(row.get("key"), 16):
            item = {"key": text(row.get("key"), 16)}
            if re.fullmatch(r"#[0-9a-fA-F]{6}", text(row.get("hex"), 7)):
                item["hex"] = text(row.get("hex"), 7).lower()
            part_colors.append(item)
    part_colors = part_colors[:8]
    parts = value.get("parts") if isinstance(value.get("parts"), dict) else {}
    keys = {row["key"] for row in part_colors}
    current = {row["key"]: text(parts.get(row["key"]), 16) for row in part_rows}
    if part_rows and all(item in keys for item in current.values()):
        result.update({"parts": current, "part_rows": part_rows, "part_colors": part_colors})
    # 純正のペイントの入・切（2026-12-13）。選べる車（工場出荷色が純正のペイントの材質を持つ）だけ渡す
    if value.get("stock_livery_available") is True:
        result["stock_livery_available"] = True
        result["stock_livery"] = "off" if value.get("stock_livery") == "off" else "on"
    return result


class LiveryInspectorServer:
    """埋込みLivery Inspector専用のトークン保護付きlocalhostサーバー。"""

    def __init__(self, static_root: Path | str):
        self.static_root = Path(static_root).resolve()
        self._package: Path | None = None
        self._local_mesh: Path | None = None
        # 準備で書いたばかりの車の GLB の中身（ファイルの識別と一緒）。ページが最初に求めたときに、ディスクから
        # 読み直さずに渡し、渡したら持たない（2026-11-23）
        self._local_mesh_bytes: tuple[tuple, bytes] | None = None
        self._local_body_kit_mesh: Path | None = None
        self._local_body_kit: dict = {}
        self._local_body_kit_variants: list[dict] = []
        self._local_body_kit_variant_meshes: dict[int, Path] = {}
        # 準備で変換を後回しにした部品（番号 → 保存先と原本のモデル）と、変換する関数（2026-11-21）
        self._local_body_kit_deferred: dict[int, tuple[Path, list[str]]] = {}
        self._local_body_kit_convert = None
        self._local_render: dict = {}
        self._manifest: dict = {}
        # 保存する画像（現在視点・6方向）の下の帯に書く、ペイントの情報（Organizer から届いた物。2026-11-21）
        self._capture_caption: dict = {}
        # ペイント無しで開いた車の今の色・仕上げと選べる物（2026-12-08。ページは /api/manifest の plain_paint で受け取る）
        self._plain_paint: dict = {}
        # 設定画面の一覧・検索から開いた件の、並びの何番目か（2026-12-26。ページは /api/manifest の open_order で受け取る）
        self._open_order: dict = {}
        self._viewer_preferences: dict = {}
        self._gpu_livery_runtime: dict = {}
        self._stock_body_only: dict = {}
        self._private_wheel_research: dict = {}
        self._private_wheel_png: Path | None = None
        # 部品の選択肢（バンパー等）。選択肢の重ね合わせのGLBは、初めて求められたときに作る。
        self._part_options: dict = {}
        self._part_option_lock = threading.Lock()
        # 飾りの画像のうち BC7 のまま渡すもの（名前 → ゲームの原本の参照）と、読む原本の場所（2026-11-20、案 ①）。
        self._body_trim_source: tuple[Path, Path] | None = None
        self._body_trim_bc7_refs: dict[str, str] = {}
        self._body_trim_bc7_locations: dict[str, dict] = {}
        self._body_trim_bc7_cache: dict[str, bytes] = {}
        # 元の 2 枚のまま渡すラベル（<入力の SHA-256>.label → 大きさ・上書きの色・各画像の参照と位置。2026-11-21）
        self._body_trim_labels: dict[str, dict] = {}
        # BC のまま渡すゲームの画像（GLB の texture の拡張 LO4FH6_swatch_texture）。ページへ渡す GLB の文書から、
        # 渡してよい原本（SHA-256 → 参照・位置）を集める（GLB の識別ごとに 1 回。2026-11-23）
        self._swatch_registry: tuple | None = None
        self._swatch_registry_lock = threading.Lock()
        # 部品の色の記録（body_trim_colors）にある、BC のまま渡す画像の原本（SHA-256 → {reference, location}）
        self._body_trim_swatches: dict[str, dict] = {}
        self._body_trim_bc7_lock = threading.Lock()
        # 段階に分けた表示（2026-11-22）。第 1 段（車体の形と塗装だけ）を見せている間に、残りをそろえた状態を預かり
        # （_progressive_staged。別に組み立てた、起動していないサーバー）、ページが次の段を求めたとき（api/progressive）に
        # 入れ替える。ページは第 1 段の読み込みを終えてから求めるので、読み込みの途中で中身が変わらない。
        self._progressive: dict = {"stage": "complete", "generation": 0}
        self._progressive_staged: LiveryInspectorServer | None = None
        self._progressive_staged_stage = "complete"
        self._progressive_condition = threading.Condition()
        self._progressive_adopted = threading.Event()
        # 中身を入れる前にページを開いたとき（2026-11-28）：中身が入る（release_content）まで、目録と車体の GLB の求めを
        # 待たせる。ページは準備と並んで起動し（viewer.js・Three.js の読み込み・WebGL の用意）、中身が入ったらすぐ受け取る。
        # 待ちが期限を過ぎたら待たせるのをやめ（content_hold_expired）、呼び出し側はページを読み直す。
        self._content_ready = threading.Event()
        self._content_ready.set()
        self._content_hold_deadline = 0.0
        self.content_hold_expired = False
        # 先に開いたページ（URL に部品の選択が無い）へ、目録で渡す部品の選択（part-selection と同じ形。2026-11-28）
        self._requested_part_selection: dict[str, int] = {}
        # 開く部品の記録の準備中の印（記録の名前 → 受け口だけが使う場所を含む印。2026-12-12）
        self._open_parts_pending: dict[str, dict] = {}
        self._token = secrets.token_urlsafe(18)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.request_diagnostic = None  # ローカルだけの呼び戻し。URL や資源の中身は扱わない

    @property
    def url(self) -> str:
        if self._server is None:
            return ""
        return f"http://127.0.0.1:{self._server.server_port}/{self._token}/"

    @property
    def package_path(self) -> Path | None:
        return self._package

    def hold_content(self, seconds: float) -> None:
        """中身が入るまで（release_content）、目録と車体の GLB の求めを最大 seconds 秒待たせる（start の前に呼ぶ）。"""
        self.content_hold_expired = False
        self._content_hold_deadline = time.monotonic() + max(0.0, float(seconds))
        self._content_ready.clear()

    def release_content(self, part_selection: dict | None = None) -> None:
        """待たせている求めに、今の中身で答える。part_selection（部品の選択）は目録の requested_part_selection で渡す
        （ページは URL に部品の選択が無いときに使う）。"""
        self._requested_part_selection = {
            str(key): int(value) for key, value in (part_selection or {}).items()
            if str(key).strip() and isinstance(value, int) and not isinstance(value, bool)}
        self._content_ready.set()

    def _wait_content(self) -> None:
        if self._content_ready.is_set():
            return
        while not self._content_ready.is_set() and self._server is not None:
            remaining = self._content_hold_deadline - time.monotonic()
            if remaining <= 0:
                self.content_hold_expired = True
                self._content_ready.set()
                return
            self._content_ready.wait(min(remaining, 0.5))

    def set_capture_caption(self, caption: dict | None) -> None:
        """保存する画像（現在視点・6方向）の下の帯に書く、ペイントの情報を受け取る（2026-11-21）。

        タイトル・作成者・アップロード日・車名の文字だけを持つ（無い項目は空、長すぎる物は切る）。
        画面の表示や描画には使わず、ページは /api/manifest の capture_caption で受け取る。
        """
        source = caption if isinstance(caption, dict) else {}
        self._capture_caption = {
            key: source[key].strip()[:200] if isinstance(source.get(key), str) else ""
            for key in ("title", "creator_name", "upload_date", "vehicle_name")
        }
        self._plain_paint = _plain_paint_for_page(source.get("plain_paint"))
        order = source.get("open_order") if isinstance(source.get("open_order"), dict) else {}
        position, total = order.get("position"), order.get("total")
        self._open_order = ({"position": position, "total": total}
                            if type(position) is int and type(total) is int and 1 <= position <= total else {})

    def set_viewer_preferences(self, preferences: dict | None) -> None:
        """Viewer の画面の好み（自動回転の速さの倍率、ライトの入・切）を受け取る（2026-11-22・23）。

        ページは /api/manifest の viewer_preferences で受け取る。倍率は 1〜3 の数、ライトは真偽、照明は standard・xbox・
        studio・garage、自動回転の入・切とデモ用保護は真偽（モザイクの強さは 12・24・40）だけを渡し、ほかは渡さない。
        """
        source = preferences if isinstance(preferences, dict) else {}
        speed = source.get("auto_rotate_speed")
        valid = isinstance(speed, (int, float)) and not isinstance(speed, bool) and 1.0 <= float(speed) <= 3.0
        self._viewer_preferences = {"auto_rotate_speed": float(speed)} if valid else {}
        if isinstance(source.get("lights"), bool):
            self._viewer_preferences["lights"] = source["lights"]
        # 研究・診断用の欄の表示の入・切（2026-11-28）。真偽だけを渡す
        if isinstance(source.get("show_research_menu"), bool):
            self._viewer_preferences["show_research_menu"] = source["show_research_menu"]
        # 照明の組（照明：ゲーム風／Xbox風／スタジオ風／ガレージ（2026-12-13）／スタジオ（ゲーム）（2026-12-23）。2026-11-28）は決まった名前だけを渡す
        if source.get("lighting") in ("standard", "xbox", "studio", "garage", "showroom"):
            self._viewer_preferences["lighting"] = source["lighting"]
        # 自動回転の入・切とデモ用保護（2026-11-28）。真偽と、モザイクの強さは決まった数だけを渡す
        # 照明の欄の「HDR の見え方に寄せる」（2026-11-29）・「ガレージの壁を表示」（2026-12-07）・
        # 「車体への映り込み」（2026-12-24）も真偽だけを渡す
        for key in ("auto_rotate", "demo_hide_title", "demo_hide_source", "demo_mosaic", "hdr_look", "garage_walls",
                    "car_reflection"):
            if isinstance(source.get(key), bool):
                self._viewer_preferences[key] = source[key]
        if source.get("language") in ("ja", "en"):
            self._viewer_preferences["language"] = source["language"]
        # 照明の欄の「照明の色」（2026-12-09）は決まった名前だけを渡す
        if source.get("light_color") in ("standard", "morning", "day", "afternoon", "dusk", "twilight", "night"):
            self._viewer_preferences["light_color"] = source["light_color"]
        # 照明の欄の「床に車を映す」（2026-12-24 に 3 つから選ぶ形にした）は決まった名前だけを渡す
        if source.get("studio_floor_mirror") in ("off", "still", "always"):
            self._viewer_preferences["studio_floor_mirror"] = source["studio_floor_mirror"]
        # スライドショーの間隔（秒。2026-12-31）は決まった数だけを渡す
        if type(source.get("slideshow_seconds")) is int and source["slideshow_seconds"] in (5, 10, 20, 30):
            self._viewer_preferences["slideshow_seconds"] = source["slideshow_seconds"]
        strength = source.get("demo_mosaic_strength")
        if type(strength) is int and strength in (12, 24, 40):
            self._viewer_preferences["demo_mosaic_strength"] = strength

    # 次の段へ入れ替えるときに、預かった状態から写す項目（ページへ渡す中身のすべて。受付・鍵・糸は写さない）。
    PROGRESSIVE_STATE_FIELDS = (
        "_package", "_manifest", "_local_mesh", "_local_mesh_bytes", "_local_body_kit_mesh", "_local_body_kit",
        "_local_body_kit_variants", "_local_body_kit_variant_meshes", "_local_body_kit_deferred",
        "_local_body_kit_convert", "_local_render", "_capture_caption", "_plain_paint", "_open_order",
        "_viewer_preferences",
        "_gpu_livery_runtime", "_stock_body_only", "_private_wheel_research", "_private_wheel_png",
        "_part_options", "_body_trim_source", "_body_trim_bc7_refs", "_body_trim_bc7_locations",
        "_body_trim_bc7_cache", "_body_trim_labels", "_body_trim_swatches", "_swatch_registry",
        "_open_parts_pending",
    )

    # 段の名前：paint（ペイントの合成に要る物だけ。車体の形はまだ）、first（車体の形と塗装。ホイール・タイヤ・部品の色は
    # まだ）、parts（部品の色まで。ホイール・タイヤはまだ）、complete（全部）。
    PROGRESSIVE_STAGES = ("paint", "first", "parts", "complete")

    @property
    def progressive_stage(self) -> str:
        """ページへ渡している段（paint・first・parts・complete）。"""
        return str(self._progressive.get("stage") or "complete")

    def set_progressive_first_stage(self, stage: str = "first") -> None:
        """今の中身を途中の段として渡す（ページは次の段を api/progressive で待つ）。"""
        if stage not in ("paint", "first"):
            raise ValueError(f"unknown progressive stage: {stage}")
        with self._progressive_condition:
            generation = int(self._progressive.get("generation") or 0) + 1
            self._progressive = {"stage": stage, "generation": generation}
            self._progressive_staged = None
            self._progressive_adopted.clear()
            self._progressive_condition.notify_all()

    def stage_progressive_state(self, staged: "LiveryInspectorServer", stage: str = "complete") -> None:
        """次の段の中身（別に組み立てた、起動していないサーバー）を預ける。ページが求めたときに入れ替える。

        ページが求める前に、さらに後の段を預けたときは、後の段だけを渡す（間の段は飛ばす）。
        """
        if stage not in self.PROGRESSIVE_STAGES:
            raise ValueError(f"unknown progressive stage: {stage}")
        with self._progressive_condition:
            self._progressive_staged = staged
            self._progressive_staged_stage = stage
            self._progressive_condition.notify_all()

    def adopt_progressive_state(self) -> bool:
        """預かった状態があれば、ページを待たずに入れ替える（ページが求めないまま時間が過ぎたときなど）。"""
        with self._progressive_condition:
            return self._adopt_progressive_locked()

    def wait_progressive_adopted(self, timeout: float) -> bool:
        """全部そろった段（complete）へ入れ替わるまで待つ（入れ替わったら True）。"""
        return self._progressive_adopted.wait(max(0.0, float(timeout)))

    def share_gpu_livery_runtime(self, other: "LiveryInspectorServer") -> None:
        """ペイントの GPU の入力を、別のサーバーと同じ物にする（同じペイントの次の段で作り直さない）。"""
        self._gpu_livery_runtime = other._gpu_livery_runtime

    def _adopt_progressive_locked(self) -> bool:
        staged = self._progressive_staged
        if staged is None:
            return False
        for name in self.PROGRESSIVE_STATE_FIELDS:
            setattr(self, name, getattr(staged, name))
        stage = self._progressive_staged_stage
        self._progressive_staged = None
        self._progressive = {"stage": stage, "generation": int(self._progressive.get("generation") or 0) + 1}
        if stage == "complete":
            self._progressive_adopted.set()
        self._progressive_condition.notify_all()
        return True

    def _local_mesh_id(self) -> str:
        path = self._local_mesh
        if path is None:
            return ""
        try:
            stat = path.stat()
        except OSError:
            return ""
        return f"{stat.st_size}:{stat.st_mtime_ns}"

    def _progressive_request(self, request: BaseHTTPRequestHandler) -> None:
        """api/progressive?after=<段の番号>：その番号より新しい段になるまで待って、今の段を返す。

        第 1 段を描き終えたページが求める。残りがそろっていれば（預かっていれば）ここで入れ替えて返す。そろうまで
        最大 PROGRESSIVE_WAIT_SECONDS 秒待ち、来なければ今の段のまま返す（ページはもう一度求める）。
        """
        try:
            after = int((parse_qs(urlsplit(request.path).query).get("after") or ["0"])[0])
        except (TypeError, ValueError):
            after = 0
        deadline = time.monotonic() + PROGRESSIVE_WAIT_SECONDS
        with self._progressive_condition:
            while True:
                if int(self._progressive.get("generation") or 0) > after:
                    break
                if self._progressive_staged is not None:
                    self._adopt_progressive_locked()
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0 or self._server is None:
                    break
                self._progressive_condition.wait(min(remaining, 0.5))
            payload = dict(self._progressive)
        self._send(request, json.dumps(payload).encode("utf-8"), "application/json")

    def _open_parts_request(self, request: BaseHTTPRequestHandler) -> None:
        """api/open-parts?record=<名前>：後から作る開く部品の記録を、できるまで最大 OPEN_PARTS_WAIT_SECONDS 秒待って返す。

        返す形：{"record": 名前, "ready": 真偽, "open_parts": 記録（ready のときだけ）, "unknown": 真偽}。
        まだなら ready が偽で、ページはもう一度求める。知らない名前（このサーバーで印を受け取っていない）は unknown。
        """
        from .open_parts import resolve_pending, wait_pending
        name = str((parse_qs(urlsplit(request.path).query).get("record") or [""])[0])
        job = wait_pending(name, OPEN_PARTS_WAIT_SECONDS) if name else None
        if job is None and name in self._open_parts_pending:
            # 作り終えた記録を持つ数を超えて捨てた後などは、印から求め直す（置き場にあれば読むだけ）
            resolved = resolve_pending(self._open_parts_pending[name])
            job = ({"record": resolved, "seconds": None} if not isinstance(resolved, dict) or not resolved.get("pending")
                   else wait_pending(name, OPEN_PARTS_WAIT_SECONDS))
        payload: dict = {"record": name, "ready": False, "unknown": job is None}
        if job is not None and job.get("record") is not None:
            payload.update(ready=True, open_parts=job["record"], seconds=job.get("seconds"))
            if self.request_diagnostic:
                self.request_diagnostic(f"open_parts_deferred_sent seconds={job.get('seconds')}")
        self._send(request, json.dumps(payload).encode("utf-8"), "application/json")

    def set_package(self, package: Path | str) -> dict:
        path = Path(package).resolve()
        manifest = validate_livery_inspection_artifact(path)
        with self._progressive_condition:
            # 新しいペイントの中身は全部そろった物として渡す（段の番号は戻さない）。
            self._progressive = {"stage": "complete",
                                 "generation": int(self._progressive.get("generation") or 0)}
            self._progressive_staged = None
        self._package = path
        self._manifest = manifest
        self._local_mesh = None
        self._local_mesh_bytes = None
        self._local_body_kit_mesh = None
        self._local_body_kit = {}
        self._local_body_kit_variants = []
        self._local_body_kit_variant_meshes = {}
        self._local_body_kit_deferred = {}
        self._local_body_kit_convert = None
        self._local_render = {}
        self._gpu_livery_runtime = {}
        self._stock_body_only = {}
        self._private_wheel_research = {}
        self._private_wheel_png = None
        # 同じサーバーで別の車へ入れ替えるとき（2026-11-23）、前の車の部品の選択肢を次の車の目録に残さない
        # （途中の段では部品の選択肢を登録しないので、ここで空にしないと前の車の一覧がページに出る）
        self._part_options = {}
        return manifest

    def set_verified_stock_body(self, mesh: Path | str, *, car_id: int, model_code: str,
                                expected_sha256: str) -> None:
        """ペイント無し原本GLBの隔離セッション。既存Liveryパスは変更しない。"""
        if type(car_id) is not int or car_id <= 0:
            raise FullLiveryPackageError("Stock車体のCar IDが不正です")
        if not isinstance(model_code, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,110}", model_code):
            raise FullLiveryPackageError("Stock車体モデル名が不正です")
        if not isinstance(expected_sha256, str) or re.fullmatch(r"[a-f0-9]{64}", expected_sha256) is None:
            raise FullLiveryPackageError("Stock GLBのSHA256が不正です")
        if self._package is not None or self._gpu_livery_runtime:
            raise FullLiveryPackageError("PaintセッションへStock車体を後付けできません")
        supplied_path = Path(mesh)
        if supplied_path.is_symlink() or (hasattr(supplied_path, "is_junction") and supplied_path.is_junction()):
            raise FullLiveryPackageError("原本Stock GLBのリンク/ジャンクションは使用できません")
        path = supplied_path.resolve()
        if not path.is_file() or path.suffix.casefold() != ".glb":
            raise FullLiveryPackageError("原本Stock GLBがありません")
        from .portable_mesh_converter import validate_local_chassis_glb
        validate_local_chassis_glb(
            path, require_product_accepted=True,
            required_firstparty_scope="ORIGINAL_STOCK_STATIC__VIEWER_FUNCTIONAL_CANDIDATE",
        )
        from .cache_gzip import read as read_cached  # SHA は中身の値（gzip で置いた物は展開する。2026-11-29）
        digest = hashlib.sha256(read_cached(path)).hexdigest()
        if digest != expected_sha256:
            raise FullLiveryPackageError("Stock GLBのSHAが準備記録と異なります")
        self.set_local_mesh(path)
        self._stock_body_only = {
            "enabled": True,
            "format": "lo4fh6_source_stock_body_webgl2_session_v1",
            "car_id": car_id, "model_code": model_code,
            "glb_sha256": digest,
            "livery_present": False,
            "xbox_approved": False,
        }
        self._manifest = {
            "vehicle": {"model_code": model_code},
            "livery": {"target_car_id": car_id, "logical_placement_count": 0,
                       "title": "原本Stock車体（Liveryなし）"},
        }

    @staticmethod
    def _file_identity(path: Path) -> tuple | None:
        try:
            stat = path.stat()
        except OSError:
            return None
        return (stat.st_size, stat.st_mtime_ns, getattr(stat, "st_ino", 0))

    def set_local_mesh(self, mesh: Path | str | None, *, data: bytes | None = None) -> None:
        """ページへ渡す車の GLB。data（準備で書いたばかりの中身）を渡すと、ページが最初に求めたときに、ファイルの
        識別（大きさ・更新日時）が今と同じならディスクから読み直さずに渡す（2026-11-23）。

        車体の形の GLB と差分だけで持つ GLB（<名前>.deltaglb、delta_glb_file。2026-11-28）も受け取る。ページが求めたら、
        車体の形の GLB と差分からメモリーで組み立てて渡す（ディスクには書かない）。"""
        from . import delta_glb_file
        self._local_mesh_bytes = None
        if mesh is None:
            self._local_mesh = None
            return
        path = Path(mesh).resolve()
        delta = delta_glb_file.is_delta_glb(path)
        if not path.is_file() or not (delta or path.suffix.casefold() == ".glb"):
            raise FullLiveryPackageError("The local inspection mesh is not a readable GLB file.")
        # 元r485正常経路と完成NORMALは保全。研究中のhidden-only GLBだけ
        # GPU-onlyアトラス準備の前に拒否し、WIPを完成資産と誤認しない。
        from .source_mesh_stage_guard import refuse_hidden_only_source
        try:
            refuse_hidden_only_source(path)
        except ValueError as exc:
            raise FullLiveryPackageError(str(exc)) from exc
        self._local_mesh = path
        identity = self._file_identity(path)
        try:
            length = delta_glb_file.target_length(path) if delta else (identity[0] if identity else None)
            if not delta and identity is not None and type(data) is bytes and length != len(data):
                from . import cache_gzip  # gzip で置いた GLB は中身の長さで比べる（2026-11-29）
                length = cache_gzip.content_length(path)
        except OSError as exc:
            raise FullLiveryPackageError("The local inspection mesh is not a readable GLB file.") from exc
        if type(data) is bytes and identity is not None and length == len(data):
            self._local_mesh_bytes = (identity, data)

    def _local_mesh_payload(self) -> bytes:
        """ページへ渡す車の GLB の中身（覚えた中身が今のファイルと同じなら、それを 1 回だけ使う）。

        差分だけで持つ GLB は、車体の形の GLB と差分からメモリーで組み立てる（組み立てた中身は渡したら手放す）。
        gzip で置いた GLB（cache_gzip。2026-11-29）は、置いたままのバイト列（圧縮したまま）を返す。渡す所
        （_send_glb）が、ブラウザーが受けるなら Content-Encoding: gzip で、受けなければ展開して渡す。"""
        from . import delta_glb_file
        held = self._local_mesh_bytes
        path = self._local_mesh
        delta = path is not None and delta_glb_file.is_delta_glb(path)
        if held is not None and path is not None:
            self._local_mesh_bytes = None
            if self._file_identity(path) == held[0]:
                if delta:
                    delta_glb_file.forget(path)
                return held[1]
        if delta:
            try:
                return delta_glb_file.take(path)
            except OSError as exc:
                raise FullLiveryPackageError("車体の形の GLB が無い・変わったため、車の GLB を組み立てられません。"
                                             "開き直してください") from exc
        return self._glb_file_payload(path)

    @staticmethod
    def _glb_file_payload(path: Path) -> bytes:
        """ページへ渡す GLB のファイルの中身。区画を詰めて置いた GLB（glb_view_pack。2026-12-05）は、詰める前の中身を
        渡す（ページは詰めた区画を戻さない。車体の GLB は SHA-256 も照合する）。同じプロセスで作った・読んだ中身が
        あれば、ファイルから戻し直さない（cache_gzip の覚え）。ほかは置いたままのバイト列（gzip なら _send_glb が
        圧縮したまま渡す）。"""
        from . import cache_gzip
        try:
            if cache_gzip.is_packed_file(path):
                return cache_gzip.read(path)
        except (OSError, zlib.error) as exc:
            raise FullLiveryPackageError("GLB を読めません。開き直してください") from exc
        return path.read_bytes()

    def _local_mesh_read(self) -> bytes:
        """ページへ渡す車の GLB の中身を読む（渡す前の確かめ用。預かった中身は手放さない。gzip で置いた物は展開する）。"""
        from . import bytes_memo, cache_gzip, delta_glb_file
        held = self._local_mesh_bytes
        path = self._local_mesh
        if held is not None and self._file_identity(path) == held[0]:
            return held[1]
        return bytes_memo.read_file(path) if delta_glb_file.is_delta_glb(path) else cache_gzip.read(path)

    def set_private_source_wheel_research(
        self, rgba_png: Path | str, source_proof: Path | str, material_proof: Path | str,
    ) -> None:
        """既存のrM025描画入口へ、署名がそろう元WheelだけをPRIVATEで供給する。

        通常モードは呼ばない。原本タイヤやゲーム素材を再生成しない。
        署名不一致では現行セッションに不完全な入力を残さない。
        """
        self._private_wheel_research = {}
        self._private_wheel_png = None
        if self._local_mesh is None:
            raise FullLiveryPackageError("Wheel研究用の実GLBが登録されていません")
        path = Path(rgba_png).resolve()
        a = Path(source_proof).resolve()
        b = Path(material_proof).resolve()
        for target in (path, a, b):
            if not target.is_file() or target.is_symlink():
                raise FullLiveryPackageError("Wheel研究用の署名ファイルが見つかりません")
        if path.suffix.casefold() != ".png":
            raise FullLiveryPackageError("Wheel研究用RGBAはPNGが必要です")
        source = json.loads(a.read_text(encoding="utf-8"))
        material = json.loads(b.read_text(encoding="utf-8"))
        if (
            source.get("schema") != "lo4fh6.first_party.source_bound_wheel_symbol.v1"
            or source.get("standard_enabled") is not False
            or material.get("schema") != "lo4fh6.source_bound_wheel_material_crosswalk.v1"
            or material.get("standard_enabled") is not False
            or material.get("visible_material_slot_verified") is not True
            or material.get("shader_family") != "car_standard"
            or not material.get("shader_sha256")
            or not source.get("modelbin_sha256")
            or material.get("modelbin_sha256") != source.get("modelbin_sha256")
            or str(material.get("source_entry") or "").casefold() != str(source.get("source_entry") or "").casefold()
            or not isinstance(material.get("wheel_material_id"), int)
            or material.get("wheel_material_id") < 0
            or not material.get("wheel_material_name")
        ):
            raise FullLiveryPackageError("Wheel原本・ModelBin/Shaderの一意証明が不足しています")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != source.get("rgba_sha256"):
            raise FullLiveryPackageError("Wheel原本RGBAのSHA-256が一致しません")
        if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
            raise FullLiveryPackageError("Wheel原本RGBA PNGヘッダーが不正です")
        width, height = struct.unpack_from(">II", raw, 16)
        if (
            width != source.get("rgba_width")
            or height != source.get("rgba_height")
            or raw[25] != 6
        ):
            raise FullLiveryPackageError("Wheel原本RGBAのサイズ・色形式が署名と違います")
        from .source_bound_material import glb_source_primitives
        matched = glb_source_primitives(
            self._local_mesh_read(),
            str(source["source_entry"]),
            int(material["wheel_material_id"]),
        )
        expected = material.get("glb_source_primitives")
        if (
            not isinstance(expected, list)
            or len(matched) != len(expected)
            or sorted(map(lambda p: json.dumps(p, sort_keys=True), matched))
               != sorted(map(lambda p: json.dumps(p, sort_keys=True), expected))
            or len({p.get("wheel") for p in matched if p.get("wheel")}) < 2
        ):
            raise FullLiveryPackageError("Wheel元GLBの材質ID・primitive/UV・左右出典が一致しません")
        self._private_wheel_research = {
            "wheel_symbol_source": {**source, "verified": True, "standard_enabled": False},
            "wheel_material_crosswalk": material,
        }
        self._private_wheel_png = path

    def set_private_source_facing_research(
        self, proof_file: Path | str, original_contract_file: Path | str,
    ) -> None:
        """元GLB/Mask/左右法線証拠の完全一致時だけPRIVATE契約を切り替える。"""
        if self._local_mesh is None or not self._local_render.get("metadata"):
            raise FullLiveryPackageError("PRIVATE Facing研究には原本GLBと11面契約が必要です")
        from .source_facing_runtime import validated_facing_metadata
        verified = validated_facing_metadata(
            self._local_render["metadata"], original_contract_file, proof_file,
            self._local_mesh, self._local_render.get("masks") or [],
        )
        self._local_render["metadata"] = verified

    def set_local_body_kit_overlay(self, mesh: Path | str | None, descriptor: dict | None = None) -> None:
        self._local_body_kit_mesh = None
        self._local_body_kit = dict(descriptor or {})
        if mesh is None:
            return
        path = Path(mesh).resolve()
        if not path.is_file() or path.suffix.casefold() != ".glb":
            raise FullLiveryPackageError("The local body-kit overlay mesh is not a readable GLB file.")
        self._local_body_kit_mesh = path

    def set_local_part_options(self, *, asset, archive_sha256: str, vehicle_cache_root: Path | str,
                               content_root: Path | str, catalog: list[dict], selected: dict | None = None,
                               catalogs_by_body_kit: dict[int, list[dict]] | None = None) -> None:
        """部品の選択肢の一覧と、重ね合わせのGLBを作るための情報を登録する（作るのは初めて求められたとき）。

        catalogs_by_body_kit はボディキット（body_kit_part_id）ごとの一覧（2026-11-30）。ページは選んだボディキットの
        一覧を使う。重ね合わせを作ってよい選択肢は、どれかの一覧にある物。
        """
        by_body_kit = {int(part_id): list(entries or []) for part_id, entries in (catalogs_by_body_kit or {}).items()}
        self._part_options = {
            "asset": asset,
            "archive_sha256": str(archive_sha256),
            "vehicle_cache_root": Path(vehicle_cache_root).resolve(),
            "content_root": Path(content_root),
            "catalog": list(catalog or []),
            "catalogs_by_body_kit": by_body_kit,
            "allowed_catalog": list(catalog or []) + [entry for entries in by_body_kit.values() for entry in entries],
            "selected": {str(k): int(v) for k, v in (selected or {}).items()},
        }

    def _part_option_request(self, request: BaseHTTPRequestHandler, relative: str, prefix: str):
        """「<prefix><種類>/<番号>」を解いて、重ね合わせのGLBを用意する（無ければ作る）。"""
        from .part_option_overlay import PartOptionOverlayError, prepared_part_option_overlay
        options = self._part_options
        parts = relative[len(prefix):].split("/")
        if not options or len(parts) != 2 or not parts[1].isdigit():
            self._error(request, HTTPStatus.NOT_FOUND, "Unknown part option.")
            return None
        family, option_id = parts[0], int(parts[1])
        try:
            with self._part_option_lock:
                mesh = prepared_part_option_overlay(
                    options["asset"], options["vehicle_cache_root"], archive_sha256=options["archive_sha256"],
                    family=family, option_id=option_id,
                    catalog=options.get("allowed_catalog") or options["catalog"])
        except PartOptionOverlayError as exc:
            self._error(request, HTTPStatus.NOT_FOUND, str(exc))
            return None
        except Exception as exc:  # noqa: BLE001  変換の失敗はViewerへ理由を返す（他の表示は止めない）。
            self._error(request, HTTPStatus.INTERNAL_SERVER_ERROR, f"Part option conversion failed: {exc}")
            return None
        return family, option_id, mesh

    def set_local_body_kit_variants(self, variants: list[dict] | None,
                                    convert: Callable[[Path, list[str]], None] | None = None) -> None:
        """Viewerの再読込切替に使用するManifest由来のBodyKit候補を登録する。

        準備で変換を後回しにした部品（overlay_deferred）は、convert（保存先, 部品の原本のモデル）を渡されたときだけ
        受け取り口を出し、Viewer で初めて求められたときに変換する（2026-11-21）。convert が無ければ今までどおり出さない。
        """

        self._local_body_kit_variants = []
        self._local_body_kit_variant_meshes = {}
        self._local_body_kit_deferred = {}
        self._local_body_kit_convert = convert
        for raw in variants or []:
            if not isinstance(raw, dict):
                continue
            try:
                part_id = int(raw.get("body_kit_part_id"))
            except (TypeError, ValueError):
                continue
            descriptor = {
                key: value
                for key, value in raw.items()
                if key not in {"overlay_mesh", "overlay_validation", "overlay_cache_hit", "overlay_mesh_planned"}
            }
            mesh_value = str(raw.get("overlay_mesh") or "").strip()
            mesh = Path(mesh_value).resolve() if mesh_value else None
            if mesh is not None:
                if not mesh.is_file() or mesh.suffix.casefold() != ".glb":
                    raise FullLiveryPackageError("A local body-kit catalog mesh is not a readable GLB file.")
                self._local_body_kit_variant_meshes[part_id] = mesh
            planned_value = str(raw.get("overlay_mesh_planned") or "").strip()
            added = [str(entry) for entry in (raw.get("added_entries") or [])]
            if (mesh is None and raw.get("overlay_deferred") is True and planned_value and added
                    and convert is not None and Path(planned_value).suffix.casefold() == ".glb"):
                self._local_body_kit_deferred[part_id] = (Path(planned_value).resolve(), added)
            available = part_id in self._local_body_kit_variant_meshes or part_id in self._local_body_kit_deferred
            descriptor["mesh_available"] = available
            descriptor["endpoint"] = f"api/local-body-kit-mesh/{part_id}" if available else None
            self._local_body_kit_variants.append(descriptor)

    def _local_body_kit_variant_mesh(self, part_id: int) -> Path | None:
        """部品の重ね合わせの GLB。後回しにした部品は、ここで初めて変換する（同時に 1 つずつ）。"""
        mesh = self._local_body_kit_variant_meshes.get(part_id)
        if mesh is not None:
            return mesh
        deferred = self._local_body_kit_deferred.get(part_id)
        convert = self._local_body_kit_convert
        if deferred is None or convert is None:
            return None
        with self._part_option_lock:
            mesh = self._local_body_kit_variant_meshes.get(part_id)
            if mesh is None:
                planned, added = deferred
                convert(planned, added)
                if not planned.is_file():
                    raise FullLiveryPackageError("The deferred body-kit mesh was not created.")
                self._local_body_kit_variant_meshes[part_id] = planned
                self._local_body_kit_deferred.pop(part_id, None)
                mesh = planned
        return mesh

    def set_body_trim_source(self, content_root: Path | str | None, vehicle_archive: Path | str | None) -> None:
        """飾りの画像を BC7 のまま渡すときに読む、ゲームのフォルダーと車の ZIP。"""
        if content_root and vehicle_archive:
            source = (Path(content_root).resolve(), Path(vehicle_archive).resolve())
        else:
            source = None
        with self._body_trim_bc7_lock:
            if source != self._body_trim_source:
                self._body_trim_bc7_cache.clear()
            self._body_trim_source = source

    def _remember_body_trim_bc7(self, groups: object) -> None:
        """色の解析の記録から、原本から直接渡す飾りの画像（.bc7）とラベル（.label）の参照・位置を覚える。"""
        if not isinstance(groups, dict):
            return
        from .swatch_passthrough import desc_sources, record_swatches
        swatches = desc_sources(record_swatches(groups))
        with self._body_trim_bc7_lock:
            self._body_trim_swatches.update(swatches)
            for record in groups.values():
                texture = record.get("texture") if isinstance(record, dict) else None
                name = str((texture or {}).get("file") or "") if isinstance(texture, dict) else ""
                ref = record.get("base_color_texture") if isinstance(record, dict) else None
                if re.fullmatch(r"[0-9a-f]{64}\.bc7", name) and isinstance(ref, str) and ref:
                    self._body_trim_bc7_refs[name] = ref
                    location = texture.get("source_location")
                    if isinstance(location, dict):
                        self._body_trim_bc7_locations[name] = dict(location)
                label = texture.get("label") if isinstance(texture, dict) else None
                if re.fullmatch(r"[0-9a-f]{64}\.label", name) and isinstance(label, dict):
                    parts = label.get("parts")
                    if (isinstance(parts, dict) and parts and set(parts) <= {"base", "alpha"}
                            and all(isinstance(entry, dict) and isinstance(entry.get("ref"), str)
                                    and re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256") or ""))
                                    for entry in parts.values())):
                        self._body_trim_labels[name] = json.loads(json.dumps(label))

    def _read_body_trim_located(self, location: dict, source: tuple[Path, Path]) -> bytes | None:
        """記録した位置から原本を直接読む（ZIP の目次を読まない）。場所はゲームのフォルダーか車の ZIP の中だけ。"""
        import zlib
        content_root, vehicle_archive = source
        try:
            if "file" in location:
                path = _resolved_path(str(location["file"]))
            else:
                path = _resolved_path(str(location["archive"]))
            if path != vehicle_archive and not path.is_relative_to(content_root):
                return None
            if "file" in location:
                return path.read_bytes()
            offset, method = int(location["offset"]), int(location["method"])
            compressed, size = int(location["compressed"]), int(location["size"])
            if offset < 0 or compressed < 0 or size < 0 or size > 64 * 1024 * 1024 or compressed > 64 * 1024 * 1024:
                return None
            with path.open("rb") as handle:
                handle.seek(offset)
                header = handle.read(30)
                if len(header) != 30 or header[:4] != b"PK\x03\x04":
                    return None
                name_length, extra_length = struct.unpack_from("<HH", header, 26)
                handle.seek(offset + 30 + name_length + extra_length)
                data = handle.read(compressed)
            if len(data) != compressed:
                return None
            if method == 0:
                raw = data
            elif method == 8:
                raw = zlib.decompress(data, -15)
            else:
                return None
            return raw if len(raw) == size else None
        except (OSError, ValueError, TypeError, KeyError, zlib.error):
            return None

    def _body_trim_bc7(self, name: str, *, png: bool) -> tuple[bytes, str] | None:
        """BC7 のまま渡す飾りの画像。形：LO4BC7 の印・版・幅・高さ（各 4 バイト）と全段の画素。png なら PNG に戻す。

        原本を読んで SHA-256 が名前と同じときだけ渡す。同じプロセスでは覚える（最近の 256 個）。
        """
        from .body_trim_default_color import TEXTURE_MAX_SIZE, bc7_passthrough_surface
        with self._body_trim_bc7_lock:
            ref = self._body_trim_bc7_refs.get(name)
            location = self._body_trim_bc7_locations.get(name)
        if ref is None:
            return None
        data = self._load_body_trim_original(name[:64], ref, location)
        if data is None:
            return None
        surface = bc7_passthrough_surface(data)
        if surface is None:
            return None
        width, height, pixels = surface
        if png:
            import io
            from .fh6_swatch import decode_swatch_image
            image, _meta = decode_swatch_image(data)
            if image is None:
                return None
            image = image.convert("RGB")
            if max(image.size) > TEXTURE_MAX_SIZE:
                # 以前の PNG の書き出しと同じく縮める（2026-11-21 から大きな BC7 もそのまま渡す）
                from PIL import Image
                scale = TEXTURE_MAX_SIZE / max(image.size)
                image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                                     Image.LANCZOS)
            output = io.BytesIO()
            image.save(output, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
            return output.getvalue(), "image/png"
        return b"LO4BC7\0\1" + struct.pack("<II", width, height) + pixels, "application/octet-stream"

    def _swatch_sources(self) -> dict:
        """ページへ渡す GLB の texture の拡張にある原本（SHA-256 → {reference, location}）。GLB の文書だけを読む。"""
        path = self._local_mesh
        if path is None:
            return {}
        identity = (str(path), self._file_identity(path))
        held = self._swatch_registry
        if held is not None and held[0] == identity:
            return held[1]
        # 束の要求は並んで来る。同じ GLB の文書を何本もの糸で読まない（2026-12-04）
        with self._swatch_registry_lock:
            held = self._swatch_registry
            if held is not None and held[0] == identity:
                return held[1]
            found = self._read_swatch_sources(path, identity)
            self._swatch_registry = (identity, found)
            return found

    def _read_swatch_sources(self, path: Path, identity: tuple) -> dict:
        from . import delta_glb_file
        from .native_glb import project_json
        from .swatch_passthrough import EXTENSION, part_ao_sources, texture_sources
        found: dict = {}
        try:
            held = self._local_mesh_bytes
            if held is not None and held[0] == identity[1]:
                # 準備で書いたばかりの中身（ページがまだ求めていない）があれば、ディスクから読まない
                header = held[1][:20]
                body = held[1]
            elif delta_glb_file.is_delta_glb(path):
                # 差分だけで持つ GLB は、車体の形の GLB を読まずに差分から JSON の区画だけを取り出す（2026-11-28）
                chunk = delta_glb_file.json_chunk(path)
                header = struct.pack("<4sII", b"glTF", 2, 0) + struct.pack("<I4s", len(chunk), b"JSON")
                body = header + chunk
            else:
                from .cache_gzip import open_content  # gzip で置いた車体の GLB は展開しながら読む（2026-11-29）
                with open_content(path) as handle:
                    header = handle.read(20)
                    length = struct.unpack_from("<I", header, 12)[0] if len(header) == 20 else 0
                    body = header + handle.read(length) if 0 < length <= 256 * 1024 * 1024 else b""
            if len(header) == 20 and header[:4] == b"glTF" and header[16:20] == b"JSON":
                length = struct.unpack_from("<I", header, 12)[0]
                # 拡張の名前も部品の陰の記録（2026-11-29）も文書に無ければ解かない（車体だけの GLB など。2026-11-23）
                if (0 < length <= 256 * 1024 * 1024 and len(body) >= 20 + length
                        and (body.find(EXTENSION.encode("ascii"), 20, 20 + length) >= 0
                             or body.find(b"lo4fh6_part_ao", 20, 20 + length) >= 0)):
                    text = body[20:20 + length]
                    # 使う所だけを自前の部品で取り出す（使えないときは全部を読む。結果は同じ）
                    doc = project_json(text, {"textures": [{"extensions": {EXTENSION: True}}],
                                              "scenes": [{"extras": {"lo4fh6_part_ao": True}}]})
                    if doc is None:
                        doc = json.loads(text)
                    found = texture_sources(doc)
                    # 部品の陰の画像（場面の extras の lo4fh6_part_ao）も、同じく原本のまま渡してよい物にする
                    for scene in doc.get("scenes") or []:
                        if isinstance(scene, dict):
                            found.update(part_ao_sources(scene.get("extras")))
        except (OSError, ValueError, TypeError, struct.error):
            found = {}
        return found

    def _load_swatch_original(self, sha256: str, sources: dict | None = None) -> bytes | None:
        """BC のまま渡すゲームの画像の原本（GLB の拡張にある物だけ。SHA-256 が同じときだけ）。記録した位置から直接読み、
        合わなければ ZIP の項目の名前で読む（場所はゲームのフォルダーか車の ZIP の中だけ）。

        sources は束で先に作った原本の表（_swatch_sources）。渡されたときは、1 枚ごとに GLB の識別を取り直さない。"""
        entry = (sources if sources is not None else self._swatch_sources()).get(sha256)
        if entry is None:
            with self._body_trim_bc7_lock:
                entry = self._body_trim_swatches.get(sha256)
        if entry is None:
            return None
        with self._body_trim_bc7_lock:
            source = self._body_trim_source
            data = self._body_trim_bc7_cache.get(sha256)
        if data is not None:
            return data
        if source is None:
            return None
        location = entry.get("location")
        if isinstance(location, dict):
            located = self._read_body_trim_located(location, source)
            if located is not None and original_matches(located, sha256):
                data = located
            elif isinstance(location.get("archive"), str) and isinstance(location.get("member"), str):
                import zipfile
                content_root, vehicle_archive = source
                path = _resolved_path(str(location["archive"]))
                if path == vehicle_archive or path.is_relative_to(content_root):
                    try:
                        with zipfile.ZipFile(path) as archive:
                            read = archive.read(location["member"])
                        if hashlib.sha256(read).hexdigest() == sha256:
                            data = read
                    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                        data = None
        if data is None:
            data = self._load_body_trim_original(sha256, str(entry["reference"]), None)
            return data
        with self._body_trim_bc7_lock:
            self._body_trim_bc7_cache[sha256] = data
            while len(self._body_trim_bc7_cache) > 256:
                self._body_trim_bc7_cache.pop(next(iter(self._body_trim_bc7_cache)))
        return data

    def _swatch_texture(self, sha256: str, sources: dict | None = None) -> tuple[bytes, str] | None:
        """BC のまま渡すゲームの画像 1 枚（LO4TEX の形。swatch_passthrough.pack_lo4tex）。"""
        from .swatch_passthrough import pack_lo4tex, surface_of
        data = self._load_swatch_original(sha256, sources)
        surface = surface_of(data) if data is not None else None
        if surface is None:
            return None
        return pack_lo4tex(surface), "application/octet-stream"

    def _swatch_png(self, kind: str, shas: list[str]) -> tuple[bytes, str] | None:
        """BC を受け取れない GPU のため、今まで準備で作っていたのと同じ PNG を作る（作り方 kind ごと）。"""
        datas = [self._load_swatch_original(sha) for sha in shas]
        if any(data is None for data in datas):
            return None
        try:
            if kind == "rgba" and len(datas) == 1:
                from .source_tire_composite import decode_swatch_rgba
                return decode_swatch_rgba(datas[0])[0], "image/png"
            if kind == "normal" and len(datas) == 1:
                from .source_tire_original_normal import _build_normal_swatch_entry
                return _build_normal_swatch_entry(datas[0], shas[0], shas[0])["png"], "image/png"
            if kind == "wheel" and len(datas) == 2:
                from .source_wheel_local_textures import wheel_png_from_originals
                return wheel_png_from_originals(datas[0], datas[1]), "image/png"
            if kind in ("rgb", "emission", "mask-r", "mask-a"):
                # 部品の材質の画像（大きさは原本のまま。ページが縮めて使う）
                from .swatch_passthrough import part_png
                payload = part_png(kind, datas)
                return (payload, "image/png") if payload is not None else None
        except Exception:  # noqa: BLE001  作れなければ渡さない（ページは原本の画像なしで描く）
            return None
        return None

    def _texture_bundle_item(self, name: str, sources: dict | None = None) -> bytes | None:
        """束の項目 1 つの中身（1 枚ごとの受け口と同じ）。swatch/<sha>・bc7/<sha>・label/<sha>/<base|alpha>。
        渡せない・名前の形が違うときは None。"""
        parts = name.split("/")
        try:
            if len(parts) == 2 and parts[0] == "swatch" and _SHA256_NAME.fullmatch(parts[1]):
                served = self._swatch_texture(parts[1], sources)
            elif len(parts) == 2 and parts[0] == "bc7" and _SHA256_NAME.fullmatch(parts[1]):
                served = self._body_trim_bc7(parts[1] + ".bc7", png=False)
            elif (len(parts) == 3 and parts[0] == "label" and _SHA256_NAME.fullmatch(parts[1])
                  and parts[2] in ("base", "alpha")):
                served = self._body_trim_label(parts[1] + ".label", part=parts[2], png=False)
            else:
                return None
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return served[0] if served is not None else None

    def _texture_bundle(self, names: list[str]) -> bytes:
        """部品の画像の束（TEXTURE_BUNDLE_MAGIC の形）。渡せない項目は入れない（ページは 1 枚ずつの道に戻る）。

        項目の原本は何本かの糸で並行に読む（ZIP の読みと zlib の展開は GIL を外す。1 枚ずつの受け口では要求ごとの糸で
        並行に読めていたのと同じ程度にする）。並びは頼まれた順。"""
        from concurrent.futures import ThreadPoolExecutor
        wanted = [name for name in dict.fromkeys(names) if 0 < len(name.encode("ascii", "ignore")) <= 255]
        if not wanted:
            return TEXTURE_BUNDLE_MAGIC + struct.pack("<I", 0)
        # 原本の表（_swatch_sources）は先に 1 回作っておく（並行に作り始めない）
        sources = self._swatch_sources()
        with ThreadPoolExecutor(max_workers=min(TEXTURE_BUNDLE_THREADS, len(wanted))) as pool:
            payloads = list(pool.map(lambda name: self._texture_bundle_item(name, sources), wanted))
        chunks = []
        count = 0
        for name, payload in zip(wanted, payloads):
            if payload is None:
                continue
            encoded = name.encode("ascii")
            chunks.append(struct.pack("<H", len(encoded)) + encoded + struct.pack("<I", len(payload)) + payload)
            count += 1
        return TEXTURE_BUNDLE_MAGIC + struct.pack("<I", count) + b"".join(chunks)

    def _load_body_trim_original(self, sha256: str, ref: str, location: object) -> bytes | None:
        """飾りの画像の原本（SHA-256 が sha256 のときだけ）。同じプロセスでは覚える（最近の 256 個）。"""
        from .body_trim_default_color import _TextureReader
        with self._body_trim_bc7_lock:
            source = self._body_trim_source
            data = self._body_trim_bc7_cache.get(sha256)
        if source is None:
            return None
        if data is not None:
            return data
        if isinstance(location, dict):
            # 記録した位置から直接読む（要求のたびに 771 MB の Textures.zip の目次を読まない。2026-11-20）
            located = self._read_body_trim_located(location, source)
            if located is not None and original_matches(located, sha256):
                data = located
        if data is None:
            # 位置が無い・合わない（ゲームの更新など）ときは、参照から読む（ZIP を開く）
            import zipfile
            content_root, vehicle_archive = source
            with zipfile.ZipFile(vehicle_archive) as archive:
                reader = _TextureReader(content_root, archive, vehicle_archive.stem)
                try:
                    data = reader.read(ref)
                finally:
                    if reader.archive is not None:
                        reader.archive.close()
                    for other in reader.other_archives.values():
                        if other is not None:
                            other[0].close()
            if data is None or hashlib.sha256(data).hexdigest() != sha256:
                return None
        with self._body_trim_bc7_lock:
            self._body_trim_bc7_cache[sha256] = data
            while len(self._body_trim_bc7_cache) > 256:
                self._body_trim_bc7_cache.pop(next(iter(self._body_trim_bc7_cache)))
        return data

    def _body_trim_label(self, name: str, *, part: str | None, png: bool) -> tuple[bytes, str] | None:
        """元の 2 枚のまま渡すラベルの画像 1 枚（part は base か alpha。2026-11-21）。

        形：LO4TEX の印と版（8 バイト）・形（1＝BC7、2＝BC4、3＝RGBA8、5＝BC1、6＝BC3、7＝R8）・幅・高さ（各 4 バイト）と
        画素（BC7・BC4・BC1・BC3 は 1×1 までの全段、RGBA8・R8 は一番上の段）。png なら 2 枚を合わせた PNG（色の解析が以前書いていた PNG と同じ作り方。
        BC7・BC4 を受け取れない GPU のため）。原本を読んで SHA-256 が記録と同じときだけ渡す。
        """
        from .body_trim_default_color import compose_label_image, passthrough_part_surface
        with self._body_trim_bc7_lock:
            label = self._body_trim_labels.get(name)
        if label is None:
            return None
        parts = label.get("parts") or {}

        def original(entry: dict) -> bytes | None:
            return self._load_body_trim_original(str(entry["sha256"]), str(entry["ref"]), entry.get("location"))

        if png:
            datas: dict[str, bytes | None] = {}
            for key in ("base", "alpha"):
                entry = parts.get(key)
                datas[key] = original(entry) if entry is not None else None
                if entry is not None and datas[key] is None:
                    return None
            override = label.get("override_srgb8")
            image = compose_label_image(datas["base"], datas["alpha"],
                                        override if isinstance(override, list) and len(override) == 3 else None)
            if image is None:
                return None
            import io
            output = io.BytesIO()
            image.save(output, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
            return output.getvalue(), "image/png"
        entry = parts.get(str(part or ""))
        if entry is None:
            return None
        data = original(entry)
        surface = passthrough_part_surface(data) if data is not None else None
        if surface is None:
            return None
        from .swatch_passthrough import LO4TEX_CODES_BY_NAME
        code = LO4TEX_CODES_BY_NAME[surface["format"]]
        return (b"LO4TEX\0\1" + struct.pack("<III", code, surface["width"], surface["height"]) + surface["pixels"],
                "application/octet-stream")

    def set_local_render_contract(self, root: Path | str, contract: dict) -> None:
        base = Path(root).resolve()
        if str(contract.get("format") or "") != RENDER_CONTRACT_FORMAT:
            raise FullLiveryPackageError("The local FH6 livery render contract is unsupported.")
        files = contract.get("files") or {}

        def local_png(root: Path, name: object, *, kind: str) -> Path:
            path = (root / str(name or "")).resolve()
            try:
                path.relative_to(root)
            except ValueError as exc:
                raise FullLiveryPackageError(f"The local livery {kind} path is unsafe.") from exc
            if not path.is_file() or path.suffix.casefold() != ".png":
                raise FullLiveryPackageError(f"A local FH6 livery {kind} texture is missing.")
            return path

        # 旧契約経由でもCPUペイントAtlasを登録・配信させない。
        if (contract.get("cpu_shadow_policy") != "gpu-only"
                or contract.get("paint_rasterizer") != "webgl2-only"
                or files.get("paint")):
            raise FullLiveryPackageError("WebGL2-only paint is required; CPU paint is removed.")
        mask_cache = contract.get("mask_cache") if isinstance(contract.get("mask_cache"), dict) else {}
        mask_root_value = str(mask_cache.get("root") or "").strip()
        mask_base = Path(mask_root_value).resolve() if mask_root_value else base

        masks = [local_png(mask_base, name, kind="mask") for name in (files.get("masks") or [])]
        if len(masks) != MASK_PAGE_COUNT:
            raise FullLiveryPackageError("The local FH6 livery mask set is incomplete.")
        sections = contract.get("sections") or []
        slots: set[int] = set()
        for section in sections:
            if not isinstance(section, dict):
                raise FullLiveryPackageError("The local FH6 livery section metadata is invalid.")
            slot = int(section.get("slot_index", -1))
            if slot < 0 or slot >= 11 or slot in slots:
                raise FullLiveryPackageError("The local FH6 livery section slots are invalid.")
            slots.add(slot)
            for key in ("source_region", "paint_region"):
                values = section.get(key)
                if not isinstance(values, list) or len(values) != 4:
                    raise FullLiveryPackageError("The local FH6 livery texture regions are invalid.")
                try:
                    normalized = [float(value) for value in values]
                except (TypeError, ValueError) as exc:
                    raise FullLiveryPackageError("The local FH6 livery texture regions are invalid.") from exc
                if (
                    any(not math.isfinite(value) or value < 0.0 or value > 1.0 for value in normalized)
                    or normalized[0] >= normalized[2]
                    or normalized[1] >= normalized[3]
                ):
                    raise FullLiveryPackageError("The local FH6 livery texture regions are outside the atlas.")
        metadata = {
            key: contract[key]
            for key in (
                "format",
                "uv_contract",
                "assembly",
                "assembly_variants",
                "assembly_truth",
                # ホイールの大きさの欄（選べる値と、準備で使った値。2026-12-06）
                "wheel_size",
                "paint_size",
                "mask_size",
                # 以下はviewer.jsとbuildProductionGpuPaintAtlasの必須入力。
                # 以前はサーバー側の許可リストから漏れていたため、
                # rM036のGPU専用契約が実際のthree.js Viewerで失敗していた。
                "cpu_shadow_policy",
                "paint_rasterizer",
                "render_contract_revision",
                "files",
                "filters",
                "sections",
                "quality_scale",
                "quality_source",
                "section_composite_supersample",
                "paint_bindings",
                "paint_layer_diagnostics",
                "base_paint_selection",
                "base_paint_color_rgba_hex",
                "base_paint_material",
                # PR68: 元ManufacturerColorsのMirror署名済み研究候補をブラウザーへ中継。
                # このフィールドの欠落でPython準備PASS後のGPU Viewerが安全停止していた。
                # 通常契約には存在しないため、製品既定の材質を変えない。
                "original_accessory_research",
                "wheel_paint_colors",
                "wheel_paint_routing",
                # 車体の非塗装部品の原本MatIの色（body_trim_default_color）。HTTP側で欠落すると
                # Viewerは従来の中立の灰色のままになる。
                "body_trim_colors",
                # ペイントの Mirror・Brakes の記録の色（ミラーのカバー・キャリパー）。HTTP側で欠落すると
                # Viewerはメーカー指定色の0番のミラー・原本MatIの既定色のキャリパーのままになる。
                "named_paint_groups",
                # 純正の模様の板（原本の材質 livery_sticker）を見せるか（層の無いデザインで記録がメーカー指定のとき）。
                # HTTP側で欠落すると、Viewerは今までどおり板を隠す（2026-11-22、Car 1477）。
                "factory_livery_stickers",
                # 純正のペイントの地の模様（工場出荷色の BaseLivery の焼き込みの画像。2026-12-13）。HTTP側で欠落すると、
                # Viewerは今までどおり地の塗装の色だけで描く。
                "stock_livery",
                # 原本Normalを生成した標準入口の期待値はViewerへ必ず転送する。
                # HTTP側で欠落すると旧GLB全後退の検出が無効になってしまう。
                "lo4fh6_source_tire_standard_required",
                # 元Carbin→C_livery Hashの結び付きを標準Viewerへ受け渡す。
                # 準備PASSでもHTTP側で消すと金色等のメッシュ別色が全て消える。
                "source_paint_binding_diagnostics",
                "source_paint_binding_diagnostics_unavailable",
                # 仕上げの番号ごとの材質の値と画像（部品ごとの仕上げ・模様・筋目。2026-11-29）。HTTP側で欠落すると
                # Viewerは今までどおり部品を車体の仕上げの光り方・単色で描く。
                "finish_materials",
                # 灯火の光と接地の陰（car_lights。2026-11-29）。HTTP側で欠落すると、Viewerは今までどおり材質の発光と
                # 影の地図・接地の影だけで描く。
                "car_lights",
                # 開く部品（ドア・ボンネット・トランク）の記録（open_parts。2026-12-07、データの段）。ページの段が
                # 開ける・閉めるに使う。HTTP側で欠落すると、ページは開く部品を知らない（今までどおり）。
                "open_parts",
                # 覆いの画像の中身の SHA。同じ車の差し替えで、前のペイントと同じ覆いを読み直さずに使い回すため
                # （viewer.js の paintSwapMaskTexture。2026-11-20）。
                "file_sha256",
            )
            if key in contract
        }
        # 開く部品の記録の準備中の印（2026-12-12）：置き場か作り終えた記録があれば差し替え、無ければ作り始める。
        # ページへは場所を除いた印を渡し、ページは api/open-parts で記録を受け取る
        if "open_parts" in metadata:
            from .open_parts import is_pending, public_pending, resolve_pending
            resolved = resolve_pending(metadata["open_parts"])
            if is_pending(resolved):
                self._open_parts_pending[str(resolved.get("record") or "")] = resolved
                metadata["open_parts"] = public_pending(resolved)
            else:
                metadata["open_parts"] = resolved
        detail_normal = base / "base-detail-normal.png"
        detail_mask = base / "base-detail-mask.png"
        # 車体の非塗装部品の原本ベースカラーTexture（body_trim_default_color が書き出したPNG）。
        # 車種ごとのキャッシュでは、車種をまたいで共有のフォルダー（契約の body_trim_texture_cache.root）。
        # 項目の無い以前の準備結果は、ペイントのフォルダーの body-trim-textures。
        trim_cache = (contract.get("body_trim_texture_cache")
                      if isinstance(contract.get("body_trim_texture_cache"), dict) else {})
        trim_root_value = str(trim_cache.get("root") or "").strip()
        body_trim_texture_dir = Path(trim_root_value).resolve() if trim_root_value else base / "body-trim-textures"
        self._remember_body_trim_bc7((contract.get("body_trim_colors") or {}).get("groups")
                                     if isinstance(contract.get("body_trim_colors"), dict) else None)
        # 仕上げの模様・光り方・凹凸の画像（finish_materials。2026-11-29）も、BC のまま渡してよい原本に加える
        from .swatch_passthrough import desc_sources, finish_swatches
        finish_sources = desc_sources(finish_swatches(contract.get("finish_materials")))
        # 接地の陰の画像（car_lights.ground_ao。2026-11-29）も同じく加える
        from .car_lights import ground_ao_swatches
        finish_sources.update(desc_sources(ground_ao_swatches(contract.get("car_lights"))))
        if finish_sources:
            with self._body_trim_bc7_lock:
                self._body_trim_swatches.update(finish_sources)
        self._local_render = {
            "masks": masks,
            "body_trim_texture_dir": body_trim_texture_dir,
            "detail_normal": detail_normal if detail_normal.is_file() else None,
            "detail_mask": detail_mask if detail_mask.is_file() else None,
            "metadata": metadata,
        }


    def set_gpu_livery_runtime(self, manifest: dict, vector_stream: bytes, geometry_pack: bytes, raster_decal_pack: bytes | None = None) -> None:
        if str(manifest.get("format") or "") != "lo4fh6_gpu_livery_production_runtime_v1":
            raise FullLiveryPackageError("The GPU livery runtime manifest is unsupported.")
        if not isinstance(vector_stream, (bytes, bytearray)) or not vector_stream:
            raise FullLiveryPackageError("The GPU livery runtime vector stream is empty.")
        if not isinstance(geometry_pack, (bytes, bytearray)) or not geometry_pack:
            raise FullLiveryPackageError("The GPU livery runtime geometry pack is empty.")
        # 原本Decals.zipから生成したセッションGPU入力を製品の通常入口へ接続。
        # 旧 source_context_mask_research は意味論調査フラグであり、署名済み
        # Raster原本パックの受入条件ではない（生成側は常にFalse）。
        decal_meta = manifest.get("raster_decals") or {}
        raw_count = decal_meta.get("count", 0)
        if type(raw_count) is not int or raw_count < 0:
            raise FullLiveryPackageError("Raster Logo原本のGPU件数が不正です")
        raster_count = raw_count
        if raster_count:
            if (decal_meta.get("source_verified") is not True
                    or decal_meta.get("research_only") is not False
                    or not isinstance(decal_meta.get("source_archive_sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", decal_meta["source_archive_sha256"]) is None):
                raise FullLiveryPackageError("Raster Logo原本の署名済みGPU契約が不足しています")
            if (not isinstance(raster_decal_pack, bytes)
                    or len(raster_decal_pack) < 16
                    or decal_meta.get("pack_bytes") != len(raster_decal_pack)):
                raise FullLiveryPackageError("Raster Logo原本のGPU入力バイトが未接続または不一致です")
            magic, version, packed_count = struct.unpack_from("<8sII", raster_decal_pack)
            # 版 2（2026-12-10）：項目の頭に、描く四角の幅・高さ（層の座標、f32）を足した 24 バイト
            if magic != b"LO4GRD01" or version != 2 or packed_count != raster_count:
                raise FullLiveryPackageError("Raster Logo原本のGPUパック署名・件数が不正です")
            offset = 16
            seen_ids: set[int] = set()
            for _ in range(raster_count):
                if offset + 24 > len(raster_decal_pack):
                    raise FullLiveryPackageError("Raster Logo原本のGPUパックが途中で切れています")
                raster_id, width, height, size, quad_width, quad_height = struct.unpack_from(
                    "<IIIIff", raster_decal_pack, offset)
                offset += 24
                if (raster_id == 0 or raster_id in seen_ids or width == 0 or height == 0
                        or size != width * height * 4
                        or not (0.0 < quad_width < 1.0e5 and 0.0 < quad_height < 1.0e5)
                        or offset + size > len(raster_decal_pack)):
                    raise FullLiveryPackageError("Raster Logo原本のGPU画像ID・寸法・容量が不正です")
                seen_ids.add(raster_id)
                offset += size
            if offset != len(raster_decal_pack):
                raise FullLiveryPackageError("Raster Logo原本のGPUパックに不要な末尾があります")
        elif raster_decal_pack is not None:
            raise FullLiveryPackageError("不要なRaster Logoバイトを通常Viewerに登録できません")
        self._gpu_livery_runtime = {
            "raster_decal_pack": bytes(raster_decal_pack) if raster_decal_pack is not None else None,
            "manifest": dict(manifest),
            "vector_stream": bytes(vector_stream),
            "geometry_pack": bytes(geometry_pack),
        }


    def start(self) -> str:
        if self._server is not None:
            return self.url
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def parse_request(self):
                # この糸の要求の見出しだけ、速い読みを使う（_parse_headers）
                _FAST_HEADER_THREAD.active = True
                try:
                    return super().parse_request()
                finally:
                    _FAST_HEADER_THREAD.active = False

            def do_GET(self):  # noqa: N802 - stdlib request-handler API
                owner._handle(self)

            def do_POST(self):  # noqa: N802 - stdlib request-handler API
                owner._handle_post(self)

            def log_message(self, _format, *_args):
                return

        self._server = _InspectorHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        server = self._server
        self._thread = threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.05),
            name="lo4fh6-livery-inspector",
            daemon=True,
        )
        self._thread.start()
        return self.url

    def close(self) -> None:
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        self._content_ready.set()  # 中身を待たせている求めを終える
        with self._progressive_condition:
            self._progressive_condition.notify_all()  # 次の段を待っているページへの返事を止める
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    def _handle(self, request: BaseHTTPRequestHandler) -> None:
        path = unquote(urlsplit(request.path).path)
        prefix = f"/{self._token}/"
        if not path.startswith(prefix):
            self._error(request, HTTPStatus.NOT_FOUND, "Unknown inspector session.")
            return
        relative = path[len(prefix) :]
        if relative == "api/runtime-source-identity":
            # Git開発時のみに返す補助表示。PRIVATE配布証明とは別スキーマ。
            source_identity = git_checkout_identity(self.static_root)
            if source_identity is None:
                self._error(request, HTTPStatus.NOT_FOUND, "Git source identity unavailable.")
                return
            self._send(request, json.dumps(source_identity, ensure_ascii=False).encode("utf-8"), "application/json")
            return
        if relative in ("api/manifest", "api/local-mesh"):
            self._wait_content()
        if relative == "api/manifest":
            if self.request_diagnostic:
                self.request_diagnostic("manifest_request_received")
            runtime_manifest = dict(self._manifest)
            runtime_manifest["capture_caption"] = dict(self._capture_caption)
            if self._plain_paint:
                runtime_manifest["plain_paint"] = json.loads(json.dumps(self._plain_paint))
            if self._open_order:
                runtime_manifest["open_order"] = dict(self._open_order)
            runtime_manifest["viewer_preferences"] = dict(self._viewer_preferences)
            runtime_manifest["inspection_runtime"] = {
                "local_mesh": self._local_mesh is not None,
                "stock_body_only": dict(self._stock_body_only),
                "direct_uv3": self._local_mesh is not None and bool(self._local_render),
                "world_projection_fallback": False,
                "render_contract": self._local_render.get("metadata") or {},
                "body_kit_overlay": {
                    **self._local_body_kit,
                    "active": bool(self._local_body_kit),
                    "mesh_available": self._local_body_kit_mesh is not None,
                    "endpoint": "api/local-body-kit-mesh" if self._local_body_kit_mesh is not None else None,
                },
                "body_kit_variants": self._local_body_kit_variants,
                "part_options": {
                    "available": bool(self._part_options.get("catalog"))
                    or any((self._part_options.get("catalogs_by_body_kit") or {}).values()),
                    "catalog": self._part_options.get("catalog") or [],
                    # ボディキットごとの一覧（鍵は body_kit_part_id の文字列。2026-11-30）
                    "catalogs_by_body_kit": {
                        str(part_id): entries
                        for part_id, entries in (self._part_options.get("catalogs_by_body_kit") or {}).items()
                    },
                    "selected": self._part_options.get("selected") or {},
                },
                **self._private_wheel_research,
                "gpu_livery_runtime": {
                    "available": bool(self._gpu_livery_runtime),
                    "format": (self._gpu_livery_runtime.get("manifest") or {}).get("format"),
                    "adapter": (self._gpu_livery_runtime.get("manifest") or {}).get("adapter") or {},
                },
                # 段階に分けた表示（2026-11-22）：complete でなければ、残りを後から足す。
                "progressive": dict(self._progressive),
                # 渡している車体の GLB の識別（段が変わっても同じ GLB なら、ページは受け取り直さない）
                "local_mesh_id": self._local_mesh_id(),
                # 先に開いたページの部品の選択（URL の part-selection と同じ。無ければ空。2026-11-28）
                "requested_part_selection": dict(self._requested_part_selection),
            }
            try:
                data = json.dumps(runtime_manifest).encode("utf-8")
            except (TypeError, ValueError, OverflowError) as exc:
                if self.request_diagnostic:
                    self.request_diagnostic("manifest_json_error_" + type(exc).__name__)
                self._error(request, HTTPStatus.INTERNAL_SERVER_ERROR, "The viewer manifest is invalid.")
                return
            self._send(request, data, "application/json")
            if self.request_diagnostic:
                self.request_diagnostic(f"manifest_response_sent bytes={len(data)}")
            return
        if relative == "api/progressive":
            self._progressive_request(request)
            return
        if relative == "api/open-parts":
            self._open_parts_request(request)
            return
        if relative == "api/original-wheel-symbol/rgba":
            if self._private_wheel_png is None:
                self._error(request, HTTPStatus.NOT_FOUND, "Wheel原本研究入力は未登録です")
                return
            self._send(request, self._private_wheel_png.read_bytes(), "image/png")
            return
        if relative == "api/local-mesh":
            if self._local_mesh is None:
                self._error(request, HTTPStatus.NOT_FOUND, "No matching local inspection mesh is ready.")
                return
            # 渡す GLB の識別（目録の local_mesh_id と同じ形）。ページは先に頼んだ GLB を、目録と同じときだけ使う
            mesh_id = self._local_mesh_id()
            try:
                payload = self._local_mesh_payload()
            except FullLiveryPackageError as exc:
                self._error(request, HTTPStatus.CONFLICT, str(exc))
                return
            self._send_glb(request, payload, headers={"X-LO4FH6-Mesh-Id": mesh_id} if mesh_id else None)
            return
        if relative == "api/local-body-kit-mesh":
            if self._local_body_kit_mesh is None:
                self._error(request, HTTPStatus.NOT_FOUND, "No matching local body-kit overlay is ready.")
                return
            self._send_glb(request, self._glb_file_payload(self._local_body_kit_mesh))
            return
        if relative.startswith("api/local-part-option-mesh/"):
            prepared = self._part_option_request(request, relative, "api/local-part-option-mesh/")
            if prepared is not None:
                self._send_glb(request, self._glb_file_payload(prepared[2]))
            return
        if relative.startswith("api/local-part-option-meta/"):
            # 重ね合わせの部品の材質の色（部品の色付け）。Textureは車体と同じ共有のフォルダーに置く。
            prepared = self._part_option_request(request, relative, "api/local-part-option-meta/")
            if prepared is None:
                return
            from .body_trim_default_color import cached_body_trim_colors
            from .part_option_overlay import OVERLAY_SPEC, glb_document
            family, option_id, mesh = prepared
            options = self._part_options
            texture_dir = self._local_render.get("body_trim_texture_dir") or (
                options["vehicle_cache_root"] / "body-trim-textures")
            try:
                trim, _hit = cached_body_trim_colors(
                    mesh, content_root=options["content_root"], vehicle_archive=options["asset"].archive_path,
                    cache_root=options["vehicle_cache_root"] / "vehicle-analysis", texture_dir=texture_dir)
            except Exception as exc:  # noqa: BLE001  色が求められなくても部品は描ける（中立色）。
                trim = {"groups": {}, "error": f"{type(exc).__name__}: {exc}"}
            overlay = (glb_document(mesh, OVERLAY_SPEC)["scenes"][0].get("extras") or {}).get(
                "lo4fh6_part_option_overlay")
            payload = {"family": family, "option_id": option_id, "overlay": overlay,
                       "body_trim_groups": trim.get("groups") or {}}
            self._remember_body_trim_bc7(trim.get("groups"))
            self._send(request, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json")
            return
        if relative.startswith("api/local-body-kit-meta/"):
            # ボディキットだけにある部品（専用の前照灯・フェンダーなど）の材質の色と灯の光り（2026-12-05）。
            # 標準の車体の記録には入っていないので、部品の選択肢と同じく、キットの重ね合わせの GLB から求める
            payload = {"body_trim_groups": {}}
            options = self._part_options
            try:
                mesh = self._local_body_kit_variant_mesh(int(relative.rsplit("/", 1)[-1]))
                if mesh is not None and options:
                    from .body_trim_default_color import cached_body_trim_colors
                    texture_dir = self._local_render.get("body_trim_texture_dir") or (
                        options["vehicle_cache_root"] / "body-trim-textures")
                    trim, _hit = cached_body_trim_colors(
                        mesh, content_root=options["content_root"], vehicle_archive=options["asset"].archive_path,
                        cache_root=options["vehicle_cache_root"] / "vehicle-analysis", texture_dir=texture_dir)
                    payload["body_trim_groups"] = trim.get("groups") or {}
                    self._remember_body_trim_bc7(trim.get("groups"))
            except Exception as exc:  # noqa: BLE001  色が求められなくてもキットは描ける（中立色）。
                payload["error"] = f"{type(exc).__name__}: {exc}"
            self._send(request, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json")
            return
        if relative.startswith("api/local-body-kit-mesh/"):
            try:
                part_id = int(relative.rsplit("/", 1)[-1])
            except ValueError:
                self._error(request, HTTPStatus.NOT_FOUND, "Unknown local body-kit variant.")
                return
            try:
                mesh = self._local_body_kit_variant_mesh(part_id)
            except Exception as exc:  # noqa: BLE001  変換の失敗はViewerへ理由を返す（他の表示は止めない）。
                self._error(request, HTTPStatus.INTERNAL_SERVER_ERROR, f"Body-kit variant conversion failed: {exc}")
                return
            if mesh is None:
                self._error(request, HTTPStatus.NOT_FOUND, "No matching local body-kit variant mesh is ready.")
                return
            self._send_glb(request, self._glb_file_payload(mesh))
            return
        if relative == "api/local-render/base-detail-normal":
            detail = self._local_render.get("detail_normal")
            if detail is None:
                self._error(request, HTTPStatus.NOT_FOUND, "The local base-paint detail normal is unavailable.")
                return
            self._send(request, detail.read_bytes(), "image/png")
            return
        if relative == "api/local-render/base-detail-mask":
            detail = self._local_render.get("detail_mask")
            if detail is None:
                self._error(request, HTTPStatus.NOT_FOUND, "The local base-paint detail mask is unavailable.")
                return
            self._send(request, detail.read_bytes(), "image/png")
            return
        if relative.startswith("api/local-render/swatch/"):
            # BC のまま渡すゲームの画像（GLB の拡張 LO4FH6_swatch_texture と、部品の色の記録の swatch にある原本だけ。
            # 2026-11-23）
            name = relative.rsplit("/", 1)[-1]
            served = self._swatch_texture(name) if re.fullmatch(r"[0-9a-f]{64}", name) else None
            if served is None:
                self._error(request, HTTPStatus.NOT_FOUND, "The game texture is unavailable.")
                return
            self._send(request, served[0], served[1])
            return
        if relative in ("api/garage-environment", "api/studio-environment"):
            # ゲームのガレージの映り込み（照明の「ガレージ」。2026-12-13）と、オートショーのスタジオの映り込み（照明の
            # 「スタジオ（ゲーム）」。2026-12-23）。利用者の PC の原本から読み、BC6H のまま渡す
            from .garage_environment import garage_cube
            with self._body_trim_bc7_lock:
                source = self._body_trim_source
            served = garage_cube(source[0] if source else None,
                                 "autoshow" if relative == "api/studio-environment" else "garage")
            if served is None:
                self._error(request, HTTPStatus.NOT_FOUND, "The garage environment is unavailable.")
                return
            self._send(request, served, "application/octet-stream")
            return
        if relative == "api/local-render/texture-bundle":
            # 部品の画像を 1 回の束で渡す（?items=swatch/<sha>,bc7/<sha>,label/<sha>/base,…。2026-11-23）。
            # 1 枚ごとの受け口（swatch・body-trim-texture の .bc7・.label）が返すのと同じ中身を、名前を付けて並べる。
            # 渡せない物は束に入れない（ページは 1 枚ずつの道に戻る）。
            query = urlsplit(request.path).query
            items = next((item.split("=", 1)[1] for item in query.split("&") if item.startswith("items=")), "")
            names = [name for name in unquote(items).split(",") if name]
            if not names or len(names) > TEXTURE_BUNDLE_LIMIT:
                self._error(request, HTTPStatus.NOT_FOUND, "The texture bundle request is invalid.")
                return
            self._send(request, self._texture_bundle(names), "application/octet-stream")
            return
        if relative.startswith("api/local-render/swatch-png/"):
            # BC を受け取れない GPU のため、今までと同じ PNG（作り方/原本の SHA-256[/原本の SHA-256]）
            parts = relative.split("/")[3:]
            kind, shas = (parts[0], parts[1:]) if parts else ("", [])
            served = None
            from .swatch_passthrough import KINDS as swatch_kinds
            if kind in swatch_kinds and 1 <= len(shas) <= 2 and all(
                    re.fullmatch(r"[0-9a-f]{64}", sha) for sha in shas):
                served = self._swatch_png(kind, shas)
            if served is None:
                self._error(request, HTTPStatus.NOT_FOUND, "The game texture is unavailable.")
                return
            self._send(request, served[0], served[1])
            return
        if relative.startswith("api/local-render/body-trim-texture/"):
            name = relative.rsplit("/", 1)[-1]
            if re.fullmatch(r"[0-9a-f]{64}\.bc7", name):
                # ゲームの BC7 のまま渡す（?png=1 なら PNG。BC7 を受け取れない GPU のため）
                query = urlsplit(request.path).query
                try:
                    served = self._body_trim_bc7(name, png="png=1" in query.split("&"))
                except (OSError, ValueError, KeyError):
                    served = None
                if served is None:
                    self._error(request, HTTPStatus.NOT_FOUND, "The body trim texture is unavailable.")
                    return
                self._send(request, served[0], served[1])
                return
            if re.fullmatch(r"[0-9a-f]{64}\.label", name):
                # 元の 2 枚のまま渡すラベル（?part=base か ?part=alpha。?png=1 なら 2 枚を合わせた PNG）
                query = urlsplit(request.path).query.split("&")
                part = next((item.split("=", 1)[1] for item in query if item.startswith("part=")), None)
                try:
                    served = self._body_trim_label(name, part=part, png="png=1" in query)
                except (OSError, ValueError, KeyError, TypeError):
                    served = None
                if served is None:
                    self._error(request, HTTPStatus.NOT_FOUND, "The body trim label is unavailable.")
                    return
                self._send(request, served[0], served[1])
                return
            folder = self._local_render.get("body_trim_texture_dir")
            if folder is None or re.fullmatch(r"[0-9a-f]{64}\.png", name) is None:
                self._error(request, HTTPStatus.NOT_FOUND, "Unknown body trim texture.")
                return
            target = Path(folder) / name
            if target.is_symlink() or not target.is_file():
                self._error(request, HTTPStatus.NOT_FOUND, "The body trim texture is unavailable.")
                return
            self._send(request, target.read_bytes(), "image/png")
            return
        if relative.startswith("api/local-render/mask/"):
            parts = relative.split("/")
            if len(parts) != 4 or not parts[-1].isdigit():
                self._error(request, HTTPStatus.NOT_FOUND, "Unknown local livery mask texture.")
                return
            index = int(parts[-1])
            masks = self._local_render.get("masks") or []
            if index < 0 or index >= len(masks):
                self._error(request, HTTPStatus.NOT_FOUND, "The requested local livery mask is unavailable.")
                return
            self._send(request, masks[index].read_bytes(), "image/png")
            return
        if relative == "api/gpu-livery-runtime/manifest":
            manifest = self._gpu_livery_runtime.get("manifest")
            if not isinstance(manifest, dict):
                self._error(request, HTTPStatus.NOT_FOUND, "GPU livery runtime inputs are unavailable.")
                return
            self._send(request, json.dumps(manifest).encode("utf-8"), "application/json")
            return
        if relative == "api/gpu-livery-runtime/vector-stream":
            payload = self._gpu_livery_runtime.get("vector_stream")
            if not isinstance(payload, bytes):
                self._error(request, HTTPStatus.NOT_FOUND, "GPU livery runtime vector stream is unavailable.")
                return
            self._send(request, payload, "application/octet-stream")
            return
        if relative == "api/gpu-livery-runtime/geometry-pack":
            payload = self._gpu_livery_runtime.get("geometry_pack")
            if not isinstance(payload, bytes):
                self._error(request, HTTPStatus.NOT_FOUND, "GPU livery runtime geometry pack is unavailable.")
                return
            self._send(request, payload, "application/octet-stream")
            return
        if relative == "api/gpu-livery-runtime/raster-decal-pack":
            payload = self._gpu_livery_runtime.get("raster_decal_pack")
            if not isinstance(payload, bytes):
                self._error(request, HTTPStatus.NOT_FOUND, "Raster Logo研究入力は未登録です")
                return
            self._send(request, payload, "application/octet-stream")
            return
        if relative.startswith("api/member/"):
            if self._package is None:
                self._error(request, HTTPStatus.CONFLICT, "No livery package is open.")
                return
            member = relative[len("api/member/") :]
            try:
                data = read_package_member(self._package, member, allow_private_preview=True)
            except FullLiveryPackageError as exc:
                self._error(request, HTTPStatus.NOT_FOUND, str(exc))
                return
            mime = mimetypes.guess_type(member)[0] or "application/octet-stream"
            self._send(request, data, mime)
            return

        static_name = relative or "index.html"
        if static_name.startswith("vendor/three/"):
            # Three.js（第三者ライブラリ）はsrc/viewerに置かず、初回起動時に照合して利用者のローカル領域へ
            # 置いた実体（local_three_dependency）から返す。照合値に載った7ファイル以外は返さない。
            from .local_three_dependency import ThreeDependencyError, served_file
            try:
                target = served_file(static_name[len("vendor/three/"):])
            except ThreeDependencyError as exc:
                self._error(request, HTTPStatus.NOT_FOUND, str(exc))
                return
            mime = "text/javascript" if target.suffix.casefold() in {".js", ".mjs"} else "text/plain; charset=utf-8"
            self._send(request, target.read_bytes(), mime)
            return
        if self.request_diagnostic and static_name in {"index.html", "viewer.js", "gpu-livery-production.js", "gpu-livery-capability-probe.mjs"}:
            self.request_diagnostic("static_request_" + static_name)
        target = _resolved_path(str(self.static_root / static_name))
        try:
            target.relative_to(self.static_root)
        except ValueError:
            self._error(request, HTTPStatus.BAD_REQUEST, "Unsafe static path.")
            return
        if not target.is_file():
            self._error(request, HTTPStatus.NOT_FOUND, "Inspector file not found.")
            return
        # WindowsのMIMEレジストリ差で.mjsをapplication/octet-streamとして返すと
        # WebView2がtype="module"を拒否するため、ブラウザー実行資産は固定型で送る。
        static_mime = {
            ".js": "text/javascript",
            ".mjs": "text/javascript",
            ".html": "text/html; charset=utf-8",
            ".css": "text/css",
            ".json": "application/json",
        }
        mime = static_mime.get(target.suffix.casefold())
        if mime is None:
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self._send(request, target.read_bytes(), mime)

    def _handle_post(self, request: BaseHTTPRequestHandler) -> None:
        # 旧CPUペイント比較APIを廃止。製品側にPOST受信口は存在しない。
        self._error(request, HTTPStatus.NOT_FOUND, "No POST endpoint is available.")

    @staticmethod
    def _send(request: BaseHTTPRequestHandler, data: bytes, content_type: str,
              headers: dict[str, str] | None = None) -> None:
        request.send_response(HTTPStatus.OK)
        request.send_header("Content-Type", content_type)
        for name, value in (headers or {}).items():
            request.send_header(name, value)
        request.send_header("Content-Length", str(len(data)))
        request.send_header("Cache-Control", "no-store")
        request.send_header("X-Content-Type-Options", "nosniff")
        request.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self' 'unsafe-inline'; connect-src 'self' blob:; worker-src 'self' blob:; frame-src http://127.0.0.1:*")
        request.end_headers()
        try:
            request.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    @staticmethod
    def _accepts_gzip(request: BaseHTTPRequestHandler) -> bool:
        """求めの Accept-Encoding が gzip を受けるか（q=0 は受けない。「*」も受けるとみなす）。"""
        try:
            value = str(request.headers.get("Accept-Encoding") or "")
        except AttributeError:
            return False
        accepted = False
        for item in value.split(","):
            name, _, params = item.strip().partition(";")
            name = name.strip().casefold()
            if name not in ("gzip", "x-gzip", "*"):
                continue
            quality = 1.0
            for param in params.split(";"):
                key, _, number = param.strip().partition("=")
                if key.strip().casefold() == "q":
                    try:
                        quality = float(number)
                    except ValueError:
                        quality = 0.0
            if name == "*" and accepted:
                continue
            accepted = quality > 0
            if name != "*":
                return accepted
        return accepted

    def _send_glb(self, request: BaseHTTPRequestHandler, data: bytes,
                  headers: dict[str, str] | None = None) -> None:
        """GLB を渡す。gzip で置いたままのバイト列（cache_gzip。2026-11-29）は、ブラウザーが gzip を受けるなら
        Content-Encoding: gzip で圧縮したまま渡し（展開はブラウザー）、受けなければここで展開して渡す。

        Content-Length は送るバイト列（圧縮したまま渡すときは圧縮した長さ）。範囲の求め（Range）は扱わず、いつも
        全体を 200 で返す。Cache-Control は no-store のまま（ETag・Last-Modified は出さない）なので、ブラウザーの
        覚えとの食い違いは起きない。"""
        from . import cache_gzip
        extra = dict(headers or {})
        if cache_gzip.is_compressed_bytes(data):
            extra["Vary"] = "Accept-Encoding"
            if cache_gzip.is_packed_bytes(data):
                # 区画を詰めた GLB（2026-12-05）は、ページで戻さないので、詰める前の中身に戻して渡す
                data = cache_gzip.decompress(data)
            elif self._accepts_gzip(request):
                extra["Content-Encoding"] = "gzip"
            else:
                data = cache_gzip.decompress(data)
        self._send(request, data, "model/gltf-binary", headers=extra or None)

    @staticmethod
    def _error(request: BaseHTTPRequestHandler, status: HTTPStatus, message: str) -> None:
        data = message.encode("utf-8", errors="replace")
        request.send_response(status)
        request.send_header("Content-Type", "text/plain; charset=utf-8")
        request.send_header("Content-Length", str(len(data)))
        request.send_header("Cache-Control", "no-store")
        request.end_headers()
        try:
            request.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
