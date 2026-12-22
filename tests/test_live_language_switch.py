"""言語を変えると、起動し直さずにその場で画面の言葉が変わることの試験（Organizer・Navigator Bridge）。

窓は出しません。メインウィンドウは withdraw したまま組み立て、小さな窓は表に出す処理（deiconify など）を
何もしない物に差し替えます。設定のファイルは一時の場所だけを使います。
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_SOURCE = ROOT / "src" / "organizer" / "livery-organizer-for-fh6.py"
BRIDGE_SOURCE = ROOT / "src" / "navigator_bridge" / "navigator-bridge-for-fh6.py"


def load_module(name: str, path: Path):
    folder = str(path.parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


organizer = load_module("livery_organizer_live_language_test", ORGANIZER_SOURCE)
bridge = load_module("navigator_bridge_live_language_test", BRIDGE_SOURCE)
tk = organizer.tk


def widget_texts(widget) -> list[str]:
    """部品の木から、表に出る文（text・LabelFrame の見出し）を集めます。"""
    texts: list[str] = []
    stack = [widget]
    while stack:
        item = stack.pop()
        stack.extend(item.winfo_children())
        try:
            value = str(item.cget("text"))
        except Exception:
            continue
        if value:
            texts.append(value)
    return texts


def tk_available() -> bool:
    if tk is None:
        return False
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HIDE_TOPLEVELS = (
    mock.patch.object(tk.Toplevel, "deiconify", lambda self: None) if tk is not None else None,
    mock.patch.object(tk.Toplevel, "lift", lambda self, *a: None) if tk is not None else None,
    mock.patch.object(tk.Toplevel, "focus_force", lambda self: None) if tk is not None else None,
)


@unittest.skipUnless(tk_available(), "Tk が使えない環境")
class OrganizerLiveLanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.settings_file = tmp / "settings.json"
        self.settings_file.write_text("{}", encoding="utf-8")
        self.save_root = tmp / "save"
        self.save_root.mkdir()
        self.saved_settings: list[dict] = []
        self.suite_saved: list[str] = []
        patches = [
            mock.patch.object(organizer, "settings_path", return_value=self.settings_file),
            mock.patch.object(organizer, "load_settings", return_value={"language": "ja", "save_root": str(self.save_root),
                                                                       "game_root": "", "output_root": str(tmp / "out")}),
            mock.patch.object(organizer, "save_settings", side_effect=lambda s: self.saved_settings.append(dict(s))),
            mock.patch.object(organizer, "load_suite_preferences", return_value={"writable": True, "exists": True, "ui": {}, "paths": {}}),
            mock.patch.object(organizer, "save_suite_preferences",
                              side_effect=lambda language, *_a: self.suite_saved.append(language)),
            mock.patch.object(organizer, "default_roots", return_value=[]),
            mock.patch.object(organizer, "default_game_roots", return_value=[]),
            mock.patch.dict(organizer.os.environ, {}, clear=False),
        ]
        patches.extend(p for p in HIDE_TOPLEVELS if p is not None)
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        organizer.os.environ.pop("FH6_ORGANIZER_LANG", None)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self._destroy_root)
        self.app = organizer.App(self.root)
        self.root.update_idletasks()

    def _destroy_root(self) -> None:
        try:
            self.root.destroy()
        except Exception:
            pass
        organizer.set_language("ja")
        self.tmp.cleanup()

    def choose(self, label: str) -> None:
        self.app.language_var.set(label)
        self.app._on_language_selected()
        self.root.update_idletasks()

    def test_excel_export_option_defaults_off_and_is_saved(self) -> None:
        # 「Excel（.xlsx）も作る」：既定は切。メインウィンドウに並び、入にすると設定に保存する（窓は出さない）
        self.assertIs(self.app.excel_var.get(), False)
        self.assertIs(self.app.current_settings()[organizer.EXPORT_EXCEL_SETTINGS_KEY], False)
        self.assertIn(organizer.tr("option.export_excel"), widget_texts(self.app.master))
        self.app.excel_var.set(True)
        self.assertIs(self.app.current_settings()[organizer.EXPORT_EXCEL_SETTINGS_KEY], True)
        self.app._save_settings_now()
        self.assertTrue(self.saved_settings)
        self.assertIs(self.saved_settings[-1][organizer.EXPORT_EXCEL_SETTINGS_KEY], True)
        # 保存した値で開き直すと、入のまま
        with mock.patch.object(organizer, "load_settings", return_value={
                "language": "ja", "save_root": str(self.save_root), "game_root": "",
                organizer.EXPORT_EXCEL_SETTINGS_KEY: True}):
            second = tk.Toplevel(self.root)
            second.withdraw()
            try:
                app = organizer.App(second)
                self.assertIs(app.excel_var.get(), True)
            finally:
                second.destroy()

    def test_report_changes_notice_shows_only_when_needed(self) -> None:
        notice = self.app._report_notice
        self.assertEqual(notice.winfo_manager(), "")
        self.app._report_changes = (3, 0)
        self.app._show_report_changes()
        self.assertEqual(notice.winfo_manager(), "pack")
        self.assertIn("新しいペイントが 3 件", notice.cget("text"))
        self.choose("English")
        self.assertIn("New paints: 3", self.app._report_notice.cget("text"))
        self.app._report_changes = None
        self.app._show_report_changes()
        self.assertEqual(self.app._report_notice.winfo_manager(), "")

    def test_main_widgets_switch_between_english_and_japanese(self) -> None:
        texts = widget_texts(self.app._main_frame)
        ja_scan = organizer.translate("ja", "button.scan")
        en_scan = organizer.translate("en", "button.scan")
        self.assertNotEqual(ja_scan, en_scan)
        self.assertIn(ja_scan, texts)

        with mock.patch.object(organizer.messagebox, "showinfo") as info:
            self.choose("English")
        info.assert_not_called()  # 「次回起動時に反映」の知らせはもう出さない
        self.assertEqual(organizer.get_language(), "en")
        texts = widget_texts(self.app._main_frame)
        for key in ("button.scan", "button.quick_start", "button.support_info", "language.label",
                    "language.note", "option.embed_thumbnails", "preflight.title", "safety.title",
                    "path.save_root", "button.browse"):
            with self.subTest(key=key):
                self.assertIn(organizer.translate("en", key), texts)
                self.assertNotIn(organizer.translate("ja", key), texts)
        # 共有の設定と settings.json に保存する決まりは今までどおり
        self.assertEqual(self.suite_saved[-1], "en")
        self.assertEqual(self.saved_settings[-1]["language"], "en")
        # 古い部品は残っていない（メインウィンドウの子は、作り直した枠 1 つだけ）
        frames = [child for child in self.root.winfo_children() if child.winfo_class() == "TFrame"]
        self.assertEqual(frames, [self.app._main_frame])

        self.choose("日本語")
        self.assertEqual(organizer.get_language(), "ja")
        texts = widget_texts(self.app._main_frame)
        self.assertIn(ja_scan, texts)
        self.assertNotIn(en_scan, texts)
        self.assertIn(organizer.translate("ja", "language.note"), texts)

    def test_note_no_longer_says_next_launch(self) -> None:
        for language in ("ja", "en"):
            for key in ("language.note", "language.saved", "language.applied", "language.deferred"):
                text = organizer.translate(language, key, language="English")
                self.assertNotIn("次回起動", text)
                self.assertNotIn("next time", text.lower())
                self.assertNotEqual(text, key)

    def test_entered_values_and_log_are_kept(self) -> None:
        self.app.root_var.set(r"D:\paints")
        self.app.game_root_var.set(r"E:\Games\FH6")
        self.app.out_var.set(r"D:\out")
        self.app.copy_var.set(False)
        self.app.analysis_var.set(True)
        self.app.log("before-switch marker 123")
        self.choose("English")
        self.assertEqual(self.app.root_var.get(), r"D:\paints")
        self.assertEqual(self.app.game_root_var.get(), r"E:\Games\FH6")
        self.assertEqual(self.app.out_var.get(), r"D:\out")
        self.assertFalse(self.app.copy_var.get())
        self.assertTrue(self.app.analysis_var.get())
        log = self.app.status.get("1.0", "end")
        self.assertIn("before-switch marker 123", log)
        self.assertIn(organizer.translate("en", "language.applied", language="English"), log)
        # 新しい入力欄が、同じ変数を指している
        entries = []
        stack = [self.app._main_frame]
        while stack:
            item = stack.pop()
            stack.extend(item.winfo_children())
            if item.winfo_class() == "TEntry":
                entries.append(item.get())
        self.assertIn(r"D:\paints", entries)
        self.assertIn(r"D:\out", entries)

    def test_scan_running_defers_until_done(self) -> None:
        self.app._scan_running = True
        self.app.scan_btn.configure(state="disabled")
        old_frame = self.app._main_frame
        self.choose("English")
        # 作成の途中では画面もレポートの言語も変えない（設定は保存する）
        self.assertEqual(organizer.get_language(), "ja")
        self.assertIs(self.app._main_frame, old_frame)
        self.assertEqual(self.app._pending_language, "en")
        self.assertEqual(self.suite_saved[-1], "en")
        self.assertIn(organizer.translate("en", "language.deferred"), self.app.status.get("1.0", "end"))
        self.assertEqual(str(self.app.scan_btn.cget("state")), "disabled")
        # 作成の失敗（または完了）で、反映する
        with mock.patch.object(organizer.messagebox, "showerror"):
            self.app.failed(RuntimeError("test"))
        self.assertEqual(organizer.get_language(), "en")
        self.assertIsNot(self.app._main_frame, old_frame)
        self.assertIsNone(self.app._pending_language)
        self.assertIn(organizer.translate("en", "button.scan"), widget_texts(self.app._main_frame))

    def test_vehicle_update_and_integration_also_defer(self) -> None:
        self.app._vehicle_metadata_update_running = True
        self.choose("English")
        self.assertEqual(organizer.get_language(), "ja")
        self.app._set_vehicle_metadata_update_idle()
        self.root.update()
        self.assertEqual(organizer.get_language(), "en")

        self.app._integration_running = True
        self.choose("日本語")
        self.assertEqual(organizer.get_language(), "en")
        self.app._integration_running = False
        self.app._apply_pending_language()
        self.assertEqual(organizer.get_language(), "ja")

    def test_open_child_windows_are_reopened_in_new_language(self) -> None:
        self.app.show_quick_start_guide()
        self.app.show_support_info()
        old_quick = self.app._quick_start_window
        old_support = self.app._support_window
        self.choose("English")
        self.assertFalse(old_quick.winfo_exists())
        self.assertFalse(old_support.winfo_exists())
        quick = self.app._quick_start_window
        support = self.app._support_window
        self.assertTrue(quick.winfo_exists())
        self.assertTrue(support.winfo_exists())
        self.assertIn(organizer.translate("en", "quick.heading"), widget_texts(quick))
        self.assertIn(organizer.translate("en", "support.title"), widget_texts(support))
        self.assertIn(organizer.translate("en", "quick.title"), quick.title())

    def test_creator_link_candidates_can_be_linked(self) -> None:
        """作成者のまとめの候補（画面の名前・中身が近い）を選んで、結び付けられること。"""
        import time as _time
        overview = {
            "creators": [{"name": "OldName", "count": 2, "representative": "OldName"},
                         {"name": "NewName", "count": 1, "representative": "NewName"}],
            "links": [],
            "screen_candidates": [{"names": ("OldName", "ScreenName"), "count": 2,
                                   "last_seen": "2026-12-02T21:00:00", "screen_known": False}],
            "candidates": [{"names": ("OldName", "NewName"), "score": 0.9, "pairs": 1,
                            "examples": [("A", "B")]}],
        }
        linked: list = []
        with mock.patch.object(organizer, "scan_liveries", return_value=([argparse.Namespace(creator="OldName")], [], {})),                 mock.patch.object(organizer, "_save_authorship_audit_cache"),                 mock.patch.object(organizer, "creator_links_overview", return_value=overview),                 mock.patch.object(self.app, "_set_creator_links",
                                  side_effect=lambda groups, _message: linked.append(groups)):
            self.app.show_creator_links_dialog()
            win = self.app._creator_links_window
            button_text = organizer.tr("creator_links.link_candidate")
            deadline = _time.monotonic() + 10
            button = None
            while _time.monotonic() < deadline:
                self.root.update()
                stack = [win]
                found = []
                while stack:
                    item = stack.pop()
                    stack.extend(item.winfo_children())
                    if item.winfo_class() == "TButton" and str(item.cget("text")) == button_text:
                        found.append(item)
                if found and str(found[0].cget("state")) == "normal":
                    button = found[0]
                    break
                _time.sleep(0.05)
            self.assertIsNotNone(button, "候補の結び付けのボタンが押せる状態にならない")
            boxes = []
            stack = [win]
            while stack:
                item = stack.pop()
                stack.extend(item.winfo_children())
                if item.winfo_class() == "Listbox":
                    boxes.append(item)
            box = next(b for b in boxes if any("ScreenName" in str(b.get(i)) for i in range(b.size())))
            self.assertEqual(box.size(), 2)
            for row, names in ((0, ("OldName", "ScreenName")), (1, ("OldName", "NewName"))):
                box.selection_clear(0, "end")
                box.selection_set(row)
                button.invoke()
                self.assertTrue(any(set(names) <= set(group) for group in linked[-1]), linked[-1])
            win.destroy()

    def test_closed_child_windows_are_not_reopened(self) -> None:
        self.app.show_support_info()
        self.app._support_window.destroy()
        self.choose("English")
        self.assertIsNone(self.app._quick_start_window)
        self.assertFalse(self.app._support_window is not None and self.app._support_window.winfo_exists())

    def test_window_is_refit_to_new_content(self) -> None:
        with mock.patch.object(organizer, "fit_window_to_content", return_value=(1000, 700)) as fit:
            self.choose("English")
        fit.assert_called_once_with(self.root, min_width=1000)

    def test_env_override_does_not_switch(self) -> None:
        self.app._language_env_override = True
        with mock.patch.object(organizer.messagebox, "showinfo") as info:
            self.choose("English")
        info.assert_called_once()
        self.assertEqual(organizer.get_language(), "ja")

    def test_translate_does_not_change_current_language(self) -> None:
        organizer.set_language("ja")
        ja_scan = organizer.tr("button.scan")
        en_scan = organizer.translate("en", "button.scan")
        self.assertNotEqual(ja_scan, en_scan)
        self.assertEqual(organizer.get_language(), "ja")
        self.assertEqual(organizer.tr("button.scan"), ja_scan)


@unittest.skipUnless(tk_available(), "Tk が使えない環境")
class BridgeLiveLanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.saved_languages: list[str] = []
        patches = [
            mock.patch.object(bridge, "save_suite_language",
                              side_effect=lambda code: self.saved_languages.append(code)),
            mock.patch.object(bridge, "load_suite_theme", return_value=("system", True)),
            mock.patch.object(bridge, "save_suite_theme", return_value=None),
            mock.patch.object(bridge, "shared_move_settings_path", return_value=tmp / "move.json"),
            mock.patch.object(bridge, "save_shared_move_settings", return_value=None),
            mock.patch.object(bridge, "read_registered_protocol_command", return_value=""),
            mock.patch.object(bridge, "show_app_info"),
            mock.patch.object(bridge, "show_app_error"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        bridge.set_bridge_language("ja")
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self._destroy)
        args = argparse.Namespace(
            target="537", last_slot=810, interval_ms=50.0, switch_delay_ms=500.0, turn_delay_ms=200.0,
            wrap_delay_ms=400.0, reset_origin=False, reset_esc_delay_ms=500.0, reset_ret_delay_ms=1000.0,
            screen_wait=True, verify_position=True, autostart=False, livery="",
        )
        self.app = bridge.NavigatorApp(self.root, args)
        self.root.update_idletasks()

    def _destroy(self) -> None:
        try:
            self.root.destroy()
        except Exception:
            pass
        bridge.set_bridge_language("ja")
        self.tmp.cleanup()

    def choose(self, label: str) -> None:
        self.app.language_var.set(label)
        self.app._on_language_selected()
        self.root.update_idletasks()

    def test_full_check_window_shows_progress_and_report(self) -> None:
        with mock.patch.object(bridge.tk.Toplevel, "deiconify"), mock.patch.object(bridge.tk.Toplevel, "lift"):
            self.app._open_check_window()
            self.app._update_check_window("12 / 40", 30.0, "結果の文")
            self.root.update()
            self.assertEqual(self.app._check_text.get("1.0", "end").strip(), "結果の文")
            self.assertEqual(self.app._check_status.get(), "12 / 40")
            self.assertEqual(str(self.app._check_abort.cget("state")), "disabled")
            # 閉じた後に届いた知らせでも止まらない
            self.app._check_window.destroy()
            self.app._update_check_window("40 / 40", 100.0, "終わり")
            self.root.update()
        self.assertEqual(self.app.status_var.get(), "40 / 40")

    def test_widgets_switch_and_values_are_kept(self) -> None:
        if bridge.SUITE_TK_THEME is None:
            self.skipTest("共有のテーマの部品が無い（言語の欄が出ない）")
        self.app.target_var.set("#269U")
        self.app.interval_var.set("70")
        self.app.verify_position_var.set(False)
        ja_texts = widget_texts(self.app._outer)
        self.assertIn("FH6へ移動", ja_texts)
        self.choose("English")
        self.assertEqual(bridge.BRIDGE_LANGUAGE, "en")
        self.assertEqual(self.saved_languages[-1], "en")
        bridge.show_app_info.assert_not_called()  # 「次回起動時に反映」の知らせは出さない
        texts = widget_texts(self.app._outer)
        for ja in ("FH6へ移動", "移動計画を確認", "中止", "入力・共通移動設定", "移動計画", "言語", "表示テーマ"):
            with self.subTest(text=ja):
                self.assertIn(bridge.BRIDGE_EN[ja], texts)
                self.assertNotIn(ja, texts)
        self.assertEqual(self.app.target_var.get(), "#269U")
        self.assertEqual(self.app.interval_var.get(), "70")
        self.assertFalse(self.app.verify_position_var.get())
        # 動きの文（移動計画・操作・待機中の知らせ・連携の状態）も新しい言語で作り直す
        self.assertNotRegex(self.app.status_var.get(), "[ぁ-んァ-ン]")
        self.assertNotRegex(self.app.operation_var.get(), "[ぁ-んァ-ン]")
        self.assertNotRegex(self.app.protocol_status_var.get(), "[ぁ-んァ-ン]")
        self.assertEqual(self.app.theme_var.get(), bridge.BRIDGE_EN["システム設定"])
        # 古い部品は残っていない
        self.assertEqual([c for c in self.root.winfo_children() if c.winfo_class() == "TFrame"], [self.app._outer])

        self.choose("日本語")
        self.assertEqual(bridge.BRIDGE_LANGUAGE, "ja")
        self.assertIn("FH6へ移動", widget_texts(self.app._outer))
        self.assertEqual(self.app.target_var.get(), "#269U")

    def test_running_move_defers_until_finish(self) -> None:
        if bridge.SUITE_TK_THEME is None:
            self.skipTest("共有のテーマの部品が無い（言語の欄が出ない）")
        self.app.set_running(True)
        old_outer = self.app._outer
        self.choose("English")
        self.assertEqual(bridge.BRIDGE_LANGUAGE, "ja")
        self.assertIs(self.app._outer, old_outer)
        self.assertEqual(self.saved_languages[-1], "en")
        self.assertEqual(self.app.status_var.get(), "言語の設定を保存しました。移動が終わってから、画面の言語を切り替えます。")
        self.app._finish("移動完了")
        self.root.update()
        self.assertEqual(bridge.BRIDGE_LANGUAGE, "en")
        self.assertIsNot(self.app._outer, old_outer)
        self.assertFalse(self.app.running)
        self.assertEqual(str(self.app.abort_button.cget("state")), "disabled")
        self.assertEqual(str(self.app.start_button.cget("state")), "normal")
        # 移動の結果のメッセージは消さずに残す
        self.assertEqual(self.app.status_var.get(), "移動完了")

    def test_note_no_longer_says_next_launch(self) -> None:
        source = BRIDGE_SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("次回起動時に反映されます", source)
        self.assertNotIn("次回の起動で反映", source)
        self.assertIn("言語の設定を保存しました。移動が終わってから、画面の言語を切り替えます。", bridge.BRIDGE_EN)


if __name__ == "__main__":
    unittest.main()
