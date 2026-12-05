"""レポートの後に増えた・消えたペイントの知らせの試験。窓は出しません。フォルダーの名前は架空です。"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.test_creator_links import ORGANIZER_SOURCE, load_module


class ReportChangesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_report_changes", ORGANIZER_SOURCE)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.save, self.out = Path(folder.name) / "save", Path(folder.name) / "out"
        self.out.mkdir()

    def paint(self, number: int, snapshot: str = "current") -> Path:
        path = self.save / "user" / snapshot / "ContainersRoot" / f"Livery_{number:04d}_20260101000000"
        path.mkdir(parents=True)
        return path

    def report(self, *paths: Path) -> None:
        (self.out / "livery-organizer-preview-manifest.json").write_text(
            json.dumps({"records": [{"source": {"path": str(path)}} for path in paths]}), encoding="utf-8")

    def test_added_and_removed_paints_are_counted(self):
        first, second = self.paint(1), self.paint(2)
        self.paint(1, "123")  # 古いスナップショットの写しは数えない
        self.paint(9, "123")
        self.report(first, second)
        self.assertEqual(self.o.report_changes(self.save, self.out), (0, 0))
        self.paint(3)
        self.paint(4)
        second.rmdir()
        self.assertEqual(self.o.report_changes(self.save, self.out), (2, 1))

    def test_nothing_to_compare(self):
        self.paint(1)
        self.assertIsNone(self.o.report_changes(self.save, self.out))
        self.report(Path("C:/other/current/ContainersRoot/Livery_0005_20260101000000"))
        self.assertIsNone(self.o.report_changes(self.save, self.out))


if __name__ == "__main__":
    unittest.main()
