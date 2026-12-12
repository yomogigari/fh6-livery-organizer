"""部品の材質の記録（body_trim_colors.groups の record）に足す値を決める。

足す値：ガラスの不透明度、発光の色、切り抜き・半透明、鏡、色を解けない材質の種類ごとの既定値、カーボンの織り目、
ブレーキのディスクの画像。値を決められない項目は出さない（ページは項目が無ければ今までどおり描く）。

形は二つに分ける（後で自前の部品へ移すときの境目）。
- 復号：バイト列（と幅・高さ）だけを受け、数値の一覧か単純な dict を返す純粋な関数。ZIP・ファイルを開かない。
  decode_dfpr_records（ShaderBin の既定値の記録）・decode_texture_channel（画像の 1 チャンネル）・
  channel_summary（そのチャンネルの最小・最大・平均）・mask_png_bytes（1 チャンネルの PNG）。
- 決め方：材質の種類→既定の値などの表（定数）と、引数の値（JSON にそのまま出せる値）から、record に足す項目を返す。
  浮動小数は ROUND_DIGITS 桁に丸める。

引数の名前は、実原本（Content/media/cars/_library/shaders の各 ShaderBin の XML）で確かめたもの。
"""
from __future__ import annotations

import io
import struct

ROUND_DIGITS = 4
COLOR_ORIGIN_FAMILY_DEFAULT = "family-default"

# --- 引数の名前（実原本の ShaderBin の XML の parametername） ---
UV_CHOICE_PARAMETER = "UVChoice_OnCh1_OffCh2Bool"
# ガラス：car_glass・car_glass_detailed の Opacity_floatVal（既定 0.005）。car_glass_detailed は DualOpacityOnOffBool が
# 真のとき OpacityB_floatVal も使う。不透明度の画像の引数は Alpha_Texture（car_glass_detailed）。
GLASS_OPACITY_PARAMETER = "Opacity_floatVal"
GLASS_OPACITY_B_PARAMETER = "OpacityB_floatVal"
GLASS_DUAL_OPACITY_SWITCH = "DualOpacityOnOffBool"
OPACITY_TEXTURE_PARAMETER = "Alpha_Texture"
# 発光：car_standard_emissive・car_glass・car_glass_detailed・car_lens の EmissiveColor_TintColorParam と
# Emissive_Intensity_floatVal。ガラスは Emissive_SwitchBool が真のときだけ光る。
EMISSION_COLOR_PARAMETER = "EmissiveColor_TintColorParam"
EMISSION_INTENSITY_PARAMETER = "Emissive_Intensity_floatVal"
GLASS_EMISSION_SWITCH = "Emissive_SwitchBool"
# 発光のきっかけ（どのライトで光るか）：同じ系統の Emissive_TriggerCarLightParam（整数）。値の意味は原本に名前が無く、
# 部品の置き場所と Xbox の画像から読む（13＝前照灯、69＝尾灯と制動灯を兼ねる灯、0＝制動灯だけ、1＝後退灯 等）。
# 記録には数のまま出し、どれを点けるかはページが決める。
EMISSION_TRIGGER_PARAMETER = "Emissive_TriggerCarLightParam"
# 切り抜き・半透明：car_label は UseAlphaBlendBool（半透明）・UseAlphaTestBool（切り抜き）、ほかの
# car_standard・car_standard_coated・car_standard_fabric・car_standard_emissive・car_automotive_paint・
# car_carbonfiber・car_metal_colorshift・car_reflector は AlphaTransparencyBool。先に真になったものを使う。
ALPHA_MODE_SWITCHES = (("UseAlphaBlendBool", "blend"), ("UseAlphaTestBool", "cutout"),
                       ("AlphaTransparencyBool", "cutout"))
# 切り抜きのしきい値の引数は car_tinthack の alphaTest_floatVal だけ。ほかの系統の ShaderBin には無いので、
# 参照製品の切り抜きの判定（0.5 未満を捨てる）に合わせる。
ALPHA_CUTOFF_PARAMETER = "alphaTest_floatVal"
DEFAULT_ALPHA_CUTOFF = 0.5
ALPHA_TILING_SWITCH = "OverrideAlphaTiling_Value"
ALPHA_TILING_PARAMETER = "AlphaTilingOverrideVector2"
# car_standard 系の UV の繰り返し（2026-11-23）：画像ごとの上書きの印が真ならその値、無ければ材質の共通の
# U_Tiling_floatVal・V_Tiling_floatVal（参照製品も car_standard・_coated・_emissive・_fabric で同じ決め方）。以前は
# 上書きが無いと 1 にしていたので、網・ハニカムの模様が部品全体に 1 枚だけ引き伸ばされていた（Car 4354 の
# ptn_grilldiamond は 20 回、Car 3359 の ptn_grillhexagon は 30 回）。
STANDARD_UV_FAMILIES = frozenset({"car_standard", "car_standard_coated", "car_standard_emissive", "car_standard_fabric"})
COMMON_TILING_PARAMETERS = ("U_Tiling_floatVal", "V_Tiling_floatVal")
BASE_COLOR_TILING_SWITCH = "OverrideBaseColorTiling_Value"
BASE_COLOR_TILING_PARAMETER = "BaseColorTilingOverrideVector2"
# car_standard だけは上書きの値の名前が BaseColorAlphaTilingOverrideVector2（ほかの 3 つは BaseColorTilingOverrideVector2。
# 実原本の ShaderBin の XML で確かめた。2026-11-29）。上書きの印は同じ OverrideBaseColorTiling_Value。
BASE_COLOR_ALPHA_TILING_PARAMETER = "BaseColorAlphaTilingOverrideVector2"
# car_standard 系の画像の向き（UV_Orientation_floatVal。度）。ベースカラー・法線・光り方・切り抜きの画像に同じ向きを使う
# （参照製品も car_standard・_coated・_emissive・_fabric の画像すべてに同じ回転を当てる）。
UV_ORIENTATION_PARAMETER = "UV_Orientation_floatVal"
# 部品の光り方の画像（RoughMetalAO_Texture。R＝粗さ、G＝金属度、B＝陰）。粗さは Roughness_Shift_floatVal で
# 0（負）か 1（正）の側へ |shift| の割合だけ寄せる。陰の強さは AoScale_floatVal（car_standard だけが持つ。既定 1）。
# 繰り返しは OverrideRoughMetalAOtiling_Value が真なら RoughMetalAOTilingOverrideVector2、無ければ共通の繰り返し。
PART_RMAO_PARAMETER = "RoughMetalAO_Texture"
PART_RMAO_TILING_SWITCH = "OverrideRoughMetalAOtiling_Value"
PART_RMAO_TILING_PARAMETER = "RoughMetalAOTilingOverrideVector2"
ROUGHNESS_SHIFT_PARAMETER = "Roughness_Shift_floatVal"
AO_SCALE_PARAMETER = "AoScale_floatVal"
# 画像の各チャンネルの最大と最小の差がこれ以下なら、全面が同じ値の画像として画像を渡さず値だけにする（0〜255）。
# 調べた 8 台の 1,548 の材質の 3 分の 1 ほど（smooth・painted metal・mirror finish・flat_texture の既定等）が当たる。
RMAO_UNIFORM_RANGE = 4
# 色の明るさ：BaseColor_TintMultiplier_floatVal を色合い（BaseColor_TintColorParam）に掛ける。
# BaseColor_TintModeVector4 の 1 つ目が 0 の材質（grille・metalpowder 等 29/1,548）は、色合いの使い方が分からないので
# 掛けない（今までどおり）。値が無い材質（car_standard_fabric）は掛ける。
TINT_MULTIPLIER_PARAMETER = "BaseColor_TintMultiplier_floatVal"
TINT_MODE_PARAMETER = "BaseColor_TintModeVector4"
# 部品の凹凸：car_standard 系の Normal_Texture（法線の画像）と Normal_Intensity_floatVal（強さ）。繰り返しは
# OverrideNormalTiling_Value が真なら NormalTilingOverrideVector2、無ければ共通の繰り返し。小さい画像（64px 未満。
# 梨地・塗装の金属の 32px 等）と一様の画像は、模様が見えないので使わない。
PART_NORMAL_PARAMETER = "Normal_Texture"
PART_NORMAL_INTENSITY_PARAMETER = "Normal_Intensity_floatVal"
PART_NORMAL_TILING_SWITCH = "OverrideNormalTiling_Value"
PART_NORMAL_TILING_PARAMETER = "NormalTilingOverrideVector2"
PART_NORMAL_MIN_SIZE = 64
# 幾何の模様（_fmnext/geometricpatterns。網のジグザグ・格子等）は 32px でも形のある模様で、細かく繰り返して網に見せる
# （2026-11-27。Car 4231 の前の開口部 grille_a は zigzag_002 の 32px の法線を 109×19 回繰り返す網。法線を使わないと、
# ほぼ黒の色だけの平らな板に見えた。ゲームでは網の線が見える）。この模様は大きさによらず使う。
PART_NORMAL_PATTERN_WORDS = ("/geometricpatterns/",)


def part_normal_min_size(game_ref: str | None) -> int:
    """部品の凹凸の法線の画像を使う最小の大きさ（幾何の模様は 0＝大きさによらず使う）。"""
    path = str(game_ref or "").replace("\\", "/").casefold()
    return 0 if any(word in path for word in PART_NORMAL_PATTERN_WORDS) else PART_NORMAL_MIN_SIZE


BASE_COLOR_ALPHA_PARAMETER = "BaseColorAlpha_Texture"
# 透明の部分があるとみなす、マスクの最小値（0〜255）。これより大きければ全面が不透明として扱い、項目を出さない。
ALPHA_PRESENT_MAX_MIN = 250
# 鏡：car_mirror の TintColorParam（既定は線形 0.456 の灰色。室内の鏡は暗い 0.156）。
MIRROR_TINT_PARAMETER = "TintColorParam"
# カーボン：car_carbonfiber の織り目。WeaveMask_Texture は MaterialBin に無く、ShaderBin の既定
# （twin_twill_weave_mask）を使う。タイリングの既定は ShaderBin の U_Tiling_floatVal・V_Tiling_floatVal（50）。
# UV は 2 本目（GLB の TEXCOORD_1）。参照製品も織り目を UV の 2 本目で、U/V のタイリングと UV_Orientation で貼る。
CARBON_MASK_PARAMETER = "WeaveMask_Texture"
CARBON_TINT_PARAMETERS = ("WeaveColorTintAColorParam", "WeaveColorTintBColorParam")
CARBON_TILING_PARAMETERS = ("U_Tiling_floatVal", "V_Tiling_floatVal")
CARBON_ROTATION_PARAMETER = "UV_Orientation_floatVal"
CARBON_METALNESS_PARAMETER = "Metalness_floatVal"
CARBON_ROUGHNESS_PARAMETER = "Roughness_floatVal"
CARBON_UV_CHANNEL = 1
CARBON_FAMILY = "car_carbonfiber"
# 織り目の見え方（2026-11-27）：原本の既定では織り目の 2 色（WeaveColorTintA/B）が同じ（線形 0.0097）で、模様は
# 色でなく、織り目の法線（WeaveNormal_Texture。twin_twill_weave_normal、BC5）と、糸の向きで変わる光り方
# （AnisoStrength_floatVal 0.8。マスクの白黒が縦糸・横糸）と、上塗り（ClearCoatCoverage 1・ClearCoatRoughness 0）で出る。
# 法線の繰り返し・UV はマスクと同じ（同じ U/V_Tiling・UV の 2 本目）。
CARBON_NORMAL_PARAMETER = "WeaveNormal_Texture"
CARBON_NORMAL_INTENSITY_PARAMETER = "WeaveNormal_Intensity_floatVal"
CARBON_ANISOTROPY_PARAMETER = "AnisoStrength_floatVal"
CARBON_CLEARCOAT_PARAMETER = "ClearCoatCoverage_floatVal"
CARBON_CLEARCOAT_ROUGHNESS_PARAMETER = "ClearCoatRoughness_floatVal"
# ペイント（利用者のステッカー）を重ねる材質の印。原本の ShaderBin で既定が真なのは car_carbonfiber だけ
# （car_automotive_paint は UserLiverySwitchBool）。ゲームでは、下地はカーボンのまま、その上にステッカーが描かれる。
MASKED_LIVERY_PARAMETER = "MaskedLiveryBool"
# 塗装の材質（car_automotive_paint）が利用者のペイントを載せるかの印（2026-12-08）。材質名が樹脂（plastic 等）でも、
# シェーダーが塗装でこの印が真なら、ゲームはペイントを載せる。記録の user_livery に写す（印が無い材質は書かない）。
USER_LIVERY_PARAMETER = "UserLiverySwitchBool"
# ブレーキのディスク：car_brakerotor は UV を選ぶ引数を持たない。円盤の面（rotor_solid）の GLB の TEXCOORD_0 が
# ちょうど 0〜1 で、参照製品も UV を選ぶ引数が無い材質は 1 本目で貼る。繰り返しは UV_Scaler_floatVal（既定 1）。
BRAKE_ROTOR_FAMILY = "car_brakerotor"
BRAKE_ROTOR_UV_CHANNEL = 0
BRAKE_ROTOR_SCALE_PARAMETER = "UV_Scaler_floatVal"
BRAKE_ROTOR_FLIP_PARAMETER = "UV_FlipBool"
# ランプのレンズの溝：car_glass_detailed の BackNormal_Texture（法線の画像。例 gls_ridgesch1_151_nrml＝前照灯の縦の溝）と
# BackNormal_Intensity_floatVal（強さ）。繰り返しは U_Tiling_floatVal・V_Tiling_floatVal、UV は UVChoice_OnCh1_OffCh2Bool
# （真＝1 本目、偽＝2 本目。ほかの材質と同じ読み方）。
LENS_NORMAL_PARAMETER = "BackNormal_Texture"
LENS_NORMAL_INTENSITY_PARAMETER = "BackNormal_Intensity_floatVal"
LENS_TILING_PARAMETERS = ("U_Tiling_floatVal", "V_Tiling_floatVal")
# 光り方の模様：EmissiveCH1_Texture（色）と EmissiveMaskCH1_Texture（R が光る所）。CH1＝UV の 1 本目。繰り返しは
# EmissiveU1_Tiling_floatVal・EmissiveV1_Tiling_floatVal（模様）と EmissiveMaskU1/V1（形）。
EMISSION_TEXTURE_PARAMETER = "EmissiveCH1_Texture"
EMISSION_MASK_PARAMETER = "EmissiveMaskCH1_Texture"
EMISSION_TILING_PARAMETERS = ("EmissiveU1_Tiling_floatVal", "EmissiveV1_Tiling_floatVal")
EMISSION_MASK_TILING_PARAMETERS = ("EmissiveMaskU1_Tiling_floatVal", "EmissiveMaskV1_Tiling_floatVal")
EMISSION_UV_CHANNEL = 0
# 一様の画像（flat_texture_white・flat_texture_maskonechnwhite 等）は模様が無いので使わない。
FLAT_TEXTURE_WORDS = ("flat_texture", "flatcolor")

# --- 色を解けない材質の種類（material_class） ---
# 系統そのもので決まるもの（参照先の語より先に見る）。
MATERIAL_CLASS_BY_FAMILY = {
    "car_digitalscreen": "screen",
    "car_mirror": "mirror",
    "car_blackhole": "blackhole",
    "car_nodraw": "nodraw",
    "car_livery_transmissive": "translucent",
    "car_lens": "lens",
    "car_carbonfiber": "carbon",
    "car_standard_fabric": "fabric",
}
# 材質の参照先（materials/ より後ろ。_fmnext の下のフォルダーと名前）に含まれる語。上から順に見る。
MATERIAL_CLASS_BY_WORD = (
    ("nodraw", "nodraw"),
    ("digitalscreen", "screen"),
    ("digitalgauge", "screen"),
    ("camerascreen", "screen"),
    ("mirror", "mirror"),
    ("blackhole", "blackhole"),
    ("blackframe", "blackhole"),
    ("glass", "glass"),
    ("lens", "lens"),
    ("chrome", "chrome"),
    ("gold", "gold"),
    ("bronze", "bronze"),
    ("titanium", "titanium"),
    ("gunmetal", "gunmetal"),
    ("anodized", "gunmetal"),
    ("aluminum", "aluminum"),
    ("aluminium", "aluminum"),
    ("steel", "steel"),
    ("carbon", "carbon"),
    ("rubber", "rubber"),
    ("leather", "leather"),
    ("alcantara", "fabric"),
    ("fabric", "fabric"),
    ("cloth", "fabric"),
    ("plastic", "plastic"),
    ("paintedmetal", "painted_metal"),
    ("label_metallic", "label_metallic"),
    ("label", "label"),
    ("defrost", "label"),
    ("emitter", "emitter"),
    ("metal", "steel"),
)
# 種類ごとの既定の見た目（sRGB の 16 進・金属度・粗さ）。原本の色ではなく Viewer の決めた既定値。
# 液晶の画面（digitalscreen・digitalgauge）は電源の切れた暗い面。鏡は空の映り込みに見立てた淡い青みの金属。
MATERIAL_CLASS_DEFAULTS = {
    "screen": {"rgba_hex": "#060708ff", "metalness": 0.0, "roughness": 0.15},
    "mirror": {"rgba_hex": "#c3cbd6ff", "metalness": 0.9, "roughness": 0.05},
    "blackhole": {"rgba_hex": "#020202ff", "metalness": 0.0, "roughness": 0.9},
    "nodraw": {"visible": False},
    "glass": {"rgba_hex": "#dde3e8ff", "metalness": 0.0, "roughness": 0.05},
    "lens": {"rgba_hex": "#c9d2dcff", "metalness": 0.1, "roughness": 0.05},
    "translucent": {"rgba_hex": "#c8c8c8ff", "metalness": 0.0, "roughness": 0.2},
    "chrome": {"rgba_hex": "#d0d4daff", "metalness": 1.0, "roughness": 0.05},
    "gold": {"rgba_hex": "#d9ab4aff", "metalness": 1.0, "roughness": 0.25},
    "bronze": {"rgba_hex": "#a8784aff", "metalness": 1.0, "roughness": 0.3},
    "titanium": {"rgba_hex": "#8a8d93ff", "metalness": 1.0, "roughness": 0.3},
    "gunmetal": {"rgba_hex": "#45484eff", "metalness": 1.0, "roughness": 0.3},
    "aluminum": {"rgba_hex": "#b4b8bdff", "metalness": 1.0, "roughness": 0.3},
    "steel": {"rgba_hex": "#9a9ea4ff", "metalness": 1.0, "roughness": 0.35},
    "carbon": {"rgba_hex": "#1b1c1eff", "metalness": 0.2, "roughness": 0.3},
    "rubber": {"rgba_hex": "#1a1a1bff", "metalness": 0.0, "roughness": 0.85},
    "leather": {"rgba_hex": "#2a2624ff", "metalness": 0.0, "roughness": 0.55},
    "fabric": {"rgba_hex": "#303132ff", "metalness": 0.0, "roughness": 0.9},
    "plastic": {"rgba_hex": "#232425ff", "metalness": 0.0, "roughness": 0.6},
    "painted_metal": {"rgba_hex": "#3f4246ff", "metalness": 0.3, "roughness": 0.4},
    "label": {"rgba_hex": "#9a9a9aff", "metalness": 0.0, "roughness": 0.5},
    "label_metallic": {"rgba_hex": "#a8a8a8ff", "metalness": 1.0, "roughness": 0.35},
    "emitter": {"rgba_hex": "#e8e8e8ff", "metalness": 0.0, "roughness": 0.3},
}
# 種類の既定値を使ってよい、色を解けなかった理由。
FAMILY_DEFAULT_REASONS = frozenset({
    "no-base-color-tint", "label-color-unavailable", "base-color-texture-unavailable",
    "carbon-weave-color-unavailable", "reflector-color-unavailable", "license-plate-color-unavailable",
})
# 種類の既定値に、材質そのものの色・不透明度の引数があれば使う（car_livery_transmissive の BaseColorColorParam・
# Opacity_floatVal。計器のガラス gauge_glass_clear は 0.05、液の容器 fluid_container_ch1 は既定 0.9）。
FAMILY_COLOR_PARAMETERS = {"car_livery_transmissive": "BaseColorColorParam"}
FAMILY_OPACITY_PARAMETERS = {"car_livery_transmissive": "Opacity_floatVal"}
# 粗さの引数（2026-11-29）：car_livery_transmissive の Roughness_floatVal（液の容器の多くは 0.4。既定値の表の 0.2 で
# 描いていた）。
FAMILY_ROUGHNESS_PARAMETERS = {"car_livery_transmissive": "Roughness_floatVal"}

# プロジェクターのレンズ（car_lens。glass_projectorlens_ch1、全 202 材質）（2026-11-29）。
# 原本の ShaderBin の引数は、光り方（EmissiveColor_TintColorParam・Emissive_Intensity_floatVal・
# Emissive_TriggerCarLightParam・EmissiveCH1_Texture・EmissiveMaskCH1_Texture）と、奥を歪めて見せる
# WarpingFX_intensity_floatVal だけで、ベースカラーの色の引数は無い。BaseColor_A_Texture は 202 材質とも割当が無く、
# ShaderBin の既定（geometricpatterns の square_002_emissive。赤い四角の仮の画像）のままなので、色には使わない。
# レンズは奥（暗い灯の殻）を歪めて見せる透明の玉なので、点いていないときは暗いつやのあるガラスとして描き、
# 点いている灯（Emissive_TriggerCarLightParam が前照灯）は、原本の光り方の模様（lgt_led_001_inverted。玉の形の明暗）で
# 光らせる。
PROJECTOR_LENS_FAMILY = "car_lens"
PROJECTOR_LENS_LOOK = {"rgba_hex": "#1d2127ff", "metalness": 0.0, "roughness": 0.04}
PROJECTOR_LENS_WARPING_PARAMETER = "WarpingFX_intensity_floatVal"


# ============================== 復号（純粋な関数） ==============================

def _take(raw: bytes, pos: int, size: int) -> tuple[bytes, int]:
    end = pos + size
    if size < 0 or end > len(raw):
        raise ValueError("記録が途中で切れています")
    return raw[pos:end], end


def _length7(raw: bytes, pos: int) -> tuple[int, int]:
    """7 ビットずつの長さ（.NET の BinaryWriter と同じ形）。"""
    value, shift = 0, 0
    while True:
        byte, pos = _take(raw, pos, 1)
        value |= (byte[0] & 0x7F) << shift
        if not byte[0] & 0x80:
            return value, pos
        shift += 7
        if shift > 28:
            raise ValueError("長さの形が不正です")


def decode_dfpr_records(raw: bytes) -> list[dict]:
    """ShaderBin の既定値の記録（DFPR 2.1 の中身）を [{parameter_crc32, type, value}] にする。

    型：0・1・5・7・12＝浮動小数 4 つ、2＝浮動小数、3＝真偽、4＝整数、11＝浮動小数 2 つ、6＝画像の参照（文字列）、
    8＝配列（値は None）。版が 3 でない・未知の型があれば止める（推測しない）。
    自前の部品があれば部品で読む（同じ一覧。2026-11-22）。形式の誤りは下の処理がエラーを出す。
    """
    from . import native_material
    fast = native_material.dfpr_records(raw)
    if fast is not None:
        return fast
    count_bytes, pos = _take(raw, 0, 2)
    rows = []
    for _ in range(struct.unpack("<H", count_bytes)[0]):
        version, pos = _take(raw, pos, 2)
        if version[0] != 3:
            raise ValueError("DFPR の記録の版が 3 ではありません")
        crc_bytes, pos = _take(raw, pos, 4)
        extra, pos = _take(raw, pos, 1)
        if extra[0]:
            _, pos = _take(raw, pos, 4)
        kind_bytes, pos = _take(raw, pos, 1)
        kind = kind_bytes[0]
        _, pos = _take(raw, pos, 16)
        value: object = None
        if kind in (0, 1, 5, 7, 12):
            chunk, pos = _take(raw, pos, 16)
            value = [float(v) for v in struct.unpack("<4f", chunk)]
        elif kind in (2, 3, 4):
            chunk, pos = _take(raw, pos, 4)
            value = (float(struct.unpack("<f", chunk)[0]) if kind == 2
                     else bool(struct.unpack("<I", chunk)[0]) if kind == 3
                     else int(struct.unpack("<i", chunk)[0]))
        elif kind == 11:
            chunk, pos = _take(raw, pos, 8)
            value = [float(v) for v in struct.unpack("<2f", chunk)]
        elif kind == 8:
            entries, pos = _take(raw, pos, 4)
            _, pos = _take(raw, pos, 4 * struct.unpack("<I", entries)[0])
        elif kind == 6:
            length, pos = _length7(raw, pos)
            text, pos = _take(raw, pos, length)
            _, pos = _take(raw, pos, 4)
            value = text.decode("ascii", "replace")
        else:
            raise ValueError(f"DFPR の未知の型: {kind}")
        rows.append({"parameter_crc32": f"{struct.unpack('<I', crc_bytes)[0]:08x}", "type": kind, "value": value})
    return rows


def decode_texture_channel(data: bytes, channel: str) -> dict | None:
    """SwatchBin の画像 1 枚の、1 チャンネル（"R" か "A"）の 8 ビットの画素。読めなければ None。

    戻り値：{width, height, pixels（幅×高さのバイト列）}。1 チャンネルの BC4 は R に値がある。
    自前の部品があれば、部品で RGBA に復号して 1 チャンネルを取り出す（2026-11-22。decode_swatch_image と同じ画素）。
    """
    from . import native_swatch
    decoded = native_swatch.decode_pixels(data, "RGBA")
    if decoded is not None:
        mode, width, height, raw = decoded
        bands = tuple(mode)
        if channel not in bands:
            return None
        return {"width": width, "height": height, "pixels": bytes(raw[bands.index(channel)::len(bands)])}
    from .fh6_swatch import decode_swatch_image

    image, _meta = decode_swatch_image(data, mode="RGBA")
    if image is None or channel not in image.getbands():
        return None
    return {"width": int(image.width), "height": int(image.height), "pixels": image.getchannel(channel).tobytes()}


def channel_summary(pixels: bytes) -> dict | None:
    """8 ビットの画素の最小・最大・平均（0〜255）。空なら None。"""
    if not pixels:
        return None
    import numpy as np
    values = np.frombuffer(pixels, dtype=np.uint8)
    return {"count": int(values.size), "min": int(values.min()), "max": int(values.max()),
            "mean": round(float(values.mean()), 2)}


def mask_png_bytes(width: int, height: int, pixels: bytes, max_size: int) -> bytes:
    """1 チャンネルの画素を、灰色の PNG（長い辺が max_size 以下）にする。"""
    from PIL import Image

    from .png_settings import PNG_COMPRESS_LEVEL

    image = Image.frombytes("L", (int(width), int(height)), bytes(pixels))
    if max(image.size) > max_size:
        scale = max_size / max(image.size)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))),
                             Image.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", compress_level=PNG_COMPRESS_LEVEL)
    return buffer.getvalue()


# ============================== 決め方（表と単純な値） ==============================

def _round(value: float) -> float:
    return round(float(value), ROUND_DIGITS)


def _number(values: dict, name: str) -> float | None:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if value == value and abs(value) != float("inf") else None


def _flag(values: dict, name: str) -> bool | None:
    value = values.get(name)
    return value if isinstance(value, bool) else None


def _rgb(values: dict, name: str) -> list[float] | None:
    value = values.get(name)
    if (isinstance(value, list) and len(value) >= 3
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value[:3])):
        return [max(0.0, float(v)) for v in value[:3]]
    return None


def linear_to_hex(rgb: list[float]) -> str:
    """線形の色（0 以上）を sRGB の #rrggbbff にする（1 を超える値は 1 にする）。"""
    def channel(value: float) -> int:
        value = min(1.0, max(0.0, float(value)))
        srgb = value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
        return round(srgb * 255)
    return "#" + "".join(f"{channel(v):02x}" for v in rgb[:3]) + "ff"


def glass_fields(values: dict, bound_textures: set[str] | frozenset[str]) -> dict:
    """ガラスの不透明度（glass_opacity）・不透明度の画像の有無・二つ目の不透明度・発光。"""
    fields: dict = {}
    opacity = _number(values, GLASS_OPACITY_PARAMETER)
    if opacity is not None:
        fields["glass_opacity"] = _round(min(1.0, max(0.0, opacity)))
    if _flag(values, GLASS_DUAL_OPACITY_SWITCH) is True:
        second = _number(values, GLASS_OPACITY_B_PARAMETER)
        if second is not None:
            fields["glass_opacity_b"] = _round(min(1.0, max(0.0, second)))
    if OPACITY_TEXTURE_PARAMETER in bound_textures:
        fields["glass_opacity_texture"] = True
    if _flag(values, GLASS_EMISSION_SWITCH) is True:
        fields.update(emission_fields(values))
    return fields


def emission_fields(values: dict) -> dict:
    """発光の色（emission_rgba_hex。線形の色を sRGB にしたもの）と強さ（emission_intensity）、きっかけ（emission_trigger）。"""
    fields: dict = {}
    color = _rgb(values, EMISSION_COLOR_PARAMETER)
    if color is not None:
        fields["emission_rgba_hex"] = linear_to_hex(color)
        fields["emission_color_linear"] = [_round(v) for v in color]
    intensity = _number(values, EMISSION_INTENSITY_PARAMETER)
    if intensity is not None and fields:
        fields["emission_intensity"] = _round(max(0.0, intensity))
    trigger = values.get(EMISSION_TRIGGER_PARAMETER)
    if isinstance(trigger, float) and trigger.is_integer():
        trigger = int(trigger)
    if fields and isinstance(trigger, int) and not isinstance(trigger, bool) and 0 <= trigger < 256:
        fields["emission_trigger"] = trigger
    return fields


def is_flat_texture(game_ref: str | None) -> bool:
    """一様の画像（模様の無い画像）か。参照の名前で決める。"""
    name = str(game_ref or "").replace("\\", "/").rsplit("/", 1)[-1].casefold()
    return any(word in name for word in FLAT_TEXTURE_WORDS)


def _tiling(values: dict, names: tuple[str, str]) -> list[float] | None:
    """繰り返しの 2 つの値（0.0001〜1024）。無い・範囲の外なら None。"""
    pair = [_number(values, name) for name in names]
    if any(value is None or not 1e-4 <= abs(value) <= 1024 for value in pair):
        return None
    return [_round(pair[0]), _round(pair[1])]


def lens_normal_fields(values: dict, entry: dict | None) -> dict:
    """レンズの溝の法線の画像（normal_texture：file・uv_channel・repeat・intensity）。画像が無ければ空。"""
    if not entry:
        return {}
    repeat = _tiling(values, LENS_TILING_PARAMETERS) or [1.0, 1.0]
    intensity = _number(values, LENS_NORMAL_INTENSITY_PARAMETER)
    uv_channel = 1 if values.get(UV_CHOICE_PARAMETER) is False else 0
    return {"normal_texture": {**entry, "uv_channel": uv_channel, "repeat": repeat,
                               "intensity": _round(max(0.0, min(4.0, intensity if intensity is not None else 1.0)))}}


def emission_texture_fields(values: dict, entry: dict | None) -> dict:
    """光り方の模様の画像（emission_texture：file・uv_channel・repeat）。画像が無ければ空。"""
    if not entry:
        return {}
    repeat = _tiling(values, EMISSION_TILING_PARAMETERS) or [1.0, 1.0]
    return {"emission_texture": {**entry, "uv_channel": EMISSION_UV_CHANNEL, "repeat": repeat}}


def emission_mask_usable(values: dict) -> bool:
    """模様と形の画像の繰り返しが同じか（同じなら、形を模様に掛けた 1 枚にできる）。"""
    return (_tiling(values, EMISSION_TILING_PARAMETERS) or [1.0, 1.0]) == (
        _tiling(values, EMISSION_MASK_TILING_PARAMETERS) or [1.0, 1.0])


def alpha_mode_for(values: dict) -> tuple[str, str] | None:
    """材質の切り抜き・半透明の印（ALPHA_MODE_SWITCHES の先に真になったもの）。(方式, 引数の名前) か None。"""
    for name, mode in ALPHA_MODE_SWITCHES:
        if _flag(values, name) is True:
            return mode, name
    return None


def texture_tiling(values: dict, family: str | None, switch: str, parameter: str) -> list[float]:
    """画像の繰り返し：上書きの印（switch）が真なら上書きの値（parameter）、無ければ car_standard 系は共通の
    U_Tiling・V_Tiling、ほかは 1。"""
    if _flag(values, switch) is True:
        tiling = values.get(parameter)
        if (isinstance(tiling, list) and len(tiling) >= 2
                and all(isinstance(v, (int, float)) and 1e-4 <= abs(v) <= 1024 for v in tiling[:2])):
            return [_round(tiling[0]), _round(tiling[1])]
    if family in STANDARD_UV_FAMILIES:
        return _tiling(values, COMMON_TILING_PARAMETERS) or [1.0, 1.0]
    return [1.0, 1.0]


def base_color_tiling(values: dict, family: str | None) -> list[float]:
    """ベースカラーの画像の繰り返し（car_standard は BaseColorAlphaTilingOverrideVector2、ほかは
    BaseColorTilingOverrideVector2。印はどちらも OverrideBaseColorTiling_Value）。"""
    parameter = BASE_COLOR_ALPHA_TILING_PARAMETER if family == "car_standard" else BASE_COLOR_TILING_PARAMETER
    return texture_tiling(values, family, BASE_COLOR_TILING_SWITCH, parameter)


def uv_rotation_degrees(values: dict, family: str | None) -> float:
    """car_standard 系の画像の向き（度）。ほかの系統・値が無い・範囲の外なら 0。"""
    if family not in STANDARD_UV_FAMILIES:
        return 0.0
    degrees = _number(values, UV_ORIENTATION_PARAMETER)
    return _round(degrees) if degrees is not None and abs(degrees) <= 360 else 0.0


def with_rotation(entry: dict, degrees: float) -> dict:
    """画像の記録に向き（rotation_degrees）を足す（0 なら足さない。今までの記録と同じ形）。"""
    return dict(entry, rotation_degrees=degrees) if degrees else entry


def tint_multiplier(values: dict, family: str | None) -> float:
    """色合いに掛ける倍率（car_standard 系だけ。0.01〜16 の外・使い方の分からない材質は 1）。"""
    if family not in STANDARD_UV_FAMILIES:
        return 1.0
    mode = values.get(TINT_MODE_PARAMETER)
    if isinstance(mode, list) and mode and isinstance(mode[0], (int, float)) and float(mode[0]) == 0.0:
        return 1.0
    value = _number(values, TINT_MULTIPLIER_PARAMETER)
    return _round(value) if value is not None and 0.01 <= value <= 16 else 1.0


def rmao_uniform_values(summary: dict | None) -> dict | None:
    """RMAO の画像のチャンネルごとの {min, max, mean}（R・G・B）が全面ほぼ同じなら、その値（0〜1）。違えば None。"""
    if not summary or any(name not in summary for name in "RGB"):
        return None
    if any(int(summary[name]["max"]) - int(summary[name]["min"]) > RMAO_UNIFORM_RANGE for name in "RGB"):
        return None
    return {"roughness": _round(float(summary["R"]["mean"]) / 255), "metalness": _round(float(summary["G"]["mean"]) / 255),
            "ao": _round(float(summary["B"]["mean"]) / 255)}


def part_rmao_fields(values: dict, family: str, summary: dict | None, entry: dict | None) -> dict:
    """car_standard 系の部品の光り方（part_rmao）。

    summary：画像の R・G・B の {min, max, mean}（数えていなければ None）。全面ほぼ同じなら値だけ（roughness・metalness・
    ao）、違う・数えていなければ entry（BC のまま渡す画像の {file, swatch}）に uv_channel・repeat・rotation_degrees を
    足して texture に入れる。どちらにも roughness_shift（−1〜1）と ao_scale（0〜1）を足す。どちらも無い・系統が違えば空。
    """
    if family not in STANDARD_UV_FAMILIES or (not summary and entry is None):
        return {}
    shift = _number(values, ROUGHNESS_SHIFT_PARAMETER)
    ao_scale = _number(values, AO_SCALE_PARAMETER)
    rmao: dict = {"roughness_shift": _round(max(-1.0, min(1.0, shift if shift is not None else 0.0))),
                  "ao_scale": _round(max(0.0, min(1.0, ao_scale if ao_scale is not None else 1.0)))}
    uniform = rmao_uniform_values(summary)
    if uniform is not None:
        rmao.update(uniform)
    elif entry is not None:
        rmao["texture"] = with_rotation(dict(
            entry, uv_channel=1 if values.get(UV_CHOICE_PARAMETER) is False else 0,
            repeat=texture_tiling(values, family, PART_RMAO_TILING_SWITCH, PART_RMAO_TILING_PARAMETER)),
            uv_rotation_degrees(values, family))
    else:
        return {}
    return {"part_rmao": rmao}


def alpha_tiling(values: dict, family: str | None = None) -> list[float]:
    """切り抜きの画像の繰り返し（OverrideAlphaTiling_Value が真なら AlphaTilingOverrideVector2、無ければ car_standard
    系は共通の繰り返し、ほかは 1）。"""
    return texture_tiling(values, family, ALPHA_TILING_SWITCH, ALPHA_TILING_PARAMETER)


def part_normal_fields(values: dict, family: str, entry: dict | None) -> dict:
    """car_standard 系の部品の凹凸の法線の画像（normal_texture：file・uv_channel・repeat・intensity）。無ければ空。"""
    if not entry or family not in STANDARD_UV_FAMILIES:
        return {}
    intensity = _number(values, PART_NORMAL_INTENSITY_PARAMETER)
    return {"normal_texture": with_rotation({
        **entry, "uv_channel": 1 if values.get(UV_CHOICE_PARAMETER) is False else 0,
        "repeat": texture_tiling(values, family, PART_NORMAL_TILING_SWITCH, PART_NORMAL_TILING_PARAMETER),
        "intensity": _round(max(0.0, min(4.0, intensity if intensity is not None else 1.0)))},
        uv_rotation_degrees(values, family))}


def alpha_present(summary: dict | None) -> bool:
    """マスクに透明の部分があるか（最小値が ALPHA_PRESENT_MAX_MIN 以下）。"""
    return bool(summary) and int(summary["min"]) <= ALPHA_PRESENT_MAX_MIN


def alpha_fields(values: dict, switch: tuple[str, str] | None, sources: list[dict]) -> dict:
    """切り抜き・半透明（alpha_mode・alpha_cutoff・alpha_texture）。

    sources：透明の部分がある画像だけ（{parameter, entry}。entry は書き出した画像の {file, uv_channel, repeat,
    channel}）。印が無い・透明の部分がある画像が無ければ何も出さない（全面が不透明）。
    """
    if switch is None or not sources:
        return {}
    mode, parameter = switch
    fields: dict = {"alpha_mode": mode, "alpha_mode_parameter": parameter}
    if mode == "cutout":
        cutoff = _number(values, ALPHA_CUTOFF_PARAMETER)
        fields["alpha_cutoff"] = _round(min(1.0, max(0.0, cutoff)) if cutoff is not None else DEFAULT_ALPHA_CUTOFF)
    fields["alpha_texture"] = dict(sources[0]["entry"], source_parameter=sources[0]["parameter"])
    if len(sources) > 1:
        fields["alpha_texture_2"] = dict(sources[1]["entry"], source_parameter=sources[1]["parameter"])
    return fields


def classify_material(family: str, material_path: str) -> str | None:
    """材質の種類（MATERIAL_CLASS_BY_FAMILY を先に、無ければ参照先の語）。決められなければ None。"""
    found = MATERIAL_CLASS_BY_FAMILY.get(str(family or ""))
    if found:
        return found
    path = str(material_path or "").replace("\\", "/").casefold()
    if "/materials/" in path:
        path = path.split("/materials/", 1)[1]
    for word, material_class in MATERIAL_CLASS_BY_WORD:
        if word in path:
            return material_class
    return None


def family_default_fields(material_class: str, family: str, values: dict) -> dict | None:
    """色を解けない材質の既定の見た目（color_origin＝family-default）。種類が表に無ければ None。"""
    defaults = MATERIAL_CLASS_DEFAULTS.get(material_class)
    if defaults is None:
        return None
    fields = {"color_origin": COLOR_ORIGIN_FAMILY_DEFAULT, "material_class": material_class, **defaults}
    color_parameter = FAMILY_COLOR_PARAMETERS.get(family)
    color = _rgb(values, color_parameter) if color_parameter else None
    if color is not None:
        fields["rgba_hex"] = linear_to_hex(color)
        fields["color_parameter"] = color_parameter
    opacity_parameter = FAMILY_OPACITY_PARAMETERS.get(family)
    opacity = _number(values, opacity_parameter) if opacity_parameter else None
    if opacity is not None:
        fields["opacity"] = _round(min(1.0, max(0.0, opacity)))
        fields["alpha_mode"] = "blend"
        fields["alpha_mode_parameter"] = opacity_parameter
    roughness_parameter = FAMILY_ROUGHNESS_PARAMETERS.get(family)
    roughness = _number(values, roughness_parameter) if roughness_parameter else None
    if roughness is not None:
        fields["roughness"] = _round(min(1.0, max(0.0, roughness)))
        fields["roughness_parameter"] = roughness_parameter
    if family == PROJECTOR_LENS_FAMILY:
        fields.update(projector_lens_fields(values))
    if material_class == "mirror":
        fields.update(mirror_fields(values))
    return fields


def projector_lens_fields(values: dict) -> dict:
    """プロジェクターのレンズ（car_lens）の見た目と光り方（emission_*）。光り方の模様の画像は呼び出し側が足す。"""
    fields = {**PROJECTOR_LENS_LOOK, "surface_look": "projector-lens"}
    warping = _number(values, PROJECTOR_LENS_WARPING_PARAMETER)
    if warping is not None:
        fields["lens_warping"] = _round(max(0.0, warping))
    fields.update(emission_fields(values))
    return fields


def mirror_fields(values: dict) -> dict:
    """鏡（surface＝mirror）。原本の鏡の明るさ（TintColorParam）は mirror_tint_rgba_hex に別に出す。"""
    fields = {"surface": "mirror", **MATERIAL_CLASS_DEFAULTS["mirror"]}
    tint = _rgb(values, MIRROR_TINT_PARAMETER)
    if tint is not None:
        fields["mirror_tint_rgba_hex"] = linear_to_hex(tint)
    return fields


def masked_livery_fields(values: dict) -> dict:
    """ペイントのステッカーを重ねる材質（MaskedLiveryBool が真）なら {masked_livery: True}。塗装の材質の印
    （UserLiverySwitchBool）があれば {user_livery: 真偽} も足す（2026-12-08）。"""
    fields = {"masked_livery": True} if values.get(MASKED_LIVERY_PARAMETER) is True else {}
    user = values.get(USER_LIVERY_PARAMETER)
    if isinstance(user, (bool, int, float)) and not isinstance(user, str):
        fields["user_livery"] = bool(user)
    return fields


def carbon_weave_fields(values: dict, mask_entry: dict | None, normal_entry: dict | None = None) -> dict:
    """カーボンの織り目（carbon_weave）。マスクの画像が無ければ出さない。

    normal_entry（織り目の法線の画像）があれば normal（file・uv_channel・repeat）と normal_intensity を足す。
    光り方の向きの強さ（anisotropy）・上塗り（clearcoat・clearcoat_roughness）は値があれば足す。
    """
    if mask_entry is None:
        return {}
    tints = [_rgb(values, name) for name in CARBON_TINT_PARAMETERS]
    if any(tint is None for tint in tints):
        return {}
    tiling = [_number(values, name) for name in CARBON_TILING_PARAMETERS]
    if any(value is None or not 1e-4 <= abs(value) <= 4096 for value in tiling):
        return {}
    weave = {
        "mask": dict(mask_entry, uv_channel=CARBON_UV_CHANNEL, repeat=[_round(tiling[0]), _round(tiling[1])]),
        "tint_a_rgba_hex": linear_to_hex(tints[0]),
        "tint_b_rgba_hex": linear_to_hex(tints[1]),
        "tint_a_linear": [_round(v) for v in tints[0]],
        "tint_b_linear": [_round(v) for v in tints[1]],
        "tiling": [_round(tiling[0]), _round(tiling[1])],
        "uv_channel": CARBON_UV_CHANNEL,
        "rotation_degrees": _round(_number(values, CARBON_ROTATION_PARAMETER) or 0.0),
    }
    metalness = _number(values, CARBON_METALNESS_PARAMETER)
    if metalness is not None:
        weave["metalness"] = _round(min(1.0, max(0.0, metalness)))
    roughness = _number(values, CARBON_ROUGHNESS_PARAMETER)
    if roughness is not None:
        weave["roughness"] = _round(min(1.0, max(0.0, roughness)))
    if normal_entry is not None:
        intensity = _number(values, CARBON_NORMAL_INTENSITY_PARAMETER)
        weave["normal"] = dict(normal_entry, uv_channel=CARBON_UV_CHANNEL,
                               repeat=[_round(tiling[0]), _round(tiling[1])])
        weave["normal_intensity"] = _round(max(0.0, min(4.0, intensity if intensity is not None else 1.0)))
    for key, parameter in (("anisotropy", CARBON_ANISOTROPY_PARAMETER), ("clearcoat", CARBON_CLEARCOAT_PARAMETER),
                           ("clearcoat_roughness", CARBON_CLEARCOAT_ROUGHNESS_PARAMETER)):
        value = _number(values, parameter)
        if value is not None:
            weave[key] = _round(min(1.0, max(0.0, value)))
    return {"carbon_weave": weave}


def brake_rotor_texture(values: dict, entry: dict | None, tint_rgba_hex: str) -> dict:
    """ブレーキのディスクのベースカラーの画像（ほかの材質の texture と同じ形）。"""
    if entry is None:
        return {}
    scale = _number(values, BRAKE_ROTOR_SCALE_PARAMETER)
    scale = scale if scale is not None and 1e-4 <= abs(scale) <= 1024 else 1.0
    texture = dict(entry, uv_channel=BRAKE_ROTOR_UV_CHANNEL, repeat=[_round(scale), _round(scale)],
                   tint_rgba_hex=tint_rgba_hex)
    if _flag(values, BRAKE_ROTOR_FLIP_PARAMETER) is True:
        texture["uv_flip"] = True
    return {"texture": texture}
