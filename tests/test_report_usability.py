"""レポートの使いやすさの決まり（件数の表示・不透明なパネル・オン／オフの表記など）を確認する。"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "organizer" / "livery-organizer-for-fh6.py"


class ReportUsabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SOURCE.read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        """selector で始まる CSS の規則の中身。"""
        start = self.text.index(selector + " {{")
        return self.text[start:self.text.index("\n}}", start)]

    def test_result_count_is_updated_by_both_filter_paths(self) -> None:
        # 検索の入力中と、絞り込みの確定後の 2 つの経路があり、どちらでも件数を書き換える
        self.assertEqual(self.text.count("  updateResultCount(visible);"), 2)
        self.assertEqual(self.text.count("data-result-count"), 3)

    def test_panels_are_opaque(self) -> None:
        for selector in (".report-info-panel", ".stat-quick-filter-panel", ".creator-color-palette"):
            with self.subTest(selector=selector):
                body = self.rule("\n" + selector)
                self.assertIn("background:var(--surface-elevated);", body)
                self.assertNotIn("backdrop-filter", body)

    def test_empty_state_can_clear_filters(self) -> None:
        self.assertIn('<button id="emptyStateClear" type="button">絞り込みを解除</button>', self.text)

    def test_on_off_wording(self) -> None:
        self.assertNotIn("連続整理: ON", self.text)
        self.assertNotIn("連続整理: OFF", self.text)

    def test_key_guide_is_in_the_toolbar(self) -> None:
        toolbar = self.text.index('id="filterToolbar"')
        self.assertLess(toolbar, self.text.index('<details id="keyboardGuide"'))
        self.assertLess(self.text.index('<details id="keyboardGuide"'), self.text.index('<div id="filterPanel"'))


if __name__ == "__main__":
    unittest.main()
