"""並べ替えの値ごとの表示の形と、検索中の表示の更新がそろっているかの試験。

平らな一覧で並べる値は FLAT_SORT_MODES の1か所にまとめ、applySort() と
syncLiveSearchLayout() の両方がそれを使います（片方だけに足すと、検索中に
平らな一覧の件数の表示が更新されません）。
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "organizer" / "livery-organizer-for-fh6.py"


class FlatSortLiveSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SOURCE.read_text(encoding="utf-8")
        start = cls.text.index('<select id="sortOrder"')
        select = cls.text[start:cls.text.index("</select>", start)]
        cls.options = re.findall(r'<option value="([^"]+)">', select)
        start = cls.text.index("const FLAT_SORT_MODES = Object.freeze([")
        body = cls.text[start:cls.text.index("]);", start)].split("[", 1)[1]
        cls.flat = json.loads("[" + body.strip().rstrip(",") + "]")

    def block(self, start_marker: str, end_marker: str) -> str:
        start = self.text.index(start_marker)
        return self.text[start:self.text.index(end_marker, start)]

    def test_every_sort_option_has_exactly_one_layout(self):
        apply_sort = self.block("function applySort() {{", "\nfunction ")
        grouped = json.loads(re.search(r'if \((\["manufacturer"[^\]]*\])\.includes\(mode\)\)', apply_sort).group(1))
        special = {"fh6-my-designs", "creator", "paint-asc", "paint-desc"}
        for value in ("fh6-my-designs", "creator"):
            self.assertIn(f'if (mode === "{value}") {{{{', apply_sort)
        self.assertIn('if (mode === "paint-asc" || mode === "paint-desc") {{', apply_sort)
        self.assertIn("if (FLAT_SORT_MODES.includes(mode)) {{", apply_sort)
        layouts = [set(self.flat), set(grouped), special]
        for value in self.options:
            with self.subTest(value=value):
                self.assertEqual(sum(value in layout for layout in layouts), 1)
        # 平らな一覧の値は、どれも選択肢にあります（打ち間違いの検出）。
        self.assertLessEqual(set(self.flat), set(self.options))
        self.assertEqual(len(self.flat), len(set(self.flat)))

    def test_flat_sorts_include_audit_upload_and_similar(self):
        for value in ("audit-asc", "audit-desc", "upload-asc", "upload-desc", "similar-asc", "similar-desc"):
            self.assertIn(value, self.flat)

    def test_live_search_uses_the_same_flat_sort_list(self):
        sync = self.block("function syncLiveSearchLayout() {{", "\nfunction ")
        self.assertIn("if (FLAT_SORT_MODES.includes(mode)) {{\n    updateFlatLiveSearchVisibility(mode);", sync)
        self.assertIn('if (mode === "creator") {{', sync)
        self.assertIn('if (mode === "fh6-my-designs") {{', sync)
        # 並べ替えの値を別に書き並べた配列が残っていないこと。
        self.assertNotRegex(sync, r'\["title"')
        self.assertNotRegex(self.block("function applySort() {{", "\nfunction "), r'mode === "title" \|\|')


if __name__ == "__main__":
    unittest.main()
