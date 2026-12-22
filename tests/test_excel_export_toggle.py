"""「Excel（.xlsx）も作る」の入・切の試験（窓は出さない）。

- 既定は切：xlsx を作らず、レポートに Excel のボタン・説明を出さない。HTML は今までどおり作る。
- 入：今までどおり xlsx を作り、レポートに Excel のボタン・説明を出す。
- 切のとき、前に作った xlsx が出力先に残っていても消さない。
- 設定に保存した値を、scan_and_report（命令行）が使う。命令行の --export-excel / --no-export-excel で上書きできる。
- 出力の構成の表示と、言葉の表（日本語・英語）。
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_DIR = ROOT / "src" / "organizer"
ORGANIZER_SOURCE = ORGANIZER_DIR / "livery-organizer-for-fh6.py"
XLSX = "livery-organizer-for-fh6.xlsx"


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class ExcelExportToggleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.o = load_module("lo4fh6_organizer_excel_toggle", ORGANIZER_SOURCE)

    def setUp(self) -> None:
        self.o.set_language("ja")

    def record(self, index: int):
        o = self.o
        livery_id = f"Livery_{index:04d}_2026110100000{index % 10}"
        return o.LiveryRecord(
            livery_id=livery_id, car_id=index, car_id_folder=index, car_id_c_livery=index, car_id_verified=True,
            timestamp_raw=f"2026110100000{index % 10}", timestamp_local_guess="2026-11-01 09:00:00 JST",
            fh6_date_raw="2026-10-31", fh6_date_display="31/10/2026", title=f"Sample {index}",
            description="Sample Description", creator="Sample Creator", header_strings=[],
            vehicle_display_name="2020 Sample Car", vehicle_make="Sample Make", vehicle_model="Sample Model",
            vehicle_year=2020, vehicle_asset="sample_asset", vehicle_source="sample", source_dir=livery_id,
            relative_source_dir=livery_id, snapshot_name="sample", preferred_copy=True, header_path="",
            c_livery_path="", image_path="", report_image="", header_size=1, c_livery_size=1, image_size=0,
            header_sha256_16="a" * 16, c_livery_sha256_16="b" * 16, image_sha256_16="c" * 16,
            fingerprint=f"{index:032x}", c_livery_compressed_size=1, c_livery_uncompressed_size=1,
            c_livery_zlib_valid=True, vinyl_count=123, duplicate_copies=1, duplicate_sources=[],
            livery_reference_id=f"ref{index}", applied_state="unknown", applied_reference_paths=[],
            parse_warnings=[], ui_key=f"key{index}",
        )

    def stats(self) -> dict:
        return {"livery_folders": 1, "unique_liveries": 1, "unique_car_ids": 1, "historical_duplicate_copies": 0,
                "fh6_exact_duplicate_groups": 0, "fh6_exact_duplicate_cards": 0, "fh6_exact_duplicate_instances": 0,
                "vehicle_db_size": 0, "scan_finished_local": "2026-11-01 09:00:00 JST"}

    def write(self, tmp: Path, **options) -> tuple[Path, dict]:
        root = tmp / "root"
        root.mkdir(exist_ok=True)
        records = [self.record(1)]
        stats = self.stats()
        html_path = self.o.write_report(root, records, stats, tmp / "out", embed_images=True, fh6_records=records,
                                        **options)
        return html_path, stats

    def test_default_is_off(self) -> None:
        self.assertIs(self.o.EXPORT_EXCEL_DEFAULT, False)
        with tempfile.TemporaryDirectory() as folder:
            html_path, stats = self.write(Path(folder))
            self.assertTrue(html_path.is_file())
            self.assertFalse((html_path.parent / XLSX).exists())
            self.assertIs(stats["excel_exported"], False)
            text = html_path.read_text(encoding="utf-8")
            self.assertNotIn('id="downloadExcel"', text)
            self.assertNotIn("<tr><td>Excel</td>", text)
            self.assertIn("const REPORT_EXCEL_EXPORTED = false;", text)

    def test_on_creates_xlsx_and_button(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            html_path, stats = self.write(Path(folder), export_excel=True)
            self.assertTrue((html_path.parent / XLSX).is_file())
            self.assertIs(stats["excel_exported"], True)
            text = html_path.read_text(encoding="utf-8")
            self.assertIn('<button id="downloadExcel" type="button">Excel</button>', text)
            self.assertIn("<tr><td>Excel</td>", text)
            self.assertIn("const REPORT_EXCEL_EXPORTED = true;", text)

    def test_off_keeps_old_xlsx(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "out"
            out.mkdir()
            old = out / XLSX
            old.write_bytes(b"old workbook")
            self.write(Path(folder), export_excel=False)
            self.assertEqual(old.read_bytes(), b"old workbook")

    def test_scan_and_report_uses_saved_setting(self) -> None:
        o = self.o
        calls = []

        def fake_write_report(*args, **kwargs):
            calls.append(kwargs.get("export_excel"))
            return Path(args[3]) / "livery-organizer-for-fh6.html"

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "root"
            root.mkdir()
            out = Path(folder) / "out"
            with mock.patch.object(o, "scan_liveries", return_value=([], [], {})), \
                    mock.patch.object(o, "mark_applied_liveries", return_value={}), \
                    mock.patch.object(o, "default_game_roots", return_value=[]), \
                    mock.patch.object(o, "write_report", side_effect=fake_write_report):
                for saved, given, expected in ((None, None, False), (True, None, True), (False, None, False),
                                               (True, False, False), (False, True, True)):
                    settings = {} if saved is None else {o.EXPORT_EXCEL_SETTINGS_KEY: saved}
                    with mock.patch.object(o, "load_settings", return_value=settings):
                        o.scan_and_report(root, out, verbose=False, export_excel=given)
                    self.assertIs(calls[-1], expected, (saved, given))

    def test_command_line_flag(self) -> None:
        parser = self.o.build_parser()
        self.assertIsNone(parser.parse_args([]).export_excel)
        self.assertIs(parser.parse_args(["--export-excel"]).export_excel, True)
        self.assertIs(parser.parse_args(["--no-export-excel"]).export_excel, False)

    def test_output_bundle_follows_toggle(self) -> None:
        o = self.o
        self.assertEqual(o.output_bundle_label(embed_images=True), "HTML（画像込み）")
        self.assertEqual(o.output_bundle_label(embed_images=True, export_excel=True), "HTML（画像込み） + Excel")
        labels = [label for label, _path in o.output_bundle_entries(Path("out"))]
        self.assertNotIn("Excel", labels)
        labels = [label for label, _path in o.output_bundle_entries(Path("out"), export_excel=True)]
        self.assertIn("Excel", labels)

    def test_setting_is_saved_with_the_other_options(self) -> None:
        source = ORGANIZER_SOURCE.read_text(encoding="utf-8")
        self.assertIn("EXPORT_EXCEL_SETTINGS_KEY: bool(self.excel_var.get()),", source)
        self.assertIn("default_excel = bool(saved.get(EXPORT_EXCEL_SETTINGS_KEY, EXPORT_EXCEL_DEFAULT))", source)
        self.assertIn("            self.excel_var,\n            self.content_threshold_var,", source)
        # 切のときは、残っている古い xlsx を完了のメッセージに出さない
        self.assertIn("if export_excel and excel_path.exists():", source)

    def test_texts_in_both_languages(self) -> None:
        from locales import en, ja
        for key in ("option.export_excel", "cli.export_excel_help", "log.portable_excel"):
            self.assertIn(key, ja.STRINGS)
            self.assertIn(key, en.STRINGS)
        self.assertNotIn("Excel", ja.STRINGS["log.analysis_not_exported"])
        self.assertNotIn("Excel", en.STRINGS["log.analysis_not_exported"])


if __name__ == "__main__":
    unittest.main()
