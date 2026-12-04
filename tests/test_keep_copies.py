"""ペイントの控えを頼む URI（build_keep_uri）の試験。値はすべて架空です。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "organizer"))

from organizer_preview_handoff import build_keep_uri  # noqa: E402


class KeepUriTests(unittest.TestCase):
    def test_uri_names_the_manifest_and_its_order(self):
        uri = build_keep_uri("C:/report & more/manifest.json", ["a", "b"])
        query = parse_qs(urlsplit(uri).query)
        self.assertTrue(uri.startswith("liveryorganizerpreviewforfh6://keep?"))
        self.assertEqual(Path(query["manifest"][0]), Path("C:/report & more/manifest.json").resolve())
        # Livery Viewer for FH6 の livery_keep と同じ決まり（記録の番号を改行でつないだ SHA-256 の先頭 16 文字）
        self.assertEqual(query["check"], ["7e18f737311b2dc3"])
        self.assertNotEqual(build_keep_uri("m.json", ["b", "a"]), build_keep_uri("m.json", ["a", "b"]))


if __name__ == "__main__":
    unittest.main()
