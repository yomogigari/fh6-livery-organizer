"""Navigator Bridge の「マイバイナルグループでの移動」と「画面の作成者の名前の記録」の試験。

画面の画像・保存のデータ・名前は、この試験の中で作った架空の物だけを使います。
窓は出しません。キーも送りません（送る係は、位置を数えるだけの見せかけに差し替えます）。
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import test_navigator_bridge_screen as screen_tests

BRIDGE = screen_tests.BRIDGE
VINYL = BRIDGE.VINYL_GROUPS_SCREEN
MY = BRIDGE.MY_DESIGNS_SCREEN

BACKGROUND = bytes((30, 30, 30, 255))
LIME = bytes((40, 230, 160, 255))  # BGRA：黄緑（R 160・G 230・B 40）
GRAY = bytes((90, 90, 90, 255))


def make_vinyl_screen(width: int, height: int, row: str | None, *, color: bytes = LIME):
    """マイバイナルグループの画面に似せた架空の画像（灰色の題名の帯・暗い縮小画像・黄緑の太い枠）。"""
    layout = BRIDGE.tile_layouts(width, height, VINYL)[0]
    thick = max(3, int(round(6 * layout.scale)))
    frame = None
    if row is not None:
        frame = tuple(int(round(value)) for value in layout.frame_rect(row))
    rows = []
    for y in range(height):
        line = bytearray(BACKGROUND * width)
        if frame and frame[1] <= y < frame[3]:
            left, top, right, bottom = frame
            if y < top + thick or y >= bottom - thick:
                line[left * 4:right * 4] = color * (right - left)
            else:
                line[left * 4:(left + thick) * 4] = color * thick
                line[(right - thick) * 4:right * 4] = color * thick
                if y < top + int((bottom - top) * 0.2):
                    line[(left + thick) * 4:(right - thick) * 4] = GRAY * (right - left - 2 * thick)
        rows.append(bytes(line))
    return BRIDGE.ScreenImage(width, height, b"".join(rows))


def vinyl_entries(count: int = 12):
    return [BRIDGE.DesignEntry(livery_id=f"LayerGroup_{index:08x}-0000-4000-8000-000000000000",
                               title=f"Sample Group {index:02d} Emblem", creator=f"Maker{index % 3}", date="")
            for index in range(count)]


class VinylGame(screen_tests.WiredGame):
    """ESC・RET を受けるマイバイナルグループの見せかけ。ret_keeps_position なら、開き直しても位置が変わらない。"""

    def __init__(self, entries, index: int = 0, *, ret_keeps_position: bool = False, **kwargs):
        super().__init__(entries, **kwargs)
        self.screens = {row: make_vinyl_screen(1600, 913, row) for row in ("U", "D")}
        self.blank_screen = make_vinyl_screen(1600, 913, None)
        self.frames = [self.screens["U"]]
        self.index = index
        self.ret_keeps_position = ret_keeps_position

    def send_vk(self, vk: int) -> None:
        keep = self.index
        super().send_vk(vk)
        if vk == 0x0D and self.ret_keeps_position:
            self.index = keep


class FrameColorTests(unittest.TestCase):
    def test_lime_frame_is_found_only_with_the_vinyl_profile(self):
        image = make_vinyl_screen(1600, 913, "D")
        vinyl_layout = BRIDGE.tile_layouts(1600, 913, VINYL)[0]
        rect = vinyl_layout.column_rect()
        sight = BRIDGE.look_for_selection(image.crop(*rect), vinyl_layout, rect)
        self.assertIsNotNone(sight)
        self.assertEqual(sight.row, "D")
        my_layout = BRIDGE.tile_layouts(1600, 913, MY)[0]
        self.assertIsNone(BRIDGE.look_for_selection(image.crop(*rect), my_layout, rect))

    def test_my_designs_yellow_is_unchanged(self):
        image = screen_tests.make_screen(1600, 913, "U")
        layout = BRIDGE.tile_layouts(1600, 913)[0]
        rect = layout.column_rect()
        self.assertEqual(layout.profile, MY)
        self.assertIsNotNone(BRIDGE.look_for_selection(image.crop(*rect), layout, rect))

    def test_vinyl_text_image_is_title_band_only(self):
        layout = BRIDGE.tile_layouts(1600, 913, VINYL)[0]
        rect = layout.column_rect()
        sight = BRIDGE.look_for_selection(make_vinyl_screen(1600, 913, "U").crop(*rect), layout, rect)
        self.assertEqual(sight.text_image().height, sight.title_band().height)

    def test_values_to_tune_are_in_one_profile(self):
        source = screen_tests.BRIDGE_PATH.read_text(encoding="utf-8")
        section = source[source.index("VINYL_GROUPS_SCREEN = ScreenProfile("):]
        section = section[:section.index("\n)\n")]
        self.assertEqual(section.count("要合わせ"), 7)


def write_group(root: Path, snapshot: str, name: str, title: str, *, with_data: bool = True) -> None:
    folder = root / snapshot / "ContainersRoot" / name
    folder.mkdir(parents=True)

    def text(value: str) -> bytes:
        return struct.pack("<I", len(value)) + value.encode("utf-16le")

    header = struct.pack("<I", 7) + text(title) + text("") + struct.pack("<HBB", 2026, 11, 0)
    header += struct.pack("<6HI", 0, 30, 12, 0, 0, 0, 0) + b"\x00" * 8 + text("Maker")
    (folder / "header").write_bytes(header)
    if with_data:
        (folder / "C_group").write_bytes(b"\x00")


class SaveDataTests(unittest.TestCase):
    def test_groups_in_fh6_order_from_current_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_group(root, "current", "LayerGroup_b0000000-0000", "Second")
            write_group(root, "current", "LayerGroup_A0000000-0000", "First")
            write_group(root, "current", "LayerGroup_c0000000-0000", "No data", with_data=False)
            write_group(root, "3", "LayerGroup_00000000-0000", "Old snapshot")
            entries = BRIDGE.load_vinyl_group_entries(root)
            self.assertEqual([entry.title for entry in entries], ["First", "Second"])
            self.assertEqual(entries[0].livery_id, "LayerGroup_A0000000-0000")
            self.assertEqual((entries[0].creator, entries[0].date), ("Maker", "30/11/2026"))
            self.assertEqual(BRIDGE.load_screen_entries(VINYL, root), entries)
            self.assertEqual(BRIDGE.load_screen_entries(MY, root), [])


class HandoffTests(unittest.TestCase):
    def parse(self, query: str):
        args = argparse.Namespace(uri=f"navigatorbridgeforfh6://move?target=3&last_slot=12&{query}")
        return BRIDGE.apply_protocol_uri(args)

    def test_uri_screen_and_group(self):
        args = self.parse("screen=vinyl-groups&group=LayerGroup_abc-123")
        self.assertEqual((args.screen, args.group, args.livery), ("vinyl-groups", "LayerGroup_abc-123", ""))
        args = self.parse("group=LayerGroup_abc-123")
        self.assertEqual((args.screen, args.group), ("my-designs", ""))
        for bad in ("group=..%5Cx", "group=LayerGroup_a%2Fb", "group=Livery_0300_20260401000000"):
            with self.subTest(query=bad):
                self.assertEqual(self.parse("screen=vinyl-groups&" + bad).group, "")
        with self.assertRaises(ValueError):
            self.parse("screen=garage")

    def test_ipc_payload_keeps_screen_and_group(self):
        args = argparse.Namespace(target="3", last_slot=12, livery="", screen="vinyl-groups",
                                  group="LayerGroup_abc-123", autostart=True)
        payload = BRIDGE._args_to_ipc_payload(args)
        self.assertEqual((payload["screen"], payload["group"]), ("vinyl-groups", "LayerGroup_abc-123"))
        back = BRIDGE.payload_to_args(payload)
        self.assertEqual((back.screen, back.group), ("vinyl-groups", "LayerGroup_abc-123"))
        old = BRIDGE.payload_to_args({"target": "1", "last_slot": 2})
        self.assertEqual((old.screen, old.group), ("my-designs", ""))

    def test_command_line_screen_and_group(self):
        argv = ["bridge", "--target", "3", "--last-slot", "12", "--screen", "vinyl-groups", "--group", "LayerGroup_abc-1"]
        with mock.patch.object(BRIDGE.sys, "argv", argv), \
                mock.patch.object(BRIDGE, "load_shared_move_settings", return_value=dict(BRIDGE.SHARED_MOVE_SETTINGS_DEFAULTS)):
            args = BRIDGE.parse_args()
        self.assertEqual((args.screen, args.group), ("vinyl-groups", "LayerGroup_abc-1"))
        argv = ["bridge", "--target", "3", "--last-slot", "12", "--group", "LayerGroup_abc-1"]
        with mock.patch.object(BRIDGE.sys, "argv", argv), \
                mock.patch.object(BRIDGE, "load_shared_move_settings", return_value=dict(BRIDGE.SHARED_MOVE_SETTINGS_DEFAULTS)):
            args = BRIDGE.parse_args()
        self.assertEqual((args.screen, args.group), ("my-designs", ""))

    def test_keys_stay_limited(self):
        self.assertEqual(BRIDGE.ALLOWED_INTERNAL_SEND_VKS,
                         frozenset({BRIDGE.VK_ESCAPE, BRIDGE.VK_LEFT, BRIDGE.VK_RIGHT, BRIDGE.VK_DOWN, BRIDGE.VK_UP,
                                    BRIDGE.VK_RETURN}))
        # マイバイナルグループでは、その場からの移動を使わない（上キーを送る道に入らない）
        self.assertFalse(VINYL.allow_inplace)
        assist = BRIDGE.ScreenAssist(0, BRIDGE.build_plan("3", 6), screen_wait=True, verify=True, screen=VINYL,
                                     inplace=True, capture=object(), log=lambda _text: None)
        self.assertFalse(assist.inplace)


class SimVinylOcr:
    def __init__(self, game, screen_creator=None):
        self.game = game
        self.screen_creator = screen_creator

    def read(self, _image):
        current = self.game.entries[self.game.index]
        return [current.title.upper(), self.screen_creator or current.creator]


class VinylMoveFlowTests(unittest.TestCase):
    def setUp(self):
        self.entries = vinyl_entries(12)
        self.fake_time = screen_tests.FakeTime()
        self.sightings: list[tuple] = []

    def patches(self, game, ocr=None):
        real_assist = BRIDGE.ScreenAssist

        def factory(hwnd, plan, **kwargs):
            return real_assist(hwnd, plan, capture=game, ocr=ocr or SimVinylOcr(game),
                               entries_loader=lambda: self.entries, clock=self.fake_time.clock,
                               sightings=lambda *values: self.sightings.append(values), **kwargs)

        return (
            mock.patch.object(BRIDGE, "ScreenAssist", side_effect=factory),
            mock.patch.object(BRIDGE, "find_fh6_windows", return_value=[(1, "Forza Horizon 6")]),
            mock.patch.object(BRIDGE, "activate_fh6_window_confirmed", return_value=True),
            mock.patch.object(BRIDGE, "is_foreground_fh6_window", return_value=True),
            mock.patch.object(BRIDGE, "_send_allowed_vk", side_effect=game.send_vk),
            mock.patch.object(BRIDGE, "save_shared_move_settings"),
            mock.patch.object(BRIDGE, "bridge_log"),
            mock.patch.object(BRIDGE.time, "sleep", side_effect=self.fake_time.sleep),
        )

    def headless(self, game, target: int, ocr=None, **changes) -> str:
        values = dict(target=str(target), last_slot=len(self.entries), interval_ms=50.0, switch_delay_ms=0.0,
                      turn_delay_ms=0.0, wrap_delay_ms=0.0, reset_origin=True, reset_esc_delay_ms=0.0,
                      reset_ret_delay_ms=1000.0, screen_wait=True, verify_position=True, livery="",
                      screen="vinyl-groups", group=self.entries[target - 1].livery_id)
        values.update(changes)
        patches = self.patches(game, ocr)
        for patch in patches:
            patch.start()
        try:
            return BRIDGE.execute_headless_move(argparse.Namespace(**values))
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_moves_and_confirms_in_vinyl_groups(self):
        game = VinylGame(self.entries, 4)
        result = self.headless(game, 6)
        self.assertEqual(game.sent, ["ESC", "RET", "RIGHT", "RIGHT", "DOWN"])
        self.assertEqual(game.index, 5)
        self.assertIn("verify=match", result)

    def test_no_keys_at_all_when_the_frame_is_not_seen(self):
        game = VinylGame(self.entries)
        game.screens = {row: make_vinyl_screen(1600, 913, None) for row in ("U", "D")}
        with self.assertRaises(BRIDGE.PositionCheckError):
            self.headless(game, 6)
        self.assertEqual(game.sent, [])

    def test_no_keys_when_the_check_is_off(self):
        game = VinylGame(self.entries)
        with self.assertRaises(BRIDGE.PositionCheckError):
            self.headless(game, 6, verify_position=False)
        self.assertEqual(game.sent, [])

    def test_reopen_is_not_read_again_by_default(self):
        self.assertFalse(BRIDGE.VINYL_GROUPS_SCREEN.confirm_origin_text)

    def test_stops_before_moving_when_reopen_keeps_the_old_position(self):
        game = VinylGame(self.entries, 4, ret_keeps_position=True)
        checking = dataclasses.replace(BRIDGE.VINYL_GROUPS_SCREEN, confirm_origin_text=True)
        with mock.patch.dict(BRIDGE.SCREEN_PROFILES, {"vinyl-groups": checking}),                 self.assertRaises(BRIDGE.PositionCheckError) as caught:
            self.headless(game, 6)
        self.assertEqual(game.sent, ["ESC", "RET"])
        self.assertIn("#5", str(caught.exception))

    def test_unverified_result_is_reported(self):
        class Blind:
            def read(self, _image):
                return None

        game = VinylGame(self.entries, 0)
        with self.assertRaises(BRIDGE.PositionCheckError):
            self.headless(game, 6, ocr=Blind())
        self.assertEqual(game.sent, ["ESC", "RET", "RIGHT", "RIGHT", "DOWN"])

    def test_gui_worker_stops_without_frame(self):
        import types
        finished: list[tuple] = []
        fake_self = types.SimpleNamespace(
            _should_abort=lambda: False, _sleep_abortable=self.fake_time.sleep,
            _set_status_threadsafe=lambda _text: None,
            _finish=lambda text, error=False, alert=False: finished.append((text, error, alert)),
        )
        game = VinylGame(self.entries)
        game.screens = {row: make_vinyl_screen(1600, 913, None) for row in ("U", "D")}
        plan = BRIDGE.build_plan("6", len(self.entries))
        patches = self.patches(game)
        for patch in patches:
            patch.start()
        try:
            assist = BRIDGE.ScreenAssist(1, plan, screen_wait=True, verify=True, log=lambda _text: None, screen=VINYL)
            BRIDGE.NavigatorApp._move_worker_keys(fake_self, assist, 1, "Forza Horizon 6", plan, 0.05, 0.0, 0.0, 0.0,
                                                  True, 0.0, 1.0)
        finally:
            for patch in reversed(patches):
                patch.stop()
        self.assertEqual(game.sent, [])
        self.assertEqual(finished[0][1:], (True, True))

    def test_creator_seen_on_screen_is_recorded(self):
        game = VinylGame(self.entries, 0)
        self.headless(game, 6, ocr=SimVinylOcr(game, screen_creator="Noward774"))
        self.assertEqual(self.sightings, [("Maker2", "Noward774", self.entries[5].livery_id, "vinyl-groups")])


class CreatorNameTests(unittest.TestCase):
    def entry(self, creator="ponkichi212121"):
        return BRIDGE.DesignEntry(livery_id="Livery_0300_20260401000000", title="KAREN944T", creator=creator,
                                  date="19/08/2026")

    def test_different_name_after_the_title_line(self):
        lines = ["KAREN944T", "Noward774", "19/08/2026"]
        self.assertEqual(BRIDGE.screen_creator_name(lines, self.entry()), "Noward774")

    def test_same_or_misread_names_are_not_candidates(self):
        for screen, header in (("ponkichi212121", "ponkichi212121"), ("PONKICHI212121", "ponkichi212121"),
                               ("ponkichl2l2l2l", "ponkichi212121"), ("AkiYaehGuy", "AklYaehGuy"),
                               ("Zackey0729", "ZackeyO729"), ("Kamikaze S7", "Kamikaze 57")):
            with self.subTest(screen=screen):
                self.assertEqual(BRIDGE.screen_creator_name(["KAREN944T", screen], self.entry(header)), "")

    def test_unusable_lines_are_not_candidates(self):
        for lines in (["KAREN944T"], ["SOMETHING ELSE", "Noward774"], ["KAREN944T", "19/08/2026"],
                      ["KAREN944T", "ノワード"], ["KAREN944T", "KAREN944T 2"], ["KAREN944T", "ab"]):
            with self.subTest(lines=lines):
                self.assertEqual(BRIDGE.screen_creator_name(lines, self.entry()), "")

    def test_sightings_are_counted_per_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sightings.json"
            BRIDGE.record_creator_sighting("ponkichi212121", "Noward774", "Livery_0300_20260401000000",
                                           "my-designs", path=path, now="2026-12-02T10:00:00")
            BRIDGE.record_creator_sighting("ponkichi212121", "Noward774", "Livery_0300_20260401000000",
                                           "my-designs", path=path, now="2026-12-02T11:00:00")
            BRIDGE.record_creator_sighting("ponkichi212121", "Other1", "", "", path=path, now="2026-12-02T09:00:00")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], 1)
            first = data["sightings"][0]
            self.assertEqual((first["header"], first["screen"], first["count"]), ("ponkichi212121", "Noward774", 2))
            self.assertEqual((first["first_seen"], first["last_seen"]), ("2026-12-02T10:00:00", "2026-12-02T11:00:00"))
            self.assertEqual(first["items"], ["Livery_0300_20260401000000"])
            self.assertEqual(len(data["sightings"]), 2)
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(BRIDGE.load_creator_sightings(path), [])

    def test_sightings_live_next_to_the_shared_move_settings(self):
        self.assertEqual(BRIDGE.creator_sightings_path().parent, BRIDGE.shared_move_settings_path().parent)
        self.assertEqual(BRIDGE.creator_sightings_path().name, "navigator-bridge-creator-sightings.json")

    def test_verify_records_a_different_creator_once(self):
        entries = screen_tests.make_entries(40)
        game = screen_tests.SimGame(entries, 20)
        seen: list[tuple] = []

        class Ocr:
            def read(self, _image):
                current = game.entries[game.index]
                return [current.title.upper(), "NewName77", current.date]

        plan = BRIDGE.build_plan("21", 40)
        fake_time = screen_tests.FakeTime()
        assist = BRIDGE.ScreenAssist(0, plan, screen_wait=True, verify=True, capture=game, ocr=Ocr(),
                                     entries_loader=lambda: entries, clock=fake_time.clock,
                                     sightings=lambda *values: seen.append(values))
        assist.start_background()
        self.assertTrue(assist.probe())
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05, 0.2)
        self.assertEqual(outcome.status, "match")
        self.assertEqual(seen, [(entries[20].creator, "NewName77", entries[20].livery_id, "my-designs")])


if __name__ == "__main__":
    unittest.main()
