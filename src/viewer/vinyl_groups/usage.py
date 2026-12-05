"""バイナルグループを使っていそうなペイント（保存のデータの `Livery_*`）を探す。読むだけ。

照らし方（2026-12-02 に決めた。根拠は下）：

1. ゲームはバイナルグループを貼るとき、中の図形を記録の順のまま 1 つのグループとしてペイントの面に入れ、
   置き場の変換（位置・大きさ・回転・反転）を全体に 1 つ掛ける。逆に、ペイントの一部をバイナルグループとして
   保存したときも、図形の並びと相対の位置は同じ。どちらでも「図形の形の番号の並び」がペイントの面の中に続けて
   現れ、各図形の変換は 1 つの 2 次元の変換（`A`）でそろう。
2. 候補の位置：図形の形の番号を 3 つずつ続けた並び（3-gram）で、ペイントの面の中に同じ並びがある所に票を入れ、
   「ペイントの位置 − バイナルグループの位置」の差（ずれ）ごとに数える。同じ並びがバイナルグループの中に
   `KGRAM_REPEAT_LIMIT` 回より多くある物（同じ丸を並べた所など）は、場所を決められないので使わない。
3. 変換の見当：票の多いずれで並んだ図形の組から、図形 1 つずつ `A = ペイントの図形 × バイナルグループの図形⁻¹` を作り
   （図形 1 つの変換は 2×2 と平行移動なので、1 組で A が決まる）、組の多くがそろう A を選ぶ。
   これで、貼るときの位置・大きさ（縦横別でも）・回転・反転が変わっても比べられる。
4. 一致の数え方：A を掛けたバイナルグループの各図形について、ペイントの同じ面に、同じ形の番号で、位置の差が
   全体の大きさの 1%＋0.5 単位以内、2×2 の差が 3% 以内の図形があれば一致とする（並びの途中に図形を足した・
   消した物も数えられるよう、並びの位置は問わない）。色は比べない（貼った後に色を替えることが多い）が、
   一致した図形のうち色まで同じ割合も出す。
5. 一致の割合＝一致した図形の数 ÷ バイナルグループの図形の数。`MATCH_THRESHOLD`（60%）以上で、一致が
   `MIN_MATCHED`（3）個以上の物を「使っていそう」とする。図形が 3 個より少ないバイナルグループは、どこにでも
   同じ形があるので照らさない。

かかる時間とキャッシュ：ペイントの読み取りは Rust の部品で 1 件 約 20 ms（手持ち 998 件で 約 20 秒）。一覧を開いたときに
裏の糸で作り始め、結果を `%LOCALAPPDATA%/Livery Organizer for FH6/VinylGroups/usage-cache-v1.json` に覚える
（ペイントごとに、C_livery の大きさ・更新日時と、照らしたバイナルグループの C_group の SHA-256 の先頭 16 桁）。
次からは、変わったペイント・新しいバイナルグループの分だけ読む。ペイントの図形そのものは覚えない（結果だけ）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .group_file import GROUP_FILE_NAME, VinylGroupError, decode_group_file
from .header_file import parse_header_file

USAGE_FORMAT = "lo4fh6_vinyl_group_usage_v1"
# 照らし方を変えたら上げる（覚えた結果を使わなくなる）
MATCH_VERSION = 1
MATCH_THRESHOLD = 0.60
MIN_MATCHED = 3
KGRAM = 3
KGRAM_REPEAT_LIMIT = 16
TOP_OFFSETS = 3
MIN_VOTE_SHARE = 0.15
HYPOTHESES = 12
TRANSLATION_TOLERANCE = 0.01
TRANSLATION_FLOOR = 0.5
LINEAR_TOLERANCE = 0.03
COLOR_TOLERANCE = 2
RESULT_LIMIT = 30
PAIR_BLOCK = 400_000
SAVE_EVERY = 200
LIVERY_FOLDER_PREFIX = "Livery_"
LIVERY_FILE_NAME = "C_livery"
_LIVERY_NAME = re.compile(r"Livery_[0-9A-Za-z_-]{1,80}\Z")


def is_livery_folder_name(name: str) -> bool:
    return bool(_LIVERY_NAME.fullmatch(name))


def default_cache_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "Livery Organizer for FH6" / "VinylGroups" / "usage-cache-v1.json"


# ---- 図形の並び ----
def shape_word(shape: dict[str, Any]) -> int:
    """比べに使う形の番号（ロゴは 0x8000＋画像の番号。古い 2 つの番号は標準の番号へ寄せる）。"""
    from fh_livery_preview_core.source_leaf_records import reference_word_alias
    if shape.get("is_raster_logo"):
        return 0x8000 | (int(shape.get("raster_id") or 0) & 0x7FFF)
    return reference_word_alias(int(shape.get("type_word") or 0)) & 0x7FFF


def shape_arrays(shapes: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """図形の一覧を、形の番号・2×2・平行移動・色の配列にする。

    変換は描画の入力の `data`（x, y, 横の倍率（反転は負）, 縦の倍率, 回転（度）, 傾き）から作る。ペイントと
    バイナルグループで同じ関数（`_candidate_components`）が作った値なので、同じ組み立てで比べられる。
    """
    count = len(shapes)
    words = np.fromiter((shape_word(shape) for shape in shapes), dtype=np.int64, count=count)
    data = np.array([shape["data"][:6] for shape in shapes], dtype=np.float64).reshape(count, 6)
    colors = np.array([shape["color"][:4] for shape in shapes], dtype=np.int16).reshape(count, 4)
    x, y, scale_x, scale_y, angle, shear = data.T
    theta = np.radians(angle)
    cos, sin = np.cos(theta), np.sin(theta)
    linear = np.empty((count, 2, 2))
    linear[:, 0, 0] = scale_x * cos
    linear[:, 1, 0] = scale_x * sin
    linear[:, 0, 1] = scale_y * (shear * cos - sin)
    linear[:, 1, 1] = scale_y * (shear * sin + cos)
    return words, linear, np.stack([x, y], axis=1), colors


def pack_kgrams(symbols: np.ndarray) -> np.ndarray:
    """記号 3 つの並びを 1 つの整数にする（記号は 21 ビットに収まる）。"""
    if len(symbols) < KGRAM:
        return np.empty(0, dtype=np.int64)
    return (symbols[:-2] << 42) | (symbols[1:-1] << 21) | symbols[2:]


def color_symbols(words: np.ndarray, colors: np.ndarray) -> np.ndarray:
    """形の番号と色（各 16 段）を 1 つの記号にする。同じ形だけでできた絵（丸を並べた絵など）の並びに使う。"""
    quantized = colors[:, :3].astype(np.int64) >> 4
    return ((words & 0x1FF) << 12) | (quantized[:, 0] << 8) | (quantized[:, 1] << 4) | quantized[:, 2]


# 並びの記号の作り方：形の番号だけ（ふつう）／形と色（形が 1 種類で場所を決められない物）
SYMBOL_MODES = ("word", "color")


def informative_kgrams(kgrams: np.ndarray) -> dict[int, list[int]]:
    counts = Counter(kgrams.tolist())
    keep = {key for key, number in counts.items() if number <= KGRAM_REPEAT_LIMIT}
    found: dict[int, list[int]] = defaultdict(list)
    for position, key in enumerate(kgrams.tolist()):
        if key in keep:
            found[key].append(position)
    return dict(found)


class GroupPattern:
    """バイナルグループ 1 件の、照らしに使う形。"""

    def __init__(self, group_id: str, digest: str, shapes: list[dict[str, Any]]) -> None:
        self.id = group_id
        self.digest = digest
        self.count = len(shapes)
        self.words, self.linear, self.position, self.colors = shape_arrays(shapes)
        determinant = self.linear[:, 0, 0] * self.linear[:, 1, 1] - self.linear[:, 0, 1] * self.linear[:, 1, 0]
        self.usable = np.abs(determinant) > 1e-12
        self.mode = "word"
        self.kgrams = informative_kgrams(pack_kgrams(self.words))
        if not self.kgrams:
            # 形の番号の並びが同じ物ばかりで場所を決められない（丸だけの絵など）。色も入れた並びで探す
            # （貼った後に色を全部替えた物は見つからない）
            self.mode = "color"
            self.kgrams = informative_kgrams(pack_kgrams(color_symbols(self.words, self.colors)))
        self.checkable = self.count >= MIN_MATCHED and bool(self.kgrams)


class PatternSet:
    """照らすバイナルグループの組と、並びの索引（記号の作り方ごと）。"""

    def __init__(self, patterns: list[GroupPattern]) -> None:
        self.patterns = [pattern for pattern in patterns if pattern.checkable]
        self.index: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
        # ずれ 1 つに要る票（並びの数の 15%、少なくとも 1）
        self.minimum_votes = np.array([max(1.0, MIN_VOTE_SHARE * max(1, pattern.count - KGRAM + 1))
                                       for pattern in self.patterns] or [1.0])
        for mode in SYMBOL_MODES:
            rows = [(key, number, pos) for number, pattern in enumerate(self.patterns) if pattern.mode == mode
                    for key, positions in pattern.kgrams.items() for pos in positions]
            if not rows:
                continue
            table = np.array(rows, dtype=np.int64)
            table = table[np.argsort(table[:, 0], kind="stable")]
            keys, starts = np.unique(table[:, 0], return_index=True)
            ends = np.append(starts[1:], len(table))
            self.index[mode] = (keys, starts, ends, table[:, 1:])

    def votes(self, mode: str, kgrams: np.ndarray) -> list[tuple[int, list[tuple[int, int]]]]:
        """面の並びの中の同じ並びに票を入れ、バイナルグループごとの (ずれ, 票) の多い順を返す。"""
        entry = self.index.get(mode)
        if entry is None or len(kgrams) == 0:
            return []
        keys, starts, ends, table = entry
        slot = np.searchsorted(keys, kgrams)
        slot[slot >= len(keys)] = 0
        hit = keys[slot] == kgrams
        positions = np.nonzero(hit)[0]
        if len(positions) == 0:
            return []
        slot = slot[positions]
        lengths = ends[slot] - starts[slot]
        repeated = np.repeat(positions, lengths)
        # 当たった並びごとに、索引の行（starts〜ends）を全部並べる
        first = np.cumsum(lengths) - lengths
        rows = np.repeat(starts[slot], lengths) + (np.arange(int(lengths.sum())) - np.repeat(first, lengths))
        numbers = table[rows, 0]
        offsets = repeated - table[rows, 1]
        codes = numbers * (1 << 32) + (offsets + (1 << 31))
        unique, counts = np.unique(codes, return_counts=True)
        # 票の足りないずれ（図形の並びの 15% 未満）は、ここで落とす（数が多いので Python に渡さない）
        enough = counts >= self.minimum_votes[unique >> 32]
        unique, counts = unique[enough], counts[enough]
        result: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for code, count in zip(unique.tolist(), counts.tolist()):
            result[code >> 32].append(((code & 0xFFFFFFFF) - (1 << 31), count))
        ordered = []
        for number, items in result.items():
            items.sort(key=lambda item: -item[1])
            ordered.append((number, items[:TOP_OFFSETS]))
        return ordered


def load_group_pattern(folder: Path) -> GroupPattern:
    raw = (folder / GROUP_FILE_NAME).read_bytes()
    decoded = decode_group_file(folder)
    return GroupPattern(folder.name, hashlib.sha256(raw).hexdigest()[:16], decoded.shapes)


# ---- 照らし ----
def _apply(a_linear: np.ndarray, a_shift: np.ndarray, linear: np.ndarray, position: np.ndarray):
    return a_linear @ linear, position @ a_linear.T + a_shift


def _tolerance(predicted_position: np.ndarray) -> float:
    span = np.ptp(predicted_position, axis=0).max() if len(predicted_position) > 1 else 0.0
    return float(span) * TRANSLATION_TOLERANCE + TRANSLATION_FLOOR


def _close(pred_linear, pred_position, linear, position, tolerance) -> np.ndarray:
    """位置の差が tolerance 以内で、2×2 の差が LINEAR_TOLERANCE 以内か（配列は並べて比べる形で渡す）。"""
    shift_error = np.linalg.norm(pred_position - position, axis=-1)
    difference = pred_linear - linear
    linear_error = np.linalg.norm(difference.reshape(difference.shape[:-2] + (4,)), axis=-1)
    scale = np.linalg.norm(pred_linear.reshape(pred_linear.shape[:-2] + (4,)), axis=-1)
    return (shift_error <= tolerance) & (linear_error <= scale * LINEAR_TOLERANCE + 1e-3)


class SurfaceShapes:
    """ペイントの面 1 つの図形（形の番号ごとの位置の表・並びの記号つき）。"""

    def __init__(self, name: str, shapes: list[dict[str, Any]]) -> None:
        self.name = name
        self.words, self.linear, self.position, self.colors = shape_arrays(shapes)
        self.kgrams = {"word": pack_kgrams(self.words),
                       "color": pack_kgrams(color_symbols(self.words, self.colors))}
        order = np.argsort(self.words, kind="stable")
        unique, starts = np.unique(self.words[order], return_index=True)
        ends = list(starts[1:]) + [len(order)]
        self.by_word = {int(word): order[start:end] for word, start, end in zip(unique, starts, ends)}


def _best_transform(pattern: GroupPattern, surface: SurfaceShapes, offset: int):
    """ずれ offset で並んだ組から、そろう組の最も多い変換 A を選ぶ。(そろった数, A の 2×2, A の平行移動) か None。"""
    group_index = np.arange(pattern.count)
    livery_index = group_index + offset
    inside = (livery_index >= 0) & (livery_index < len(surface.words))
    group_index, livery_index = group_index[inside], livery_index[inside]
    same = (surface.words[livery_index] == pattern.words[group_index]) & pattern.usable[group_index]
    group_index, livery_index = group_index[same], livery_index[same]
    if len(group_index) == 0:
        return None
    picks = np.unique(np.linspace(0, len(group_index) - 1, min(HYPOTHESES, len(group_index))).round().astype(int))
    best = None
    for pick in picks:
        j, i = group_index[pick], livery_index[pick]
        a_linear = surface.linear[i] @ np.linalg.inv(pattern.linear[j])
        if not np.all(np.isfinite(a_linear)) or abs(np.linalg.det(a_linear)) < 1e-12:
            continue
        a_shift = surface.position[i] - a_linear @ pattern.position[j]
        pred_linear, pred_position = _apply(a_linear, a_shift, pattern.linear[group_index], pattern.position[group_index])
        tolerance = _tolerance(_apply(a_linear, a_shift, pattern.linear, pattern.position)[1])
        agree = int(_close(pred_linear, pred_position, surface.linear[livery_index], surface.position[livery_index],
                           tolerance).sum())
        if best is None or agree > best[0]:
            best = (agree, a_linear, a_shift)
    return best


def _count_matches(pattern: GroupPattern, surface: SurfaceShapes, a_linear, a_shift) -> tuple[int, int]:
    """A を掛けたバイナルグループの図形のうち、同じ面に同じ形・位置・大きさの図形がある数（と、色まで同じ数）。"""
    pred_linear, pred_position = _apply(a_linear, a_shift, pattern.linear, pattern.position)
    tolerance = _tolerance(pred_position)
    matched = 0
    same_color = 0
    for word in np.unique(pattern.words):
        candidates = surface.by_word.get(int(word))
        if candidates is None:
            continue
        everyone = np.nonzero(pattern.words == word)[0]
        # 同じ形がたくさんあるとき（丸を数千個など）に表が大きくなりすぎないよう、分けて比べる
        step = max(1, PAIR_BLOCK // max(1, len(candidates)))
        for start in range(0, len(everyone), step):
            mine = everyone[start:start + step]
            close = _close(pred_linear[mine][:, None], pred_position[mine][:, None],
                           surface.linear[candidates][None], surface.position[candidates][None], tolerance)
            hit = close.any(axis=1)
            matched += int(hit.sum())
            if hit.any():
                color_gap = np.abs(pattern.colors[mine][:, None] - surface.colors[candidates][None]).max(axis=-1)
                same_color += int((close & (color_gap <= COLOR_TOLERANCE)).any(axis=1).sum())
    return matched, same_color


def match_livery(patterns: list[GroupPattern] | PatternSet,
                 surfaces: list[SurfaceShapes]) -> dict[str, list[Any]]:
    """ペイント 1 件と、バイナルグループの組を照らす。{digest: [割合, 色も同じ割合, 一致の数, [面…]]}（使っていそうな物だけ）。"""
    pattern_set = patterns if isinstance(patterns, PatternSet) else PatternSet(patterns)
    found: dict[str, list[Any]] = {}
    for surface in surfaces:
        for mode in SYMBOL_MODES:
            for number, offsets in pattern_set.votes(mode, surface.kgrams[mode]):
                pattern = pattern_set.patterns[number]
                possible = max(1, pattern.count - KGRAM + 1)
                best: tuple[int, int] | None = None
                for offset, vote in offsets:
                    if vote < max(1, MIN_VOTE_SHARE * possible):
                        continue
                    transform = _best_transform(pattern, surface, offset)
                    if transform is None or transform[0] < MIN_MATCHED:
                        continue
                    matched, same_color = _count_matches(pattern, surface, transform[1], transform[2])
                    if best is None or matched > best[0]:
                        best = (matched, same_color)
                if best is None or best[0] < MIN_MATCHED:
                    continue
                ratio = best[0] / pattern.count
                if ratio < MATCH_THRESHOLD:
                    continue
                color_ratio = best[1] / best[0]
                previous = found.get(pattern.digest)
                if previous is None:
                    found[pattern.digest] = [round(ratio, 4), round(color_ratio, 4), best[0], [surface.name]]
                else:
                    if surface.name not in previous[3]:
                        previous[3].append(surface.name)
                    if ratio > previous[0]:
                        previous[:3] = [round(ratio, 4), round(color_ratio, 4), best[0]]
    return found


def read_livery_surfaces(folder: Path) -> tuple[list[SurfaceShapes], int | None]:
    """ペイント 1 件の面ごとの図形（読み取りは 3D の Viewer と同じ部品）と Car ID。"""
    from fh_livery_preview_core.native_canonical_layers import native_surface_json
    design = native_surface_json(folder)[0]
    surfaces = [SurfaceShapes(str(surface["name"]), surface["shapes"])
                for surface in design["surfaces"] if surface["shapes"]]
    car_id = design.get("car_id")
    return surfaces, int(car_id) if car_id is not None else None


# ---- 車の名前 ----
class CarNames:
    """Car ID から、年・メーカー・車の名前を作る（例：1994 Subaru Vivio RX-R。GameDB が無ければ空）。

    名前はゲームの文字列の表から引く。引けない車は、ゲーム内部の名前（MediaName）にする。
    """

    def __init__(self, gamedb_path: Path | None, game_folder: Path | None = None, language: str = "ja") -> None:
        self._path = gamedb_path
        self._game_folder = game_folder
        self._language = language
        self._names: dict[int, str] | None = None

    def get(self, car_id: int | None) -> str:
        if car_id is None:
            return ""
        if self._names is None:
            self._names = {}
            if self._path is not None and Path(self._path).is_file():
                try:
                    with closing(sqlite3.connect(f"file:{Path(self._path).as_posix()}?mode=ro", uri=True)) as connection:
                        rows = connection.execute(
                            "SELECT c.Id, c.Year, m.IconPathBase, c.MediaName FROM Data_Car AS c "
                            "LEFT JOIN List_CarMake AS m ON m.ID = c.MakeID").fetchall()
                    for car, year, make, media in rows:
                        self._names[int(car)] = " ".join(str(part) for part in (year, make, media) if part)
                    self._names.update(self._game_names())
                except sqlite3.Error:
                    self._names = {}
        return self._names.get(int(car_id), "")


    def _game_names(self) -> dict[int, str]:
        """ゲームの文字列の表から引けた車の名前（表や列が無ければ空）。"""
        if self._game_folder is None:
            return {}
        from tools.livery.game_string_table import load_string_table, resolve_string_key
        from tools.livery.vehicle_assets import VehicleAssetError, normalize_fh6_game_folder
        try:
            root = normalize_fh6_game_folder(self._game_folder)
            cars = load_string_table(root, self._language, "Data_Car")
            makes = load_string_table(root, self._language, "List_CarMake")
            with closing(sqlite3.connect(f"file:{Path(self._path).as_posix()}?mode=ro", uri=True)) as connection:
                rows = connection.execute("SELECT Id, Year, MakeName, DisplayName FROM Data_Car").fetchall()
        except (OSError, ValueError, KeyError, sqlite3.Error, VehicleAssetError):
            return {}
        names = {}
        for car, year, make, model in rows:
            make, model = resolve_string_key(makes, make), resolve_string_key(cars, model)
            if model:
                names[int(car)] = " ".join(str(part) for part in (year, make, model) if part)
        return names


# ---- 裏で作る一覧 ----
class UsageIndex:
    """全部のペイントを裏で照らし、結果を覚える。"""

    def __init__(self, cache_path: Path | None = None, gamedb_path: Path | None = None,
                 reader: Callable[[Path], tuple[list[SurfaceShapes], int | None]] = read_livery_surfaces,
                 game_folder: Path | None = None, language: str = "ja") -> None:
        self._cache_path = cache_path
        self._car_names = CarNames(gamedb_path, game_folder, language)
        self._reader = reader
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._inputs_key: tuple | None = None
        self._status: dict[str, Any] = {"state": "idle", "done": 0, "total": 0, "read": 0, "seconds": 0.0}
        self._patterns: dict[str, GroupPattern] = {}
        self._results: dict[str, list[dict[str, Any]]] = {}

    # 始める（同じ入力で作り終えた・作っている最中なら何もしない）
    def ensure(self, save_root: Path | None, group_folders: list[Path]) -> None:
        if save_root is None:
            return
        key_parts = []
        for folder in group_folders:
            try:
                stat = (folder / GROUP_FILE_NAME).stat()
            except OSError:
                continue
            key_parts.append((folder.name, stat.st_size, stat.st_mtime_ns))
        inputs_key = (str(save_root), tuple(key_parts))
        with self._lock:
            if self._inputs_key == inputs_key and self._status["state"] in ("running", "done"):
                return
            if self._thread is not None and self._thread.is_alive():
                # 作っている最中に入力が変わったら、終わった後にもう一度作る
                self._inputs_key = None
                return
            self._inputs_key = inputs_key
            self._status = {"state": "running", "done": 0, "total": 0, "read": 0, "seconds": 0.0}
            self._thread = threading.Thread(target=self._run, args=(Path(save_root), list(group_folders)),
                                            name="lo4fh6-vinyl-group-usage", daemon=True)
            self._thread.start()

    def wait(self, timeout: float | None = None) -> bool:
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        return thread is None or not thread.is_alive()

    def status(self) -> dict[str, Any]:
        with self._lock:
            counts = {group_id: len(items) for group_id, items in self._results.items()}
            unchecked = sorted(group_id for group_id, pattern in self._patterns.items() if not pattern.checkable)
            return {**self._status, "counts": counts if self._status["state"] == "done" else {},
                    "unchecked": unchecked, "threshold": MATCH_THRESHOLD}

    def results_for(self, group_id: str) -> dict[str, Any]:
        with self._lock:
            pattern = self._patterns.get(group_id)
            items = [dict(item) for item in self._results.get(group_id, [])]
            status = dict(self._status)
        for item in items:
            item["car"] = self._car_names.get(item.get("car_id"))
        return {"state": status["state"], "done": status["done"], "total": status["total"],
                "checkable": bool(pattern and pattern.checkable),
                "shape_count": pattern.count if pattern else None,
                "threshold": MATCH_THRESHOLD, "items": items[:RESULT_LIMIT], "total_items": len(items)}

    # ---- 覚えた結果 ----
    def _load_cache(self) -> dict[str, Any]:
        if self._cache_path is None:
            return {}
        try:
            data = json.loads(Path(self._cache_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict) or data.get("format") != USAGE_FORMAT or data.get("match_version") != MATCH_VERSION:
            return {}
        liveries = data.get("liveries")
        return liveries if isinstance(liveries, dict) else {}

    def _save_cache(self, liveries: dict[str, Any]) -> None:
        if self._cache_path is None:
            return
        path = Path(self._cache_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + ".tmp")
            temporary.write_text(json.dumps({"format": USAGE_FORMAT, "match_version": MATCH_VERSION,
                                             "liveries": liveries}, ensure_ascii=False, separators=(",", ":")),
                                 encoding="utf-8")
            os.replace(temporary, path)
        except OSError:
            pass

    def _run(self, save_root: Path, group_folders: list[Path]) -> None:
        started = time.perf_counter()
        try:
            patterns: dict[str, GroupPattern] = {}
            for folder in group_folders:
                try:
                    patterns[folder.name] = load_group_pattern(folder)
                except (OSError, VinylGroupError):
                    continue
            with self._lock:
                self._patterns = patterns
            digests = sorted({pattern.digest for pattern in patterns.values() if pattern.checkable})
            cached = self._load_cache()
            try:
                folders = sorted(entry.path for entry in os.scandir(save_root)
                                 if entry.name.startswith(LIVERY_FOLDER_PREFIX) and entry.is_dir()
                                 and is_livery_folder_name(entry.name))
            except OSError:
                folders = []
            folders = [Path(path) for path in folders if (Path(path) / LIVERY_FILE_NAME).is_file()]
            with self._lock:
                self._status.update(total=len(folders))
            liveries: dict[str, Any] = {}
            pattern_sets: dict[tuple, PatternSet] = {}
            read = 0
            for number, folder in enumerate(folders):
                stat = (folder / LIVERY_FILE_NAME).stat()
                stamp = [stat.st_size, stat.st_mtime_ns]
                entry = cached.get(folder.name)
                if not (isinstance(entry, dict) and entry.get("stamp") == stamp):
                    entry = None
                checked = set(entry.get("checked") or ()) if entry else set()
                missing = [digest for digest in digests if digest not in checked]
                if entry is None or missing:
                    header = parse_header_file(folder)
                    hits = dict(entry.get("hits") or {}) if entry else {}
                    car_id = entry.get("car_id") if entry else None
                    try:
                        surfaces, car_id = self._reader(folder)
                        wanted = pattern_sets.get(tuple(missing))
                        if wanted is None:
                            wanted = pattern_sets[tuple(missing)] = PatternSet(
                                [pattern for pattern in patterns.values() if pattern.digest in missing])
                        hits.update(match_livery(wanted, surfaces))
                        error = ""
                    except Exception as exc:  # noqa: BLE001 - 読めないペイントは飛ばして次へ
                        error = type(exc).__name__
                    read += 1
                    entry = {"stamp": stamp, "title": header.get("title") or "", "creator": header.get("creator") or "",
                             "car_id": car_id, "checked": sorted(checked | set(missing)), "hits": hits, "error": error}
                # 今のバイナルグループの分だけ残す（消したバイナルグループの結果は持たない）
                entry["checked"] = [digest for digest in entry.get("checked") or () if digest in digests]
                entry["hits"] = {digest: value for digest, value in (entry.get("hits") or {}).items() if digest in digests}
                liveries[folder.name] = entry
                with self._lock:
                    self._status.update(done=number + 1, read=read, seconds=round(time.perf_counter() - started, 2))
                if read and read % SAVE_EVERY == 0:
                    self._save_cache({**cached, **liveries})
            self._save_cache(liveries)
            by_digest: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for name, entry in liveries.items():
                for digest, (ratio, color_ratio, matched, surfaces) in entry["hits"].items():
                    by_digest[digest].append({"id": name, "title": entry.get("title") or "",
                                              "creator": entry.get("creator") or "", "car_id": entry.get("car_id"),
                                              "ratio": ratio, "color_ratio": color_ratio, "matched": matched,
                                              "surfaces": surfaces})
            results = {}
            for group_id, pattern in patterns.items():
                items = sorted(by_digest.get(pattern.digest, []), key=lambda item: (-item["ratio"], item["id"]))
                results[group_id] = items
            with self._lock:
                self._results = results
                self._status.update(state="done", seconds=round(time.perf_counter() - started, 2))
        except Exception as exc:  # noqa: BLE001 - 裏の糸の失敗はページに知らせる
            with self._lock:
                self._status.update(state="error", detail=type(exc).__name__)
