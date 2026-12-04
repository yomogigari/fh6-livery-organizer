"""Navigator Bridge のマイデザインの全件確認の試験（架空の並び。窓は出さず、キーも送りません）。"""
from __future__ import annotations

import unittest
from unittest import mock

from tests.test_navigator_bridge_screen import BRIDGE, FakeTime, SimGame, entry, make_assist, make_entries

ENTRIES = make_entries(41)


class FullCheckTests(unittest.TestCase):
    def run_check(self, shown=None, *, drop=(), abort_after=None, ignore_keys=False, entries=ENTRIES):
        """shown は FH6 の画面に出る並び。drop は、効かない右キーの番目。"""
        shown = list(entries if shown is None else shown)
        game = SimGame(shown, 0, ignore_keys=ignore_keys)
        presses = []

        def press(name):
            presses.append(name)
            if len(presses) not in drop:
                game.press(name)

        def read(number):
            index = game.index + number
            return [shown[index].title.upper(), shown[index].creator, shown[index].date] if index < len(shown) else []

        assist, fake_time = make_assist(game, entries, 1, ocr=mock.Mock(read=read))
        fake_time.abort_after = abort_after
        self.assertTrue(assist.probe())
        with mock.patch.object(BRIDGE, "check_tile_images", side_effect=lambda *_args, **_kwargs: list(range(8))):
            result = BRIDGE.FullCheck(assist, press, fake_time.sleep, 0.05).run()
        return result, presses

    def test_reads_every_paint_eight_at_a_time(self):
        result, presses = self.run_check()
        self.assertEqual((len(result.seen), result.missing, result.shifts, result.error), (41, [], [], ""))
        self.assertEqual(presses, ["RIGHT"] * 20)
        self.assertIn("41", BRIDGE.check_report(result, 65))

    def test_dropped_keys_do_not_skip_paints(self):
        result, _presses = self.run_check(drop={2, 3, 9})
        self.assertEqual((len(result.seen), result.missing, result.shifts), (41, [], []))

    def test_paint_missing_on_screen_is_reported(self):
        result, _presses = self.run_check(ENTRIES[:13] + ENTRIES[14:])
        self.assertEqual(result.missing, [13])
        self.assertEqual(len(result.shifts), 1)

    def test_unknown_paint_on_screen_shifts_the_order(self):
        result, _presses = self.run_check(ENTRIES[:13] + [entry(99, "まったく別の題名", "someone", "09/09/2025")] + ENTRIES[13:])
        self.assertEqual((len(result.seen), result.missing), (41, []))
        self.assertTrue(result.shifts)

    def test_renamed_creator_is_found_even_with_one_paint(self):
        shown = list(ENTRIES)
        shown[5] = entry(5, ENTRIES[5].title, "Brand New 77", ENTRIES[5].date)
        result, _presses = self.run_check(shown)
        self.assertEqual(result.renamed_creators, [(ENTRIES[5].creator, "Brand New 77")])

    def test_stops_when_the_screen_does_not_move_or_is_unknown(self):
        result, presses = self.run_check(ignore_keys=True)
        self.assertTrue(result.error)
        self.assertLess(len(presses), 30)
        strangers = [entry(i, f"別の物 {i * 7919}", "x", "01/01/2020") for i in range(41)]
        self.assertTrue(self.run_check(strangers)[0].error)

    def test_abort(self):
        result, _presses = self.run_check(abort_after=8)
        self.assertTrue(result.aborted)


if __name__ == "__main__":
    unittest.main()
