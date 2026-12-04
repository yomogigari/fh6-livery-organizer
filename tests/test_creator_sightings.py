"""作成者のまとめの「FH6 の画面の今の名前」の候補（Navigator Bridge の記録を読むだけ）の試験。

名前はすべて架空です。窓は出しません。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_creator_links import ORGANIZER_SOURCE, load_module


class CreatorSightingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_creator_sightings", ORGANIZER_SOURCE)

    def rec(self, creator: str, timestamp: str = "20261101000000"):
        return SimpleNamespace(creator=creator, timestamp_raw=timestamp, timestamp_local_guess=timestamp,
                               creator_representative="", creator_aliases=[], c_livery_sha256_16="",
                               car_id=None, content_signature=None, title="")

    def sighting(self, header, screen, count, last="2026-12-02T10:00:00"):
        return {"header": header, "screen": screen, "count": count, "last_seen": last}

    def test_only_pairs_read_twice_with_a_known_header_name(self):
        records = [self.rec("OldName1"), self.rec("Other22")]
        sightings = [
            self.sighting("OldName1", "NewName9", 2),
            self.sighting("OldName1", "Typo99", 1),  # 1 回だけ：読み違いかもしれないので出さない
            self.sighting("Missing7", "Someone", 5),  # header の名前のペイントが無い
            self.sighting("Other22", "OTHER22", 4),  # 大文字・小文字だけの違い
            {"header": 3, "screen": None, "count": "x"},
        ]
        found = self.o.creator_sighting_candidates(records, [], sightings)
        self.assertEqual([item["names"] for item in found], [("OldName1", "NewName9")])
        self.assertEqual((found[0]["count"], found[0]["screen_known"]), (2, False))

    def test_lookalike_readings_are_one_candidate(self):
        found = self.o.creator_sighting_candidates([self.rec("OldName1")], [], [
            self.sighting("OldName1", "NEWlD 13", 4), self.sighting("OldName1", "NEWID 13", 9)])
        self.assertEqual([(item["names"], item["count"]) for item in found], [(("OldName1", "NEWID 13"), 13)])

    def test_screen_name_becomes_representative(self):
        records = [self.rec("OldName1", "20261101000000"), self.rec("MidName5", "20261120000000")]
        groups = [["MidName5", "NewName9", "OldName1"]]
        # 画面で読んだ記録が無ければ、取得日時の新しいペイントの名前
        self.assertEqual(self.o.creator_representatives(records, groups, [])["OldName1"], "MidName5")
        # 画面で読んだ名前（ペイントが無くても）を代表名にする
        sightings = [self.sighting("OldName1", "NewName9", 2)]
        reps = self.o.creator_representatives(records, groups, sightings)
        self.assertEqual({reps[name] for name in groups[0]}, {"NewName9"})
        # 画面の名前が 2 つあれば、最後に読んだ物
        groups = [["MidName5", "NewName9", "OldName1", "Latest77"]]
        sightings = [self.sighting("OldName1", "NewName9", 2, "2026-12-01T10:00:00"),
                     self.sighting("MidName5", "Latest77", 2, "2026-12-02T09:00:00")]
        self.assertEqual(self.o.creator_representatives(records, groups, sightings)["OldName1"], "Latest77")
        # 組のペイントが 1 件も無ければ、今までどおり何もしない
        self.assertEqual(self.o.creator_representatives([], groups, sightings), {})

    def test_linked_pairs_are_not_candidates(self):
        records = [self.rec("OldName1"), self.rec("NewName9")]
        sightings = [self.sighting("OldName1", "NewName9", 3)]
        self.assertEqual(self.o.creator_sighting_candidates(records, [["NewName9", "OldName1"]], sightings), [])
        found = self.o.creator_sighting_candidates(records, [], sightings)
        self.assertTrue(found[0]["screen_known"])

    def test_file_is_next_to_the_shared_move_settings_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = Path(tmp) / "navigator-bridge-settings.json"
            with mock.patch.object(self.o, "navigator_shared_settings_path", return_value=settings):
                path = self.o.creator_sightings_path()
                self.assertEqual(path, Path(tmp) / "navigator-bridge-creator-sightings.json")
                self.assertEqual(self.o.load_creator_sightings(), [])
                path.write_text(json.dumps({"version": 1, "sightings": [self.sighting("A1b", "C2d", 2)]}),
                                encoding="utf-8")
                before = path.read_bytes()
                self.assertEqual(self.o.load_creator_sightings()[0]["screen"], "C2d")
                overview = self.o.creator_links_overview([self.rec("A1b")], [])
                self.assertEqual([item["names"] for item in overview["screen_candidates"]], [("A1b", "C2d")])
                self.assertEqual(path.read_bytes(), before)
                path.write_text(json.dumps({"version": 9, "sightings": []}), encoding="utf-8")
                self.assertEqual(self.o.load_creator_sightings(), [])

    def test_same_file_name_as_bridge(self):
        bridge_source = (ORGANIZER_SOURCE.parents[1] / "navigator_bridge" / "navigator-bridge-for-fh6.py").read_text(
            encoding="utf-8")
        self.assertIn(f'CREATOR_SIGHTINGS_FILE = "{self.o.CREATOR_SIGHTINGS_FILE}"', bridge_source)

    def test_candidate_row_text_in_both_languages(self):
        from locales import en, ja
        for strings in (ja.STRINGS, en.STRINGS):
            text = strings["creator_links.screen_candidate_row"].format(header="A", screen="B", count=2, last_seen="x")
            self.assertIn("A → B", text)


if __name__ == "__main__":
    unittest.main()
