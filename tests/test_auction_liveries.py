"""購入したペイント（SoulBoundLivery_*）を一覧に入れる試験。値はすべて架空です。"""
from __future__ import annotations

import os
import re
import struct
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from tests.test_creator_links import ORGANIZER_SOURCE, load_module, make_c_livery

OWN_REF = bytes(range(1, 17))
AUCTION_REF = bytes(range(101, 117))
IMAGE_GUID = uuid.UUID("12345678-9abc-4def-8123-456789abcdef")


def text(value: str) -> bytes:
    return struct.pack("<I", len(value.encode("utf-16le")) // 2) + value.encode("utf-16le")


def make_header(title: str, creator: str, reference: bytes, day: int = 6) -> bytes:
    block = bytearray(16)
    struct.pack_into("<H", block, 2, day)
    return (struct.pack("<I", 7) + text(title) + text("") + struct.pack("<HBB", 2026, 11, 0)
            + bytes(block) + bytes(8) + text(creator) + bytes(24) + reference)


def manifest(images: list[tuple[str, bytes]], cars: list[str]) -> bytes:
    def name(value: str) -> bytes:
        return struct.pack("<I", len(value)) + value.encode()

    return (struct.pack("<II", 2, len(images)) + b"".join(name(n) + g for n, g in images)
            + struct.pack("<IQI", 1, 7, len(cars)) + b"".join(map(name, cars)) + b"rest")


class AuctionLiveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_auction_liveries", ORGANIZER_SOURCE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.base / "local"),
            "XDG_CACHE_HOME": str(self.base / "cache"),
            "FH6_ORGANIZER_ANALYSIS_PROCESSES": "0",
        }, clear=False)
        self.env.start()
        self.reset_memory()
        containers = self.base / "save" / "u_0" / "770" / "ContainersRoot"
        own = containers / "Livery_4221_20261101000000"
        auction = containers / "SoulBoundLivery_4221_20261113061240"
        for folder in (own, auction):
            folder.mkdir(parents=True)
        (own / "header").write_bytes(make_header("Own design", "Maker", OWN_REF))
        (own / "C_livery").write_bytes(make_c_livery(30, seed=1, car_id=4221))
        (own / "bigThumb.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBPown")
        (auction / "header").write_bytes(make_header("Forza SoulBoundLivery", "", AUCTION_REF, day=13))
        (auction / "C_livery").write_bytes(make_c_livery(40, seed=2, car_id=4221))
        self.cache = self.base / "local" / "ForzaHorizon6" / "LocalStorage_Cache" / "CacheThumbnails"
        self.cache.mkdir(parents=True)
        self.token = self.o.livery_token(AUCTION_REF)
        (self.cache / ".manifest").write_bytes(manifest(
            [(f"4221_0123456789abcdefu{self.token}_bigThumb.webp", IMAGE_GUID.bytes_le),
             ("4221_0123456789abcdefbm0_bigThumb.webp", bytes(16))],
            [f"4221_0123456789abcdefu{self.token}_bigThumb.webp"]))
        (self.cache / f"{IMAGE_GUID}.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBPauction")

    def tearDown(self):
        self.env.stop()
        self.reset_memory()
        self.tmp.cleanup()

    def reset_memory(self):
        o = self.o
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._PAINT_CONTENT_PAIR_CACHE.clear()
            o._LIVERY_FILE_CACHE.clear()
            o._LIVERY_FILE_CACHE_SEEN.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = False
            o._AUTHORSHIP_AUDIT_CACHE_DIRTY = False

    def test_folder_names(self):
        o = self.o
        self.assertEqual(o.match_livery_dir_name("Livery_0253_20261004111653")[1], "own")
        self.assertEqual(o.match_livery_dir_name("SoulBoundLivery_0363_20260522020141")[1], "auction")
        for name in ("BaseLivery_0295_m0", "SoulBoundLivery_363_20260522020141", "Livery_0261_20260809085241.zip"):
            self.assertIsNone(o.match_livery_dir_name(name)[0], name)

    def test_thumbnail_table_uses_windows_guid_order(self):
        images = self.o.read_thumbnail_images(self.cache / ".manifest")
        self.assertEqual(images, {self.token: self.cache / f"{IMAGE_GUID}.webp"})
        with self.assertRaises(ValueError):
            bad = self.cache / "bad"
            bad.write_bytes(struct.pack("<I", 3))
            self.o.read_thumbnail_images(bad)

    def test_scan_keeps_auction_out_of_my_designs(self):
        o = self.o
        records, fh6_records, stats = o.scan_liveries(self.base / "save")
        kinds = {r.livery_id: r.source_kind for r in records}
        self.assertEqual(kinds, {"Livery_4221_20261101000000": "own", "SoulBoundLivery_4221_20261113061240": "auction"})
        self.assertEqual([r.livery_id for r in fh6_records], ["Livery_4221_20261101000000"])
        self.assertEqual((stats["auction_liveries"], stats["auction_with_thumbnail"]), (1, 1))
        auction = next(r for r in records if r.source_kind == "auction")
        self.assertEqual(Path(auction.image_path).name, f"{IMAGE_GUID}.webp")
        self.assertEqual((auction.title, auction.creator, auction.fh6_date_raw), ("Forza SoulBoundLivery", "", "2026-11-13"))
        self.assertTrue(auction.car_id_verified)
        # 縮小画像を付けても指紋は変えない（整理状態の鍵を保つ）
        self.assertNotIn("WEBPauction", auction.fingerprint)
        # 車に使用中の見分けも、header の末尾の識別番号で効く
        o.mark_applied_liveries(records, manifests=[self.cache / ".manifest"])
        self.assertEqual(auction.applied_state, "applied")

        out = self.base / "out"
        html_path = o.write_report(self.base / "save", records, stats, out, embed_images=True, fh6_records=fh6_records)
        html_text = html_path.read_text(encoding="utf-8")
        cards = re.findall(r'<article class="card"(.*?)>', html_text, flags=re.S)
        by_source = {re.search(r'data-source="([^"]+)"', c)[1]: c for c in cards}
        self.assertEqual(set(by_source), {"own", "auction"})
        self.assertIn('data-my-design-index="1"', by_source["own"])
        self.assertIn('data-my-design-index="0"', by_source["auction"])
        self.assertEqual(html_text.count('class="pill auction-badge"'), 1)
        self.assertEqual(html_text.count('class="pill my-design-index fh6-move-target-trigger"'), 1)
        self.assertIn('id="auctionOnly"', html_text)
        instances = re.search(r"const FH6_MY_DESIGN_INSTANCES = (\[.*?\]);", html_text)
        self.assertIsNotNone(instances)
        self.assertIn("Livery_4221_20261101000000", instances.group(1))
        self.assertNotIn("SoulBoundLivery", instances.group(1))

    def test_paint_count_is_my_designs_only(self):
        """「ペイント数」は、今のスナップショットのマイデザインだけ。購入・古いスナップショットの残り・ほかの保存の項目は数えない。"""
        o = self.o
        save = self.base / "save" / "u_0"
        containers = save / "770" / "ContainersRoot"
        group = containers / "LayerGroup_01ace4ae-af88-4543-ab24-be7adf2eaf4f"
        base = containers / "BaseLivery_0340_m0_20261109105228"
        old = save / "760" / "ContainersRoot" / "Livery_0261_20261001000000"
        for folder in (group, base, old):
            folder.mkdir(parents=True)
        (group / "header").write_bytes(make_header("Group", "Maker", OWN_REF))
        (group / "C_group").write_bytes(make_c_livery(10, seed=3, car_id=4221))
        (base / "header").write_bytes(make_header("Base", "", OWN_REF))
        (base / "C_livery").write_bytes(make_c_livery(10, seed=4, car_id=340))
        (old / "header").write_bytes(make_header("Old", "Maker", OWN_REF))
        (old / "C_livery").write_bytes(make_c_livery(20, seed=5, car_id=261))
        records, fh6_records, stats = o.scan_liveries(self.base / "save")
        self.assertEqual(len(records), 3)  # カード：マイデザイン・購入・古いスナップショットの残り
        self.assertEqual((stats["my_design_liveries"], stats["auction_liveries"]), (1, 1))
        out = self.base / "out"
        html_text = o.write_report(self.base / "save", records, stats, out, embed_images=True,
                                   fh6_records=fh6_records).read_text(encoding="utf-8")
        self.assertIn('<div class="stat-value">1</div><div class="stat-label">ペイント数</div>', html_text)
        self.assertIn("＋購入 <b>1</b>", html_text)
        self.assertIn("<strong>1</strong>件のペイント /", html_text)
        self.assertIn("<dt>ペイント</dt><dd><b>1</b>件</dd>", html_text)
        self.assertIn("<dt>購入</dt><dd><b>1</b>件</dd>", html_text)

    def test_no_thumbnail_list_leaves_auction_without_image(self):
        (self.cache / ".manifest").unlink()
        records, _, stats = self.o.scan_liveries(self.base / "save")
        auction = next(r for r in records if r.source_kind == "auction")
        self.assertEqual((auction.image_path, stats["auction_with_thumbnail"]), ("", 0))


if __name__ == "__main__":
    unittest.main()
