# /// script
# requires-python = ">=3.12"
# dependencies = ["Pillow>=10,<13", "numpy>=1.26,<3", "pywebview>=5.4,<7"]
# ///
"""バイナルグループを見る道具の入口（Viewer の役割 `vinyl-groups`）。

保存のデータの `LayerGroup_*`（バイナルグループ）を一覧にし、選んだ 1 件を平らな絵として描く。
描き方はペイントの模様と同じ（`vinyl_groups` と、ページ `tools/vinyl-group-viewer`）。車に貼る 3D の表示は無い。

使い方：
    python vinyl_group_viewer.py [--save-root <ContainersRoot>] [--game-folder <FH6 のフォルダー>]
                                 [--group <LayerGroup_* のフォルダー・名前>] [--database <GameDB>]
                                 [--language ja|en] [--serve-only]

- 引数を省くと、Viewer の設定画面と同じ設定（共通の設定・viewer-gui.json）から場所を決める。
- 一覧の配置と並べ替えは、共通の設定の `apps.viewer` の `vinyl_group_layout`・`vinyl_group_sort` に覚える
  （ページで替えたときに書く。共通の設定に書くのはこの 2 つだけ）。
- 「下に横の一覧」のときは、窓の高さを横の一覧の分だけ足す（`vinyl_groups/window_fit.py`。窓の大きさは覚えない）。
- `--group` を渡すと、その 1 件を開いた状態で始める。
- `--serve-only` は窓を出さず、ローカルのサーバーだけを立てて URL を 1 行（JSON）で出す（確かめ・撮影用）。
  止められるまで動き続ける。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path
from typing import Any

from vinyl_groups import catalog
from vinyl_groups import window_fit
from vinyl_groups.server import VinylGroupServer, clean_view_settings
from vinyl_groups.usage import default_cache_path as default_usage_cache_path

WINDOW_TITLES = {"ja": "バイナルグループ - Livery Viewer for FH6", "en": "Vinyl Groups - Livery Viewer for FH6"}
DEFAULT_WINDOW_SIZE = (1500, 940)
FOLDER_DIALOG_TITLES = {"ja": "保存データのフォルダー（ContainersRoot）", "en": "Save data folder (ContainersRoot)"}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FH6 のバイナルグループを平らな絵として見る")
    parser.add_argument("--save-root", default="")
    parser.add_argument("--game-folder", default="")
    parser.add_argument("--group", default="")
    # 車に貼って見るときの下地のペイントを探す場所（--group で作業用のフォルダーの 1 件を開くとき。2026-12-13）
    parser.add_argument("--paint-root", default="")
    parser.add_argument("--database", default="")
    parser.add_argument("--language", default="", choices=("", "ja", "en"))
    parser.add_argument("--serve-only", action="store_true")
    return parser.parse_args(argv)


VIEW_SETTING_KEYS = {"layout": "vinyl_group_layout", "sort": "vinyl_group_sort"}


def _suite_settings() -> dict[str, Any]:
    """共通の設定（言語・場所・一覧の配置と並べ替え）。読めなければ空。ここでは読むだけ。"""
    try:
        from lo4fh6_desktop_suite.settings import load_settings
        data = load_settings()
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def stored_view_settings(suite: dict[str, Any]) -> dict[str, str]:
    """共通の設定の apps.viewer から、覚えた一覧の配置・並べ替えを読む。"""
    apps = suite.get("apps") if isinstance(suite.get("apps"), dict) else {}
    viewer = apps.get("viewer") if isinstance(apps.get("viewer"), dict) else {}
    return clean_view_settings({name: viewer.get(key) for name, key in VIEW_SETTING_KEYS.items()})


def save_view_settings(value: Any, *, path: Path | None = None) -> dict[str, str]:
    """一覧の配置・並べ替えを共通の設定の apps.viewer に書く（決まった値の物だけ。ほかの設定は残す）。"""
    cleaned = clean_view_settings(value)
    if cleaned:
        from lo4fh6_desktop_suite.settings import update_settings
        update_settings({"apps": {"viewer": {VIEW_SETTING_KEYS[name]: item for name, item in cleaned.items()}}},
                        path=path)
    return cleaned


def resolve_inputs(args: argparse.Namespace) -> dict[str, Any]:
    """引数と設定から、保存のデータ・FH6 のフォルダー・GameDB・言語・最初に開く 1 件を決める。"""
    suite = _suite_settings()
    paths = suite.get("paths") if isinstance(suite.get("paths"), dict) else {}
    ui = suite.get("ui") if isinstance(suite.get("ui"), dict) else {}
    language = args.language or (ui.get("language") if ui.get("language") in ("ja", "en") else "ja")

    initial_group = ""
    save_root: Path | None = None
    if args.group:
        group = Path(args.group)
        if (group / catalog.GROUP_FILE_NAME).is_file():
            save_root = group.parent
            initial_group = group.name
        elif catalog.is_group_folder_name(args.group):
            initial_group = args.group
    if save_root is None:
        for candidate in (args.save_root, paths.get("save_folder"), paths.get("livery_folder")):
            if candidate and Path(candidate).expanduser().exists():
                save_root = catalog.resolve_save_root(candidate)
                break
    if save_root is None:
        found = catalog.default_save_roots()
        save_root = found[0] if found else None

    game_folder: Path | None = None
    for candidate in (args.game_folder, paths.get("game_folder"),
                      r"C:\XboxGames\Forza Horizon 6\Content", r"C:\XboxGames\Forza Horizon 6"):
        if candidate and Path(candidate).expanduser().exists():
            game_folder = Path(candidate).expanduser()
            break

    database: Path | None = Path(args.database) if args.database else None
    if database is None:
        try:
            from organizer_preview_database import resolve_database_path
            resolution = resolve_database_path()
            database = Path(resolution.path) if resolution is not None else None
        except (ValueError, OSError):
            database = None
    paint_root: Path | None = None
    if args.paint_root and Path(args.paint_root).expanduser().is_dir():
        paint_root = catalog.resolve_save_root(args.paint_root)
    return {"save_root": save_root, "game_folder": game_folder, "database": database,
            "language": language, "initial_group": initial_group, "view_settings": stored_view_settings(suite),
            "paint_root": paint_root}


class VinylGroupJsApi:
    """ページから呼ぶ処理（画像の保存・保存のデータのフォルダーの選び直し）。"""

    def __init__(self, server: VinylGroupServer, language: str, *, window_growth: int = 0) -> None:
        from tools.livery.native_image_export import NativeImageExport
        self._server = server
        self._language = language
        self._image_exports = NativeImageExport()
        # pywebview は js_api の公開の名前をたどるので、窓は名前の先頭に _ を付けて持つ（設定画面の LauncherApi と同じ）
        self._window: Any = None
        self._window_title = WINDOW_TITLES.get(language, WINDOW_TITLES["ja"])
        self._window_lock = threading.Lock()
        self._growth = window_fit.Growth(amount=max(0, int(window_growth)),
                                         height_after=DEFAULT_WINDOW_SIZE[1] + max(0, int(window_growth)))

    def _window_state(self) -> dict[str, Any] | None:
        window = self._window
        if window is None:
            return None
        metrics = window_fit.window_metrics(self._window_title)
        return {"window": window, "x": int(window.x), "y": int(window.y), "width": int(window.width),
                "height": int(window.height), "work": metrics["work"] if metrics else None,
                "maximized": bool(metrics and metrics["maximized"])}

    def _apply(self, current: dict[str, Any], plan: dict[str, Any]) -> None:
        window = current["window"]
        grow = plan["resize"] is not None and plan["resize"][1] > current["height"]
        # 伸ばすときは先に上へ動かし、縮めるときは先に縮める（画面の外に一時でも出さない）
        steps = [("move", plan["move"]), ("resize", plan["resize"])] if grow else [("resize", plan["resize"]), ("move", plan["move"])]
        for name, value in steps:
            if value is not None:
                getattr(window, name)(*value)

    def fit_strip_window(self, strip_height: Any) -> dict[str, Any]:
        """「下に横の一覧」のとき、窓の高さを横の一覧の高さ（CSS の px）だけ足す。足した高さを返す（ページが上の段から引く）。"""
        try:
            target = int(round(float(strip_height)))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "invalid", "growth": self._growth.amount}
        if not 0 <= target <= 4000:
            return {"ok": False, "reason": "invalid", "growth": self._growth.amount}
        with self._window_lock:
            try:
                current = self._window_state()
                if current is None:
                    return {"ok": False, "reason": "no-window", "growth": 0}
                plan = window_fit.plan_grow(x=current["x"], y=current["y"], width=current["width"],
                                            height=current["height"], work=current["work"], growth=self._growth,
                                            target=target, maximized=current["maximized"])
                self._apply(current, plan)
            except Exception as exc:  # noqa: BLE001  変えられなければ今の大きさのまま（ページを縦に送る）
                return {"ok": False, "reason": "resize-failed", "detail": type(exc).__name__, "growth": self._growth.amount}
            self._growth = plan["growth"]
            return {"ok": True, "reason": plan["reason"], "growth": self._growth.amount}

    def restore_strip_window(self) -> dict[str, Any]:
        """「左に縦の一覧」に戻したとき、足した分を戻す（手で大きさを変えていたら、その大きさのまま）。"""
        with self._window_lock:
            try:
                current = self._window_state()
                if current is None:
                    self._growth = window_fit.Growth()
                    return {"ok": False, "reason": "no-window", "growth": 0}
                plan = window_fit.plan_restore(x=current["x"], y=current["y"], width=current["width"],
                                               height=current["height"], work=current["work"], growth=self._growth,
                                               maximized=current["maximized"])
                self._apply(current, plan)
            except Exception as exc:  # noqa: BLE001
                self._growth = window_fit.Growth()
                return {"ok": False, "reason": "resize-failed", "detail": type(exc).__name__, "growth": 0}
            self._growth = plan["growth"]
            return {"ok": True, "reason": plan["reason"], "growth": 0}

    def begin_image_save(self, name: str, fmt: str, language: str = "ja") -> dict[str, Any]:
        return self._image_exports.begin(name, fmt, language)

    def append_image_save(self, token: str, data_b64: str) -> dict[str, Any]:
        return self._image_exports.append(token, data_b64)

    def finish_image_save(self, token: str, expected_bytes: int) -> dict[str, Any]:
        return self._image_exports.finish(token, expected_bytes)

    def abort_image_save(self, token: str) -> dict[str, Any]:
        return self._image_exports.abort(token)

    def save_view_settings(self, value: Any) -> dict[str, Any]:
        """ページで替えた一覧の配置・並べ替えを覚える（共通の設定と、この起動のサーバー）。"""
        cleaned = clean_view_settings(value)
        if not cleaned:
            return {"ok": False, "reason": "invalid"}
        self._server.set_view_settings(cleaned)
        try:
            save_view_settings(cleaned)
        except (OSError, ValueError, TypeError) as exc:
            return {"ok": False, "reason": "write-failed", "detail": type(exc).__name__}
        return {"ok": True, "view_settings": cleaned}

    def move_in_fh6(self, group_id: Any) -> dict[str, Any]:
        """選んだバイナルグループの、FH6 の「マイバイナルグループ」の位置への移動を Navigator Bridge に頼む。

        位置と件数は今の保存のデータの一覧から決め直す。キーを送るのは Bridge（連携の登録が要る）。
        """
        from vinyl_groups.bridge_request import request_move
        try:
            return request_move(self._server.save_root, str(group_id or ""))
        except Exception as exc:  # noqa: BLE001 - 失敗はページに返す
            return {"ok": False, "target": 0, "position": "", "reason": "launch-failed", "detail": type(exc).__name__}

    def open_creator_sns(self, name: Any) -> bool:
        """登録済みの作成者のリンクをブラウザーで開く。ページからは作成者名だけを受け取り、URL は受けない。"""
        import webbrowser

        import creator_sns
        link = creator_sns.find(str(name or ""), creator_sns.load(), creator_sns.load_groups())
        return bool(link) and webbrowser.open_new_tab(link["url"])

    def choose_save_root(self, language: str = "ja") -> dict[str, Any]:
        """保存のデータのフォルダーを選び直す。選んだ場所はこの起動の間だけ使う（設定には書かない）。"""
        try:
            from viewer_gui import _windows_folder_dialog
            current = self._server.save_root
            title = FOLDER_DIALOG_TITLES.get(language, FOLDER_DIALOG_TITLES["ja"])
            chosen = _windows_folder_dialog(title, str(current) if current else "")
        except Exception as exc:  # noqa: BLE001 - ダイアログの失敗はページに返す
            return {"ok": False, "reason": "dialog-failed", "detail": type(exc).__name__}
        if not chosen:
            return {"ok": False, "cancelled": True}
        self._server.set_save_root(chosen)
        return {"ok": True}

    def open_livery_in_viewer(self, name: str) -> dict[str, Any]:
        """使っていそうなペイント（保存のデータの Livery_*）を「プレビュー」する（3D の Viewer で開く。設定画面の「開く」と同じ起動）。"""
        folder = self._server.livery_folder(str(name or ""))
        if folder is None:
            return {"ok": False, "reason": "not-found"}
        return open_livery_in_viewer(folder, self._server.game_folder)

    def show_group_on_car(self, group_id: Any, car_id: Any, base_id: Any, options: Any) -> dict[str, Any]:
        return show_group_on_car(self._server, group_id, car_id, base_id, options)


def show_group_on_car(server: VinylGroupServer, group_id: Any, car_id: Any, base_id: Any, options: Any) -> dict[str, Any]:
    """バイナルグループを車に貼った仮のペイントを作り、3D の Viewer で開く（開いている窓があれば入れ替わる）。"""
    from vinyl_groups import on_car
    root, game = server.save_root, server.game_folder
    group = catalog.group_folder(root, str(group_id or "")) if root is not None else None
    if group is None or game is None:
        return {"ok": False, "reason": "not-found"}
    try:
        folder = on_car.build(server.paint_root or root, game, group, car_id, base_id, options)
    except on_car.OnCarError as exc:
        return {"ok": False, "reason": exc.reason}
    except Exception as exc:  # noqa: BLE001 - 失敗の理由はページに返す
        return {"ok": False, "reason": "open-failed", "detail": type(exc).__name__}
    return open_livery_in_viewer(folder, game)


def open_livery_in_viewer(folder: Path, game_folder: Path | None, *, popen: Any = None) -> dict[str, Any]:
    """ペイントのフォルダーを、設定画面の「開く」（`viewer_gui.LauncherApi.open_preview`）と同じ命令で別のプロセスに開く。

    出力の場所は設定画面と同じ設定（共通の設定・viewer-gui.json・既定）から決め、GameSave・FH6 の中なら開かない。
    設定（最後に開いたペイントなど）は書かない。
    """
    import subprocess
    import viewer_gui
    try:
        source, car_id = viewer_gui.validate_livery_source(folder)
        config = viewer_gui.load_config()
        game = viewer_gui.validate_game_folder(game_folder or config["game_folder"])
        problem = viewer_gui.output_root_problem(config["output_root"], source, game)
        if problem:
            return {"ok": False, "reason": "output-root", "detail": problem}
        output = Path(config["output_root"]).expanduser().resolve()
        output.mkdir(parents=True, exist_ok=True)
        command = viewer_gui.preview_command(source, game, output, car_id, viewer_gui.viewer_wheel_source())
        log = viewer_gui.log_path()
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8", errors="replace") as handle:
            (popen or subprocess.Popen)(command, cwd=str(viewer_gui.ROOT), stdout=handle, stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace", env=viewer_gui._child_env(),
                                        creationflags=viewer_gui._creationflags())
    except viewer_gui.LauncherInputError as exc:
        return {"ok": False, "reason": "invalid-input", "detail": exc.reason}
    except Exception as exc:  # noqa: BLE001 - 起動の失敗はページに返す
        return {"ok": False, "reason": "open-failed", "detail": type(exc).__name__}
    return {"ok": True, "car_id": car_id}


def _serve_only(server: VinylGroupServer) -> int:
    url = server.start()
    print(json.dumps({"vinyl_group_viewer_url": url}), flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    server.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    inputs = resolve_inputs(args)
    server = VinylGroupServer(save_root=inputs["save_root"], game_folder=inputs["game_folder"],
                              gamedb_path=inputs["database"], language=inputs["language"],
                              initial_group=inputs["initial_group"], view_settings=inputs["view_settings"],
                              usage_cache_path=default_usage_cache_path(), paint_root=inputs.get("paint_root"))
    if args.serve_only:
        return _serve_only(server)
    try:
        import webview  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"pywebview is required for the vinyl group viewer: {exc}")
    # 覚えた配置が「下に横の一覧」なら、横の一覧の分を足した高さで窓を作る（主の画面の作業領域に収まる範囲。正しい高さは、
    # 開いた後にページが横の一覧を測って直す）
    work_height = 0
    if inputs["view_settings"].get("layout") == "fh6":
        try:
            from viewer_gui import _work_area_logical
            work_height = _work_area_logical()[1]
        except Exception:  # noqa: BLE001
            work_height = 0
    width, _default_height = DEFAULT_WINDOW_SIZE
    height, growth = window_fit.startup_height(DEFAULT_WINDOW_SIZE[1], work_height,
                                               inputs["view_settings"].get("layout", ""))
    server.set_window_growth(growth)
    url = server.start()
    api = VinylGroupJsApi(server, inputs["language"], window_growth=growth)
    window = webview.create_window(WINDOW_TITLES.get(inputs["language"], WINDOW_TITLES["ja"]), url=url, js_api=api,
                                   width=width, height=height, min_size=(960, 600), text_select=True)
    api._window = window
    from viewer_app_icon import start_options as icon_options
    try:
        # 保存先は起動ごとに新しい物（ページは小さく、作り置きを残す必要が無い。3D の Viewer の保存先とは分ける）
        webview.start(gui="edgechromium", debug=False, private_mode=True, **icon_options(webview.start))
    finally:
        server.close()
    return 0


def run_as_program() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    raise SystemExit(main())
