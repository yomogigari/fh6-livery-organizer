"""2 つのペイントを 1 つの窓に並べて 3D で比べる（2026-12-05）。

Organizer の比較の画面から liveryorganizerpreviewforfh6://compare?manifest=…&record=…&record=… で開く。
左右それぞれに今の表示のページを入れ、視点だけを合わせる（compare.js）。
"""
from __future__ import annotations

import threading
import traceback
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from organizer_preview_handoff import URI_SCHEME

URI_HOST = "compare"
TITLE_BAR = 36
WINDOW_KEY = "compare_window"  # 窓の大きさと位置を覚える設定の名前（ふだんの窓とは別）
MIN_SIZE = (960, 360)
TITLES = {"ja": "ペイントを並べて比べる", "en": "Compare paints side by side"}


def requested_records(argv: list[str]) -> tuple[Path, list[str]] | None:
    """起動の引数が並べて比べる依頼なら、(目録, 記録の番号 2 つ)。違えば None。"""
    for index, value in enumerate(argv):
        uri = argv[index + 1] if value == "--uri" and index + 1 < len(argv) else value[6:] if value.startswith("--uri=") else ""
        if uri.casefold().startswith(f"{URI_SCHEME}://{URI_HOST}?"):
            query = parse_qs(urlsplit(uri).query)
            records = query.get("record") or []
            if len(query.get("manifest") or []) != 1 or len(records) != 2:
                raise ValueError("Compare URI requires one manifest and two record values.")
            return Path(query["manifest"][0]), records
    return None


def compare_page_url(urls: list[str]) -> str:
    """左右のページの URL から、並べるページ（左のページと同じサーバーの compare.html）の URL を作る。"""
    left, right = (f"{url}{'&' if '?' in url else '?'}side-by-side=1" for url in urls)
    parts = urlsplit(left)
    return urlunsplit(parts._replace(path=parts.path.rpartition("/")[0] + "/compare.html", query=urlencode({"left": left, "right": right})))


def prepare(bridge: Any, manifest: Path, records: list[str], servers: list[Any], status: Any = None) -> str:
    """2 件を準備してサーバーを立て（servers に足す）、並べるページの URL を返す。"""
    urls = []
    for number, record in enumerate(records, 1):
        job = bridge._forwarded_standalone_job(["--manifest-json", str(manifest), "--record-id", record])
        request, output_dir = job["request"], job["output_dir"]
        bridge._start_background_warm(request.get("game_folder"))
        bridge._write_gpu_livery_runtime_selection(output_dir, bridge._gpu_livery_runtime_selection())
        if status is not None:
            status(f"{number} / {len(records)}")
        root = bridge._prepare_for_viewer(request, output_dir, job["vinyl_cache_root"], rebuild=False, hide_subprocess_window=True)
        server, url = bridge._configure_server(output_dir, request, root)
        servers.append(server)
        urls.append(url)
    return compare_page_url(urls)


def side_by_side_geometry(geometry: dict[str, int]) -> dict[str, int]:
    """ふだんの窓の幅のまま、片側が 4:3 になる高さにする（上下の余白を減らす）。縦の真ん中は変えない。"""
    height = geometry["width"] // 2 * 3 // 4 + TITLE_BAR
    result = {**geometry, "height": height}
    if "y" in geometry:
        result["y"] = geometry["y"] + max(geometry["height"] - height, 0) // 2
    return result


def window_geometry(bridge: Any, settings: dict[str, Any]) -> dict[str, int]:
    """前に閉じたときの大きさと位置。まだ無ければ、ふだんの窓から決める。"""
    if isinstance(settings.get(WINDOW_KEY), dict):
        return bridge._viewer_window_geometry(settings, WINDOW_KEY, MIN_SIZE)
    return side_by_side_geometry(bridge._viewer_window_geometry(settings))


def launch(bridge: Any, manifest: Path, records: list[str]) -> int:
    import webview  # type: ignore
    from viewer_app_icon import start_options as icon_options
    bridge._VIEWER_WINDOW_PREFERENCES = True
    title = TITLES["en" if bridge._viewer_language() == "en" else "ja"]
    servers: list[Any] = []
    closed = threading.Event()
    failed = threading.Event()
    geometry = window_geometry(bridge, bridge.load_shared_settings(bridge._settings_path()) or {})
    window = webview.create_window(f"{title} - Livery Viewer for FH6", html=bridge._loading_html({"title": title}),
                                   min_size=MIN_SIZE, **geometry)
    window.events.closed += closed.set
    window.events.closing += lambda: bridge._remember_viewer_window(window, WINDOW_KEY, MIN_SIZE)

    def worker() -> None:
        try:
            url = prepare(bridge, manifest, records, servers, lambda text: bridge._set_window_status(window, text))
            if not closed.is_set():
                window.load_url(url)
        except Exception as exc:  # noqa: BLE001  窓に理由を出す
            failed.set()
            bridge._append_bridge_log(f"compare: ERROR: {exc}\n{traceback.format_exc()}")
            if not closed.is_set():
                window.load_html(bridge._error_html(str(exc)))

    try:
        webview.start(worker, gui="edgechromium", debug=False, **bridge._webview_start_options(), **icon_options(webview.start))
    finally:
        for server in servers:
            server.close()
    return 1 if failed.is_set() else 0
