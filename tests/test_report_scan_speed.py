"""レポートの生成を速くした所の試験。

- 図形の記録の読み取り・監査の特徴・中身の要約が、1つずつ数える元のやり方と同じ結果になること。
- Liveryフォルダーの3ファイルは、大きさ・更新日時が同じなら読み直さず、変わったら読み直すこと。
- キャッシュに無いC_liveryの解析を別のプロセスで動かしても、同じ結果になること。
"""
from __future__ import annotations

import collections
import importlib.util
import math
import os
import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_DIR = ROOT / "src" / "organizer"
ORGANIZER_SOURCE = ORGANIZER_DIR / "livery-organizer-for-fh6.py"
AUDIT_SOURCE = ORGANIZER_DIR / "livery-authorship-audit.py"


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SPECIAL_VALUES = [
    0.0, -0.0, 1e-13, -1e-13, 1e-12, 9.5e-13, 2.0 ** -39, 2.0 ** -40, 1e7, -1e7, 1.0000001e7,
    8388608.0, 9999999.0, float("inf"), float("-inf"), float("nan"), 3.4e38, 1.5, -2.25, 1234.5,
]


def random_blob(rng: random.Random) -> bytes:
    """2バイト・1バイトの接頭の記録、途中で切れた記録、ごみのバイトを混ぜた並びを作ります。"""
    parts = []
    for _ in range(rng.randrange(0, 40)):
        kind = rng.random()
        values = [rng.choice(SPECIAL_VALUES) if rng.random() < 0.15 else rng.uniform(-3000, 3000) for _ in range(6)]
        body = struct.pack("<H6f4B", rng.randrange(65536), *values, *[rng.randrange(256) for _ in range(4)])
        if kind < 0.55:
            parts.append(bytes([rng.choice([0, 1]), 2]) + body)
        elif kind < 0.7:
            parts.append(b"\x02" + body)
        elif kind < 0.85:
            parts.append(bytes(rng.choice([0, 1, 2, 3, 255]) for _ in range(rng.randrange(1, 6))))
        else:
            parts.append((bytes([0, 2]) + body)[:rng.randrange(1, 32)])
    return b"".join(parts)


def reference_features(audit, records):
    """速くする前の _extract_features と同じ計算です。"""
    shape_ids = [record[0] for record in records]
    transforms = [value for record in records for value in record[1]]
    colors = [record[2] for record in records]
    return {
        "record_count": len(records),
        "dominant_shape_ratio": round(audit._dominant_ratio(shape_ids), 6),
        "shape_entropy_bits": round(audit._entropy(shape_ids), 6),
        "color_entropy_bits": round(audit._entropy(colors), 6),
        "dominant_color_ratio": round(audit._dominant_ratio(colors), 6),
        "mantissa_low8_zero_ratio": round(audit._mantissa_low8_zero_ratio_slow(transforms), 6),
    }


def make_c_livery(shapes: int, car_id: int = 1234, seed: int = 0) -> bytes:
    rng = random.Random(seed)
    root = bytearray(b"vlrc" + b"\x00" * 0x40)
    struct.pack_into("<I", root, 0x10, car_id)
    gyvl = bytearray(b"gyvl" + b"\x00" * 0x11)
    for index in range(shapes):
        gyvl += b"\x00\x02" + struct.pack(
            "<H6f4B", rng.randrange(5, 9), float(index * 8), rng.uniform(0, 512), 0.0, 1.0, 1.0, 0.0,
            *[rng.randrange(256) for _ in range(4)],
        )
    counters = b"yrvl" + struct.pack("<12I", shapes, *([0] * 11))
    dec = bytes(root + gyvl + counters + b"yrvl" + b"\x00" * 16)
    payload = zlib.compress(dec)
    return struct.pack("<II", len(payload), len(dec)) + payload


class ArtworkScanEquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = load_module("livery-authorship-audit", AUDIT_SOURCE)

    def test_scan_matches_bytewise_scan(self):
        rng = random.Random(20261129)
        total = 0
        for _ in range(3000):
            blob = random_blob(rng)
            start = rng.randrange(0, 4)
            end = len(blob) - rng.randrange(0, 4)
            fast = self.audit._scan_records(blob, start, end)
            slow = self.audit._scan_records_bytewise(blob, start, end)
            self.assertEqual(repr(fast), repr(slow))
            total += len(fast)
        self.assertGreater(total, 10000)

    def test_mantissa_ratio_matches_slow_count(self):
        rng = random.Random(7)
        for _ in range(500):
            values = [rng.choice(SPECIAL_VALUES) if rng.random() < 0.3 else rng.uniform(-1e4, 1e4)
                      for _ in range(rng.randrange(0, 60))]
            self.assertEqual(
                self.audit._mantissa_low8_zero_ratio(values),
                self.audit._mantissa_low8_zero_ratio_slow(values),
            )
        self.assertEqual(self.audit._mantissa_low8_zero_ratio([0.0, -0.0]), 0.0)
        self.assertEqual(self.audit._mantissa_low8_zero_ratio(iter([1.0, 1.1])), 0.5)

    def test_features_match_reference(self):
        rng = random.Random(11)
        for _ in range(300):
            records = self.audit._scan_records_bytewise(random_blob(rng), 0, 10 ** 9)
            if records:
                self.assertEqual(self.audit._extract_features(records), reference_features(self.audit, records))


class PaintContentHashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.organizer = load_module("fh6_organizer_scan_speed", ORGANIZER_SOURCE)

    def test_element_hashes_match_occurrence_numbered_reference(self):
        o = self.organizer
        rng = random.Random(3)
        records = []
        for _ in range(4000):
            # 同じ鍵が何度も出るよう、値の幅を狭くします。
            values = (rng.choice([0.0, 2.0, 6.0, 10.0]), rng.choice([-2.0, 2.0, 3.9]), 0.0,
                      rng.choice([0.0625, 0.1875, 1.0]), 1.0, 0.0)
            records.append((rng.randrange(3), values, (rng.randrange(0, 64), 16, 255, 255)))
        seen: dict[tuple, int] = {}
        expected = []
        for shape_id, values, rgba in records:
            key = (shape_id, round(values[0] / 4), round(values[1] / 4), round(values[3] * 8), round(values[4] * 8),
                   rgba[0] >> 4, rgba[1] >> 4, rgba[2] >> 4, rgba[3] >> 4)
            occurrence = seen.get(key, 0)
            seen[key] = occurrence + 1
            expected.append(hash((key, occurrence)) & o._PAINT_CONTENT_HASH_MASK)
        self.assertEqual(collections.Counter(o._paint_content_element_hashes(records)), collections.Counter(expected))
        self.assertEqual(o.paint_content_signature(records)["n"], len(records))


class LiveryFileCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.organizer = load_module("fh6_organizer_scan_speed_cache", ORGANIZER_SOURCE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.tmp_path / "local"),
            "XDG_CACHE_HOME": str(self.tmp_path / "cache"),
            "FH6_ORGANIZER_ANALYSIS_PROCESSES": "0",
        }, clear=False)
        self.env.start()
        self.reset_memory()
        self.save_root = self.tmp_path / "save" / "current" / "ContainersRoot"
        self.livery = self.save_root / "Livery_1234_20261101000000"
        self.livery.mkdir(parents=True)
        (self.livery / "header").write_bytes(b"\x00" * 64)
        (self.livery / "C_livery").write_bytes(make_c_livery(300))
        (self.livery / "bigThumb.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP")

    def tearDown(self):
        self.env.stop()
        self.reset_memory()
        self.tmp.cleanup()

    def reset_memory(self):
        o = self.organizer
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._PAINT_CONTENT_PAIR_CACHE.clear()
            o._LIVERY_FILE_CACHE.clear()
            o._LIVERY_FILE_CACHE_SEEN.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = False
            o._AUTHORSHIP_AUDIT_CACHE_DIRTY = False

    def scan(self):
        records, *_ = self.organizer.scan_liveries(self.tmp_path / "save")
        return records

    def test_unchanged_files_are_not_read_again_and_give_same_record(self):
        first = self.scan()
        self.assertEqual(len(first), 1)
        self.reset_memory()  # 別のプロセスで開き直したのと同じ（キャッシュはファイルから読む）
        with mock.patch.object(self.organizer, "_read_livery_file_once", side_effect=AssertionError("読み直した")):
            second = self.scan()
        self.assertEqual(self.organizer.asdict(first[0]), self.organizer.asdict(second[0]))

    def test_changed_file_is_read_again(self):
        self.scan()
        self.reset_memory()
        (self.livery / "C_livery").write_bytes(make_c_livery(310, seed=1))
        calls = []
        original = self.organizer._read_livery_file_once

        def spy(path):
            calls.append(path.name)
            return original(path)

        with mock.patch.object(self.organizer, "_read_livery_file_once", side_effect=spy):
            record = self.scan()[0]
        self.assertIn("C_livery", calls)
        self.assertEqual(record.vinyl_count, 310)

    def test_same_size_with_new_mtime_is_read_again(self):
        self.scan()
        self.reset_memory()
        header = self.livery / "header"
        header.write_bytes(b"\x01" * 64)
        stat = header.stat()
        os.utime(header, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))
        with mock.patch.object(self.organizer, "_read_livery_file_once", wraps=self.organizer._read_livery_file_once) as spy:
            self.scan()
        self.assertTrue(spy.called)

    def test_member_paths_match_normpath(self):
        record = self.scan()[0]
        o = self.organizer
        self.assertEqual(record.source_dir, o.normpath(self.livery))
        self.assertEqual(record.c_livery_path, o.normpath(self.livery / "C_livery"))
        self.assertEqual(record.image_path, o.normpath(self.livery / "bigThumb.webp"))
        self.assertEqual(record.c_livery_sha256_16, o.sha256_short(self.livery / "C_livery"))


class AnalysisProcessPoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 子のプロセスが同じ名前で読み込めるよう、ファイル名のままの名前で読み込みます。
        cls.organizer = load_module("livery-organizer-for-fh6", ORGANIZER_SOURCE)

    def test_process_pool_gives_same_result(self):
        o = self.organizer
        datas = [make_c_livery(200 + index, seed=index) for index in range(3)] + [b"short", b"\x00" * 8 + b"bad"]
        expected = [o.analyze_c_livery_bytes(data) for data in datas]
        pool = o._AnalysisProcessPool(2)
        try:
            with mock.patch.object(o, "ANALYSIS_PROCESS_START_AFTER", 0):
                got = [pool.analyze(data) for data in datas]
            self.assertFalse(pool.failed, "子のプロセスで解析できなかった")
        finally:
            pool.close()
        self.assertEqual(repr(got), repr(expected))

    def test_disabled_by_environment(self):
        with mock.patch.dict(os.environ, {"FH6_ORGANIZER_ANALYSIS_PROCESSES": "0"}):
            self.assertEqual(self.organizer._analysis_process_count(), 0)

    def test_nuitka_exe_uses_processes(self):
        # Nuitka の EXE（モジュールに __compiled__ が付く）でも並べる。子は EXE 自身を起動し直す。
        o = self.organizer
        with mock.patch.dict(os.environ, {"FH6_ORGANIZER_ANALYSIS_PROCESSES": "2"}), \
                mock.patch.dict(o.__dict__, {"__compiled__": object()}):
            self.assertEqual(o._analysis_process_count(), 2)

    def test_other_frozen_exe_does_not_use_processes(self):
        # sys.frozen を付ける形（PyInstaller など）は、子の起動を確かめていないので並べない。
        with mock.patch.dict(os.environ, {"FH6_ORGANIZER_ANALYSIS_PROCESSES": "2"}), \
                mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(self.organizer._analysis_process_count(), 0)


if __name__ == "__main__":
    unittest.main()
