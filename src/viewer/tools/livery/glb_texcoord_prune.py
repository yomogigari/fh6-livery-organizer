"""車体の形の GLB から、読み手の無い UV の組を外し、同じ中身の UV の組を 1 つにまとめる（2026-11-29）。

変換の出来上がりの頂点を詰める段（glb_quantize.quantize_glb）の最後で 1 回だけ行い、キャッシュに置く GLB とページへ
渡す GLB（タイヤの段の差分は、この GLB の BIN をそのまま先頭に持つ）を軽くする。1 台 約 0.5〜1.4 MB（BIN の 5〜9%）。
自前の部品（glb_quantize.rs の texcoord_prune.rs）も同じ判定・同じバイト列で行う。

外す物（下の「触らない物」のメッシュは除く）：
- TEXCOORD_4 以降：ページ（three.js の GLTFLoader では texcoord_4 …）で読むのはホイールの部品の画像の UV の番号
  （source-wheel-uv-channel.mjs）だけで、準備の側で読むのもタイヤ・ホイールの段だけ。車体の部品の画像・仕上げ・
  カーボン・ナンバー・塗装は UV の番号 0〜3 だけを使う（part_material_fields・finish_materials・body_trim_default_color・
  material_runtime の uv_channel は 0 か 1、部品の陰は 2、ナンバーの欄と塗装は 3）。
- TEXCOORD_2：ページは部品の陰の画像（場面の extras の lo4fh6_part_ao）にだけ使い、記録の models に ModelBin の
  ファイル名（lo4fh6_original_modelbin_basename）があるメッシュの uv2 だけを読む（viewer.js の preparePartAo）。
  記録に無いメッシュは、uv2 を白の値で作り直す（applyPartAoMaterials。GLB の uv2 は読まない）。そこで記録に無い
  メッシュの TEXCOORD_2 を外す。記録の形が違う（版・UV の番号）ときは外さない。
まとめる物：
- 同じプリミティブの中で、中身（形・型・正規化・戻し方の extras・min・max・バイト列）が全く同じ UV の組は、番号の
  小さい組の accessor を共有させる（glTF では属性が同じ accessor を指してよい。GLTFLoader は同じ accessor を 1 つの
  属性として読み、ページの書き換えは属性を作り直すので、共有した相手に響かない）。値は変わらない。
残す物：
- TEXCOORD_0・TEXCOORD_1（部品ごとの UVChoice、カーボン・仕上げ・塗装の細かい凹凸の画像。ボディキットの切り替え・
  仕上げの差し替えで材質が変わっても選べるように、どの部品も残す）、TEXCOORD_3（塗装・ナンバー。ページは有無を役割の
  判定にも使う）。
触らない物（メッシュごと）：
- WheelStyle・Brakes・controlarm の骨に付く部品（glb_quantize と同じ見分け。ホイールの位置合わせ・ホイールの画像が
  変換の後に読む）、部品の種類が tire・wheel で始まる物、変形の target を持つプリミティブ。
- 骨組み（skins）・動き（animations）がある GLB は、何もしない。

外した accessor・bufferView だけを除き、残る区画を元の並び（BIN の中の位置の順）で 4 バイトの区切りに詰め直す（残る
区画のバイトは変えない）。外した数をシーンの extras（lo4fh6_texcoord_pruned）に残す。
"""
from __future__ import annotations

import json
import struct

_JSON_CHUNK = 0x4E4F534A
_BIN_CHUNK = 0x004E4942
PART_AO_KEY = "lo4fh6_part_ao"
RECORD_KEY = "lo4fh6_texcoord_pruned"
_KEEP_PART_PREFIXES = ("tire", "wheel")


class _Unsupported(Exception):
    """扱わない形（何も変えずに返す）。"""


def _ascii(text: str) -> str:
    if not text.isascii():
        raise _Unsupported  # casefold・lower の違いを避ける（部品と同じ）
    return text.lower()


def _text(extras: object, name: str) -> str | None:
    """lo4fh6_ を先に、文字列の物（glb_quantize._text_extra と同じ）。"""
    if not isinstance(extras, dict):
        return None
    for key in ("lo4fh6_" + name, "lo4_" + name):
        value = extras.get(key)
        if isinstance(value, str):
            return value
    return None


def _untouched(mesh: dict) -> bool:
    """このメッシュの UV を触らないか（ホイール・ブレーキ・足回り・タイヤ）。"""
    from .glb_quantize import _follows_wheel, _is_wheel_mesh
    if _is_wheel_mesh(mesh) or _follows_wheel(mesh):
        return True
    part = _text(mesh.get("extras"), "part_type")
    return part is not None and _ascii(part).startswith(_KEEP_PART_PREFIXES)


def _part_ao_models(document: dict) -> set[str] | None:
    """部品の陰の記録の models（小文字の ModelBin のファイル名）。記録が無ければ空の集合、形が違えば None（外さない）。"""
    found: set[str] = set()
    for scene in document.get("scenes") or []:
        extras = scene.get("extras") if isinstance(scene, dict) else None
        if not isinstance(extras, dict) or PART_AO_KEY not in extras:
            continue
        record = extras[PART_AO_KEY]
        if (not isinstance(record, dict) or type(record.get("version")) is not int or record["version"] != 1
                or type(record.get("uv_channel")) is not int or record["uv_channel"] != 2
                or not isinstance(record.get("models"), dict)):
            return None
        found.update(_ascii(name) for name in record["models"])
    return found


def _uv_number(name: str) -> int | None:
    suffix = name[9:] if name.startswith("TEXCOORD_") else ""
    if not suffix:
        return None
    if not (suffix.isascii() and suffix.isdigit()):
        return None
    return int(suffix)


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _exact_int(value: object) -> bool:
    return type(value) is int


def prune_document(document: dict, binary: bytes | memoryview) -> tuple[bytes, dict] | None:
    """document（GLB の JSON。外せるときだけその場で書き換える）と binary（BIN）から UV の組を外し・まとめる。

    詰め直した BIN（後ろの 4 バイトの区切りの詰め物は付けない）と記録を返す。外す物が無い・扱わない形のときは None
    （document は変えない）。
    """
    try:
        return _prune(document, memoryview(binary))
    except _Unsupported:
        return None


def _prune(document: dict, binary: memoryview) -> tuple[bytes, dict] | None:
    if document.get("skins") or document.get("animations"):
        return None
    accessors = document.get("accessors")
    views = document.get("bufferViews")
    buffers = document.get("buffers")
    meshes = document.get("meshes")
    nodes = document.get("nodes") or []
    if (not isinstance(accessors, list) or not isinstance(views, list) or not isinstance(meshes, list)
            or not isinstance(buffers, list) or len(buffers) != 1 or not isinstance(nodes, list)):
        return None
    # 形の確かめ（書き換えを始める前に済ませる）
    for view in views:
        if (not isinstance(view, dict) or view.get("buffer", 0) != 0 or not _exact_int(view.get("byteOffset", 0))
                or not _exact_int(view.get("byteLength")) or view.get("byteOffset", 0) < 0
                or view.get("byteOffset", 0) + view["byteLength"] > len(binary)):
            return None
    for accessor in accessors:
        if not isinstance(accessor, dict) or "sparse" in accessor:
            return None
        if "bufferView" in accessor and not (_exact_int(accessor["bufferView"])
                                             and 0 <= accessor["bufferView"] < len(views)):
            return None
    images = document.get("images") or []
    for image in images:
        if isinstance(image, dict) and "bufferView" in image and not (
                _exact_int(image["bufferView"]) and 0 <= image["bufferView"] < len(views)):
            return None
    for mesh in meshes:
        if not isinstance(mesh, dict):
            return None
        for primitive in mesh.get("primitives") or []:
            if not isinstance(primitive, dict) or not isinstance(primitive.get("attributes", {}), dict):
                return None
            for index in list((primitive.get("attributes") or {}).values()) + [primitive.get("indices", 0)]:
                if not (_exact_int(index) and 0 <= index < len(accessors)):
                    return None
            for target in primitive.get("targets") or []:
                if not isinstance(target, dict) or not all(_exact_int(v) and 0 <= v < len(accessors)
                                                           for v in target.values()):
                    return None
    models = _part_ao_models(document)
    node_extras: dict[int, list] = {}
    for node in nodes:
        if isinstance(node, dict) and _exact_int(node.get("mesh")):
            node_extras.setdefault(node["mesh"], []).append(node.get("extras"))

    def content(index: int) -> tuple[str, memoryview] | None:
        """accessor の形（比べる鍵）と、区画のバイト列（区画が無ければ None。まとめない）。"""
        accessor = accessors[index]
        if "bufferView" not in accessor:
            return None
        view = views[accessor["bufferView"]]
        offset = view.get("byteOffset", 0)
        shape = _dumps([accessor.get("componentType"), accessor.get("type"), accessor.get("count"),
                        bool(accessor.get("normalized")), accessor.get("byteOffset", 0), view.get("byteStride"),
                        view["byteLength"], accessor.get("extras"), accessor.get("min"), accessor.get("max")])
        return shape, binary[offset:offset + view["byteLength"]]

    # 外す・まとめる属性を決める（まだ書き換えない）
    plans: list[tuple[dict, dict]] = []
    counts = {"texcoord_4_plus": 0, "texcoord_2_without_part_ao": 0, "shared_duplicates": 0}
    touched: set[int] = set()
    for mesh_index, mesh in enumerate(meshes):
        if _untouched(mesh):
            continue
        base = ""
        for extras in [mesh.get("extras")] + node_extras.get(mesh_index, []):
            value = _text(extras, "original_modelbin_basename")
            if value:
                base = _ascii(value)
                break
        keep_ao = models is None or base in models
        for primitive in mesh.get("primitives") or []:
            if primitive.get("targets"):
                continue
            attributes = primitive.get("attributes") or {}
            new_attributes: dict = {}
            earlier: list[tuple[str, memoryview, int]] = []
            numbered = sorted(((number, name) for name in attributes
                               if (number := _uv_number(name)) is not None), key=lambda item: item[0])
            replaced: dict[str, int] = {}
            dropped: set[str] = set()
            for number, name in numbered:
                index = attributes[name]
                if number >= 4:
                    dropped.add(name)
                    touched.add(index)
                    counts["texcoord_4_plus"] += 1
                    continue
                if number == 2 and not keep_ao:
                    dropped.add(name)
                    touched.add(index)
                    counts["texcoord_2_without_part_ao"] += 1
                    continue
                found = content(index)
                if found is None:
                    continue
                shape, data = found
                first = None
                for other_shape, other_data, other in earlier:
                    if other == index or (other_shape == shape and other_data == data):
                        first = other
                        break
                if first is None:
                    earlier.append((shape, data, index))
                elif first != index:
                    replaced[name] = first
                    touched.add(index)
                    counts["shared_duplicates"] += 1
            if dropped or replaced:
                for name, index in attributes.items():
                    if name not in dropped:
                        new_attributes[name] = replaced.get(name, index)
                plans.append((primitive, new_attributes))
    if not plans:
        return None
    for primitive, new_attributes in plans:
        primitive["attributes"] = new_attributes

    # 使われている accessor（外した物が他で使われていれば残す）
    used: set[int] = set()
    for mesh in meshes:
        for primitive in mesh.get("primitives") or []:
            used.update((primitive.get("attributes") or {}).values())
            if "indices" in primitive:
                used.add(primitive["indices"])
            for target in primitive.get("targets") or []:
                used.update(target.values())
    removed = sorted(index for index in touched if index not in used)
    removed_set = set(removed)
    accessor_map: dict[int, int] = {}
    kept_accessors = []
    for index, accessor in enumerate(accessors):
        if index not in removed_set:
            accessor_map[index] = len(kept_accessors)
            kept_accessors.append(accessor)
    used_views = {a["bufferView"] for a in kept_accessors if "bufferView" in a}
    used_views.update(image["bufferView"] for image in images if isinstance(image, dict) and "bufferView" in image)
    removable_views = {accessors[i]["bufferView"] for i in removed if "bufferView" in accessors[i]} - used_views
    view_map: dict[int, int] = {}
    kept_views = []
    for index, view in enumerate(views):
        if index not in removable_views:
            view_map[index] = len(kept_views)
            kept_views.append(view)
    # 残る区画を、BIN の中の位置の順に詰める（同じ位置なら番号の順）
    order = sorted(range(len(kept_views)), key=lambda i: (kept_views[i].get("byteOffset", 0), i))
    pieces: list = []
    at = 0
    new_offsets = [0] * len(kept_views)
    for i in order:
        view = kept_views[i]
        offset, length = view.get("byteOffset", 0), view["byteLength"]
        pad = -at % 4
        if pad:
            pieces.append(bytes(pad))
            at += pad
        new_offsets[i] = at
        pieces.append(binary[offset:offset + length])
        at += length
    packed = b"".join(pieces)
    for view, offset in zip(kept_views, new_offsets):
        view["byteOffset"] = offset
    for mesh in meshes:
        for primitive in mesh.get("primitives") or []:
            if "attributes" in primitive:
                primitive["attributes"] = {k: accessor_map[v] for k, v in primitive["attributes"].items()}
            if "indices" in primitive:
                primitive["indices"] = accessor_map[primitive["indices"]]
            if primitive.get("targets"):
                primitive["targets"] = [{k: accessor_map[v] for k, v in t.items()} for t in primitive["targets"]]
    for accessor in kept_accessors:
        if "bufferView" in accessor:
            accessor["bufferView"] = view_map[accessor["bufferView"]]
    for image in images:
        if isinstance(image, dict) and "bufferView" in image:
            image["bufferView"] = view_map[image["bufferView"]]
    document["accessors"] = kept_accessors
    document["bufferViews"] = kept_views
    record = {**counts, "removed_accessors": len(removed), "removed_bytes": len(binary) - len(packed)}
    scenes = document.get("scenes")
    if isinstance(scenes, list) and scenes and isinstance(scenes[0], dict):
        if "extras" not in scenes[0]:
            scenes[0]["extras"] = {}
        if isinstance(scenes[0]["extras"], dict):
            scenes[0]["extras"][RECORD_KEY] = record
    return packed, record


def prune_glb(glb: bytes) -> bytes | None:
    """GLB のバイト列から UV の組を外し・まとめた GLB を返す（試し・試験用。製品の道は quantize_glb の中で行う）。"""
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
    buffer_len = (document.get("buffers") or [{}])[0].get("byteLength", bin_len)
    made = prune_document(document, memoryview(glb)[bin_at + 8:bin_at + 8 + min(int(buffer_len), bin_len)])
    if made is None:
        return None
    packed, _record = made
    document["buffers"][0]["byteLength"] = len(packed)
    packed += bytes(-len(packed) % 4)
    raw_json = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    raw_json += b" " * (-len(raw_json) % 4)
    total = 12 + 8 + len(raw_json) + 8 + len(packed)
    return b"".join([struct.pack("<4sII", b"glTF", 2, total), struct.pack("<II", len(raw_json), _JSON_CHUNK), raw_json,
                     struct.pack("<II", len(packed), _BIN_CHUNK), packed])


__all__ = ["PART_AO_KEY", "RECORD_KEY", "prune_document", "prune_glb"]
