"""タイヤの段を、途中の GLB を作らずに 1 回の組み立てにまとめる（2026-11-28）。

今までのタイヤの段（organizer_preview_bridge._source_tire_stage の段ごとの道）は、車全体の GLB（約 20 MB）を 4 回
作り直し、そのたびにディスクへ書いていた：
1. 元の車体に原本のタイヤを足す（source_tire_local_runtime.prepared_local_tire_mesh）
2. 原本の法線と複合の画像を付ける（source_tire_original_normal.cached_original_tire_normal_glb。差分と組み立てた GLB）
3. 側面の文字を付ける（source_tire_feow_auto.auto_feow_sidewall_glb。差分と組み立てた GLB）
4. ページへ渡す写し（viewer_glb_slim.viewer_glb）
各段は、前の段の GLB を開き直し（JSON の読み・旧名の提示）、組み立て・確かめ・SHA・差分の圧縮・書き出しをしていた。

ここでは、車体の GLB を自前の部品（native_glb）に 1 回だけ持たせ、1〜3 の書き換えを同じ文書の上で続けて行い、
1 回だけ組み立てる（独立した名前への戻し＝seal も 1 回）。4 は組み立てた GLB から作り、置き場（wheel-tire/
Tire-Stage-GLB）に 1 つだけ書く。書き換えは段ごとの道と同じ関数（local_tire_edit・_edit_original_tire_normal・
_edit_original_tire_compound・edit_feow_sidewall）で行うので、原本の結び付け（どの ZIP・どの材質を使うか）と原本の
照合は変わらない。車体の部品は部品の身代わりが守る（触れたら段ごとの道でやり直す）。

- 置き場の名前は入力の鍵（元の車体の GLB の SHA・原本のタイヤの ZIP の SHA・GameDB の寸法・材質・画像・シェーダーの
  識別・各段の版。source_tire_local_runtime.local_tire_cache_paths の鍵に、この段の版を足した物）。同じ鍵の GLB が
  あれば作らずに使う（2 回目に開くとき）。隣の .json に、大きさと目録へ書き足す項目と記録の文を置く。
- 作れないとき（部品が無い・身代わりの外に触れた・原本の照合で止まった）は None を返し、呼ぶ側が段ごとの道で作る
  （照合で止まったときは、段ごとの道が今までと同じ文言のエラーで止まる）。
- 段ごとの道が書いた古い置き場（Materialized-GLB・Viewer-GLB・標準タイヤの差分と索引・側面文字の差分・
  元の車体＋原本タイヤの GLB・側面文字の 2 枚の ZIP）は、この道で作れたら消す（1 台 約 40〜60 MB）。
- ページへ渡す写しは、車体の形の GLB（meshes の物）との差分（<鍵>.deltaglb、delta_glb_file）で置く（2026-11-28）。
  写しの BIN は車体の形の BIN をそのまま先頭に持つので、保存するのは JSON の文書と BIN の後ろに足した分だけ
  （1 台 約 14〜29 MB → 約 0.3〜0.5 MB）。GLB は、ページが求めたときに表示のサーバーがメモリーで組み立てる
  （ディスクには書かない）。車体の形の GLB が消えた・変わったとき（容量の上限・版の更新）は、lookup が外れて作り直す。
  差分にできない形（BIN の先頭が車体と違う）のときだけ、今までどおり丸ごと（<鍵>.glb）書く。
- ホイールの大きさを選んだ（準備の wheel_sizes がある）ときの写しは、記録に選んだ値（wheel_sizes）と土台の車体の形の
  GLB の名前（chassis）を書く（2026-12-07）。その車体の形の GLB を chassis_store が消した（最近使った数台から外れた）
  後は、使わなくなった物として消す（remove_unused_selected_sizes。chassis_store の裏の掃除と、準備のキャッシュの掃除
  vehicle_cache_limit が呼ぶ）。既定の大きさの写しは今までどおり（KEEP 組まで残し、土台が消えた差分は次に書くときに消す）。
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import threading
from pathlib import Path
from .chunked_write import write_bytes_chunked

FORMAT = "lo4fh6.tire-stage-single-assembly.v2"
# 作り方を変えたら上げる（置き場の鍵に入る）
REVISION = 2
STORE_DIR = "Tire-Stage-GLB"
# 置き場に残す写しの数（最近使った物から）。差分は 1 台 約 0.5 MB なので、丸ごと書いていたとき（4）より多く残す
KEEP = 16
# 段ごとの道が書いた置き場（この道で作れたら消す。画像の共有の置き場 Shared-Blobs・Swatch-PNG-Index は 2026-12-06 から
# 使わず、準備のキャッシュの掃除（vehicle_cache_limit）が古い版の残骸として消す）
LEGACY_DIRS = ("Materialized-GLB", "Viewer-GLB", "Original-Tire-Source-Signed-Standard",
               "Original-Tire-Source-Signed-Standard-Index", "FEOW-DXIL-Research-r2", "FEOW-Original-Two-Textures",
               "_original_tire_local_source")

# 目録（render contract）へ書き足す項目の値と、記録の文（organizer_preview_bridge の段ごとの道と同じ）
FEOW_REQUIRED = "original-feow-sidewall-plus-normal-source-signed-v1"
COMPOUND_REQUIRED = "original-normal-compound-source-signed-v1"
NORMAL_REQUIRED = "original-normal-source-signed-v1"
FEOW_LOG = ("原本MatI署名一致：側面文字4輪（TextSwitch=1）＋原本Normal材質（文字以外）を標準接続。"
            "Shader全式・Xbox外観は未承認")
COMPOUND_LOG = "原本Tire統合: 受入済みExtra/Blur＋原本Normal/UV0/BaseTyreColour/LOD0。FH6複合PBR式の完全一致は未承認"
NORMAL_LOG = ("原本Tire Normal: 原本MatI/ShaderBin・四輪LOD0材質・元UV/Normal Swatch署名一致。"
              "標準入口へ接続（Xbox・Shader全式未承認）")


class SingleAssemblyUnavailable(RuntimeError):
    """この道では作れない（部品が無い・身代わりの外に触れた・部品が扱わない形）。段ごとの道で作る。"""


def store_for(tire_cache_root: Path) -> Path:
    return Path(tire_cache_root) / STORE_DIR


def stage_key(local_tire_glb: Path) -> str:
    """置き場の鍵。local_tire_cache_paths が決めた名前（original-tire-<鍵>.glb）の鍵に、各段の版を足す。"""
    from .source_tire_local_runtime import LOCAL_TIRE_CACHE_REVISION
    from .source_tire_original_normal import STANDARD_TIRE_NORMAL_CACHE_REVISION
    from .viewer_glb_slim import FORMAT as SLIM_FORMAT
    name = Path(local_tire_glb).name
    if not (name.startswith("original-tire-") and name.endswith(".glb")):
        raise ValueError("タイヤの段の鍵の名前が不正: " + name)
    inputs = {"local": name[len("original-tire-"):-len(".glb")], "local_revision": LOCAL_TIRE_CACHE_REVISION,
              "standard_revision": STANDARD_TIRE_NORMAL_CACHE_REVISION, "slim": SLIM_FORMAT,
              "format": FORMAT, "revision": REVISION}
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode("utf-8")).hexdigest()[:32]


def _stored_file(store: Path, key: str, manifest: object) -> Path | None:
    """記録が指す写しのファイル（差分か丸ごと）。記録の形が違えば None。"""
    from .delta_glb_file import SUFFIX
    name = manifest.get("file") if isinstance(manifest, dict) else None
    if name not in (f"{key}.glb", f"{key}{SUFFIX}"):
        return None
    return store / name


def lookup(tire_cache_root: Path, key: str) -> tuple[Path, dict] | None:
    """同じ鍵で作った写しと記録。差分なら土台（車体の形の GLB）が作ったときと同じとき、丸ごとなら大きさが記録と
    同じときだけ（開発用の LO4FH6_EVIDENCE=1 では、丸ごとの写しの SHA も確かめる。差分は組み立てるときに確かめる）。"""
    from . import delta_glb_file
    from .evidence_mode import evidence_enabled
    store = store_for(tire_cache_root)
    try:
        manifest = json.loads((store / f"{key}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("key") != key
            or not isinstance(manifest.get("contract"), dict)):
        return None
    target = _stored_file(store, key, manifest)
    if target is None:
        return None
    if delta_glb_file.is_delta_glb(target):
        try:
            if delta_glb_file.target_length(target) != manifest.get("size") or not delta_glb_file.base_ok(target):
                return None
        except OSError:
            return None
    else:
        try:
            size = target.stat().st_size
        except OSError:
            return None
        if manifest.get("size") != size:
            return None
        if evidence_enabled():
            from .bytes_memo import file_sha256_hex
            if file_sha256_hex(target) != manifest.get("sha256"):
                return None
    from .vehicle_analysis_cache import set_access_time_now
    with contextlib.suppress(OSError):
        set_access_time_now(target)
    return target, manifest


def build(chassis_glb: Path, contract: dict, game_folder: Path, vehicle_archive: Path, *, model_zip: Path,
          cars_dir: Path, text_report: dict | None, signed_feow: bool, compound_signed: bool,
          tire_cache_root: Path) -> tuple[bytes, dict]:
    """1〜3 の書き換えを 1 つの文書で続けて行い、1 回だけ組み立てた GLB（seal 済み。ページへ渡す写しにする前）と
    証拠の要点を返す。作れなければ SingleAssemblyUnavailable。原本の照合の例外はそのまま出す。"""
    from .native_glb import NativeRetry, NativeSession, NativeStubAccess, available
    if not available():
        raise SingleAssemblyUnavailable("自前の部品が使えない")
    from .bytes_memo import read_file
    from .json_tree_copy import json_tree_deepcopy
    from .source_tire_composite import _edit_original_tire_compound
    from .source_tire_local_runtime import (
        LocalTireSourceError, local_tire_edit, verify_local_original_wheel_material_proof,
    )
    from .source_tire_original_normal import (
        OriginalTireNormalError, _edit_original_tire_normal, original_tire_normal_signed_eligible,
    )
    library = Path(cars_dir) / "_library"
    materials_zip, textures_zip = library / "Materials.zip", library / "Textures.zip"
    raw = read_file(Path(chassis_glb))
    session = NativeSession()
    try:
        opened = session.open_view(raw, reader="read_glb", kind="tire")
        if opened is None:
            raise SingleAssemblyUnavailable("部品が扱わない GLB")
        native_doc, doc, bin_data = opened
        source_bin_length = len(bin_data)
        # 1. 原本のタイヤを足し、原本の WheelStyle の画像を付ける
        local_report = local_tire_edit(doc, bin_data, raw, contract, Path(game_folder), vehicle_archive=vehicle_archive)
        bin_data.extend(b"\0" * (-len(bin_data) % 4))
        doc["buffers"][0]["byteLength"] = len(bin_data)
        # 2. 原本の法線（と、署名が合えば複合の画像）。段ごとの道の _build_cached_original_tire_normal_glb と同じ判定
        if not original_tire_normal_signed_eligible(model_zip, cars_dir):
            raise OriginalTireNormalError("標準TireのLOD0/Normal原本署名が不適合。旧材質へ後退しません")
        before = {"materials": json_tree_deepcopy(doc.get("materials"))}
        # PNG にする画像（BC のまま渡せない物だけ）は同じプロセスで覚える。ディスクの共有の置き場には置かない（2026-12-06）
        binary, normal_info = _edit_original_tire_normal(
            doc, bin_data, before, model_zip, materials_zip, library, textures_zip,
            source_signed_normal_auto=True, tire_line_mask=not compound_signed)
        binary.extend(b"\0" * (-len(binary) % 4))
        doc["buffers"][0]["byteLength"] = len(binary)
        compound_info = None
        if compound_signed:
            compound_info = _edit_original_tire_compound(doc, binary, model_zip, materials_zip, library,
                                                         textures_zip)
            binary.extend(b"\0" * (-len(binary) % 4))
            doc["buffers"][0]["byteLength"] = len(binary)
        if compound_info is not None:
            _verify_compound_materials(doc, normal_info, compound_info)
        # 3. 側面の文字（原本の署名が合うタイヤだけ）
        feow_info = None
        if signed_feow:
            from .source_tire_dxil_original2_glb import edit_feow_sidewall
            from .source_tire_feow_auto import installed_original_textures_archive, original_text_images_from_game
            from .source_tire_mati_sidewall_preview import SourceTextError
            shader_source = library / "shaders" / "car_tires_pg.zip"
            if not shader_source.is_file():
                shader_source = library / "shaders.zip"
            if not shader_source.is_file() or shader_source.is_symlink():
                raise SourceTextError("FEOW原本 car_tires_pg ShaderBin ZIPがありません")
            if not isinstance(text_report, dict):
                raise SourceTextError("側面文字の出典証拠がありません")
            # 原本との照合（source_manifest）は edit_feow_sidewall が行う。画像の参照の一覧は同じ証拠から読む
            textures = original_text_images_from_game(installed_original_textures_archive(cars_dir), text_report)
            feow_info = edit_feow_sidewall(doc, binary, model_zip, text_report, textures, shader_source)
            binary.extend(b"\0" * (-len(binary) % 4))
            doc["buffers"][0]["byteLength"] = len(binary)
        out = native_doc.commit(doc, binary, seal=True)
        if out is None:
            raise SingleAssemblyUnavailable("部品で組み立てられない")
        # 確かめ：元の車体の BIN がそのまま先頭にある・ホイールの署名付きの材質が生成の証拠と同じ数
        if bytes(binary[:source_bin_length]) != raw[len(raw) - source_bin_length:]:
            raise LocalTireSourceError("元の車体GLB BINプレフィクス変更を拒否")
        integrity = verify_local_original_wheel_material_proof(out, local_report, require_source=True)
        return out, {"tire_primitive_count": local_report.get("tire_primitive_count"),
                     "wheel_glb_integrity": integrity,
                     "four_wheel_tire_materials": normal_info.get("selected_count"),
                     "compound": compound_info is not None,
                     "feow_sidewall_count": (feow_info or {}).get("sidewall_count")}
    except (NativeStubAccess, NativeRetry) as exc:
        raise SingleAssemblyUnavailable(str(exc)) from exc
    except SingleAssemblyUnavailable:
        raise
    except Exception:
        if session.clean:
            raise
        raise SingleAssemblyUnavailable("身代わりの外に触れた") from None
    finally:
        session.close()


def _verify_compound_materials(doc: dict, normal_info: dict, compound_info: dict) -> None:
    """複合の材質が法線・Extra・Blur・元色を持つか（段ごとの道の _build_cached_original_tire_normal_glb と同じ確かめ）。"""
    from .source_tire_original_normal import OriginalTireNormalError
    merged_mats = [mat for mat in doc.get("materials", [])
                   if mat.get("extras", {}).get("lo4fh6_tire_source_rgba_compound_research") is True]
    source_color = normal_info.get("source_tire_color")
    text_sidewalls = int(compound_info["counts"].get("sidewall_text_normal_only", 0))
    if (len(merged_mats) + text_sidewalls != normal_info.get("selected_count")
            or not isinstance(source_color, list) or len(source_color) != 4):
        raise OriginalTireNormalError("統合Tire材質のLOD0数またはBaseTyreColourが不一致")
    for mat in merged_mats:
        meta = mat.get("extras", {})
        pbr = mat.get("pbrMetallicRoughness", {})
        if (meta.get("lo4fh6_original_tire_normal_research") is not True
                or meta.get("lo4fh6_source_signed_normal_auto") is not True
                or pbr.get("baseColorFactor") != source_color
                or not mat.get("normalTexture")
                or not mat.get("occlusionTexture")
                or not pbr.get("metallicRoughnessTexture")
                or not all(meta.get(key) for key in (
                    "source_extra_swatch_sha256",
                    "source_blur_extra_swatch_sha256",
                    "source_blur_normal_swatch_sha256"))):
            raise OriginalTireNormalError("統合Tire材質にNormal/Extra/Blur/元色が保持されていません")


def store(tire_cache_root: Path, key: str, glb: bytes, contract: dict, logs: list[str],
          info: dict, *, base: Path | None = None, wheel_sizes: str = "") -> tuple[Path, bytes]:
    """組み立てた GLB からページへ渡す写し（viewer_glb_slim.slim_glb）を作って置き場に書き、場所と中身を返す。

    base（車体の形の GLB）を渡すと、写しを base との差分（<鍵>.deltaglb）で書く。差分にできなければ丸ごと書く。
    wheel_sizes（選んだホイールの大きさ。既定の大きさなら空）があれば、記録に選んだ値と base の名前を書く（2026-12-07）。
    """
    from . import delta_glb_file
    from .bytes_memo import remember_file, sha256_hex
    from .evidence_mode import evidence_enabled
    from .viewer_glb_slim import slim_glb
    made = slim_glb(glb)
    data, evidence = (made if made is not None else (glb, None))
    folder = store_for(tire_cache_root)
    folder.mkdir(parents=True, exist_ok=True)
    target = None
    digest = None
    if base is not None:
        # 出来上がりの SHA は、結合後の材質の照合（organizer_preview_bridge._recheck_source_finish）も使う。ここで
        # 1 回だけ求めて差分の目録に書く（照合は bytes_memo.file_sha256_hex で目録の値を使う）
        digest = sha256_hex(data)
        delta_path = folder / f"{key}{delta_glb_file.SUFFIX}"
        try:
            if delta_glb_file.write(delta_path, data, Path(base), target_sha256=digest) is not None:
                target = delta_path
        except (OSError, ValueError):
            target = None
    if target is None:
        target = folder / f"{key}.glb"
        partial = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.partial")
        write_bytes_chunked(partial, data)
        partial.replace(target)
    if digest is None and evidence_enabled():
        digest = sha256_hex(data)
    manifest = {"format": FORMAT, "key": key, "file": target.name, "size": len(data), "sha256": digest,
                "contract": dict(contract), "logs": list(logs), "info": info,
                "slim": made is not None, "removed_extras_bytes": len(glb) - len(data)}
    if wheel_sizes and base is not None:
        # 選んだ大きさの写し：土台の車体の形の GLB が消えたら使わない物として消す（remove_unused_selected_sizes）
        manifest["wheel_sizes"] = str(wheel_sizes)
        manifest["chassis"] = Path(base).name
    if evidence_enabled() and evidence is not None:
        (folder / f"{key}.evidence.json").write_text(
            json.dumps(evidence, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    manifest_path = folder / f"{key}.json"
    manifest_partial = manifest_path.with_name(manifest_path.name + ".partial")
    manifest_partial.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    manifest_partial.replace(manifest_path)
    remember_file(target, data, sha256_hex=digest)
    # 同じ鍵の、もう一方の形の写し（差分にできた・できなかった）は残さない
    other = folder / (f"{key}.glb" if delta_glb_file.is_delta_glb(target) else f"{key}{delta_glb_file.SUFFIX}")
    with contextlib.suppress(OSError):
        other.unlink()
    _trim(folder, key)
    return target, data


def _trim(folder: Path, keep_key: str) -> None:
    """置き場に残すのは、最近使った KEEP 組まで（今使う物は残す）。記録と写し（差分か丸ごと）・証拠を一緒に消す。

    今の形でない記録（前の版。丸ごとの写しで 1 台 約 20 MB）・記録の無い写し・土台（車体の形の GLB）が消えた差分は、
    使い道が無いので数に入れずに消す。書いている途中の物（.partial）は触らない。
    """
    from . import delta_glb_file
    try:
        files = [p for p in folder.iterdir() if p.is_file() and not p.name.endswith(".partial")]
    except OSError:
        return
    groups: dict[str, list[Path]] = {}
    for path in files:
        groups.setdefault(path.name.split(".", 1)[0], []).append(path)
    live: list[tuple[float, str]] = []
    for stem, paths in groups.items():
        if stem == keep_key:
            continue
        try:
            manifest = json.loads((folder / f"{stem}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = None
        stored = (_stored_file(folder, stem, manifest)
                  if isinstance(manifest, dict) and manifest.get("format") == FORMAT else None)
        try:
            if stored is None or (delta_glb_file.is_delta_glb(stored)
                                  and not delta_glb_file.base_path(stored).is_file()):
                raise OSError("使い道の無い写し")
            stat = stored.stat()
        except OSError:
            _remove_group(paths)
            continue
        live.append((max(stat.st_atime, stat.st_mtime), stem))
    live.sort(reverse=True)
    for _, stem in live[KEEP - 1:]:
        _remove_group(groups[stem])


def _remove_group(paths: list[Path]) -> None:
    from . import delta_glb_file
    for victim in paths:
        if delta_glb_file.is_delta_glb(victim):
            delta_glb_file.remove(victim)
        else:
            with contextlib.suppress(OSError):
                victim.unlink()


def _selected_size_chassis(manifest: object) -> str | None:
    """選んだ大きさの写しの記録なら、土台の車体の形の GLB の名前。既定の大きさの写し・形の違う記録なら None。"""
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or not manifest.get("wheel_sizes"):
        return None
    chassis = manifest.get("chassis")
    if not isinstance(chassis, str) or not chassis or Path(chassis).name != chassis:
        return None
    return chassis


def selected_size_groups(tire_cache_root: Path) -> dict[str, tuple[list[Path], str]]:
    """置き場の写しのうち、選んだ大きさの物：鍵 → (記録・写し・証拠のファイル, 土台の車体の形の GLB の名前)。"""
    folder = store_for(tire_cache_root)
    try:
        files = [p for p in folder.iterdir() if p.is_file() and not p.name.endswith(".partial")]
    except OSError:
        return {}
    groups: dict[str, list[Path]] = {}
    for path in files:
        groups.setdefault(path.name.split(".", 1)[0], []).append(path)
    found: dict[str, tuple[list[Path], str]] = {}
    for stem, paths in groups.items():
        try:
            manifest = json.loads((folder / f"{stem}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        chassis = _selected_size_chassis(manifest)
        if chassis is not None:
            found[stem] = (sorted(paths), chassis)
    return found


def _idle_seconds(paths: list[Path], now_ns: int) -> float:
    """最後に使ってからの秒数（最終アクセスと更新の時刻の新しい方。lookup が使うたびに最終アクセスを付ける）。"""
    latest = 0
    for path in paths:
        try:
            stat = path.stat()
        except OSError:
            continue
        latest = max(latest, stat.st_atime_ns, stat.st_mtime_ns)
    return max(0.0, (now_ns - latest) / 1e9) if latest else float("inf")


def remove_unused_selected_sizes(tire_cache_root: Path, mesh_dir: Path, *, protect_seconds: float,
                                 now_ns: int | None = None) -> list[str]:
    """選んだ大きさの写しのうち、土台の車体の形の GLB が置き場（mesh_dir）に無く、protect_seconds より前に使った物を
    消す（2026-12-07）。消した鍵の一覧を返す。既定の大きさの写しには触らない。"""
    import time
    now_ns = time.time_ns() if now_ns is None else now_ns
    removed: list[str] = []
    for stem, (paths, chassis) in selected_size_groups(tire_cache_root).items():
        if (Path(mesh_dir) / chassis).is_file() or _idle_seconds(paths, now_ns) < protect_seconds:
            continue
        _remove_group(paths)
        removed.append(stem)
    return removed


# このプロセスで段ごとの道を使ったか（使ったなら、その道が書いた GLB を表示に使っているかもしれないので消さない）
_STAGED_PATH_USED = threading.Event()


def note_staged_path_used() -> None:
    """段ごとの道でタイヤの段を作った（このプロセスでは古い置き場を消さない）。"""
    _STAGED_PATH_USED.set()


def remove_legacy_stores(tire_cache_root: Path) -> None:
    """段ごとの道が書いた古い置き場を、裏の糸で消す（消せない物は残す。次に作れたときにまた消す）。

    このプロセスで段ごとの道を使ったときは消さない（その道の GLB を表示に使っているかもしれない）。
    """
    if _STAGED_PATH_USED.is_set():
        return
    root = Path(tire_cache_root)
    victims = [root / name for name in LEGACY_DIRS if (root / name).is_dir()]
    if not victims:
        return

    def run() -> None:
        for victim in victims:
            shutil.rmtree(victim, ignore_errors=True)
    threading.Thread(target=run, name="lo4fh6-tire-legacy-cleanup", daemon=True).start()


__all__ = ["COMPOUND_LOG", "COMPOUND_REQUIRED", "FEOW_LOG", "FEOW_REQUIRED", "FORMAT", "KEEP", "LEGACY_DIRS",
           "NORMAL_LOG", "NORMAL_REQUIRED", "REVISION", "STORE_DIR", "SingleAssemblyUnavailable", "build", "lookup",
           "note_staged_path_used", "remove_legacy_stores", "remove_unused_selected_sizes", "selected_size_groups",
           "stage_key", "store", "store_for"]
