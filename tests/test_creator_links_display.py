"""作成者のまとめの表示の試験（英語の絞り込みの札・組の数の単数と複数・窓の説明の改行・カードの旧名の行）。"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_DIR = ROOT / "src" / "organizer"
ORGANIZER_SOURCE = ORGANIZER_DIR / "livery-organizer-for-fh6.py"
if str(ORGANIZER_DIR) not in sys.path:
    sys.path.insert(0, str(ORGANIZER_DIR))

import i18n  # noqa: E402
from locales.ja import STRINGS as JA_STRINGS  # noqa: E402


def selected_filter_label_rules() -> tuple[re.Pattern, re.Pattern]:
    """レポートの selectedFilterLabels の、件数を外す式と接頭を外す式を取り出します。

    ソースでは f 文字列の中にあるので、`\\\\` は出力で `\\` になります。JavaScript の式は、ここで使う範囲では
    Python の re と同じ意味です。
    """
    text = ORGANIZER_SOURCE.read_text(encoding="utf-8")
    start = text.index("function selectedFilterLabels(")
    body = text[start:text.index("function restoreFilterValues(", start)]
    count_rule = re.search(r'\.replace\(/(.+?)/, ""\);', body).group(1)
    prefix_rule = re.search(r'label = label\.replace\(/(.+?)/, ""\);', body).group(1)
    unescape = lambda value: value.replace("\\\\", "\\")  # noqa: E731
    return re.compile(unescape(count_rule)), re.compile(unescape(prefix_rule))


def chip_label(option_text: str) -> str:
    count_rule, prefix_rule = selected_filter_label_rules()
    return prefix_rule.sub("", count_rule.sub("", option_text), count=1)


class FilterChipLabelTests(unittest.TestCase):
    def test_japanese_option_text(self):
        self.assertEqual(chip_label("作成者: Demo Painter R (4件)"), "Demo Painter R")
        self.assertEqual(chip_label("メーカー: Jaguar (6件)"), "Jaguar")

    def test_translated_english_option_text_has_no_second_prefix(self):
        # 英語のレポートでは選択肢の文が訳されているので、札が「Creator: Creator: …」にならないこと
        self.assertEqual(chip_label("Creator: Demo Painter R (4 items)"), "Demo Painter R")
        self.assertEqual(chip_label("Creator: Demo Painter R (1 item)"), "Demo Painter R")
        self.assertEqual(chip_label("Manufacturer: Jaguar (6 items)"), "Jaguar")
        self.assertEqual(chip_label("Year: 1990 (4 items)"), "1990")
        self.assertEqual(chip_label("Paint count: 4 (2 vehicles / 8 items)"), "4")

    def test_name_with_parentheses_is_kept(self):
        self.assertEqual(chip_label("Creator: Team (JP) (3 items)"), "Team (JP)")


class CandidatePairCountTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.DEFAULT_LANGUAGE)

    def row(self, pairs: int) -> str:
        return i18n.tr(
            "creator_links.candidate_row", first="A", second="B", percent=81, example="x",
            pairs=i18n.tr("creator_links.pairs_one" if pairs == 1 else "creator_links.pairs_many", count=pairs),
        )

    def test_english_singular_and_plural(self):
        i18n.set_language("en")
        self.assertIn("81%, 1 pair ", self.row(1))
        self.assertNotIn("1 pairs", self.row(1))
        self.assertIn("81%, 2 pairs ", self.row(2))

    def test_japanese(self):
        i18n.set_language("ja")
        self.assertIn("近さ 81%・1 組", self.row(1))
        self.assertIn("近さ 81%・3 組", self.row(3))

    def test_source_chooses_singular_key(self):
        text = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        self.assertIn('tr("creator_links.pairs_one", count=candidate["pairs"]) if candidate["pairs"] == 1', text)


class DialogNoteLineTests(unittest.TestCase):
    def test_japanese_notes_break_at_fixed_places(self):
        # Tk の折り返しは空白の所だけなので、「★」と説明が別の行に分かれないよう、決まった所で改行する
        note = JA_STRINGS["creator_links.representative_note"]
        self.assertTrue(note.startswith("★が代表名です\n"))
        self.assertNotIn("★ ", note)
        hint = JA_STRINGS["creator_links.link_hint"]
        self.assertIn("\n", hint)
        self.assertTrue(all(len(line) <= 20 for line in hint.splitlines()))


class FormerNameLineTests(unittest.TestCase):
    def test_former_name_is_on_its_own_line(self):
        text = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        rule = re.search(r"\.creator-former-name \{\{(.+?)\}\}", text, re.S).group(1)
        self.assertIn("display:block;", rule)
        self.assertNotIn("margin-left", rule)


if __name__ == "__main__":
    unittest.main()
