"""保存データ全体の ZIP の控えの試験。値はすべて架空です。"""
from __future__ import annotations

import os
import threading
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests.test_creator_links import ORGANIZER_SOURCE, load_module


class SaveBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_save_backup", ORGANIZER_SOURCE)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.save = base / "GameSave" / "pgs"
        containers = self.save / "u_0" / "770" / "ContainersRoot"
        for name, files in {
            "Livery_4221_20261101000000": {"header": b"h" * 40, "C_livery": b"c" * 3000, "bigThumb.webp": b"w" * 500},
            "SoulBoundLivery_4221_20261113061240": {"header": b"s" * 30, "C_livery": b"d" * 2000},
            "Tuning_x": {"data": b"t" * 100},
        }.items():
            (containers / name).mkdir(parents=True)
            for file_name, data in files.items():
                (containers / name / file_name).write_bytes(data)
        (self.save / "770.json").write_text("{}", encoding="utf-8")
        self.dest = base / "Documents" / "Livery-Organizer-for-FH6" / "save-backups"
        self.before = {path: path.read_bytes() for path in self.save.rglob("*") if path.is_file()}

    def tearDown(self):
        # 保存データは読むだけ（中身もファイルの数も変わらない）
        after = {path: path.read_bytes() for path in self.save.rglob("*") if path.is_file()}
        self.assertEqual(after, self.before)
        self.tmp.cleanup()

    def test_plan_lists_every_file_under_the_folder_name(self):
        plan = self.o.plan_save_backup(self.save)
        names = [name for _, name, _ in plan.files]
        self.assertEqual(len(names), 7)
        self.assertTrue(all(name.startswith("pgs/") for name in names))
        self.assertIn("pgs/u_0/770/ContainersRoot/SoulBoundLivery_4221_20261113061240/C_livery", names)
        self.assertEqual(plan.total_bytes, sum(len(data) for data in self.before.values()))

    @unittest.skipUnless(os.name == "nt", "ジャンクションは Windows だけ")
    def test_plan_skips_current_junction(self):
        import _winapi
        _winapi.CreateJunction(str(self.save / "u_0" / "770"), str(self.save / "u_0" / "current"))
        try:
            names = [name for _, name, _ in self.o.plan_save_backup(self.save).files]
            self.assertEqual(len(names), 7)
            self.assertFalse(any("/current/" in name for name in names))
        finally:
            os.rmdir(self.save / "u_0" / "current")  # ジャンクションの入口だけを外す

    def test_backup_writes_verified_zip_with_date_in_name(self):
        plan = self.o.plan_save_backup(self.save)
        seen = []
        result = self.o.write_save_backup(plan, self.dest, lambda *args: seen.append(args), now=datetime(2026, 12, 6, 21, 30, 5))
        self.assertFalse(result.cancelled)
        self.assertEqual(result.path, self.dest / "FH6-save-20261206-213005.zip")
        self.assertEqual((result.files, result.source_bytes, result.skipped), (7, plan.total_bytes, []))
        self.assertEqual([p.name for p in self.dest.iterdir()], [result.path.name])  # 途中の .partial は残らない
        with zipfile.ZipFile(result.path) as archive:
            self.assertIsNone(archive.testzip())
            for path, name, _ in plan.files:
                self.assertEqual(archive.read(name), self.before[path])
            # 圧縮済みの物はそのまま入れる
            self.assertEqual(archive.getinfo("pgs/u_0/770/ContainersRoot/Livery_4221_20261101000000/C_livery").compress_type,
                             zipfile.ZIP_STORED)
            self.assertEqual(archive.getinfo("pgs/770.json").compress_type, zipfile.ZIP_DEFLATED)
        self.assertEqual({phase for phase, *_ in seen}, {"write", "verify"})
        self.assertEqual(seen[-1][1:], (plan.total_bytes, plan.total_bytes, 7, 7))
        # 同じ時刻にもう 1 回作っても上書きしない
        again = self.o.write_save_backup(plan, self.dest, now=datetime(2026, 12, 6, 21, 30, 5))
        self.assertEqual(again.path.name, "FH6-save-20261206-213005-2.zip")

    def test_cancel_removes_partial_zip(self):
        plan = self.o.plan_save_backup(self.save)
        cancel = threading.Event()

        def progress(phase, done, total, files_done, files_total):
            if files_done == 2:
                cancel.set()

        result = self.o.write_save_backup(plan, self.dest, progress, cancel)
        self.assertTrue(result.cancelled)
        self.assertIsNone(result.path)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_refuses_destination_inside_save_data(self):
        plan = self.o.plan_save_backup(self.save)
        with self.assertRaises(ValueError):
            self.o.write_save_backup(plan, self.save / "backups")
        self.assertFalse((self.save / "backups").exists())

    def test_default_place_is_next_to_kept_liveries(self):
        home = self.save.parent / "別のホーム"
        with mock.patch.object(Path, "home", return_value=home), \
                mock.patch.object(self.o, "configured_save_backup_root", return_value=""):
            self.assertEqual(self.o.save_backup_root(),
                             home / "Documents" / "Livery-Organizer-for-FH6" / "save-backups")

    def test_default_place_follows_moved_documents(self):
        from lo4fh6_desktop_suite import user_folders
        base = self.save.parent
        home, moved = base / "別のホーム", base / "移した先"
        app = "Livery-Organizer-for-FH6"
        folders = {"Profile": home, "Documents": moved}
        with mock.patch.object(Path, "home", return_value=home), \
                mock.patch.object(self.o, "configured_save_backup_root", return_value=""), \
                mock.patch.object(user_folders, "_registered_folder", side_effect=folders.get):
            self.assertEqual(self.o.default_app_folder(), moved / app)
            self.assertEqual(self.o.save_backup_root(), moved / app / "save-backups")
            # 保存した出力先が前の「ドキュメント」の中で、もう無いときは、移した先に読み替える
            former = home / "Documents" / app
            self.assertEqual(self.o.normalize_legacy_output_root(str(former)), str(moved / app))
            former.mkdir(parents=True)
            self.assertEqual(self.o.normalize_legacy_output_root(str(former)), str(former))

    def test_place_can_be_chosen(self):
        chosen = self.save.parent.parent / "別のドライブ"
        with mock.patch.dict(os.environ, {"APPDATA": str(self.save.parent.parent / "appdata")}):
            self.o.SUITE_SETTINGS.update_settings({"apps": {"organizer": {"other": 1}}})
            self.o.set_save_backup_root(str(chosen))
            self.assertEqual(self.o.save_backup_root(), chosen)
            self.o.set_save_backup_root("")
            self.assertEqual(self.o.configured_save_backup_root(), "")
            self.assertEqual(self.o.SUITE_SETTINGS.load_settings()["apps"]["organizer"]["other"], 1)

    def test_place_inside_save_data_or_the_game_is_refused(self):
        base = self.save.parent.parent
        game = base / "Forza Horizon 6" / "Content"
        error = self.o.save_backup_location_error
        self.assertTrue(error(self.save, game, self.save.parent / "x"))
        self.assertTrue(error(self.save, game, game.parent / "x"))
        self.assertEqual(error(self.save, game, base / "別のドライブ"), "")
        self.assertEqual(error(self.save, None, game.parent / "x"), "")


if __name__ == "__main__":
    unittest.main()
