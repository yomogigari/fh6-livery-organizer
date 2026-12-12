"""ナンバープレート（シェーダー retro_licenseplate_base・retro_licenseplate_atlas）の画像と下の段の字（2026-11-29）。

原本の作り（全 653 車種の ZIP と Car 3359 AUD_Etron_18 の PlateJPN_White301_a.modelbin で確かめた）：
- 板は日本の形だけ（platejpn_white301_a が 500 車種、ほかに white501・white101・yellow501・ForzaEdition 等）。
- 画像の割当は親の MaterialBin（_fmnext/plates/platejpn_*.materialbin）の MTPR にある。引数の名前は ShaderBin の
  名前の表で DiffuseATexture・NormalTexture・CH1MaskTexture（ShaderBin の XML の Texture の一覧には
  CH1MaskTexture しか無いので、今までの割当の一覧 material_texture_bindings には出ない）。
- 地の板（base）：UV0 が DiffuseATexture（plate_jpn_base_diff、512×256、4 段の色の組）の中の「日本」と数字を直に指す。
  どの段（色の組）・どの数字かは ModelBin の UV が決める（White301 なら 1 段目の白地緑字の「3」「0」「1」）。
- 字の板（atlas）：8 つの四角（下の段の 8 欄）の UV0 はどれも 8×8 の升の (0, 0) を指し、TEXCOORD_3 の u が欄の番号
  （u×8 の整数部。読む向きの左から 0〜7）。材質に升の番号の引数は無い。ゲームは欄ごとの升の番号（プレイヤーの
  設定の字）で UV0 をずらして字を選ぶ。形は CH1MaskTexture（plate_jpn_atlas_opac）の R（CH1OpacitySwitchBool）。
Viewer では、字の板の UV0 を欄ごとに升の分だけずらして同じことをする（記録の plate_characters）。
"""
from __future__ import annotations

PLATE_FAMILIES = frozenset({"retro_licenseplate_base", "retro_licenseplate_atlas"})
ATLAS_FAMILY = "retro_licenseplate_atlas"
DIFFUSE_PARAMETER = "DiffuseATexture"
NORMAL_PARAMETER = "NormalTexture"
MASK_PARAMETER = "CH1MaskTexture"
MASK_SWITCH = "CH1OpacitySwitchBool"
TEXTURE_PARAMETERS = (DIFFUSE_PARAMETER, NORMAL_PARAMETER, MASK_PARAMETER)

# 日本の字の画像（plate_jpn_atlas_*_diff、1024×1024 の 8×8 の升）の並び。左上から行ごと。
# 「□」は和風のアイコン（2 つの絵を縦に重ねた升）で、字としては選ばない。
JPN_ATLAS_GRID = (8, 8)
JPN_ATLAS_LAYOUT = (
    "01234567"
    "89いえき□□□"
    "ABCDEFGH"
    "IJKLMNOP"
    "QRSTUVWX"
    "YZまならみちせ"
    "とゆめつ,()□"
    "□□□;:.・-"
)
JPN_ATLAS_TEXTURE_WORD = "plate_jpn_atlas"
# 下の段の欄の数（ゲームの設定で 8 マス。字の板の四角も 8 つ）
PLATE_SLOTS = 8
# 下の段の字。ゲームの既定は「HR-ZN」だが、Viewer では「LO4FH6」にする（2026-11-29 の指示）。
DEFAULT_PLATE_TEXT = "LO4FH6"
# 空きの欄の UV（升 (0, 0) の左上の角。形の画像の R が 0 で、何も写らない）
BLANK_UV = (0.002, 0.002)


# 地の板の法線の画像（plate_jpn_base_nrml）の形式は符号付きの BC5（SwatchBin の形式の番号 6）。値は 0.22〜0.81 で、
# 平らな所が 0.53。原本のシェーダー（retro_licenseplate_base の CarLightScenario の DXIL）は、画像の形式によらず
# 取った値の xy に 2 を掛けて 1 を引き（平らな所が 0.06）、G を反転して Z を作り直す（Normal_UVTiling の既定 1×1）。
# 字の板（plate_jpn_atlas_nrml）は符号なしの BC5 で、今までの読み方がその式と同じになる。2026-12-06。
SIGNED_NORMAL_ENCODING = 6


def shader_normal_from_signed(image):
    """符号付きの BC5 を今までどおり復号した法線の RGB（R・G＝(値×0.5＋0.5)×255）を、シェーダーの読み方
    （xy＝2×値−1）の法線の RGB にする。R・G は 2×R−255（0〜255 に収める）、B は新しい xy から作り直す正の Z。"""
    import numpy as np
    from PIL import Image
    rgb = np.asarray(image.convert("RGB"), dtype=np.int32)
    xy = np.clip(2 * rgb[..., :2] - 255, 0, 255)
    vector = xy.astype(np.float64) / 127.5 - 1.0
    z = np.sqrt(np.clip(1.0 - vector[..., 0] ** 2 - vector[..., 1] ** 2, 0.0, 1.0))
    out = np.empty(rgb.shape[:2] + (3,), dtype=np.uint8)
    out[..., :2] = xy.astype(np.uint8)
    out[..., 2] = np.round((z * 0.5 + 0.5) * 255.0).astype(np.uint8)
    return Image.fromarray(out)


def parameter_hash_hex(crc_hex: str) -> str:
    """名前の表の CRC（little-endian の数の 8 桁）を、原本のバイトの並びの 16 進にする。"""
    return bytes.fromhex(crc_hex)[::-1].hex()


def texture_refs(names: dict[str, str], blobs: list[bytes], decode) -> dict[str, str]:
    """板の画像の参照（引数の名前 → Game:\\ の道）。後の blob（MatI）が先の blob（親の MaterialBin）を上書きする。

    names：ShaderBin の名前の表（CRC → 名前）。decode：material_runtime.decode_material_texture_override。
    """
    by_name = {name: crc for crc, name in names.items()}
    refs: dict[str, str] = {}
    for parameter in TEXTURE_PARAMETERS:
        crc = by_name.get(parameter)
        if not crc:
            continue
        for blob in blobs:
            found = decode(blob, parameter_hash_hex(crc))
            if found and found.get("path"):
                refs[parameter] = str(found["path"])
    return refs


def atlas_cells(text: str = DEFAULT_PLATE_TEXT, slots: int = PLATE_SLOTS) -> list[int] | None:
    """下の段の字を、欄ごとの升の番号（空きは -1）にする。字を真ん中に寄せる。使えない字・長すぎれば None。"""
    cells = []
    for char in text:
        index = JPN_ATLAS_LAYOUT.find(char)
        if char == "□" or index < 0:
            return None
        cells.append(index)
    if not cells or len(cells) > slots:
        return None
    left = (slots - len(cells)) // 2
    return [-1] * left + cells + [-1] * (slots - len(cells) - left)


def plate_characters(diffuse_ref: str | None, text: str = DEFAULT_PLATE_TEXT) -> dict | None:
    """字の板の記録（plate_characters）。字の画像が日本の並びでなければ None（並びを知らないので字を選べない）。"""
    if not diffuse_ref or JPN_ATLAS_TEXTURE_WORD not in diffuse_ref.replace("\\", "/").casefold():
        return None
    cells = atlas_cells(text)
    if cells is None:
        return None
    return {"text": text, "cells": cells, "grid": list(JPN_ATLAS_GRID), "slot_uv_channel": 3,
            "blank_uv": list(BLANK_UV), "layout": "jpn-atlas-8x8"}
