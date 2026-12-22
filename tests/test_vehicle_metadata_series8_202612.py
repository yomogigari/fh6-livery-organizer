"""2026-12 の FH6 の更新で増えた 14 車種（同梱の車両メタデータ revision 5）の試験。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ORG = ROOT / 'src' / 'organizer'
METADATA = ORG / 'fh6-vehicle-metadata.json'
MANIFEST = ORG / 'fh6-vehicle-metadata-manifest-current.json'

# 公式の車の一覧に載り、手元の FH6 の車の資産（carclips_<Car ID>.clipd）で ID を確認した 14 車種。
ADDED = {
    '1460': '2011 Ford F-150 SVT Raptor',
    '2656': '2007 Toyota Hilux Arctic Trucks AT38',
    '2985': '1973 Land Rover Range Rover',
    '3188': "1989 Porsche #65 Rothsport Racing 911 'Desert Flyer'",
    '3261': '1968 Renault 4L Export',
    '3898': '2024 Subaru Outback Wilderness',
    '4071': '2024 Lexus GX 550 Overtrail',
    '4120': '1996 Nissan NISMO 400R',
    '4189': '1964 Datsun Baby',
    '4274': '1971 Datsun #46 V-Sport 1600 WTAC',
    '4301': '1986 Mazda TRMNL Racing RX-7',
    '4302': '1993 Mazda TRMNL Racing RX-7',
    '4309': '2025 Toyota 4Runner TRD Pro',
    '4327': '2005 Subaru Forester STI Version',
}


class FH6Series8MetadataTests(unittest.TestCase):
    def test_revision5_contract(self) -> None:
        m = json.loads(METADATA.read_text('utf-8'))
        f = json.loads(MANIFEST.read_text('utf-8'))
        self.assertEqual((m['package_revision'], len(m['records'])), (5, 681))
        self.assertEqual(f['metadata']['file_sha256'], hashlib.sha256(METADATA.read_bytes()).hexdigest())
        self.assertEqual(f['metadata']['file_size'], METADATA.stat().st_size)

    def test_added_cars(self) -> None:
        records = json.loads(METADATA.read_text('utf-8'))['records']
        for car_id, label in ADDED.items():
            with self.subTest(car_id=car_id):
                self.assertEqual(records[car_id]['display_name'], label)

    def test_official_rename_and_kept_corrections(self) -> None:
        records = json.loads(METADATA.read_text('utf-8'))['records']
        # 公式の表記が「GT Prototype」から「GT (Prototype)」へ変わった。
        self.assertEqual(records['4221']['display_name'], '2025 GR GT (Prototype)')
        # 前からの補正・上書きはそのまま。
        self.assertEqual(records['2487']['model'], 'S660 Alpha')
        self.assertEqual(records['3735']['display_name'], '2022 Subaru BRZS')


if __name__ == '__main__':
    unittest.main()
