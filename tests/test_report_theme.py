"""レポートのテーマが、OS の明暗の設定でなく、画面で選んだテーマだけで決まることを確認する。"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src" / "organizer" / "livery-organizer-for-fh6.py"


class ReportThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SOURCE.read_text(encoding="utf-8")

    def test_color_scheme_does_not_follow_the_os(self) -> None:
        # 「light dark」と書くと、OS がダークのときに、ライトテーマでも Canvas などの色が暗くなる
        self.assertNotRegex(self.text, r"color-scheme:\s*light dark")
        self.assertRegex(self.text, r":root \{\{\s*color-scheme: light;")
        self.assertRegex(self.text, r":root:has\(body\.dark-theme\) \{\{\s*color-scheme: dark;")

    def test_os_setting_is_used_only_without_saved_state(self) -> None:
        self.assertEqual(self.text.count("(prefers-color-scheme: dark)"), 1)
        body = re.search(r"function restoreUiState\(\) \{\{(.*?)\n\}\}", self.text, re.S).group(1)
        first, saved = body.split("JSON.parse(raw)", 1)
        self.assertIn('matchMedia("(prefers-color-scheme: dark)")', first)
        self.assertIn("applyTheme(Boolean(state.darkTheme));", saved)


if __name__ == "__main__":
    unittest.main()
