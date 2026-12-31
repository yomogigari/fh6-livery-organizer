"""バイナルグループのページとデータを出すローカルのサーバー（127.0.0.1 だけ）。

- ページの置き場は `tools/vinyl-group-viewer`。模様を描く処理・画像の保存・共通の見た目は、3D の Viewer の
  ページ（`tools/livery-inspector`）の同じファイルを `shared/` の名前で出す（写しを作らない）。
- データは求めのたびに保存のデータから読む。描画の入力は、最近開いた数件だけメモリに覚える。ファイルに書くのは、
  使っていそうなペイントの照らしの結果（`usage.UsageIndex`、渡された `usage_cache_path` だけ）。保存のデータには書かない。
- URL の先頭に、起動ごとに変わる合言葉を付ける（ほかのページから読まれないように）。返事は `Cache-Control: no-store`。
"""
from __future__ import annotations

import json
import secrets
import threading
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from . import catalog
from . import similarity
from .render_input import RenderInputError, build_render_input
from .usage import UsageIndex

VIEWER_SOURCE_ROOT = Path(__file__).resolve().parents[1]
PAGE_ROOT = VIEWER_SOURCE_ROOT / "tools" / "vinyl-group-viewer"
SHARED_ROOT = VIEWER_SOURCE_ROOT / "tools" / "livery-inspector"
# 3D の Viewer のページから借りるファイル（この名前だけを出す）。短いヘルプ（viewer-help.js）と、その文がある
# 3D の画面の locales も借りる（2026-12-02。ヘルプの文は 3 つの画面で 1 か所）
# 日付の形（date-format.mjs）も借りる（2026-12-09。日付・日時の表示は 3 つの画面で 1 か所）
SHARED_FILES = ("gpu-livery-renderer.js", "gpu-raster-logo.js", "native-image-save.mjs", "lo4fh6-ui.css",
                "viewer-help.js", "creator-sns.mjs", "locales/ja.js", "locales/en.js", "date-format.mjs")
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
}
REMEMBERED_INPUTS = 4
# 一覧の配置（side＝左に縦の一覧、fh6＝下に横の一覧）と並べ替え。覚えるのは共通の設定の apps.viewer（入口が書く）
VIEW_LAYOUTS = ("side", "fh6")
VIEW_SORTS = ("date-desc", "date-asc", "saved-desc", "saved-asc", "fh6", "title", "creator", "shapes-desc", "shapes-asc")
DEFAULT_VIEW_SETTINGS = {"layout": "side", "sort": "fh6"}


def clean_view_settings(value: Any) -> dict[str, str]:
    """一覧の配置・並べ替えのうち、決まった値の物だけを返す（無い・違う値の物は入れない）。"""
    result: dict[str, str] = {}
    if isinstance(value, dict):
        if value.get("layout") in VIEW_LAYOUTS:
            result["layout"] = value["layout"]
        if value.get("sort") in VIEW_SORTS:
            result["sort"] = value["sort"]
    return result
BINARY_PARTS = {"vector-stream": "vector_stream", "geometry-pack": "geometry_pack", "raster-pack": "raster_decal_pack"}


class VinylGroupServer:
    def __init__(self, *, save_root: Path | str | None, game_folder: Path | str | None,
                 gamedb_path: Path | str | None = None, language: str = "ja",
                 initial_group: str = "", view_settings: dict[str, Any] | None = None,
                 window_growth: int = 0, usage_cache_path: Path | str | None = None,
                 paint_root: Path | str | None = None) -> None:
        self._save_root = Path(save_root) if save_root else None
        # 車に貼って見るときの下地のペイントの場所（省けば保存のデータ。ZIP などを作業用のフォルダーで開くとき。2026-12-13）
        self._paint_root = Path(paint_root) if paint_root else None
        self._game_folder = Path(game_folder) if game_folder else None
        self._gamedb_path = Path(gamedb_path) if gamedb_path else None
        self._language = language if language in ("ja", "en") else "ja"
        self._initial_group = initial_group if catalog.is_group_folder_name(initial_group) else ""
        self._view_settings = clean_view_settings(view_settings)
        # 起動したときに窓の高さを足した分（覚えた配置が「下に横の一覧」のとき。CSS の px と同じ尺度）
        self._window_growth = max(0, int(window_growth or 0))
        self._token = secrets.token_urlsafe(18)
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._inputs: OrderedDict[tuple, dict[str, Any]] = OrderedDict()
        # 似ている候補（バイナルグループの C_group の大きさ・更新日時の組が同じ間は覚える）
        self._similar: tuple[tuple, dict[str, Any]] | None = None
        # 使っていそうなペイント（一覧を開いたときに裏で作り始める。結果は usage_cache_path に覚える。None なら覚えない）
        self._usage = UsageIndex(Path(usage_cache_path) if usage_cache_path else None, self._gamedb_path,
                                 game_folder=self._game_folder, language=self._language)

    # ---- 設定 ----
    @property
    def save_root(self) -> Path | None:
        return self._save_root

    @property
    def paint_root(self) -> Path | None:
        return self._paint_root

    @property
    def game_folder(self) -> Path | None:
        return self._game_folder

    def set_save_root(self, value: Path | str) -> None:
        with self._lock:
            self._save_root = catalog.resolve_save_root(value)
            self._paint_root = None  # 選び直した保存のデータの中のペイントを下地にする
            self._inputs.clear()

    def set_window_growth(self, value: int) -> None:
        self._window_growth = max(0, int(value or 0))

    @property
    def view_settings(self) -> dict[str, str]:
        return dict(self._view_settings)

    def set_view_settings(self, value: Any) -> dict[str, str]:
        """覚えた一覧の配置・並べ替えを替える（決まった値の物だけ）。ページを読み直したときに使う。"""
        with self._lock:
            self._view_settings.update(clean_view_settings(value))
            return dict(self._view_settings)

    @property
    def url(self) -> str:
        if self._server is None:
            raise RuntimeError("server is not started")
        port = self._server.server_address[1]
        query = f"?lang={self._language}"
        if self._initial_group:
            query += f"&group={self._initial_group}"
        return f"http://127.0.0.1:{port}/{self._token}/index.html{query}"

    # ---- 起動と終了 ----
    def start(self) -> str:
        if self._server is not None:
            return self.url
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):  # noqa: N802 - 標準の部品の決まった名前
                owner._handle(self)

            def log_message(self, _format, *_args):
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        server = self._server
        self._thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.1),
                                        name="lo4fh6-vinyl-group-viewer", daemon=True)
        self._thread.start()
        return self.url

    def close(self) -> None:
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    # ---- 返事 ----
    @staticmethod
    def _send(request: BaseHTTPRequestHandler, status: int, body: bytes, content_type: str) -> None:
        request.send_response(status)
        request.send_header("Content-Type", content_type)
        request.send_header("Content-Length", str(len(body)))
        request.send_header("Cache-Control", "no-store")
        request.send_header("X-Content-Type-Options", "nosniff")
        request.end_headers()
        try:
            request.wfile.write(body)
        except (BrokenPipeError, ConnectionError):
            pass

    def _send_json(self, request: BaseHTTPRequestHandler, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(request, status, body, CONTENT_TYPES[".json"])

    def _send_error(self, request: BaseHTTPRequestHandler, status: int, reason: str, message: str = "") -> None:
        self._send_json(request, {"ok": False, "reason": reason, "message": message}, status)

    def _send_file(self, request: BaseHTTPRequestHandler, root: Path, relative: str) -> None:
        parts = [part for part in relative.split("/") if part]
        if not parts or any(part in (".", "..") or "\\" in part or ":" in part for part in parts):
            self._send_error(request, 404, "not-found")
            return
        path = root.joinpath(*parts)
        content_type = CONTENT_TYPES.get(path.suffix.lower())
        try:
            inside = path.resolve().is_relative_to(root.resolve())
        except OSError:
            inside = False
        if content_type is None or not inside or not path.is_file():
            self._send_error(request, 404, "not-found")
            return
        self._send(request, 200, path.read_bytes(), content_type)

    def _handle(self, request: BaseHTTPRequestHandler) -> None:
        split = urlsplit(request.path)
        path = unquote(split.path)
        prefix = f"/{self._token}/"
        if not path.startswith(prefix):
            self._send_error(request, 404, "not-found")
            return
        relative = path[len(prefix):]
        try:
            if relative.startswith("api/"):
                self._handle_api(request, relative[4:], parse_qs(split.query))
            elif relative.startswith("shared/"):
                name = relative[len("shared/"):]
                if name in SHARED_FILES:
                    self._send_file(request, SHARED_ROOT, name)
                else:
                    self._send_error(request, 404, "not-found")
            else:
                self._send_file(request, PAGE_ROOT, relative or "index.html")
        except Exception as exc:  # noqa: BLE001 - 求め 1 つの失敗でサーバーを止めない
            self._send_error(request, 500, "internal", type(exc).__name__)

    def state(self) -> dict[str, Any]:
        root = self._save_root
        game_ready = False
        if self._game_folder is not None:
            from .render_input import content_root
            try:
                content_root(self._game_folder)
                game_ready = True
            except RenderInputError:
                game_ready = False
        return {
            "ok": True,
            "language": self._language,
            "save_root_ready": bool(root and root.is_dir()),
            "game_folder_ready": game_ready,
            "gamedb_ready": bool(self._gamedb_path and self._gamedb_path.is_file()),
            "initial_group": self._initial_group,
            # 覚えた一覧の配置・並べ替え（無い項目は、ページが既定の値を使う）
            "view_settings": dict(self._view_settings),
            "default_view_settings": dict(DEFAULT_VIEW_SETTINGS),
            "window_growth": self._window_growth,
        }

    def similar(self) -> dict[str, Any]:
        """似ている候補（各件の、一致の割合が 70% 以上の相手）。C_group が変わらない間は覚えた物を返す。"""
        root = self._save_root
        groups = catalog.list_groups(root) if root is not None and root.is_dir() else []
        folders = [root / group["id"] for group in groups] if root is not None else []
        key = tuple((group["id"], group["group_bytes"], group["modified"]) for group in groups)
        with self._lock:
            if self._similar is not None and self._similar[0] == key:
                return self._similar[1]
        pairs = similarity.similar_pairs(similarity.group_keys(folders))
        result = {"threshold": similarity.SIMILARITY_THRESHOLD,
                  "pairs": {name: items for name, items in pairs.items() if items}}
        with self._lock:
            self._similar = (key, result)
        return result

    def cars(self) -> list[dict[str, Any]]:
        """車に貼って見るときに選べる車と、その車の手元のペイント。"""
        from . import on_car
        from .usage import CarNames
        if self._game_folder is None or self._save_root is None:
            return []
        return on_car.list_cars(self._paint_root or self._save_root, self._game_folder,
                                CarNames(self._gamedb_path, self._game_folder, self._language))

    def livery_folder(self, name: str) -> Path | None:
        """使っていそうなペイントの名前から、保存のデータの Livery_* フォルダーを引く（決まった形の名前だけ）。"""
        from .usage import LIVERY_FILE_NAME, is_livery_folder_name
        root = self._save_root
        if root is None or not is_livery_folder_name(name):
            return None
        folder = root / name
        return folder if (folder / LIVERY_FILE_NAME).is_file() else None

    @property
    def usage(self) -> UsageIndex:
        return self._usage

    def _group_input(self, name: str) -> dict[str, Any]:
        """バイナルグループ 1 件の描画の入力。同じファイル（大きさ・更新日時が同じ）なら覚えた物を返す。"""
        root = self._save_root
        folder = catalog.group_folder(root, name) if root is not None else None
        if folder is None:
            raise RenderInputError("not-found", "バイナルグループが見つかりません")
        if self._game_folder is None:
            raise RenderInputError("game-folder", "FH6 のフォルダーが設定されていません")
        stat = (folder / "C_group").stat()
        key = (str(folder), stat.st_size, stat.st_mtime_ns)
        with self._lock:
            found = self._inputs.get(key)
            if found is not None:
                self._inputs.move_to_end(key)
                return found
        built = build_render_input(folder, self._game_folder, gamedb_path=self._gamedb_path)
        with self._lock:
            self._inputs[key] = built
            while len(self._inputs) > REMEMBERED_INPUTS:
                self._inputs.popitem(last=False)
        return built

    def _handle_api(self, request: BaseHTTPRequestHandler, relative: str, _query: dict[str, list[str]]) -> None:
        parts = [part for part in relative.split("/") if part]
        if parts == ["state"]:
            self._send_json(request, self.state())
            return
        if parts == ["groups"]:
            root = self._save_root
            groups = catalog.list_groups(root) if root is not None and root.is_dir() else []
            if groups:
                self._usage.ensure(root, [root / group["id"] for group in groups])
            import creator_sns
            links = {"links": creator_sns.load(), "groups": creator_sns.load_groups()}
            self._send_json(request, {"ok": True, "groups": groups, "creator_sns": links})
            return
        if parts == ["similar"]:
            self._send_json(request, {"ok": True, **self.similar()})
            return
        if parts == ["cars"]:
            self._send_json(request, {"ok": True, "cars": self.cars()})
            return
        if parts == ["usage"]:
            self._send_json(request, {"ok": True, **self._usage.status()})
            return
        if len(parts) == 2 and parts[0] == "usage":
            if not catalog.is_group_folder_name(parts[1]):
                self._send_error(request, 404, "not-found")
                return
            self._send_json(request, {"ok": True, **self._usage.results_for(parts[1])})
            return
        if len(parts) == 2 and parts[0] == "thumb":
            root = self._save_root
            folder = catalog.group_folder(root, parts[1]) if root is not None else None
            thumbnail = folder / catalog.THUMBNAIL_FILE_NAME if folder is not None else None
            if thumbnail is None or not thumbnail.is_file():
                self._send_error(request, 404, "not-found")
                return
            self._send(request, 200, thumbnail.read_bytes(), "image/webp")
            return
        if len(parts) in (2, 3) and parts[0] == "group":
            try:
                built = self._group_input(parts[1])
            except RenderInputError as exc:
                self._send_error(request, 404 if exc.reason == "not-found" else 422, exc.reason, str(exc))
                return
            if len(parts) == 2:
                self._send_json(request, {"ok": True, **built["manifest"]})
                return
            attribute = BINARY_PARTS.get(parts[2])
            payload = built.get(attribute) if attribute else None
            if not isinstance(payload, bytes):
                self._send_error(request, 404, "not-found")
                return
            self._send(request, 200, payload, "application/octet-stream")
            return
        self._send_error(request, 404, "not-found")
