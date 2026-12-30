"""更新版の検出（同じ作成者が出し直したペイント）の試験。

記録・題名・作成者はすべて架空です。窓は出しません。
"""
from __future__ import annotations

import dataclasses
import re
import tempfile
import unittest
from pathlib import Path

from tests.test_creator_links import ORGANIZER_SOURCE, load_module


class UpdateVersionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_update_versions", ORGANIZER_SOURCE)

    def record(self, index: int, title: str, creator: str, timestamp: str, *, car_id: int = 3960,
               fingerprint: str | None = None, upload: str = ""):
        o = self.o
        return o.LiveryRecord(
            livery_id=f"Livery_{car_id:04d}_{timestamp}", car_id=car_id, car_id_folder=car_id,
            car_id_c_livery=car_id, car_id_verified=True, timestamp_raw=timestamp,
            timestamp_local_guess=o.parse_timestamp(timestamp), fh6_date_raw=upload, fh6_date_display=upload,
            title=title, description="", creator=creator, header_strings=[],
            vehicle_display_name="Sample Car", vehicle_make="Make", vehicle_model="Model", vehicle_year=2020,
            vehicle_asset="asset", vehicle_source="sample", source_dir=f"Livery_{index}",
            relative_source_dir=f"Livery_{index}", snapshot_name="current", preferred_copy=True,
            header_path="", c_livery_path="", image_path="", report_image="", header_size=1, c_livery_size=1,
            image_size=0, header_sha256_16=f"{index:016x}", c_livery_sha256_16=f"{index + 100:016x}",
            image_sha256_16="", fingerprint=fingerprint or f"{index:032x}", c_livery_compressed_size=1,
            c_livery_uncompressed_size=1, c_livery_zlib_valid=True, vinyl_count=10, duplicate_copies=1,
            duplicate_sources=[], livery_reference_id=f"ref{index}", applied_state="unknown",
            applied_reference_paths=[], parse_warnings=[], ui_key=f"key{index}",
        )

    def roles(self, records, content_groups=()):
        self.o.apply_creator_links(records, [])
        found = self.o.build_update_versions(records, content_groups)
        return {key: value["role"] for key, value in found.items()}

    def test_same_title_same_creator_same_car(self):
        records = [self.record(1, "Akari Ver2", "Maker", "20260101000000"),
                   self.record(2, "AKARI  ver2", "Maker", "20260301000000"),
                   self.record(3, "Akari Ver2", "Someone", "20260401000000")]
        self.assertEqual(self.roles(records), {"key1": "older", "key2": "latest"})

    def test_similar_content_with_a_new_title(self):
        records = [self.record(1, "Nagi", "Maker", "20260101000000"),
                   self.record(2, "Nagi 2026", "Maker", "20260301000000")]
        self.assertEqual(self.roles(records), {})
        self.assertEqual(self.roles(records, [records]), {"key1": "older", "key2": "latest"})
        found = self.o.build_update_versions(records, [records])
        self.assertEqual((found["key1"]["reason"], found["key2"]["older_count"]), ("content", 1))

    def test_rules_that_keep_other_paints_out(self):
        cases = {
            "other car": [self.record(1, "Same", "Maker", "20260101000000"),
                          self.record(2, "Same", "Maker", "20260301000000", car_id=3921)],
            "no creator": [self.record(1, "Same", "", "20260101000000"),
                           self.record(2, "Same", "", "20260301000000")],
            "re-download": [self.record(1, "Same", "Maker", "20260101000000", fingerprint="f" * 32),
                            self.record(2, "Same", "Maker", "20260301000000", fingerprint="f" * 32)],
            "one letter title": [self.record(1, "A", "Maker", "20260101000000"),
                                 self.record(2, "a", "Maker", "20260301000000")],
            "same acquired time": [self.record(1, "Same", "Maker", "20260301000000"),
                                   self.record(2, "Same", "Maker", "20260301000000")],
            "older upload acquired later": [
                self.record(1, "Same", "Maker", "20260101000000", upload="2026-05-01"),
                self.record(2, "Same", "Maker", "20260301000000", upload="2026-02-01")],
        }
        for name, records in cases.items():
            with self.subTest(name):
                self.assertEqual(self.roles(records), {})

    def test_linked_creator_names_count_as_one(self):
        records = [self.record(1, "Karen944T", "ponkichi212121", "20260101000000"),
                   self.record(2, "Karen944T", "Noward774", "20260301000000")]
        self.assertEqual(self.roles(records), {})
        self.o.apply_creator_links(records, [["Noward774", "ponkichi212121"]])
        found = self.o.build_update_versions(records)
        self.assertEqual({key: value["role"] for key, value in found.items()}, {"key1": "older", "key2": "latest"})

    def test_copy_of_the_latest_is_not_an_older_version(self):
        records = [self.record(1, "Same", "Maker", "20260101000000"),
                   self.record(2, "Same", "Maker", "20260301000000", fingerprint="e" * 32),
                   self.record(3, "Same", "Maker", "20260201000000", fingerprint="e" * 32)]
        self.assertEqual(self.roles(records), {"key1": "older", "key2": "latest", "key3": "latest"})

    def test_report_cards_filter_and_bulk_action(self):
        o = self.o
        records = [self.record(1, "Akari Ver2", "Maker", "20260101000000"),
                   self.record(2, "Akari Ver2", "Maker", "20260301000000"),
                   self.record(3, "Solo", "Maker", "20260201000000")]
        o.apply_creator_links(records, [])
        stats = {
            "livery_folders": 3, "unique_liveries": 3, "unique_car_ids": 1, "historical_duplicate_copies": 0,
            "fh6_exact_duplicate_groups": 0, "fh6_exact_duplicate_cards": 0, "fh6_exact_duplicate_instances": 0,
            "vehicle_db_size": 0, "scan_finished_local": "2026-12-02 09:00:00 JST",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            html_path = o.write_report(root, records, stats, Path(tmp) / "out", embed_images=True, fh6_records=records)
            text = html_path.read_text(encoding="utf-8")
        roles = dict(re.findall(r'data-key="([^"]+)"[^>]*?data-update-role="([^"]*)"', text, re.S))
        self.assertEqual(roles, {"key1": "older", "key2": "latest", "key3": ""})
        self.assertEqual(text.count('<span class="pill update-older"'), 1)
        self.assertEqual(text.count('<span class="pill update-latest"'), 1)
        for needle in ('id="updateOnly"', 'id="bulkOlderVersions"', "function markVisibleOlderVersionsForDelete()",
                       'if (updateOnly && !card.dataset.updateRole) return false;', "updateOnly: updateOnlyMode,",
                       'pushUndo({type:"bulk", items, label:`表示中の古いバージョン${older.length}件→削除候補`});'):
            with self.subTest(needle=needle[:40]):
                self.assertIn(needle, text)

    def test_english_texts(self):
        from locales import en
        for text in ("更新版の組のみ", "更新版あり", "これが最新", "表示中の古いバージョン→削除候補"):
            self.assertIn(text, en.REPORT_TEXT)
        for text in ("同じ作成者が再公開したペイント（同じタイトルか中身が近く、同じ車種）の組だけを表示",
                     "表示中のカードのうち「更新版あり」（古いバージョン）だけを削除候補にします。元に戻すで戻せます"):
            self.assertIn(text, en.REPORT_ATTR)
        self.assertIn("更新版の組のみ \\((\\d+)組", en.REPORT_DYNAMIC_RULES_JS)

    def test_record_fields_are_unchanged(self):
        self.assertNotIn("update_role", {field.name for field in dataclasses.fields(self.o.LiveryRecord)})


if __name__ == "__main__":
    unittest.main()
