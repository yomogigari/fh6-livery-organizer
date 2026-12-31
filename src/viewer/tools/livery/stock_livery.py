"""純正のペイントの地の模様（2026-12-13）。

最初から純正のペイントが付いている車（1974 Mazda #123 Mad Mike 808 Wagon 'FURSTY'＝Car 4145 等）は、工場出荷色の
先頭の項目（Body・Hood・Mirror・Wing 等）の材質が、車種ごとの carColors/<車>_BaseLivery.materialbin になっている。
この材質はシェーダー car_automotive_paint で、BaseColorAlpha_Texture に車の ZIP の中の焼き込みの画像
（Textures/Livery/Swatches/<車>_Livery_002_BaseColorAlpha_*.swatchbin）を持つ。ふつうの車の塗装の材質では、
この画像の欄は平らな画像（flat_texture_*）で、ゲームは利用者のペイント（バイナル）の画像をここに描く。

純正の模様の画像は、純正の模様の板と同じく UV の CH1（GLB の TEXCOORD_0）でそのまま貼る（4145 で、扉の「123」・
フェンダーの輪の形が、扉・フェンダーの部品の UV の範囲とそろう。利用者のペイントの模様の UV（TEXCOORD_3）とは合わない）。

見せるのは、純正の模様の板（factory_livery_stickers）と同じ条件（デザインの層が 0 で、記録がメーカー指定）で、
地の塗装の材質がこの画像を持つときだけ。ペイント無しで開いた車は、利用者が「純正のペイント」を外せる
（plain_paint の stock_livery が "off"。外すと板も出さない）。

純正の模様の材質が先頭の項目（Body 等）でなく、ほかの項目にある車もある（2026-12-15）：Stripes（2574 Warthog・
2871 Maverick）、Stripes2（4090 Lancer Evo VI・4147 Giulia GTAm）、Body_SecondaryColor（4197 Miata）。これらは
その項目のスロットに結び付いた塗装の部品に、その項目の材質の画像を同じ UV で貼る（契約の layers。1 つの項目が 1 つ）。

模様の UV は 0〜1 を超えて繰り返す部品がある（4197 Miata の屋根・ボンネットは 2.7×3 程度。花柄を敷き詰める）ので、
ページは画像を繰り返しで貼る（2026-12-15）。材質が平らでない RoughMetalAO_Texture（R＝粗さ・G＝金属度）を持つときは
（4232 Cayman WTA の模様は金属の赤）、その画像も書き出し（layers[].rmao）、ページは模様の透明度の分だけ粗さ
（R＋Roughness_Shift）・金属度（G）に効かせる。

地の塗装の材質がカーボン（car_carbonfiber）の純正の模様もある（2026-12-26。4313 の 917 LH Forza Edition）：白い塗装の
画像を、別の透明度の画像（Alpha_Texture）の白い所にだけ描き、黒い所はカーボンを見せる（carbon_mask）。透明度が模様の画像の A だけにある車も同じ
（2177・2996・3554・3744。見本の色でなくカーボンの色を見せる）。
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

SCHEMA = "lo4fh6.stock-livery.v1"
# 地の塗装の材質の、模様の画像の欄の名前（car_automotive_paint 系）
TEXTURE_PARAMETER = "BaseColorAlpha_Texture"
# 模様の材質の光り方の画像（R＝粗さ・G＝金属度・B＝陰）と、粗さに足す値
RMAO_PARAMETER = "RoughMetalAO_Texture"
ROUGHNESS_SHIFT_PARAMETER = "Roughness_Shift_floatVal"
# 透明度で部品を切り抜く印と、別の透明度の画像（2026-12-22）。car_automotive_paint の PSO（ShadowDepth・FPlusPlus を
# dxc で読んだ）は、AlphaTransparencyBool が真なら、BaseColorAlpha の A × Alpha_Texture の R（同じ UV の TEXCOORD0）を
# 0.5 で切り、下回る画素を描かない（discard）。偽なら透明度を 1 とみなし切らない。
ALPHA_TRANSPARENCY_PARAMETER = "AlphaTransparencyBool"
ALPHA_TEXTURE_PARAMETER = "Alpha_Texture"
# カーボンの上に純正の模様を描く印（2026-12-26）。car_carbonfiber の PSO（CarRTBuffer を dxc で読んだ）は、模様の覆う割合を
# UniqueLiverySwitchBool が偽なら 0、真なら MaskedLiveryBool が偽で 1、真で BaseColorAlpha の A × Alpha_Texture の R
# （同じ UV の TEXCOORD0）を 0.5 の前後で鋭く分けた値にする。割合 0 の所はカーボンの織り目のまま（切り抜かない）。
CARBON_FAMILY = "car_carbonfiber"
UNIQUE_LIVERY_PARAMETER = "UniqueLiverySwitchBool"
MASKED_LIVERY_PARAMETER = "MaskedLiveryBool"
# 地の色（線形の RGB。UserColorOverrideBool が偽のとき使う）
PAINT_COLOR_PARAMETER = "PaintColorColorParam"
# 模様の UV（GLB の TEXCOORD_0）
UV_CHANNEL = 0
# 純正の模様でない、どの車にもある模様の材質（ステッカーだけ・独自・透過。plain_paint と同じ）
GENERIC_LIVERY_MATERIALS = ("livery_sticker", "livery_custom", "livery_transmissive")


def _is_flat(reference: str) -> bool:
    """平らな画像（flat_texture_*。模様の無い既定の画像）か。"""
    name = reference.replace("\\", "/").rsplit("/", 1)[-1].casefold()
    return name.startswith("flat_texture")


def texture_reference(material: dict | None) -> str:
    """地の塗装の材質（契約の base_paint_material）が持つ純正の模様の画像の参照。無ければ空。"""
    runtime = (material or {}).get("runtime_material") if isinstance(material, dict) else None
    if not isinstance(runtime, dict) or not runtime.get("available"):
        return ""
    for row in runtime.get("material_texture_bindings") or []:
        if not isinstance(row, dict) or row.get("parameter_name") != TEXTURE_PARAMETER:
            continue
        path = str(row.get("path") or "")
        if path and not _is_flat(path):
            return path
    return ""


def is_stock_livery_material(path: str) -> bool:
    """工場出荷色の項目の材質が、その車の純正の模様の材質（<車>_BaseLivery・<車>_livery_001・xraid_livery 等）か。"""
    stem = str(path or "").replace("\\", "/").rsplit("/", 1)[-1].casefold()
    stem = stem[:-len(".materialbin")] if stem.endswith(".materialbin") else stem
    return "livery" in stem and stem not in GENERIC_LIVERY_MATERIALS


def rmao_reference(runtime: dict | None) -> tuple[str, float]:
    """模様の材質の光り方の画像（平らでない RoughMetalAO_Texture）の参照と Roughness_Shift。無ければ ("", 0)。"""
    if not isinstance(runtime, dict) or not runtime.get("available"):
        return "", 0.0
    path = next((str(row.get("path") or "") for row in runtime.get("material_texture_bindings") or []
                 if isinstance(row, dict) and row.get("parameter_name") == RMAO_PARAMETER), "")
    if not path or _is_flat(path):
        return "", 0.0
    value = ((runtime.get("effective_focus") or {}).get(ROUGHNESS_SHIFT_PARAMETER) or {}).get("value")
    shift = float(value) if type(value) in (int, float) and -1.0 <= float(value) <= 1.0 else 0.0
    return path, shift


def _effective_parameters(runtime: dict | None, material_path: str, content_root: Path | None,
                          vehicle_archive: Path | None, families: str = "car_automotive_paint") -> dict | None:
    """模様の材質（families で始まるシェーダー。既定は car_automotive_paint 系）の、親→材質の順に重ねた値（名前 → {"value": 値}）。読めなければ None。"""
    if not isinstance(runtime, dict) or not runtime.get("available") or content_root is None:
        return None
    family = str(runtime.get("shader_family") or "")
    if not family.startswith(families):
        return None
    try:
        from .material_runtime import _material_source
        from .wheel_default_paint import _layer_overrides, _mtpr_blobs, _shader_parameter_names
        from .body_trim_default_color import _layer_overrides_tolerant
        names = _shader_parameter_names(Path(content_root), family)
        archive = Path(vehicle_archive) if vehicle_archive is not None else None
        blobs = []
        parent = str(runtime.get("resolved_material_path") or "")
        if parent and parent.casefold() != material_path.casefold():
            blobs += _mtpr_blobs(_material_source(Path(content_root), parent, archive)[0])
        blobs += _mtpr_blobs(_material_source(Path(content_root), material_path, archive)[0])
        effective: dict = {}
        try:
            _layer_overrides(effective, names, blobs)
        except Exception:  # noqa: BLE001  型の読めない値があれば、色・数値・印だけを重ねる読み方
            effective = {}
            _layer_overrides_tolerant(effective, names, blobs)
    except Exception:  # noqa: BLE001  読めなければ使わない（推測しない）
        return None
    return effective


def alpha_cutout_reference(runtime: dict | None, material_path: str, content_root: Path | None,
                           vehicle_archive: Path | None) -> tuple[bool, str]:
    """模様の材質が透明度で部品を切り抜くか（AlphaTransparencyBool。親→材質の順に重ねた値、無ければシェーダーの既定の
    偽）と、別の透明度の画像（Alpha_Texture）の参照。読めなければ (False, "")（今までどおり切り抜かない）。"""
    if not isinstance(runtime, dict) or not runtime.get("available") or content_root is None:
        return False, ""
    alpha_ref = next((str(row.get("path") or "") for row in runtime.get("material_texture_bindings") or []
                      if isinstance(row, dict) and row.get("parameter_name") == ALPHA_TEXTURE_PARAMETER), "")
    effective = _effective_parameters(runtime, material_path, content_root, vehicle_archive)
    if effective is None:
        return False, ""
    enabled = (effective.get(ALPHA_TRANSPARENCY_PARAMETER) or {}).get("value") is True
    return enabled, (alpha_ref if enabled else "")


def carbon_mask(runtime: dict | None, material_path: str, content_root: Path | None,
                vehicle_archive: Path | None) -> tuple[bool, str]:
    """カーボンの地に、模様を透明度の形で重ねる材質か（2026-12-26）と、別の透明度の画像（Alpha_Texture。白一色・無しは空）。

    当たるのは、シェーダーが car_carbonfiber で UniqueLiverySwitchBool が真の物。MaskedLiveryBool は、材質に書いていなければ
    シェーダーの既定の真（part_material_fields の MASKED_LIVERY の説明）。読めない物は (False, "")（今までどおり）。
    """
    if not isinstance(runtime, dict) or not runtime.get("available") or runtime.get("shader_family") != CARBON_FAMILY:
        return False, ""
    effective = _effective_parameters(runtime, material_path, content_root, vehicle_archive, CARBON_FAMILY)
    if effective is None or (effective.get(UNIQUE_LIVERY_PARAMETER) or {}).get("value") is not True \
            or (effective.get(MASKED_LIVERY_PARAMETER) or {}).get("value", True) is not True:
        return False, ""
    reference = next((str(row.get("path") or "") for row in runtime.get("material_texture_bindings") or []
                      if isinstance(row, dict) and row.get("parameter_name") == ALPHA_TEXTURE_PARAMETER), "")
    return True, "" if _is_flat(reference) else reference


def carbon_ground_hex(runtime: dict | None) -> str:
    """カーボンの地の表示の色（織り目の 2 色 WeaveColorTintA／B の平均、sRGB の #rrggbb。部品のカーボンと同じ決め方）。無ければ空。"""
    from .finish_display_color import carbon_display_hex
    focus = (runtime or {}).get("effective_focus") or {}
    first, second = ((focus.get(f"WeaveColorTint{name}ColorParam") or {}).get("value") for name in "AB")
    return (carbon_display_hex(None, False, first, second) or "")[:7]


def cutout_color_reference(runtime: dict | None, material_path: str, content_root: Path | None,
                           vehicle_archive: Path | None) -> tuple[str, str]:
    """模様の画像（BaseColorAlpha_Texture）を持たず、地の色（PaintColor）を透明度の画像（Alpha_Texture）の形で
    切り抜いて描く材質の (透明度の画像の参照, 地の色の sRGB #rrggbb)。当たらなければ ("", "")（2026-12-23）。

    268 Porsche 944 Turbo の Stripes の項目の材質 POR_944_livery_black／white（car_automotive_paint）は、
    AlphaTransparencyBool が真で、Alpha_Texture が後ろの帯の「PORSCHE」の文字の縁取り（por_emblem_005_alpha）、
    PaintColor が黒（白）、ラメの量 0。模様の画像の欄はシェーダーの既定のまま。ゲームはこの塗る場所の部品（後ろの帯の板
    bodyLivery_a）を、この材質の黒（白）で文字の形に切り抜いて描く。
    """
    enabled, alpha_ref = alpha_cutout_reference(runtime, material_path, content_root, vehicle_archive)
    if not enabled or not alpha_ref or _is_flat(alpha_ref):
        return "", ""
    effective = _effective_parameters(runtime, material_path, content_root, vehicle_archive) or {}
    if (effective.get("UserColorOverrideBool") or {}).get("value") is True:
        return "", ""
    color = (effective.get(PAINT_COLOR_PARAMETER) or {}).get("value")
    if not isinstance(color, (list, tuple)) or len(color) < 3 \
            or not all(type(item) in (int, float) for item in color[:3]):
        return "", ""

    def srgb(value: float) -> int:
        value = max(0.0, min(1.0, float(value)))
        value = value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1.0 / 2.4) - 0.055
        return max(0, min(255, round(value * 255.0)))
    return alpha_ref, "#" + "".join(f"{srgb(item):02x}" for item in color[:3])


def _read_runtime(material_path: str, content_root: Path | None, vehicle_archive: Path | None) -> dict:
    """材質の場所から材質を読む（車の ZIP は Path で渡す）。読めなければ空。"""
    if not material_path or content_root is None or vehicle_archive is None:
        return {}
    from .material_runtime import inspect_game_material_runtime
    try:
        return inspect_game_material_runtime(Path(content_root), material_path, vehicle_archive=Path(vehicle_archive))
    except Exception:  # noqa: BLE001  読めなければ純正の模様を出さないだけ
        return {}


def stock_livery_contract(material: dict | None, stickers: dict | None, *, content_root: Path | None,
                          vehicle_archive: Path | None, texture_dir: Path | None, model_code: str = "",
                          turned_off: bool = False,
                          slot_entries: list[tuple[list[str], str]] | None = None) -> dict:
    """描画の契約 stock_livery を作る。

    material は契約の base_paint_material、stickers は factory_livery_stickers（見せるか・メーカー指定の結び付き）。
    slot_entries は、選んだ工場出荷色のほかの項目の (スロット名の並び, 材質の場所)。純正の模様の材質の項目だけを使う。
    画像は透明度つきの PNG で texture_dir（車種ごとの部品の画像の置き場）に書き、名前を texture.file に入れる。
    結び付き（bindings）は、その項目のスロット（Body 等）のうち、記録がメーカー指定の物（大文字 16 桁）。
    layers に項目ごとの {slots, material_path, bindings, texture} を入れる。bindings・texture の最上段は、
    すべての層の結び付きと先頭の層の画像（古いページ向け）。
    """
    result: dict[str, Any] = {"schema": SCHEMA, "visible": False, "turned_off": bool(turned_off),
                              "bindings": [], "texture": None, "layers": []}
    from .named_paint_groups import paint_group_binding_hex
    selected = {str(value).upper() for value in (stickers or {}).get("selected_bindings") or []}
    candidates: list[tuple[list[str], str, str, dict, str]] = []
    base_slots = [str(name) for name in ((material or {}).get("material_slots") or []
                                         if isinstance(material, dict) else []) if str(name)]
    material_path = str((material or {}).get("material_path") or "") if isinstance(material, dict) else ""
    runtime = (material or {}).get("runtime_material") if isinstance(material, dict) else None
    if not (isinstance(runtime, dict) and runtime.get("available")):
        # 契約の材質が読めていないときだけ読み直す（古い形の契約・読み取りの失敗）
        runtime = _read_runtime(material_path, content_root, vehicle_archive)
    reference = texture_reference({"runtime_material": runtime})
    if reference:
        candidates.append((base_slots, material_path, reference, runtime, ""))
    taken = {name.casefold() for name in base_slots}
    for names, path in slot_entries or []:
        names = [str(name) for name in names if str(name)]
        if not names or any(name.casefold() in taken for name in names) or not is_stock_livery_material(path):
            continue
        slot_runtime = _read_runtime(str(path), content_root, vehicle_archive)
        reference = texture_reference({"runtime_material": slot_runtime})
        color_hex = ""
        if not reference:
            # 模様の画像が無く、地の色を透明度の画像の形で切り抜く材質（268 の Stripes。2026-12-23）
            reference, color_hex = cutout_color_reference(slot_runtime, str(path), content_root, vehicle_archive)
        if reference:
            taken.update(name.casefold() for name in names)
            candidates.append((names, str(path), reference, slot_runtime, color_hex))
    if not candidates:
        result["reason"] = "no-stock-livery-texture"
        return result
    result["available"] = True
    layers = []
    rmao_refs = []
    cutouts = []
    for slots, path, reference, layer_runtime, color_hex in candidates:
        bindings = sorted({paint_group_binding_hex(name) for name in slots} & selected)
        layers.append({"slots": slots, "material_path": path, "reference": reference, "bindings": bindings,
                       "texture": None, "rmao": None})
        if color_hex:
            layers[-1]["color_hex"] = color_hex
        on_carbon, carbon_ref = carbon_mask(layer_runtime, path, content_root, vehicle_archive)
        ground = carbon_ground_hex(layer_runtime) if on_carbon else ""
        if ground:
            # 模様を重ねない所に見せるカーボンの色。工場出荷色の見本の色（4313 は白）は、模様の塗装の色なので使わない
            layers[-1]["ground_hex"] = ground
        rmao_refs.append(rmao_reference(layer_runtime))
        cutout, alpha_ref = alpha_cutout_reference(layer_runtime, path, content_root, vehicle_archive)
        # カーボンの地：透明度の画像の形で重ねるだけで、部品は切り抜かない（2026-12-26）
        cutouts.append((cutout, alpha_ref or (carbon_ref if ground else "")))
    result["layers"] = layers
    result["bindings"] = sorted({binding for layer in layers for binding in layer["bindings"]})
    if turned_off:
        result["reason"] = "turned-off"
        return result
    if not (isinstance(stickers, dict) and stickers.get("visible") is True and result["bindings"]):
        result["reason"] = "design-has-layers-or-no-manufacturer-record"
        return result
    if content_root is None or vehicle_archive is None or texture_dir is None:
        result["reason"] = "texture-output-unavailable"
        return result
    from .body_trim_default_color import _TextureReader, _export_factory_livery_png
    failures = []
    try:
        with zipfile.ZipFile(vehicle_archive) as archive:
            reader = _TextureReader(Path(content_root), archive, model_code or Path(vehicle_archive).stem)
            for layer, (rmao_ref, shift), (cutout, alpha_ref) in zip(layers, rmao_refs, cutouts):
                if not layer["bindings"]:
                    continue
                try:
                    # 切り抜く材質は、別の透明度の画像の R を模様の A に掛けて書き出す（純正の模様の板と同じ）
                    # 地の色だけの層（color_hex）は、透明度の画像を色の画像の代わりに読み、色をその一色にする
                    file = _export_factory_livery_png(reader, layer["reference"], Path(texture_dir),
                                                      alpha_ref or None, layer.get("color_hex") or None)
                except (OSError, ValueError, KeyError) as exc:
                    failures.append(f"texture-unreadable: {type(exc).__name__}")
                    continue
                if not file:
                    failures.append("texture-unavailable")
                    continue
                layer["texture"] = {"file": file, "uv_channel": UV_CHANNEL, "flip_v": False,
                                    "reference": layer["reference"], "wrap": "repeat"}
                if cutout:
                    # ページは、この層の部品の模様の透明度が 0.5 を下回る画素を描かない（ゲームの discard と同じ）
                    layer["alpha_cutout"] = True
                if alpha_ref:
                    layer["alpha_texture"] = alpha_ref
                if rmao_ref:
                    try:
                        rmao_file = _export_factory_livery_png(reader, rmao_ref, Path(texture_dir))
                    except (OSError, ValueError, KeyError):
                        rmao_file = None
                    if rmao_file:
                        layer["rmao"] = {"file": rmao_file, "reference": rmao_ref, "roughness_shift": shift}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        result["reason"] = f"texture-unreadable: {type(exc).__name__}"
        return result
    shown = [layer for layer in layers if layer["texture"]]
    if not shown:
        result["reason"] = failures[0] if failures else "texture-unavailable"
        return result
    result["bindings"] = sorted({binding for layer in shown for binding in layer["bindings"]})
    result.update({"visible": True, "texture": shown[0]["texture"]})
    return result
