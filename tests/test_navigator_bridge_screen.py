"""Navigator Bridge の「画面を見て待つ・着いた位置を確認する」の試験。

画面の画像は、この試験の中で作った架空の物だけを使います（題名・作成者・日付も架空）。
窓は出しません。キーも送りません（送る係は、位置を数えるだけの見せかけに差し替えます）。
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = ROOT / "src" / "navigator_bridge" / "navigator-bridge-for-fh6.py"
ORGANIZER_PATH = ROOT / "src" / "organizer" / "livery-organizer-for-fh6.py"


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec =importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"module could not be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BRIDGE = load_module("navigator_bridge_for_fh6_screen_test", BRIDGE_PATH)

BACKGROUND = bytes((40, 20, 10, 255))
YELLOW = bytes((0, 255, 255, 255))  # BGRA
WHITE = bytes((255, 255, 255, 255))


def make_screen(width: int, height: int, row: str | None, *, layout_index: int = 0,
                popular: bool = True, yellow_car: bool = True):
    """マイデザインの画面に似せた架空の画像。row は選択枠の段（U・D）。None なら枠なし。"""
    layout = BRIDGE.tile_layouts(width, height)[layout_index]
    scale = layout.scale
    thick = max(2, int(round(3 * scale)))
    corner = int(round(5 * scale))
    frame = None
    if row is not None:
        left, top, right, bottom = (int(round(value)) for value in layout.frame_rect(row))
        frame = (left, top, right, bottom)
    band_left, band_right = int(width * 0.05), int(width * 0.197)
    band_top, band_bottom = int(height * 0.72), int(height * 0.765)
    rows = []
    for y in range(height):
        line = bytearray(BACKGROUND * width)
        if popular and band_top <= y < band_bottom:
            # 左の欄の「人気」の帯（黄色。選択枠と間違えないこと）
            line[band_left * 4:band_right * 4] = YELLOW * (band_right - band_left)
        if frame and frame[1] <= y < frame[3]:
            left, top, right, bottom = frame
            if y < top + thick or y >= bottom - thick:
                line[(left + corner) * 4:(right - corner) * 4] = YELLOW * (right - left - 2 * corner)
            else:
                line[left * 4:(left + thick) * 4] = YELLOW * thick
                line[(right - thick) * 4:right * 4] = YELLOW * thick
                line[(left + thick) * 4:(right - thick) * 4] = WHITE * (right - left - 2 * thick)
                size = bottom - top
                if yellow_car and top + int(size * 0.4) <= y < top + int(size * 0.6):
                    # 黄色い車の絵（横に長い黄色。枠の辺と間違えないこと）
                    car_left, car_right = left + int(size * 0.1), left + int(size * 0.9)
                    line[car_left * 4:car_right * 4] = YELLOW * (car_right - car_left)
        rows.append(bytes(line))
    return BRIDGE.ScreenImage(width, height, b"".join(rows))


class FakeCapture:
    """架空の画面を、窓の中身として見せる。frames は撮るたびに順に使い、最後の 1 枚は使い続ける。"""
    METHODS = ("screen", "window")

    def __init__(self, frames, *, broken_methods=()):
        self.frames = list(frames)
        self.method = None
        self.broken_methods = set(broken_methods)
        self.grabs: list[tuple] = []

    def client_size(self):
        return self.frames[0].width, self.frames[0].height

    def grab(self, rect, method=None):
        method = method or self.method
        self.grabs.append((method, tuple(rect)))
        frame = self.frames[0] if len(self.frames) == 1 else self.frames.pop(0)
        image = frame.crop(*rect)
        if method in self.broken_methods:
            return BRIDGE.ScreenImage(image.width, image.height, b"\x00" * (image.width * image.height * 4))
        return image


class FakeTime:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []
        self.abort_after: int | None = None

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> bool:
        self.sleeps.append(seconds)
        self.now += max(0.0, seconds)
        if self.abort_after is not None and len(self.sleeps) > self.abort_after:
            return False
        return True


def entry(index: int, title: str, creator: str, date: str):
    return BRIDGE.DesignEntry(livery_id=f"Livery_{1000 + index // 4:04d}_202601{index % 28 + 1:02d}{index:06d}",
                              title=title, creator=creator, date=date)


def make_entries(count: int = 40):
    """架空のマイデザインの並び（題名・作成者・日付はすべて作り物）。"""
    return [entry(i, f"Test Paint {i:03d} Sample", f"Maker{i % 7}", f"{i % 27 + 1:02d}/{i % 12 + 1:02d}/2026")
            for i in range(count)]


class SimGame(FakeCapture):
    """位置を数えるだけの見せかけの FH6。press で選択が動き、撮ると今の段に枠が出る。"""

    def __init__(self, entries, index, *, size=(1600, 913), ignore_keys=False, drop_first=0):
        self.screens = {row: make_screen(size[0], size[1], row) for row in ("U", "D")}
        super().__init__([self.screens["U"]])
        self.entries = entries
        self.index = index
        self.ignore_keys = ignore_keys
        self.drop_first = drop_first
        self.pressed: list[str] = []

    def press(self, name: str) -> None:
        BRIDGE.key_name_to_vk(name)  # 左・右・下でなければ ValueError
        self.pressed.append(name)
        if self.ignore_keys:
            return
        if self.drop_first > 0:
            self.drop_first -= 1
            return
        if name == "RIGHT" and self.index + 2 < len(self.entries) + (self.index % 2):
            self.index = min(len(self.entries) - 1, self.index + 2)
        elif name == "LEFT" and self.index >= 2:
            self.index -= 2
        elif name == "DOWN" and self.index % 2 == 0 and self.index + 1 < len(self.entries):
            self.index += 1

    def grab(self, rect, method=None):
        self.frames = [self.screens["U" if self.index % 2 == 0 else "D"]]
        return super().grab(rect, method)


class SimOcr:
    """今の選択の題名・作成者・日付を、画面と同じ形（題名は大文字）で返す見せかけの読み取り。"""

    def __init__(self, game: SimGame, mode: str = "exact"):
        self.game = game
        self.mode = mode
        self.reads = 0

    def read(self, image):
        self.reads += 1
        if self.mode == "none":
            return None
        current = self.game.entries[self.game.index]
        if self.mode == "garbled":
            return ["#%&", "??"]
        return [current.title.upper(), current.creator, current.date]


def make_assist(game, entries, target_slot: int, *, last_slot: int | None = None, livery_id: str = "",
                ocr=None, verify: bool = True, screen_wait: bool = True, fake_time: FakeTime | None = None):
    plan = BRIDGE.build_plan(str(target_slot), last_slot or len(entries))
    fake_time = fake_time or FakeTime()
    assist = BRIDGE.ScreenAssist(
        0, plan, screen_wait=screen_wait, verify=verify, livery_id=livery_id,
        capture=game, ocr=ocr if ocr is not None else SimOcr(game),
        entries_loader=lambda: entries, clock=fake_time.clock,
    )
    assist.start_background()
    return assist, fake_time


class SelectionFrameTests(unittest.TestCase):
    def test_reference_window_matches_measured_frame(self):
        # 中身 1600×913 の窓で測った値：上段の枠は x 317〜599・y 221〜503、下段は y 497〜779
        (layout,) = BRIDGE.tile_layouts(1600, 913)
        self.assertEqual(layout.scale, 1.0)
        self.assertEqual(layout.frame_rect("U"), (317.0, 221.0, 600.0, 504.0))
        self.assertEqual(layout.frame_rect("D")[1], 497.0)

    def test_frame_is_found_in_both_rows_at_several_window_sizes(self):
        for width, height in ((1600, 913), (1920, 1080), (1280, 720), (3840, 2160), (2560, 1440)):
            layout = BRIDGE.tile_layouts(width, height)[0]
            for row in ("U", "D"):
                with self.subTest(size=(width, height), row=row):
                    rect = layout.column_rect()
                    sight = BRIDGE.look_for_selection(make_screen(width, height, row).crop(*rect), layout, rect)
                    self.assertIsNotNone(sight)
                    self.assertEqual(sight.row, row)
                    expected = layout.frame_rect(row)
                    self.assertLessEqual(abs(sight.client_frame[0] - expected[0]), 2)
                    self.assertLessEqual(abs(sight.client_frame[1] - expected[1]), 2)
                    self.assertLessEqual(abs(sight.client_frame[2] + 1 - expected[2]), 2)
                    self.assertLessEqual(abs(sight.client_frame[3] + 1 - expected[3]), 2)

    def test_popular_band_and_yellow_car_are_not_a_frame(self):
        layout = BRIDGE.tile_layouts(1600, 913)[0]
        screen = make_screen(1600, 913, None)
        # 画面の全体を渡しても、枠の無い画面からは見つけない（「人気」の帯は枠ではない）
        self.assertIsNone(BRIDGE.find_selection_frame(screen, layout.frame_size))
        rect = layout.column_rect()
        self.assertIsNone(BRIDGE.look_for_selection(screen.crop(*rect), layout, rect))

    def test_flat_image_is_treated_as_not_captured(self):
        layout = BRIDGE.tile_layouts(1600, 913)[0]
        rect = layout.column_rect()
        black = BRIDGE.ScreenImage(100, 100, b"\x00" * 40000)
        self.assertTrue(black.is_flat())
        self.assertIsNone(BRIDGE.look_for_selection(black, layout, rect))
        self.assertIsNone(BRIDGE.look_for_selection(None, layout, rect))

    def test_capture_area_is_only_the_left_column(self):
        # 画面の全体は撮らない：開き直した後の待ちは #001U の辺りだけ、確認は左端の列だけ
        for width, height in ((1600, 913), (1920, 1080), (3840, 2160)):
            layout = BRIDGE.tile_layouts(width, height)[0]
            with self.subTest(size=(width, height)):
                left, top, right, bottom = layout.origin_rect()
                self.assertLess((right - left) * (bottom - top), width * height * 0.09)
                left, top, right, bottom = layout.column_rect()
                self.assertLess((right - left) * (bottom - top), width * height * 0.16)
        self.assertAlmostEqual(BRIDGE.tile_layouts(3840, 2160)[0].scale, 2.4)

    def test_wide_and_tall_windows_get_a_second_candidate(self):
        self.assertEqual([layout.name for layout in BRIDGE.tile_layouts(1920, 1080)], ["center"])
        self.assertEqual([layout.name for layout in BRIDGE.tile_layouts(3440, 1440)], ["center", "edge"])
        self.assertEqual([layout.name for layout in BRIDGE.tile_layouts(1920, 1200)], ["center", "edge"])
        self.assertEqual(BRIDGE.tile_layouts(100, 50), [])
        # 21:9 の窓で、部品が左に寄っている場合も、2 つ目の候補で見つける
        game = FakeCapture([make_screen(3440, 1440, "U", layout_index=1)])
        plan = BRIDGE.build_plan("1", 10)
        assist = BRIDGE.ScreenAssist(0, plan, screen_wait=True, verify=False, capture=game)
        self.assertTrue(assist.probe())
        self.assertEqual(assist.layout.name, "edge")

    def test_bmp_and_crop(self):
        data = b"".join(bytes((x, y, x + y, 255)) for y in range(3) for x in range(5))
        image = BRIDGE.ScreenImage(5, 3, data)
        bmp = image.to_bmp()
        self.assertEqual(bmp[:2], b"BM")
        size, offset = struct.unpack_from("<I", bmp, 2)[0], struct.unpack_from("<I", bmp, 10)[0]
        self.assertEqual(size, len(bmp))
        width, height, _planes, bits = struct.unpack_from("<iiHH", bmp, 18)
        self.assertEqual((width, height, bits), (5, 3, 24))
        # 下から上へ並ぶ：最初の行は y=2。1 行は 15 バイト + 余り 1 バイト
        self.assertEqual(bmp[offset:offset + 3], bytes((0, 2, 2)))
        self.assertEqual(len(bmp) - offset, 3 * 16)
        cropped = image.crop(1, 1, 3, 3)
        self.assertEqual((cropped.width, cropped.height), (2, 2))
        self.assertEqual(cropped.data[:4], bytes((1, 1, 2, 255)))
        with self.assertRaises(ValueError):
            BRIDGE.ScreenImage(2, 2, b"\x00")


class WaitAfterReopenTests(unittest.TestCase):
    def setUp(self):
        self.blank = make_screen(1600, 913, None)
        self.upper = make_screen(1600, 913, "U")
        self.lower = make_screen(1600, 913, "D")
        self.plan = BRIDGE.build_plan("5", 10)

    def assist_for(self, frames, fake_time, **kwargs):
        capture = FakeCapture(frames, **kwargs)
        assist = BRIDGE.ScreenAssist(0, self.plan, screen_wait=True, verify=False, capture=capture, clock=fake_time.clock)
        return assist, capture

    def test_waits_until_frame_is_stable_on_origin(self):
        fake_time = FakeTime()
        # 始めの 1 枚（枠あり）で窓を確認し、開き直した後は 30 枚の間 枠が無く、その後に出る
        assist, capture = self.assist_for([self.upper] + [self.blank] * 30 + [self.upper], fake_time)
        self.assertTrue(assist.probe())
        self.assertEqual(capture.method, "screen")
        self.assertEqual(BRIDGE.wait_after_reopen(assist, 1.0, fake_time.sleep), "ok")
        # 30 回 + 落ち着きを見る 3 回分を待ち、最後に短い追加の待ち
        self.assertGreaterEqual(fake_time.now, 30 * BRIDGE.SCREEN_POLL_S + BRIDGE.SCREEN_READY_EXTRA_S)
        self.assertEqual(fake_time.sleeps[-1], BRIDGE.SCREEN_READY_EXTRA_S)
        # 開き直した後は #001U の辺りだけを撮る
        self.assertEqual(capture.grabs[-1][1], assist.layout.origin_rect())

    def test_times_out_without_frame(self):
        fake_time = FakeTime()
        assist, _capture = self.assist_for([self.upper, self.blank], fake_time)
        self.assertTrue(assist.probe())
        self.assertEqual(BRIDGE.wait_after_reopen(assist, 1.0, fake_time.sleep), "timeout")
        self.assertGreaterEqual(fake_time.now, BRIDGE.SCREEN_WAIT_TIMEOUT_S)

    def test_frame_on_lower_row_is_not_origin(self):
        fake_time = FakeTime()
        assist, _capture = self.assist_for([self.upper, self.lower], fake_time)
        self.assertTrue(assist.probe())
        self.assertEqual(assist.wait_for_origin(fake_time.sleep), "timeout")

    def test_abort_during_wait(self):
        fake_time = FakeTime()
        fake_time.abort_after = 3
        assist, _capture = self.assist_for([self.upper, self.blank], fake_time)
        self.assertTrue(assist.probe())
        self.assertEqual(BRIDGE.wait_after_reopen(assist, 1.0, fake_time.sleep), "aborted")

    def test_fixed_wait_when_screen_cannot_be_seen(self):
        fake_time = FakeTime()
        # 画面から写す方法も、窓を撮る方法も真っ黒：決まった待ち（設定の値と 1.5 秒の大きい方）に戻る
        assist, _capture = self.assist_for([self.upper], fake_time, broken_methods=("screen", "window"))
        self.assertFalse(assist.probe())
        self.assertEqual(BRIDGE.wait_after_reopen(assist, 1.0, fake_time.sleep), "ok")
        self.assertEqual(fake_time.sleeps, [BRIDGE.SCREEN_FALLBACK_RET_DELAY_S])
        fake_time = FakeTime()
        self.assertEqual(BRIDGE.wait_after_reopen(assist, 2.5, fake_time.sleep), "ok")
        self.assertEqual(fake_time.sleeps, [2.5])

    def test_setting_off_keeps_configured_wait(self):
        fake_time = FakeTime()
        self.assertEqual(BRIDGE.wait_after_reopen(None, 1.0, fake_time.sleep), "ok")
        off = BRIDGE.ScreenAssist(0, self.plan, screen_wait=False, verify=False, capture=FakeCapture([self.upper]))
        self.assertFalse(off.probe())
        self.assertEqual(BRIDGE.wait_after_reopen(off, 0.8, fake_time.sleep), "ok")
        self.assertEqual(fake_time.sleeps, [1.0, 0.8])

    def test_falls_back_to_window_capture(self):
        fake_time = FakeTime()
        assist, capture = self.assist_for([self.upper], fake_time, broken_methods=("screen",))
        self.assertTrue(assist.probe())
        self.assertEqual(capture.method, "window")


def make_header(title: str, creator: str, year: int, month: int, day: int, description: str = "") -> bytes:
    def text(value: str) -> bytes:
        return struct.pack("<I", len(value.encode("utf-16le")) // 2) + value.encode("utf-16le")

    block = bytearray(16)
    struct.pack_into("<H", block, 2, day)
    return (struct.pack("<I", 3) + text(title) + text(description) + struct.pack("<HBB", year, month, 0)
            + bytes(block) + bytes(8) + text(creator) + bytes(32))


class SaveDataOrderTests(unittest.TestCase):
    def build(self, root: Path, snapshot: str, name: str, title: str, creator: str = "Maker", date=(2026, 5, 6)) -> None:
        folder = root / "u_0000" / snapshot / "ContainersRoot" / name
        folder.mkdir(parents=True)
        (folder / "header").write_bytes(make_header(title, creator, *date))

    def test_header_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "header"
            path.write_bytes(make_header("てすと ペイント", "Maker_01", 2026, 10, 4, description="説明"))
            self.assertEqual(BRIDGE.read_design_header(path), ("てすと ペイント", "Maker_01", "04/10/2026"))
            path.write_bytes(b"\x01\x02")
            self.assertEqual(BRIDGE.read_design_header(path), ("", "", ""))
            self.assertEqual(BRIDGE.read_design_header(Path(tmp) / "missing"), ("", "", ""))

    def test_header_fields_match_organizer(self):
        organizer = load_module("livery_organizer_for_fh6_bridge_screen_test", ORGANIZER_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "header"
            path.write_bytes(make_header("Sample Title 77", "Sample Maker", 2026, 2, 28))
            title, _description, creator, _raw, display, *_rest = organizer.parse_header(path)
            self.assertEqual(BRIDGE.read_design_header(path), (title, creator, display))

    def test_order_is_car_id_then_timestamp_in_current_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root, "current", "Livery_2000_20260301000000", "C")
            self.build(root, "current", "Livery_0300_20260501000000", "B")
            self.build(root, "current", "Livery_0300_20260401000000", "A")
            # 同じペイントを取り直した物も、別の枠として並ぶ
            self.build(root, "current", "Livery_2000_20260302000000", "C")
            # 古いスナップショットの物は数えない
            self.build(root, "7", "Livery_0100_20260101000000", "OLD")
            entries = BRIDGE.load_my_design_entries(root)
            self.assertEqual([item.title for item in entries], ["A", "B", "C", "C"])
            self.assertEqual(entries[0].livery_id, "Livery_0300_20260401000000")
            self.assertEqual(entries[0].date, "06/05/2026")

    def test_latest_numbered_snapshot_without_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build(root, "9", "Livery_0100_20260101000000", "OLD")
            self.build(root, "10", "Livery_0100_20260201000000", "NEW")
            self.assertEqual([item.title for item in BRIDGE.load_my_design_entries(root)], ["NEW"])

    def test_missing_folder_gives_no_entries(self):
        self.assertEqual(BRIDGE.load_my_design_entries(""), [])
        self.assertEqual(BRIDGE.load_my_design_entries(Path(tempfile.gettempdir()) / "no-such-folder-for-bridge-test"), [])


class LocateTests(unittest.TestCase):
    def setUp(self):
        self.entries = make_entries(40)

    def text(self, index: int, **changes):
        item = self.entries[index]
        lines = [changes.get("title", item.title.upper()), changes.get("creator", item.creator), changes.get("date", item.date)]
        return BRIDGE.tile_text_from_lines(lines)

    def test_match_on_target(self):
        location = BRIDGE.locate_selection(self.text(10), "U", self.entries, 10)
        self.assertEqual(location.status, "match")

    def test_elsewhere_gives_actual_index(self):
        location = BRIDGE.locate_selection(self.text(6), "U", self.entries, 10)
        self.assertEqual((location.status, location.index), ("elsewhere", 6))

    def test_row_from_frame_limits_candidates(self):
        # 行き先は下段（番号は偶数）なのに、枠は上段にある：同じ列の上段にいると割り出す
        location = BRIDGE.locate_selection(self.text(10), "U", self.entries, 11)
        self.assertEqual((location.status, location.index), ("elsewhere", 10))

    def test_creator_on_screen_may_differ_from_save_data(self):
        location = BRIDGE.locate_selection(self.text(10, creator="SomeoneElse99"), "U", self.entries, 10)
        self.assertEqual(location.status, "match")

    def test_date_alone_is_not_enough(self):
        # 同じ日付の別のペイントを、行き先と取り違えない
        location = BRIDGE.locate_selection(self.text(10, title="ZZZZ QQQQ", creator="XXXX"), "U", self.entries, 10)
        self.assertEqual(location.status, "unknown")

    def test_unreadable_text_is_unknown(self):
        self.assertEqual(BRIDGE.locate_selection(None, "U", self.entries, 10).status, "unknown")
        self.assertEqual(BRIDGE.locate_selection(BRIDGE.tile_text_from_lines([]), "U", self.entries, 10).status, "unknown")
        self.assertEqual(BRIDGE.locate_selection(self.text(10), "U", self.entries, 99).status, "unknown")

    def test_japanese_title_with_spaces_between_characters(self):
        entries = list(self.entries)
        entries[12] = entry(12, "さくら デザイン 弐号", "Maker3", "09/03/2026")
        text = BRIDGE.tile_text_from_lines(["??", "Maker3", "09/03/2026", "さ く ら デ ザ イ ン 弐 号", "Maker3", "09 / 03 / 2026"])
        self.assertEqual(text.date, "09/03/2026")
        self.assertEqual(BRIDGE.locate_selection(text, "U", entries, 12).status, "match")

    def test_duplicates_pick_the_one_nearest_to_target(self):
        entries = list(self.entries)
        same = dict(title="Same Paint Twice", creator="Maker1", date="11/11/2026")
        entries[4] = entry(4, **same)
        entries[30] = entry(30, **same)
        text = BRIDGE.tile_text_from_lines(["SAME PAINT TWICE", "Maker1", "11/11/2026"])
        self.assertEqual(BRIDGE.locate_selection(text, "U", entries, 28).index, 30)
        self.assertEqual(BRIDGE.locate_selection(text, "U", entries, 8).index, 4)
        self.assertEqual(BRIDGE.locate_selection(text, "U", entries, 30).status, "match")

    def test_date_is_read_from_loose_text(self):
        self.assertEqual(BRIDGE.extract_tile_date(["TITLE", "20 / 07 / 2026"]), "20/07/2026")
        self.assertEqual(BRIDGE.extract_tile_date(["TITLE 2026", "name"]), "")
        self.assertEqual(BRIDGE.extract_tile_date(["45/13/2026"]), "")

    def test_normalize_ignores_case_width_spaces_and_symbols(self):
        self.assertEqual(BRIDGE.normalize_match_text("ＡＢＣ_def (V3) | x"), "abcdefv3x")


class CorrectionTests(unittest.TestCase):
    def test_moves_use_only_left_right_down(self):
        self.assertEqual(BRIDGE.correction_moves(10, 14), [("RIGHT", 2)])
        self.assertEqual(BRIDGE.correction_moves(14, 10), [("LEFT", 2)])
        self.assertEqual(BRIDGE.correction_moves(10, 11), [("DOWN", 1)])
        self.assertEqual(BRIDGE.correction_moves(10, 15), [("RIGHT", 2), ("DOWN", 1)])
        self.assertEqual(BRIDGE.correction_moves(11, 15), [("RIGHT", 2)])

    def test_cannot_go_up_or_too_far(self):
        # 上キーは送らない：下段から上段へは直さない
        self.assertIsNone(BRIDGE.correction_moves(11, 10))
        self.assertIsNone(BRIDGE.correction_moves(0, 2 * (BRIDGE.VERIFY_MAX_CORRECTION_COLUMNS + 1)))

    def test_allowed_keys_are_unchanged(self):
        # 上キー（0x26）は、その場から移動する設定のときだけ送れる（名前からの変換は allow_up=True のときだけ）
        self.assertEqual(BRIDGE.ALLOWED_MOVEMENT_VKS, frozenset({0x25, 0x27, 0x28, 0x26}))
        self.assertEqual(BRIDGE.ALLOWED_INTERNAL_SEND_VKS, frozenset({0x1B, 0x25, 0x27, 0x28, 0x26, 0x0D}))
        self.assertEqual(BRIDGE.ALLOWED_MOVEMENT_KEY_NAMES, frozenset({"LEFT", "RIGHT", "DOWN"}))
        with self.assertRaises(ValueError):
            BRIDGE.key_name_to_vk("UP")
        self.assertEqual(BRIDGE.key_name_to_vk("UP", allow_up=True), 0x26)
        for name in ("ESC", "RET", "A", "F1", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                BRIDGE.key_name_to_vk(name, allow_up=True)


class VerifyAndCorrectTests(unittest.TestCase):
    def setUp(self):
        self.entries = make_entries(40)

    def run_verify(self, game, target_slot, **kwargs):
        assist, fake_time = make_assist(game, self.entries, target_slot, **kwargs)
        self.assertTrue(assist.probe())
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05, 0.2)
        return assist, outcome

    def test_already_on_target(self):
        game = SimGame(self.entries, 20)
        _assist, outcome = self.run_verify(game, 21)
        self.assertEqual((outcome.status, outcome.corrections, game.pressed), ("match", 0, []))

    def test_dropped_keys_are_corrected(self):
        # 右へ 2 回分足りず、下も効いていない：差の分だけ送り直して合わせる
        game = SimGame(self.entries, 16)
        _assist, outcome = self.run_verify(game, 22)
        self.assertEqual(outcome.status, "corrected")
        self.assertEqual(outcome.corrections, 1)
        self.assertEqual(game.pressed, ["RIGHT", "RIGHT", "DOWN"])
        self.assertEqual(game.index, 21)
        self.assertEqual(outcome.keys_sent, 3)

    def test_overshoot_is_corrected_to_the_left(self):
        game = SimGame(self.entries, 26)
        _assist, outcome = self.run_verify(game, 21)
        self.assertEqual((outcome.status, game.pressed, game.index), ("corrected", ["LEFT", "LEFT", "LEFT"], 20))

    def test_second_correction_when_first_one_drops_a_key(self):
        game = SimGame(self.entries, 14, drop_first=1)
        _assist, outcome = self.run_verify(game, 21)
        self.assertEqual((outcome.status, outcome.corrections, game.index), ("corrected", 2, 20))

    def test_stops_after_two_corrections(self):
        game = SimGame(self.entries, 14, ignore_keys=True)
        _assist, outcome = self.run_verify(game, 21)
        self.assertEqual(outcome.status, "mismatch")
        self.assertEqual(outcome.corrections, BRIDGE.VERIFY_MAX_CORRECTIONS)
        self.assertEqual(game.pressed, ["RIGHT"] * 3 * BRIDGE.VERIFY_MAX_CORRECTIONS)
        self.assertIn("#15", outcome.message)
        self.assertIn("#21", outcome.message)

    def test_cannot_fix_lower_row_to_upper_row(self):
        game = SimGame(self.entries, 21)
        _assist, outcome = self.run_verify(game, 21)
        self.assertEqual((outcome.status, game.pressed), ("mismatch", []))

    def test_unreadable_text_falls_back_to_no_check(self):
        for mode in ("none", "garbled"):
            with self.subTest(mode=mode):
                game = SimGame(self.entries, 14)
                _assist, outcome = self.run_verify(game, 21, ocr=SimOcr(game, mode))
                self.assertEqual((outcome.status, game.pressed), ("unverified", []))
                self.assertTrue(outcome.reason)

    def test_missing_down_key_is_fixed_from_frame_row_alone(self):
        # 文字は読めなくても、段の違い（下キーの取りこぼし）は枠の位置で分かる
        game = SimGame(self.entries, 20)
        _assist, outcome = self.run_verify(game, 22, ocr=SimOcr(game, "none"))
        self.assertEqual(game.pressed, ["DOWN"])
        self.assertEqual(outcome.status, "unverified")

    def test_no_save_data_means_no_check(self):
        game = SimGame(self.entries, 14)
        assist, fake_time = make_assist(game, [], 21, last_slot=40)
        assist.probe()
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05)
        self.assertEqual((outcome.status, game.pressed), ("unverified", []))

    def test_setting_off_or_unseen_screen_means_no_check(self):
        game = SimGame(self.entries, 14)
        assist, fake_time = make_assist(game, self.entries, 21, verify=False)
        self.assertEqual(assist.verify_and_correct(game.press, fake_time.sleep, 0.05).status, "unverified")
        assist, fake_time = make_assist(game, self.entries, 21)
        self.assertEqual(assist.verify_and_correct(game.press, fake_time.sleep, 0.05).status, "unverified")
        self.assertEqual(game.pressed, [])

    def test_livery_name_decides_the_target_when_counts_differ(self):
        # レポートを作った後に 2 件減った：Organizer の番号は #21 だが、行き先のペイントは今は 19 番目にある
        wanted = self.entries[20]
        current = self.entries[:4] + self.entries[6:]
        game = SimGame(current, 20)
        assist, fake_time = make_assist(game, current, 21, last_slot=40, livery_id=wanted.livery_id)
        self.assertTrue(assist.probe())
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05)
        self.assertEqual((outcome.status, game.pressed), ("corrected", ["LEFT"]))
        self.assertEqual(current[game.index].livery_id, wanted.livery_id)
        self.assertIn("40", assist.count_note())
        self.assertIn("38", assist.count_note())

    def test_livery_missing_from_save_data(self):
        game = SimGame(self.entries, 20)
        assist, fake_time = make_assist(game, self.entries, 21, livery_id="Livery_9999_20260101000000")
        assist.probe()
        outcome = assist.verify_and_correct(game.press, fake_time.sleep, 0.05)
        self.assertEqual((outcome.status, game.pressed), ("unverified", []))
        self.assertEqual(assist.count_note(), "")

    def test_abort_during_correction(self):
        game = SimGame(self.entries, 10)
        assist, fake_time = make_assist(game, self.entries, 21)
        assist.probe()
        fake_time.abort_after = len(fake_time.sleeps) + 3
        self.assertEqual(assist.verify_and_correct(game.press, fake_time.sleep, 0.05).status, "aborted")

    def test_verify_reads_only_the_left_column(self):
        game = SimGame(self.entries, 20)
        assist, _outcome = self.run_verify(game, 21)
        self.assertEqual({rect for _method, rect in game.grabs}, {assist.layout.column_rect()})


class SettingsAndHandoffTests(unittest.TestCase):
    def test_new_settings_default_on_and_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "navigator-bridge-settings.json"
            with mock.patch.object(BRIDGE, "shared_move_settings_path", return_value=path):
                loaded = BRIDGE.load_shared_move_settings()
                self.assertTrue(loaded["screen_wait"])
                self.assertTrue(loaded["verify_position"])
                # 前の版の設定ファイル（新しい項目が無い）でも、入のまま
                path.write_text('{"interval_ms": 70, "reset_origin": true}', encoding="utf-8")
                loaded = BRIDGE.load_shared_move_settings()
                self.assertEqual((loaded["interval_ms"], loaded["screen_wait"], loaded["verify_position"]), (70.0, True, True))
                BRIDGE.save_shared_move_settings({**loaded, "screen_wait": False, "verify_position": False})
                loaded = BRIDGE.load_shared_move_settings()
                self.assertEqual((loaded["screen_wait"], loaded["verify_position"], loaded["reset_origin"]), (False, False, True))
                # Organizer からの移動の指示（新しい項目を持たない）は、保存してある入・切を使う
                args = BRIDGE.payload_to_args({"target": "5", "last_slot": 10})
                self.assertEqual((args.screen_wait, args.verify_position), (False, False))
                self.assertEqual(BRIDGE.move_settings_from_args(args)["verify_position"], False)

    def test_uri_accepts_only_well_formed_livery_name(self):
        def parse(query: str):
            args = argparse.Namespace(uri=f"navigatorbridgeforfh6://move?target=12&last_slot=40&{query}")
            return BRIDGE.apply_protocol_uri(args)

        self.assertEqual(parse("livery=Livery_0300_20260401000000").livery, "Livery_0300_20260401000000")
        for bad in ("livery=..%5C..%5Cx", "livery=Livery_300_2026", "livery=C%3A%5CWindows", ""):
            with self.subTest(query=bad):
                self.assertEqual(parse(bad).livery, "")

    def test_ipc_payload_keeps_livery_name(self):
        args = argparse.Namespace(target="12", last_slot=40, livery="Livery_0300_20260401000000", autostart=True)
        payload = BRIDGE._args_to_ipc_payload(args)
        self.assertEqual(payload["livery"], "Livery_0300_20260401000000")
        self.assertEqual(BRIDGE.payload_to_args(payload).livery, "Livery_0300_20260401000000")
        self.assertEqual(BRIDGE.payload_to_args({"target": "1", "last_slot": 2, "livery": "x/../y"}).livery, "")

    def test_corrections_go_through_the_guarded_sender(self):
        source = BRIDGE_PATH.read_text(encoding="utf-8")
        # 送り直しも、移動と同じ「FH6 を確認してから送る」関数と、決まったキーだけの変換を通す（送り方も同じ）
        self.assertEqual(source.count("send_fh6_movement_key(hwnd, key_name_to_vk(name, allow_up=assist.inplace), send_mode)"), 2)
        self.assertEqual(source.count("lambda name: send_fh6_movement_key(hwnd, key_name_to_vk(name), send_mode)"), 1)
        section = source[source.index("class ScreenAssist"):source.index("def _work_area_rect")]
        for forbidden in ("SendInput", "_send_allowed_vk", "PostMessageW", "_post_allowed_vk", "send_origin_reset_step", "VK_UP"):
            self.assertNotIn(forbidden, section)
        # VK_UP は、定義と、許すキーの集まりと、allow_up のときの変換の 3 か所だけ
        self.assertEqual(source.count("VK_UP"), 4)
        self.assertEqual(source.count("return VK_UP"), 1)
        # 上キーを使ってよいと決めるのは、画面で読んだ今の位置から道を組む所だけ
        self.assertEqual(source.count(", allow_up=True)"), 1)
        self.assertIn("route_moves(start.current, start.expected, len(assist.entries), allow_up=True)", source)

    def test_every_new_message_has_english(self):
        source = BRIDGE_PATH.read_text(encoding="utf-8")
        section = source[source.index("# 画面を見て待つ・着いた位置を確認する"):source.index("def _work_area_rect")]
        import re
        for message in re.findall(r'_\("((?:[^"\\]|\\.)*)"\)', section):
            text = message.encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8") if "\\" in message else message
            with self.subTest(message=message[:30]):
                self.assertIn(text, BRIDGE.BRIDGE_EN)


class WiredGame(SimGame):
    """ESC・RET も受ける見せかけの FH6。RET の後、何回か撮る間は選択枠が出ない。"""
    NAMES = {0x25: "LEFT", 0x27: "RIGHT", 0x28: "DOWN"}

    def __init__(self, entries, *, blank_after_ret: int = 5, **kwargs):
        super().__init__(entries, 0, **kwargs)
        self.blank_screen = make_screen(1600, 913, None)
        self.blank_after_ret = blank_after_ret
        self.blank = 0
        self.sent: list[str] = []

    def send_vk(self, vk: int) -> None:
        if vk == 0x1B:
            self.sent.append("ESC")
            self.blank = 10 ** 9
        elif vk == 0x0D:
            self.sent.append("RET")
            self.index = 0
            self.blank = self.blank_after_ret
        else:
            self.sent.append(self.NAMES[vk])
            self.press(self.NAMES[vk])

    def grab(self, rect, method=None):
        if self.blank > 0:
            self.blank -= 1
            self.grabs.append((method or self.method, tuple(rect)))
            return self.blank_screen.crop(*rect)
        return super().grab(rect, method)


class MoveFlowTests(unittest.TestCase):
    """移動の流れ（Organizer からのウィンドウを表示しない移動と、Bridge の画面からの移動）に、画面の確認が組み込まれていること。"""

    def setUp(self):
        self.entries = make_entries(40)
        self.fake_time = FakeTime()

    def patches(self, game):
        real_assist = BRIDGE.ScreenAssist

        def factory(hwnd, plan, **kwargs):
            return real_assist(hwnd, plan, capture=game, ocr=SimOcr(game), entries_loader=lambda: self.entries,
                               clock=self.fake_time.clock, **kwargs)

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

    def headless(self, game, target: int, **changes) -> str:
        values = dict(target=str(target), last_slot=len(self.entries), interval_ms=50.0, switch_delay_ms=0.0,
                      turn_delay_ms=0.0, wrap_delay_ms=0.0, reset_origin=True, reset_esc_delay_ms=0.0,
                      reset_ret_delay_ms=1000.0, screen_wait=True, verify_position=True, livery="")
        values.update(changes)
        patches = self.patches(game)
        for patch in patches:
            patch.start()
        try:
            return BRIDGE.execute_headless_move(argparse.Namespace(**values))
        finally:
            for patch in reversed(patches):
                patch.stop()

    def test_headless_waits_for_frame_then_moves_and_confirms(self):
        game = WiredGame(self.entries)
        result = self.headless(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertIn("verify=match", result)
        # 決まった 1 秒の待ちは使わず、枠が出るまで短い間隔で見る
        self.assertNotIn(1.0, self.fake_time.sleeps)
        self.assertIn(BRIDGE.SCREEN_POLL_S, self.fake_time.sleeps)

    def test_headless_corrects_a_dropped_key(self):
        game = WiredGame(self.entries, drop_first=1)
        result = self.headless(game, 22)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10 + ["DOWN"] + ["RIGHT"])
        self.assertEqual(game.index, 21)
        self.assertIn("verify=corrected", result)

    def test_headless_sends_no_movement_keys_when_frame_never_appears(self):
        game = WiredGame(self.entries, blank_after_ret=10 ** 9)
        with self.assertRaises(RuntimeError) as caught:
            self.headless(game, 21)
        self.assertNotIsInstance(caught.exception, BRIDGE.PositionCheckError)
        self.assertEqual(game.sent, ["ESC", "RET"])

    def test_headless_reports_mismatch_after_two_corrections(self):
        game = WiredGame(self.entries, drop_first=10 ** 9)
        with self.assertRaises(BRIDGE.PositionCheckError):
            self.headless(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 30)

    def test_headless_with_settings_off_behaves_as_before(self):
        game = WiredGame(self.entries)
        result = self.headless(game, 22, screen_wait=False, verify_position=False)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10 + ["DOWN"])
        self.assertIn("verify=off", result)
        self.assertEqual(game.grabs, [])
        self.assertIn(1.0, self.fake_time.sleeps)

    def test_headless_without_reset_still_confirms(self):
        game = WiredGame(self.entries, drop_first=2)
        result = self.headless(game, 21, reset_origin=False)
        self.assertEqual(game.sent, ["RIGHT"] * 12)
        self.assertIn("verify=corrected", result)

    def gui_worker(self, game, target: int, *, screen_wait: bool = True, verify: bool = True):
        import types
        statuses: list[str] = []
        finished: list[tuple] = []
        fake_self = types.SimpleNamespace(
            _should_abort=lambda: False,
            _sleep_abortable=self.fake_time.sleep,
            _set_status_threadsafe=statuses.append,
            _finish=lambda text, error=False, alert=False: finished.append((text, error, alert)),
        )
        plan = BRIDGE.build_plan(str(target), len(self.entries))
        patches = self.patches(game)
        for patch in patches:
            patch.start()
        try:
            assist = BRIDGE.ScreenAssist(1, plan, screen_wait=screen_wait, verify=verify, log=lambda _text: None)
            BRIDGE.NavigatorApp._move_worker_keys(fake_self, assist, 1, "Forza Horizon 6", plan, 0.05, 0.0, 0.0, 0.0, True, 0.0, 1.0)
        finally:
            for patch in reversed(patches):
                patch.stop()
        return finished

    def test_gui_worker_confirms_and_reports(self):
        game = WiredGame(self.entries, drop_first=1)
        finished = self.gui_worker(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 11)
        self.assertEqual(len(finished), 1)
        text, error, alert = finished[0]
        self.assertFalse(error)
        self.assertIn(BRIDGE.verify_note(BRIDGE.VerifyOutcome("corrected", corrections=1)), text)

    def test_gui_worker_stops_with_alert_on_timeout_and_mismatch(self):
        game = WiredGame(self.entries, blank_after_ret=10 ** 9)
        finished = self.gui_worker(game, 21)
        self.assertEqual(game.sent, ["ESC", "RET"])
        self.assertEqual(finished[0][1:], (True, True))
        game = WiredGame(self.entries, drop_first=10 ** 9)
        finished = self.gui_worker(game, 21)
        self.assertEqual(finished[0][1:], (True, True))

    def test_gui_worker_with_settings_off_behaves_as_before(self):
        game = WiredGame(self.entries)
        finished = self.gui_worker(game, 21, screen_wait=False, verify=False)
        self.assertEqual(game.sent, ["ESC", "RET"] + ["RIGHT"] * 10)
        self.assertEqual(game.grabs, [])
        self.assertEqual(finished[0][1:], (False, False))
        self.assertIn(1.0, self.fake_time.sleeps)


class OcrWorkerTests(unittest.TestCase):
    def test_worker_is_unavailable_without_powershell(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(BRIDGE, "windows_powershell_path", return_value=None):
            worker = BRIDGE.OcrWorker(Path(tmp))
            self.assertFalse(worker.start())
            self.assertIsNone(worker.read(make_screen(1600, 913, "U").crop(300, 200, 620, 300)))
            worker.close()

    @unittest.skipUnless(sys.platform == "win32", "Windows の文字の読み取りを使う")
    def test_worker_reads_a_drawn_title_and_date(self):
        # 架空の題名と日付を、窓を出さずにメモリの中の絵に描いて、読み取りの係に通す
        image = draw_text_image(["SAMPLE PAINT 42", "Test Maker", "05/06/2026"])
        with tempfile.TemporaryDirectory() as tmp:
            worker = BRIDGE.OcrWorker(Path(tmp))
            try:
                if not worker.start() or not worker.wait_ready(20.0):
                    self.skipTest("この PC では Windows の文字の読み取りを使えない")
                lines = worker.read(image, timeout_s=20.0)
                again = worker.read(image, timeout_s=20.0)
            finally:
                worker.close()
            self.assertIsNotNone(lines)
            self.assertEqual(lines, again)
            text = BRIDGE.tile_text_from_lines(lines)
            self.assertEqual(text.date, "05/06/2026")
            self.assertGreaterEqual(BRIDGE.text_similarity(text.lines, "Sample Paint 42"), 0.8)
            # 読んだ後、画像のファイルは残さない
            self.assertEqual([path.name for path in Path(tmp).glob("*.bmp")], [])


def draw_text_image(lines: list[str], width: int = 280, line_height: int = 28):
    """白い地に黒い字を描いた画像を、GDI でメモリの中に作る（窓は出さない）。"""
    from ctypes import wintypes

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    gdi32.CreateFontW.restype = wintypes.HFONT
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.TextOutW.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int]
    gdi32.PatBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    user32.GetDC.restype = wintypes.HDC
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    height = line_height * len(lines) + 12
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
    font = gdi32.CreateFontW(-20, 0, 0, 0, 700, 0, 0, 0, 0, 0, 0, 4, 0, "Arial")
    try:
        previous = gdi32.SelectObject(memory, bitmap)
        gdi32.PatBlt(memory, 0, 0, width, height, 0x00FF0062)  # WHITENESS
        old_font = gdi32.SelectObject(memory, font)
        for index, line in enumerate(lines):
            gdi32.TextOutW(memory, 12, 6 + index * line_height, line, len(line))
        gdi32.SelectObject(memory, old_font)
        gdi32.SelectObject(memory, previous)
        header = BRIDGE.BITMAPINFOHEADER(ctypes.sizeof(BRIDGE.BITMAPINFOHEADER), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        buffer = ctypes.create_string_buffer(width * height * 4)
        BRIDGE.gdi32.GetDIBits(memory, bitmap, 0, height, buffer, ctypes.byref(header), 0)
    finally:
        gdi32.DeleteObject(font)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)
    return BRIDGE.ScreenImage(width, height, buffer.raw)


if __name__ == "__main__":
    unittest.main()
