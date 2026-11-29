"""C_livery のペイントの記録を、塗る場所の名前（Body・Mirror・Brakes など）で引く。

記録の material_identifier は、塗る場所の名前の FNV-1a 64 ビットのハッシュ（リトルエンディアンの
8 バイト）。原本の Carbin・GLB の結び付けの値（lo4fh6_material_binding_hash）も同じ名前のハッシュ
（数値の 16 進表記）。2026-11-17 に、一括撮影の 40 車種・998 ペイントの記録の識別子 49 種類のうち
32 種類を名前と照合し（Body・Hood・Mirror・Wing・Brakes・Body_SecondaryColor など）、残りの 10 種類は
既存のホイールの塗装の表（FrontWheelPaint・RearWheelPaint）と一致した。参照製品の
material_hashes.h（参照のみ）も同じ値を持つ（kMirrorPaint＝Mirror、kBrakeCaliper＝Brakes 等）。
"""
from __future__ import annotations

from typing import Any

FNV64_OFFSET = 0xCBF29CE484222325
FNV64_PRIME = 0x100000001B3

# 描画に使う塗る場所。Body は車体の地の色、Mirror はドアミラーのカバー、Brakes はキャリパー。
NAMED_PAINT_GROUPS = ("Body", "Hood", "Mirror", "Wing", "Brakes")


def paint_group_hash(name: str) -> int:
    """塗る場所の名前の FNV-1a 64 ビットのハッシュ。"""
    value = FNV64_OFFSET
    for byte in name.encode("utf-8"):
        value = ((value ^ byte) * FNV64_PRIME) & 0xFFFFFFFFFFFFFFFF
    return value


def paint_group_identifier_hex(name: str) -> str:
    """C_livery の記録の material_identifier_hex の表記（リトルエンディアンの 8 バイト）。"""
    return paint_group_hash(name).to_bytes(8, "little").hex()


def paint_group_binding_hex(name: str) -> str:
    """GLB の lo4fh6_material_binding_hash の表記（数値の 16 進、大文字 16 桁）。"""
    return f"{paint_group_hash(name):016X}"


def named_paint_group_cluster(diagnostics: dict, name: str) -> dict:
    """ペイントの記録の集まり（paint-finish-candidate-diagnostics）から、その名前の記録を含む集まりを返す。

    集まりは同じ値（仕上げ・色・メーカー指定色）の記録をまとめたものなので、その名前の記録の値と同じ。
    見つからなければ空の dict。
    """
    wanted = paint_group_identifier_hex(name)
    for key in ("non_panel_clusters", "panel_clusters"):
        for cluster in diagnostics.get(key) or []:
            identifiers = [str(value).lower() for value in cluster.get("material_identifiers") or []]
            if wanted in identifiers:
                result: dict[str, Any] = dict(cluster)
                result["paint_group"] = name
                result["paint_group_identifier_hex"] = wanted
                return result
    return {}


def paint_group_record_states(diagnostics: dict, *, num_input_colors, display_color) -> dict:
    """ペイントの記録を、GLB の結び付けの値（lo4fh6_material_binding_hash）で引ける形にまとめる。

    塗る場所に結び付いた、原本の材質が塗装でない部品（カーボンのバンパー・ボンネット等）の描き方を決めるのに使う
    （2026-11-27。Car 4277 HON_21_CivicWTA_92：前バンパーのカーボンは Body_SecondaryColor、ボンネットのカーボンは
    Hood に結び付き、ペイントの記録は Body_SecondaryColor が CarbonFiberPolished、Hood が色の無効な既定のまま。
    ゲームのサムネイルはどちらもカーボンで、車体の色（Body）では塗られない）。

    state：
    - "manufacturer"：メーカー指定色の記録（今までどおりの扱い）。
    - "default"：色が無効（部品の原本の材質のまま）。
    - "custom"：色が有効。finish に仕上げと色（部品ごとの仕上げ carpaint_groups の行と同じ形）。色の入力が
      足りない・仕上げが目録に無いときは finish は None。
    same_as_body は、車体の地の色（Body）と同じ値の記録か。record_rgba_hex は "custom" の記録の 1 色目（仕上げが
    0 で finish が None の記録も、色は持つ。窓ガラス・トウフック）。
    num_input_colors(仕上げの番号) は (材質名, 色の入力の数) か None、display_color(仕上げの番号) は
    カーボン・色の入力の無い仕上げの描画用の色（'#RRGGBBAA'）か None。
    """
    body = paint_group_identifier_hex("Body")
    rows: dict[str, dict] = {}
    for cluster in diagnostics.get("non_panel_clusters") or []:
        identifiers = [str(value).lower() for value in cluster.get("material_identifiers") or []]
        same_as_body = body in identifiers
        selector = str(cluster.get("manufacturer_color_selector_hex") or "").lower()
        finish = None
        if selector != "ffffffff":
            state = "manufacturer"
        elif cluster.get("primary_color_enabled") is not True:
            state = "default"
        else:
            state = "custom"
            code = cluster.get("finish_code_raw")
            entry = num_input_colors(code) if type(code) is int else None
            first = str(cluster.get("primary_color_rgba_hex") or "").lower()
            second = (str(cluster.get("secondary_color_rgba_hex") or "").lower()
                      if cluster.get("secondary_color_enabled") is True else None)
            if entry and _valid_rgba(first) and (second is None or _valid_rgba(second)):
                name, required = entry
                if required in (0, 1, 2) and not (required == 2 and second is None):
                    finish = {
                        "finish_code_raw": code, "finish_material_name": str(name or ""),
                        "required_input_colors": required, "primary_color_rgba_hex": first,
                        "secondary_color_rgba_hex": second if required == 2 else None,
                        "research_only": True, "game_shader_gpu_verified": False,
                    }
                    display = display_color(code)
                    if isinstance(display, str) and _valid_rgba(display.lower()):
                        finish["display_rgba_hex"] = display.lower()
        for identifier in identifiers:
            if len(identifier) != 16 or any(ch not in "0123456789abcdef" for ch in identifier):
                continue
            binding = bytes.fromhex(identifier)[::-1].hex().upper()
            row = {"state": state, "same_as_body": same_as_body,
                   "finish": dict(finish) if finish else None}
            # 記録の色そのもの（仕上げによらない）。窓ガラス（WindowGlass）・トウフック（TowHook）は仕上げ 0 で
            # 色だけを持つので、ページはこの色で描く（2026-11-29）。
            record_hex = str(cluster.get("primary_color_rgba_hex") or "").lower()
            if state == "custom" and _valid_rgba(record_hex):
                row["record_rgba_hex"] = record_hex
            rows[binding] = row
    return dict(sorted(rows.items()))


def _valid_rgba(value: object) -> bool:
    return (isinstance(value, str) and len(value) == 9 and value[0] == "#"
            and all(ch in "0123456789abcdef" for ch in value[1:]))
