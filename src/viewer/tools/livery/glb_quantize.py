"""車体の形の GLB の頂点の数値を詰める（KHR_mesh_quantization。2026-11-28）。

変換の出来上がり（independent_chassis.standard_converter.execute_request の製品の道）で 1 回だけ呼び、キャッシュに
置く GLB・ページへ渡す GLB を軽くする。変換を自前の部品（Rust）で行う道も Python で行う道も、ここへ渡す GLB は
同じバイト列なので、詰めた出来上がりも同じになる。

詰める物（それ以外は今までどおり 32 ビットの小数のまま）：
- NORMAL：8 ビットの符号付き整数の正規化（VEC3、4 バイトの区切りに揃えるため byteStride 4。4 バイト目は 0）。
  原本の法線は 16 ビット程度の精度で、表示では差が見えない程度（全件の撮影で確かめる）。
- TEXCOORD_n：値がすべて [0, 1] なら 16 ビットの符号なし整数の正規化、[-1, 1] なら 16 ビットの符号付き整数の正規化。
  原本の UV は 16 ビットの符号なし整数の正規化（× 拡大 ＋ ずらし）で、塗る場所の写し（UV3）もほぼ [0, 1] に入る。
- 範囲の外の値を持つ UV（模様の繰り返しなど。UV3 を除く）：成分ごとの最小・幅で [0, 1] に写して 16 ビットの符号なし
  整数の正規化にし、戻し方を accessor の extras（AFFINE_KEY）に書く。刻みは原本の刻み（原本の拡大 / 65535）以下。
  ページは読み込むときに小数へ戻す（viewer.js の texcoordAffinePlugin）。準備の側は dequantize_accessor で戻す。
- UV3 で範囲の外の値を持つ物は小数のまま残す。
- POSITION：16 ビットの符号付き整数の正規化（VEC3、4 バイトの区切りに揃えるため byteStride 8。4 つ目は 0）。
  GLB 全体で 1 つの格子（軸ごとの中心・半幅。値 = 中心 + 半幅 × (整数 / 32767)）を使い、戻し方を accessor の
  extras（POSITION_AFFINE_KEY：[X の中心, X の半幅, Y の中心, Y の半幅, Z の中心, Z の半幅]）に書く。部品ごとに
  範囲を変えないので、隣り合う部品の同じ位置の頂点は同じ整数になり、継ぎ目にすき間ができない（車体の GLB の
  node はすべて単位の行列で、位置は車の座標そのもの）。刻みは 車の長さ / 65534（約 0.05 mm）。min・max は
  glTF の決まりどおり詰めた整数で書く。ページは読み込むときに小数へ戻す（viewer.js の texcoordAffinePlugin。
  min・max も戻す）。準備の側は dequantize_accessor で戻す（2026-11-28）。
詰めた後に、読み手の無い UV の組を外し、同じ中身の組をまとめる（glb_texcoord_prune。2026-11-29。部品も同じ）。
詰めない物：
- 番号（索引）。
- WheelStyle の部品（ホイールの位置合わせ wheel_morph_internal・wheel_stage.rs が、変換の後に POSITION・NORMAL を
  小数で読み書きする）。
- 車輪の置き方で一緒に動かす部品（Brakes と、controlarm の骨に付く部品。wheel_morph_internal の
  _follows_wheel_placement）の POSITION（変換の後に小数で読み、動かして書き戻す）。法線・UV は詰める。
- 区画（bufferView）を複数の accessor が使う物、byteStride・byteOffset のある物、sparse、変形の target の物。
ホイールの段（quantize_wheel_glb。2026-11-30）：上の WheelStyle の部品と、車輪と一緒に動かす部品の位置は、ホイールの
位置合わせの後の書き出し（wheel_morph_internal._write_chassis_glb）で、同じ決まりで詰める（位置の格子はこの段で詰める
位置だけで 1 つ）。位置合わせが法線に書いた min・max は外す。これで車体の形の GLB の頂点の数値は、番号のほかはすべて
詰めた形になる（10 台の実物で圧縮した大きさが約 −8%）。

ページ（three の GLTFLoader）は KHR_mesh_quantization に対応している（正規化した整数は GPU で小数に戻る。法線は
byteStride があるので InterleavedBufferAttribute になる）。準備の側で頂点を小数として読む所は
portable_mesh_converter._accessor_array が正規化した整数を小数へ戻す。
"""
from __future__ import annotations

import json
import struct

import numpy as np

EXTENSION = "KHR_mesh_quantization"
_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942
_FLOAT = 5126
_BYTE = 5120
_SHORT = 5122
_UNSIGNED_SHORT = 5123
# 範囲の外の UV の戻し方（accessor の extras）：[U の最小, U の幅, V の最小, V の幅]。値 = 最小 + 幅 × (整数 / 65535)
AFFINE_KEY = "lo4fh6_texcoord_affine"
# 位置の戻し方（accessor の extras）：[X の中心, X の半幅, Y の中心, Y の半幅, Z の中心, Z の半幅]。
# 値 = 中心 + 半幅 × max(整数 / 32767, -1)
POSITION_AFFINE_KEY = "lo4fh6_position_affine"

# 検証で受ける形（componentType → 正規化が要るか）。小数は正規化なし
NORMAL_COMPONENTS = {_FLOAT: False, _BYTE: True, _SHORT: True}
POSITION_COMPONENTS = {_FLOAT: False, _SHORT: True}
TEXCOORD_COMPONENTS = {_FLOAT: False, 5121: True, _UNSIGNED_SHORT: True, _BYTE: True, _SHORT: True}

# 正規化した整数を小数へ戻す割る数（glTF 2.0 の決まり：符号付きは max(c / 最大, -1)）
_DEQUANTIZE = {_BYTE: ("<i1", 127.0), 5121: ("<u1", 255.0), _SHORT: ("<i2", 32767.0), _UNSIGNED_SHORT: ("<u2", 65535.0)}


def accepted_component(accessor: dict, components: dict[int, bool]) -> bool:
    """accessor の componentType と normalized が、検証で受ける形か。"""
    try:
        component = int(accessor.get("componentType") or 0)
    except (TypeError, ValueError):
        return False
    if component not in components:
        return False
    return (accessor.get("normalized") is True) if components[component] else (accessor.get("normalized") in (None, False))


def dequantize(raw: np.ndarray, component_type: int) -> np.ndarray:
    """正規化した整数の並びを 32 ビットの小数へ戻す（glTF の式）。"""
    _, scale = _DEQUANTIZE[int(component_type)]
    values = raw.astype(np.float32) / np.float32(scale)
    if int(component_type) in (_BYTE, _SHORT):
        np.maximum(values, np.float32(-1.0), out=values)
    return values


def dequantize_dtype(component_type: int) -> str | None:
    found = _DEQUANTIZE.get(int(component_type))
    return found[0] if found else None


def dequantize_accessor(raw: np.ndarray, accessor: dict) -> np.ndarray:
    """accessor の正規化した整数の並び（行 = 頂点）を、詰める前と同じ意味の 32 ビットの小数へ戻す。"""
    values = dequantize(raw, int(accessor["componentType"]))
    extras = accessor.get("extras") if isinstance(accessor.get("extras"), dict) else {}
    position = extras.get(POSITION_AFFINE_KEY)
    if position is not None:
        if (not isinstance(position, list) or len(position) != 6 or values.ndim != 2 or values.shape[1] != 3
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in position)):
            raise ValueError("位置の戻し方の記録が不正")
        centers = np.array(position[0::2], dtype=np.float64)
        halves = np.array(position[1::2], dtype=np.float64)
        return (centers + halves * values.astype(np.float64)).astype(np.float32)
    affine = extras.get(AFFINE_KEY)
    if affine is not None:
        if (not isinstance(affine, list) or len(affine) != 4 or values.ndim != 2 or values.shape[1] != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in affine)):
            raise ValueError("UV の戻し方の記録が不正")
        lows = np.array([affine[0], affine[2]], dtype=np.float64)
        spans = np.array([affine[1], affine[3]], dtype=np.float64)
        values = (lows + spans * values.astype(np.float64)).astype(np.float32)
    return values


def _is_wheel_mesh(mesh: dict) -> bool:
    extras = mesh.get("extras")
    if not isinstance(extras, dict):
        return False
    for key in ("lo4fh6_part_type", "lo4_part_type"):
        value = extras.get(key)
        if isinstance(value, str) and value.casefold() == "wheelstyle":
            return True
    return False


def _text_extra(extras: dict, name: str) -> str | None:
    for key in ("lo4fh6_" + name, "lo4_" + name):
        value = extras.get(key)
        if isinstance(value, str):
            return value
    return None


def _follows_wheel(mesh: dict) -> bool:
    """車輪の置き方で一緒に動かす部品（Brakes・controlarm の骨に付く部品）か（wheel_morph_internal の
    _follows_wheel_placement と同じ見分け。骨は配置の識別の 2 つ目の欄）。"""
    extras = mesh.get("extras")
    if not isinstance(extras, dict):
        return False
    part = _text_extra(extras, "part_type")
    if part is not None and part.casefold() == "brakes":
        return True
    identity = _text_extra(extras, "instance_identity")
    if identity is None:
        return False
    fields = identity.strip().split("|")
    return len(fields) > 1 and fields[1].strip().casefold().startswith("controlarm")


def _roles(document: dict, wheel_pass: bool = False) -> dict[int, str]:
    """詰める accessor の役割（"n" 法線・"uv" UV・"p" 位置）。ほかの使い方が 1 つでもあれば詰めない（"keep"）。

    wheel_pass（ホイールの段）では、ホイールの部品・車輪と一緒に動かす部品だけを最初の段と同じ決まりで詰め、
    ほかのメッシュの属性はすべて "keep"（最初の段で詰めた物・詰めない物に触らない）。"""
    roles: dict[int, str] = {}

    def mark(index, role):
        if type(index) is not int:
            return
        previous = roles.get(index)
        if previous in (None, role):
            roles[index] = role
        elif {previous, role} == {"uv", "uv-affine"}:
            roles[index] = "uv"  # UV3 と同じ accessor を使う UV は、UV3 と同じ扱い
        else:
            roles[index] = "keep"

    for mesh in document.get("meshes") or []:
        if not isinstance(mesh, dict):
            continue
        wheel = _is_wheel_mesh(mesh)
        moved = wheel or _follows_wheel(mesh)
        for primitive in mesh.get("primitives") or []:
            if not isinstance(primitive, dict):
                continue
            attributes = primitive.get("attributes")
            if isinstance(attributes, dict):
                for name, index in attributes.items():
                    if wheel_pass:
                        if not moved:
                            role = "keep"
                        elif name == "POSITION":
                            role = "p"
                        elif name == "NORMAL":
                            role = "n"
                        elif name == "TEXCOORD_3":
                            role = "uv"
                        elif isinstance(name, str) and name.startswith("TEXCOORD_"):
                            role = "uv-affine"
                        else:
                            role = "keep"
                    elif wheel:
                        role = "keep"
                    elif name == "POSITION":
                        role = "keep" if moved else "p"
                    elif name == "NORMAL":
                        role = "n"
                    elif name == "TEXCOORD_3":
                        # 塗る場所の写し（UV3）は、範囲の外なら小数のまま（拡大・ずらしで戻す形にしない）
                        role = "uv"
                    elif isinstance(name, str) and name.startswith("TEXCOORD_"):
                        role = "uv-affine"
                    else:
                        role = "keep"
                    mark(index, role)
            mark(primitive.get("indices"), "keep")
            for target in primitive.get("targets") or []:
                if isinstance(target, dict):
                    for index in target.values():
                        mark(index, "keep")
    return roles


def quantize_glb(glb: bytes) -> bytes | None:
    """GLB の位置・法線・UV を詰めた GLB を返す。詰める物が無い・扱わない形（BIN の区画が隙間なく並ばない等）は None。

    自前の部品（glb_quantize.rs）があれば部品で行う（同じバイト列）。部品が無い・扱わない形は下の Python の処理。
    """
    from . import native_glb_quantize
    native = native_glb_quantize.quantize(glb)
    if native is not native_glb_quantize.NOT_HANDLED:
        return native
    try:
        return quantize_glb_python(glb)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, struct.error):
        # 想定外の形（読めない JSON など）は詰めずに今までの GLB を使う
        return None


def quantize_wheel_glb(glb: bytes | bytearray) -> bytes | None:
    """ホイールの位置合わせの済んだ車体の GLB で、ホイールの部品・車輪と一緒に動かす部品の、まだ小数の位置・法線・
    UV を詰めた GLB を返す（ホイールの段。2026-11-30）。詰める物が無い・扱わない形は None（今の GLB をそのまま使う）。

    最初の段（quantize_glb）は、ホイールの位置合わせ（wheel_morph_internal・wheel_stage.rs）が変換の後に小数で
    読み書きするので、これらの部品を詰めずに残す。位置合わせの後の書き出し（wheel_morph_internal._write_chassis_glb）で
    この段を 1 回行う。詰め方は最初の段と同じ（法線 8 ビット・UV 16 ビット・位置 16 ビット）。位置の格子はこの段で
    詰める位置だけで 1 つ作る（ホイール・ブレーキの同じ位置の頂点は同じ整数になる。車体の格子とは別）。
    UV の組を外す処理（glb_texcoord_prune）は最初の段で済んでいて、ホイールの部品は対象外なので行わない。
    自前の部品（glb_quantize.rs の lo4_glb_quantize_wheel）があれば部品で行う（同じバイト列）。
    """
    glb = bytes(glb)
    from . import native_glb_quantize
    native = native_glb_quantize.quantize(glb, wheel_pass=True)
    if native is not native_glb_quantize.NOT_HANDLED:
        return native
    try:
        return quantize_glb_python(glb, wheel_pass=True)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, struct.error):
        return None


def quantize_glb_python(glb: bytes, wheel_pass: bool = False) -> bytes | None:
    """quantize_glb の Python の処理（部品が無い環境の逃げ道。部品と同じバイト列）。wheel_pass はホイールの段
    （quantize_wheel_glb）。"""
    if len(glb) < 28:
        return None
    magic, version, total = struct.unpack_from("<4sII", glb, 0)
    if magic != b"glTF" or version != 2 or total != len(glb):
        return None
    json_len, json_type = struct.unpack_from("<II", glb, 12)
    bin_at = 20 + json_len
    if json_type != _JSON_CHUNK or bin_at + 8 > len(glb):
        return None
    bin_len, bin_type = struct.unpack_from("<II", glb, bin_at)
    if bin_type != _BIN_CHUNK or bin_at + 8 + bin_len != len(glb):
        return None
    document = json.loads(bytes(glb[20:bin_at]).decode("utf-8"))
    if not isinstance(document, dict):
        return None
    if EXTENSION in (document.get("extensionsUsed") or []) and not wheel_pass:
        return None
    buffers = document.get("buffers")
    views = document.get("bufferViews")
    accessors = document.get("accessors")
    if (not isinstance(buffers, list) or len(buffers) != 1 or not isinstance(views, list)
            or not isinstance(accessors, list) or not isinstance(buffers[0], dict)):
        return None
    buffer_len = buffers[0].get("byteLength")
    if type(buffer_len) is not int or buffer_len > bin_len or bin_len - buffer_len > 3:
        return None
    binary = memoryview(glb)[bin_at + 8:bin_at + 8 + buffer_len]

    # 区画ごとの使い手の数（accessor・sparse・画像）
    users = [0] * len(views)

    def use(index):
        if type(index) is int and 0 <= index < len(views):
            users[index] += 1

    for accessor in accessors:
        if not isinstance(accessor, dict):
            return None
        use(accessor.get("bufferView"))
        sparse = accessor.get("sparse")
        if isinstance(sparse, dict):
            use((sparse.get("indices") or {}).get("bufferView"))
            use((sparse.get("values") or {}).get("bufferView"))
    for image in document.get("images") or []:
        if isinstance(image, dict):
            use(image.get("bufferView"))

    # 区画が BIN の中で 4 バイトの区切りに隙間なく並ぶこと（並べ直しで中身の位置が変わらない形だけ扱う）
    order = []
    for index, view in enumerate(views):
        if not isinstance(view, dict) or view.get("buffer", 0) != 0:
            return None
        offset, length = view.get("byteOffset", 0), view.get("byteLength")
        if type(offset) is not int or type(length) is not int or offset < 0 or length <= 0:
            return None
        order.append((offset, index))
    order.sort()
    at = 0
    for offset, index in order:
        if offset != at + (-at % 4):
            return None
        at = offset + views[index]["byteLength"]
    if at > buffer_len or buffer_len - at > 3:
        return None

    # 詰める accessor（区画の番号 → (accessor, 役割)）
    plan: dict[int, tuple[dict, str]] = {}
    for index, role in _roles(document, wheel_pass).items():
        if role == "keep" or not 0 <= index < len(accessors):
            continue
        accessor = accessors[index]
        kind = "VEC2" if role in ("uv", "uv-affine") else "VEC3"
        view_index = accessor.get("bufferView")
        count = accessor.get("count")
        # 位置は min・max を持つ（詰めた整数で書き直す）。法線・UV は持たない物だけ
        # ホイールの段の法線は、位置合わせ（wheel_morph_internal._write_vec3）が書いた min・max を持つ。glTF で min・max が
        # 要るのは位置だけなので、詰めるときに外す（2026-11-30）
        bounded = (role != "p" and not (wheel_pass and role == "n")
                   and ("min" in accessor or "max" in accessor))
        if (accessor.get("componentType") != _FLOAT or accessor.get("type") != kind or accessor.get("normalized")
                or "sparse" in accessor or accessor.get("byteOffset", 0) != 0 or type(view_index) is not int
                or not 0 <= view_index < len(views) or users[view_index] != 1 or type(count) is not int or count <= 0
                or bounded or "extras" in accessor):
            continue
        view = views[view_index]
        width = 8 if role in ("uv", "uv-affine") else 12
        if view.get("byteLength") != count * width or view.get("byteStride", width) != width:
            continue
        plan[view_index] = (accessor, role)
    if not plan:
        return None

    # 位置の格子（GLB 全体で 1 つ。詰める位置すべての軸ごとの最小・最大から、中心と半幅）
    grid = None
    position_views = sorted(view_index for view_index, (_accessor, role) in plan.items() if role == "p")
    if position_views:
        lows = np.full(3, np.inf, dtype=np.float32)
        highs = np.full(3, -np.inf, dtype=np.float32)
        for view_index in position_views:
            view = views[view_index]
            offset = view.get("byteOffset", 0)
            values = np.frombuffer(binary[offset:offset + view["byteLength"]], dtype="<f4").reshape(-1, 3)
            if not np.isfinite(values).all():
                return None
            np.minimum(lows, values.min(axis=0), out=lows)
            np.maximum(highs, values.max(axis=0), out=highs)
        # -0.0 は +0.0 にそろえる（部品と同じ）
        lo64 = lows.astype(np.float64) + 0.0
        hi64 = highs.astype(np.float64) + 0.0
        centers = (lo64 + hi64) * 0.5 + 0.0
        halves = (hi64 - lo64) * 0.5 + 0.0
        grid = (centers, halves)

    chunks: list[bytes] = []
    position = 0
    for offset, index in order:
        view = views[index]
        length = view["byteLength"]
        data = binary[offset:offset + length]
        planned = plan.get(index)
        if planned is not None:
            accessor, role = planned
            count = accessor["count"]
            if role == "n":
                accessor.pop("min", None)
                accessor.pop("max", None)
                values = np.frombuffer(data, dtype="<f4").reshape(count, 3)
                packed = np.zeros((count, 4), dtype="<i1")
                packed[:, :3] = np.clip(np.rint(values * np.float32(127.0)), -127, 127)
                data = packed.tobytes()
                accessor["componentType"] = _BYTE
                accessor["normalized"] = True
                view["byteStride"] = 4
            elif role == "p":
                values = np.frombuffer(data, dtype="<f4").reshape(count, 3)
                centers, halves = grid
                scaled = np.zeros((count, 3), dtype=np.float64)
                for column in range(3):
                    if halves[column] > 0.0:
                        scaled[:, column] = (values[:, column].astype(np.float64) - centers[column]) / halves[column] * 32767.0
                packed = np.zeros((count, 4), dtype="<i2")
                packed[:, :3] = np.clip(np.rint(scaled), -32767.0, 32767.0)
                data = packed.tobytes()
                accessor["componentType"] = _SHORT
                accessor["normalized"] = True
                accessor["min"] = [int(v) for v in packed[:, :3].min(axis=0)]
                accessor["max"] = [int(v) for v in packed[:, :3].max(axis=0)]
                accessor["extras"] = {POSITION_AFFINE_KEY: [float(centers[0]), float(halves[0]), float(centers[1]),
                                                            float(halves[1]), float(centers[2]), float(halves[2])]}
                view["byteStride"] = 8
            else:
                values = np.frombuffer(data, dtype="<f4")
                low, high = float(values.min()), float(values.max())
                if low >= 0.0 and high <= 1.0:
                    data = np.rint(values * np.float32(65535.0)).astype("<u2").tobytes()
                    accessor["componentType"] = _UNSIGNED_SHORT
                    accessor["normalized"] = True
                elif low >= -1.0 and high <= 1.0:
                    data = np.rint(values * np.float32(32767.0)).astype("<i2").tobytes()
                    accessor["componentType"] = _SHORT
                    accessor["normalized"] = True
                elif role == "uv-affine":
                    # 範囲の外の UV：成分ごとの最小・幅で [0, 1] に写して 16 ビットにし、戻し方を extras に書く
                    pairs = values.reshape(count, 2)
                    # -0.0 は +0.0 にそろえる（最小の求め方で符号が変わらないように。部品と同じ）
                    lows = pairs.min(axis=0).astype(np.float64) + 0.0
                    spans = pairs.max(axis=0).astype(np.float64) - lows + 0.0
                    scaled = np.zeros((count, 2), dtype=np.float64)
                    for column in range(2):
                        if spans[column] > 0.0:
                            scaled[:, column] = (pairs[:, column].astype(np.float64) - lows[column]) / spans[column] * 65535.0
                    data = np.rint(scaled).astype("<u2").tobytes()
                    accessor["componentType"] = _UNSIGNED_SHORT
                    accessor["normalized"] = True
                    accessor["extras"] = {AFFINE_KEY: [float(lows[0]), float(spans[0]), float(lows[1]), float(spans[1])]}
            length = len(data)
        pad = -position % 4
        if pad:
            chunks.append(bytes(pad))
            position += pad
        view["byteOffset"] = position
        view["byteLength"] = length
        chunks.append(bytes(data))
        position += length
    packed = b"".join(chunks)
    # 読み手の無い UV の組を外し、同じ中身の組をまとめる（glb_texcoord_prune。2026-11-29。ホイールの段では行わない）
    if not wheel_pass:
        from .glb_texcoord_prune import prune_document
        pruned = prune_document(document, packed)
        if pruned is not None:
            packed = pruned[0]
            position = len(packed)
    buffers[0]["byteLength"] = position
    for key in ("extensionsUsed", "extensionsRequired"):
        names = document.get(key)
        if not isinstance(names, list):
            names = document[key] = []
        if EXTENSION not in names:
            names.append(EXTENSION)

    raw_json = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    raw_json += b" " * (-len(raw_json) % 4)
    bin_pad = -position % 4
    total = 12 + 8 + len(raw_json) + 8 + position + bin_pad
    out = [struct.pack("<4sII", b"glTF", 2, total), struct.pack("<II", len(raw_json), _JSON_CHUNK), raw_json,
           struct.pack("<II", position + bin_pad, _BIN_CHUNK), packed, bytes(bin_pad)]
    return b"".join(out)
