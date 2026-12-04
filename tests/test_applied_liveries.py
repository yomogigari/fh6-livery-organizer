"""車に使用中のペイントの見分け（CacheThumbnails/.manifest）の試験。値はすべて架空です。"""
from __future__ import annotations

import struct
import tempfile
import types
import unittest
from pathlib import Path

from tests.test_creator_links import ORGANIZER_SOURCE, load_module

IN_USE, REMOVED, NEVER = (bytes(range(start, start + 16)) for start in (1, 101, 201))


def manifest(images: list[str], cars: list[str], version: int = 2) -> bytes:
    def name(text: str) -> bytes:
        return struct.pack("<I", len(text)) + text.encode()

    return (struct.pack("<II", version, len(images)) + b"".join(name(text) + bytes(16) for text in images)
            + struct.pack("<IQI", 1, 7, len(cars)) + b"".join(map(name, cars)) + b"rest")


class AppliedLiveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_module("fh6_organizer_applied_liveries", ORGANIZER_SOURCE)

    def car(self, reference: bytes) -> str:
        return f"3960_0123456789abcdefu{self.o.livery_token(reference)}_bigThumb.webp"

    def states(self, data: bytes | None) -> list[str]:
        with tempfile.TemporaryDirectory() as folder:
            path, own = Path(folder) / ".manifest", Path(folder) / "header"
            if data is not None:
                path.write_bytes(data)
            own.write_bytes(b"header" + IN_USE)
            records = [types.SimpleNamespace(livery_reference_id=value, header_path=header, livery_id=str(index), applied_state="")
                       for index, (value, header) in enumerate((
                           (IN_USE.hex(), ""), (REMOVED.hex(), ""), (NEVER.hex(), ""), ("", str(own))))]
            self.o.mark_applied_liveries(records, manifests=[path])
        return [record.applied_state for record in records]

    def test_token_is_26_letters_of_the_reference(self):
        self.assertEqual(self.o.livery_token(bytes(16)), "0" * 26)
        self.assertEqual(self.o.livery_token(bytes([255] * 16)), "z" * 25 + "w")

    def test_only_the_current_cars_count(self):
        stock = "3960_0123456789abcdefbm0_bigThumb.webp"
        data = manifest([self.car(IN_USE), self.car(REMOVED)], [stock, self.car(IN_USE)])
        self.assertEqual(self.states(data), ["applied", "not_found", "not_found", "applied"])

    def test_unknown_without_a_usable_list(self):
        unusable = {
            "no file": None, "broken": bytes([2, 0]), "new version": manifest([], [self.car(IN_USE)], version=3),
            "no cars": manifest([self.car(IN_USE)], []), "another account": manifest([], [self.car(bytes(range(50, 66)))]),
        }
        for name, data in unusable.items():
            with self.subTest(name):
                self.assertEqual(self.states(data), ["unknown"] * 4)


if __name__ == "__main__":
    unittest.main()
