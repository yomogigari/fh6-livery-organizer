"""類似候補「ペイントの中身が近い」の試験。

C_liveryの図形の記録を丸めた鍵の多重集合で比べ、一致70%以上を同じCar IDの中で組にします。
"""
from __future__ import annotations

import importlib.util
import os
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
EN_SOURCE = ROOT / "src" / "organizer" / "locales" / "en.py"


def load_module(name: str, path: Path):
    organizer_dir = str(path.parent)
    if organizer_dir not in sys.path:
        sys.path.insert(0, organizer_dir)
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def shape(i: int, *, shape_id: int = 7, color=(200, 40, 40, 255)) -> bytes:
    # x を 8 ずつずらし、丸めた鍵が図形ごとに違うようにします。
    return b"\x00\x02" + struct.pack("<H6f4B", shape_id, float(i * 8), 16.0, 0.0, 1.0, 1.0, 0.0, *color)


def make_c_livery(records: list[bytes], car_id: int = 1234) -> bytes:
    root = bytearray(b"vlrc" + b"\x00" * 0x40)
    struct.pack_into("<I", root, 0x10, car_id)
    gyvl = bytearray(b"gyvl" + b"\x00" * 0x11)
    gyvl.extend(b"".join(records))
    counters = b"yrvl" + struct.pack("<12I", len(records), *([0] * 11))
    descriptor = b"yrvl" + b"\x00" * 16
    dec = bytes(root + gyvl + counters + descriptor)
    payload = zlib.compress(dec)
    return struct.pack("<II", len(payload), len(dec)) + payload


class PaintContentSimilarityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.organizer = load_module("fh6_organizer_content_similarity", ORGANIZER_SOURCE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.tmp_path / "cache")}, clear=False)
        self.env.start()
        o = self.organizer
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._PAINT_CONTENT_PAIR_CACHE.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = True
            o._AUTHORSHIP_AUDIT_CACHE_DIRTY = False
        self.counter = 0

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def record(self, shapes: list[bytes], *, car_id: int = 1234):
        """C_liveryを書き、類似候補の組の作り方に要る項目だけを持つ記録を返します。"""
        self.counter += 1
        path = self.tmp_path / f"Livery_{self.counter}" / "C_livery"
        path.parent.mkdir(parents=True)
        raw = make_c_livery(shapes, car_id=car_id)
        path.write_bytes(raw)
        *_, signature = self.organizer.inspect_c_livery_full(path)
        return SimpleNamespace(
            car_id=car_id,
            ui_key=f"key-{self.counter}",
            fingerprint=f"fp-{self.counter}",
            c_livery_path=str(path),
            c_livery_sha256_16=self.organizer.hashlib.sha256(raw).hexdigest()[:16],
            content_signature=signature,
        )

    def groups(self, records):
        return [
            (car_id, sorted(m.ui_key for m in members), scores)
            for car_id, members, scores in self.organizer.build_paint_content_groups(records)
        ]

    def test_same_content_with_different_metadata_is_one_group(self):
        a = self.record([shape(i) for i in range(50)])
        b = self.record([shape(i) for i in range(50)])
        groups = self.groups([a, b])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0][1], [a.ui_key, b.ui_key])
        self.assertAlmostEqual(groups[0][2][a.ui_key], 1.0)

    def test_different_content_is_not_grouped(self):
        a = self.record([shape(i) for i in range(50)])
        b = self.record([shape(i, color=(10, 200, 10, 255)) for i in range(50)])
        self.assertEqual(self.groups([a, b]), [])

    def test_different_car_is_not_grouped(self):
        a = self.record([shape(i) for i in range(50)], car_id=1)
        b = self.record([shape(i) for i in range(50)], car_id=2)
        self.assertEqual(self.groups([a, b]), [])

    def test_multiset_jaccard_and_threshold(self):
        # 共通 40・片方だけ 10 ずつ → 40 / 60 = 0.667 は候補にしない。
        base = [shape(i) for i in range(40)]
        a = self.record(base + [shape(i, shape_id=8) for i in range(10)])
        b = self.record(base + [shape(i, shape_id=9) for i in range(10)])
        self.assertEqual(self.groups([a, b]), [])
        # 共通 45・片方だけ 5 ずつ → 45 / 55 = 0.818 は候補にする。
        base = [shape(i) for i in range(45)]
        c = self.record(base + [shape(i, shape_id=8) for i in range(5)])
        d = self.record(base + [shape(i, shape_id=9) for i in range(5)])
        groups = self.groups([c, d])
        self.assertEqual(len(groups), 1)
        self.assertAlmostEqual(groups[0][2][c.ui_key], 45 / 55)
        # 同じ鍵の重なりは多重集合として数える（2 個と 1 個 → 1 / 2）。
        e = self.record([shape(1), shape(1)])
        f = self.record([shape(1)])
        sig_e, sig_f = e.content_signature, f.content_signature
        score, exact = self.organizer._paint_content_pair_estimate(
            sig_e, sig_f, frozenset(sig_e["sketch"]), frozenset(sig_f["sketch"]),
        )
        self.assertTrue(exact)
        self.assertAlmostEqual(score, 0.5)

    def test_rounding_merges_tiny_moves(self):
        # x の 1 以下のずれは、4 で割って丸めた鍵では同じになります。
        moved = [b"\x00\x02" + struct.pack("<H6f4B", 7, float(i * 8) + 0.5, 16.0, 0.0, 1.0, 1.0, 0.0, 200, 40, 40, 255)
                 for i in range(50)]
        a = self.record([shape(i) for i in range(50)])
        b = self.record(moved)
        groups = self.groups([a, b])
        self.assertEqual(len(groups), 1)
        self.assertAlmostEqual(groups[0][2][a.ui_key], 1.0)

    def test_count_ratio_below_threshold_is_skipped_without_comparing(self):
        a = self.record([shape(i) for i in range(100)])
        b = self.record([shape(i) for i in range(60)])
        with mock.patch.object(
            self.organizer, "_paint_content_pair_estimate",
            side_effect=AssertionError("図形の数の比が 0.7 未満の組は比べない"),
        ):
            self.assertEqual(self.groups([a, b]), [])

    def test_large_paints_use_sketch_and_exact_recount_near_threshold(self):
        k = self.organizer.PAINT_CONTENT_SKETCH_SIZE
        n = k * 4
        common = n - 124  # 900 / 1148 = 0.784（見積もりの帯の中）
        base = [shape(i) for i in range(common)]
        a = self.record(base + [shape(i, shape_id=8) for i in range(n - common)])
        b = self.record(base + [shape(i, shape_id=9) for i in range(n - common)])
        self.assertEqual(len(a.content_signature["sketch"]), k)
        expected = common / (2 * n - common)
        groups = self.groups([a, b])
        self.assertEqual(len(groups), 1)
        # しきい値の近くは C_livery を読み直して正確に数え、組ごとにキャッシュします。
        self.assertAlmostEqual(groups[0][2][a.ui_key], expected, places=5)
        self.assertEqual(len(self.organizer._PAINT_CONTENT_PAIR_CACHE), 1)
        with mock.patch.object(
            self.organizer, "_paint_content_elements_from_path",
            side_effect=AssertionError("キャッシュした正確な一致を使う"),
        ):
            self.assertAlmostEqual(self.groups([a, b])[0][2][a.ui_key], expected, places=5)

    def test_non_transitive_pairs_are_connected_into_one_group(self):
        # A〜B・B〜C は 0.82、A〜C は 0.67。つながった 3 件を 1 グループにします。
        a = self.record([shape(i) for i in range(0, 50)])
        b = self.record([shape(i) for i in range(5, 55)])
        c = self.record([shape(i) for i in range(10, 60)])
        groups = self.groups([a, b, c])
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0][1], sorted([a.ui_key, b.ui_key, c.ui_key]))
        self.assertAlmostEqual(groups[0][2][a.ui_key], 45 / 55)
        self.assertAlmostEqual(groups[0][2][b.ui_key], 45 / 55)

    def test_signature_survives_persistent_cache_without_decompressing(self):
        path = self.tmp_path / "C_livery"
        path.write_bytes(make_c_livery([shape(i) for i in range(400)]))
        first = self.organizer.inspect_c_livery_full(path)
        self.assertEqual(first[-1]["n"], 400)
        self.organizer._save_authorship_audit_cache()
        o = self.organizer
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = False
        with mock.patch.object(o.zlib, "decompress", side_effect=AssertionError("キャッシュを使う")):
            second = o.inspect_c_livery_full(path)
        self.assertEqual(second, first)
        self.assertEqual(o.inspect_c_livery_with_audit(path), first[:7])

    def test_cache_schema_was_bumped_for_content_signature(self):
        self.assertGreaterEqual(self.organizer.AUTHORSHIP_AUDIT_CACHE_SCHEMA_VERSION, 3)

    def test_cache_from_other_hash_is_discarded(self):
        o = self.organizer
        path = self.tmp_path / "C_livery"
        path.write_bytes(make_c_livery([shape(i) for i in range(30)]))
        o.inspect_c_livery_full(path)
        o._save_authorship_audit_cache()
        cache_path = o._authorship_audit_cache_path()
        payload = o.json.loads(cache_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["content_hash_probe"], o.PAINT_CONTENT_HASH_PROBE)
        self.assertTrue(payload["entries"])
        payload["content_hash_probe"] = o.PAINT_CONTENT_HASH_PROBE ^ 1
        cache_path.write_text(o.json.dumps(payload), encoding="utf-8")
        with o._AUTHORSHIP_AUDIT_CACHE_LOCK:
            o._AUTHORSHIP_AUDIT_CACHE.clear()
            o._AUTHORSHIP_AUDIT_CACHE_LOADED = False
        o._load_authorship_audit_cache()
        self.assertEqual(o._AUTHORSHIP_AUDIT_CACHE, {})

    def test_percent_label_never_rounds_up_across_threshold(self):
        self.assertEqual(self.organizer.paint_content_percent(0.6999), 69)
        self.assertEqual(self.organizer.paint_content_percent(0.70), 70)
        self.assertEqual(self.organizer.paint_content_percent(1.0), 100)


class SimilarityReportSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        cls.en = EN_SOURCE.read_text(encoding="utf-8")

    def test_creator_title_reason_is_removed(self):
        self.assertNotIn('("creator-title"', self.text)
        self.assertNotIn('"creator-title":"', self.text)
        self.assertNotIn("similarCreatorTitleOnly", self.text)

    def test_page_offers_content_reason(self):
        start = self.text.index("const SIMILAR_KIND_LABELS = Object.freeze(")
        block = self.text[start:self.text.index("function normalizeSimilarKind", start)]
        self.assertIn('image:"画像一致"', block)
        self.assertIn('content:"中身が近い"', block)
        self.assertIn('id="similarContentOnly"', self.text)
        self.assertIn('toggleSimilarKindFilter("content")', self.text)
        # 古い保存値（creator-title）は SIMILAR_KIND_LABELS に無いので "all" に戻ります。
        self.assertIn('return Object.prototype.hasOwnProperty.call(SIMILAR_KIND_LABELS, kind) ? kind : "all";', self.text)

    def test_card_and_compare_show_content_percent(self):
        self.assertIn('data-similar-score="', self.text)
        self.assertIn('f"中身 {similar_score}% · {similar_count}件"', self.text)
        self.assertIn("`中身 ${{score}}%`", self.text)
        self.assertIn("memberBadgeLabel", self.text)

    def test_similar_sort_options_and_rules(self):
        start = self.text.index('<optgroup label="件数・分析">')
        group = self.text[start:self.text.index("</optgroup>", start)]
        self.assertIn('<option value="similar-desc">類似候補:高い順</option>', group)
        self.assertIn('<option value="similar-asc">類似候補:低い順</option>', group)
        self.assertIn('mode === "similar-asc" || mode === "similar-desc" ||', self.text)
        start = self.text.index("function similarSortValue(card)")
        block = self.text[start:self.text.index("}}", start)]
        # 類似候補でない物は -1（末尾）、サムネイル完全一致は 100。
        self.assertIn("< 2) return -1;", block)
        self.assertIn('=== "image") return 100;', block)
        start = self.text.index('}} else if (mode.startsWith("similar-")) {{')
        block = self.text[start:self.text.index('}} else if (mode.startsWith("upload-")) {{', start)]
        self.assertIn("if (av < 0 && bv >= 0) return 1;", block)
        self.assertIn("if (bv < 0 && av >= 0) return -1;", block)
        self.assertIn("a.dataset.similarGroup", block)
        self.assertIn("defaultOrder.get(a) - defaultOrder.get(b)", block)
        # ライブ検索・動作診断・ヘルプも同じ並び順を扱います。
        self.assertIn('"similar-asc","similar-desc","timestamp-asc"', self.text)
        self.assertIn('["類似候補順", ["similar-desc","similar-asc"]', self.text)
        self.assertIn("<tr><td>類似候補順</td>", self.text)
        for marker in ('"類似候補:高い順": "Similar: highest first"', '"類似候補:低い順": "Similar: lowest first"', '"類似候補順": "Similar order"'):
            self.assertIn(marker, self.en)

    def test_english_strings_cover_new_reason(self):
        for marker in (
            '"中身が近いのみ": "Similar content only"',
            '[/^中身 (\\d+)% · (\\d+)件$/, "Content $1% · $2 items"]',
            '["ペイントの中身が近い", "Similar paint content"]',
            '"ペイントの中身が近い類似候補だけを表示"',
        ):
            self.assertIn(marker, self.en)
        self.assertNotIn("同一作者・同名", self.en)


if __name__ == "__main__":
    unittest.main()
