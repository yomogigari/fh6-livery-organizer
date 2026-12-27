"""レポートの判定・お気に入りなどを押しても、スクロールの位置が動かないこと。

並びを作り直した後に位置を合わせる関数（keepCardsInPlace）を取り出し、まねた画面で動かす（node か deno があるときだけ）。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = (Path(__file__).resolve().parents[1] / "src" / "organizer" / "livery-organizer-for-fh6.py").read_text(encoding="utf-8")
NODE, DENO = shutil.which("node"), shutil.which("deno")


def function_text(name: str) -> str:
    start = SOURCE.index(f"function {name}(")
    return SOURCE[start:SOURCE.index("\n}}\n", start) + 4].replace("{{", "{").replace("}}", "}")


class ReportScrollPositionTests(unittest.TestCase):
    def run_script(self, before: list, scroll_before: int, scroll_now: int, places: dict) -> float:
        """places：作り直した後の、カードの名前 → ページの上からの位置（無いカードは消えた物）。"""
        script = f"""
const places = {json.dumps(places)};
const window = {{innerHeight:1000, scrollY:{scroll_now}, scrollTo(to) {{ this.scrollY = to.top; }}}};
const card = name => ({{isConnected:name in places, getBoundingClientRect:() => ({{height:400, top:places[name] - window.scrollY}})}});
{function_text("keepCardsInPlace")}
keepCardsInPlace({json.dumps(before)}.map(([name, top]) => [card(name), top]), {scroll_before});
console.log(window.scrollY);
"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "run.mjs"
            path.write_text(script, encoding="utf-8")
            command = [NODE, str(path)] if NODE else [DENO, "run", "--no-lock", str(path)]
            return float(subprocess.run(command, capture_output=True, text=True, check=True, timeout=60).stdout)

    @unittest.skipUnless(NODE or DENO, "node・deno が無い")
    def test_position_is_kept(self) -> None:
        seen = [["a", 100], ["b", 100], ["c", 600]]
        # 作り直しの途中でページが縮み、一番上へ戻されていても、元の位置に戻る
        self.assertEqual(self.run_script(seen, 5000, 0, {"a": 5100, "b": 5100, "c": 5600}), 5000)
        # 上のカードの高さが変わって全体がずれたら、見えていたカードに合わせる
        self.assertEqual(self.run_script(seen, 5000, 5000, {"a": 5140, "b": 5140, "c": 5640}), 5040)
        # 押したカードだけが遠くへ移っても、付いて行かない
        self.assertEqual(self.run_script(seen, 5000, 90000, {"a": 90100, "b": 5100, "c": 5600}), 5000)
        # 見えていたカードがまとめて遠くへ移ったとき・全部消えたときは、元の位置のまま
        self.assertEqual(self.run_script(seen, 5000, 90000, {"a": 90100, "b": 90100, "c": 90600}), 5000)
        self.assertEqual(self.run_script(seen, 5000, 0, {}), 5000)

    def test_refresh_keeps_the_position_only_for_the_same_sort(self) -> None:
        refresh = function_text("refreshOrganizerUi")
        self.assertIn("const sameSort = settings.sort && lastSortedMode === sortOrder.value;", refresh)
        self.assertLess(refresh.index("cardsOnScreen()"), refresh.index("refreshFilteredView("))
        self.assertLess(refresh.index("applySort()"), refresh.index("keepCardsInPlace(inPlace, scrollBefore)"))
        self.assertIn("holdFh6ViewportHeight()", refresh)


if __name__ == "__main__":
    unittest.main()
