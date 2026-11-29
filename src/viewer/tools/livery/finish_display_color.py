"""仕上げの表示の色を決める純粋な関数（色の値を受けて色の値を返すだけ。ファイル・ZIP を読まない）。

- カーボン（car_carbonfiber_user）：織り目の 2 色の平均で描く。ユーザーの色を使う切り替え（UserColorSwitchBool）が
  真なら、1 色目はユーザーの色の 0.1 倍（線形）、2 色目は材質の WeaveColorTintB。織り目そのものは描かない。
  例：ユーザーの色 #656565 → 線形 0.129 の 0.1 倍と 0.0097 の平均 → 約 #161616（ゲームのサムネイルでほぼ黒）。
- 2 色の仕上げ（ColorFlop）：見る角度で 1 色目から 2 色目へ移る重み（ページの側で使う）。

後で Rust に移しやすいよう、引数と戻り値は数と文字列だけにしている。
"""
from __future__ import annotations

import math

CARBON_USER_COLOR_SCALE = 0.1


def srgb_hex_to_linear(value: object) -> list[float] | None:
    """#RRGGBB または #RRGGBBAA を線形の RGB（0〜1）にする。形が違えば None。"""
    text = str(value or "")
    if len(text) not in (7, 9) or not text.startswith("#"):
        return None
    try:
        channels = [int(text[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    except ValueError:
        return None
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def linear_to_srgb_hex(rgb: list[float]) -> str:
    """線形の RGB（0〜1）を #RRGGBBff にする。"""
    def encode(value: float) -> int:
        value = max(0.0, min(1.0, float(value)))
        srgb = value * 12.92 if value <= 0.0031308 else 1.055 * (value ** (1.0 / 2.4)) - 0.055
        return int(round(max(0.0, min(1.0, srgb)) * 255))
    return "#" + "".join(f"{encode(v):02x}" for v in rgb[:3]) + "ff"


def _rgb(value: object) -> list[float] | None:
    if (isinstance(value, (list, tuple)) and len(value) >= 3
            and all(type(v) in (int, float) and math.isfinite(v) for v in value[:3])):
        return [max(0.0, float(v)) for v in value[:3]]
    return None


def carbon_display_linear(user_linear: object, user_switch: bool, tint_a: object, tint_b: object) -> list[float] | None:
    """カーボンの表示の色（線形）。1 色目・2 色目のどちらも決まらなければ None。"""
    user = _rgb(user_linear)
    first = [v * CARBON_USER_COLOR_SCALE for v in user] if (user_switch and user) else _rgb(tint_a)
    second = _rgb(tint_b)
    tints = [t for t in (first, second) if t is not None]
    if not tints:
        return None
    return [sum(t[c] for t in tints) / len(tints) for c in range(3)]


def carbon_display_hex(user_hex: object, user_switch: bool, tint_a: object, tint_b: object) -> str | None:
    """carbon_display_linear の sRGB の #RRGGBBff。"""
    linear = carbon_display_linear(srgb_hex_to_linear(user_hex) if user_hex else None, user_switch, tint_a, tint_b)
    return linear_to_srgb_hex(linear) if linear is not None else None
