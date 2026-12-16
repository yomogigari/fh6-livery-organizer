"""車体の変換の本体の流れ（原本の目録の確かめ・Carbin の読み取り・変換する部品の選び方）を、自前の部品（Rust、
convert_flow.rs）で求める包み（2026-11-28）。

independent_chassis の standard_converter.execute_request は、メッシュの変換の前後で Carbin を 3 回読み、変換する
置き場所を 3 回選ぶ（変換の入口・メッシュの変換・出来上がりの確かめ）。その読み取りと選び方を部品で行う。
- parse_carbin：carbin_reader.parse_carbin と同じ場面の辞書を返す（部品が JSON の文字列で返した場面を json.loads し、
  置き場所の一覧を ModelRef にするだけ）。
- select_static・select_overlay：source_static_preview_selection の select_static_stock_instances・
  select_part_option_overlay と同じ結果。この包みの parse_carbin が返した場面（手を加えていない物）と、原本のパスの
  解決が source_stock_scene._source_entry のときだけ扱う。
- source_inventory：standard_converter._source_selection の、原本の ZIP の項目の確かめと根の Carbin の特定。
- どれも、部品が無い・扱えない入力（Python が例外を出す入力、ASCII でない名前など）のときは None を返し、呼び出し側は
  今までの Python の処理で同じ結果・同じ例外を出す。
- 環境変数 LO4FH6_NATIVE=0 で部品を使わない（native_kernels が読み込まない）。DISABLED を真にすると、この包みの関数だけ
  を使わない（前後の比べ用）。
"""
from __future__ import annotations

import ctypes
import json
import struct
import threading
from dataclasses import replace

from . import native_kernels

DISABLED = False
_REMEMBER = 4  # 糸ごとに覚える場面の数（変換 1 回で読む Carbin は 1 つ。部品の重ね合わせでも 1 つ）
_FLAG_ALLOW_SLOD = 1
_FLAG_INCLUDE_FAR = 2
_FLAG_OVERLAY = 4
_HEAD = struct.Struct("<4sIIiI")  # 印・版・旗・段階（0 は Carbin の一番詳しい段階）・選択の数
_INVENTORY_HEAD = struct.Struct("<4sIII")  # 印・版・項目の数・名前の全体の長さ
_DECLARED: dict = {}
_LOCAL = threading.local()


def _functions():
    """部品の (lo4_carbin_scene, lo4_carbin_select, lo4_convert_inventory)。無い・古い部品なら None。"""
    if DISABLED:
        return None
    lib = native_kernels.library()
    if lib is None:
        return None
    found = _DECLARED.get(id(lib))
    if found is not None and found[0] is lib:
        return found[1]
    try:
        scene, select, inventory = lib.lo4_carbin_scene, lib.lo4_carbin_select, lib.lo4_convert_inventory
    except AttributeError:
        _DECLARED[id(lib)] = (lib, None)
        return None
    size_p = ctypes.POINTER(ctypes.c_size_t)
    scene.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, size_p]
    scene.restype = ctypes.c_int64
    select.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                       ctypes.c_size_t, size_p]
    select.restype = ctypes.c_int64
    inventory.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
    inventory.restype = ctypes.c_int64
    functions = (scene, select, inventory)
    _DECLARED[id(lib)] = (lib, functions)
    return functions


def available() -> bool:
    return _functions() is not None


def parse_carbin(raw, model_class) -> dict | None:
    """Carbin を部品で読み、carbin_reader.parse_carbin と同じ場面の辞書を返す。扱えなければ None。

    model_class は carbin_reader.ModelRef（置き場所 1 つ分。引数の並びは部品の出力と同じ）。
    """
    functions = _functions()
    if functions is None or type(raw) is not bytes:
        return None
    # 変換 1 回の間に、同じ Carbin を 3 回読む。同じバイト列・同じ ModelRef の型なら、読んだ結果（外へ渡していない控え）を
    # 写して返す（置き場所は変えられない値なので共有し、一覧と辞書は作り直す。読み直した物と同じ値）
    kept = getattr(_LOCAL, "template", None)
    if kept is not None and kept[1] is model_class and kept[0] == raw:
        raw, template = kept[0], kept[2]
    else:
        out = native_kernels._buffer_call(functions[0], (raw, len(raw)), 4096 + 2 * len(raw))
        if out is None:
            return None
        try:
            template = json.loads(out)
            template["models"] = [
                model_class(row[0], tuple(row[1]), row[2], row[3], row[4], row[5],
                            tuple([tuple(pair) for pair in row[6]]), row[7], row[8], tuple(row[9]), row[10], row[11],
                            row[12], row[13], row[14])
                for row in template["models"]
            ]
        except (ValueError, KeyError, IndexError, TypeError):
            return None
        _LOCAL.template = (raw, model_class, template)
    scene = dict(template)
    scene["parts"] = [dict(part) for part in template["parts"]]
    scene["options"] = [dict(option) for option in template["options"]]
    scene["models"] = list(template["models"])
    scene["option_reference_issues"] = [{**issue, "unknown_option_ids": list(issue["unknown_option_ids"])}
                                        for issue in template["option_reference_issues"]]
    remembered = getattr(_LOCAL, "scenes", None)
    if remembered is None:
        remembered = _LOCAL.scenes = []
    remembered.append((scene, raw, scene["models"], scene["parts"], scene["options"], scene["media"], scene["lod"],
                       len(scene["models"])))
    del remembered[:-_REMEMBER]
    return scene


def _remembered(scene):
    """この糸の parse_carbin が返した場面で、置き場所・部品・選択肢の一覧が差し替えられていなければ、その記録。"""
    if type(scene) is not dict:
        return None
    for entry in reversed(getattr(_LOCAL, "scenes", None) or ()):
        if entry[0] is scene:
            try:
                same = (scene["models"] is entry[2] and scene["parts"] is entry[3] and scene["options"] is entry[4]
                        and scene["media"] == entry[5] and type(scene["lod"]) is int and scene["lod"] == entry[6]
                        and len(entry[2]) == entry[7])
            except KeyError:
                return None
            return entry if same else None
    return None


def forget() -> None:
    """この糸が覚えた場面（Carbin のバイト列を含む）を捨てる。"""
    _LOCAL.scenes = []
    _LOCAL.template = None


def _is_source_entry(resolver) -> bool:
    """原本のパスの解決が source_stock_scene._source_entry か（部品は、その規則だけを持つ）。"""
    return (getattr(resolver, "__name__", None) == "_source_entry"
            and str(getattr(resolver, "__module__", "")).rsplit(".", 1)[-1] == "source_stock_scene")


def _selections(selected_part_ids) -> list | None:
    """部品の選択（部品の種類の名前 → 選択肢の番号）を詰める。Python が例外を出す形・ASCII でない名前は None。"""
    if selected_part_ids is None:
        return []
    if type(selected_part_ids) is not dict:
        return None
    seen = set()
    parts = []
    for key, value in selected_part_ids.items():
        if (type(key) is not str or not key.isascii() or not key.strip() or type(value) is not int
                or not 0 <= value < 1 << 31 or key.casefold() in seen):
            return None
        seen.add(key.casefold())
        name = key.casefold().encode("ascii")
        parts.append(struct.pack("<I", len(name)) + name + struct.pack("<q", value))
    return parts


def _call_select(scene, resolver, selections, flags: int, lod_stage):
    functions = _functions()
    if functions is None or selections is None or not _is_source_entry(resolver):
        return None
    entry = _remembered(scene)
    if entry is None:
        return None
    if lod_stage is None:
        # 段階は Python の決め方（車体のある一番詳しい段階。交通の車は LOD1。2026-12-13）で決めて渡す
        from .independent_chassis.source_static_preview_selection import static_lod_stage
        try:
            stage = static_lod_stage(scene)
        except Exception:  # noqa: BLE001  決められない場面は Python の道で同じ例外にする
            return None
    elif type(lod_stage) is int and 0 < lod_stage < 1 << 31:
        stage = lod_stage
    else:
        return None
    raw, models = entry[1], entry[2]
    params = b"".join([_HEAD.pack(b"LCSL", 1, flags, stage, len(selections)), *selections])
    out = native_kernels._buffer_call(functions[1], (raw, len(raw), params, len(params)), 1024 + 320 * len(models))
    if out is None:
        return None
    try:
        result = json.loads(out)
        rows = []
        for row in result["rows"]:
            instance = models[row[0]]
            if len(row) == 4:
                # 同じ置き場所をまとめて、選択肢の番号・純正の印が変わった物（今までと同じく作り直す）
                instance = replace(instance, option_ids=tuple(row[3]), stock=row[2])
            rows.append((instance, row[1]))
    except (ValueError, KeyError, IndexError, TypeError):
        return None
    return rows, result


def select_static(scene, resolver, *, selected_part_ids, allow_source_slod, include_far_lod_only, lod_stage):
    """select_static_stock_instances と同じ (置き場所, 原本のパス) の一覧。扱えなければ None。"""
    if type(allow_source_slod) is not bool or type(include_far_lod_only) is not bool:
        return None
    flags = (_FLAG_ALLOW_SLOD if allow_source_slod else 0) | (_FLAG_INCLUDE_FAR if include_far_lod_only else 0)
    found = _call_select(scene, resolver, _selections(selected_part_ids), flags, lod_stage)
    return None if found is None else found[0]


def select_overlay(scene, resolver, *, family, option_id, allow_source_slod, lod_stage):
    """select_part_option_overlay と同じ (加わる部品の一覧, 置き換えられる部品の識別子の一覧)。扱えなければ None。"""
    if type(allow_source_slod) is not bool or type(family) is not str:
        return None
    flags = (_FLAG_ALLOW_SLOD if allow_source_slod else 0) | _FLAG_OVERLAY
    found = _call_select(scene, resolver, _selections({family: option_id}), flags, lod_stage)
    if found is None:
        return None
    replaced = found[1].get("replaced")
    if type(replaced) is not list:
        return None
    return found[0], replaced


def source_inventory(records) -> str | None:
    """原本の ZIP の項目（フォルダーを除いた ZipInfo の一覧）を確かめ、根の Carbin の名前（小文字）を返す。

    standard_converter._source_selection の項目ごとの確かめと同じ。通らない・扱えない（ASCII でない名前など）は None。
    """
    functions = _functions()
    if functions is None:
        return None
    count = len(records)
    try:
        names = "\n".join([record.filename for record in records]).encode("ascii")
        data = b"".join([
            _INVENTORY_HEAD.pack(b"LINV", 1, count, len(names)), names,
            struct.pack(f"<{count}H", *[record.flag_bits for record in records]),
            struct.pack(f"<{count}I", *[record.external_attr for record in records]),
            struct.pack(f"<{count}Q", *[record.file_size for record in records]),
        ])
    except (UnicodeError, struct.error, TypeError, AttributeError):
        return None
    index = functions[2](data, len(data))
    if not 0 <= index < count:
        return None
    return records[index].filename.casefold()
