"""類似候補の一致の割合の選択と、「画像が近い」候補の試験。"""
from __future__ import annotations

import re
import unittest

from tests.test_paint_content_similarity import ORGANIZER_SOURCE, PaintContentSimilarityTests, load_module, shape


class ContentThresholdTests(unittest.TestCase):
    """PaintContentSimilarityTests の準備（解析キャッシュを一時の場所へ）と記録の作り方を使い回します。"""

    @classmethod
    def setUpClass(cls):
        cls.organizer = load_module("fh6_organizer_content_threshold", ORGANIZER_SOURCE)

    setUp = PaintContentSimilarityTests.setUp
    tearDown = PaintContentSimilarityTests.tearDown
    record = PaintContentSimilarityTests.record

    def groups_at(self, records, threshold):
        return [
            (car_id, sorted(m.ui_key for m in members))
            for car_id, members, _ in self.organizer.build_paint_content_groups(records, threshold)
        ]

    def test_normalize_threshold_choices(self):
        o = self.organizer
        self.assertEqual([o.normalize_content_threshold_percent(v) for v in (60, "80", 90, 70)], [60, 80, 90, 70])
        for bad in (None, "", 65, 100, "abc", 0):
            self.assertEqual(o.normalize_content_threshold_percent(bad), 70)
        self.assertEqual(o.paint_content_exact_band(0.70), o.PAINT_CONTENT_EXACT_BAND)
        low, high = o.paint_content_exact_band(0.60)
        self.assertAlmostEqual(low, 0.45)
        self.assertAlmostEqual(high, 0.75)

    def test_lower_threshold_adds_pairs_and_default_is_unchanged(self):
        # 共通 40・片方だけ 10 ずつ → 40 / 60 = 0.667
        base = [shape(i) for i in range(40)]
        a = self.record(base + [shape(i, shape_id=8) for i in range(10)])
        b = self.record(base + [shape(i, shape_id=9) for i in range(10)])
        self.assertEqual(self.groups_at([a, b], None), [])
        self.assertEqual(self.groups_at([a, b], 0.70), [])
        self.assertEqual(self.groups_at([a, b], 0.60), [(1234, sorted([a.ui_key, b.ui_key]))])
        # 共通 45・片方だけ 5 ずつ → 0.818 は 80% で残り、90% で外れる
        base = [shape(i) for i in range(45)]
        c = self.record(base + [shape(i, shape_id=8) for i in range(5)])
        d = self.record(base + [shape(i, shape_id=9) for i in range(5)])
        self.assertEqual(len(self.groups_at([c, d], 0.80)), 1)
        self.assertEqual(self.groups_at([c, d], 0.90), [])


class ImageNearSourceTests(unittest.TestCase):
    """レポートの「画像が近い」候補の作り（JavaScript）を、生成元のソースで確認します。"""

    @classmethod
    def setUpClass(cls):
        cls.source = ORGANIZER_SOURCE.read_text(encoding="utf-8")

    def test_default_is_off_and_levels_exist(self):
        select = re.search(r'<select id="imageNearLevel"[^>]*>(.*?)</select>', self.source, flags=re.S)
        self.assertIsNotNone(select)
        options = re.findall(r'<option value="([a-z]+)">', select.group(1))
        self.assertEqual(options, ["off", "strict", "normal", "loose"])
        self.assertIn('let imageNearLevel = "off";', self.source)
        for name in ("off: null", "strict: Object.freeze", "normal: Object.freeze", "loose: Object.freeze"):
            self.assertIn(name, self.source)

    def test_only_cards_without_other_candidates_are_grouped(self):
        body = self.source[self.source.index("async function applyImageNearLevel"):]
        self.assertIn('if (Number(card.dataset.similarCount || 0) >= 2) return;', body)
        self.assertIn('card.dataset.similarKind = "phash";', body)
        # 「使わない」に戻すと、足した物だけを消す
        clear = self.source[self.source.index("function clearImageNearGroups"):]
        self.assertIn('if (card.dataset.similarKind !== "phash") return;', clear)

    def test_filter_and_labels(self):
        self.assertIn('id="similarPhashOnly"', self.source)
        self.assertIn('phash:"画像が近い"', self.source)
        self.assertIn('toggleSimilarKindFilter("phash")', self.source)
        self.assertIn("imageNear: imageNearLevel,", self.source)


if __name__ == "__main__":
    unittest.main()
