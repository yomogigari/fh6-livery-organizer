"""レポートの書き出し（HTML・Excel・preview manifest）を速くした所の試験。

- HTML の欠片の並びの置き換え・書き込みが、1 つにつないだ文字列での置き換え・Path.write_text と同じになること。
- サムネイルを先にまとめて読んでも、HTML の data: URI と Excel の画像（中身・ZIP の見出し）が元の作りと同じになること。
- 読めなかったサムネイルは、元のとおり解析メモに残し、Excel はファイルから入れること。
- Excel の点検は、XML を 1 回だけ読んでも、壊れた XML・AutoFilter の違いを元のとおり見つけること。
- プレビューの起動の URI をまとめて作っても、1 件ずつ作るのと同じになること。
"""
from __future__ import annotations

import base64
import importlib.util
import os
import random
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ORGANIZER_DIR = ROOT / "src" / "organizer"
ORGANIZER_SOURCE = ORGANIZER_DIR / "livery-organizer-for-fh6.py"

ZIP_FIELDS = ("date_time", "compress_type", "external_attr", "create_system", "create_version",
              "extract_version", "flag_bits", "internal_attr", "extra", "CRC", "file_size", "compress_size")


def load_module(name: str, path: Path):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class ReportExportSpeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.o = load_module("lo4fh6_organizer_export_speed", ORGANIZER_SOURCE)
        cls.handoff = load_module("organizer_preview_handoff", ORGANIZER_DIR / "organizer_preview_handoff.py")

    def setUp(self) -> None:
        self.o.set_language("ja")

    def record(self, index: int, image_path: str = "", title: str = ""):
        o = self.o
        livery_id = f"Livery_{index:04d}_2026010100000{index % 10}"
        return o.LiveryRecord(
            livery_id=livery_id, car_id=index, car_id_folder=index,
            car_id_c_livery=index, car_id_verified=True, timestamp_raw=f"2026010100000{index % 10}",
            timestamp_local_guess="2026-01-01 09:00:00 JST", fh6_date_raw="01012026",
            fh6_date_display="01/01/2026", title=title or f"Sample {index}",
            description="Sample Description", creator="Sample Creator", header_strings=[],
            vehicle_display_name="2020 Sample Car", vehicle_make="Sample Make",
            vehicle_model="Sample Model", vehicle_year=2020, vehicle_asset="sample_asset",
            vehicle_source="sample", source_dir=livery_id,
            relative_source_dir=livery_id, snapshot_name="sample",
            preferred_copy=True, header_path="", c_livery_path="", image_path=image_path,
            report_image="", header_size=1, c_livery_size=1, image_size=0,
            header_sha256_16="a" * 16, c_livery_sha256_16="b" * 16,
            image_sha256_16="c" * 16, fingerprint=f"{index:032x}", c_livery_compressed_size=1,
            c_livery_uncompressed_size=1, c_livery_zlib_valid=True, vinyl_count=123,
            duplicate_copies=1, duplicate_sources=[], livery_reference_id=f"ref{index}",
            applied_state="unknown", applied_reference_paths=[], parse_warnings=[], ui_key=f"key{index}",
        )

    @staticmethod
    def stats(count: int) -> dict:
        return {
            "livery_folders": count, "unique_liveries": count, "unique_car_ids": count,
            "historical_duplicate_copies": 0, "fh6_exact_duplicate_groups": 0,
            "fh6_exact_duplicate_cards": 0, "fh6_exact_duplicate_instances": 0,
            "vehicle_db_size": 0, "scan_finished_local": "2026-01-01 09:00:00 JST",
        }

    # ---- HTML の欠片 ----

    def test_replace_first_in_parts_matches_joined_replace(self) -> None:
        rng = random.Random(20261130)
        alphabet = "ab<>/\n"
        for _ in range(4000):
            parts = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 9))) for _ in range(rng.randrange(1, 6))]
            old = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 5)))
            new = rng.choice(["", "X", "<<YY>>", old + old])
            expected = "".join(parts).replace(old, new, 1)
            work = list(parts)
            self.o._replace_first_in_parts(work, old, new)
            self.assertEqual("".join(work), expected, (parts, old, new))

    def test_replace_first_in_parts_across_boundary(self) -> None:
        parts = ["<html lang=\"ja\"> head </bo", "dy> middle", " tail </body>"]
        work = list(parts)
        self.o._replace_first_in_parts(work, "</body>", "<script></script>\n</body>")
        self.assertEqual("".join(work), "".join(parts).replace("</body>", "<script></script>\n</body>", 1))

    def test_write_text_parts_matches_write_text(self) -> None:
        parts = ["<!doctype html>\n<html lang=\"ja\">\n", "日本語の題名 · Car ID 0001\n", "", "\n\n</body>\n</html>\n"]
        with tempfile.TemporaryDirectory() as tmp:
            joined = Path(tmp) / "joined.html"
            pieces = Path(tmp) / "pieces.html"
            joined.write_text("".join(parts), encoding="utf-8")
            self.o._write_text_parts(pieces, parts)
            self.assertEqual(pieces.read_bytes(), joined.read_bytes())
            self.assertIn(os.linesep.encode("ascii"), pieces.read_bytes())

    def test_report_groups_marker_is_unique_and_not_written(self) -> None:
        self.assertNotEqual(self.o._report_groups_marker(), self.o._report_groups_marker())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            out = Path(tmp) / "out"
            root.mkdir()
            records = [self.record(1, title="LO4FH6-REPORT-GROUPS \x00"), self.record(2)]
            html_path = self.o.write_report(root, records, self.stats(2), out, embed_images=True, fh6_records=records)
            text = html_path.read_text(encoding="utf-8")
        self.assertEqual(text.count('<section class="car-group"'), 2)
        # 印は残らず、印に似た題名はそのまま入ります。
        self.assertNotIn("LO4FH6-REPORT-GROUPS-", text)
        self.assertIn("LO4FH6-REPORT-GROUPS \x00", text)

    def test_english_report_inserts_i18n_once_before_last_body(self) -> None:
        self.o.set_language("en")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "root"
                out = Path(tmp) / "out"
                root.mkdir()
                records = [self.record(1), self.record(2)]
                html_path = self.o.write_report(root, records, self.stats(2), out, embed_images=True, fh6_records=records)
                text = html_path.read_text(encoding="utf-8")
        finally:
            self.o.set_language("ja")
        self.assertTrue(text.startswith('<!doctype html>\n<html lang="en">'))
        self.assertEqual(text.count('<html lang="ja">'), 0)
        self.assertEqual(text.count('id="reportI18nEnglishOverrides"'), 1)
        self.assertEqual(text.count("</body>"), 1)
        self.assertLess(text.index('id="reportI18nEnglishOverrides"'), text.index("</body>"))

    # ---- サムネイル ----

    def make_images(self, folder: Path, count: int) -> list[Path]:
        paths = []
        for index in range(count):
            path = folder / f"Livery_{index:04d}" / "thumbnail.webp"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"RIFF" + bytes([index]) * (100 + index) + b"WEBPVP8 ")
            paths.append(path)
        return paths

    def test_embedded_images_match_file_bytes_and_excel_matches_zip_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = tmp_path / "root"
            out = tmp_path / "out"
            root.mkdir()
            images = self.make_images(root, 10)
            records = [self.record(i + 1, str(path)) for i, path in enumerate(images)]
            # 同じ画像を使う記録と、無い画像の記録も入れます。
            records.append(self.record(20, str(images[0])))
            records.append(self.record(21, str(root / "missing.webp")))
            html_path = self.o.write_report(root, records, self.stats(len(records)), out, embed_images=True,
                                            fh6_records=records, export_excel=True)
            text = html_path.read_text(encoding="utf-8")
            for path in images:
                uri = "data:image/webp;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
                self.assertIn(f'src="{uri}" data-full="{uri}"', text)
            self.assertIn('<div class="noimg">No thumbnail</div>', text)

            xlsx = out / "livery-organizer-for-fh6.xlsx"
            reference = tmp_path / "reference.zip"
            with zipfile.ZipFile(xlsx) as zf, zipfile.ZipFile(reference, "w", compression=zipfile.ZIP_DEFLATED,
                                                               compresslevel=6) as ref:
                media = [info for info in zf.infolist() if info.filename.startswith("xl/media/")]
                self.assertEqual(len(media), len(images))
                drawing = zf.read("xl/drawings/drawing1.xml").decode("utf-8")
                self.assertEqual(drawing.count("<xdr:pic>"), len(images) + 1)
                for index, path in enumerate(images, start=1):
                    ref.write(path, f"xl/media/image{index}.webp", compress_type=zipfile.ZIP_STORED)
                    self.assertEqual(zf.read(f"xl/media/image{index}.webp"), path.read_bytes())
            with zipfile.ZipFile(xlsx) as zf, zipfile.ZipFile(reference) as ref:
                for info in ref.infolist():
                    got = zf.getinfo(info.filename)
                    for field in ZIP_FIELDS:
                        self.assertEqual(getattr(got, field), getattr(info, field), (info.filename, field))

    def test_excel_without_prefetched_images_is_the_same(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            images = self.make_images(tmp_path, 3)
            records = [self.record(i + 1, str(path)) for i, path in enumerate(images)]
            first, second = tmp_path / "a", tmp_path / "b"
            first.mkdir()
            second.mkdir()
            self.o.write_excel_report(records, first)
            self.o.write_excel_report(records, second, image_files=self.o._prefetch_report_images(records))
            with zipfile.ZipFile(first / "livery-organizer-for-fh6.xlsx") as za, \
                    zipfile.ZipFile(second / "livery-organizer-for-fh6.xlsx") as zb:
                self.assertEqual(za.namelist(), zb.namelist())
                for name in za.namelist():
                    if name != "docProps/core.xml":
                        self.assertEqual(za.read(name), zb.read(name), name)

    def test_excel_accepts_thumbnail_paths_with_forward_slashes(self) -> None:
        # 記録のパスが「/」区切りの文字列でも、先読みの結果を同じ文字列で引けること
        # （Path に直すと区切りの文字が変わり、引けなくなっていた）。
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            images = self.make_images(tmp_path, 2)
            records = [self.record(i + 1, str(path).replace("\\", "/")) for i, path in enumerate(images)]
            out = tmp_path / "out"
            out.mkdir()
            _path, count = self.o.write_excel_report(records, out)
            self.assertEqual(count, 2)
            with zipfile.ZipFile(out / "livery-organizer-for-fh6.xlsx") as zf:
                self.assertEqual(len([n for n in zf.namelist() if n.startswith("xl/media/")]), 2)

    def test_unreadable_thumbnail_keeps_warning_and_excel_reads_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = tmp_path / "root"
            out = tmp_path / "out"
            root.mkdir()
            images = self.make_images(root, 2)
            records = [self.record(i + 1, str(path)) for i, path in enumerate(images)]
            original_read_bytes = Path.read_bytes
            bad = str(images[1])

            def read_bytes(path_self):
                if str(path_self) == bad:
                    raise PermissionError(13, "denied", bad)
                return original_read_bytes(path_self)

            with mock.patch.object(Path, "read_bytes", read_bytes):
                html_path = self.o.write_report(root, records, self.stats(2), out, embed_images=True,
                                                fh6_records=records, export_excel=True)
            text = html_path.read_text(encoding="utf-8")
            self.assertEqual(records[1].parse_warnings, [f"thumbnail embed failed: {PermissionError(13, 'denied', bad)}"])
            self.assertEqual(text.count('<div class="noimg">No thumbnail</div>'), 1)
            with zipfile.ZipFile(out / "livery-organizer-for-fh6.xlsx") as zf:
                self.assertEqual(zf.read("xl/media/image2.webp"), images[1].read_bytes())

    def test_thumbnail_older_than_zip_dates_fails_like_zip_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            images = self.make_images(tmp_path, 1)
            old = 157766400  # 1975-01-01（ZIP の日時で表せない）
            os.utime(images[0], (old, old))
            records = [self.record(1, str(images[0]))]
            files = self.o._prefetch_report_images(records)
            self.assertIsNone(files[str(images[0])].zip_info)
            self.assertEqual(files[str(images[0])].data, images[0].read_bytes())
            out = tmp_path / "out"
            out.mkdir()
            with self.assertRaises(ValueError):
                self.o.write_excel_report(records, out, image_files=files)

    def test_prefetch_matches_path_methods(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            images = self.make_images(tmp_path, 12)
            records = [self.record(i + 1, str(path)) for i, path in enumerate(images)]
            records.append(self.record(30, str(tmp_path)))  # フォルダーはファイルでない
            records.append(self.record(31, str(tmp_path / "missing.webp")))
            records.append(self.record(32, ""))
            files = self.o._prefetch_report_images(records)
            self.assertNotIn("", files)
            for record in records:
                if not record.image_path:
                    continue
                path = Path(record.image_path)
                info = files[record.image_path]
                self.assertEqual(info.is_file, path.is_file())
                if info.is_file:
                    self.assertEqual(info.data, path.read_bytes())
                    self.assertEqual(info.resolved_key, str(path.resolve()))
                else:
                    self.assertIsNone(info.data)

    # ---- Excel の点検 ----

    def test_validate_xlsx_package_still_rejects_broken_parts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            path, _count = self.o.write_excel_report([self.record(1)], tmp_path)
            self.o._validate_xlsx_package(path, expected_rows=2, expected_cols=26)
            with self.assertRaisesRegex(ValueError, "AutoFilter"):
                self.o._validate_xlsx_package(path, expected_rows=3, expected_cols=26)

            def rewrite(name: str, change) -> Path:
                broken = tmp_path / f"broken-{len(list(tmp_path.glob('broken-*')))}.xlsx"
                with zipfile.ZipFile(path) as src, zipfile.ZipFile(broken, "w", zipfile.ZIP_DEFLATED) as dst:
                    for info in src.infolist():
                        data = src.read(info.filename)
                        dst.writestr(info.filename, change(data) if info.filename == name else data)
                return broken

            bad_xml = rewrite("xl/styles.xml", lambda data: data.replace(b"</styleSheet>", b""))
            with self.assertRaisesRegex(ValueError, "Invalid XLSX XML: xl/styles.xml"):
                self.o._validate_xlsx_package(bad_xml, expected_rows=2, expected_cols=26)
            bad_app = rewrite("docProps/app.xml", lambda data: data.replace(
                b"</Application>", b"</Application><AppVersion>0.6.1</AppVersion>"))
            with self.assertRaisesRegex(ValueError, "AppVersion"):
                self.o._validate_xlsx_package(bad_app, expected_rows=2, expected_cols=26)
            no_pane = rewrite("xl/worksheets/sheet1.xml", lambda data: re.sub(rb"<pane [^>]*/>", b"", data))
            with self.assertRaisesRegex(ValueError, "freeze pane"):
                self.o._validate_xlsx_package(no_pane, expected_rows=2, expected_cols=26)

    # ---- プレビューの URI ----

    def test_build_launch_uris_matches_single_builds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "フォルダー 名前&x=1" / "livery-organizer-preview-manifest.json"
            manifest.parent.mkdir()
            manifest.write_text("{}", encoding="utf-8")
            record_ids = {
                "key1": "preview-0123456789abcdef0123",
                "key 2": "id with space & = ? # %",
                "key3": "  ",
                "key4": "日本語",
            }
            expected = {key: self.handoff.build_launch_uri(manifest, value) for key, value in record_ids.items()}
            self.assertEqual(self.handoff.build_launch_uris(manifest, record_ids), expected)
            self.assertEqual(self.handoff.build_launch_uris(str(manifest), {}), {})


if __name__ == "__main__":
    unittest.main()
