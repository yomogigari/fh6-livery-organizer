"""タイヤの段の下ごしらえ（2026-11-23）。

タイヤの段（organizer_preview_bridge._source_tire_stage）は、車体の GLB に原本のタイヤを足すので、車体の形が
できるまで始められない。けれども、その中の重い所の多くは車体の形に依らない（原本のタイヤの ZIP の読み・GameDB の
寸法への形の合わせ・タイヤの材質の判定・法線と複合の画像の復号と PNG・側面文字の画像）。ここでは、それらを同じ関数で
先に求めて、同じプロセスの覚え（タイヤの段がそのまま使う物）と、共有の置き場（wheel-tire の Shared-Blobs と
Swatch-PNG-Index）に入れておく。

- 呼ぶのはタイヤの段の糸だけ（本番のタイヤの段は、同じ糸で下ごしらえの後に行う）。同じファイルへ 2 つの糸が同時に
  書くことはない。
- 求めた値は、本番と同じ入力の鍵（原本のファイルの識別・中身の SHA・寸法）で覚える。入力が違えば本番が求め直すので、
  結果は下ごしらえの有無に依らない。
- 失敗は無視する（本番が同じ処理で同じ理由のエラーを出す）。何を済ませたかを返す（記録用）。
"""
from __future__ import annotations

import time
import zipfile
from pathlib import Path


def warm_tire_stage_inputs(*, game_folder: Path, assembly: dict, tire_cache_root: Path) -> dict:
    """GameDB の車輪の組み立て（assembly）から、タイヤの段の車体に依らない所を先に済ませる。"""
    started = time.perf_counter()
    done: list[str] = []
    skipped: dict[str, str] = {}

    def step(name: str, function):
        try:
            value = function()
        except Exception as exc:  # noqa: BLE001  本番が同じ理由で止まる
            skipped[name] = f"{type(exc).__name__}: {exc}"[:200]
            return None
        done.append(name)
        return value

    from .source_tire_local_runtime import (
        _file_sha, _load_source_meshes, _original_tire_model_entries, _validated_assembly,
        remembered_morph_profile, resolve_installed_tire_archive,
    )
    from .source_tire_glb_bridge import KEYS
    from .vehicle_assets import resolve_fh6_cars_dir

    game_folder = Path(game_folder)
    parsed = step("assembly", lambda: _validated_assembly({"assembly": assembly}))
    if parsed is None:
        return {"seconds": round(time.perf_counter() - started, 3), "done": done, "skipped": skipped}
    model, dimensions, _centers = parsed
    archive = step("tire-archive", lambda: resolve_installed_tire_archive(game_folder, model))
    cars_dir = step("cars-dir", lambda: Path(resolve_fh6_cars_dir(game_folder)))
    if archive is None or cars_dir is None:
        return {"seconds": round(time.perf_counter() - started, 3), "done": done, "skipped": skipped}
    library = cars_dir / "_library"
    step("tire-archive-sha", lambda: _file_sha(archive))

    def morph_profiles() -> int:
        # _build_local_tire_glb と同じ ModelBin・同じ寸法で、形の合わせを先に求める（前後で 1 回ずつ）
        count = 0
        with zipfile.ZipFile(archive) as z:
            entries = _original_tire_model_entries(z, model)
            seen: set = set()
            for role in KEYS:
                entry = entries.get(role)
                axis = "front" if role.startswith("front") else "rear"
                if entry is None or (entry.filename.casefold(), axis) in seen:
                    continue
                seen.add((entry.filename.casefold(), axis))
                data = z.read(entry)
                meshes = _load_source_meshes(data, "L" if role.endswith("left") else "R")
                remembered_morph_profile(data, meshes, dimensions[role])
                count += 1
        return count

    step("morph-profiles", morph_profiles)

    from .source_tire_feow_auto import source_tire_feow_family, source_tire_text_report
    from .source_tire_mati_sidewall_preview import SourceTextTextureMissingError
    from .source_tire_original_normal import original_tire_normal_signed_eligible
    from .source_tire_composite import original_tire_compound_signed_eligible

    def text_report():
        try:
            return source_tire_text_report(archive, cars_dir)
        except SourceTextTextureMissingError:
            return None

    report = step("text-report", text_report)
    feow = step("feow-family", lambda: source_tire_feow_family(archive, report))
    step("normal-eligible", lambda: original_tire_normal_signed_eligible(archive, cars_dir))
    compound = step("compound-eligible", lambda: original_tire_compound_signed_eligible(archive, library))

    from .glb_delta import SHARED_DIR
    from .swatch_png_store import INDEX_DIR, swatch_png_store
    store = (Path(tire_cache_root) / SHARED_DIR, Path(tire_cache_root) / INDEX_DIR)
    with swatch_png_store(*store):
        step("normal-swatches", lambda: _warm_normal_swatches(archive, library))
        if compound:
            step("compound-swatches", lambda: _warm_compound_swatches(archive, library))
    if feow and isinstance(report, dict):
        step("feow-text-images", lambda: _warm_feow_text_images(archive, report, cars_dir, Path(tire_cache_root)))
    return {"seconds": round(time.perf_counter() - started, 3), "done": done, "skipped": skipped}


def _warm_normal_swatches(model_zip: Path, library: Path) -> int:
    """標準タイヤの法線の画像（_build_original_tire_normal_glb が使う物）を先に PNG にする。

    参照は、GLB に入るタイヤ（原本の LOD0 の Mesh）の MatI から、本番と同じ tire_original_normal_variant で決める。
    """
    from .source_tire_local_runtime import _load_source_meshes
    from .source_tire_original_normal import (
        _original_models, _original_swatch_images, _source_shader_proof, tire_original_normal_variant,
    )
    _model_sha, models = _original_models(model_zip)
    _shader_sha, shader_xml = _source_shader_proof(library, return_xml=True)
    refs: set[str] = set()
    for data, _blobs, materials in models.values():
        for mesh in _load_source_meshes(data, "L"):
            mati = materials.get(mesh["material_id"])
            if mati is None:
                continue
            refs.add(tire_original_normal_variant(bytes(mati.data), shader_xml, materials_zip=library / "Materials.zip",
                                                  shader_library=library)["reference"])
    if refs:
        # BC のまま渡す画像は PNG にしない（読むだけ。2026-11-23）
        from .source_tire_original_normal import SWATCH_PASSTHROUGH
        _original_swatch_images(library / "Textures.zip", refs, passthrough=SWATCH_PASSTHROUGH)
    return len(refs)


def _warm_compound_swatches(model_zip: Path, library: Path) -> int:
    """複合の材質の画像（_build_original_tire_compound_research の raw_swatches）を先に PNG にする。"""
    from .source_tire_composite import material_tiling, original_shader_xml, raw_swatches, source_matis
    from .source_tire_shader_binding import mati_bindings
    from .source_tire_texture_bridge import _texture_member
    xml, _shader_sha = original_shader_xml(library)
    material_tiling(library / "Materials.zip", xml)
    refs: set[str] = set()
    for mats in source_matis(model_zip).values():
        for _material_id, (_role, raw) in mats.items():
            for row in mati_bindings(raw, xml)["bindings"].values():
                if row["type"] == 6:
                    refs.add(_texture_member(row["value"]))
    if refs:
        from .source_tire_composite import SWATCH_PASSTHROUGH
        raw_swatches(library / "Textures.zip", refs, passthrough=SWATCH_PASSTHROUGH)
    return len(refs)


def _warm_feow_text_images(model_zip: Path, report: dict, cars_dir: Path, tire_cache_root: Path) -> int:
    """側面文字（FEOW）の 2 枚の原本画像を先に読んで復号し、同じプロセスで覚える（タイヤの段を 1 回の組み立てに
    まとめる道が使う original_text_images_from_game。2026-11-28 から途中の ZIP は書かない）。"""
    from .source_tire_feow_auto import installed_original_textures_archive, original_text_images_from_game
    from .source_tire_mati_sidewall_preview import source_manifest
    manifest, _lookup = source_manifest(model_zip, report)
    return len(original_text_images_from_game(installed_original_textures_archive(cars_dir), manifest))
