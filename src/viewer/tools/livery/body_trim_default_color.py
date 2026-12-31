"""車体の非塗装部品（trim等）を、原本MatIの材質の色で描くための色を求める。

これまでViewerは、ペイントで塗られない車体部品（樹脂・ゴム・内装等）を、部品名から選んだ
中立の灰色（例：0x56616a）で描いていた。ホイールの緑と同じく原本の色が反映されていない
仮の色で、NIS_SilviaKs_94のボンネット左右の部品（hoodCustom_a、plastic_smooth）が灰色に
見えていた（原本は BaseColor_TintColorParam が線形0.0015のほぼ黒）。

色の求め方（ホイールの既定色 wheel_default_paint と同じ原本の連鎖）：
- 車体GLBの各Meshに保存された原本の出典（lo4fh6_source_entry、lo4fh6_original_matI_id、
  lo4fh6_original_material_sha256）から、車両ZIPのModelBin内MatIを読み、SHAを照合する。
- MatI→親MaterialBin→ShaderBin既定値の順に重ねた値を使う。
- 塗装系の材質（PaintColorColorParamを持つもの）は material_defined_paint_color の色。
- それ以外は BaseColor_TintColorParam（線形）×ベースカラーのTexture（BaseColorAlpha_Texture）の
  平均色（sRGBを線形にして平均）。Textureの模様（細かな凹凸・汚れ）は平均で近似する。
- 求められない材質は記録しない（Viewerは従来の中立色のまま。推測で色を作らない）。

外部製品（参照のみ）：参照製品（MaterialBin/MTPR、SwatchBinの形式）。
"""
from __future__ import annotations
from .png_settings import PNG_COMPRESS_LEVEL
from .fh6_swatch import decode_revision

import hashlib
import json
import os
import re
import struct
import threading
import zipfile
from collections import OrderedDict
from pathlib import Path

from . import part_material_fields as pmf
from . import wheel_morph_internal as wm
from .material_runtime import (
    _zip_file,
    current_scoped_memos,
    scoped_memo,
    shared_archive_reads,
    _material_source,
    _scoped_is_file,
    _safe_game_asset_relative,
    _strict_scoped_zip_member,
    _strict_scoped_zip_member_path_only,
    inspect_embedded_material_instance_runtime,
    remembered_shader_zip_value,
    material_defined_paint_color,
)
from .wheel_default_paint import _layer_overrides, _mtpr_blobs, _shader_parameter_names

SCHEMA = "lo4fh6.body-trim-original-color.v1"
ORIGIN = "original-body-mati-default"
# 中立色で描かれる車体GLBの役割。paint・glass・hiddenは対象外。
TRIM_ROLES = frozenset({"trim", "dark"})
BASE_COLOR_TEXTURE_PARAMETERS = ("BaseColorAlpha_Texture", "BaseColor_Texture")
TINT_PARAMETER = "BaseColor_TintColorParam"
# 隙間・裏側を黒で塞ぐ原本の特殊材質（例：ボンネット裏・エンジンルームの backfacinggeo＝
# specialcase/blackhole.materialbin、car_blackhole）。パラメーターもTextureも持たない。
# 外部製品（参照のみ）：参照製品 car_model_renderer.cpp は blackhole/blackframe を
# kBlackExteriorColor（線形0.008前後）、参照製品 native-material.mjs は 'dark' として扱う。
BLACK_SPECIAL_FAMILIES = frozenset({"car_blackhole"})
# ナンバープレート（地・文字）のShader系統と、地の色のパラメーター（MatI→MaterialBin→DFPR）。
LICENSE_PLATE_FAMILIES = frozenset({"retro_licenseplate_base", "retro_licenseplate_atlas"})
PLATE_COLOR_PARAMETER = "RetroDiffuseColorParam"
# 原本のガラスShader系統（car_glass、car_glass_detailed等）。
# car_lens（プロジェクターレンズ、glass_projectorlens_ch1）は反射マップで描く不透明に近いレンズで、
# 半透明のガラスにすると奥の車体（ペイントの柄）が透けて見えるため含めない（ALF_4C_14で確認）。
GLASS_FAMILY_PREFIX = ("car_glass", "car_window")
GLASS_COLOR_PARAMETER = "GlassColorColorParam"
BLACK_SPECIAL_MATERIALS = ("specialcase/blackhole.materialbin", "specialcase/blackframe.materialbin")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# 画像の書き出し先ごとの鍵（部品の色の解析を糸に分けたとき、2 つの糸が同じ画像を同時に書かない。2026-11-23）
_TARGET_LOCKS: dict[str, threading.Lock] = {}
_TARGET_LOCKS_GUARD = threading.Lock()


def _target_lock(target: Path) -> threading.Lock:
    key = os.path.normcase(os.path.abspath(str(target)))
    with _TARGET_LOCKS_GUARD:
        lock = _TARGET_LOCKS.get(key)
        if lock is None:
            if len(_TARGET_LOCKS) > 4096:
                _TARGET_LOCKS.clear()  # 鍵は書き出しの間だけ要る（使い終えた物を持ち続けない）
            lock = _TARGET_LOCKS[key] = threading.Lock()
    return lock


# 材質の一覧が GLB の文書から読む所（部品の extras の数個の鍵だけ。native_glb.project_json の型。2026-11-23）
_NODES_SPEC = {"nodes": [{"extras": {key: True for key in (
    "lo4fh6_role", "lo4fh6_material_name", "lo4fh6_original_material_sha256", "lo4fh6_source_entry",
    "lo4fh6_original_matI_id", "lo4fh6_part_type", "lo4fh6_instance_identity", "lo4fh6_material_binding_hash")}}]}


def _glb_json(path: Path, spec: dict | None = None) -> dict:
    # 書いたばかりの GLB（変換の係の結果など）は、同じプロセスで覚えた中身から目次を取る（開き直さない。2026-11-23）
    from .bytes_memo import peek_file
    held = peek_file(path)
    if held is not None:
        header = held[:20]
        if len(header) < 20 or header[:4] != b"glTF":
            raise ValueError("車体GLBの形式が不正です")
        length, kind = struct.unpack_from("<I4s", header, 12)
        if kind != b"JSON":
            raise ValueError("車体GLBのJSONチャンクがありません")
        chunk = held[20:20 + length]
    else:
        from .cache_gzip import open_content  # gzip で置いた車体の GLB は展開しながら読む（2026-11-29）
        with open_content(path) as handle:
            header = handle.read(20)
            if len(header) < 20 or header[:4] != b"glTF":
                raise ValueError("車体GLBの形式が不正です")
            length, kind = struct.unpack_from("<I4s", header, 12)
            if kind != b"JSON":
                raise ValueError("車体GLBのJSONチャンクがありません")
            chunk = handle.read(length)
    # spec を渡すと、自前の部品で文書のその所だけを取り出す（使えないときは全部を読む。結果は同じ）
    if spec is not None:
        from .native_glb import project_json
        projected = project_json(chunk, spec)
        if projected is not None:
            return projected
    return json.loads(chunk)


def _srgb_to_linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


_SRGB_TABLE = None


def _srgb_to_linear_table():
    """8 ビットの値（0〜255）ごとの線形の値の表。画素ごとに計算せず、度数分布との積で平均を求める。"""
    global _SRGB_TABLE
    if _SRGB_TABLE is None:
        import numpy as np
        _SRGB_TABLE = np.array([_srgb_to_linear(value / 255.0) for value in range(256)], dtype=np.float64)
    return _SRGB_TABLE


def _linear_to_srgb(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


_SRGB_TABLE_NATIVE = None


def _srgb_to_linear_table_native():
    """_srgb_to_linear_table と同じ値の表を、自前の部品へ渡す形にしたもの（1 回だけ作る）。"""
    global _SRGB_TABLE_NATIVE
    if _SRGB_TABLE_NATIVE is None:
        from . import native_swatch
        _SRGB_TABLE_NATIVE = native_swatch.linear_table(_srgb_to_linear(value / 255.0) for value in range(256))
    return _SRGB_TABLE_NATIVE


class _SharedTextureWork:
    """糸に分けた解析で、糸ごとの読み手（_TextureReader）が分け合う覚え（2026-11-28）。

    材質は SHA の順に糸へ分けるので、同じ画像（共通の樹脂・金属の画像など）を 2〜3 本の糸がそれぞれ ZIP から読み、
    復号し、平均・SHA-256 を求めていた（実原本の 3 台で、読みの 3 割・復号の 3 割が重なっていた）。覚えを分け合い、
    同じ画像の同じ計算は 1 本の糸だけが行う（ほかの糸は待って結果を使う）。値は画像だけで決まるので、結果は同じ。
    開いた ZIP は糸ごとのまま（ここには入れない）。
    """

    def __init__(self, recent_limit_bytes: int) -> None:
        self.guard = threading.Lock()
        self.recent_limit_bytes = int(recent_limit_bytes)
        self.recent: "OrderedDict[str, bytes | None]" = OrderedDict()
        self.recent_bytes = 0
        self.means: dict = {}
        self.alpha_means: dict = {}
        self.channels: dict = {}
        self.channel_facts: dict = {}
        self.histograms: dict = {}
        self.shas: dict = {}
        self.locations: dict = {}
        self.resolved: dict = {}
        self.exports: dict = {}
        self._locks: dict = {}

    def key_lock(self, kind: str, key) -> threading.Lock:
        """同じ kind・key の計算を 1 本の糸だけにする鍵。"""
        full = (kind, key)
        with self.guard:
            lock = self._locks.get(full)
            if lock is None:
                lock = self._locks[full] = threading.Lock()
        return lock


class _NoLock:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *_exc) -> bool:
        return False


_NO_LOCK = _NoLock()


def _working(reader, kind: str, key):
    """reader が覚えを分け合っているなら、同じ kind・key の計算を 1 本の糸だけにする鍵（with で使う）。"""
    shared = getattr(reader, "shared", None)
    return shared.key_lock(kind, key) if shared is not None else _NO_LOCK


def _rgba_histogram(reader, game_ref: str, data: bytes):
    """reader.read(game_ref) で読んだ data の、R・G・B・A の度数分布（native_swatch.rgba_histogram。扱わない画像は None）。

    同じ参照の答えは覚える（色の平均と、切り抜きの有無の判定が、同じ画像を 1 回ずつ復号していた。2026-11-28）。
    """
    from . import native_swatch
    histograms = getattr(reader, "histograms", None)
    if histograms is None:
        return native_swatch.rgba_histogram(data)
    key = game_ref.replace("\\", "/").casefold()
    with _working(reader, "histogram", key):
        if key not in histograms:
            histograms[key] = native_swatch.rgba_histogram(data)
        return histograms[key]


def _ref_sha(reader, game_ref: str, data: bytes) -> str:
    """reader.read(game_ref) で読んだ data の SHA-256。同じ参照の値は覚える（1 枚の画像を、名前・記録・確かめの
    ために 2〜3 回求めていた。2026-11-28）。"""
    shas = getattr(reader, "shas", None)
    if shas is None:
        return _sha(data)
    key = game_ref.replace("\\", "/").casefold()
    found = shas.get(key)
    if found is None:
        found = shas[key] = _sha(data)
    return found


class _TextureReader:
    """車両用 cars/_library/Textures.zip だけを開いたまま読む（材質ごとに開き直さない）。

    material_runtime._texture_source と同じく、Game:/Media/cars/_library/textures/ の参照は
    cars/_library/Textures.zip だけから読み、同名の汎用 media/_library/Textures.zip で代用しない。
    """

    PREFIX = "media/cars/_library/textures/"

    def __init__(self, content_root: Path, vehicle_archive: zipfile.ZipFile | None = None,
                 vehicle_stem: str = "", *, recent_limit_bytes: int | None = None,
                 shared: _SharedTextureWork | None = None):
        self.content_root = content_root
        # 糸に分けた解析の、ほかの糸の読み手と分け合う覚え（無ければこの読み手だけの覚え）
        self.shared = shared
        if recent_limit_bytes is not None:
            # 糸に分けた解析では、糸ごとに読み手を持つので、覚える量を分ける（結果は同じ。2026-11-23）
            self.RECENT_LIMIT_BYTES = int(recent_limit_bytes)
        self.archive: zipfile.ZipFile | None = None
        self.means: dict[str, list[float] | None] = {}
        self.alpha_means: dict[str, tuple[list[float], float] | None] = {}
        # 車種固有のTexture（Game:/Media/cars/<車名>/textures/...）はその車の原本ZIPの中にある
        # （例：ALF_4C_14 の内装ラベル）。参照の車名が開いている車両ZIPと一致する場合だけ読む。
        self.vehicle_archive = vehicle_archive
        self.vehicle_prefix = f"media/cars/{vehicle_stem.casefold()}/" if vehicle_stem else ""
        self.vehicle_index = ({name.replace("\\", "/").casefold(): name for name in vehicle_archive.namelist()}
                              if vehicle_archive is not None else {})
        # 共有の部品（例：他の車の _library のペダル）は、別の車の車種固有 Texture を参照することがある
        # （Game:/Media/cars/<別の車>/textures/...）。参照の車名と同じ名前の原本ZIPがあれば、読み取り専用で開く。
        self.other_archives: dict[str, tuple[zipfile.ZipFile, dict[str, str]] | None] = {}
        # 純正でないホイールは、車の ZIP でなく media/cars/_library/scene/wheels/<ホイール>.zip にある（ModelBin と
        # その AO 等の画像）。名前ごとに 1 回だけ開き、close で閉じる。
        self.wheel_archives: dict[str, tuple[zipfile.ZipFile, dict[str, str]] | None] = {}
        # 切り抜き・織り目のマスクに使う、画像の 1 チャンネルの復号の結果（参照とチャンネルごと）
        self.channels: dict[tuple[str, str], tuple[str, dict] | None] = {}
        # 同じ画像を続けて読む（平均色 → 書き出し → 位置 など）ときに解凍し直さないよう、最近読んだ数枚を覚える
        # （2026-11-22。大きすぎる物は覚えない）。位置（locate）と書き出しの名前（_export_texture_png）も覚える。
        self._recent: "OrderedDict[str, bytes | None]" = OrderedDict()
        self._recent_bytes = 0
        self._locations: dict[str, dict | None] = {}
        self._resolved: dict[str, str] = {}
        self.exports: dict[tuple[str, str], str | None] = {}
        # 画像の 1 チャンネルの (SHA-256, 最小の値)（切り抜きの有無の判定）と、読んだ画像の SHA-256
        self.channel_facts: dict[tuple[str, str], tuple[str, int] | None] = {}
        self.shas: dict[str, str] = {}
        # 画像の R・G・B・A の度数分布（色の平均と、切り抜きの有無の判定に使う）
        self.histograms: dict[str, tuple | None] = {}
        if shared is not None:
            self.histograms = shared.histograms
            self.means, self.alpha_means, self.channels = shared.means, shared.alpha_means, shared.channels
            self.channel_facts, self.shas, self.exports = shared.channel_facts, shared.shas, shared.exports
            self._locations, self._resolved = shared.locations, shared.resolved

    RECENT_LIMIT_BYTES = 96 * 1024 * 1024
    RECENT_ITEM_BYTES = 32 * 1024 * 1024

    def _member(self, game_ref: str) -> tuple | None:
        """原本の参照を ("file", パス) か ("zip", ZipFile, 項目の名前) にする。無ければ None。"""
        relative = _safe_game_asset_relative(game_ref)
        direct = self.content_root / Path(relative)
        # 準備の範囲の中では、同じ場所の有無を覚える（無いはずの直接のファイル）。先にフォルダーの有無を見る
        # （フォルダーが無ければファイルも無い。画像ごとの stat が、フォルダーごとの 1 回になる。2026-11-28）
        parent = direct.parent
        if scoped_memo("is-dir", str(parent), parent.is_dir) and _scoped_is_file(direct):
            return ("file", direct)
        folded = relative.replace("\\", "/").casefold()
        if self.vehicle_prefix and folded.startswith(self.vehicle_prefix):
            member = self.vehicle_index.get(folded[len(self.vehicle_prefix):])
            return ("zip", self.vehicle_archive, member) if member else None
        parts = folded.split("/")
        if len(parts) >= 7 and parts[:5] == ["media", "cars", "_library", "scene", "wheels"]:
            # ホイールの ZIP の中の画像（Game:/Media/Cars/_library/scene/Wheels/<ホイール>/Textures/...）
            wheel = self.wheel_archive(parts[5])
            if wheel is None:
                return None
            archive, index = wheel
            member = index.get("/".join(parts[6:]))
            return ("zip", archive, member) if member else None
        if len(parts) >= 4 and parts[0] == "media" and parts[1] == "cars" and parts[2] != "_library":
            other = self._other_archive(parts[2])
            if other is None:
                return None
            archive, index = other
            member = index.get("/".join(parts[3:]))
            return ("zip", archive, member) if member else None
        if not relative.casefold().startswith(self.PREFIX):
            return None
        member = relative[len(self.PREFIX):]
        _strict_scoped_zip_member_path_only(member)
        if self.archive is None:
            path = self.content_root / "media" / "cars" / "_library" / "Textures.zip"
            if not path.is_file():
                return None
            # 目録を覚える仕組みで開く（Textures.zip の目録は数万項目で約 0.3 秒。準備の中の別の所と共有する。2026-11-21）
            self.archive = _zip_file(path)
        found = _strict_scoped_zip_member(self.archive, member)
        return ("zip", self.archive, found) if found else None

    def _load(self, game_ref: str) -> bytes | None:
        found = self._member(game_ref)
        if found is None:
            return None
        if found[0] == "file":
            return found[1].read_bytes()
        return found[1].read(found[2])

    def _read_shared(self, game_ref: str, key: str) -> bytes | None:
        """read の、覚えを糸どうしで分け合う形（同じ画像を読むのは 1 本の糸だけ。ほかの糸は待って同じ物を使う）。"""
        shared = self.shared
        with shared.guard:
            if key in shared.recent:
                shared.recent.move_to_end(key)
                return shared.recent[key]
        with shared.key_lock("read", key):
            with shared.guard:
                if key in shared.recent:
                    shared.recent.move_to_end(key)
                    return shared.recent[key]
            data = self._load(game_ref)
            size = len(data) if data is not None else 0
            if size <= self.RECENT_ITEM_BYTES:
                with shared.guard:
                    shared.recent[key] = data
                    shared.recent_bytes += size
                    while shared.recent_bytes > shared.recent_limit_bytes and len(shared.recent) > 1:
                        _old, dropped = shared.recent.popitem(last=False)
                        shared.recent_bytes -= len(dropped) if dropped is not None else 0
            return data

    def read(self, game_ref: str) -> bytes | None:
        key = game_ref.replace("\\", "/").casefold()
        if self.shared is not None:
            return self._read_shared(game_ref, key)
        if key in self._recent:
            self._recent.move_to_end(key)
            return self._recent[key]
        data = self._load(game_ref)
        size = len(data) if data is not None else 0
        if size <= self.RECENT_ITEM_BYTES:
            self._recent[key] = data
            self._recent_bytes += size
            while self._recent_bytes > self.RECENT_LIMIT_BYTES and len(self._recent) > 1:
                _old, dropped = self._recent.popitem(last=False)
                self._recent_bytes -= len(dropped) if dropped is not None else 0
        return data

    def _resolved_path(self, path) -> str:
        """str(Path(path).resolve())。同じ場所は 1 回だけ求める（Windows の resolve は 1 回 約 0.3 ミリ秒）。"""
        text = str(path)
        if text not in self._resolved:
            self._resolved[text] = str(Path(path).resolve())
        return self._resolved[text]

    def locate(self, game_ref: str) -> dict | None:
        """原本の参照の、ファイルか ZIP の中の位置（先頭からの位置・圧縮の方式・大きさ）。BC7 のまま渡す画像を、
        Viewer のサーバーが ZIP を開かずに直接読むため（2026-11-20）。無ければ None。
        同じ参照の答えは覚えて写しを返す（2026-11-22）。"""
        key = game_ref.replace("\\", "/").casefold()
        if key not in self._locations:
            found = self._member(game_ref)
            if found is None:
                location = None
            elif found[0] == "file":
                location = {"file": self._resolved_path(found[1])}
            else:
                archive, member = found[1], found[2]
                info = archive.getinfo(member)
                location = {"archive": self._resolved_path(archive.filename), "offset": int(info.header_offset),
                            "method": int(info.compress_type), "compressed": int(info.compress_size),
                            "size": int(info.file_size)}
            self._locations[key] = location
        location = self._locations[key]
        return dict(location) if location is not None else None

    def _other_archive(self, car_folder: str) -> tuple[zipfile.ZipFile, dict[str, str]] | None:
        if car_folder in self.other_archives:
            return self.other_archives[car_folder]
        found = None
        cars = self.content_root / "media" / "cars"
        if cars.is_dir() and all(ch.isalnum() or ch in "_-" for ch in car_folder):
            matches = [path for path in cars.glob("*.zip") if path.stem.casefold() == car_folder]
            if len(matches) == 1:
                archive = _zip_file(matches[0])
                found = (archive, {name.replace("\\", "/").casefold(): name for name in archive.namelist()})
        self.other_archives[car_folder] = found
        return found

    def wheel_archive(self, wheel_folder: str) -> tuple[zipfile.ZipFile, dict[str, str]] | None:
        """media/cars/_library/scene/wheels/<名前>.zip を読み取り専用で開く（名前は大文字・小文字を区別しない）。"""
        key = wheel_folder.casefold()
        if key in self.wheel_archives:
            return self.wheel_archives[key]
        found = None
        folder = self.content_root / "media" / "cars" / "_library" / "scene" / "wheels"
        if key and all(ch.isalnum() or ch in "_-" for ch in key) and folder.is_dir():
            matches = [path for path in folder.glob("*.zip") if path.stem.casefold() == key]
            if len(matches) == 1:
                archive = _zip_file(matches[0])
                found = (archive, {name.replace("\\", "/").casefold(): name for name in archive.namelist()})
        self.wheel_archives[key] = found
        return found

    def close(self) -> None:
        for other in list(self.other_archives.values()) + list(self.wheel_archives.values()):
            if other is not None:
                other[0].close()
        self.other_archives.clear()
        self.wheel_archives.clear()
        if self.archive is not None:
            self.archive.close()
            self.archive = None


def _texture_mean_linear(reader: _TextureReader, game_ref: str) -> list[float] | None:
    key = game_ref.replace("\\", "/").casefold()
    if key in reader.means:
        return reader.means[key]
    with _working(reader, "mean", key):
        return _texture_mean_linear_once(reader, game_ref, key)


def _texture_mean_linear_once(reader: _TextureReader, game_ref: str, key: str) -> list[float] | None:
    from .fh6_swatch import decode_swatch_image

    if key in reader.means:
        return reader.means[key]
    data = reader.read(game_ref)
    if data is None:
        reader.means[key] = None
        return None
    # 自前の部品があれば、復号と R・G・B の度数分布を部品で求める（2026-11-22）。平均の計算（度数分布と線形の値の表の
    # 積）は下と同じ numpy の式なので、値は同じ。部品が扱わない画像は下の処理（Pillow）。
    histogram = _rgba_histogram(reader, game_ref, data)
    if histogram is not None:
        import numpy as np
        counts, width, height, _bands = histogram
        table = _srgb_to_linear_table()
        count = width * height
        reader.means[key] = [float(np.array(counts[256 * channel:256 * channel + 256], dtype=np.int64) @ table) / count
                             for channel in range(3)]
        return reader.means[key]
    image, meta = decode_swatch_image(data)
    if image is None:
        return None
    import numpy as np
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8).reshape(-1, 3)
    if not len(pixels):
        reader.means[key] = None
        return None
    table = _srgb_to_linear_table()
    reader.means[key] = [float(np.bincount(pixels[:, channel], minlength=256) @ table) / len(pixels)
                         for channel in range(3)]
    return reader.means[key]


def _shader_color_default(content_root: Path, family: str, parameter: str,
                          cache: dict[tuple[str, str], list[float] | None]) -> list[float] | None:
    """原本ShaderBin DFPR（2.1）の色（Vec4/Color、型0/1）の既定値。MatI・親MaterialBinに値が無いとき使う。

    記録の形式はタイヤの読取（source_tire_shader_binding._shader_dfpr_defaults）と同じ：
    版(2)・ID(4)・追加フラグ(1)[＋4]・型(1)・GUID(16)・値。未知の型があれば読まない（推測しない）。
    """
    import zlib
    from .source_tire_shader_binding import _length7, _take

    key = (family, parameter)
    if key in cache:
        return cache[key]
    cache[key] = None
    raw = _shader_dfpr_raw(content_root, family)
    if raw is None:
        return None
    target = zlib.crc32(parameter.encode("ascii"))
    # 自前の部品があれば、記録を部品で読む（同じ探し方。2026-11-22）。読めない記録があれば下の処理で読み直す。
    from . import native_material
    done, value = native_material.dfpr_color(raw, target)
    if done:
        cache[key] = value
        return value
    try:
        count_bytes, pos = _take(raw, 0, 2)
        for _ in range(struct.unpack("<H", count_bytes)[0]):
            version, pos = _take(raw, pos, 2)
            if version[0] != 3:
                return None
            crc_bytes, pos = _take(raw, pos, 4)
            extra, pos = _take(raw, pos, 1)
            if extra[0]:
                _, pos = _take(raw, pos, 4)
            kind_bytes, pos = _take(raw, pos, 1)
            kind = kind_bytes[0]
            _, pos = _take(raw, pos, 16)
            if kind in (0, 1, 5, 7, 12):
                value, pos = _take(raw, pos, 16)
                if kind in (0, 1) and struct.unpack("<I", crc_bytes)[0] == target:
                    cache[key] = list(struct.unpack("<4f", value))
                    return cache[key]
            elif kind in (2, 3, 4):
                _, pos = _take(raw, pos, 4)
            elif kind == 11:
                _, pos = _take(raw, pos, 8)
            elif kind == 8:
                entries, pos = _take(raw, pos, 4)
                _, pos = _take(raw, pos, 4 * struct.unpack("<I", entries)[0])
            elif kind == 6:
                length, pos = _length7(raw, pos)
                _, pos = _take(raw, pos, length + 4)
            else:
                return None
    except Exception:  # noqa: BLE001  形式が読めなければ既定値を使わない
        return None
    return None


# 読んだ MTPR の一覧（中身 → 一覧）。親の MaterialBin の MTPR は多くの材質で同じ（2026-11-23）
_MTPR_MEMO: "OrderedDict[bytes, list[dict]]" = OrderedDict()
_MTPR_MEMO_LIMIT = 256
_MTPR_LOCK = threading.Lock()


def _copy_mtpr_rows(rows: list[dict]) -> list[dict]:
    """MTPR の一覧の写し（値の一覧・辞書も写す。呼び出し側が変えても覚えた物は変わらない）。"""
    out = []
    for row in rows:
        value = row.get('value')
        if isinstance(value, list):
            value = list(value)
        elif isinstance(value, dict):
            value = dict(value)
        out.append({**row, 'value': value})
    return out


def _read_parameters_tolerant(raw: bytes) -> list[dict]:
    """MTPRの値を読む。Texture2Dの参照は読み飛ばし、参照先の範囲は検査しない（値として使わない）。

    タイヤ用の厳密な読取（source_tire_shader_binding._read_parameters）は、Texture2Dの参照が
    cars/_library/textures 以外だと停止する。ランプの発光部（car_standard_emissive）は光り方の
    Textureを車種や汎用ライブラリから参照するため、色合い（BaseColor_TintColorParam）まで読めなかった。
    ここでは色・数値だけを使い、Textureの参照は使わない。未知の型は停止する（推測しない）。
    自前の部品があれば部品で読む（同じ一覧。2026-11-22）。形式の誤りは下の処理がエラーを出す。
    """
    from . import native_material
    if isinstance(raw, (bytes, bytearray)):
        # 同じ MTPR（親の MaterialBin は多くの材質で同じ）は読んだ一覧を覚え、写しを返す（1 台で 739 回呼んで
        # いた部品の呼び出しをまとめる。2026-11-23）
        key = bytes(raw)
        with _MTPR_LOCK:
            found = _MTPR_MEMO.get(key)
            if found is not None:
                _MTPR_MEMO.move_to_end(key)
        if found is not None:
            return _copy_mtpr_rows(found)
        fast = native_material.mtpr_records(raw, strict=False)
        if fast is not None:
            with _MTPR_LOCK:
                _MTPR_MEMO[key] = _copy_mtpr_rows(fast)
                _MTPR_MEMO.move_to_end(key)
                while len(_MTPR_MEMO) > _MTPR_MEMO_LIMIT:
                    _MTPR_MEMO.popitem(last=False)
            return fast
    from .source_tire_shader_binding import _length7, _take

    count = raw[0] if raw else 0
    pos = 1
    rows = []
    for _ in range(count):
        header, pos = _take(raw, pos, 6)
        major, minor, key = header[0], header[1], struct.unpack_from('<I', header, 2)[0]
        if not 1 <= major <= 4:
            raise ValueError('MTPRの版が不正')
        if major > 3 or (major == 3 and minor >= 1):
            present, pos = _take(raw, pos, 1)
            if present[0]:
                _, pos = _take(raw, pos, 4)
        type_byte, pos = _take(raw, pos, 1)
        typ = type_byte[0]
        if major >= 3:
            _, pos = _take(raw, pos, 16)
        value = None
        if typ in (0, 1, 5, 9, 12):
            # 型12は3成分ベクトル（例：car_glass_detailed の BentAngleVector3）で、浮動小数4つ・16バイト。
            # 実原本で直後が次の記録の版（03 04）から始まることを確認。DFPRの読取も型12を16バイトとする。
            chunk, pos = _take(raw, pos, 16)
            value = list(struct.unpack('<4f', chunk))
        elif typ in (2, 3, 4):
            chunk, pos = _take(raw, pos, 4)
            value = struct.unpack('<f', chunk)[0] if typ == 2 else struct.unpack('<i', chunk)[0]
        elif typ == 6:
            length, pos = _length7(raw, pos)
            _, pos = _take(raw, pos, length)
            if major >= 2:
                _, pos = _take(raw, pos, 4)
        elif typ == 7:
            _, pos = _take(raw, pos, 8)
            if major > 1 or (major == 1 and minor >= 1):
                _, pos = _take(raw, pos, 4)
        elif typ == 11:
            chunk, pos = _take(raw, pos, 8)
            value = list(struct.unpack('<ff', chunk))
            if major == 1:
                _, pos = _take(raw, pos, 8)
        elif typ == 8:
            chunk, pos = _take(raw, pos, 4)
            _, pos = _take(raw, pos, 16 * struct.unpack('<I', chunk)[0])
        else:
            raise ValueError('未知のShaderパラメータ型: ' + str(typ))
        rows.append({'parameter_crc32': f'{key:08x}', 'type': typ, 'value': value})
    return rows


def _layer_overrides_tolerant(effective: dict, names: dict[str, str], blobs: list[bytes]) -> int:
    """wheel_default_paint._layer_overrides と同じ重ね方（親MaterialBin→MatI）で、色・数値だけを重ねる。"""
    count = 0
    for blob in blobs:
        for row in _read_parameters_tolerant(blob):
            name = names.get(row['parameter_crc32'])
            kind, value = row['type'], row['value']
            if not name or kind == 6 or value is None:
                continue
            if kind == 3:
                value = bool(value)
            elif kind in (0, 1, 11, 12):
                value = [float(v) for v in value]
            effective[name] = {'value': value}
            count += 1
    return count


def _texture_rgba_means(reader: _TextureReader, game_ref: str) -> tuple[list[float], float] | None:
    """Textureの平均（線形RGB、透明度で重み付け）と平均の不透明度。"""
    key = game_ref.replace("\\", "/").casefold()
    # 覚えを見るのも鍵の中で行う（求めている途中の「まだ無い」の印を、ほかの糸が答えとして読まないように）
    with _working(reader, "alpha-mean", key):
        return _texture_rgba_means_once(reader, game_ref, key)


def _texture_rgba_means_once(reader: _TextureReader, game_ref: str, key: str) -> tuple[list[float], float] | None:
    from .fh6_swatch import read_swatch_surface

    if key in reader.alpha_means:
        return reader.alpha_means[key]
    data = reader.read(game_ref)
    if data is None:
        reader.alpha_means[key] = None
        return None
    from . import native_swatch
    # 自前の部品があれば、復号しながら部品で平均を求める（2026-11-28。画素を Python のバイト列・numpy の配列に
    # しない）。式は下の _alpha_weighted_means と同じで、足す順だけが違う（値の違いは浮動小数の最後の桁の程度）。
    found = native_swatch.alpha_weighted_means(data, _srgb_to_linear_table_native())
    if found is not native_swatch.UNHANDLED:
        reader.alpha_means[key] = found
        return found
    reader.alpha_means[key] = None
    # 部品が扱わない画像：復号（法線にしない RGBA。下の DDS の対応と同じ形式だけ）を部品で行い（2026-11-22）、
    # 平均は numpy の式。
    decoded = native_swatch.decode_pixels(data, "RGBA", normals=False, encodings=_RGBA_MEAN_ENCODINGS)
    if decoded is not None:
        import numpy as np
        rgba = np.frombuffer(decoded[3], dtype=np.uint8).reshape(-1, 4)
        return _alpha_weighted_means(reader, key, rgba)
    surface = read_swatch_surface(data)
    if (not surface.get("supported_bundle") or not surface.get("pixels") or int(surface.get("tiled_flag") or 0)
            or int(surface.get("encoding") if surface.get("encoding") is not None else -1) not in _RGBA_MEAN_ENCODINGS):
        return None
    # 部品が無いとき：fh6_swatch の復号（形式の表は 1 つ。0 は BC1。Pillow が開けない R8・符号つきの BC4 も読む）
    from .fh6_swatch import decode_swatch_image
    image, _meta = decode_swatch_image(data, mode="RGBA")
    if image is None:
        return None
    import numpy as np
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8).reshape(-1, 4)
    return _alpha_weighted_means(reader, key, rgba)


# 透明度で重みを付けた平均を求める形式（法線の BC5 を除く全部。2026-11-29 に 0 を BC1 に直し、2・4・19 を足した）
_RGBA_MEAN_ENCODINGS = frozenset({0, 2, 3, 4, 9, 13, 19})


def _alpha_weighted_means(reader: _TextureReader, key: str, rgba) -> tuple[list[float], float] | None:
    """RGBA の画素（numpy の 画素数 × 4）の、透明度で重み付けした線形の平均と、平均の不透明度。"""
    import numpy as np
    if not len(rgba):
        return None
    weight = int(rgba[:, 3].sum(dtype=np.int64)) / 255.0
    opacity = weight / len(rgba)
    if weight <= 0:
        return None
    table = _srgb_to_linear_table()
    alpha = rgba[:, 3].astype(np.float64) / 255.0
    mean = [float(table[rgba[:, c]] @ alpha) / weight for c in range(3)]
    reader.alpha_means[key] = (mean, opacity)
    return reader.alpha_means[key]


TEXTURE_MAX_SIZE = 512
# ベースカラーの BC7 の画像は、PNG にせず、ゲームの BC7（ミップ付き）のまま GPU へ渡す（2026-11-20、FH6 に近づける
# 案 ①）。名前は原本の SHA-256 と .bc7 で、ファイルは書かない（サーバーが原本から読む）。一番上の段の色は PNG と
# 同じ（BC7 の復号は規格どおり。透明度は不透明の材質では効かない）。ミップはゲームのもの。
# TEXTURE_MAX_SIZE より大きい画像は、ゲームのミップのうち TEXTURE_MAX_SIZE 以下の最初の段から渡す（2026-11-21。
# 以前は縮めた PNG にしていた）。
BC7_PASSTHROUGH_SUFFIX = ".bc7"
_BC7_ENCODING = 9
# ゲームの画像の形（swatch の encoding）と、Viewer へそのまま渡すときの名前・4×4 の塊のバイト数（塊でない形は None）。
# encoding 3 は BC4（1 チャンネル。DXGI 80）、0 は BC1（71。2026-11-29 まで BC4 と取り違えていた）、2 は BC3（77）、
# 19 は非圧縮の R8（61）。符号つきの BC4（4）は渡さない（今までどおり PNG）。
_BC4_ENCODING = 3
_RGBA8_ENCODING = 13
_PASSTHROUGH_FORMATS = {_BC7_ENCODING: ("bc7", 16), _BC4_ENCODING: ("bc4", 8), _RGBA8_ENCODING: ("rgba8", None),
                        0: ("bc1", 8), 2: ("bc3", 16), 19: ("r8", None)}
# 塊でない形の 1 画素のバイト数（一番上の段だけを渡す）
_PASSTHROUGH_PIXEL_BYTES = {"rgba8": 4, "r8": 1}
# ラベルの元の画像の大きさの上限（Viewer の GPU の画像の大きさの上限より小さく）
LABEL_PART_MAX_SIZE = 4096


def chain_bytes(width: int, height: int, block_bytes: int) -> int:
    """4×4 の塊の形（BC7 は 16 バイト、BC4 は 8 バイト）の、1×1 までの全段の大きさ。"""
    total, w, h = 0, int(width), int(height)
    while True:
        total += max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * block_bytes
        if w == 1 and h == 1:
            return total
        w, h = max(1, w // 2), max(1, h // 2)


def bc7_chain_bytes(width: int, height: int) -> int:
    """BC7 の 1×1 までの全段の大きさ（4×4 の塊ごとに 16 バイト）。"""
    return chain_bytes(width, height, 16)


def _tail_chain(width: int, height: int, pixels: bytes, block_bytes: int, max_size: int) -> tuple[int, int, bytes]:
    """全段のうち、幅と高さが max_size 以下になる最初の段から後ろ（幅・高さ・画素）。"""
    offset, w, h = 0, width, height
    while max(w, h) > max_size:
        offset += max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * block_bytes
        w, h = max(1, w // 2), max(1, h // 2)
    return w, h, bytes(pixels[offset:])


def bc7_passthrough_surface(data: bytes) -> tuple[int, int, bytes] | None:
    """BC7 のまま渡せる画像なら（幅, 高さ, 全段の画素）。TEXTURE_MAX_SIZE より大きければ、その大きさ以下の最初の段から。
    BC7 でない・並べ替えあり・段が欠けていれば None。"""
    from .fh6_swatch import read_swatch_surface
    surface = read_swatch_surface(data)
    pixels = surface.get("pixels")
    if (not surface.get("supported_bundle") or not pixels or int(surface.get("tiled_flag") or 0)
            or int(surface.get("encoding") if surface.get("encoding") is not None else -1) != _BC7_ENCODING):
        return None
    width, height = int(surface.get("width") or 0), int(surface.get("height") or 0)
    if width < 1 or height < 1 or max(width, height) > LABEL_PART_MAX_SIZE:
        return None
    if len(pixels) != bc7_chain_bytes(width, height):
        return None
    return _tail_chain(width, height, bytes(pixels), 16, TEXTURE_MAX_SIZE)


def passthrough_part_surface(data: bytes) -> dict | None:
    """ラベルの元の画像 1 枚を、ゲームの形のまま Viewer へ渡せるなら {format, width, height, pixels}。
    BC7・BC4・BC1・BC3 は 1×1 までの全段、RGBA8・R8 は一番上の段。ほかの形・並べ替えあり・段が欠けている・
    大きすぎれば None。"""
    from .fh6_swatch import read_swatch_surface
    surface = read_swatch_surface(data)
    pixels = surface.get("pixels")
    encoding = surface.get("encoding")
    kind = _PASSTHROUGH_FORMATS.get(int(encoding) if encoding is not None else -1)
    if not surface.get("supported_bundle") or not pixels or int(surface.get("tiled_flag") or 0) or kind is None:
        return None
    width, height = int(surface.get("width") or 0), int(surface.get("height") or 0)
    if width < 1 or height < 1 or max(width, height) > LABEL_PART_MAX_SIZE:
        return None
    name, block_bytes = kind
    if block_bytes is not None:
        if len(pixels) != chain_bytes(width, height, block_bytes):
            return None
        return {"format": name, "width": width, "height": height, "pixels": bytes(pixels)}
    size = width * height * _PASSTHROUGH_PIXEL_BYTES[name]
    if len(pixels) < size:
        return None
    return {"format": name, "width": width, "height": height, "pixels": bytes(pixels[:size])}


def _export_texture_png(reader: _TextureReader, game_ref: str, output_dir: Path | None) -> str | None:
    """原本のベースカラーTextureをPNG（最大512px、sRGBのまま）で書き出し、ファイル名（原本SHA256）を返す。"""
    if output_dir is None:
        return None
    # 同じ読み手・同じ参照の答えは覚える（2026-11-22。材質ごとに同じ画像を解凍して SHA-256 を求め直していた）
    exports = getattr(reader, "exports", None)
    memo_key = (game_ref.replace("\\", "/").casefold(), str(output_dir))
    if exports is not None and memo_key in exports:
        return exports[memo_key]
    name = _export_texture_png_uncached(reader, game_ref, output_dir)
    if exports is not None:
        exports[memo_key] = name
    return name


def _export_texture_png_uncached(reader: _TextureReader, game_ref: str, output_dir: Path) -> str | None:
    from .fh6_swatch import decode_swatch_image

    data = reader.read(game_ref)
    if data is None:
        return None
    digest = _ref_sha(reader, game_ref, data)
    # 形式 0（BC1）の画像の PNG は、BC4 と取り違えていた頃の PNG と名前を分ける（fh6_swatch.decode_revision）
    revision = decode_revision(data)
    name = (hashlib.sha256(revision + digest.encode("ascii")).hexdigest() if revision else digest) + ".png"
    target = output_dir / name
    with _target_lock(target):
        if bc7_passthrough_surface(data) is not None:
            # 透明度は見ない：この画像（ベースカラー）を貼る材質は、Viewer では常に不透明で描く（透明にするのは
            # ラベルの記録だけで、ラベルは下の PNG の書き出し）。不透明の材質では、画像の透明度は描く色に効かない
            # （Three.js は不透明の材質の透明度を 1 にする。PNG も透明度を捨てていた）。
            # 以前の版が書いた同じ画像の PNG は、もう使わないので消す（参照する古い解析は作り直される）
            try:
                if target.is_file() and not target.is_symlink():
                    target.unlink()
            except OSError:
                pass
            return digest + BC7_PASSTHROUGH_SUFFIX
        if target.is_file():
            return name
        image, _meta = decode_swatch_image(data)
        if image is None:
            return None
        image = image.convert("RGB")
        if max(image.size) > TEXTURE_MAX_SIZE:
            from PIL import Image
            scale = TEXTURE_MAX_SIZE / max(image.size)
            image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                                 Image.LANCZOS)
        output_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".png.tmp")
        image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
        temporary.replace(target)
        return name


# 純正の模様の板（工場のステッカー、原本の材質 livery_sticker.materialbin・シェーダー car_livery）の画像。
# 色と透明度（BaseColorAlphaTexture）をそのまま貼るので、透明度つきの PNG（最大 2048px、sRGB のまま）で書き出す
# （2026-11-22、Car 1477 の Ford のロゴ・文字。512px の BC7 では文字がつぶれる）。
FACTORY_LIVERY_FAMILY = "car_livery"
# 純正の模様の板のファイル（bodyLivery_a.modelbin 等。名前に livery を含む ModelBin。窓の板 glass…Livery… は除く）
PLATE_SOURCE_ENTRY = re.compile(r"(^|/)(?!glass)[^/]*livery[^/]*\.modelbin$", re.IGNORECASE)
# 窓の純正の模様の板のファイル（glassFLivery_a.modelbin 等。GLB の役割 glass）。ページは Stripes の結び付きで見分け、
# 原本の材質が car_livery の記録があれば模様を描く（viewer.js の isGlassLiverySheetMesh）
GLASS_SHEET_SOURCE_ENTRY = re.compile(r"(^|/)glass[^/]*livery[^/]*\.modelbin$", re.IGNORECASE)
FACTORY_LIVERY_TEXTURE_PARAMETER = "BaseColorAlphaTexture_Texture"
# 純正の模様の板の、別の透明度の画像（Alpha_Texture。車の ZIP の Textures/Symbols/Swatches/*_OPAC_*.swatchbin 等、
# BC4 の 1 チャンネル）。car_livery のシェーダーは、色の画像（BaseColorAlphaTexture）と同じ UV（TEXCOORD0）でこれを
# 読み、R × 色の画像の A を板の透明度にする（ShadowDepth・FPlusPlus の PSO で、t16 の .x と t17 の .w を掛けて 0.5 で
# 切っている。2026-12-22）。4354 Jaguar XJ-S Forza Edition は色の画像（BC7）の A がほぼ 255 で、透明度はこの画像に
# だけあるので、読まないと板が四角い黒い塊になっていた。
FACTORY_LIVERY_ALPHA_PARAMETER = "Alpha_Texture"
FACTORY_LIVERY_TEXTURE_MAX_SIZE = 2048


def _export_factory_livery_png(reader: _TextureReader, game_ref: str, output_dir: Path | None,
                               alpha_ref: str | None = None, color_hex: str | None = None) -> str | None:
    """純正の模様の画像を透明度つきの PNG で書き出し、ファイル名を返す。

    名前は、普通の部品の画像（透明度を捨てた PNG・BC7 のまま）と重ならないよう、印を足した SHA-256。
    alpha_ref（別の透明度の画像 Alpha_Texture）が読めれば、その R を色の画像の A に掛ける（シェーダーと同じ）。
    参照があっても ZIP に無い画像（4147 Giulia の *_Alpha_*.swatchbin 等）は、今までどおり色の画像の A だけにする。
    color_hex（sRGB の #rrggbb..）を渡すと、色は画像でなくその一色にする（BaseColorTextureSwitchBool＝偽の板。
    シェーダーは色だけを BaseColorColorParam に替え、透明度は画像の A × Alpha_Texture の R のまま）。
    """
    if output_dir is None:
        return None
    from .fh6_swatch import decode_swatch_image

    data = reader.read(game_ref)
    if data is None:
        return None
    alpha_data = reader.read(alpha_ref) if alpha_ref else None
    if alpha_data is None and color_hex is None:
        name = hashlib.sha256(b"lo4fh6-factory-livery-rgba\0" + decode_revision(data) + data).hexdigest() + ".png"
    else:
        # 透明度の画像・一色の指定を含む物は、別の印で名前を作る（今までの画像と重ならない）
        name = hashlib.sha256(b"lo4fh6-factory-livery-rgba-opacity\0" + decode_revision(data, alpha_data) + data
                              + b"|" + (alpha_data or b"") + b"|" + (color_hex or "").encode("ascii")
                              ).hexdigest() + ".png"
    target = output_dir / name
    with _target_lock(target):
        if target.is_file():
            return name
        image, _meta = decode_swatch_image(data, mode="RGBA")
        if image is None:
            return None
        if alpha_data is not None:
            image = _apply_factory_livery_opacity(image, alpha_data)
        if color_hex is not None:
            from PIL import Image
            image = image.convert("RGBA")
            flat = Image.new("RGBA", image.size, tuple(int(color_hex[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
            flat.putalpha(image.getchannel("A"))
            image = flat
        if max(image.size) > FACTORY_LIVERY_TEXTURE_MAX_SIZE:
            from PIL import Image
            scale = FACTORY_LIVERY_TEXTURE_MAX_SIZE / max(image.size)
            image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                                 Image.LANCZOS)
        output_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".png.tmp")
        image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
        temporary.replace(target)
        return name


def _factory_livery_png_opaque(path: Path) -> bool:
    """書き出した板の画像が、全面で不透明か（2026-12-26）。

    模様だけの板（ロゴ等）は透明な所がある。全面が不透明なのは、板そのものが部品の表面の物（4313 の後ろのウイング
    wing_a の板。4×4 の白一色）や地の帯で、ページは塗る場所に結び付かない物を普通の部品として描く。
    """
    from PIL import Image
    try:
        with Image.open(path) as image:
            return image.mode == "RGB" or (image.mode == "RGBA" and image.getchannel("A").getextrema()[0] == 255)
    except OSError:
        return False


def _apply_factory_livery_opacity(image, alpha_data: bytes):
    """色の画像（RGBA）の A に、別の透明度の画像の R を掛けた画像を返す。読めなければ元の画像のまま。

    大きさが違えば、小さい方を大きい方に合わせる（シェーダーは同じ UV で読むので、伸ばして重ねるのと同じ）。
    色の画像が一色の小さな画像（flat_texture_*、4×4 等）で、形が透明度の画像にだけある板（POR_65_911Desert_85 等）でも、
    形がつぶれない。大きすぎる物は呼び出し元で FACTORY_LIVERY_TEXTURE_MAX_SIZE に縮める。
    """
    from PIL import Image, ImageChops

    from .fh6_swatch import decode_swatch_image

    opacity, _meta = decode_swatch_image(alpha_data, mode="RGBA")
    if opacity is None:
        return image
    coverage = opacity.getchannel("R")
    image = image.convert("RGBA")
    size = (max(image.width, coverage.width), max(image.height, coverage.height))
    if image.size != size:
        image = image.resize(size, Image.BILINEAR)
    if coverage.size != size:
        coverage = coverage.resize(size, Image.BILINEAR)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), coverage))
    return image


FACTORY_LIVERY_RMAO_PARAMETER = "RoughMetalAO_Texture"
FACTORY_LIVERY_ROUGHNESS_SHIFT = "Roughness_Shift_floatVal"
# car_livery の Roughness_Shift の既定（ShaderBin。livery_sticker の親は上書きしない）
FACTORY_LIVERY_DEFAULT_SHIFT = -0.85


def _rmao_means(reader: _TextureReader | None, game_ref: str) -> tuple[float, float] | None:
    """光り方の画像（RoughMetalAO。R＝粗さ・G＝金属度、色でない値）の R・G の平均（0〜1）。読めなければ None。"""
    if reader is None or not game_ref:
        return None
    key = "rmao-mean:" + game_ref.replace("\\", "/").casefold()
    if key in reader.alpha_means:
        return reader.alpha_means[key]
    found = None
    data = reader.read(game_ref)
    if data is not None:
        try:
            from .fh6_swatch import decode_swatch_image
            image, _meta = decode_swatch_image(data, mode="RGBA")
            if image is not None:
                import numpy as np
                rgba = np.asarray(image, dtype=np.float64).reshape(-1, 4)
                found = (float(rgba[:, 0].mean() / 255.0), float(rgba[:, 1].mean() / 255.0))
        except Exception:  # noqa: BLE001  読めない画像は使わない（艶を推測しない）
            found = None
    reader.alpha_means[key] = found
    return found


def _factory_livery_surface(runtime: dict, effective: dict | None, reader: _TextureReader | None) -> dict | None:
    """純正の模様の板（car_livery）の粗さ・金属度を、シェーダーの式で求める（2026-12-22）。

    car_livery の PSO（FPlusPlus、dxc で読んだ）は、RoughMetalAO の R を r、Roughness_Shift を s として、
    s > 0 なら 1 − (1 − s)(1 − r)（粗い側へ）、s < 0 なら (1 + s)·r（艶の側へ）、s = 0 なら r を粗さにする。金属度は G。
    上塗りの層（ClearCoat の引数）は無い。光り方の画像の割当は MatI（無ければ親）の物で、既定の
    pg_rmao_default_rmao は R＝0・G＝0（4147 の帯は s＝0.02 で粗さ 0.02、割当も上書きも無い板は s＝−0.85 で 0）。
    画像が読めなければ None（ページは今までの近似のまま）。
    """
    textures = {row.get("parameter_name"): str(row.get("path"))
                for row in runtime.get("material_texture_bindings") or [] if row.get("path")}
    rmao_ref = textures.get(FACTORY_LIVERY_RMAO_PARAMETER, "")
    if rmao_ref:
        means = _rmao_means(reader, rmao_ref)
        if means is None:
            return None
    else:
        means = (0.0, 0.0)
    shift = (effective or {}).get(FACTORY_LIVERY_ROUGHNESS_SHIFT, {}).get("value") if effective else None
    if not isinstance(shift, (int, float)) or isinstance(shift, bool):
        shift = FACTORY_LIVERY_DEFAULT_SHIFT
    shift = max(-1.0, min(1.0, float(shift)))
    rough, metal = means
    if shift > 0:
        roughness = 1.0 - (1.0 - shift) * (1.0 - rough)
    elif shift < 0:
        roughness = (1.0 + shift) * rough
    else:
        roughness = rough
    return {"roughness": round(max(0.0, min(1.0, roughness)), 4), "metalness": round(max(0.0, min(1.0, metal)), 4),
            "roughness_shift": round(shift, 4), "rmao_texture": rmao_ref or None}


def _factory_livery_record(runtime: dict, reader: _TextureReader, entry: str, material_id: int, mati_sha: str,
                           texture_output_dir: Path | None, effective: dict | None = None) -> tuple[dict | None, str]:
    """純正の模様の板の記録：模様の画像（色と透明度）を、UV の CH1（GLB の TEXCOORD_0）でそのまま貼る。

    見せるかどうかはペイントごとに決まる（描画の契約 factory_livery_stickers）。ここは車種ごとの画像の情報だけ。
    effective（MatI・親・シェーダーの既定を重ねた値）で BaseColorTextureSwitchBool が偽なら、色は画像でなく
    BaseColorColorParam の一色にする（2026-12-22。POR_65_911Desert_85 の「Desert Flyer」・SUB_ForesterSTI_05 の
    赤いバッジ等は、色の画像が白一色で、形は Alpha_Texture にだけある）。
    """
    textures = {row.get("parameter_name"): str(row.get("path"))
                for row in runtime.get("material_texture_bindings") or [] if row.get("path")}
    texture_ref = textures.get(FACTORY_LIVERY_TEXTURE_PARAMETER)
    if not texture_ref:
        return None, "factory-livery-texture-missing"
    # 別の透明度の画像（Alpha_Texture）があれば、その R を色の画像の A に掛けて書き出す（2026-12-22。4354 の黒い塊）
    alpha_ref = textures.get(FACTORY_LIVERY_ALPHA_PARAMETER)
    color_hex = None
    if effective is not None and (effective.get("BaseColorTextureSwitchBool") or {}).get("value") is False:
        color = _parameter_rgb(effective, "BaseColorColorParam")
        if color is not None:
            color_hex = _hex_from_linear(color)
    texture_file = _export_factory_livery_png(reader, texture_ref, texture_output_dir, alpha_ref, color_hex)
    if not texture_file:
        return None, "factory-livery-texture-unavailable"
    record = {
        "color_origin": ORIGIN,
        "surface": "factory_livery",
        "emissive": False,
        "shader_family": FACTORY_LIVERY_FAMILY,
        "material_path": str(runtime.get("resolved_material_path") or ""),
        "source_material_instance_sha256": mati_sha,
        "source_modelbin": entry,
        "source_material_id": material_id,
        "rgba_hex": "#ffffffff",
        "method": "factory-livery-sticker-texture",
        "texture": {"file": texture_file, "uv_channel": 0, "repeat": [1.0, 1.0],
                    "tint_rgba_hex": "#ffffffff", "alpha": True},
        "base_color_texture": texture_ref,
    }
    if texture_output_dir is not None and _factory_livery_png_opaque(texture_output_dir / texture_file):
        record["texture"]["opaque"] = True
    if alpha_ref:
        record["alpha_texture"] = alpha_ref
    if color_hex is not None:
        record["base_color_hex"] = color_hex
    surface = _factory_livery_surface(runtime, effective, reader)
    if surface is not None:
        record["factory_livery_surface"] = surface
    return record, ""


def _factory_livery_color_record(runtime: dict, effective: dict, entry: str, material_id: int,
                                 mati_sha: str, reader: _TextureReader | None = None) -> tuple[dict | None, str]:
    """画像の割当が無い純正の模様の板で、MatI の値が一色に塗る指定の物の記録（2026-12-22）。

    car_livery のシェーダーは、BaseColorTextureSwitchBool が偽なら地の色を画像でなく BaseColorColorParam（線形）に
    する。4147 Giulia GTAm のボンネット・屋根・トランク・前後のバンパーの三色の帯（hoodLivery_a 等の材質
    Green・Red・White、Stripes に結び付く）は、どれも親が livery_sticker で、MatI の上書きは
    BaseColorColorParam・BaseColorTextureSwitchBool＝偽・Roughness_Shift だけ。画像の割当が無いので、今までは
    記録を作らず、帯が出ていなかった。印が偽でない（既定の真）なら、今までどおり記録を作らない。
    """
    switch = (effective.get("BaseColorTextureSwitchBool") or {}).get("value")
    if switch is not False:
        return None, "factory-livery-texture-missing"
    color = _parameter_rgb(effective, "BaseColorColorParam")
    if color is None:
        return None, "factory-livery-color-missing"
    record = {
        "color_origin": ORIGIN,
        "surface": "factory_livery",
        "emissive": False,
        "shader_family": FACTORY_LIVERY_FAMILY,
        "material_path": str(runtime.get("resolved_material_path") or ""),
        "source_material_instance_sha256": mati_sha,
        "source_modelbin": entry,
        "source_material_id": material_id,
        "rgba_hex": _hex_from_linear(color),
        "method": "factory-livery-sticker-color",
    }
    surface = _factory_livery_surface(runtime, effective, reader)
    if surface is not None:
        record["factory_livery_surface"] = surface
    return record, ""


LABEL_TEXTURE_MAX_SIZE = 1024
# ラベルの記号は、PNG にせず、元の 2 枚（色の画像と透明度の画像）をゲームの形のまま Viewer へ渡し、Viewer の GPU で
# 1 回だけ合わせる（2026-11-21、FH6 に近づける案 ① の続き。全ペイントの撮影で 2,584 枚・227 MB の PNG だった）。
# 名前は入力の SHA-256 と .label で、ファイルは書かない（サーバーが原本から読む）。合わせ方は PNG と同じ
# （compose_label_image）。どちらかがゲームの形のまま渡せないときだけ、今までどおり PNG を書く。
LABEL_PASSTHROUGH_SUFFIX = ".label"


def _label_key(base_data: bytes | None, alpha_data: bytes | None, override_linear: list[float] | None) -> str:
    key = hashlib.sha256(decode_revision(base_data, alpha_data))
    for part in (base_data or b"", b"|", alpha_data or b"", b"|", repr(override_linear).encode("ascii")):
        key.update(part)
    return key.hexdigest()


def label_size(sizes: list[tuple[int, int]]) -> tuple[int, int]:
    """ラベルの出来上がりの大きさ（2 枚の大きい方。LABEL_TEXTURE_MAX_SIZE を超えれば縦横比を保って縮める）。"""
    width, height = max(s[0] for s in sizes), max(s[1] for s in sizes)
    if max(width, height) > LABEL_TEXTURE_MAX_SIZE:
        scale = LABEL_TEXTURE_MAX_SIZE / max(width, height)
        width, height = max(1, round(width * scale)), max(1, round(height * scale))
    return width, height


def label_override_srgb8(override_linear: list[float] | None) -> list[int] | None:
    """上書きの色（線形）の sRGB の 8 ビットの値。無ければ None。"""
    if override_linear is None:
        return None
    return [round(_linear_to_srgb(min(1.0, max(0.0, float(v)))) * 255) for v in override_linear[:3]]


def compose_label_image(base_data: bytes | None, alpha_data: bytes | None, override_srgb8: list[int] | None):
    """ラベルの記号の RGBA の画像（PIL。最大1024px）。読めなければ None。

    色：上書きの色（BaseColor_OverrideColorParam の sRGB の 8 ビット）があればその色、無ければ BaseColorAlpha_Texture の色。
    透明度：BaseColorAlpha_Texture の α × Alpha_Texture（1チャンネル）。どちらかが無ければ有る方だけを使う。
    """
    from PIL import Image

    from .fh6_swatch import decode_swatch_image

    base = decode_swatch_image(base_data, mode="RGBA")[0] if base_data is not None else None
    alpha = decode_swatch_image(alpha_data)[0] if alpha_data is not None else None
    if base is None and alpha is None:
        return None
    width, height = label_size([image.size for image in (base, alpha) if image is not None])
    base = (base.convert("RGBA").resize((width, height), Image.LANCZOS) if base is not None
            else Image.new("RGBA", (width, height), (255, 255, 255, 255)))
    red, green, blue, base_alpha = base.split()
    if override_srgb8 is not None:
        red, green, blue = (Image.new("L", (width, height), int(value)) for value in override_srgb8[:3])
    if alpha is not None:
        mask = alpha.convert("RGB").split()[0].resize((width, height), Image.LANCZOS)
        from PIL import ImageChops
        base_alpha = ImageChops.multiply(base_alpha, mask)
    return Image.merge("RGBA", (red, green, blue, base_alpha))


def _export_label_texture_png(reader: _TextureReader, base_ref: str | None, alpha_ref: str | None,
                              override_linear: list[float] | None, output_dir: Path | None) -> str | None:
    """ラベルの記号を RGBA の PNG（最大1024px）で書き出し、ファイル名（入力の SHA256）を返す
    （元の 2 枚のどちらかがゲームの形のまま渡せないとき。合わせ方は compose_label_image）。"""
    if output_dir is None or (base_ref is None and alpha_ref is None):
        return None
    base_data = reader.read(base_ref) if base_ref else None
    alpha_data = reader.read(alpha_ref) if alpha_ref else None
    if base_data is None and alpha_data is None:
        return None
    name = _label_key(base_data, alpha_data, override_linear) + ".png"
    target = output_dir / name
    with _target_lock(target):
        if target.is_file():
            return name
        image = compose_label_image(base_data, alpha_data, label_override_srgb8(override_linear))
        if image is None:
            return None
        output_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".png.tmp")
        image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
        temporary.replace(target)
        return name


# 交通の車の文字・エンブレムのシェーダー（2026-12-22）。cars/_library/shaders/traffic.zip の中に
# <系統>/<系統>.shaderbin と .shaderbin.xml がまとまっている（ふつうの部品のように系統ごとの ZIP ではない）。
# - car_traffic_detail_alphamaskgloss：色は ColorColorParam、形は AlphaMaskTexture（1 チャンネル。R を使う）。
#   例：MIT_GalantVR4_Traffic_92 の扉の下の「2.0i DOHC 16V INTERCOOLER TURBO 4WS」（色 0.913 の白）。
# - car_traffic_detail_diffalphamaskgloss：色と形は DiffuseTexture（RGBA）。例：同じ車の後ろの窓の「Galant」。
# - car_traffic_detail_diffalphaglossnorm：色は DiffuseTexture、形は NormalAlphaTexture の A。例：トランクの「GALANT」。
#   色の画像が黒一色（flatcolor_black）で反射率（F0aVector4）が高いエンブレムは、反射率の色で描く（鏡のような
#   めっきの近似。シェーダーの式は再現しない）。
TRAFFIC_SHADER_ARCHIVE = "traffic.zip"
TRAFFIC_DETAIL_FAMILIES = frozenset((
    "car_traffic_detail_alphamaskgloss", "car_traffic_detail_diffalphamaskgloss",
    "car_traffic_detail_diffalphaglossnorm"))
_TRAFFIC_SHADER_MEMO: dict = {}


def _traffic_shader_parameters(content_root: Path, family: str) -> tuple[dict[str, str], dict]:
    """traffic.zip の系統のシェーダーの、引数の名前（CRC32 の 16 進 → 名前）と DFPR の既定の値（名前 → 値）。"""
    path = Path(content_root) / "media" / "cars" / "_library" / "shaders" / TRAFFIC_SHADER_ARCHIVE
    try:
        stat = path.stat()
    except OSError:
        return {}, {}
    key = (os.path.normcase(str(path)), stat.st_size, stat.st_mtime_ns, family)
    saved = _TRAFFIC_SHADER_MEMO.get(key)
    if saved is not None:
        return saved
    import zlib
    names: dict[str, str] = {}
    defaults: dict = {}
    try:
        with zipfile.ZipFile(path) as archive:
            index = {name.casefold(): name for name in archive.namelist()}
            xml = index.get(f"{family}/{family}.shaderbin.xml".casefold())
            shader = index.get(f"{family}/{family}.shaderbin".casefold())
            if xml is not None and shader is not None:
                for name in re.findall(r'parametername="([^"]+)"', archive.read(xml).decode("utf-8", "replace")):
                    names[f"{zlib.crc32(name.encode('ascii', 'replace')):08x}"] = name
                dfpr = [b for b in wm._parse_blobs(archive.read(shader))
                        if b.tag == 0x44465052 and (b.major, b.minor) == (2, 1)]
                if len(dfpr) == 1:
                    for row in pmf.decode_dfpr_records(bytes(dfpr[0].data)):
                        name = names.get(row["parameter_crc32"])
                        if name and row["value"] is not None and row["type"] != 6:
                            defaults[name] = row["value"]
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return {}, {}
    if len(_TRAFFIC_SHADER_MEMO) >= 32:
        _TRAFFIC_SHADER_MEMO.pop(next(iter(_TRAFFIC_SHADER_MEMO)))
    _TRAFFIC_SHADER_MEMO[key] = (names, defaults)
    return names, defaults


def _traffic_detail_values(content_root: Path, family: str, runtime: dict, mati_data: bytes,
                           vehicle_archive: Path) -> dict:
    """交通の車の文字の材質の値（ShaderBin の既定 → 親の MaterialBin の MTPR → MatI の MTPR の順に重ねる）。"""
    names, defaults = _traffic_shader_parameters(content_root, family)
    values = dict(defaults)
    try:
        base_data, _ = _material_source(content_root, str(runtime.get("resolved_material_path") or ""), vehicle_archive)
    except Exception:  # noqa: BLE001  親の材質が読めなければ MatI だけを重ねる
        base_data = None
    for blob in (_mtpr_blobs(base_data) if base_data else []) + _mtpr_blobs(mati_data):
        for row in _read_parameters_tolerant(blob):
            name = names.get(row.get("parameter_crc32"))
            if name and row.get("type") != 6 and row.get("value") is not None:
                values[name] = row["value"]
    return values


def compose_traffic_detail_image(color_data: bytes | None, mask_data: bytes | None, mask_channel: str,
                                 override_srgb8: list[int] | None):
    """交通の車の文字の RGBA の画像（PIL。最大 LABEL_TEXTURE_MAX_SIZE）。読めなければ None。

    色：override_srgb8 があればその色、無ければ color_data の画像の色。
    透明度：color_data の画像の α × mask_data の画像の mask_channel（"R" か "A"）。片方が無ければ有る方だけ。
    """
    from PIL import Image, ImageChops

    from .fh6_swatch import decode_swatch_image

    color = decode_swatch_image(color_data, mode="RGBA")[0] if color_data is not None else None
    mask = decode_swatch_image(mask_data, mode="RGBA")[0] if mask_data is not None else None
    if color is None and mask is None:
        return None
    width, height = label_size([image.size for image in (color, mask) if image is not None])
    color = (color.convert("RGBA").resize((width, height), Image.LANCZOS) if color is not None
             else Image.new("RGBA", (width, height), (255, 255, 255, 255)))
    red, green, blue, alpha = color.split()
    if override_srgb8 is not None:
        red, green, blue = (Image.new("L", (width, height), int(value)) for value in override_srgb8[:3])
    if mask is not None:
        shape = mask.convert("RGBA").getchannel(mask_channel).resize((width, height), Image.LANCZOS)
        alpha = ImageChops.multiply(alpha, shape)
    return Image.merge("RGBA", (red, green, blue, alpha))


def _export_traffic_detail_png(reader: _TextureReader, color_ref: str | None, mask_ref: str | None,
                               mask_channel: str, override_linear: list[float] | None,
                               output_dir: Path | None) -> str | None:
    """交通の車の文字を RGBA の PNG で書き出し、ファイル名（入力の SHA-256）を返す。"""
    if output_dir is None or (color_ref is None and mask_ref is None):
        return None
    color_data = reader.read(color_ref) if color_ref else None
    mask_data = reader.read(mask_ref) if mask_ref else None
    if color_data is None and mask_data is None:
        return None
    digest = hashlib.sha256(b"lo4fh6-traffic-detail\0" + mask_channel.encode("ascii") + b"\0"
                            + _label_key(color_data, mask_data, override_linear).encode("ascii"))
    name = digest.hexdigest() + ".png"
    target = output_dir / name
    with _target_lock(target):
        if target.is_file():
            return name
        image = compose_traffic_detail_image(color_data, mask_data, mask_channel, label_override_srgb8(override_linear))
        if image is None:
            return None
        output_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".png.tmp")
        image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
        temporary.replace(target)
        return name


def _traffic_detail_record(record: dict, family: str, runtime: dict, values: dict, reader: _TextureReader,
                           texture_output_dir: Path | None) -> tuple[dict | None, str]:
    """交通の車の文字・エンブレムの記録（色・透明度つきの画像。UV は CH1＝GLB の TEXCOORD_0）。"""
    textures = {row.get("parameter_name"): str(row.get("path"))
                for row in runtime.get("material_texture_bindings") or [] if row.get("path")}

    def rgb(name: str) -> list[float] | None:
        value = values.get(name)
        if isinstance(value, list) and len(value) >= 3 and all(isinstance(v, (int, float)) for v in value[:3]):
            return [max(0.0, float(v)) for v in value[:3]]
        return None

    override = None
    if family == "car_traffic_detail_alphamaskgloss":
        color_ref, mask_ref, channel = None, textures.get("AlphaMaskTexture"), "R"
        override = rgb("ColorColorParam")
        if override is None or mask_ref is None:
            return None, "traffic-detail-inputs-missing"
    elif family == "car_traffic_detail_diffalphamaskgloss":
        color_ref, mask_ref, channel = textures.get("DiffuseTexture"), None, "A"
        if color_ref is None:
            return None, "traffic-detail-inputs-missing"
    else:
        color_ref, mask_ref, channel = textures.get("DiffuseTexture"), textures.get("NormalAlphaTexture"), "A"
        if color_ref is None:
            return None, "traffic-detail-inputs-missing"
        mean = _texture_mean_linear(reader, color_ref)
        reflectance = rgb("F0aVector4")
        if mean is not None and max(mean) < 0.02 and reflectance is not None and max(reflectance) >= 0.2:
            override = reflectance
            record["approximation"] = "traffic-emblem-reflectance-as-color"
    try:
        file = _export_traffic_detail_png(reader, color_ref, mask_ref, channel, override, texture_output_dir)
    except (OSError, ValueError, KeyError):
        file = None
    if override is not None:
        color = override
    else:
        mean = _texture_mean_linear(reader, color_ref) if color_ref else None
        color = mean or [1.0, 1.0, 1.0]
    record.update({"rgba_hex": _hex_from_linear(color), "method": "traffic-detail-texture-alpha"})
    if file:
        record["texture"] = {"file": file, "uv_channel": 0, "repeat": [1.0, 1.0], "tint_rgba_hex": "#ffffffff",
                             "alpha": True}
    else:
        # 画像が作れなければ描かない（文字の板を色の四角で塗らない）
        return None, "traffic-detail-texture-unavailable"
    return record, ""


def _label_passthrough(reader: _TextureReader, base_ref: str | None, alpha_ref: str | None,
                       override_linear: list[float] | None, output_dir: Path | None) -> dict | None:
    """ラベルを元の 2 枚のまま Viewer へ渡すための {file, label}。

    label：出来上がりの大きさ（PNG と同じ決め方）・上書きの色（sRGB の 8 ビット）・各画像（参照・SHA-256・ZIP の中の
    位置・形・大きさ）。どちらかがゲームの形のまま渡せなければ None（呼び出し側が PNG を書く）。
    """
    if output_dir is None or (base_ref is None and alpha_ref is None):
        return None
    datas = {"base": reader.read(base_ref) if base_ref else None,
             "alpha": reader.read(alpha_ref) if alpha_ref else None}
    if datas["base"] is None and datas["alpha"] is None:
        return None
    parts: dict[str, dict] = {}
    for part, ref in (("base", base_ref), ("alpha", alpha_ref)):
        data = datas[part]
        if data is None:
            continue
        surface = passthrough_part_surface(data)
        # 色の画像は BC7・BC1・BC3・RGBA8 だけ（1 チャンネルの BC4・R8 の色の画像は、灰色の sRGB の扱いを PNG と
        # 合わせられないので PNG にする。実原本の 40 台では無かった）
        if surface is None or (part == "base" and surface["format"] in ("bc4", "r8")):
            return None
        entry = {"ref": ref, "sha256": _ref_sha(reader, ref, data), "format": surface["format"],
                 "width": surface["width"], "height": surface["height"]}
        location = reader.locate(ref)
        if location is not None:
            entry["location"] = location
        parts[part] = entry
    key = _label_key(datas["base"], datas["alpha"], override_linear)
    width, height = label_size([(entry["width"], entry["height"]) for entry in parts.values()])
    # 以前の版が書いた同じラベルの PNG は、もう使わないので消す（参照する古い解析は作り直される）
    old = output_dir / (key + ".png")
    try:
        if old.is_file() and not old.is_symlink():
            old.unlink()
    except OSError:
        pass
    return {"file": key + LABEL_PASSTHROUGH_SUFFIX,
            "label": {"width": width, "height": height,
                      "override_srgb8": label_override_srgb8(override_linear), "parts": parts}}


def _license_plate_fields(reader: _TextureReader, content_root: Path, family: str, runtime: dict, mati_data: bytes,
                          vehicle_archive: Path, effective: dict, output_dir: Path | None) -> dict:
    """ナンバーの板の原本の画像（license_plate の説明）。地の板は DiffuseATexture を UV0 で、字の板はさらに
    NormalTexture と、CH1MaskTexture の R で形を抜く切り抜き、下の段の字の升の並び（plate_characters）を足す。

    参照は MatI → 親の MaterialBin（_material_source）の MTPR、名前は ShaderBin の名前の表。字の画像が日本の並びで
    ない字の板は、字を選べない（UV0 がどの欄も升 0 を指す）ので画像を貼らない。書き出せなければ空。
    """
    from . import license_plate as lp
    from .material_runtime import decode_material_texture_override
    if output_dir is None:
        return {}
    try:
        names = _shader_parameter_names(content_root, family)
        base_data, _ = _material_source(content_root, str(runtime.get("resolved_material_path") or ""),
                                        vehicle_archive)
        refs = lp.texture_refs(names, [base_data, mati_data], decode_material_texture_override)
    except Exception:  # noqa: BLE001  参照を読めなければ地の色だけ（推測しない）
        return {}
    diffuse = refs.get(lp.DIFFUSE_PARAMETER)
    characters = lp.plate_characters(diffuse) if family == lp.ATLAS_FAMILY else None
    if family == lp.ATLAS_FAMILY and characters is None:
        return {}
    entry = _texture_entry(reader, diffuse, output_dir)
    if entry is None:
        return {}
    fields: dict = {
        "texture": {**entry, "uv_channel": 0, "repeat": [1.0, 1.0], "tint_rgba_hex": "#ffffffff",
                    "source_texture": diffuse, "source_parameter": lp.DIFFUSE_PARAMETER},
        # サーバーが BC7 のまま渡す画像の原本を引く参照（_body_trim_bc7_refs）
        "base_color_texture": diffuse,
        "method": "license-plate-original-textures", "approximation": None,
    }
    # 凹凸（NormalTexture）。字の板の plate_jpn_atlas_nrml は符号なしの BC5 で今までの読み方のまま。地の板の
    # plate_jpn_base_nrml は符号付きの BC5 で、シェーダーと同じ読み方（xy＝2×値−1。license_plate の説明）にする
    # （2026-12-06。以前は符号付きの値をそのまま法線にして、平らな所が 0.53 傾き、地が暗い灰色になったので使わなかった）。
    normal = (_part_png_entry(reader, refs.get(lp.NORMAL_PARAMETER), output_dir, "normal")
              if family == lp.ATLAS_FAMILY else _plate_base_normal_entry(reader, refs.get(lp.NORMAL_PARAMETER), output_dir))
    if normal is not None:
        fields["normal_texture"] = {**normal, "uv_channel": 0, "repeat": [1.0, 1.0], "intensity": 1.0}
    if family == lp.ATLAS_FAMILY:
        mask = None
        if (effective.get(lp.MASK_SWITCH) or {}).get("value") is True:
            mask = _mask_entry(reader, refs.get(lp.MASK_PARAMETER), "R", output_dir, require_alpha=True)
        if mask is None:
            # 形を抜けなければ、字の升の地（白）が四角く写るので貼らない
            return {}
        fields.update({
            "alpha_texture": {**mask, "uv_channel": 0, "repeat": [1.0, 1.0], "source_parameter": lp.MASK_PARAMETER},
            "alpha_mode": "cutout", "alpha_mode_parameter": lp.MASK_SWITCH, "alpha_cutoff": 0.5,
            "plate_characters": characters,
        })
    return fields


# 地の板の法線の PNG の長い辺の上限（原本は 512×256。字の凹凸が細かいので部品の画像の 256 より大きくする）
PLATE_NORMAL_MAX_SIZE = 512


def _plate_base_normal_entry(reader: _TextureReader, game_ref: str | None, output_dir: Path | None) -> dict | None:
    """ナンバーの地の板の法線を、シェーダーの読み方（license_plate.shader_normal_from_signed）の PNG にする。

    符号付きの BC5 でなければ、部品の凹凸の法線と同じ書き出し（_part_png_entry）。読めなければ None。
    """
    from . import license_plate as lp
    from .fh6_swatch import decode_swatch_image, swatch_encoding
    if not game_ref or output_dir is None or pmf.is_flat_texture(game_ref):
        return None
    data = reader.read(game_ref)
    if data is None:
        return None
    if swatch_encoding(data) != lp.SIGNED_NORMAL_ENCODING:
        return _part_png_entry(reader, game_ref, output_dir, "normal")
    key = f"lo4fh6-plate-normal-shader-x2m1\0{_ref_sha(reader, game_ref, data)}"
    name = hashlib.sha256(key.encode("ascii")).hexdigest() + ".png"
    target = output_dir / name
    entry = {"file": name, "source_texture": game_ref, "decode": "shader-x2-minus-1"}
    if target.is_file():
        return entry
    image, _meta = decode_swatch_image(data)
    if image is None:
        return None
    from PIL import Image
    image = lp.shader_normal_from_signed(image)
    if max(image.size) > PLATE_NORMAL_MAX_SIZE:
        scale = PLATE_NORMAL_MAX_SIZE / max(image.size)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
    with _target_lock(target):
        if not target.is_file():
            output_dir.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".png.tmp")
            image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
            temporary.replace(target)
    return entry


def _parameter_rgb(effective: dict, name: str) -> list[float] | None:
    value = (effective.get(name) or {}).get("value")
    if isinstance(value, list) and len(value) >= 3 and all(isinstance(v, (int, float)) for v in value[:3]):
        return [max(0.0, float(v)) for v in value[:3]]
    return None


def _hex_from_linear(rgb: list[float]) -> str:
    return "#" + "".join(f"{round(_linear_to_srgb(v) * 255):02x}" for v in rgb) + "ff"


def _base_color_texture(runtime: dict) -> str | None:
    for wanted in BASE_COLOR_TEXTURE_PARAMETERS:
        for row in runtime.get("material_texture_bindings") or []:
            if row.get("parameter_name") == wanted and row.get("path"):
                return str(row["path"])
    return None


# 車両ZIPの同じ項目（ModelBin）の解読を、準備の間（shared_archive_reads の中）だけ使い回す（2026-11-19）。
# 部品の色の解析は材質ごとに _resolve を呼び、そのたびに同じ数 MB の ModelBin を読み出して解凍し、解読し直していた
# （1 台で 100〜400 回）。メモリの ZIP（ファイル名の無いもの）は覚えない。


def _member_blobs(archive: zipfile.ZipFile, member: str) -> list:
    """ModelBin の解読。shared_archive_reads の中（準備の間）では、同じ ZIP のファイル・同じ項目の結果を使い回す。

    呼び出し側は結果の一覧から新しい一覧を作るだけで、覚えた一覧を変えない。
    """
    filename = getattr(archive, "filename", None)
    if not (isinstance(filename, str) and filename):
        return wm._parse_blobs(archive.read(member))
    # 展開した中身は、同じ範囲で車体の変換が展開した物を使う（shared_member_bytes。2026-11-23）
    from .material_runtime import shared_member_bytes
    return scoped_memo("modelbin_blobs", (str(Path(filename).absolute()), member),
                       lambda: wm._parse_blobs(shared_member_bytes(filename, member, lambda: archive.read(member))))


_WHEEL_MODELBIN = re.compile(r"(?:.*/)?scene/wheels/(?:[^/]+/)?([a-z0-9_-]+?)_wheel[a-z]{0,2}\.modelbin")


def _wheel_modelbin(reader: _TextureReader, entry: str) -> tuple[zipfile.ZipFile, str] | None:
    """車の ZIP に無いホイールの ModelBin を、ホイールの ZIP（media/cars/_library/scene/wheels/<名前>.zip）から探す。

    名前は ModelBin の名前の _Wheel の前（例：5ZI_5ZRCopse_WheelLF.modelbin → 5ZI_5ZRCopse.zip）。ZIP の中で
    同じ名前の ModelBin が 1 つだけのときに使う。
    """
    folded = entry.replace("\\", "/").casefold()
    match = _WHEEL_MODELBIN.fullmatch(folded)
    if match is None:
        return None
    wheel = reader.wheel_archive(match.group(1))
    if wheel is None:
        return None
    archive, index = wheel
    name = folded.rsplit("/", 1)[-1]
    members = [member for key, member in index.items() if key.rsplit("/", 1)[-1] == name]
    return (archive, members[0]) if len(members) == 1 else None


def _resolve(archive: zipfile.ZipFile, index: dict[str, str], entry: str, material_id: int,
             mati_sha: str, content_root: Path, vehicle_archive: Path,
             reader: _TextureReader,
             shader_defaults: dict | None = None,
             texture_output_dir: Path | None = None,
             override_data: bytes | None = None) -> tuple[dict | None, str]:
    """材質 1 つの記録（_resolve_base）に、部品の材質の値（part_material_fields）を足す。

    override_data は、その材質を Carbin の置き場所で差し替える MaterialBin の Bundle（carbin_overrides_for_glb）。
    """
    shader_defaults = shader_defaults if shader_defaults is not None else {}
    context: dict = {"entry": entry, "material_id": material_id, "mati_sha": mati_sha}
    record, reason = _resolve_base(archive, index, entry, material_id, mati_sha, content_root, vehicle_archive,
                                   reader, shader_defaults, texture_output_dir, context, override_data=override_data)
    if record is not None and override_data is not None:
        record = dict(record, carbin_material_override_sha256=_sha(override_data))
    try:
        return _add_part_material_fields(dict(record) if record is not None else None, reason, context, reader,
                                         content_root, shader_defaults, texture_output_dir)
    except Exception:  # noqa: BLE001  足す値を決められなくても、今までの記録はそのまま使う
        return record, reason


def _label_shader_default_color(content_root: Path, effective: dict, textures: dict, reader: _TextureReader,
                                shader_defaults: dict) -> tuple[list[float], list[float] | None, str | None] | None:
    """色を決められなかったラベルの色を、ShaderBin の既定で決める。(色, 上書きの色, ベースカラーの画像の参照) か None。

    上書きの印・上書きの色・ベースカラーの画像は、MatI・MaterialBin にあればその値、無ければ ShaderBin の既定。
    """
    defaults, default_textures = _shader_defaults_all(content_root, "car_label", shader_defaults)
    switch = (effective.get("BaseColorOverrideSwitchBool") or {}).get("value")
    if not isinstance(switch, bool):
        switch = defaults.get("BaseColorOverrideSwitchBool")
    if switch is True:
        color = _parameter_rgb(effective, "BaseColor_OverrideColorParam")
        if color is None:
            value = defaults.get("BaseColor_OverrideColorParam")
            color = ([float(v) for v in value[:3]] if isinstance(value, list) and len(value) >= 3
                     and all(isinstance(v, (int, float)) for v in value[:3]) else None)
        return (color, color, None) if color is not None else None
    if switch is False:
        base_ref = textures.get("BaseColorAlpha_Texture") or default_textures.get("BaseColorAlpha_Texture")
        means = _texture_rgba_means(reader, base_ref) if base_ref else None
        return (means[0], None, base_ref) if means is not None else None
    return None


# 色を塗る板（car_tinthack。specialcase/tintplanehack。ボンネットの裏の板等）の色の引数（2026-11-29）。
# 画像を持たない材質で、色は ColorColorParam（線形）。ColorListSwitchBool が真なら色の一覧（ColorListColorParam）を掛ける。
TINT_PLANE_FAMILY = "car_tinthack"


def _tint_plane_color(content_root: Path, effective: dict, shader_defaults: dict) -> list[float] | None:
    defaults, _textures = _shader_defaults_all(content_root, TINT_PLANE_FAMILY, shader_defaults)

    def value(name: str):
        found = (effective.get(name) or {}).get("value")
        return found if found is not None else defaults.get(name)

    color = value("ColorColorParam")
    if not (isinstance(color, list) and len(color) >= 3 and all(isinstance(v, (int, float)) for v in color[:3])):
        return None
    rgb = [max(0.0, float(v)) for v in color[:3]]
    tint = value("ColorListColorParam")
    if value("ColorListSwitchBool") is True and isinstance(tint, list) and len(tint) >= 3:
        rgb = [rgb[i] * max(0.0, float(tint[i])) for i in range(3)]
    return rgb


def _resolve_base(archive: zipfile.ZipFile, index: dict[str, str], entry: str, material_id: int,
                  mati_sha: str, content_root: Path, vehicle_archive: Path,
                  reader: _TextureReader,
                  shader_defaults: dict | None = None,
                  texture_output_dir: Path | None = None,
                  context: dict | None = None,
                  override_data: bytes | None = None) -> tuple[dict | None, str]:
    context = context if context is not None else {}
    member = index.get(entry.replace("\\", "/").casefold())
    source_archive = archive
    if member is None:
        wheel = _wheel_modelbin(reader, entry)
        if wheel is None:
            return None, "source-modelbin-not-in-vehicle-archive"
        source_archive, member = wheel
    blobs = [b for b in _member_blobs(source_archive, member)
             if b.tag == 0x4D617449 and b.identifier == material_id]
    if len(blobs) != 1:
        return None, "source-mati-missing-or-ambiguous"
    data = bytes(blobs[0].data)
    if _sha(data) != mati_sha:
        return None, "source-mati-sha-mismatch"
    # Carbin の置き場所の上書き：ModelBin の MatI の値の上に上書きの値を重ねる（親の MaterialBin が同じとき）。
    # 親が違えば上書きの材質だけを使う。外部製品（参照のみ）：参照製品の部品の材質の上書きの重ね方。
    under: list = []
    if override_data is not None:
        if _carbin_override_parent(override_data) == _carbin_override_parent(data):
            under = _mtpr_blobs(data)
        data = override_data
    runtime = inspect_embedded_material_instance_runtime(
        content_root, data, material_label=str(material_id), vehicle_archive=vehicle_archive,
        include_texture_assets=False)
    if not runtime.get("available"):
        return None, "material-runtime-unavailable"
    family = str(runtime.get("shader_family") or "")
    effective = dict(runtime.get("effective_focus") or {})
    context.update({"runtime": runtime, "family": family, "effective": effective, "layered": False})
    try:
        names = _shader_parameter_names(content_root, family)
        base_data, _ = _material_source(
            content_root, str(runtime.get("resolved_material_path") or ""), vehicle_archive)
        blobs = _mtpr_blobs(base_data) + under + _mtpr_blobs(data)
        layered = dict(effective)
        try:
            _layer_overrides(layered, names, blobs)
        except Exception as exc:  # noqa: BLE001
            # Textureの参照範囲、または型12（3成分ベクトル）だけが理由なら、色・数値だけを重ねる読取でやり直す。
            if "scope外" not in str(exc) and "パラメータ型: 12" not in str(exc):
                raise
            layered = dict(effective)
            _layer_overrides_tolerant(layered, names, blobs)
        effective = layered
        context.update({"effective": effective, "layered": True})
    except Exception:  # noqa: BLE001  原本の読取に失敗したら補わない（推測しない）
        if family == FACTORY_LIVERY_FAMILY:
            # 純正の模様の板は、値が重ねられなくても画像の板は今までどおり作る（一色の指定は使わない）
            record, reason = _factory_livery_record(runtime, reader, entry, material_id, mati_sha, texture_output_dir)
            if record is not None or reason != "factory-livery-texture-missing":
                return record, reason
            return None, "material-parameter-layering-failed"
        if not family.startswith(GLASS_FAMILY_PREFIX):
            return None, "material-parameter-layering-failed"
    if family == FACTORY_LIVERY_FAMILY:
        # 画像の板（色の画像の A × Alpha_Texture の R。印が偽なら色は BaseColorColorParam）。画像の割当が無い板は、
        # MatI の値で一色に塗る板かを見る（2026-12-22。_factory_livery_color_record）
        record, reason = _factory_livery_record(runtime, reader, entry, material_id, mati_sha, texture_output_dir,
                                                effective)
        if record is not None or reason != "factory-livery-texture-missing":
            return record, reason
        return _factory_livery_color_record(runtime, effective, entry, material_id, mati_sha, reader)
    if family.startswith(GLASS_FAMILY_PREFIX):
        # ランプのカバー等のガラス（GLBの役割はtrim）。ガラスの色合いは GlassColorColorParam（線形、
        # MatI→親MaterialBin→ShaderBin DFPR）。型12（3成分ベクトル）を読めるようになり取得できた
        # （例：NIS_SilviaKs_94 のテールランプのガラス 0.871,0.003,0.003＝赤、ヘッドランプは白）。
        glass = (effective.get(GLASS_COLOR_PARAMETER) or {}).get("value")
        if glass is None:
            glass = _shader_color_default(content_root, family, GLASS_COLOR_PARAMETER,
                                          shader_defaults if shader_defaults is not None else {})
        glass_hex = None
        if isinstance(glass, list) and len(glass) >= 3 and all(isinstance(v, (int, float)) for v in glass[:3]):
            glass_hex = "#" + "".join(
                f"{round(_linear_to_srgb(max(0.0, float(v))) * 255):02x}" for v in glass[:3]) + "ff"
        return {
            "surface": "glass",
            "color_origin": ORIGIN,
            "shader_family": family,
            "material_path": str(runtime.get("resolved_material_path") or ""),
            "source_material_instance_sha256": mati_sha,
            "source_modelbin": entry,
            "source_material_id": material_id,
            "glass_rgba_hex": glass_hex,
            "glass_color_linear": [float(v) for v in glass[:3]] if glass_hex else None,
            "method": "original-glass-shader-family",
        }, ""
    record = {
        "color_origin": ORIGIN,
        # 発光部（car_standard_emissive等）。ランプの部品ではViewerが従来のレンズ用プロファイルを保つ
        # （テールランプの赤は色付きガラスの色合い＝MTPR型12にあり未解読。発光色は白・暖白）。
        "emissive": family.endswith("_emissive"),
        "shader_family": family,
        "material_path": str(runtime.get("resolved_material_path") or ""),
        "source_material_instance_sha256": mati_sha,
        "source_modelbin": entry,
        "source_material_id": material_id,
    }
    if family.casefold() in TRAFFIC_DETAIL_FAMILIES:
        # 交通の車の文字・エンブレム（2026-12-22。以前は色を解けず no-base-color-tint で、文字が描かれていなかった）
        values = _traffic_detail_values(content_root, family.casefold(), runtime, data, vehicle_archive)
        return _traffic_detail_record(record, family.casefold(), runtime, values, reader, texture_output_dir)
    material_path = str(runtime.get("resolved_material_path") or "").replace("\\", "/").casefold()
    if family in BLACK_SPECIAL_FAMILIES or material_path.endswith(BLACK_SPECIAL_MATERIALS):
        record.update({"rgba_hex": "#000000ff", "method": "special-black-material"})
        return record, ""
    if family == "car_label":
        # 内装の記号・計器の針などのラベル。上書きの色（BaseColorOverrideSwitchBool）があればその色、
        # 無ければベースカラーTextureを透明度で重み付けした平均色。ラベルは透明部分の多い記号なので、
        # 平均の不透明度（Alpha_Texture、無ければベースカラーTextureのα）で半透明に描く。
        override = (effective.get("BaseColorOverrideSwitchBool") or {}).get("value") is True
        textures = {row.get("parameter_name"): str(row.get("path"))
                    for row in runtime.get("material_texture_bindings") or [] if row.get("path")}
        color = _parameter_rgb(effective, "BaseColor_OverrideColorParam") if override else None
        override_color = color  # 原本の上書きの色（Texture の平均で補ったものは含めない）
        base = _texture_rgba_means(reader, textures["BaseColorAlpha_Texture"]) if "BaseColorAlpha_Texture" in textures else None
        alpha = _texture_rgba_means(reader, textures["Alpha_Texture"]) if "Alpha_Texture" in textures else None
        if color is None and base is not None:
            color = base[0]
        if color is None:
            # MatI・MaterialBin に色も色の画像も無いラベル（全件で 147 材質。多くはエンジン等の浮き彫りの金属の記号
            # label_metallic_ch1）は、ShaderBin の既定で決める（2026-11-29）。上書きの印（BaseColorOverrideSwitchBool、
            # 既定は真）が真なら上書きの色（BaseColor_OverrideColorParam、既定は線形 0.578 の灰色）、偽ならベースカラーの
            # 画像の既定（flat_texture_white。白一色）。形は割り当てられた Alpha_Texture（記号の形）で抜く。
            fallback = _label_shader_default_color(content_root, effective, textures, reader,
                                                   shader_defaults if shader_defaults is not None else {})
            if fallback is None:
                return None, "label-color-unavailable"
            color, override_color, base_ref = fallback
            if base_ref:
                textures = {**textures, "BaseColorAlpha_Texture": base_ref}
                base = _texture_rgba_means(reader, base_ref)
            record["label_color_source"] = "shaderbin-dfpr-default"
        # 不透明度：Alpha_Textureの輝度の平均（白一色なら1）× ベースカラーTextureのα平均。
        opacity = 1.0
        if alpha is not None:
            opacity *= sum(alpha[0]) / 3.0 * alpha[1]
        if base is not None:
            opacity *= base[1]
        record.update({"rgba_hex": _hex_from_linear(color), "method": "label-texture-alpha-weighted",
                       "opacity": round(max(0.05, min(1.0, opacity)), 3),
                       "approximation": "label-symbols-averaged"})
        # 記号そのものを貼るための RGBA の Texture（色は上書きの色か BaseColorAlpha、透明度は両 Texture）。
        # 元の 2 枚をゲームの形のまま渡せれば、Viewer の GPU で合わせる（名前は .label、PNG は書かない。2026-11-21）。
        # 渡せなければ、今までどおり合わせた PNG を書く。
        # UV は材質の UVChoice_OnCh1_OffCh2Bool（実原本の全ラベルで真＝CH1＝GLBのTEXCOORD_0）。
        # 平均色と不透明度は従来どおり残し、Texture を読めない場合は Viewer がそれで描く。
        choice = (effective.get("UVChoice_OnCh1_OffCh2Bool") or {}).get("value")
        texture_file, label = None, None
        if isinstance(choice, bool):
            base_ref, alpha_ref = textures.get("BaseColorAlpha_Texture"), textures.get("Alpha_Texture")
            passthrough = _label_passthrough(reader, base_ref, alpha_ref, override_color, texture_output_dir)
            if passthrough is not None:
                texture_file, label = passthrough["file"], passthrough["label"]
            else:
                texture_file = _export_label_texture_png(reader, base_ref, alpha_ref, override_color,
                                                         texture_output_dir)
        if texture_file:
            record["texture"] = {"file": texture_file, "uv_channel": 0 if choice else 1, "repeat": [1.0, 1.0],
                                 "tint_rgba_hex": "#ffffffff", "alpha": True}
            if label is not None:
                record["texture"]["label"] = label
            record["approximation"] = None
        return record, ""
    if family.startswith("car_carbonfiber"):
        # カーボン：織り目の2色（WeaveColorTintA/B、MatI→MaterialBin→DFPR）の平均。織り目は描かない。
        tints = []
        for name in ("WeaveColorTintAColorParam", "WeaveColorTintBColorParam"):
            value = _parameter_rgb(effective, name) or _shader_color_default(
                content_root, family, name, shader_defaults if shader_defaults is not None else {})
            if value:
                tints.append([max(0.0, float(v)) for v in value[:3]])
        if not tints:
            return None, "carbon-weave-color-unavailable"
        mean = [sum(t[c] for t in tints) / len(tints) for c in range(3)]
        record.update({"rgba_hex": _hex_from_linear(mean), "method": "carbon-weave-tint-mean",
                       "approximation": "carbon-weave-not-drawn"})
        return record, ""
    if family == TINT_PLANE_FAMILY:
        color = _tint_plane_color(content_root, effective, shader_defaults if shader_defaults is not None else {})
        if color is not None:
            record.update({"rgba_hex": _hex_from_linear(color), "method": "tint-plane-color"})
            return record, ""
    if family == "car_reflector":
        color = _parameter_rgb(effective, "BaseColorColorParam") or _shader_color_default(
            content_root, family, "BaseColorColorParam", shader_defaults if shader_defaults is not None else {})
        if color:
            record.update({"rgba_hex": _hex_from_linear([max(0.0, float(v)) for v in color[:3]]),
                           "method": "reflector-base-color"})
            return record, ""
        return None, "reflector-color-unavailable"
    if family in LICENSE_PLATE_FAMILIES:
        # ナンバープレートの地の色（RetroDiffuseColorParam、線形）。文字（CH1MaskTextureの型抜き）は描かない。
        retro = (effective.get(PLATE_COLOR_PARAMETER) or {}).get("value")
        if retro is None:
            retro = _shader_color_default(content_root, family, PLATE_COLOR_PARAMETER,
                                          shader_defaults if shader_defaults is not None else {})
        if isinstance(retro, list) and len(retro) >= 3 and all(isinstance(v, (int, float)) for v in retro[:3]):
            rgb = "".join(f"{round(_linear_to_srgb(max(0.0, float(v))) * 255):02x}" for v in retro[:3])
            record.update({"rgba_hex": f"#{rgb}ff", "method": "license-plate-retro-diffuse",
                           "approximation": "plate-characters-not-drawn"})
            # 原本の画像（地の「日本301」・下の段の字）を貼る（2026-11-29）。画像を出せなければ地の色だけのまま。
            record.update(_license_plate_fields(reader, content_root, family, runtime, data, vehicle_archive,
                                                effective, texture_output_dir))
            return record, ""
        return None, "license-plate-color-unavailable"
    paint = material_defined_paint_color(effective, family)
    if paint.get("available") and paint.get("rgba_hex"):
        record.update({"rgba_hex": str(paint["rgba_hex"]).lower(), "method": "material-paint-color"})
        return record, ""
    tint = (effective.get(TINT_PARAMETER) or {}).get("value")
    tint_source = "material-instance-or-materialbin"
    if tint is None and _base_color_texture(runtime):
        # MatI・親MaterialBinに色合いが無い場合は、ShaderBin DFPRの既定値（MatI→MaterialBin→DFPR）。
        tint = _shader_color_default(content_root, family, TINT_PARAMETER,
                                     shader_defaults if shader_defaults is not None else {})
        tint_source = "shaderbin-dfpr-default"
    if not isinstance(tint, list) or len(tint) < 3 or not all(isinstance(v, (int, float)) for v in tint[:3]):
        return None, "no-base-color-tint"
    # 材質の値（ShaderBin の既定 → MatI・MaterialBin の上書き）。色の明るさの倍率・画像の繰り返し・向きに使う
    defaults, _default_textures = _shader_defaults_all(
        content_root, family, shader_defaults if shader_defaults is not None else {})
    part_values = {**defaults, **{name: item.get("value") for name, item in effective.items()
                                  if isinstance(item, dict)}}
    # 色の明るさ（BaseColor_TintMultiplier_floatVal。car_standard 系。2026-11-29）：色合いに掛ける
    multiplier = pmf.tint_multiplier(part_values, family)
    tint_raw = [float(v) for v in tint[:3]]
    tint = [v * multiplier for v in tint_raw]
    texture_ref = _base_color_texture(runtime)
    mean = None
    if texture_ref:
        try:
            mean = _texture_mean_linear(reader, texture_ref)
        except (OSError, ValueError, KeyError):
            mean = None
    if mean is None:
        return None, "base-color-texture-unavailable"
    linear = [max(0.0, float(tint[i])) * mean[i] for i in range(3)]
    rgb = "".join(f"{round(_linear_to_srgb(v) * 255):02x}" for v in linear)
    # 原本のベースカラーTextureそのものを貼るための情報。UVは材質の UVChoice_OnCh1_OffCh2Bool
    # （CH1＝GLBのTEXCOORD_0、CH2＝TEXCOORD_1。実原本で _ch1 材質のTEXCOORD_0が0〜1の固有UV、
    # 繰り返し材質のTEXCOORD_1がメートル単位の広い範囲であることを確認）。繰り返し回数は
    # OverrideBaseColorTiling_Value が真なら BaseColorTilingOverrideVector2、無ければ car_standard 系は材質の
    # U_Tiling・V_Tiling（MatI→MaterialBin→ShaderBin の既定。2026-11-23）、ほかは 1（pmf.texture_tiling）。
    # 平均色（rgba_hex）は従来どおり残し、Textureを読めない場合はViewerが平均色で描く。
    choice = (effective.get("UVChoice_OnCh1_OffCh2Bool") or {}).get("value")
    texture_file = (_export_texture_png(reader, texture_ref, texture_output_dir)
                    if isinstance(choice, bool) and texture_ref else None)
    if texture_file:
        # car_standard の上書きの値は BaseColorAlphaTilingOverrideVector2（pmf.base_color_tiling。2026-11-29）
        repeat = pmf.base_color_tiling(part_values, family)
        record["texture"] = pmf.with_rotation({
            "file": texture_file,
            "uv_channel": 0 if choice else 1,
            "repeat": repeat,
            "tint_rgba_hex": "#" + "".join(
                f"{round(_linear_to_srgb(min(1.0, max(0.0, float(tint[i])))) * 255):02x}" for i in range(3)) + "ff",
        }, pmf.uv_rotation_degrees(part_values, family))
        if texture_file.endswith(BC7_PASSTHROUGH_SUFFIX):
            # BC7 のまま渡す画像の、ゲームの ZIP の中の位置（サーバーが直接読む。名前の SHA-256 で確かめる）
            location = reader.locate(texture_ref)
            if location is not None:
                record["texture"]["source_location"] = location
    record.update({
        "rgba_hex": f"#{rgb}ff",
        "method": "tint-times-base-color-texture-mean",
        "tint_linear": [float(v) for v in tint[:3]],
        "tint_source": tint_source,
        **({"tint_multiplier": multiplier, "tint_linear_before_multiplier": tint_raw} if multiplier != 1.0 else {}),
        "base_color_texture": texture_ref,
        "base_color_texture_mean_linear": [round(v, 6) for v in mean],
    })
    return record, ""


def _shader_defaults_all(content_root: Path, family: str, cache: dict) -> tuple[dict, dict]:
    """原本 ShaderBin の DFPR の既定値を、引数の名前ごとに（数値・色・真偽, 画像の参照）の 2 つの辞書で返す。

    名前は ShaderBin の XML の parametername（CRC32 で引く）。読めなければ空。cache は解析 1 回分の辞書。
    """
    key = ("dfpr-all", family, "")
    if key in cache:
        return cache[key]
    cache[key] = ({}, {})
    # 準備の範囲（shared_archive_reads）の中では、同じ系統の結果を糸どうしで分け合う（糸ごとに ShaderBin の ZIP を
    # 開いて読み直していた。2026-11-28）。受け取った辞書は、呼び出し側が写してから使う（書き換えない）。
    cache[key] = scoped_memo("body-trim-shader-defaults", (str(content_root), family),
                             lambda: _shader_defaults_all_uncached(content_root, family))
    return cache[key]


def _shader_dfpr_raw(content_root: Path, family: str) -> bytes | None:
    """原本 ShaderBin（cars/_library/shaders/<系統>.zip）の DFPR（2.1）の中身。無い・1 つに決まらなければ None。

    準備の範囲（shared_archive_reads）の中では、同じ系統の答えを覚えて糸どうしで分け合う（引数の名前ごと・糸ごとに
    ZIP を開いて読み直していた。2026-11-28）。
    """
    def read() -> bytes | None:
        shaders = content_root / "media" / "cars" / "_library" / "shaders" / (family + ".zip")
        if not family or not _scoped_is_file(shaders):
            return None

        def from_archive() -> bytes | None:
            with zipfile.ZipFile(shaders) as archive:
                members = [n for n in archive.namelist() if n.casefold().endswith(".shaderbin")]
                if len(members) != 1:
                    return None
                shader = archive.read(members[0])
            dfpr = [b for b in wm._parse_blobs(shader) if b.tag == 0x44465052 and (b.major, b.minor) == (2, 1)]
            return bytes(dfpr[0].data) if len(dfpr) == 1 else None
        # 同じ ZIP（場所・大きさ・更新日時）の答えは、プロセスの中で車をまたいで使い回す（2026-11-28）
        return remembered_shader_zip_value(shaders, "dfpr-2.1", from_archive)

    return scoped_memo("body-trim-shader-dfpr", (str(content_root), family), read)


def _shader_defaults_all_uncached(content_root: Path, family: str) -> tuple[dict, dict]:
    raw = _shader_dfpr_raw(content_root, family)
    if raw is None:
        return {}, {}
    try:
        rows = pmf.decode_dfpr_records(raw)
    except ValueError:
        return {}, {}
    names = _shader_parameter_names(content_root, family)
    parameters: dict = {}
    textures: dict = {}
    for row in rows:
        name = names.get(row["parameter_crc32"])
        if not name or row["value"] is None:
            continue
        if row["type"] == 6:
            if row["value"]:
                textures[name] = row["value"]
        else:
            parameters[name] = row["value"]
    return parameters, textures


MASK_TEXTURE_MAX_SIZE = 1024
# 部品の材質の画像（法線・光り方の模様・切り抜き・織り目）を、PNG に書き出さず BC のまま Viewer の GPU へ渡す
# （2026-11-23。swatch_passthrough）。記録の file は「名前.swatch」（ディスクには無い）、swatch に原本の記録。
# 渡せない形（符号つき等）の画像は今までどおり PNG を書き出す。
PART_SWATCH_PASSTHROUGH = True
SWATCH_SUFFIX = ".swatch"


def _swatch_part_entry(reader: _TextureReader, refs: list[tuple[str, bytes]], kind: str, name: str,
                       max_size: int) -> dict | None:
    """BC のまま渡せるなら {file: 名前.swatch, swatch: 記録}。渡せなければ None。refs は (参照, 原本) の 1〜2 個。"""
    from . import swatch_passthrough
    if not PART_SWATCH_PASSTHROUGH:
        return None
    sources = []
    for game_ref, data in refs:
        entry = swatch_passthrough.source_entry(data, game_ref, reader.locate(game_ref),
                                                _ref_sha(reader, game_ref, data))
        if entry is None:
            return None
        sources.append(entry)
    return {"file": name + SWATCH_SUFFIX, "swatch": swatch_passthrough.descriptor(kind, sources, max_size)}


def _decoded_channel(reader: _TextureReader, game_ref: str, channel: str) -> tuple[str, dict] | None:
    """画像の 1 チャンネルの復号（pmf.decode_texture_channel）。(元のバイト列の SHA-256, 結果) か None。読む度に覚える。"""
    key = (game_ref.replace("\\", "/").casefold(), channel)
    # 覚えを見るのも鍵の中で行う（求めている途中の「まだ無い」の印を、ほかの糸が答えとして読まないように）
    with _working(reader, "channel", key):
        if key in reader.channels:
            return reader.channels[key]
        reader.channels[key] = None
        data = reader.read(game_ref)
        if data is None:
            return None
        decoded = pmf.decode_texture_channel(data, channel)
        if decoded is not None:
            reader.channels[key] = (_ref_sha(reader, game_ref, data), decoded)
        return reader.channels[key]


def _channel_facts(reader: _TextureReader, game_ref: str, channel: str) -> tuple[str, int | None] | None:
    """画像の 1 チャンネルの (元のバイト列の SHA-256, 最小の値)。読めない・そのチャンネルが無ければ None。

    _decoded_channel と channel_summary を合わせたもの（2026-11-28）。自前の部品があれば、復号しながら部品で数える
    （画素を Python に渡さず、覚えもしない。整数の値なので同じ）。部品が扱わない画像は今までの処理で求める。
    """
    facts = getattr(reader, "channel_facts", None)
    key = (game_ref.replace("\\", "/").casefold(), channel)
    if facts is not None and key in facts:
        return facts[key]
    with _working(reader, "channel-facts", key):
        if facts is not None and key in facts:
            return facts[key]
        value = _channel_facts_uncached(reader, game_ref, channel)
        if facts is not None:
            facts[key] = value
        return value


def _channel_facts_uncached(reader: _TextureReader, game_ref: str, channel: str) -> tuple[str, int | None] | None:
    data = reader.read(game_ref)
    if data is None:
        return None
    histogram = _rgba_histogram(reader, game_ref, data) if len(channel) == 1 and channel in "RGBA" else None
    if histogram is None:
        found = _decoded_channel(reader, game_ref, channel)
        if found is None:
            return None
        summary = pmf.channel_summary(found[1]["pixels"])
        return found[0], (int(summary["min"]) if summary else None)
    counts, _width, _height, bands = histogram
    if channel not in bands:
        return None
    start = 256 * bands.index(channel)
    lowest = next((value for value in range(256) if counts[start + value]), None)
    return _ref_sha(reader, game_ref, data), lowest


def _mask_entry(reader: _TextureReader, game_ref: str | None, channel: str, output_dir: Path | None,
                require_alpha: bool) -> dict | None:
    """画像の 1 チャンネル（"R" か "A"）を、灰色の PNG（最大 MASK_TEXTURE_MAX_SIZE）で書き出し {file, channel} を返す。

    名前は元の画像の SHA-256 とチャンネルから作る（ほかの画像と重ならない）。ページはこの PNG の r をマスクとして読む。
    require_alpha なら、透明の部分（pmf.alpha_present）が無い画像は書かずに None。
    """
    if not game_ref or output_dir is None:
        return None
    facts = _channel_facts(reader, game_ref, channel)
    if facts is None:
        return None
    data_sha, lowest = facts
    if require_alpha and not pmf.alpha_present({"min": lowest} if lowest is not None else None):
        return None
    stem = hashlib.sha256(f"lo4fh6-part-mask-{channel}\0{data_sha}".encode("ascii")).hexdigest()
    data = reader.read(game_ref)
    passthrough = _swatch_part_entry(reader, [(game_ref, data)], "mask-" + channel.lower(), stem,
                                     MASK_TEXTURE_MAX_SIZE) if data is not None else None
    if passthrough is not None:
        return dict(passthrough, channel="r", source_channel=channel.lower(), source_texture=game_ref)
    # BC のまま渡せない画像だけ、画素を復号して PNG を書く
    found = _decoded_channel(reader, game_ref, channel)
    if found is None:
        return None
    decoded = found[1]
    name = stem + ".png"
    target = output_dir / name
    with _target_lock(target):
        if not target.is_file():
            output_dir.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".png.tmp")
            temporary.write_bytes(pmf.mask_png_bytes(decoded["width"], decoded["height"], decoded["pixels"],
                                                     MASK_TEXTURE_MAX_SIZE))
            temporary.replace(target)
    return {"file": name, "channel": "r", "source_channel": channel.lower(), "source_texture": game_ref}


PART_TEXTURE_MAX_SIZE = 256


def _part_png_entry(reader: _TextureReader, game_ref: str | None, output_dir: Path | None, kind: str,
                    mask_ref: str | None = None, min_size: int = 0) -> dict | None:
    """ランプの画像（kind＝normal：レンズの溝の法線、emission：光り方の模様）を RGB の PNG（最大 256px）で書き出す。

    名前は元の画像（と形の画像）の SHA-256 と kind から作る（ベースカラーの書き出しと重ならない）。法線は BC5 の XY から
    Z を作り直した RGB（decode_swatch_image）。mask_ref を渡すと、その画像の R を模様の色に掛けた 1 枚にする。
    一様の画像（flat_texture 等）・読めない画像・長い辺が min_size 未満の画像は None。部品の凹凸の法線
    （kind＝normal、2026-11-23）にも使う。
    """
    if not game_ref or output_dir is None or pmf.is_flat_texture(game_ref):
        return None
    from .fh6_swatch import decode_swatch_image, read_swatch_surface
    data = reader.read(game_ref)
    if data is None:
        return None
    if min_size:
        # 幅・高さだけが要る。自前の部品があれば見出しだけを読む（read_swatch_surface は画素も写す。2026-11-28）
        from . import native_swatch
        size = native_swatch.size(data)
        if size is None:
            try:
                surface = read_swatch_surface(data)
            except (ValueError, KeyError, struct.error):
                return None
            size = (int(surface.get("width") or 0), int(surface.get("height") or 0))
        if max(size) < min_size:
            return None
    mask_data = reader.read(mask_ref) if mask_ref and not pmf.is_flat_texture(mask_ref) else None
    key = (f"lo4fh6-part-{kind}\0{_ref_sha(reader, game_ref, data)}"
           + (f"\0{_ref_sha(reader, mask_ref, mask_data)}" if mask_data else ""))
    stem = hashlib.sha256(decode_revision(data, mask_data) + key.encode("ascii")).hexdigest()
    swatch_kind = "normal" if kind == "normal" else ("emission" if mask_data else "rgb")
    passthrough = _swatch_part_entry(reader, [(game_ref, data)] + ([(mask_ref, mask_data)] if mask_data else []),
                                     swatch_kind, stem, PART_TEXTURE_MAX_SIZE)
    if passthrough is not None:
        entry = dict(passthrough, source_texture=game_ref)
        if mask_data:
            entry["source_mask"] = mask_ref
        return entry
    name = stem + ".png"
    target = output_dir / name
    entry = {"file": name, "source_texture": game_ref}
    if mask_data:
        entry["source_mask"] = mask_ref
    if target.is_file():
        return entry
    image, _meta = decode_swatch_image(data)
    if image is None:
        return None
    from PIL import Image, ImageChops
    image = image.convert("RGB")
    if mask_data:
        mask, _mask_meta = decode_swatch_image(mask_data)
        if mask is not None:
            channel = mask.convert("RGB").getchannel("R").resize(image.size, Image.BILINEAR)
            image = ImageChops.multiply(image, Image.merge("RGB", (channel, channel, channel)))
    if max(image.size) > PART_TEXTURE_MAX_SIZE:
        scale = PART_TEXTURE_MAX_SIZE / max(image.size)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                             Image.LANCZOS)
    # 部品の色の解析は糸に分けて求めるので、同じ書き出し先の一時ファイルへ 2 つの糸が同時に書かないよう、
    # ほかの書き出しと同じく書き出し先ごとの鍵の中で書く（先に済んでいれば書かない）
    with _target_lock(target):
        if not target.is_file():
            output_dir.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".png.tmp")
            image.save(temporary, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
            temporary.replace(target)
    return entry


# 部品の光り方の画像（RoughMetalAO_Texture）の長い辺の上限（BC のまま渡す。2026-11-29）
PART_RMAO_MAX_SIZE = 512
# 全面が同じ値かを数で確かめる画像の長い辺の上限。一様の画像（smooth・metal_painted・mirror_finish・flat_texture の
# 既定等）はほとんどが 16〜32px で、これより大きい画像は数えずに画像を渡す（256px の画像を 1 枚ずつ復号して数えると、
# 1 台で 0.1〜0.2 秒かかった。2026-11-29）。
PART_RMAO_UNIFORM_CHECK_MAX = 64


def _rmao_summary(reader: _TextureReader, game_ref: str, data: bytes) -> dict | None:
    """光り方の画像の R・G・B の {min, max, mean}（0〜255）。読めなければ None。

    度数分布は自前の部品（native_swatch.rgba_histogram）で求め、無ければ画素を復号して数える。
    """
    histogram = _rgba_histogram(reader, game_ref, data)
    summary: dict = {}
    if histogram is not None:
        counts, width, height, bands = histogram
        total = max(1, width * height)
        for name in "RGB":
            if name not in bands:
                return None
            start = 256 * bands.index(name)
            row = counts[start:start + 256]
            used = [value for value in range(256) if row[value]]
            if not used:
                return None
            summary[name] = {"min": used[0], "max": used[-1],
                             "mean": round(sum(value * row[value] for value in used) / total, 2)}
        return summary
    for name in "RGB":
        found = _decoded_channel(reader, game_ref, name)
        stats = pmf.channel_summary(found[1]["pixels"]) if found is not None else None
        if stats is None:
            return None
        summary[name] = stats
    return summary


def _rmao_fields(reader: _TextureReader, values: dict, family: str, game_ref: str | None) -> dict:
    """car_standard 系の部品の光り方（pmf.part_rmao_fields）。全面ほぼ同じ小さい画像は値だけ（画像を渡さない）、
    ほかは BC のまま渡す画像の記録（file は「名前.swatch」。PNG は書かない。キャッシュの画像は増えない）。"""
    if not game_ref:
        return {}
    data = reader.read(game_ref)
    if data is None:
        return {}
    from . import native_swatch
    size = native_swatch.size(data)
    if size is None:
        from .fh6_swatch import read_swatch_surface
        try:
            surface = read_swatch_surface(data)
        except (ValueError, KeyError, struct.error):
            return {}
        size = (int(surface.get("width") or 0), int(surface.get("height") or 0))
    if max(size) <= PART_RMAO_UNIFORM_CHECK_MAX:
        summary = _rmao_summary(reader, game_ref, data)
        if summary is None:
            return {}
        if pmf.rmao_uniform_values(summary) is not None:
            return pmf.part_rmao_fields(values, family, summary, None)
    stem = hashlib.sha256(f"lo4fh6-part-rmao\0{_ref_sha(reader, game_ref, data)}".encode("ascii")).hexdigest()
    passthrough = _swatch_part_entry(reader, [(game_ref, data)], "rgba", stem, PART_RMAO_MAX_SIZE)
    # 渡せない形の画像（符号つき等）は使わない（今までどおり役割の光り方）
    return pmf.part_rmao_fields(values, family, None, passthrough) if passthrough is not None else {}


def _texture_entry(reader: _TextureReader, game_ref: str | None, output_dir: Path | None) -> dict | None:
    """ベースカラーの画像を、今の書き出し（_export_texture_png。BC7 はそのまま）で {file[, source_location]} にする。"""
    if not game_ref:
        return None
    texture_file = _export_texture_png(reader, game_ref, output_dir)
    if not texture_file:
        return None
    entry = {"file": texture_file}
    if texture_file.endswith(BC7_PASSTHROUGH_SUFFIX):
        location = reader.locate(game_ref)
        if location is not None:
            entry["source_location"] = location
    return entry


def _add_part_material_fields(record: dict | None, reason: str, context: dict, reader: _TextureReader,
                              content_root: Path, shader_defaults: dict,
                              texture_output_dir: Path | None) -> tuple[dict | None, str]:
    """今までの記録に、部品の材質の値を足す（値・形は変えない）。色を解けなかった材質は、種類の既定値の記録を作る。

    使う値：MatI→親 MaterialBin の上書き（_resolve_base の effective）、無ければ ShaderBin の DFPR の既定値。
    画像：MatI・MaterialBin の割当、無ければ ShaderBin の既定の画像（例：カーボンの WeaveMask_Texture）。
    引数の重ね（MTPR）が読めなかった材質には足さない（既定値だけで決めると上書きを見落とすため）。
    """
    runtime = context.get("runtime")
    if runtime is None or not context.get("layered"):
        return record, reason
    family = str(context.get("family") or "")
    default_values, default_textures = _shader_defaults_all(content_root, family, shader_defaults)
    values = dict(default_values)
    values.update({name: item.get("value") for name, item in (context.get("effective") or {}).items()
                   if isinstance(item, dict)})
    bindings = {str(row.get("parameter_name")): str(row.get("path"))
                for row in runtime.get("material_texture_bindings") or [] if row.get("path")}
    textures = {**default_textures, **bindings}
    material_path = str(runtime.get("resolved_material_path") or "")
    if record is None:
        if reason not in pmf.FAMILY_DEFAULT_REASONS:
            return record, reason
        material_class = pmf.classify_material(family, material_path)
        fields = pmf.family_default_fields(material_class, family, values) if material_class else None
        if fields is None:
            return record, reason
        if family == pmf.PROJECTOR_LENS_FAMILY and fields.get("emission_rgba_hex"):
            # プロジェクターのレンズの光り方の模様（EmissiveCH1_Texture に形 EmissiveMaskCH1_Texture を掛けた 1 枚。
            # 発光部と同じ作り。2026-11-29）
            pattern, mask = textures.get(pmf.EMISSION_TEXTURE_PARAMETER), textures.get(pmf.EMISSION_MASK_PARAMETER)
            if pmf.is_flat_texture(pattern):
                pattern, mask = mask, None
            fields.update(pmf.emission_texture_fields(values, _part_png_entry(
                reader, pattern, texture_output_dir, "emission",
                mask_ref=mask if pmf.emission_mask_usable(values) else None)))
        return {
            **fields,
            "emissive": family.endswith("_emissive"),
            "shader_family": family,
            "material_path": material_path,
            "source_material_instance_sha256": context["mati_sha"],
            "source_modelbin": context["entry"],
            "source_material_id": context["material_id"],
            "method": "material-class-default",
            "unresolved_reason": reason,
        }, ""
    if record.get("surface") == "glass":
        record.update(pmf.glass_fields(values, frozenset(bindings)))
        # レンズの溝（car_glass_detailed の BackNormal_Texture。2026-11-23）
        record.update(pmf.lens_normal_fields(values, _part_png_entry(
            reader, textures.get(pmf.LENS_NORMAL_PARAMETER), texture_output_dir, "normal")))
        return record, reason
    if record.get("surface"):
        return record, reason
    if record.get("emissive") is True:
        record.update(pmf.emission_fields(values))
        # 光り方の模様（EmissiveCH1_Texture に形 EmissiveMaskCH1_Texture の R を掛けた 1 枚。2026-11-23）。
        # 模様の画像が一様なら形の画像を模様として使う。
        pattern, mask = textures.get(pmf.EMISSION_TEXTURE_PARAMETER), textures.get(pmf.EMISSION_MASK_PARAMETER)
        if pmf.is_flat_texture(pattern):
            pattern, mask = mask, None
        record.update(pmf.emission_texture_fields(values, _part_png_entry(
            reader, pattern, texture_output_dir, "emission",
            mask_ref=mask if pmf.emission_mask_usable(values) else None)))
    switch = pmf.alpha_mode_for(values)
    if family == "car_label":
        # ラベルは texture（.label か PNG）が色と透明度を持つ。切り抜きか半透明かの印だけを足す。
        if switch is not None and isinstance(record.get("texture"), dict) and record["texture"].get("alpha"):
            fields = {"alpha_mode": switch[0], "alpha_mode_parameter": switch[1]}
            if switch[0] == "cutout":
                fields["alpha_cutoff"] = pmf.DEFAULT_ALPHA_CUTOFF
            record.update(fields)
    elif switch is not None:
        # 切り抜きの画像：Alpha_Texture（1 チャンネル。R が形。例：TOY_StarletGlanza_96 の横の文字）と、
        # ベースカラーの画像のアルファ（BaseColorAlpha_Texture の A）。透明の部分がある物だけを使う。
        choice = values.get(pmf.UV_CHOICE_PARAMETER)
        uv_channel = 1 if choice is False else 0
        base_repeat = (record.get("texture") or {}).get("repeat") or [1.0, 1.0]
        sources = []
        for parameter, channel, repeat in ((pmf.OPACITY_TEXTURE_PARAMETER, "R", pmf.alpha_tiling(values, family)),
                                           (pmf.BASE_COLOR_ALPHA_PARAMETER, "A", base_repeat)):
            entry = _mask_entry(reader, textures.get(parameter), channel, texture_output_dir, require_alpha=True)
            if entry is not None:
                sources.append({"parameter": parameter, "entry": pmf.with_rotation(
                    dict(entry, uv_channel=uv_channel, repeat=list(repeat)), pmf.uv_rotation_degrees(values, family))})
        record.update(pmf.alpha_fields(values, switch, sources))
    if family.startswith(pmf.CARBON_FAMILY):
        mask = _mask_entry(reader, textures.get(pmf.CARBON_MASK_PARAMETER), "R", texture_output_dir,
                           require_alpha=False)
        # 織り目の法線（模様の凹凸と、糸の向きの光り方の元。2026-11-27）
        normal = _part_png_entry(reader, textures.get(pmf.CARBON_NORMAL_PARAMETER), texture_output_dir, "normal",
                                 min_size=pmf.PART_NORMAL_MIN_SIZE) if mask is not None else None
        record.update(pmf.carbon_weave_fields(values, mask, normal))
    # ペイントのステッカーを重ねる材質の印（MaskedLiveryBool。2026-11-27）
    record.update(pmf.masked_livery_fields(values))
    if family == pmf.BRAKE_ROTOR_FAMILY and "texture" not in record:
        tint = record.get("tint_linear")
        entry = _texture_entry(reader, record.get("base_color_texture"), texture_output_dir)
        if isinstance(tint, list) and len(tint) >= 3:
            record.update(pmf.brake_rotor_texture(values, entry, pmf.linear_to_hex(tint)))
    if family in pmf.STANDARD_UV_FAMILIES:
        # 部品の凹凸（Normal_Texture。網・ハニカムのへこみ、エンブレムの浮き彫り等。2026-11-23）
        record.update(pmf.part_normal_fields(values, family, _part_png_entry(
            reader, textures.get(pmf.PART_NORMAL_PARAMETER), texture_output_dir, "normal",
            min_size=pmf.part_normal_min_size(textures.get(pmf.PART_NORMAL_PARAMETER)))))
        # 部品の光り方の画像（RoughMetalAO_Texture：R＝粗さ・G＝金属度・B＝陰。2026-11-29）
        record.update(_rmao_fields(reader, values, family, textures.get(pmf.PART_RMAO_PARAMETER)))
    return record, reason


def _glb_wanted_materials(document: dict, wanted: dict[str, tuple[str, int]], part_type: str | None = None) -> None:
    """GLB の部品（part_type を渡せばその種類だけ）の原本 MatI の出典を wanted に足す（無い SHA だけ）。"""
    for node in document.get("nodes") or []:
        extras = node.get("extras") or {}
        if part_type is not None and extras.get("lo4fh6_part_type") != part_type:
            continue
        if extras.get("lo4fh6_role") not in TRIM_ROLES:
            continue
        entry = extras.get("lo4fh6_source_entry")
        material_id = extras.get("lo4fh6_original_matI_id")
        sha = extras.get("lo4fh6_original_material_sha256")
        if (isinstance(entry, str) and type(material_id) is int and isinstance(sha, str) and len(sha) == 64):
            wanted.setdefault(sha.lower(), (entry, material_id))


# 塗る場所に結び付かない部品の結び付けの値（16 桁の 0）
UNBOUND_BINDING = re.compile(r"0{16}")


# 部品の色の解析の糸の数と、糸に分ける材質の数の下限（少ない車は 1 つの糸で順に行う。2026-11-23）
BODY_TRIM_WORKERS = 3
BODY_TRIM_PARALLEL_MIN = 24


def _resolve_materials(items: list, content_root: Path, vehicle_archive: Path, output: Path | None,
                       *, workers: int) -> dict[str, tuple[dict | None, str]]:
    """材質ごとの記録（_resolve）を求め、SHA → (記録, 理由) を返す。workers が 2 以上なら、材質を続きの区切りに
    分けて糸ごとに求める。

    - 糸ごとに車の ZIP・読み手（_TextureReader）・シェーダーの既定値の覚えを持ち、範囲の覚え（shared_archive_reads
      の、原本から読んだバイト列・解読の結果）は呼び出し元の範囲と共有する。画像の書き出しは書き出し先ごとの鍵
      （_target_lock）で守る。
    - 1 つの糸で順に行ったときは、最初の例外で止まる。ここでも各糸は自分の区切りの最初の例外で止まり、すべての糸の後、
      元の順で最初の例外を出す（その前の材質はすべて求めてある）。
    """
    if workers <= 1 or len(items) < 2:
        return _resolve_chunk(items, content_root, vehicle_archive, output, None, raise_first=True)
    memos = current_scoped_memos()
    size = (len(items) + workers - 1) // workers
    chunks = [items[i:i + size] for i in range(0, len(items), size)]
    results: list[dict | None] = [None] * len(chunks)
    errors: list[BaseException | None] = [None] * len(chunks)
    shared_memos = memos if memos is not None else {}
    # 読んだ画像・平均・SHA-256 などの覚えは、糸どうしで分け合う（覚える量の上限は全部の糸で 1 つ。2026-11-28）
    shared_work = _SharedTextureWork(_TextureReader.RECENT_LIMIT_BYTES)

    def run(position: int) -> None:
        try:
            results[position] = _resolve_chunk(chunks[position], content_root, vehicle_archive, output, shared_memos,
                                               raise_first=False, shared_work=shared_work)
        except BaseException as exc:  # noqa: BLE001  ZIP が開けないなど。下で同じ例外を出す
            errors[position] = exc

    threads = [threading.Thread(target=run, args=(position,), name=f"lo4fh6-body-trim-{position}", daemon=True)
               for position in range(1, len(chunks))]
    for thread in threads:
        thread.start()
    run(0)
    for thread in threads:
        thread.join()
    merged: dict[str, tuple[dict | None, str]] = {}
    for position, chunk in enumerate(chunks):
        if errors[position] is not None:
            raise errors[position]
        found = results[position] or {}
        for sha, _value in chunk:
            outcome = found.get(sha)
            if outcome is None:
                break  # この区切りは前の材質の例外で止まった（その例外は下で出る）
            if isinstance(outcome, BaseException):
                raise outcome
            merged[sha] = outcome
    return merged


def _resolve_chunk(items: list, content_root: Path, vehicle_archive: Path, output: Path | None, memos: dict | None,
                   *, raise_first: bool, recent_limit_bytes: int | None = None,
                   shared_work: _SharedTextureWork | None = None) -> dict:
    """items の材質の記録を、この糸で順に求める。raise_first が偽なら、最初の例外を値として入れて止まる。"""
    found: dict = {}
    shader_defaults: dict = {}
    reader = None
    try:
        # 材質ごとに Materials.zip 等を開き直さないよう、解析の間は ZIP を使い回す。
        with zipfile.ZipFile(vehicle_archive) as archive, shared_archive_reads(memos=memos):
            reader = _TextureReader(content_root, archive, vehicle_archive.stem,
                                    recent_limit_bytes=recent_limit_bytes, shared=shared_work)
            index = {name.replace("\\", "/").casefold(): name for name in archive.namelist()}
            for sha, value in items:
                entry, material_id = value[0], value[1]
                # 置き場所ごとの上書きの記録（鍵は上書きの SHA）は、元の MatI の SHA（value[3]）で原本を確かめる
                mati_sha = value[3] if len(value) > 3 else sha
                try:
                    # Carbin の上書きがある材質だけ、上書きのバイト列を渡す
                    extra = {"override_data": value[2]} if len(value) > 2 else {}
                    found[sha] = _resolve(archive, index, entry, material_id, mati_sha, content_root, vehicle_archive,
                                          reader, shader_defaults, output, **extra)
                except Exception as exc:  # noqa: BLE001  1 つの糸で順に行ったときと同じ例外を、元の順で出す
                    if raise_first:
                        raise
                    found[sha] = exc
                    break
    finally:
        if reader is not None:
            reader.close()
    return found


def build_body_trim_colors(mesh_path: Path | str, *, content_root: Path | str,
                           vehicle_archive: Path | str, texture_output_dir: Path | str | None = None,
                           wheel_mesh_paths: tuple[Path | str, ...] | list[Path | str] = ()) -> dict:
    """車体GLBの中立色の部品について、原本MatIの色をMatIのSHAごとに返す。

    純正のホイールは車体 GLB の中（lo4fh6_part_type＝WheelStyle、役割 trim）にあり、ほかの部品と同じく解析する。
    wheel_mesh_paths に別のホイールの GLB を渡すと、その WheelStyle の部品の材質も同じ groups に入れる。
    ModelBin が車の ZIP に無ければ、ホイールの ZIP（media/cars/_library/scene/wheels）から読む。
    """
    mesh_path, content_root, vehicle_archive = Path(mesh_path), Path(content_root), Path(vehicle_archive)
    document = _glb_json(mesh_path, _NODES_SPEC)
    wanted: dict[str, tuple[str, int]] = {}
    # 塗装の役割の部品は、純正の模様の板（材質名に livery・sticker を含む）だけを調べ、原本の材質が car_livery の
    # 記録だけを残す（2026-11-22。Car 1477 の carPaint_livery）。ほかの塗装の部品の記録は作らない。
    factory_only: set[str] = set()
    # 塗装の役割でも、ペイントの塗る場所に結び付かない（結び付けの値が 0）部品は、原本の材質がカーボンなら記録を残す
    # （2026-11-29。ULT_EvolutionCoupe_15 のミラー carPaint_1 は原本が car_carbonfiber で、名前で塗装にされていた）。
    carbon_only: set[str] = set()
    for node in document.get("nodes") or []:
        extras = node.get("extras") or {}
        if extras.get("lo4fh6_role") not in TRIM_ROLES:
            material_name = str(extras.get("lo4fh6_material_name") or "").lower()
            # 純正の模様の板のファイル（*livery*.modelbin。窓の板は除く）の塗装の部品は、材質名によらず板として調べる
            # （2026-12-13。4145 FURSTY の板は材質名が Steel・Aluminum 等で、名前の判定に当たらずロゴが出なかった）。
            # 原本の材質が car_livery の記録だけが残る（下の factory_only）。
            if PLATE_SOURCE_ENTRY.search(str(extras.get("lo4fh6_source_entry") or "").replace("\\", "/")):
                material_name += "|livery"
            sha = extras.get("lo4fh6_original_material_sha256")
            # 窓の板のファイルの部品（役割 glass）も板として調べる（2026-12-15）。今までは塗装の板と材質を共有する部品
            # だけ記録があり、窓の板だけが使う材質（4145 FURSTY のフロントガラスの「12」の Aluminum）は記録が無く隠れていた。
            glass_sheet = (extras.get("lo4fh6_role") == "glass" and GLASS_SHEET_SOURCE_ENTRY.search(
                str(extras.get("lo4fh6_source_entry") or "").replace("\\", "/")) is not None)
            unbound = UNBOUND_BINDING.fullmatch(str(extras.get("lo4fh6_material_binding_hash") or "")) is not None
            if extras.get("lo4fh6_role") == "paint" and unbound and not (
                    "livery" in material_name or "sticker" in material_name):
                if isinstance(sha, str) and len(sha) == 64 and sha.lower() not in wanted:
                    carbon_only.add(sha.lower())
            elif glass_sheet:
                if isinstance(sha, str) and len(sha) == 64 and sha.lower() not in wanted:
                    factory_only.add(sha.lower())
            elif extras.get("lo4fh6_role") != "paint" or not ("livery" in material_name or "sticker" in material_name):
                continue
            elif isinstance(sha, str) and len(sha) == 64 and sha.lower() not in wanted:
                factory_only.add(sha.lower())
        entry = extras.get("lo4fh6_source_entry")
        material_id = extras.get("lo4fh6_original_matI_id")
        sha = extras.get("lo4fh6_original_material_sha256")
        if (not isinstance(entry, str) or type(material_id) is not int
                or not isinstance(sha, str) or len(sha) != 64):
            continue
        wanted.setdefault(sha.lower(), (entry, material_id))
    for wheel_mesh in wheel_mesh_paths:
        _glb_wanted_materials(_glb_json(Path(wheel_mesh), _NODES_SPEC), wanted, part_type="WheelStyle")
    groups: dict[str, dict] = {}
    unresolved: dict[str, int] = {}
    output = Path(texture_output_dir) if texture_output_dir else None
    overrides, placement_overrides = carbin_placement_overrides(document, vehicle_archive)
    items = sorted((sha, value + (overrides[sha],) if sha in overrides else value) for sha, value in wanted.items())
    # 置き場所ごとの上書き（2026-12-06）：上書きのバイト列の SHA を鍵にした記録を足し、ページは置き場所の識別と材質名で
    # 部品の鍵をその記録に差し替える（placement_material_overrides）。元の MatI は元の SHA の記録と同じ物を読む。
    placement_items: dict[str, tuple] = {}
    for _identity, _material, base_sha, payload in placement_overrides:
        key = _sha(payload)
        if base_sha in wanted and key not in wanted:
            placement_items.setdefault(key, wanted[base_sha] + (payload, base_sha))
    items += sorted(placement_items.items())
    # 材質ごとの記録（_resolve）は互いに独立で、半分ほどは GIL を外す（画像の復号・ZIP の展開・PNG の圧縮）。
    # 多いときは糸に分けて並べ、元の順で組み立てる（結果と例外は 1 つの糸で順に行ったときと同じ。2026-11-23）
    resolved = _resolve_materials(items, content_root, vehicle_archive, output,
                                  workers=BODY_TRIM_WORKERS if len(items) >= BODY_TRIM_PARALLEL_MIN else 1)
    for sha, _value in items:
        record, reason = resolved[sha]
        if record is not None and sha in factory_only and record.get("surface") != "factory_livery":
            record, reason = None, "paint-role-not-factory-livery"
        if sha in carbon_only:
            if record is None or not str(record.get("shader_family") or "").startswith(pmf.CARBON_FAMILY):
                continue  # 塗装の部品の多くは塗装の材質（解けない数には入れない）
            record = {**record, "paint_role_unbound_carbon": True}
        if record is None:
            unresolved[reason] = unresolved.get(reason, 0) + 1
            continue
        groups[sha] = record
    placements = [{"instance_identity": identity, "material_name": material, "material_sha256": base_sha,
                   "group": _sha(payload)}
                  for identity, material, base_sha, payload in placement_overrides
                  if base_sha in groups and _sha(payload) in groups]
    window_glass = _window_glass_records(document, content_root, vehicle_archive)
    # 車体の GLB の SHA は、ファイルの識別で覚えた値を使う（変換の係・段の検査・材質の証拠と 1 か所。2026-11-23）
    from .bytes_memo import file_sha256_hex
    return {
        "schema": SCHEMA,
        "source_glb_sha256": file_sha256_hex(mesh_path),
        "groups": groups,
        **({"placement_material_overrides": placements} if placements else {}),
        **({"window_glass": window_glass} if window_glass else {}),
        "counts": {"materials": len(wanted), "resolved": len(groups), "unresolved": unresolved,
                   **({"carbin_material_overrides": len(overrides)} if overrides else {}),
                   **({"carbin_placement_overrides": len(placements)} if placements else {}),
                   **({"window_glass": len(window_glass)} if window_glass else {})},
        "game_shader_gpu_verified": False,
    }


# 窓（GLB の役割 glass）のうち、ガラスの材質らしい名前の部品（2026-12-06）。黒い枠（blackGlass）は除く。
WINDOW_GLASS_NAME = re.compile(r"(?i)(gls|glass|window|windshield)")
WINDOW_GLASS_EXCLUDED_NAME = re.compile(r"(?i)black")
WINDOW_FAMILY_PREFIX = "car_window"
WINDOW_PLAYER_COLOR_PARAMETER = "PlayerColorSwitchBool"


def _window_glass_records(document: dict, content_root: Path, vehicle_archive: Path) -> dict[str, dict]:
    """窓の材質（シェーダー car_window・car_window_limotint）の原本の色の値を、MatI の SHA ごとに返す（2026-12-06）。

    原本：MatI → 親 MaterialBin（_fmnext/glass/glass_window_side・glass_window_rear・glass_windshield 等）→ ShaderBin の
    GlassColorColorParam（通る光の色、線形）と PlayerColorSwitchBool（真なら色は使う人の色 g_CarUserColor0＝ペイントの
    WindowGlass の記録）。部品の色の記録（groups）とは別の欄にする（窓は塗装・部品の判定に使わない）。
    ページは、ペイントに窓の記録が無い窓と、使う人の色を使わない窓（前の窓）に、この色を使う。読めない窓は入れない。
    """
    wanted: dict[str, tuple[str, int]] = {}
    for node in document.get("nodes") or []:
        extras = node.get("extras") or {}
        if extras.get("lo4fh6_role") != "glass":
            continue
        name = str(extras.get("lo4fh6_material_name") or "")
        if not WINDOW_GLASS_NAME.search(name) or WINDOW_GLASS_EXCLUDED_NAME.search(name):
            continue
        entry = extras.get("lo4fh6_source_entry")
        material_id = extras.get("lo4fh6_original_matI_id")
        sha = extras.get("lo4fh6_original_material_sha256")
        if isinstance(entry, str) and type(material_id) is int and isinstance(sha, str) and len(sha) == 64:
            wanted.setdefault(sha.lower(), (entry, material_id))
    if not wanted:
        return {}
    found: dict[str, dict] = {}
    shader_defaults: dict = {}
    try:
        with zipfile.ZipFile(vehicle_archive) as archive, shared_archive_reads():
            reader = _TextureReader(content_root, archive, vehicle_archive.stem)
            try:
                index = {name.replace("\\", "/").casefold(): name for name in archive.namelist()}
                for sha, (entry, material_id) in sorted(wanted.items()):
                    context: dict = {}
                    try:
                        record, _reason = _resolve_base(archive, index, entry, material_id, sha, content_root,
                                                        vehicle_archive, reader, shader_defaults, None, context)
                    except Exception:  # noqa: BLE001  読めない窓は今までどおり（決まった色）
                        continue
                    family = str(context.get("family") or "")
                    if (record is None or not family.startswith(WINDOW_FAMILY_PREFIX)
                            or not record.get("glass_rgba_hex")):
                        continue
                    switch = ((context.get("effective") or {}).get(WINDOW_PLAYER_COLOR_PARAMETER) or {}).get("value")
                    if not isinstance(switch, bool):
                        defaults, _textures = _shader_defaults_all(content_root, family, shader_defaults)
                        switch = defaults.get(WINDOW_PLAYER_COLOR_PARAMETER)
                    found[sha] = {
                        "shader_family": family,
                        "material_path": record.get("material_path"),
                        "glass_rgba_hex": record["glass_rgba_hex"],
                        "glass_color_linear": record.get("glass_color_linear"),
                        "player_color_switch": switch if isinstance(switch, bool) else None,
                    }
            finally:
                reader.close()
    except (OSError, zipfile.BadZipFile):
        return {}
    return found


_CARBIN_OVERRIDE_PARENT = re.compile(rb"(?i)game:\\[^\x00\r\n]*?\.materialbin")


def _carbin_override_parent(payload: bytes) -> str:
    """材質の Bundle が参照する親の MaterialBin（区切りを / にそろえ、大小を区別しない形）。無ければ空。"""
    found = _CARBIN_OVERRIDE_PARENT.search(payload)
    return found.group(0).decode("ascii", "replace").replace("\\", "/").casefold() if found else ""


def carbin_overrides_for_glb(document: dict, vehicle_archive: Path) -> dict[str, bytes]:
    """車体 GLB の部品の材質（MatI の SHA）のうち、Carbin の置き場所の材質の上書きで中身が変わる物の、上書きのバイト列。

    原本：Carbin の CarRenderModel の MaterialOverrides（材質名 → MaterialBin の Bundle）。ゲームはその置き場所で、
    ModelBin の同じ名前の MatI を差し替える。部品の記録は MatI の SHA ごとに 1 つなので、同じ SHA のすべての部品
    （置き場所）が同じ上書きを持つときだけ、ここで SHA ごとに当てる。上書きの無い置き場所と混ざる・上書きが違う物は
    carbin_placement_overrides が置き場所ごとに分ける（2026-12-06）。
    全車で 34 台・420 件。中身が ModelBin の MatI と違うのは 7 台・18 件で、違いは UV_Orientation_floatVal（0 に戻す）。
    """
    return carbin_placement_overrides(document, vehicle_archive)[0]


def carbin_placement_overrides(document: dict, vehicle_archive: Path
                               ) -> tuple[dict[str, bytes], list[tuple[str, str, str, bytes]]]:
    """(SHA ごとに当てる上書き, 置き場所ごとに当てる上書きの並び) を返す。

    後者は、同じ MatI の SHA を持つ部品のうち、上書きの有無・中身が置き場所で違う物の
    (置き場所の識別 lo4fh6_instance_identity, 材質名（小文字）, 元の MatI の SHA, 上書きのバイト列)。
    上書きの無い置き場所は元の SHA の記録のまま描く（全車で、共有のカーボンの MatI d8ee7336… を使う koe_one_15 の
    前バンパー・MCL_650SSpider_14 の前後バンパー・ULT_EvolutionCoupe_15 のミラー。2026-11-29 の調べ）。
    """
    from .independent_chassis.carbin_reader import carbin_material_overrides
    from .independent_chassis.source_static_preview_selection import original_static_instance_identity
    by_identity: dict[str, dict[str, bytes]] = {}
    try:
        with zipfile.ZipFile(vehicle_archive) as archive:
            carbins = [name for name in archive.namelist() if name.casefold().endswith(".carbin")]
            if len(carbins) != 1:
                return {}, []
            for model, entries in carbin_material_overrides(archive.read(carbins[0])):
                try:
                    identity = original_static_instance_identity(model)
                except Exception:  # noqa: BLE001  識別を作れない置き場所は当てない
                    continue
                slot = by_identity.setdefault(identity, {})
                for name, payload in entries:
                    slot.setdefault(name.casefold(), payload)
    except Exception:  # noqa: BLE001  Carbin を読めなければ上書きを当てない（今までどおり）
        return {}, []
    if not by_identity:
        return {}, []
    chosen: dict[str, bytes | None] = {}
    mixed: set[str] = set()
    seen: list[tuple[str, str, str, bytes | None]] = []
    for node in document.get("nodes") or []:
        extras = node.get("extras") or {}
        if extras.get("lo4fh6_role") not in TRIM_ROLES:
            continue
        sha = extras.get("lo4fh6_original_material_sha256")
        if not isinstance(sha, str) or len(sha) != 64:
            continue
        sha = sha.lower()
        identity = str(extras.get("lo4fh6_instance_identity") or "")
        material = str(extras.get("lo4fh6_material_name") or "").casefold()
        slot = by_identity.get(identity)
        payload = slot.get(material) if slot else None
        if payload is not None and _sha(payload) == sha:
            payload = None  # 中身が同じ上書き（420 件の多く）は当てる物が無い
        seen.append((identity, material, sha, payload))
        if sha in chosen and chosen[sha] != payload:
            mixed.add(sha)  # 置き場所ごとに違う。下で置き場所ごとに分ける
        else:
            chosen.setdefault(sha, payload)
    placements: list[tuple[str, str, str, bytes]] = []
    for identity, material, sha, payload in seen:
        if sha in mixed and payload is not None and identity:
            item = (identity, material, sha, payload)
            if item not in placements:
                placements.append(item)
    return ({sha: payload for sha, payload in chosen.items() if payload is not None and sha not in mixed},
            placements)


# 車種ごとのキャッシュの版。結果の形や意味を変えたら上げる（ソースの変更はキーに自動で入る）。
# r3：部品の材質の値（ガラスの不透明度・発光の色・切り抜き・鏡・種類の既定値・カーボン・ディスクの画像）を足した。
# r4：発光のきっかけ（emission_trigger。どのライトで光るか）を足した。
# r5：ランプのレンズの溝の法線の画像（normal_texture）と、光り方の模様の画像（emission_texture）を足した。
# r6：car_standard 系の画像の繰り返しを材質の U_Tiling・V_Tiling にし、部品の凹凸の法線（normal_texture）を足した。
# r7：部品の材質の画像（法線・光り方の模様・切り抜き・織り目）を PNG に書き出さず、BC のまま渡す記録（file は
#     名前.swatch、swatch に原本の記録）にした（2026-11-23）。
# r8：カーボンの織り目の法線・光り方の向き・上塗り（carbon_weave.normal 等）と、ペイントのステッカーを重ねる材質の印
#     （masked_livery）を足し、幾何の模様（網のジグザグ等）の 64px 未満の法線も使うようにした（2026-11-27）。
# r9：car_standard 系の部品の光り方（part_rmao：RoughMetalAO の画像か値・Roughness_Shift・AoScale）、色の明るさの倍率
#     （BaseColor_TintMultiplier）、car_standard のベースカラーの繰り返しの上書き、画像の向き（UV_Orientation）を足した
#     （2026-11-29）。
# r10：Carbin の置き場所の材質の上書き（MaterialOverrides）を、部品の材質の値に重ねるようにした（2026-11-29）。
# r11：プロジェクターのレンズの見た目と光り方、半透明の樹脂の粗さ、色の無いラベルの ShaderBin の既定の色、色を塗る板
#     （car_tinthack）の色、塗る場所に結び付かない塗装の部品のカーボンの記録を足した（2026-11-29）。
# r12：ナンバーの板に原本の画像（地の「日本301」・下の段の字の升の並び plate_characters）を足した（2026-11-29）。
# r13：同じ MatI の SHA を共有する部品で、Carbin の材質の上書きが置き場所ごとに違うとき、上書きの SHA を鍵にした記録と
#      置き場所の対応（placement_material_overrides）を足した（2026-12-06。結果の形が変わるので上げた）。
# r14：窓の材質の原本の色（window_glass）と、ナンバーの地の板の法線（符号付きの BC5 を xy＝2×値−1 で読んだ PNG）を
#      足した（#222。2026-12-06）。#222 は版を上げずコードの SHA の鍵だけで作り直していたので、まとめ
#      feature/integrate-20261206 で r13（#221）と両方を含む版として上げた。
# r15：塗装の材質の利用者のペイントの印（user_livery、UserLiverySwitchBool）を足した（2026-12-08。模様の無い外装の調べ）。
# r16：純正の模様の板のファイル（*livery*.modelbin）の塗装の部品を、材質名によらず板として調べるようにした
#      （2026-12-13。4145 FURSTY のロゴ）。
# r17：窓の純正の模様の板のファイル（glass*Livery*.modelbin、役割 glass）の部品の材質も板として調べるようにした
#      （2026-12-15。4145 FURSTY のフロントガラスの「12」）。
# r18：交通の車の文字・エンブレム（car_traffic_detail_*。traffic.zip のシェーダー）を、色と透明度つきの画像で
#      描くようにした（2026-12-22。MIT_GalantVR4_Traffic_92 の扉の下の文字）。
# r19：画像の割当が無い純正の模様の板で、MatI が一色に塗る指定（BaseColorTextureSwitchBool＝偽・BaseColorColorParam）の
#      物の記録（factory-livery-sticker-color）を足した（2026-12-22。4147 Giulia GTAm の三色の帯）。
# r20：純正の模様の板の画像に、別の透明度の画像（Alpha_Texture の R）を色の画像の A に掛けるようにした（2026-12-22。
#      4354 Jaguar XJ-S Forza Edition の紫の模様のまわりの黒い塊。記録に alpha_texture を足し、画像の名前も変わる）。
# r21：純正の模様の板の記録に、シェーダーの式で求めた艶（粗さ・金属度。factory_livery_surface）を足した（2026-12-22）。
# r22：純正の模様の板の画像が全面で不透明の物に印（texture.opaque）を足した（2026-12-26。4313 917 LH の後ろのウイング）。
BODY_TRIM_CACHE_REVISION = "r22-20261226-factory-livery-opaque"
BODY_TRIM_CACHE_KIND = "body-trim-colors"
_TEXTURE_FILE = re.compile(r"[0-9a-f]{64}\.png")


def _texture_files(value: object) -> set[str]:
    """結果の中で参照している書き出し済みTextureのファイル名（原本SHA256.png）。

    辞書と一覧を辿り、名前の形に合う文字列を 1 つの集合に積む（以前は辿るたびに小さな集合を作って合わせていた。
    同じ集合になる。2026-11-20）。
    """
    found: set[str] = set()
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
        elif isinstance(item, str) and _TEXTURE_FILE.fullmatch(item):
            found.add(item)
    return found


def cached_body_trim_colors(mesh_path: Path | str, *, content_root: Path | str, vehicle_archive: Path | str,
                            cache_root: Path | str, texture_dir: Path | str,
                            location: dict | None = None,
                            wheel_mesh_paths: tuple[Path | str, ...] | list[Path | str] = ()) -> tuple[dict, bool]:
    """build_body_trim_colors の結果を車種ごとにキャッシュする（無ければ作る）。戻り値は (結果, 再利用したか)。

    入力はペイントに依存しない（車体のGLB・車両ZIP・`_library` のZIP）。Textureは原本SHA256の名前で
    texture_dir（車種をまたいで共有）に書き出す。参照するTextureが消えていれば作り直す。
    location に辞書を渡すと、結果を保存したキャッシュのファイルの場所を location["path"] に入れる
    （ペイントごとの描画の目録が、結果を写さずにこのファイルを指すため。2026-11-20）。
    wheel_mesh_paths（別のホイールの GLB）を渡したときは、その識別もキーに入れる。
    """
    from .vehicle_analysis_cache import analysis_cache_key, cached_analysis, mark_used
    texture_dir = Path(texture_dir)

    def build() -> dict:
        extra = {"wheel_mesh_paths": tuple(wheel_mesh_paths)} if wheel_mesh_paths else {}
        return build_body_trim_colors(mesh_path, content_root=content_root, vehicle_archive=vehicle_archive,
                                      texture_output_dir=texture_dir, **extra)

    inputs = _body_trim_cache_inputs(mesh_path, content_root=content_root, vehicle_archive=vehicle_archive,
                                     wheel_mesh_paths=wheel_mesh_paths)
    if inputs["mesh"] is None or inputs["vehicle_archive"] is None:
        return build(), False

    def valid(result: dict) -> bool:
        if result.get("schema") != SCHEMA or not isinstance(result.get("groups"), dict):
            return False
        files = [texture_dir / name for name in sorted(_texture_files(result["groups"]))]
        if not all(path.is_file() for path in files):
            return False
        for path in files:
            mark_used(path)
        return True

    key = analysis_cache_key(BODY_TRIM_CACHE_KIND, BODY_TRIM_CACHE_REVISION, inputs)
    found = cached_analysis(cache_root, BODY_TRIM_CACHE_KIND, key, build, valid=valid,
                            metadata={"vehicle": Path(vehicle_archive).stem,
                                      "revision": BODY_TRIM_CACHE_REVISION, "mesh": Path(mesh_path).name})
    if location is not None:
        location["path"] = Path(cache_root) / BODY_TRIM_CACHE_KIND / f"{key}.json"
    return found


def _body_trim_cache_inputs(mesh_path: Path | str, *, content_root: Path | str, vehicle_archive: Path | str,
                            wheel_mesh_paths: tuple[Path | str, ...] | list[Path | str] = ()) -> dict:
    """cached_body_trim_colors のキャッシュの鍵の入力（ペイントに依存しない：車体の GLB・車両 ZIP・`_library`・コード）。"""
    from .vehicle_analysis_cache import file_identity, installed_library_identity, module_sources_sha256
    here = Path(__file__).resolve().parent
    inputs = {
        "mesh": file_identity(mesh_path),
        "vehicle_archive": file_identity(vehicle_archive),
        "content_root": str(Path(content_root).resolve()),
        "library": installed_library_identity(content_root),
        "code": module_sources_sha256([
            here / "body_trim_default_color.py", here / "material_runtime.py", here / "wheel_default_paint.py",
            here / "wheel_morph_internal.py", here / "fh6_swatch.py", here / "part_material_fields.py",
            # 自前の部品の読み取り（2026-11-22。DLL の SHA-256 は native_kernels.py に書いてある）
            here / "native_kernels.py", here / "native_swatch.py", here / "native_material.py"]),
    }
    if wheel_mesh_paths:
        inputs["wheel_meshes"] = [file_identity(path) for path in wheel_mesh_paths]
    return inputs


def body_trim_colors_cached(mesh_path: Path | str, *, content_root: Path | str, vehicle_archive: Path | str,
                            cache_root: Path | str) -> bool:
    """cached_body_trim_colors が計算せずに保存済みの結果を使えそうか（結果のファイルがあるか）だけを調べる。

    段階に分けた表示（2026-11-22）で、残りの準備が長くなるか（初めての車か）を決めるのに使う。読み込みも計算もしない
    （中身の確かめは、本当に使うときの cached_body_trim_colors が行う）。
    """
    from .vehicle_analysis_cache import analysis_cache_key
    inputs = _body_trim_cache_inputs(mesh_path, content_root=content_root, vehicle_archive=vehicle_archive)
    if inputs["mesh"] is None or inputs["vehicle_archive"] is None:
        return False
    key = analysis_cache_key(BODY_TRIM_CACHE_KIND, BODY_TRIM_CACHE_REVISION, inputs)
    return (Path(cache_root) / BODY_TRIM_CACHE_KIND / f"{key}.json").is_file()
