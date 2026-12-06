"""Navigator Bridge の「その場から移動する」（マイデザインを開き直さない）の試験。

画面の画像・題名・作成者・日付は、test_navigator_bridge_screen の架空の物だけを使います。
窓は出しません。キーも送りません（送る係は、位置を数えるだけの見せかけの FH6 に差し替えます）。
"""
from __future__ import annotations

import argparse
import re
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tests import test_navigator_bridge_screen as screen_tests

BRIDGE = screen_tests.BRIDGE


class InplaceGame(screen_tests.WiredGame):
    """上キーと左の回り込みも受ける、見せかけの FH6。

    - 上キーは、下の段からだけ上の段へ。上の段で上キーを受けたら試験を失敗にする（上の段の上には別の部品がある）。
    - #001 列で左を受けると、最終列（同じ段）へ回り込む。下の段のまま回り込んだら試験を失敗にする。
    - 右の端では右を受けても動かない（右からの回り込みは当てにしない）。
    """
    NAMES = {0x25: "LEFT", 0x27: "RIGHT", 0x28: "DOWN", 0x26: "UP"}

    def __init__(self, entries, index: int, **kwargs):
        super().__init__(entries, blank_after_ret=kwargs.pop("blank_after_ret", 5), **kwargs)
        self.index = index

    def press(self, name: str) -> None:
        self.pressed.append(name)
        if name not in {"LEFT", "RIGHT", "DOWN", "UP"}:
            raise AssertionError(f"送ってはいけないキー: {name}")
        if name == "UP" and self.index % 2 == 0:
            raise AssertionError("上の段で上キーを送った")
        if self.ignore_keys:
            return
        if self.drop_first > 0:
            self.drop_first -= 1
            return
        total = len(self.entries)
        last_column = (total - 1) // 2
        column, row = divmod(self.index, 2)
        if name == "UP":
            self.index -= 1
        elif name == "DOWN":
            if row == 0 and self.index + 1 < total:
                self.index += 1
        elif name == "LEFT":
            if column > 0:
                self.index -= 2
            elif row == 1:
                raise AssertionError("下の段のまま回り込んだ")
            else:
                self.index = last_column * 2
        elif name == "RIGHT":
            if self.index + 2 < total:
                self.index += 2


class FlakyOcr(screen_tests.SimOcr):
    """始めの何回かは読めない、見せかけの読み取り。"""

    def __init__(self, game, fail_reads: int):
        super().__init__(game)
        self.fail_reads = fail_reads

    def read(self, image):
        if self.fail_reads > 0:
            self.fail_reads -= 1
            self.reads += 1
            return None
        return super().read(image)


class RouteTests(unittest.TestCase):
    """移動の組み立て（列の近い向き・回り込み・上キー・下キー）。番号は並びの位置（0 始まり）。"""

    def test_same_row_picks_the_nearer_direction(self):
        self.assertEqual(BRIDGE.route_moves(10, 20, 100, allow_up=True), [("RIGHT", 5)])
        self.assertEqual(BRIDGE.route_moves(20, 10, 100, allow_up=True), [("LEFT", 5)])
        self.assertEqual(BRIDGE.route_moves(20, 20, 100, allow_up=True), [])

    def test_left_wraps_from_first_column_to_the_last(self):
        # 100 件（最終列は 50 列目）。2 列目から 49 列目へ：右なら 47 回、左なら 2 列目→1 列目→50 列目→49 列目の 3 回
        moves = BRIDGE.route_moves(2, 96, 100, allow_up=True)
        self.assertEqual(moves, [("LEFT", 3)])
        # 2 回目の左が、#001 列から最終列への回り込み
        self.assertEqual(BRIDGE.wrap_press_number(2, moves), 2)
        # #001U から最終列へは左 1 回（今までの #001U からの計画と同じ）
        self.assertEqual(BRIDGE.route_moves(0, 98, 100, allow_up=True), [("LEFT", 1)])
        self.assertEqual(BRIDGE.wrap_press_number(0, [("LEFT", 1)]), 1)
        plan = BRIDGE.build_plan("99", 100)
        self.assertEqual((plan.horizontal_key, plan.horizontal_presses), ("LEFT", 1))

    def test_no_wrap_without_count_or_when_not_crossing(self):
        self.assertEqual(BRIDGE.route_moves(2, 96, 0), [("RIGHT", 47)])
        self.assertEqual(BRIDGE.wrap_press_number(20, [("LEFT", 5)]), 0)
        self.assertEqual(BRIDGE.wrap_press_number(20, [("RIGHT", 5)]), 0)

    def test_tie_prefers_right_like_the_origin_plan(self):
        # 10 件（最終列は 5 列目）。1 列目から 3 列目へ：右 2 回・左 3 回 → 右。4 列目へ：右 3 回・左 2 回 → 左
        self.assertEqual(BRIDGE.route_moves(0, 4, 10, allow_up=True), [("RIGHT", 2)])
        self.assertEqual(BRIDGE.route_moves(0, 6, 10, allow_up=True), [("LEFT", 2)])
        # 12 件（最終列は 6 列目）。1 列目から 4 列目へ：右 3 回・左 3 回 → 右
        self.assertEqual(BRIDGE.route_moves(0, 6, 12, allow_up=True), [("RIGHT", 3)])

    def test_up_is_used_only_from_the_lower_row(self):
        # 下の段から上の段へ：先に上を 1 回、それから列を動く
        self.assertEqual(BRIDGE.route_moves(11, 4, 100, allow_up=True), [("UP", 1), ("LEFT", 3)])
        self.assertEqual(BRIDGE.route_moves(11, 10, 100, allow_up=True), [("UP", 1)])
        self.assertEqual(BRIDGE.route_moves(11, 20, 100, allow_up=True), [("UP", 1), ("RIGHT", 5)])
        # 上の段からは、上キーを使わない
        for actual, expected in ((10, 20), (10, 21), (20, 11), (0, 99), (4, 4)):
            with self.subTest(actual=actual, expected=expected):
                moves = BRIDGE.route_moves(actual, expected, 100, allow_up=True)
                self.assertNotIn("UP", [name for name, _count in moves])
        # 上キーを許さないときは、下の段から上の段へは行けない
        self.assertIsNone(BRIDGE.route_moves(11, 10, 100))

    def test_down_comes_after_moving_on_the_upper_row(self):
        self.assertEqual(BRIDGE.route_moves(10, 15, 100, allow_up=True), [("RIGHT", 2), ("DOWN", 1)])
        self.assertEqual(BRIDGE.route_moves(10, 11, 100, allow_up=True), [("DOWN", 1)])
        # 下の段どうしは、下の段のまま横へ
        self.assertEqual(BRIDGE.route_moves(11, 15, 100, allow_up=True), [("RIGHT", 2)])
        self.assertEqual(BRIDGE.route_moves(15, 11, 100, allow_up=True), [("LEFT", 2)])

    def test_wrapping_from_the_lower_row_goes_through_the_upper_row(self):
        # 2 列目の下段から 49 列目の下段へ：上 → 左 3（回り込み）→ 下
        self.assertEqual(BRIDGE.route_moves(3, 97, 100, allow_up=True), [("UP", 1), ("LEFT", 3), ("DOWN", 1)])
        # 上キーを使えないなら、下の段からの回り込みはしない
        self.assertIsNone(BRIDGE.route_moves(3, 97, 100))

    def test_odd_count_last_column_has_only_the_upper_row(self):
        # 99 件：最終列（50 列目）は上の段だけ。1 列目から左 1 回で着く
        self.assertEqual(BRIDGE.route_moves(0, 98, 99, allow_up=True), [("LEFT", 1)])
        self.assertEqual(BRIDGE.route_moves(1, 98, 99, allow_up=True), [("UP", 1), ("LEFT", 1)])

    def test_max_columns_and_bad_input(self):
        self.assertIsNone(BRIDGE.route_moves(0, 40, 100, max_columns=10))
        self.assertEqual(BRIDGE.route_moves(0, 20, 100, max_columns=10), [("RIGHT", 10)])
        self.assertIsNone(BRIDGE.route_moves(-1, 4, 100))
        self.assertIsNone(BRIDGE.route_moves(4, -1, 100))

    def test_correction_moves_keep_the_old_rules_when_inplace_is_off(self):
        # その場からの移動が切なら、今までどおり（上キーなし・回り込みなし）
        self.assertIsNone(BRIDGE.correction_moves(11, 10, 40))
        self.assertEqual(BRIDGE.correction_moves(2, 38, 40), [("RIGHT", 18)])
        # 入なら、上キーと回り込みも使う
        self.assertEqual(BRIDGE.correction_moves(11, 10, 40, allow_up=True), [("UP", 1)])
        self.assertEqual(BRIDGE.correction_moves(2, 38, 40, allow_up=True), [("LEFT", 2)])

    def test_send_moves_waits_after_wrap_and_between_rows(self):
        fake_time = screen_tests.FakeTime()
        pressed: list[str] = []
        sent = BRIDGE.send_moves([("UP", 1), ("LEFT", 3), ("DOWN", 1)], pressed.append, fake_time.sleep,
                                 0.05, 0.2, 0.4, wrap_at=2)
        self.assertEqual(sent, 5)
        self.assertEqual(pressed, ["UP", "LEFT", "LEFT", "LEFT", "DOWN"])
        self.assertEqual([round(value, 3) for value in fake_time.sleeps],
                         [0.05, 0.2, 0.05, 0.45, 0.05, 0.2, 0.05])
        fake_time = screen_tests.FakeTime()
        fake_time.abort_after = 1
        self.assertIsNone(BRIDGE.send_moves([("RIGHT", 5)], pressed.append, fake_time.sleep, 0.05, 0.2))


class IdentifyTests(unittest.TestCase):
    def setUp(self):
        self.entries = screen_tests.make_entries(40)

    def text(self, index: int):
        item = self.entries[index]
        return BRIDGE.tile_text_from_lines([item.title.upper(), item.creator, item.date])

    def test_found_on_each_row(self):
        self.assertEqual((BRIDGE.identify_selection(self.text(30), "U", self.entries).status,
                          BRIDGE.identify_selection(self.text(30), "U", self.entries).index), ("found", 30))
        self.assertEqual(BRIDGE.identify_selection(self.text(31), "D", self.entries).index, 31)

    def test_row_limits_candidates(self):
        # 上の段のペイントの文字でも、枠が下の段なら下の段の候補からしか選ばない
        self.assertNotEqual(BRIDGE.identify_selection(self.text(30), "D", self.entries).index, 30)

    def test_duplicates_are_ambiguous(self):
        entries = list(self.entries)
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        entries[30] = screen_tests.entry(30, **same)
        entries[34] = screen_tests.entry(34, **same)
        text = BRIDGE.tile_text_from_lines(["SAME PAINT TWICE", "Maker1", "11/11/2026"])
        self.assertEqual(BRIDGE.identify_selection(text, "U", entries).status, "ambiguous")

    def test_unreadable_is_unknown(self):
        self.assertEqual(BRIDGE.identify_selection(None, "U", self.entries).status, "unknown")
        self.assertEqual(BRIDGE.identify_selection(BRIDGE.tile_text_from_lines(["#%&"]), "U", self.entries).status, "unknown")
        self.assertEqual(BRIDGE.identify_selection(self.text(3), "D", []).status, "unknown")


class InplaceFlowTests(unittest.TestCase):
    """窓を出さない移動と、Bridge の画面からの移動の、その場からの道。"""

    def setUp(self):
        self.entries = screen_tests.make_entries(40)
        self.fake_time = screen_tests.FakeTime()

    def patches(self, game, ocr=None):
        real_assist = BRIDGE.ScreenAssist

        def factory(hwnd, plan, **kwargs):
            return real_assist(hwnd, plan, capture=game, ocr=ocr or screen_tests.SimOcr(game),
                               entries_loader=lambda: self.entries, clock=self.fake_time.clock, **kwargs)

        self.logs: list[str] = []
        return (
            mock.patch.object(BRIDGE, "ScreenAssist", side_effect=factory),
            mock.patch.object(BRIDGE, "find_fh6_windows", return_value=[(1, "Forza Horizon 6")]),
            mock.patch.object(BRIDGE, "activate_fh6_window_confirmed", return_value=True),
            mock.patch.object(BRIDGE, "is_foreground_fh6_window", return_value=True),
            mock.patch.object(BRIDGE, "_send_allowed_vk", side_effect=game.send_vk),
            mock.patch.object(BRIDGE, "save_shared_move_settings"),
            mock.patch.object(BRIDGE, "bridge_log", side_effect=self.logs.append),
            mock.patch.object(BRIDGE.time, "sleep", side_effect=self.fake_time.sleep),
        )

    def headless(self, game, target: int, ocr=None, **changes) -> str:
        values = dict(target=str(target), last_slot=len(self.entries), interval_ms=50.0, switch_delay_ms=0.0,
                      turn_delay_ms=0.0, wrap_delay_ms=400.0, reset_origin=True, reset_esc_delay_ms=0.0,
                      reset_ret_delay_ms=1000.0, screen_wait=True, verify_position=True, inplace_move=True, livery="")
        values.update(changes)
        patches = self.patches(game, ocr)
        for patch in patches:
            patch.start()
        try:
            return BRIDGE.execute_headless_move(argparse.Namespace(**values))
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_moves_left_from_the_current_position_without_reopening(self):
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["LEFT"] * 5)
        self.assertEqual(game.index, 20)
        self.assertIn("route=inplace", result)
        self.assertIn("verify=match", result)
        self.assertTrue(any(line.startswith("route: inplace from=30 to=20") for line in self.logs))

    def test_lower_row_to_upper_row_sends_up_once(self):
        game = InplaceGame(self.entries, 31)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["UP"] + ["LEFT"] * 5)
        self.assertEqual(game.index, 20)
        self.assertIn("verify=match", result)

    def test_upper_row_to_lower_row_sends_down(self):
        game = InplaceGame(self.entries, 10)
        self.headless(game, 22)
        self.assertEqual(game.sent, ["RIGHT"] * 5 + ["DOWN"])
        self.assertEqual(game.index, 21)

    def test_wraps_left_with_extra_wait(self):
        # 2 列目の上段（#3）から最終列の上段（#39）へ：右なら 18 回、左なら 2 回（2 回目が回り込み）
        game = InplaceGame(self.entries, 2)
        result = self.headless(game, 39)
        self.assertEqual(game.sent, ["LEFT", "LEFT"])
        self.assertEqual(game.index, 38)
        self.assertIn("verify=match", result)
        self.assertIn(0.45, [round(value, 3) for value in self.fake_time.sleeps])

    def test_already_on_target_sends_nothing(self):
        game = InplaceGame(self.entries, 20)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, [])
        self.assertIn("route=inplace", result)
        self.assertIn("verify=match", result)

    def test_correction_may_use_up_when_lower_row_is_read(self):
        # 上キーが取りこぼされて下の段に着いた：確かめで下の段と読めたので、上キーで直す
        game = InplaceGame(self.entries, 25, drop_first=1)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["UP", "LEFT", "LEFT", "UP"])
        self.assertEqual(game.index, 20)
        self.assertIn("verify=corrected", result)

    def test_unreadable_position_falls_back_to_reopen(self):
        game = InplaceGame(self.entries, 30)
        ocr = FlakyOcr(game, fail_reads=1)
        result = self.headless(game, 21, ocr=ocr)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("route=reopen", result)
        self.assertIn("verify=match", result)
        self.assertTrue(any(line.startswith("route: reopen") for line in self.logs))

    def test_duplicates_fall_back_to_reopen(self):
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        self.entries[30] = screen_tests.entry(30, **same)
        self.entries[34] = screen_tests.entry(34, **same)
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21)
        self.assertEqual(game.sent[:2], ["ESC", "RET"])
        self.assertIn("route=reopen", result)

    def test_frame_not_found_falls_back(self):
        # FH6 の画面がマイデザインでない（選択の枠が見つからない）：開き直す道へ。RET の後に枠が出る
        game = InplaceGame(self.entries, 30)
        game.blank = 8  # 始めに見るとき（probe：4 回 × 撮り方 2 通り）は枠が無い
        result = self.headless(game, 21)
        self.assertEqual(game.sent[:2], ["ESC", "RET"])
        self.assertIn("route=reopen", result)

    def test_without_reset_falls_back_to_counting_from_origin(self):
        game = InplaceGame(self.entries, 0)
        ocr = FlakyOcr(game, fail_reads=1)
        result = self.headless(game, 21, ocr=ocr, reset_origin=False)
        self.assertEqual(game.sent, ["RIGHT"] * 10)
        self.assertIn("route=origin", result)

    def test_setting_needs_position_check(self):
        # 位置の確かめが切なら、その場からの移動は使わない（今までと同じ）
        game = InplaceGame(self.entries, 0)
        result = self.headless(game, 22, screen_wait=False, verify_position=False)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10 + ["DOWN"])
        self.assertIn("route=reopen", result)
        self.assertEqual(game.grabs, [])

    def test_setting_off_behaves_as_before(self):
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21, inplace_move=False)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("route=reopen", result)
        self.assertFalse(any(line.startswith("route:") for line in self.logs))

    def test_up_is_never_sent_from_the_upper_row(self):
        # どの位置から・どの行き先へでも、上の段で上キーを送らず、下の段のまま回り込まない（InplaceGame が見張る）
        for start in (0, 1, 2, 3, 18, 19, 38, 39):
            for target in (1, 2, 3, 4, 20, 21, 37, 38, 39, 40):
                with self.subTest(start=start, target=target):
                    game = InplaceGame(self.entries, start)
                    self.fake_time = screen_tests.FakeTime()
                    result = self.headless(game, target)
                    self.assertEqual(game.index, target - 1)
                    self.assertIn("route=inplace", result)
                    self.assertNotIn("ESC", game.sent)

    def gui_worker(self, game, target: int, *, inplace: bool = True, ocr=None):
        finished: list[tuple] = []
        statuses: list[str] = []
        fake_self = types.SimpleNamespace(
            _should_abort=lambda: False,
            _sleep_abortable=self.fake_time.sleep,
            _set_status_threadsafe=statuses.append,
            _finish=lambda text, error=False, alert=False: finished.append((text, error, alert)),
        )
        plan = BRIDGE.build_plan(str(target), len(self.entries))
        patches = self.patches(game, ocr)
        for patch in patches:
            patch.start()
        try:
            assist = BRIDGE.ScreenAssist(1, plan, screen_wait=True, verify=True, log=lambda _text: None, inplace=inplace)
            BRIDGE.NavigatorApp._move_worker_keys(fake_self, assist, 1, "Forza Horizon 6", plan, 0.05, 0.0, 0.0, 0.4,
                                                  True, 0.0, 1.0)
        finally:
            for patch in reversed(patches):
                patch.stop()
        return finished, statuses

    def test_gui_worker_moves_in_place_and_says_so(self):
        game = InplaceGame(self.entries, 31)
        finished, statuses = self.gui_worker(game, 21)
        self.assertEqual(game.sent, ["UP"] + ["LEFT"] * 5)
        text, error, alert = finished[0]
        self.assertFalse(error)
        self.assertIn(BRIDGE.route_note(BRIDGE.InplaceStart("found", 31, 20), True), text)
        self.assertIn("#32", text)
        self.assertTrue(any(status.startswith("▲") for status in statuses))

    def test_gui_worker_fallback_says_why(self):
        game = InplaceGame(self.entries, 30)
        finished, _statuses = self.gui_worker(game, 21, ocr=FlakyOcr(game, fail_reads=1))
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        text = finished[0][0]
        self.assertIn(BRIDGE._("選択の枠の文字を読み取れませんでした"), text)
        self.assertFalse(finished[0][1])

    def test_gui_worker_setting_off_has_no_route_note(self):
        game = InplaceGame(self.entries, 0)
        finished, _statuses = self.gui_worker(game, 21, inplace=False)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertEqual(BRIDGE.route_note(None, True), "")
        self.assertNotIn("#001U", finished[0][0])


class InplaceSettingsTests(unittest.TestCase):
    def test_default_off_and_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "navigator-bridge-settings.json"
            with mock.patch.object(BRIDGE, "shared_move_settings_path", return_value=path):
                self.assertFalse(BRIDGE.load_shared_move_settings()["inplace_move"])
                # 前の版の設定ファイル（項目が無い）でも切
                path.write_text('{"interval_ms": 70, "verify_position": true}', encoding="utf-8")
                self.assertFalse(BRIDGE.load_shared_move_settings()["inplace_move"])
                BRIDGE.save_shared_move_settings({**BRIDGE.load_shared_move_settings(), "inplace_move": True})
                self.assertTrue(BRIDGE.load_shared_move_settings()["inplace_move"])
                # Organizer からの移動の指示は、保存してある入・切を使う（受け渡しで入・切は変えられない）
                args = BRIDGE.payload_to_args({"target": "5", "last_slot": 10, "inplace_move": False})
                self.assertTrue(args.inplace_move)
                self.assertTrue(BRIDGE.move_settings_from_args(args)["inplace_move"])
                path.write_text('{"inplace_move": "yes"}', encoding="utf-8")
                self.assertFalse(BRIDGE.load_shared_move_settings()["inplace_move"])

    def test_uri_cannot_turn_it_on(self):
        args = argparse.Namespace(uri="navigatorbridgeforfh6://move?target=12&last_slot=40&inplace_move=1&keys=UP")
        parsed = BRIDGE.apply_protocol_uri(args)
        self.assertFalse(hasattr(parsed, "inplace_move"))

    def test_assist_uses_inplace_only_with_position_check(self):
        plan = BRIDGE.build_plan("3", 10)
        on = BRIDGE.ScreenAssist(0, plan, screen_wait=True, verify=True, inplace=True, capture=object())
        self.assertTrue(on.inplace)
        self.assertFalse(BRIDGE.ScreenAssist(0, plan, screen_wait=True, verify=False, inplace=True, capture=object()).inplace)
        self.assertFalse(BRIDGE.ScreenAssist(0, plan, screen_wait=True, verify=True, capture=object()).inplace)

    def test_new_messages_have_english(self):
        source = screen_tests.BRIDGE_PATH.read_text(encoding="utf-8")
        for message in (
            "その場から移動する（マイデザインを開き直さない）",
            "（「移動後に位置を確かめて直す」が切のときは使えません）",
            "その場から移動: 移動の前に FH6 の画面で今の位置を読み、差の分だけ送ります（読めないときは上の計画）。",
            "FH6 の画面で今の位置を読んでいます…",
            "安全のため中止: 移動前にFH6として前面確認できなくなりました。",
            "マイデザインを開き直さず、FH6 の画面で読んだ今の位置から移動する（位置の確かめが入のときだけ）",
            "いつも #001U から移動する",
        ):
            with self.subTest(message=message[:20]):
                self.assertIn(f'_("{message}")', source)
                self.assertIn(message, BRIDGE.BRIDGE_EN)
        # 画面の説明の文も、英語がある
        for message in re.findall(r'_\("((?:[^"\\]|\\.)*その場から(?:[^"\\]|\\.)*)"\)', source):
            text = message.encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8") if "\\" in message else message
            with self.subTest(message=message[:30]):
                self.assertIn(text, BRIDGE.BRIDGE_EN)


if __name__ == "__main__":
    unittest.main()
