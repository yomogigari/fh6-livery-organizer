"""日付・日時の表示の形の試験。

- 日本語は YYYY/MM/DD（日時は YYYY/MM/DD HH:MM、元にある秒・JST は残す）、英語は DD/MM/YYYY。
- 言語を切り替えると、言語を渡さない呼び出しの形も替わること。
- レポートのカードのアップロード日・取得日時・最終スキャンが言語の形になり、FH6マイデザイン順の日付
  （FH6 の画面と同じ DD/MM/YYYY）と、Viewer へ渡す値（fh6_date_display）は変わらないこと。
- レポートの JavaScript の関数が、Python の関数と同じ結果を返すこと（node か deno があるときだけ）。
"""
from __future__ import annotations

import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_DIR = ROOT / "src" / "organizer"
ORGANIZER_SOURCE = ORGANIZER_DIR / "livery-organizer-for-fh6.py"
NODE, DENO = shutil.which("node"), shutil.which("deno")

SAMPLES = [
    "2026-11-01", "01/11/2026", "2026/11/01", "2026-11-01 12:34:56 JST", "2026-12-08T23:38:05",
    "2026-12-08 23:38 JST", "2026-12-08T23:38:05.123", "", "—", "Unknown", "2026-02-30", "31/02/2026",
    "2026-11-01 25:00", "20261101123456", " 2026-11-01 ",
]


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class DateFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.o = load_module("lo4fh6_organizer_date_format", ORGANIZER_SOURCE)
        cls.i18n = sys.modules[cls.o.format_display_date_text.__module__]

    def tearDown(self) -> None:
        self.o.set_language("ja")

    # ---- 形の関数 ----

    def test_date_text_by_language(self) -> None:
        f = self.i18n.format_display_date_text
        self.assertEqual(f("2026-11-01", "ja"), "2026/11/01")
        self.assertEqual(f("01/11/2026", "ja"), "2026/11/01")
        self.assertEqual(f("2026-11-01", "en"), "01/11/2026")
        self.assertEqual(f("01/11/2026", "en"), "01/11/2026")
        self.assertEqual(f("2026-11-01 12:34:56 JST", "ja"), "2026/11/01 12:34:56 JST")
        self.assertEqual(f("2026-11-01 12:34:56 JST", "en"), "01/11/2026 12:34:56 JST")
        self.assertEqual(f("2026-12-08T23:38:05", "ja"), "2026/12/08 23:38:05")
        self.assertEqual(f("2026-12-08 23:38 JST", "en"), "08/12/2026 23:38 JST")
        self.assertEqual(f("2026-12-08 23:38 JST", "qps"), "08/12/2026 23:38 JST")

    def test_unreadable_text_is_kept(self) -> None:
        f = self.i18n.format_display_date_text
        for text in ("", "—", "Unknown", "2026-02-30", "31/02/2026", "2026-11-01 25:00", "20261101123456"):
            self.assertEqual(f(text, "ja"), text)
            self.assertEqual(f(text, "en"), text)

    def test_date_and_datetime_objects(self) -> None:
        from datetime import date, datetime
        i = self.i18n
        self.assertEqual(i.format_display_date(date(2026, 1, 2), "ja"), "2026/01/02")
        self.assertEqual(i.format_display_date(date(2026, 1, 2), "en"), "02/01/2026")
        moment = datetime(2026, 12, 8, 23, 38, 5)
        self.assertEqual(i.format_display_datetime(moment, "ja"), "2026/12/08 23:38")
        self.assertEqual(i.format_display_datetime(moment, "en", seconds=True, zone="JST"), "08/12/2026 23:38:05 JST")

    def test_language_switch_changes_default_form(self) -> None:
        f = self.i18n.format_display_date_text
        self.o.set_language("en")
        self.assertEqual(f("2026-11-01 09:00:00 JST"), "01/11/2026 09:00:00 JST")
        self.o.set_language("ja")
        self.assertEqual(f("2026-11-01 09:00:00 JST"), "2026/11/01 09:00:00 JST")

    # ---- レポート ----

    def record(self, index: int):
        o = self.o
        livery_id = f"Livery_{index:04d}_2026110100000{index % 10}"
        return o.LiveryRecord(
            livery_id=livery_id, car_id=index, car_id_folder=index,
            car_id_c_livery=index, car_id_verified=True, timestamp_raw=f"2026110100000{index % 10}",
            timestamp_local_guess="2026-11-01 09:00:00 JST", fh6_date_raw="2026-10-31",
            fh6_date_display="31/10/2026", title=f"Sample {index}",
            description="Sample Description", creator="Sample Creator", header_strings=[],
            vehicle_display_name="2020 Sample Car", vehicle_make="Sample Make",
            vehicle_model="Sample Model", vehicle_year=2020, vehicle_asset="sample_asset",
            vehicle_source="sample", source_dir=livery_id,
            relative_source_dir=livery_id, snapshot_name="sample",
            preferred_copy=True, header_path="", c_livery_path="", image_path="",
            report_image="", header_size=1, c_livery_size=1, image_size=0,
            header_sha256_16="a" * 16, c_livery_sha256_16="b" * 16,
            image_sha256_16="c" * 16, fingerprint=f"{index:032x}", c_livery_compressed_size=1,
            c_livery_uncompressed_size=1, c_livery_zlib_valid=True, vinyl_count=123,
            duplicate_copies=1, duplicate_sources=[], livery_reference_id=f"ref{index}",
            applied_state="unknown", applied_reference_paths=[], parse_warnings=[], ui_key=f"key{index}",
        )

    def report_html(self, language: str) -> str:
        self.o.set_language(language)
        stats = {
            "livery_folders": 1, "unique_liveries": 1, "unique_car_ids": 1,
            "historical_duplicate_copies": 0, "fh6_exact_duplicate_groups": 0,
            "fh6_exact_duplicate_cards": 0, "fh6_exact_duplicate_instances": 0,
            "vehicle_db_size": 0, "scan_finished_local": "2026-11-01 09:00:00 JST",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            records = [self.record(1)]
            path = self.o.write_report(root, records, stats, Path(tmp) / "out", embed_images=True, fh6_records=records)
            return path.read_text(encoding="utf-8")

    def test_report_cards_use_language_form(self) -> None:
        for language, upload, acquired in (("ja", "2026/10/31", "2026/11/01 09:00:00 JST"),
                                           ("en", "31/10/2026", "01/11/2026 09:00:00 JST")):
            text = self.report_html(language)
            normal = re.search(r'fh6-upload-date-value" title="[^"]*">([^<]*)</dd>', text)
            self.assertIsNotNone(normal)
            self.assertEqual(html.unescape(normal.group(1)), upload, language)
            taken = re.search(r'compact-optional-acquired compact-detail-value" title="([^"]*)">([^<]*)</dd>', text)
            self.assertEqual(html.unescape(taken.group(2)), acquired, language)
            self.assertEqual(html.unescape(taken.group(1)), acquired, language)
            scan = re.search(r"<dt>最終スキャン</dt><dd>([^<]*)</dd>", text)
            order = r"\d{4}/\d{2}/\d{2}" if language == "ja" else r"\d{2}/\d{2}/\d{4}"
            self.assertRegex(scan.group(1), "^" + order + r" \d{2}:\d{2}:\d{2}$")
            self.assertIn(f"const REPORT_DATE_ORDER = {json.dumps('ymd' if language == 'ja' else 'dmy')};", text)

    def test_fh6_my_design_date_and_handoff_value_unchanged(self) -> None:
        for language in ("ja", "en"):
            text = self.report_html(language)
            # FH6マイデザイン順の日付は、FH6 の画面と同じ DD/MM/YYYY のまま
            fh6 = re.search(r'<div class="fh6-display-date[^"]*" title="[^"]*">([^<]*)</div>', text)
            self.assertEqual(fh6.group(1), "31/10/2026", language)
            # カードのデータ（Viewer へ渡す値・FH6 の順の照合に使う値）も今のまま
            self.assertIn('data-fh6-date-display="31/10/2026"', text)
            self.assertIn('data-fh6-date="2026-10-31"', text)
            self.assertIn('"fh6_date_display": "31/10/2026"', text.replace('":"', '": "'))

    def test_fh6_my_design_option_and_layout_text_unchanged(self) -> None:
        source = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        self.assertIn('<option value="fh6-my-designs">FH6マイデザイン順</option>', source)
        self.assertIn(
            '<div class="fh6-display-date{\' hidden\' if not r.fh6_date_display else \'\'}" title="FH6画面の日付">'
            '{html.escape(r.fh6_date_display or "")}</div>', source)
        # FH6削除済み（仮）の「FH6表示日付」も FH6 の画面と同じ形のまま
        self.assertIn('if (fh6Date) dateParts.push(`FH6表示日付 ${{fh6Date}}`);', source)
        self.assertIn('const fh6Date = String(instance.fh6_date_display || "").trim();', source)

    def test_report_script_has_no_locale_dependent_date(self) -> None:
        source = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("date.toLocaleString(", source)
        self.assertNotIn("toLocaleDateString", source)

    @unittest.skipUnless(NODE or DENO, "node・deno が無い")
    def test_report_script_matches_python(self) -> None:
        i = self.i18n
        expected = {lang: [i.format_display_date_text(text, lang) for text in SAMPLES] for lang in ("ja", "en")}
        found = {}
        for lang in ("ja", "en"):
            with tempfile.TemporaryDirectory() as folder:
                script = Path(folder) / "run.mjs"
                script.write_text(
                    i.report_date_format_script(lang)
                    + f"const samples = {json.dumps(SAMPLES)};\n"
                    + "const moment = new Date(2026, 11, 8, 23, 38, 5);\n"
                    + "console.log(JSON.stringify({texts: samples.map(formatReportDateText),"
                    + " date: formatReportDate(moment), time: formatReportDateTime(moment, {seconds: true, zone: 'JST'}),"
                    + " short: formatReportDateTime(moment)}));\n",
                    encoding="utf-8")
                command = [NODE, str(script)] if NODE else [DENO, "run", "--no-lock", str(script)]
                run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            found[lang] = json.loads(run.stdout)
        self.assertEqual(found["ja"]["texts"], expected["ja"])
        self.assertEqual(found["en"]["texts"], expected["en"])
        self.assertEqual(found["ja"]["date"], "2026/12/08")
        self.assertEqual(found["en"]["time"], "08/12/2026 23:38:05 JST")
        self.assertEqual(found["ja"]["short"], "2026/12/08 23:38")


if __name__ == "__main__":
    unittest.main()
