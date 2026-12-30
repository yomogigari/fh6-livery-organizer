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
    - #001 列で左を受けると最終列へ、最終列で右を受けると #001 列へ（同じ段で）回り込む。
      下の段のまま回り込んだら試験を失敗にする（lower_wrap=True のときだけ許す）。
    - 下の段から、下の段の無い最終列へ右で入ったら試験を失敗にする。
    """
    NAMES = {0x25: "LEFT", 0x27: "RIGHT", 0x28: "DOWN", 0x26: "UP"}

    def __init__(self, entries, index: int, *, lower_wrap: bool = False, **kwargs):
        super().__init__(entries, blank_after_ret=kwargs.pop("blank_after_ret", 5), **kwargs)
        self.index = index
        self.lower_wrap = lower_wrap
        self.ignore_after_ret = False

    def send_vk(self, vk: int) -> None:
        super().send_vk(vk)
        if vk == 0x0D:
            self.ignore_keys = self.ignore_after_ret  # 開き直すと、キーを受け付けるようになる

    def grab(self, rect, method=None):
        image = super().grab(rect, method)
        if self.blank > 0:
            return image
        # ペイントごとに違う絵：選択枠の中の、位置で決まる所に暗い帯を入れる
        layout = BRIDGE.tile_layouts(1600, 913)[0]
        left, top, right, bottom = (int(value) for value in layout.frame_rect("U" if self.index % 2 == 0 else "D"))
        data = bytearray(image.data)
        start = top + 20 + (self.index // 2) % 20 * 4
        for y in range(start - rect[1], start - rect[1] + 6):
            offset = y * image.width * 4
            data[offset + (left + 20 - rect[0]) * 4:offset + (right - 20 - rect[0]) * 4] = b"\x10" * ((right - left - 40) * 4)
        return BRIDGE.ScreenImage(image.width, image.height, bytes(data))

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
            elif row == 1 and not self.lower_wrap:
                raise AssertionError("下の段のまま回り込んだ")
            else:
                self.index = last_column * 2 + row
        elif name == "RIGHT":
            if column < last_column:
                if self.index + 2 >= total:
                    raise AssertionError("下の段から、下の段の無い最終列へ入った")
                self.index += 2
            elif row == 1 and not self.lower_wrap:
                raise AssertionError("下の段のまま回り込んだ")
            else:
                self.index = row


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
        self.assertEqual(BRIDGE.route_moves(96, 2, 0), [("LEFT", 47)])
        self.assertEqual(BRIDGE.wrap_press_number(20, [("LEFT", 5)]), 0)
        self.assertEqual(BRIDGE.wrap_press_number(20, [("RIGHT", 5)], 100), 0)
        self.assertEqual(BRIDGE.wrap_press_number(96, [("RIGHT", 2)]), 0)

    def test_right_wraps_from_the_last_column_to_the_first(self):
        # 100 件（最終列は 50 列目）。50 列目の上段から 2 列目の上段へ：左なら 48 回、右なら 50 列目→1 列目→2 列目の 2 回
        moves = BRIDGE.route_moves(98, 2, 100, allow_up=True)
        self.assertEqual(moves, [("RIGHT", 2)])
        self.assertEqual(BRIDGE.wrap_press_number(98, moves, 100), 1)
        # 48 列目の上段から 1 列目の上段へ：右 3 回（2 回目が回り込みの後… 48→49→50→1）
        moves = BRIDGE.route_moves(94, 0, 100, allow_up=True)
        self.assertEqual(moves, [("RIGHT", 3)])
        self.assertEqual(BRIDGE.wrap_press_number(94, moves, 100), 3)

    def test_example_498d_to_002d(self):
        # 999 件（最終列 500 列目は上段だけ）。#498D（996 番目）から #002D（4 番目）へ：
        # 左なら 496 回。右の回り込みは上の段を通る：上 → 右 4（499・500・回り込んで 1・2 列目）→ 下
        moves = BRIDGE.route_moves(995, 3, 999, allow_up=True)
        self.assertEqual(moves, [("UP", 1), ("RIGHT", 4), ("DOWN", 1)])
        self.assertEqual(BRIDGE.wrap_press_number(995, moves, 999), 3)
        # 件数が偶数でも、今は上の段を通る（下の段のまま回り込むことを、まだ本物で確認していない）
        self.assertEqual(BRIDGE.route_moves(995, 3, 1000, allow_up=True), [("UP", 1), ("RIGHT", 4), ("DOWN", 1)])
        # 下の段のまま回り込んでよいと決めたら（件数が偶数のときだけ）、下の段のまま右 4
        with mock.patch.object(BRIDGE, "WRAP_ON_LOWER_ROW", True):
            self.assertEqual(BRIDGE.route_moves(995, 3, 1000, allow_up=True), [("RIGHT", 4)])
            self.assertEqual(BRIDGE.route_moves(995, 3, 999, allow_up=True), [("UP", 1), ("RIGHT", 4), ("DOWN", 1)])

    def test_picks_the_fewest_of_four_directions(self):
        # 開始位置 × 行き先の総当たりで、送るキーの数が 4 通り（右・左・右の回り込み・左の回り込み）の最小になっていること。
        # 回り込みは上の段で通るので、下の段どうしの回り込みは上・下の 2 つが増える
        for total in (39, 40):
            last = (total - 1) // 2
            for actual in range(total):
                for expected in range(total):
                    a, e = actual // 2, expected // 2
                    ra, re_ = actual % 2, expected % 2
                    row_keys = 0 if ra == re_ else 1
                    options = [e - a + row_keys] * (e >= a) + [a - e + row_keys] * (e <= a)
                    wrap_extra = 2 if ra == 1 and re_ == 1 else row_keys
                    options += [last - a + 1 + e + wrap_extra] * (e < a) + [a + 1 + last - e + wrap_extra] * (e > a)
                    moves = BRIDGE.route_moves(actual, expected, total, allow_up=True)
                    with self.subTest(total=total, actual=actual, expected=expected):
                        self.assertEqual(sum(count for _name, count in moves), min(options))
                        self.assertLessEqual(sum(count for name, count in moves if name == "UP"), 1)
                        self.assertLessEqual(sum(count for name, count in moves if name == "DOWN"), 1)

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
        # 上キーを使えないなら、下の段からの回り込みはしない（回り込まない右へ）
        self.assertEqual(BRIDGE.route_moves(3, 97, 100), [("RIGHT", 47)])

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
    """ウィンドウを表示しない移動と、Bridge の画面からの移動の、その場からの道。"""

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
        # 下の段に着いたと確認で読めた：上キーで直す
        game = InplaceGame(self.entries, 25)
        assist, fake_time = screen_tests.make_assist(game, self.entries, 21)
        assist.inplace = True
        assist.probe(fake_time.sleep)
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05)
        self.assertEqual(game.pressed, ["UP", "LEFT", "LEFT"])
        self.assertEqual(game.index, 20)
        self.assertEqual(outcome.status, "corrected")

    def test_first_key_dropped_is_sent_again(self):
        # 最初の左が取りこぼされた：画面が動かないので 1 回だけ送り直し、続きを送る
        game = InplaceGame(self.entries, 30, drop_first=1)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["LEFT"] * 6)
        self.assertEqual(game.index, 20)
        self.assertIn("route=inplace", result)
        self.assertIn("verify=match", result)

    def test_ignored_keys_reopen_soon(self):
        # ペイントを削除した直後など、FH6 がキーを受け付けない：残りのキーを送らず、開き直して移動する
        for start, first in ((30, ["LEFT", "LEFT"]), (31, ["UP"])):
            with self.subTest(start=start):
                game = InplaceGame(self.entries, start, ignore_keys=True)
                self.fake_time = screen_tests.FakeTime()
                result = self.headless(game, 21)
                self.assertEqual(game.sent, first + ["ESC", "RET"] + ["RIGHT"] * 10)
                self.assertEqual(game.index, 20)
                self.assertIn("route=reopen", result)
                self.assertIn("verify=match", result)

    def test_ignored_keys_without_reset_stop(self):
        game = InplaceGame(self.entries, 30, ignore_keys=True)
        with self.assertRaises(BRIDGE.PositionCheckError) as caught:
            self.headless(game, 21, reset_origin=False)
        self.assertEqual(game.sent, ["LEFT", "LEFT"])
        self.assertEqual(str(caught.exception), BRIDGE.keys_ignored_message())
        self.assertIn(BRIDGE.keys_ignored_message(), BRIDGE.BRIDGE_EN)

    def assert_stops_without_keys(self, game, ocr=None, **changes):
        with self.assertRaises(BRIDGE.PositionCheckError) as caught:
            self.headless(game, 21, ocr=ocr, **changes)
        self.assertEqual(game.sent, [])
        self.assertTrue(any(line.startswith("route: stopped") for line in self.logs))
        return str(caught.exception)

    def test_unreadable_frame_is_read_again(self):
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21, ocr=FlakyOcr(game, fail_reads=2))
        self.assertEqual(game.sent, ["LEFT"] * 5)
        self.assertIn("route=inplace", result)

    def test_unreadable_frame_reopens_after_retries(self):
        # 枠はあるのに、読み直しても文字を読めない：開き直して移動する
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21, ocr=FlakyOcr(game, fail_reads=3))
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("route=reopen", result)
        self.assertIn("verify=match", result)

    def test_misread_title_with_known_date_reopens(self):
        # 日付は保存データにあるが、題名を読み違えた
        date = self.entries[30].date
        game = InplaceGame(self.entries, 30)
        exact = screen_tests.SimOcr(game)
        exact.read = lambda _image: (["%%%%", date] if game.index == 30
                                     else screen_tests.SimOcr.read(exact, _image))
        result = self.headless(game, 21, ocr=exact)
        self.assertEqual(game.sent[:2], ["ESC", "RET"])
        self.assertIn("verify=match", result)

    def test_date_misread_by_one_language_is_still_found(self):
        # 言語ごとの 2 回の読み取りの片方だけが日付を読み違えた・両方が読み違えた：どちらも今の位置は分かる
        entry = self.entries[30]
        wrong = f"{entry.date[:3]}{'01' if entry.date[3:5] != '01' else '02'}{entry.date[5:]}"
        for first in (entry.date, wrong):
            with self.subTest(first=first):
                game = InplaceGame(self.entries, 30)
                ocr = screen_tests.SimOcr(game)
                ocr.read = lambda image, first=first: (
                    [entry.creator, first, entry.title.upper(), entry.creator, wrong] if game.index == 30
                    else screen_tests.SimOcr.read(ocr, image))
                result = self.headless(game, 21, ocr=ocr)
                self.assertEqual(game.sent, ["LEFT"] * 5)
                self.assertIn("route=inplace", result)

    def test_date_separators_may_be_misread(self):
        for line in ("17/07/2026", "17/0712026", "1710712026", "17ア07/2026", "17072026", "17 / 07 / 2026", "17/072026"):
            with self.subTest(line=line):
                self.assertEqual(BRIDGE.extract_tile_date([line]), "17/07/2026")
        for line in ("99/99/2026", "Ver2 2026", "FORZA 6"):
            with self.subTest(line=line):
                self.assertEqual(BRIDGE.extract_tile_date([line]), "")

    def test_title_and_creator_with_a_broken_date_are_enough(self):
        # 日付の行はあるが日付の形に読めない：題名と作成者がよく合えば位置が分かる
        entry = self.entries[30]
        game = InplaceGame(self.entries, 30)
        ocr = screen_tests.SimOcr(game)
        ocr.read = lambda image: ([entry.title.upper(), entry.creator, "1 ア 012026"] if game.index == 30
                                  else screen_tests.SimOcr.read(ocr, image))
        result = self.headless(game, 21, ocr=ocr)
        self.assertEqual(game.sent, ["LEFT"] * 5)
        self.assertIn("route=inplace", result)

    def test_unknown_design_with_a_date_reopens(self):
        # 日付のある枠だが、どれとも合わない：読み取りの失敗と見なして開き直す
        game = InplaceGame(self.entries, 30)
        ocr = screen_tests.SimOcr(game)
        ocr.read = lambda image: (["QQQQQQQQ", "ZZZZ", "31/01/2020"] if game.index == 30
                                  else screen_tests.SimOcr.read(ocr, image))
        result = self.headless(game, 21, ocr=ocr)
        self.assertEqual(game.sent[:2], ["ESC", "RET"])
        self.assertIn("verify=match", result)

    def test_unreadable_frame_without_reset_stops_without_keys(self):
        game = InplaceGame(self.entries, 30)
        message = self.assert_stops_without_keys(game, ocr=FlakyOcr(game, fail_reads=3), reset_origin=False)
        self.assertIn("マイデザイン", message)

    def test_other_screen_without_frame_stops_without_keys(self):
        # 枠の無い画面（マイデザイン以外の画面）
        game = InplaceGame(self.entries, 30)
        game.blank = 10 ** 6
        self.assert_stops_without_keys(game)
        game = InplaceGame(self.entries, 30)
        game.blank = 10 ** 6
        self.assert_stops_without_keys(game, reset_origin=False)

    def test_frame_that_matches_no_design_stops_without_keys(self):
        # 枠はあるが、中身が保存データのどれとも合わない（ほかの画面の見た目）
        class OtherScreenOcr:
            def read(self, _image):
                return ["CREATIVE HUB", "Search results", "Sort by"]

        game = InplaceGame(self.entries, 30)
        message = self.assert_stops_without_keys(game, ocr=OtherScreenOcr())
        self.assertIn("CREATIVE HUB / Search results / Sort by", message)

    def test_title_without_date_is_not_enough_to_call_it_my_designs(self):
        # 題名だけ合い、日付の無い枠（マイバイナルグループのような見た目）は、マイデザインだと言わない
        title = self.entries[30].title

        class TitleOnlyOcr:
            def read(self, _image):
                return [title.upper(), "Maker2"]

        game = InplaceGame(self.entries, 30)
        self.assert_stops_without_keys(game, ocr=TitleOnlyOcr())

    def test_no_save_data_stops_without_keys(self):
        game = InplaceGame(self.entries, 30)
        self.entries = []
        self.assert_stops_without_keys(game, last_slot=40)

    def test_known_start_skips_reading_for_the_next_move(self):
        # 続けて届いた移動：前の移動で着いた位置から、文字を読み直さずに送る（確認は残す）
        game = InplaceGame(self.entries, 30)
        ocr = screen_tests.SimOcr(game)
        chain: dict = {}
        self.run_with_chain(game, ocr, chain, 21)
        self.assertEqual(chain["arrived"], (self.entries[20].livery_id, 20))
        reads_before = ocr.reads
        result = self.run_with_chain(game, ocr, chain, 25)
        self.assertEqual(game.sent, ["LEFT"] * 5 + ["RIGHT"] * 2)
        self.assertIn("verify=match", result)
        self.assertTrue(any("known start index=20" in line for line in self.logs))
        # 読んだのは着いた後の確認の分だけ
        self.assertEqual(ocr.reads - reads_before, 1)

    def test_known_start_is_not_used_when_the_row_differs(self):
        game = InplaceGame(self.entries, 30)
        ocr = screen_tests.SimOcr(game)
        chain = {"arrived": (self.entries[20].livery_id, 20)}
        game.index = 21  # 間に下の段へ動かされた
        self.run_with_chain(game, ocr, chain, 25)
        self.assertEqual(game.sent, ["UP", "RIGHT", "RIGHT"])
        self.assertFalse(any("known start" in line for line in self.logs))

    def run_with_chain(self, game, ocr, chain, target):
        values = dict(target=str(target), last_slot=len(self.entries), interval_ms=50.0, switch_delay_ms=0.0,
                      turn_delay_ms=0.0, wrap_delay_ms=400.0, reset_origin=True, reset_esc_delay_ms=0.0,
                      reset_ret_delay_ms=1000.0, screen_wait=True, verify_position=True, inplace_move=True, livery="")
        patches = self.patches(game, ocr)
        for patch in patches:
            patch.start()
        try:
            return BRIDGE.execute_headless_move(argparse.Namespace(**values), chain)
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_duplicates_fall_back_to_reopen(self):
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        self.entries[30] = screen_tests.entry(30, **same)
        self.entries[34] = screen_tests.entry(34, **same)
        game = InplaceGame(self.entries, 30)
        result = self.headless(game, 21)
        self.assertEqual(game.sent[:2], ["ESC", "RET"])
        self.assertIn("route=reopen", result)

    def test_duplicates_without_reset_count_from_origin(self):
        # マイデザインだと分かったが位置を決めきれない：開き直さない設定なら #001U にいるとして数える（今までと同じ）
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        self.entries[0] = screen_tests.entry(0, **same)
        self.entries[4] = screen_tests.entry(4, **same)
        game = InplaceGame(self.entries, 0)
        result = self.headless(game, 21, reset_origin=False)
        self.assertEqual(game.sent, ["RIGHT"] * 10)
        self.assertIn("route=origin", result)

    def test_setting_needs_position_check(self):
        # 位置の確認が切なら、その場からの移動は使わない（今までと同じ）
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
        # どの位置から・どの行き先へでも、上の段で上キーを送らず、下の段のまま回り込まず、
        # 下の段から下の段の無い最終列へ入らない（InplaceGame が見張る）。件数が偶数・奇数の両方
        full = self.entries
        for total in (40, 39):
            self.entries = full[:total]
            picks = sorted({0, 1, 2, 3, 4, 5, 18, 19, total - 4, total - 3, total - 2, total - 1})
            for start in picks:
                for target in picks:
                    with self.subTest(total=total, start=start, target=target + 1):
                        game = InplaceGame(self.entries, start)
                        self.fake_time = screen_tests.FakeTime()
                        result = self.headless(game, target + 1)
                        self.assertEqual(game.index, target)
                        self.assertIn("route=inplace", result)
                        self.assertIn("verify=match", result)
                        self.assertNotIn("ESC", game.sent)

    def test_right_wrap_in_the_flow(self):
        # 40 件。最終列の上段（#39）から 2 列目の上段（#3）へ：右 2 回（1 回目が回り込み）。回り込みの後に追加の待ち
        game = InplaceGame(self.entries, 38)
        result = self.headless(game, 3)
        self.assertEqual(game.sent, ["RIGHT", "RIGHT"])
        self.assertIn("verify=match", result)
        self.assertIn(0.45, [round(value, 3) for value in self.fake_time.sleeps])

    def gui_worker(self, game, target: int, *, inplace: bool = True, ocr=None, known_start=None):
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
            assist.known_start = known_start
            self.last_self = fake_self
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

    def test_gui_worker_stops_on_other_screen(self):
        game = InplaceGame(self.entries, 30)
        game.blank = 10 ** 6
        finished, _statuses = self.gui_worker(game, 21)
        self.assertEqual(game.sent, [])
        self.assertEqual(finished[0][1:], (True, True))

    def test_gui_worker_reopens_when_keys_are_ignored_or_unreadable(self):
        for kwargs, fails, first in ((dict(ignore_keys=True), 0, ["LEFT", "LEFT"]), ({}, 3, [])):
            with self.subTest(fails=fails):
                game = InplaceGame(self.entries, 30, **kwargs)
                self.fake_time = screen_tests.FakeTime()
                finished, _statuses = self.gui_worker(game, 21, ocr=FlakyOcr(game, fail_reads=fails))
                self.assertEqual(game.sent, first + ["ESC", "RET"] + ["RIGHT"] * 10)
                self.assertEqual(game.index, 20)
                self.assertFalse(finished[0][1])

    def test_gui_worker_fallback_says_why(self):
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        self.entries[30] = screen_tests.entry(30, **same)
        self.entries[34] = screen_tests.entry(34, **same)
        game = InplaceGame(self.entries, 30)
        finished, _statuses = self.gui_worker(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        text = finished[0][0]
        self.assertIn(BRIDGE._("同じタイトル・日付のペイントが並んでいて、今の位置を決められませんでした"), text)
        self.assertFalse(finished[0][1])

    def test_gui_worker_remembers_arrival_and_uses_known_start(self):
        game = InplaceGame(self.entries, 30)
        finished, _statuses = self.gui_worker(game, 21)
        self.assertEqual(self.last_self._last_arrival, (self.entries[20].livery_id, 20))
        finished, _statuses = self.gui_worker(game, 25, known_start=self.last_self._last_arrival)
        self.assertIn(BRIDGE.route_note(BRIDGE.InplaceStart("found", 20, 24, known=True), True), finished[0][0])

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
            "（「移動後に位置を確認して補正する」がオフのときは使えません）",
            "その場から移動: 移動の前に FH6 の画面で今の位置を読み、差の分だけ送ります（位置だけ決めきれないときは上の計画。マイデザインだと確認できないときは中止します）。",
            "FH6 の画面で今の位置を読んでいます…",
            "安全のため中止: 移動前にFH6として前面確認できなくなりました。",
            "マイデザインを開き直さず、FH6 の画面で読んだ今の位置から移動する（位置の確認がオンのときだけ）",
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
