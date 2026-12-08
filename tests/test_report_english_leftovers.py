"""英語のレポートに日本語のまま残る文を無くす試験。

- 英語の訳の表（REPORT_TEXT・REPORT_ATTR）の訳に、日本語の文字（句読点・全角の記号を含む）が無いこと。
- 日本語のまま残っていた文（レポート情報の「解析データ」「サムネイル」、バックアップの知らせ、絞り込みの札、
  移動の知らせ、ヘルプの太字の間の句読点など）に訳があること。
- 英語のレポートの訳の処理が、句読点だけの文・「A / B」・「…を解除」・「見出し: 値」・「A 他N件」を訳すこと。
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "organizer"))

import i18n  # noqa: E402
from locales import en  # noqa: E402

JAPANESE = re.compile(r"[぀-ヿ㐀-鿿　-〿！-～]")
FIXED = (
    "data フォルダへ出力", "thumbnails フォルダ参照", "未出力（通常モード）", "、", "：", "〜", "0/5～5/5", "FH6移動対象:",
    "保存済みC_liveryの構造から暫定スコアを算出します。制作方法を断定するものではありません。",
    "このブラウザではユーザーデータ保存の記録がありません。最初のバックアップを作成しておくことをおすすめします。",
    "ユーザーデータは前回の保存操作時点と一致しています。", "現在のユーザーデータは、前回保存時点と同じ内容です。",
    "お気に入りのみ", "後で確認のみ", "整理状態を変更", "比較するペイントを2件以上選択してください。",
    "このレポートの「残す / 削除候補」の判定状態をすべて消去しますか？\nタグ・メモ・お気に入り・後で確認は消去しません。",
)


class ReportEnglishLeftoverTests(unittest.TestCase):
    def test_english_values_have_no_japanese(self) -> None:
        for table in (en.REPORT_TEXT, en.REPORT_ATTR):
            for key, value in table.items():
                self.assertIsNone(JAPANESE.search(value), key)

    def test_left_over_texts_are_translated(self) -> None:
        for text in FIXED:
            self.assertIn(text, en.REPORT_TEXT, text)

    def test_script_translates_composed_texts(self) -> None:
        script = i18n.build_report_i18n_script("en")
        self.assertIn("const jpMark = /[\\u3000-\\u303f\\uff01-\\uff5e]/;", script)
        self.assertIn("if (!jp.test(oldValue) && !jpMark.test(oldValue)) return;", script)
        self.assertIn('if (s.includes(" / ")) {', script)
        self.assertIn("wrapper = s.match(/^(.+)を解除$/);", script)
        self.assertIn("wrapper = s.match(/^(.+) 他(\\d+)件$/);", script)
        self.assertIn('"clear_prefix":"Clear "', script)
        for rule in ("FH6削除済みとして一時非表示にしました", "件を元に戻し、実スロット番号とFH6位置を再計算しました",
                     "バイナル: (\\d+)〜上限なし", "max なし"):
            self.assertIn(rule, script)
        self.assertEqual(i18n.build_report_i18n_script("ja"), "")


if __name__ == "__main__":
    unittest.main()
