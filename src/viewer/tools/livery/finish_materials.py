"""塗装の仕上げ（GameDB の仕上げの番号）ごとの、描画に使う材質の値と画像の記録（2026-11-29）。

部品（ボンネット・ウイング・Body_Secondary 等）の記録の仕上げが車体と違うとき、その部品を仕上げ自体の光り方
（光沢・金属度・上塗り・ラメ・2 色）で描くために、仕上げの番号ごとに次をまとめる。
- material_name・shader_family・game_material_parameters・viewer_candidate：車体の地の塗装
  （base_paint_material）と同じ決め方（release_safe_viewer_candidate）。
- pattern：模様の画像（BaseColorAlpha_Texture。迷彩・木目等）。一様の画像は持たない。虹色の仕上げ（プリズマカラー・亜鉛めっき）の
  色合いの表は地の色でないので持たない（iridescent_tint_unrendered）。
- rmao：光り方の画像（RoughMetalAO_Texture。R＝粗さ、G＝金属度、B＝陰）。一様の画像は持たない。
- normal：筋目・縞板の凹凸の法線（Normal_Tiling_Texture・Normal_Texture）。
- orange_peel：ゆず肌（上塗りの細かい波）の法線（OrangePeelNormal_Texture。材質の割当が無ければシェーダーの既定の画像）と
  強さ（OrangePeelStrength_floatVal）。塗装の系統（car_automotive_paint 等）だけが持つ（2026-11-29）。
画像は PNG に書き出さず、BC のまま Viewer の GPU へ渡す（swatch_passthrough。キャッシュは増えない）。
繰り返しは材質の U_Tiling・V_Tiling（無ければ IridescenceU/V_Tiling）、UV は UVChoice_OnCh1_OffCh2Bool
（真＝1 本目、偽・無し＝2 本目）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from . import part_material_fields as pmf

SCHEMA = "lo4fh6.finish-materials.v1"
PATTERN_PARAMETER = "BaseColorAlpha_Texture"
RMAO_PARAMETER = "RoughMetalAO_Texture"
NORMAL_PARAMETERS = ("Normal_Tiling_Texture", "Normal_Texture")
NORMAL_INTENSITY_PARAMETERS = ("Normal_Tiling_Intensity_floatVal", "Normal_Intensity_floatVal")
ORANGE_PEEL_TEXTURE = "OrangePeelNormal_Texture"
ORANGE_PEEL_STRENGTH = "OrangePeelStrength_floatVal"
TILING_PARAMETERS = (("U_Tiling_floatVal", "V_Tiling_floatVal"),
                     ("IridescenceU_Tiling_floatVal", "IridescenceV_Tiling_floatVal"))
# カーボン（car_carbonfiber・car_carbonfiber_user）の織り目（2026-12-07）：車体の塗装の道で描く部品ごとの仕上げ
# （メーカー指定色の項目の材質・Body_Secondary 等の記録の仕上げ）に、織り目の法線（WeaveNormal_Texture）と糸の向きの
# マスク（WeaveMask_Texture）・光り方の向きの強さ（AnisoStrength_floatVal）を付ける。UV と繰り返しは部品の道の
# carbon_weave と同じ（2 本目の UV、材質の U/V_Tiling）。車体の地の塗装の法線の道（1 本目・ClearCoatNormalU2/V2_Tiling）は
# 部品ごとに 1 本目の密度が違い、1392 のウイング・1069 の前のフェンダーで升が大きなぎざぎざ・市松になった（2026-12-07 の撮影）。
CARBON_FAMILIES = ("car_carbonfiber", "car_carbonfiber_user")
CARBON_NORMAL_PARAMETER = "WeaveNormal_Texture"
CARBON_MASK_PARAMETER = "WeaveMask_Texture"
CARBON_NORMAL_INTENSITY_PARAMETER = "WeaveNormal_Intensity_floatVal"
CARBON_ANISOTROPY_PARAMETER = "AnisoStrength_floatVal"
CARBON_MASK_MAX_SIZE = 512
PATTERN_MAX_SIZE = 1024
# 模様の画像が 16px 以下（例：Damascus の plainmetals_001_chrome）は色の平均だけの画像として扱い、模様にしない。
PATTERN_MIN_SIZE = 32


def _values(runtime: dict, content_root: Path, family: str, default_textures: dict | None = None) -> tuple[dict, dict]:
    """材質の値（ShaderBin の既定 → MaterialBin の上書き。すべての引数）と、画像の割当（引数の名前 → 参照）。

    仕上げの材質のシェーダー（car_standard_user 等）は usercustomizable.zip の中にあるので、材質の調べ
    （inspect_game_material_runtime）と同じ読み方（_shader_bundle・_ShaderValues）で、注目の値に絞らずに読む。
    default_textures を渡すと、シェーダーの既定の画像（引数の名前 → 参照）をそこへ入れる（ゆず肌の画像は既定の画像）。
    """
    from .material_runtime import (_ShaderValues, _material_source, _shader_bundle, _shader_refs_from_material,
                                   shader_texture_defaults)

    values = {name: item.get("value") for name, item in (runtime.get("effective_focus") or {}).items()
              if isinstance(item, dict)}
    try:
        data, _source = _material_source(content_root, str(runtime.get("material_path") or ""), None)
        _s, _m, _x, shader_data, xml_data = _shader_bundle(content_root, family, _shader_refs_from_material(data))
        shader = _ShaderValues(shader_data, xml_data)
        defaults = shader.defaults()
        overrides = shader.overrides(data)
        for name in shader.ids:
            value = overrides.get(name)
            value = value if value is not None else defaults.get(name)
            if value is not None:
                values[name] = value
        if default_textures is not None and (ORANGE_PEEL_TEXTURE in shader.texture_ids
                                             or CARBON_MASK_PARAMETER in shader.texture_ids):
            for row in shader_texture_defaults(shader_data, shader.root):
                if row.get("path"):
                    default_textures[str(row.get("parameter_name"))] = str(row.get("path"))
    except Exception:  # noqa: BLE001  読めなければ注目の値だけ（繰り返しは 1 になる）
        pass
    bindings = {str(row.get("parameter_name")): str(row.get("path"))
                for row in runtime.get("material_texture_bindings") or [] if row.get("path")}
    return values, bindings


def _repeat(values: dict) -> list[float]:
    # 虹色の仕上げ（IridescenceSwitchBool が真：プリズマカラー・亜鉛めっき）は、模様の画像を虹色の繰り返しで貼る
    order = TILING_PARAMETERS[::-1] if values.get("IridescenceSwitchBool") is True else TILING_PARAMETERS
    for names in order:
        tiling = pmf._tiling(values, names)
        if tiling:
            return tiling
    return [1.0, 1.0]


def _swatch(reader, game_ref: str | None, kind: str, max_size: int | None, min_size: int = 0) -> dict | None:
    """BC のまま渡す画像の記録（{file, swatch}）。一様・小さい・読めない画像は None。"""
    from .body_trim_default_color import _ref_sha
    from . import swatch_passthrough

    if not game_ref or pmf.is_flat_texture(game_ref):
        return None
    data = reader.read(game_ref)
    if data is None:
        return None
    sha = _ref_sha(reader, game_ref, data)
    entry = swatch_passthrough.source_entry(data, game_ref, reader.locate(game_ref), sha)
    if entry is None or max(int(entry["width"]), int(entry["height"])) < min_size:
        return None
    return {"file": f"{sha}-{kind}.swatch", "swatch": swatch_passthrough.descriptor(kind, [entry], max_size)}


def finish_material_row(material: dict, content_root: Path, reader) -> dict:
    """1 つの仕上げの行。material は _enrich_material_contract_from_runtime の結果（runtime_material 付き）。"""
    runtime = dict(material.get("runtime_material") or {})
    family = str(material.get("shader_family") or "")
    row = {
        "material_name": material.get("material_name"),
        "shader_family": family,
        "num_input_colors": material.get("num_input_colors"),
        "game_material_parameters": dict(material.get("game_material_parameters") or {}),
        "viewer_candidate": dict(material.get("viewer_candidate") or {}),
    }
    if not runtime.get("available"):
        return row
    default_textures: dict = {}
    values, textures = _values(runtime, content_root, family, default_textures)
    repeat = _repeat(values)
    channel = 0 if values.get(pmf.UV_CHOICE_PARAMETER) is True else 1
    peel = _orange_peel(reader, values, textures, default_textures, channel, repeat)
    if peel:
        row["orange_peel"] = peel
    # 虹色の仕上げ（IridescenceSwitchBool が真：プリズマカラー・亜鉛めっき）の画像は、ラメの色合いの表
    # （flaketintmap・tintmap）で、地の色ではない。地の色として貼ると派手な模様になった（2026-11-29、Car 2007・2467）。
    # 見る角度・ラメの描き方が分かるまで、画像は使わない（今までどおり単色）。
    iridescent = values.get("IridescenceSwitchBool") is True
    if iridescent:
        row["iridescent_tint_unrendered"] = True
        return row
    pattern = _swatch(reader, textures.get(PATTERN_PARAMETER), "rgba", PATTERN_MAX_SIZE, PATTERN_MIN_SIZE)
    if pattern:
        row["pattern"] = {**pattern, "uv_channel": channel, "repeat": repeat,
                          # 色の入力の無い仕上げ（迷彩・木目等）は画像の色そのもの、ある仕上げは記録の色に掛ける
                          "self_colored": material.get("num_input_colors") == 0}
    # 光り方の画像は模様の画像が無くても使う（Damascus は模様が 16px の一様の色で、筋は RMAO だけにある）
    rmao = _swatch(reader, textures.get(RMAO_PARAMETER), "rgba", PATTERN_MAX_SIZE, PATTERN_MIN_SIZE)
    if rmao:
        row["rmao"] = {**rmao, "uv_channel": channel, "repeat": repeat}
    if family in CARBON_FAMILIES:
        row.update(_carbon_weave(reader, values, textures, default_textures))
        return row
    normal_ref = next((textures.get(name) for name in NORMAL_PARAMETERS if textures.get(name)), None)
    normal = _swatch(reader, normal_ref, "normal", PATTERN_MAX_SIZE)
    if normal:
        intensity = next((pmf._number(values, name) for name in NORMAL_INTENSITY_PARAMETERS
                          if pmf._number(values, name) is not None), None)
        row["normal"] = {**normal, "uv_channel": channel, "repeat": repeat,
                         "intensity": max(0.0, min(4.0, intensity if intensity is not None else 1.0))}
    return row


def _carbon_weave(reader, values: dict, textures: dict, default_textures: dict) -> dict:
    """カーボンの織り目の法線（normal）と糸の向きのマスク（weave）。繰り返しが無い・画像が読めなければ付けない。

    UV・繰り返しは部品の道の carbon_weave と同じ（2 本目の UV・材質の U/V_Tiling）。weave は {file, swatch, uv_channel,
    repeat, anisotropy}。ページはそのマスクで、白い升と黒い升の光り方の向きを 90 度回す（installCarbonWeave と同じ決まり）。
    遠くで弱めるのはページの側。
    """
    repeat = pmf._tiling(values, pmf.CARBON_TILING_PARAMETERS)
    if not repeat:
        return {}
    found: dict = {}
    normal_ref = textures.get(CARBON_NORMAL_PARAMETER) or default_textures.get(CARBON_NORMAL_PARAMETER)
    normal = _swatch(reader, normal_ref, "normal", PATTERN_MAX_SIZE)
    if normal:
        intensity = pmf._number(values, CARBON_NORMAL_INTENSITY_PARAMETER)
        found["normal"] = {**normal, "uv_channel": pmf.CARBON_UV_CHANNEL, "repeat": repeat,
                           "intensity": max(0.0, min(4.0, intensity if intensity is not None else 1.0))}
    strength = pmf._number(values, CARBON_ANISOTROPY_PARAMETER)
    mask_ref = textures.get(CARBON_MASK_PARAMETER) or default_textures.get(CARBON_MASK_PARAMETER)
    mask = _swatch(reader, mask_ref, "mask-r", CARBON_MASK_MAX_SIZE) if strength and strength > 0.0 else None
    if mask:
        found["weave"] = {**mask, "uv_channel": pmf.CARBON_UV_CHANNEL, "repeat": repeat,
                          "anisotropy": round(max(0.0, min(1.0, strength)), 6)}
    return found


def _orange_peel(reader, values: dict, textures: dict, default_textures: dict, channel: int,
                 repeat: list[float]) -> dict | None:
    """ゆず肌の法線の画像と強さ。強さが 0・無い、画像が読めなければ None。"""
    strength = pmf._number(values, ORANGE_PEEL_STRENGTH)
    if strength is None or strength <= 0.0:
        return None
    ref = textures.get(ORANGE_PEEL_TEXTURE) or default_textures.get(ORANGE_PEEL_TEXTURE)
    peel = _swatch(reader, ref, "normal", PATTERN_MAX_SIZE)
    if not peel:
        return None
    return {**peel, "uv_channel": channel, "repeat": repeat, "strength": max(0.0, min(1.0, strength))}


def finish_materials_contract(codes, *, content_root: Path, catalog: dict[int, dict],
                              enrich: Callable[[dict], dict], manufacturer: dict[str, str] | None = None) -> dict:
    """仕上げの番号ごとの行（finish_material_row）。目録に無い・材質の無い番号は入れない。

    manufacturer（鍵 → 材質の場所。contract_manufacturer_materials）を渡すと、メーカー指定色の項目の材質の行も
    同じ表に入れる（鍵は "maker:材質名"。2026-12-07）。
    """
    from .body_trim_default_color import _TextureReader

    reader = _TextureReader(Path(content_root))
    finishes: dict[str, dict] = {}
    try:
        for code in sorted({int(c) for c in codes if type(c) is int and c > 0}):
            entry = catalog.get(code)
            if not entry or not entry.get("material_path"):
                continue
            try:
                finishes[str(code)] = finish_material_row(enrich(dict(entry)), Path(content_root), reader)
            except Exception as exc:  # noqa: BLE001  1 つの仕上げが読めなくても他は描く（理由は残す）
                finishes[str(code)] = {"error": f"{type(exc).__name__}: {exc}"}
        for key, path in sorted((manufacturer or {}).items()):
            name = path.replace("\\", "/").rsplit("/", 1)[-1]
            name = name[:-len(".materialbin")] if name.casefold().endswith(".materialbin") else name
            try:
                row = finish_material_row(enrich({"material_name": name, "material_path": path}),
                                          Path(content_root), reader)
                finishes[key] = {**row, "material_path": path}
            except Exception as exc:  # noqa: BLE001  読めない材質は今までどおり色だけで描く
                finishes[key] = {"error": f"{type(exc).__name__}: {exc}"}
    finally:
        close = getattr(reader, "close", None)
        if callable(close):
            close()
    return {"schema": SCHEMA, "finishes": finishes, "game_shader_gpu_verified": False}


def contract_finish_codes(contract: dict) -> set[int]:
    """目録で使う仕上げの番号（車体の地の塗装・部品ごとの仕上げ・塗る場所の記録）。"""
    codes: set[int] = set()
    base = contract.get("base_paint_material") or {}
    if type(base.get("finish_id")) is int:
        codes.add(base["finish_id"])
    proof = contract.get("source_paint_binding_diagnostics") or {}
    for row in (proof.get("carpaint_groups") or {}).values():
        if isinstance(row, dict) and "manufacturer_selector_raw" not in row and type(row.get("finish_code_raw")) is int:
            codes.add(row["finish_code_raw"])
    groups = contract.get("named_paint_groups") or {}
    for record in (groups.get("records_by_binding") or {}).values():
        finish = record.get("finish") if isinstance(record, dict) else None
        if isinstance(finish, dict) and type(finish.get("finish_code_raw")) is int:
            codes.add(finish["finish_code_raw"])
    return codes


def contract_manufacturer_materials(contract: dict) -> dict[str, str]:
    """メーカー指定色の塗装の部品が使う、項目の材質（鍵 manufacturer_material_key → 材質の場所。2026-12-07）。"""
    found: dict[str, str] = {}
    proof = contract.get("source_paint_binding_diagnostics") or {}
    for row in (proof.get("carpaint_groups") or {}).values():
        if not isinstance(row, dict) or "manufacturer_selector_raw" not in row:
            continue
        key, path = row.get("manufacturer_material_key"), row.get("finish_material_path")
        if isinstance(key, str) and key.startswith("maker:") and isinstance(path, str) and path:
            found.setdefault(key, path)
    return found
