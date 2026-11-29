"""作成者のまとめ（名前が変わった作成者を同じ人として扱う）の試験。

結び付け・外す・代表名の決め方・候補の出し方・設定への保存と読み込み・レポートの表示を確かめます。
"""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import os
import random
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_SOURCE = ROOT / "src" / "organizer" / "livery-organizer-for-fh6.py"


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def make_c_livery(shapes: int, seed: int, car_id: int = 3960) -> bytes:
    rng = random.Random(seed)
    root = bytearray(b"vlrc" + b"\x00" * 0x40)
    struct.pack_into("<I", root, 0x10, car_id)
    gyvl = bytearray(b"gyvl" + b"\x00" * 0x11)
    for index in range(shapes):
        gyvl += b"\x00\x02" + struct.pack(
            "<H6f4B", 7, float(index * 8), float(rng.randrange(0, 64) * 8), 0.0, 1.0, 1.0, 0.0, 200, 40, 40, 255,
        )
    counters = b"yrvl" + struct.pack("<12I", shapes, *([0] * 11))
    dec = bytes(root + gyvl + counters + b"yrvl" + b"\x00" * 16)
    payload = zlib.compress(dec)
    return struct.pack("<II", len(payload), len(dec)) + payload


class CreatorLinkModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_creator_links", ORGANIZER_SOURCE)

    def rec(self, creator: str, timestamp: str, **extra):
        return SimpleNamespace(creator=creator, timestamp_raw=timestamp, timestamp_local_guess=timestamp,
                               creator_representative="", creator_aliases=[], **extra)

    def test_normalize_merges_overlaps_and_drops_bad_values(self):
        o = self.o
        raw = {"version": 1, "groups": [["A", "B"], ["B", "C"], ["D"], "x", [1, "E", "F"], ["", " "]]}
        self.assertEqual(o.normalize_creator_links(raw), [["A", "B", "C"], ["E", "F"]])
        self.assertEqual(o.normalize_creator_links(None), [])
        self.assertEqual(o.normalize_creator_links({"version": 1, "groups": "A"}), [])
        # 知らない版は使いません（まとめない）
        self.assertEqual(o.normalize_creator_links({"version": 2, "groups": [["A", "B"]]}), [])

    def test_link_and_unlink(self):
        o = self.o
        groups = o.link_creator_names([], ["Kamikaze S7", "Kamikaze SSSSSS"])
        self.assertEqual(groups, [["Kamikaze S7", "Kamikaze SSSSSS"]])
        groups = o.link_creator_names(groups, ["Kamikaze SSSSSS", "Old Name"])
        self.assertEqual(groups, [["Kamikaze S7", "Kamikaze SSSSSS", "Old Name"]])
        groups = o.unlink_creator_name(groups, "Old Name")
        self.assertEqual(groups, [["Kamikaze S7", "Kamikaze SSSSSS"]])
        # 残りが1人になった組はなくなります
        self.assertEqual(o.unlink_creator_name(groups, "Kamikaze S7"), [])

    def test_representative_is_newest_acquired_name(self):
        o = self.o
        groups = [["Kamikaze S7", "Kamikaze SSSSSS"]]
        records = [
            self.rec("Kamikaze SSSSSS", "20260517131003"),
            self.rec("Kamikaze S7", "20260814153551"),
            self.rec("Kamikaze SSSSSS", "20260601000000"),
            self.rec("Other", "20261201000000"),
        ]
        reps = o.apply_creator_links(records, groups)
        self.assertEqual(reps, {"Kamikaze S7": "Kamikaze S7", "Kamikaze SSSSSS": "Kamikaze S7"})
        self.assertEqual([r.creator_representative for r in records],
                         ["Kamikaze S7", "Kamikaze S7", "Kamikaze S7", "Other"])
        self.assertEqual(records[0].creator_aliases, ["Kamikaze S7", "Kamikaze SSSSSS"])
        self.assertEqual(records[3].creator_aliases, [])
        # 古い名前で新しく取得したペイントがあれば、そちらが代表名になります
        records.append(self.rec("Kamikaze SSSSSS", "20261101000000"))
        self.assertEqual(o.creator_representatives(records, groups)["Kamikaze S7"], "Kamikaze SSSSSS")

    def test_same_time_uses_name_order(self):
        o = self.o
        records = [self.rec("beta", "20260101000000"), self.rec("Alpha", "20260101000000")]
        self.assertEqual(o.creator_representatives(records, [["Alpha", "beta"]])["beta"], "Alpha")

    def test_group_without_paints_has_no_effect(self):
        o = self.o
        records = [self.rec("Solo", "20260101000000")]
        o.apply_creator_links(records, [["X", "Y"]])
        self.assertEqual(records[0].creator_representative, "Solo")

    def test_overview_lists_counts_and_links(self):
        o = self.o
        records = [self.rec("A", "20260101000000"), self.rec("A", "20260102000000"), self.rec("B", "20260301000000")]
        with mock.patch.object(o, "creator_link_candidates", return_value=[]):
            overview = o.creator_links_overview(records, [["A", "B"]])
        self.assertEqual([(c["name"], c["count"], c["representative"]) for c in overview["creators"]],
                         [("A", 2, "B"), ("B", 1, "B")])
        self.assertEqual(overview["links"][0]["representative"], "B")
        self.assertEqual([n["name"] for n in overview["links"][0]["names"]], ["A", "B"])


class CreatorLinkCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_creator_candidates", ORGANIZER_SOURCE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.tmp_path / "cache"),
                                                "LOCALAPPDATA": str(self.tmp_path / "local")})
        self.env.start()
        o = self.o
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._PAINT_CONTENT_PAIR_CACHE.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = True
        self.counter = 0

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def record(self, creator: str, raw: bytes, timestamp: str, car_id: int = 3960):
        self.counter += 1
        path = self.tmp_path / f"L{self.counter}" / "C_livery"
        path.parent.mkdir()
        path.write_bytes(raw)
        *_, signature = self.o.inspect_c_livery_full(path)
        return SimpleNamespace(
            car_id=car_id, ui_key=f"k{self.counter}", creator=creator, title=f"T{self.counter}",
            c_livery_path=str(path), c_livery_sha256_16=self.o.hashlib.sha256(raw).hexdigest()[:16],
            content_signature=signature, timestamp_raw=timestamp, timestamp_local_guess=timestamp,
        )

    def test_similar_content_with_different_creators_is_candidate_until_linked(self):
        o = self.o
        old = self.record("Kamikaze SSSSSS", make_c_livery(80, seed=1), "20260517131003")
        new = self.record("Kamikaze S7", make_c_livery(80, seed=1), "20260814153551")
        other = self.record("Someone", make_c_livery(80, seed=99), "20260901000000")
        candidates = o.creator_link_candidates([old, new, other], [])
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["names"], ("Kamikaze S7", "Kamikaze SSSSSS"))
        self.assertEqual(candidates[0]["cars"], [3960])
        self.assertGreaterEqual(candidates[0]["score"], o.PAINT_CONTENT_SIMILARITY_THRESHOLD)
        # 結び付けた後は候補に出しません（自動では結び付けない）
        self.assertEqual(o.creator_link_candidates([old, new, other], [["Kamikaze S7", "Kamikaze SSSSSS"]]), [])

    def test_different_car_is_not_candidate(self):
        o = self.o
        a = self.record("A", make_c_livery(80, seed=1), "20260101000000", car_id=1)
        b = self.record("B", make_c_livery(80, seed=1), "20260102000000", car_id=2)
        self.assertEqual(o.creator_link_candidates([a, b], []), [])


class CreatorLinkSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_creator_settings", ORGANIZER_SOURCE)

    def test_save_and_load_settings(self):
        o = self.o
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"APPDATA": tmp}):
            o.save_settings({o.CREATOR_LINKS_SETTINGS_KEY: o.creator_links_payload([["B", "A"], ["A", "C"]])})
            saved = json.loads(o.settings_path().read_text(encoding="utf-8"))
            self.assertEqual(saved["creator_links"], {"version": 1, "groups": [["A", "B", "C"]]})
            self.assertEqual(o.normalize_creator_links(o.load_settings().get("creator_links")), [["A", "B", "C"]])
            counts = o._creator_links_support_counts()
        self.assertEqual(counts, (1, 3))

    def test_gui_keeps_unknown_version_until_edited(self):
        o = self.o
        future = {"version": 9, "groups": [["A", "B"]], "extra": True}
        app = SimpleNamespace(_creator_links_raw=future, _creator_links=o.normalize_creator_links(future),
                              _creator_links_edited=False)
        self.assertIs(o.App._creator_links_setting(app), future)
        app._creator_links_edited = True
        app._creator_links = [["C", "D"]]
        self.assertEqual(o.App._creator_links_setting(app), {"version": 1, "groups": [["C", "D"]]})

    def test_support_text_has_creator_links(self):
        o = self.o
        text = o.format_support_environment_text({"preflight": {}, "creator_links": (2, 5)})
        self.assertIn(o.tr("support.field.creator_links"), text)
        self.assertIn(o.tr("support.creator_links_value", groups=2, names=5), text)


class CreatorLinkReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_creator_report", ORGANIZER_SOURCE)

    def record(self, index: int, creator: str, timestamp: str):
        o = self.o
        return o.LiveryRecord(
            livery_id=f"Livery_3960_{timestamp}", car_id=3960, car_id_folder=3960,
            car_id_c_livery=3960, car_id_verified=True, timestamp_raw=timestamp,
            timestamp_local_guess=o.parse_timestamp(timestamp), fh6_date_raw="", fh6_date_display="",
            title=f"Paint {index}", description="", creator=creator, header_strings=[],
            vehicle_display_name="Sample Car", vehicle_make="Make", vehicle_model="Model", vehicle_year=2020,
            vehicle_asset="asset", vehicle_source="sample", source_dir=f"Livery_{index}",
            relative_source_dir=f"Livery_{index}", snapshot_name="current", preferred_copy=True,
            header_path="", c_livery_path="", image_path="", report_image="", header_size=1, c_livery_size=1,
            image_size=0, header_sha256_16=f"{index:016x}", c_livery_sha256_16=f"{index + 100:016x}",
            image_sha256_16="", fingerprint=f"{index:032x}", c_livery_compressed_size=1,
            c_livery_uncompressed_size=1, c_livery_zlib_valid=True, vinyl_count=10, duplicate_copies=1,
            duplicate_sources=[], livery_reference_id=f"ref{index}", applied_state="unknown",
            applied_reference_paths=[], parse_warnings=[], ui_key=f"key{index}",
        )

    def test_report_counts_linked_names_as_one_creator(self):
        o = self.o
        records = [
            self.record(1, "Kamikaze SSSSSS", "20260517131003"),
            self.record(2, "Kamikaze S7", "20260814153551"),
            self.record(3, "Kamikaze S7", "20260822091329"),
            self.record(4, "Other", "20260101000000"),
        ]
        o.apply_creator_links(records, [["Kamikaze S7", "Kamikaze SSSSSS"]])
        stats = {
            "livery_folders": 4, "unique_liveries": 4, "unique_car_ids": 1, "historical_duplicate_copies": 0,
            "fh6_exact_duplicate_groups": 0, "fh6_exact_duplicate_cards": 0, "fh6_exact_duplicate_instances": 0,
            "vehicle_db_size": 0, "scan_finished_local": "2026-11-29 09:00:00 JST",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            out = Path(tmp) / "out"
            root.mkdir()
            html_path = o.write_report(root, records, stats, out, embed_images=True, fh6_records=records,
                                       export_analysis_data=True)
            text = html_path.read_text(encoding="utf-8")
            csv_text = next((out / "data").glob("*.csv")).read_text(encoding="utf-8-sig")
        chips = re.findall(r'<button class="creator-chip" type="button" data-creator="([^"]*)">', text)
        self.assertEqual(sorted(chips), ["kamikaze s7", "other"])
        self.assertIn('<span class="stat-value">2</span><span class="stat-label">作成者数</span>', text)
        cards = re.findall(r'data-creator="([^"]*)"\s+data-creator-display="([^"]*)"', text)
        self.assertEqual(sorted(cards), [("kamikaze s7", "Kamikaze S7")] * 3 + [("other", "Other")])
        self.assertIn('data-creator-original="Kamikaze SSSSSS"', text)
        self.assertIn('class="creator-former-name"', text)
        self.assertIn("（旧名：Kamikaze SSSSSS）", text)
        self.assertIn('data-creator-aliases="kamikaze s7 / kamikaze ssssss"', text)
        # 元の作成者名のデータは残し、最後の列に代表名を足します
        header = csv_text.splitlines()[0]
        self.assertTrue(header.endswith('"作成者（代表名）"'))
        self.assertIn('"Kamikaze SSSSSS"', csv_text)

    def test_unlinked_report_is_unchanged(self):
        o = self.o
        record = self.record(1, "Solo", "20260101000000")
        o.apply_creator_links([record], [])
        self.assertEqual(record.creator_representative, "Solo")
        self.assertEqual(record.creator_aliases, [])
        self.assertIn("creator_representative", {f.name for f in dataclasses.fields(o.LiveryRecord)})


if __name__ == "__main__":
    unittest.main()
