"""Navigator Bridge の「FH6 を前面に表示せずにキーを送る」の試験。

Win32 の呼び出し（PostMessageW・MapVirtualKeyW・前面の確認・最小化の確認）は差し替えます。
本物の FH6・窓・キーは使いません。窓も出しません。
"""
from __future__ import annotations

import argparse
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests import test_navigator_bridge_screen as screen_tests

BRIDGE = screen_tests.BRIDGE

HWND = 1


class FakeUser32:
    """PostMessageW と MapVirtualKeyW だけを持つ見せかけ。置いた知らせを順に覚える。"""

    SCANS = {0x1B: 0x01, 0x0D: 0x1C, 0x25: 0x4B, 0x26: 0x48, 0x27: 0x4D, 0x28: 0x50}

    def __init__(self, fail_on: int | None = None):
        self.posted: list[tuple[int, int, int, int]] = []
        self.fail_on = fail_on

    def MapVirtualKeyW(self, vk, _map_type):
        return self.SCANS.get(vk, 0)

    def PostMessageW(self, hwnd, message, wparam, lparam):
        self.posted.append((hwnd, message, wparam, lparam))
        return 0 if self.fail_on == message else 1


class LParamTests(unittest.TestCase):
    """WM_KEYDOWN・WM_KEYUP の lParam の組み立て。"""

    def test_arrow_keys_are_extended(self):
        for vk in (BRIDGE.VK_LEFT, BRIDGE.VK_RIGHT, BRIDGE.VK_UP, BRIDGE.VK_DOWN):
            with self.subTest(vk=vk):
                value = BRIDGE.build_key_lparam(vk, 0x4B, keyup=False)
                self.assertEqual(value & 0xFFFF, 1)  # 繰り返しの回数
                self.assertEqual((value >> 16) & 0xFF, 0x4B)  # スキャンコード
                self.assertTrue(value & (1 << 24))  # 拡張キー
                self.assertFalse(value & (1 << 30))
                self.assertFalse(value & (1 << 31))

    def test_esc_and_return_are_not_extended(self):
        for vk, scan in ((BRIDGE.VK_ESCAPE, 0x01), (BRIDGE.VK_RETURN, 0x1C)):
            with self.subTest(vk=vk):
                self.assertEqual(BRIDGE.build_key_lparam(vk, scan, keyup=False), 1 | (scan << 16))

    def test_keyup_sets_previous_state_and_transition_bits(self):
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_RETURN, 0x1C, keyup=True),
                         1 | (0x1C << 16) | (1 << 30) | (1 << 31))
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_LEFT, 0x4B, keyup=True),
                         1 | (0x4B << 16) | (1 << 24) | (1 << 30) | (1 << 31))

    def test_values_match_the_probe(self):
        # 実機で届いた値（矢印の左：スキャン 0x4B）
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_LEFT, 0x4B, keyup=False), 0x014B0001)
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_LEFT, 0x4B, keyup=True), 0xC14B0001)
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_ESCAPE, 0x01, keyup=False), 0x00010001)
        self.assertEqual(BRIDGE.build_key_lparam(BRIDGE.VK_ESCAPE, 0x01, keyup=True), 0xC0010001)


class PostSenderTests(unittest.TestCase):
    """窓へ置く低い段の送り手。"""

    def post(self, vk, user32=None, sleep=None):
        user32 = user32 or FakeUser32()
        sleeps: list[float] = []
        with mock.patch.object(BRIDGE, "IS_WINDOWS", True), mock.patch.object(BRIDGE, "user32", user32), \
                mock.patch.object(BRIDGE.time, "sleep", side_effect=sleep or sleeps.append):
            BRIDGE._post_allowed_vk(HWND, vk)
        return user32, sleeps

    def test_posts_keydown_then_keyup_to_the_window(self):
        user32, sleeps = self.post(BRIDGE.VK_LEFT)
        self.assertEqual(user32.posted, [
            (HWND, BRIDGE.WM_KEYDOWN, BRIDGE.VK_LEFT, 0x014B0001),
            (HWND, BRIDGE.WM_KEYUP, BRIDGE.VK_LEFT, 0xC14B0001),
        ])
        self.assertEqual(sleeps, [BRIDGE.POST_KEY_HOLD_S])
        self.assertAlmostEqual(BRIDGE.POST_KEY_HOLD_S, 0.03)

    def test_key_interval_includes_the_hold_time(self):
        for interval, gap in ((0.05, 0.03), (0.1, 0.07), (0.03, 0.03), (0.01, 0.01)):
            with self.subTest(interval=interval):
                self.assertAlmostEqual(BRIDGE.key_gap_s(interval, BRIDGE.SEND_MODE_BACKGROUND), gap)
                self.assertEqual(BRIDGE.key_gap_s(interval, BRIDGE.LEGACY_SEND_MODE), interval)

    def test_return_is_not_extended(self):
        user32, _sleeps = self.post(BRIDGE.VK_RETURN)
        self.assertEqual([lparam for *_rest, lparam in user32.posted], [0x001C0001, 0xC01C0001])

    def test_refuses_keys_outside_the_allowed_set(self):
        for vk in (0x41, 0x70, 0x20, 0x09):  # A・F1・空白・Tab
            with self.subTest(vk=vk):
                user32 = FakeUser32()
                with self.assertRaises(ValueError):
                    self.post(vk, user32)
                self.assertEqual(user32.posted, [])

    def test_keyup_is_posted_even_if_the_wait_fails(self):
        user32 = FakeUser32()

        def broken_sleep(_seconds):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.post(BRIDGE.VK_DOWN, user32, sleep=broken_sleep)
        self.assertEqual([message for _hwnd, message, _w, _l in user32.posted], [BRIDGE.WM_KEYDOWN, BRIDGE.WM_KEYUP])

    def test_failed_keydown_sends_nothing_more(self):
        user32 = FakeUser32(fail_on=BRIDGE.WM_KEYDOWN)
        with self.assertRaises(Exception):
            self.post(BRIDGE.VK_DOWN, user32)
        self.assertEqual(len(user32.posted), 1)


class GuardedSenderTests(unittest.TestCase):
    """送る直前の確認（送り方ごと）。"""

    def guarded(self, *, identity=True, minimized=False, foreground=True):
        return (
            mock.patch.object(BRIDGE, "is_fh6_window_identity", return_value=identity),
            mock.patch.object(BRIDGE, "is_window_minimized", return_value=minimized),
            mock.patch.object(BRIDGE, "is_foreground_window", return_value=foreground),
            mock.patch.object(BRIDGE, "_post_allowed_vk"),
            mock.patch.object(BRIDGE, "_send_allowed_vk"),
            mock.patch.object(BRIDGE, "activate_fh6_window"),
        )

    def run_with(self, patches, call):
        started = [patch.start() for patch in patches]
        try:
            try:
                call()
                error = None
            except Exception as exc:  # 知らせの文を確認する
                error = exc
            return error, started
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_background_posts_to_fh6_without_foreground_check(self):
        error, (_identity, _minimized, foreground, post, send_input, activate) = self.run_with(
            self.guarded(foreground=False),
            lambda: BRIDGE.send_fh6_movement_key(HWND, BRIDGE.VK_RIGHT, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIsNone(error)
        post.assert_called_once_with(HWND, BRIDGE.VK_RIGHT)
        send_input.assert_not_called()
        activate.assert_not_called()
        foreground.assert_not_called()

    def test_background_refuses_minimized_window(self):
        error, (_i, _m, _f, post, send_input, _a) = self.run_with(
            self.guarded(minimized=True),
            lambda: BRIDGE.send_fh6_movement_key(HWND, BRIDGE.VK_RIGHT, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIsInstance(error, RuntimeError)
        self.assertIn("最小化", str(error))
        post.assert_not_called()
        send_input.assert_not_called()

    def test_background_refuses_window_that_is_no_longer_fh6(self):
        error, (_i, _m, _f, post, _s, _a) = self.run_with(
            self.guarded(identity=False),
            lambda: BRIDGE.send_fh6_movement_key(HWND, BRIDGE.VK_LEFT, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIsInstance(error, RuntimeError)
        self.assertIn("FH6のウィンドウであることを確認できなく", str(error))
        post.assert_not_called()

    def test_background_movement_sender_refuses_esc_and_return(self):
        for vk in (BRIDGE.VK_ESCAPE, BRIDGE.VK_RETURN, 0x41):
            with self.subTest(vk=vk):
                error, (_i, _m, _f, post, _s, _a) = self.run_with(
                    self.guarded(), lambda: BRIDGE.send_fh6_movement_key(HWND, vk, BRIDGE.SEND_MODE_BACKGROUND))
                self.assertIsInstance(error, ValueError)
                post.assert_not_called()

    def test_foreground_mode_still_requires_the_foreground(self):
        error, (_i, _m, _f, post, send_input, _a) = self.run_with(
            self.guarded(foreground=False),
            lambda: BRIDGE.send_fh6_movement_key(HWND, BRIDGE.VK_RIGHT, BRIDGE.SEND_MODE_FOREGROUND))
        self.assertIsInstance(error, RuntimeError)
        post.assert_not_called()
        send_input.assert_not_called()
        error, (_i, _m, _f, post, send_input, _a) = self.run_with(
            self.guarded(foreground=True),
            lambda: BRIDGE.send_fh6_movement_key(HWND, BRIDGE.VK_RIGHT, BRIDGE.SEND_MODE_FOREGROUND))
        self.assertIsNone(error)
        send_input.assert_called_once_with(BRIDGE.VK_RIGHT)
        post.assert_not_called()

    def test_origin_reset_in_background(self):
        error, (_i, _m, _f, post, send_input, _a) = self.run_with(
            self.guarded(foreground=False),
            lambda: BRIDGE.send_origin_reset_step("ESC", HWND, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIsNone(error)
        post.assert_called_once_with(HWND, BRIDGE.VK_ESCAPE)
        send_input.assert_not_called()
        error, (_i, _m, _f, post, _s, _a) = self.run_with(
            self.guarded(minimized=True),
            lambda: BRIDGE.send_origin_reset_step("RET", HWND, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIn("最小化", str(error))
        post.assert_not_called()
        error, (_i, _m, _f, post, _s, _a) = self.run_with(
            self.guarded(), lambda: BRIDGE.send_origin_reset_step("TAB", HWND, BRIDGE.SEND_MODE_BACKGROUND))
        self.assertIsInstance(error, ValueError)
        post.assert_not_called()

    def test_send_problem_by_mode(self):
        with mock.patch.object(BRIDGE, "is_fh6_window_identity", return_value=True), \
                mock.patch.object(BRIDGE, "is_window_minimized", return_value=False), \
                mock.patch.object(BRIDGE, "is_foreground_window", return_value=False):
            self.assertEqual(BRIDGE.fh6_send_problem(HWND, BRIDGE.SEND_MODE_BACKGROUND, "front"), "")
            self.assertEqual(BRIDGE.fh6_send_problem(HWND, BRIDGE.SEND_MODE_FOREGROUND, "front"), "front")


class SendModeSettingsTests(unittest.TestCase):
    """送り方の共通設定の読み書きと既定。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "navigator-bridge-settings.json"
        self.patch = mock.patch.object(BRIDGE, "shared_move_settings_path", return_value=self.path)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_default_is_background(self):
        self.assertEqual(BRIDGE.SHARED_MOVE_SETTINGS_DEFAULTS["send_mode"], BRIDGE.SEND_MODE_BACKGROUND)
        self.assertEqual(BRIDGE.load_shared_move_settings()["send_mode"], BRIDGE.SEND_MODE_BACKGROUND)

    def test_old_settings_file_without_send_mode_loads(self):
        old = {"schema_version": 1, "interval_ms": 70.0, "reset_origin": True, "inplace_move": True}
        self.path.write_text(json.dumps(old), encoding="utf-8")
        settings = BRIDGE.load_shared_move_settings()
        self.assertEqual(settings["send_mode"], BRIDGE.SEND_MODE_BACKGROUND)
        self.assertEqual(settings["interval_ms"], 70.0)
        self.assertTrue(settings["reset_origin"])
        self.assertTrue(settings["inplace_move"])

    def test_unknown_values_fall_back_to_default(self):
        for value in ("sideways", 1, None, ["foreground"], ""):
            with self.subTest(value=value):
                self.path.write_text(json.dumps({"send_mode": value}), encoding="utf-8")
                self.assertEqual(BRIDGE.load_shared_move_settings()["send_mode"], BRIDGE.SEND_MODE_BACKGROUND)

    def test_save_and_load_round_trip(self):
        BRIDGE.save_shared_move_settings({**BRIDGE.load_shared_move_settings(), "send_mode": "foreground"})
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["send_mode"], "foreground")
        self.assertEqual(BRIDGE.load_shared_move_settings()["send_mode"], BRIDGE.SEND_MODE_FOREGROUND)
        BRIDGE.save_shared_move_settings({**BRIDGE.load_shared_move_settings(), "send_mode": "background"})
        self.assertEqual(BRIDGE.load_shared_move_settings()["send_mode"], BRIDGE.SEND_MODE_BACKGROUND)

    def test_save_without_send_mode_uses_default_and_bad_value_is_refused(self):
        BRIDGE.save_shared_move_settings({"interval_ms": 60.0})
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["send_mode"], "background")
        with self.assertRaises(ValueError):
            BRIDGE.save_shared_move_settings({"send_mode": "keyboard"})
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["send_mode"], "background")

    def test_handoff_uses_shared_setting_and_uri_cannot_change_it(self):
        BRIDGE.save_shared_move_settings({**BRIDGE.load_shared_move_settings(), "send_mode": "foreground"})
        args = BRIDGE.payload_to_args({"target": "5", "last_slot": 10, "send_mode": "background"})
        self.assertEqual(args.send_mode, BRIDGE.SEND_MODE_FOREGROUND)
        self.assertEqual(BRIDGE.move_settings_from_args(args)["send_mode"], BRIDGE.SEND_MODE_FOREGROUND)
        uri_args = argparse.Namespace(uri="navigatorbridgeforfh6://move?target=12&last_slot=40&send_mode=background")
        parsed = BRIDGE.apply_protocol_uri(uri_args)
        self.assertFalse(hasattr(parsed, "send_mode"))

    def test_args_without_send_mode_keep_the_previous_behaviour(self):
        self.assertEqual(BRIDGE.send_mode_from_args(argparse.Namespace()), BRIDGE.SEND_MODE_FOREGROUND)
        self.assertEqual(BRIDGE.send_mode_from_args(argparse.Namespace(send_mode="background")), BRIDGE.SEND_MODE_BACKGROUND)
        self.assertEqual(BRIDGE.send_mode_from_args(argparse.Namespace(send_mode="nope")), BRIDGE.SEND_MODE_FOREGROUND)

    def test_command_line_default_comes_from_shared_settings(self):
        BRIDGE.save_shared_move_settings({**BRIDGE.load_shared_move_settings(), "send_mode": "foreground"})
        with mock.patch.object(BRIDGE.sys, "argv", ["bridge"]):
            self.assertEqual(BRIDGE.parse_args().send_mode, BRIDGE.SEND_MODE_FOREGROUND)
        with mock.patch.object(BRIDGE.sys, "argv", ["bridge", "--send-mode", "background"]):
            self.assertEqual(BRIDGE.parse_args().send_mode, BRIDGE.SEND_MODE_BACKGROUND)


class BackgroundFlowTests(unittest.TestCase):
    """移動の流れ：送り方ごとに前面化するかどうか・最小化のとき送らないこと。"""

    def setUp(self):
        self.entries = screen_tests.make_entries(40)
        self.fake_time = screen_tests.FakeTime()

    def patches(self, game, *, minimized=lambda: False, identity=True):
        real_assist = BRIDGE.ScreenAssist

        def factory(hwnd, plan, **kwargs):
            return real_assist(hwnd, plan, capture=game, ocr=screen_tests.SimOcr(game),
                               entries_loader=lambda: self.entries, clock=self.fake_time.clock, **kwargs)

        self.mocks: dict[str, mock.Mock] = {}
        specs = {
            "ScreenAssist": dict(side_effect=factory),
            "find_fh6_windows": dict(return_value=[(HWND, "Forza Horizon 6")]),
            "activate_fh6_window_confirmed": dict(return_value=True),
            "activate_fh6_window": dict(),
            "is_foreground_fh6_window": dict(return_value=True),
            "is_fh6_window_identity": dict(return_value=identity),
            "is_window_minimized": dict(side_effect=lambda _hwnd: minimized()),
            "_send_allowed_vk": dict(side_effect=game.send_vk),
            "_post_allowed_vk": dict(side_effect=lambda _hwnd, vk: game.send_vk(vk)),
            "save_shared_move_settings": dict(),
            "bridge_log": dict(),
        }
        patches = [mock.patch.object(BRIDGE, name, **kwargs) for name, kwargs in specs.items()]
        patches.append(mock.patch.object(BRIDGE.time, "sleep", side_effect=self.fake_time.sleep))
        return list(specs), patches

    def headless(self, game, target: int, send_mode="background", minimized=lambda: False, **changes) -> str:
        values = dict(target=str(target), last_slot=len(self.entries), interval_ms=50.0, switch_delay_ms=500.0,
                      turn_delay_ms=0.0, wrap_delay_ms=0.0, reset_origin=True, reset_esc_delay_ms=0.0,
                      reset_ret_delay_ms=1000.0, screen_wait=True, verify_position=True, livery="",
                      send_mode=send_mode)
        values.update(changes)
        names, patches = self.patches(game, minimized=minimized)
        started = [patch.start() for patch in patches]
        self.mocks = dict(zip(names, started))
        try:
            return BRIDGE.execute_headless_move(argparse.Namespace(**values))
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_background_moves_without_bringing_fh6_to_front(self):
        game = screen_tests.WiredGame(self.entries)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("verify=match", result)
        self.mocks["activate_fh6_window_confirmed"].assert_not_called()
        self.mocks["activate_fh6_window"].assert_not_called()
        self.mocks["is_foreground_fh6_window"].assert_not_called()
        self.mocks["_send_allowed_vk"].assert_not_called()
        self.assertEqual(self.mocks["_post_allowed_vk"].call_count, 12)
        for call in self.mocks["_post_allowed_vk"].call_args_list:
            self.assertEqual(call.args[0], HWND)
        # 前面に切り替えないので、切り替えの後の待ち（500ms）は使わない
        self.assertNotIn(0.5, self.fake_time.sleeps)

    def test_background_rechecks_window_before_every_key(self):
        game = screen_tests.WiredGame(self.entries)
        self.headless(game, 21)
        # 送る前の確認（流れの中の確認＋送り手の中の確認）が、送ったキーの数より多い
        self.assertGreaterEqual(self.mocks["is_window_minimized"].call_count, 2 * 12)

    def test_foreground_mode_brings_fh6_to_front_and_uses_sendinput(self):
        game = screen_tests.WiredGame(self.entries)
        result = self.headless(game, 21, send_mode="foreground")
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("verify=match", result)
        self.mocks["activate_fh6_window_confirmed"].assert_called_once()
        self.mocks["_post_allowed_vk"].assert_not_called()
        self.assertIn(0.5, self.fake_time.sleeps)

    def test_minimized_fh6_gets_no_keys(self):
        game = screen_tests.WiredGame(self.entries)
        with self.assertRaises(RuntimeError) as caught:
            self.headless(game, 21, minimized=lambda: True)
        self.assertIn("最小化", str(caught.exception))
        self.assertEqual(game.sent, [])
        self.mocks["_post_allowed_vk"].assert_not_called()
        self.mocks["activate_fh6_window_confirmed"].assert_not_called()

    def test_minimized_during_the_move_stops_sending(self):
        game = screen_tests.WiredGame(self.entries)
        sent_before = 4

        def minimized():
            return len(game.sent) >= sent_before

        with self.assertRaises(RuntimeError) as caught:
            self.headless(game, 21, minimized=minimized)
        self.assertIn("最小化", str(caught.exception))
        self.assertEqual(len(game.sent), sent_before)

    def gui_worker(self, game, send_mode, minimized=lambda: False):
        finished: list[tuple] = []
        statuses: list[str] = []
        fake_self = types.SimpleNamespace(
            _should_abort=lambda: False,
            _sleep_abortable=self.fake_time.sleep,
            _set_status_threadsafe=statuses.append,
            _finish=lambda text, error=False, alert=False: finished.append((text, error, alert)),
        )
        plan = BRIDGE.build_plan("21", len(self.entries))
        names, patches = self.patches(game, minimized=minimized)
        started = [patch.start() for patch in patches]
        self.mocks = dict(zip(names, started))
        try:
            assist = BRIDGE.ScreenAssist(HWND, plan, screen_wait=True, verify=True, log=lambda _text: None)
            BRIDGE.NavigatorApp._move_worker_keys(fake_self, assist, HWND, "Forza Horizon 6", plan, 0.05, 0.5, 0.0, 0.0,
                                                  True, 0.0, 1.0, send_mode=send_mode)
        finally:
            for patch in reversed(patches):
                patch.stop()
        return finished, statuses

    def test_gui_worker_in_background(self):
        game = screen_tests.WiredGame(self.entries)
        finished, statuses = self.gui_worker(game, BRIDGE.SEND_MODE_BACKGROUND)
        text, error, _alert = finished[0]
        self.assertFalse(error, text)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.mocks["is_foreground_fh6_window"].assert_not_called()
        self.mocks["_send_allowed_vk"].assert_not_called()
        self.assertNotIn(0.5, self.fake_time.sleeps)
        self.assertFalse(any("前面化しました" in status for status in statuses))

    def test_gui_worker_stops_when_minimized(self):
        game = screen_tests.WiredGame(self.entries)
        finished, _statuses = self.gui_worker(game, BRIDGE.SEND_MODE_BACKGROUND, minimized=lambda: True)
        text, error, _alert = finished[0]
        self.assertTrue(error)
        self.assertIn("最小化", text)
        self.assertEqual(game.sent, [])

    def test_gui_worker_in_foreground(self):
        game = screen_tests.WiredGame(self.entries)
        finished, _statuses = self.gui_worker(game, BRIDGE.SEND_MODE_FOREGROUND)
        self.assertFalse(finished[0][1], finished[0][0])
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.mocks["_post_allowed_vk"].assert_not_called()
        self.assertIn(0.5, self.fake_time.sleeps)

    def test_full_check_stops_without_keys_when_minimized(self):
        fake_self = types.SimpleNamespace(_sleep_abortable=self.fake_time.sleep, _should_abort=lambda: False)
        assist = mock.Mock()
        settings = {**BRIDGE.SHARED_MOVE_SETTINGS_DEFAULTS, "send_mode": "background"}
        with mock.patch.object(BRIDGE, "is_fh6_window_identity", return_value=True), \
                mock.patch.object(BRIDGE, "is_window_minimized", return_value=True), \
                mock.patch.object(BRIDGE, "_post_allowed_vk") as post, \
                mock.patch.object(BRIDGE, "_send_allowed_vk") as send_input:
            result = BRIDGE.NavigatorApp._run_full_check(fake_self, assist, HWND, settings, lambda *_a: None)
        self.assertIn("最小化", result.error)
        assist.probe.assert_not_called()
        post.assert_not_called()
        send_input.assert_not_called()
        # 前面に切り替えないので、切り替えの後の待ちも使わない
        self.assertNotIn(settings["switch_delay_ms"] / 1000.0, self.fake_time.sleeps)


class CaptureFallbackTests(unittest.TestCase):
    """FH6 が前面でないときは、窓の中身を撮る方法を使う。"""

    def grab_method(self, foreground: bool) -> str:
        capture = BRIDGE.ScreenCapture(HWND)
        capture.method = "screen"
        used: list[str] = []
        with mock.patch.object(BRIDGE, "is_foreground_window", return_value=foreground), \
                mock.patch.object(BRIDGE, "IS_WINDOWS", True), \
                mock.patch.object(BRIDGE, "user32", object()), mock.patch.object(BRIDGE, "gdi32", object()), \
                mock.patch.object(BRIDGE, "_ThreadDpiAwareness", mock.MagicMock()), \
                mock.patch.object(capture, "_grab", side_effect=lambda _rect, method: used.append(method)):
            capture.grab((0, 0, 10, 10))
        return used[0]

    def test_uses_window_capture_when_fh6_is_behind(self):
        self.assertEqual(self.grab_method(False), "window")

    def test_keeps_screen_capture_when_fh6_is_in_front(self):
        self.assertEqual(self.grab_method(True), "screen")


class SendModeTextTests(unittest.TestCase):
    """画面の文と英語の訳。"""

    def test_new_texts_have_english(self):
        source = screen_tests.BRIDGE_PATH.read_text(encoding="utf-8")
        for text in (
            "キーの送り方",
            "FH6を前面に表示せずに送る（既定）",
            "FH6を前面に表示して送る（予備）",
            "前面に表示して送るときだけ。初期値500",
            "FH6を検出: {0}。FH6を前面に表示せずにキーを送ります…",
        ):
            with self.subTest(text=text):
                self.assertIn(f'_("{text}")', source)
                self.assertIn(text, BRIDGE.BRIDGE_EN)
        self.assertNotIn("「FH6へ移動」でFH6を前面化します。", source)


if __name__ == "__main__":
    unittest.main()
