"""材質の値の読み取りを、自前の Rust の部品で行う（2026-11-22）。

Rust の部品（native/lo4fh6_native/src/material.rs）が、原本のバイト列から位置・番号・生の値を取り出す。ここでは、
それを今までの Python の関数と同じ形（辞書・一覧）にする。浮動小数にする所（struct の読み取り・round）と辞書を作る所は
今までと同じ Python の式なので、値は同じ（tests/viewer/test_viewer_native_material.py で比べる）。

- 部品が無い・部品が扱わない入力（形式の誤り・ASCII でない参照・今の原本と違う XML の形）のときは None を返す。
  呼び出し側は今までの Python の処理で読み直す（エラーとその文言もそのまま）。
- 公開のソースだけの配布（DLL が無い）では、いつも None（今までの処理）。
"""
from __future__ import annotations

import ctypes
import struct
import threading
from collections import OrderedDict

from . import native_kernels

_U32 = struct.Struct("<I")
_GRUB_ROW = struct.Struct("<IBBHII")
_META_ROW = struct.Struct("<III")
_ELEMENT = struct.Struct("<HIIIH")
_ATTRIBUTE = struct.Struct("<IIII")
_ID_ROW = struct.Struct("<IBB4sII")
_MTPR_ROW = struct.Struct("<IBIB16s")
_DFPR_ROW = struct.Struct("<IBB16s")
_SPAN = struct.Struct("<II")
MTPR_TAG = 0x4D545052


def available() -> bool:
    return native_kernels.library() is not None


# ---- ModelBin・MatI の束 ----

def grub_rows(data, *, metadata: bool, max_count: int) -> list[tuple] | None:
    """束の項目 [(番号, 種類, 版の上, 版の下, 本体の位置, 大きさ, 付属情報 [(種類, 位置, 大きさ)])]。扱えなければ None。"""
    raw = native_kernels.grub_table(data, metadata=metadata, max_count=max_count)
    if raw is None:
        return None
    count = _U32.unpack_from(raw, 0)[0]
    rows = []
    at = 4
    for index in range(count):
        tag, major, minor, meta_count, offset, size = _GRUB_ROW.unpack_from(raw, at)
        at += _GRUB_ROW.size
        meta = []
        if metadata:
            for _ in range(meta_count):
                meta.append(_META_ROW.unpack_from(raw, at))
                at += _META_ROW.size
        rows.append((index, tag, major, minor, offset, size, meta))
    return rows


def mtpr_blobs(data) -> list[bytes] | None:
    """wheel_default_paint._mtpr_blobs と同じ（付属情報も _parse_blobs と同じく確かめる）。扱えなければ None。"""
    rows = grub_rows(data, metadata=True, max_count=20000)
    if rows is None:
        return None
    payload = bytes(data)
    return [payload[offset:offset + size] for _i, tag, _a, _b, offset, size, _m in rows if tag == MTPR_TAG]


# ---- シェーダーの XML ----

def _elements_from(raw: bytes, xml: bytes) -> tuple[list[tuple], int]:
    """lo4_xml_elements の出力を [(深さ, 親の番号, 名前, 属性の辞書)] にする。(要素, 次の位置)。"""
    count = _U32.unpack_from(raw, 0)[0]
    at = 4
    elements = []
    for _ in range(count):
        depth, parent, tag_at, tag_len, attr_count = _ELEMENT.unpack_from(raw, at)
        at += _ELEMENT.size
        attrib = {}
        for _ in range(attr_count):
            name_at, name_len, value_at, value_len = _ATTRIBUTE.unpack_from(raw, at)
            at += _ATTRIBUTE.size
            attrib[xml[name_at:name_at + name_len].decode("ascii")] = xml[value_at:value_at + value_len].decode("ascii")
        elements.append((depth, -1 if parent == 0xFFFFFFFF else parent, xml[tag_at:tag_at + tag_len].decode("ascii"),
                         attrib))
    return elements, at


def xml_elements(xml) -> list[tuple] | None:
    """XML の要素の一覧（文書の順。[(深さ, 親の番号, 名前, 属性の辞書)]）。今の原本の形でなければ None。"""
    xml = bytes(xml)
    raw = native_kernels.xml_elements(xml)
    if raw is None:
        return None
    return _elements_from(raw, xml)[0]


def parameter_name_crc32(xml) -> dict[str, str] | None:
    """wheel_default_paint._read_shader_parameter_names と同じ（全要素の parametername → CRC32 の 16 進）。"""
    import zlib
    elements = xml_elements(xml)
    if elements is None:
        return None
    names: dict[str, str] = {}
    for _depth, _parent, _tag, attrib in elements:
        name = attrib.get("parametername")
        if name:
            names[f"{zlib.crc32(name.encode('ascii')):08x}"] = name
    return names


def _children(elements: list[tuple], parent: int, tag: str) -> list[int]:
    return [index for index, element in enumerate(elements) if element[1] == parent and element[2] == tag]


def tire_shader_xml_ids(xml) -> dict[int, tuple[str, int]] | None:
    """source_tire_shader_binding.shader_xml_ids と同じ対応。決まりに合わない（エラーになる）ときも None（呼び出し側の
    Python が今までのエラーを出す）。"""
    import zlib
    elements = xml_elements(xml)
    if elements is None:
        return None
    variants = [child for index in _children(elements, 0, "Variants") for child in _children(elements, index, "ExportVariant")]
    if not variants:
        return None
    mapping: dict[int, tuple[str, int]] = {}
    for group, tag, expected_type in (("Textures", "Texture", 6), ("Parameters", "Parameter", -1)):
        for index in [child for parent in _children(elements, 0, group) for child in _children(elements, parent, tag)]:
            name = elements[index][3].get("parametername") or ""
            if not name.isascii() or not name or len(name) > 160:
                return None
            key = zlib.crc32(name.encode("ascii"))
            if key in mapping:
                return None
            mapping[key] = (name, expected_type)
    if zlib.crc32(b"UniqueNorm_Tires_PGTexture") not in mapping:
        return None
    return mapping


class ShaderPlan:
    """1 つのシェーダー（ShaderBin と XML）の、引数の番号・既定値の記録の位置と、XML の Parameter の属性。

    parameter_ids・texture_ids は material_runtime._shader_parameter_ids_uncached・
    _shader_texture_parameter_ids_uncached と同じ辞書（呼び出し側は変えない）。
    """

    __slots__ = ("parameter_ids", "texture_ids", "parameter_attribs", "_parameter_names", "_parameter_id_bytes",
                 "_parameter_sizes", "_parameter_sizes_c", "_parameter_records_c", "_texture_names", "_texture_id_bytes",
                 "_texture_sizes", "defaults", "lock", "user_colors", "focus_indices", "sha256")

    def __init__(self, parameter_ids: dict, texture_ids: dict, parameter_attribs: list[dict]) -> None:
        self.parameter_ids = parameter_ids
        self.texture_ids = texture_ids
        self.parameter_attribs = parameter_attribs
        self._parameter_names = list(parameter_ids)
        self._parameter_id_bytes = b"".join(bytes.fromhex(meta["parameter_id_hex"]) for meta in parameter_ids.values())
        self._parameter_sizes = [int(meta["size"]) for meta in parameter_ids.values()]
        count = max(len(self._parameter_sizes), 1)
        # resolve に渡す配列（表ごとに 1 回作り、読むだけなので糸で共有してよい）
        self._parameter_sizes_c = (ctypes.c_int32 * count)(*self._parameter_sizes)
        self._parameter_records_c = (ctypes.c_uint32 * count)(
            *[int(meta["default_record_offset"]) & 0xFFFFFFFF for meta in parameter_ids.values()])
        self._texture_names = list(texture_ids)
        self._texture_id_bytes = b"".join(bytes.fromhex(meta["parameter_id_hex"]) for meta in texture_ids.values())
        self._texture_sizes = [0] * len(self._texture_names)
        self.defaults: dict | None = None  # 名前 → decode_shader_default の値（呼び出し側が 1 回だけ作る）
        self.lock = threading.Lock()
        # 呼び出し側（material_runtime）が表ごとに 1 回だけ求めて置く物（2026-11-23。材質ごとに求め直していた）
        self.user_colors: dict | None = None  # semantic_external_user_color_evidence の結果
        self.focus_indices: list[int] | None = None  # focus_parameters が残す引数の番号（ids の順）
        self.sha256: tuple[str, str] | None = None  # (ShaderBin の SHA-256, XML の SHA-256)

    def override_positions(self, material_data) -> list[int] | None:
        """引数ごとの、材質の上書きの記録の位置（find_material_override_record と同じ 03 04 の位置。無ければ -1。
        別名の付いた記録なら、位置 +6 の別名の数が 1 以上）。"""
        return native_kernels.material_overrides(material_data, self._parameter_id_bytes, self._parameter_sizes, 0)

    def resolve(self, shader_data, base_data, blobs: list) -> "ResolvedMaterial | None":
        """ShaderBin shader_data（この表を作った物）・親の材質 base_data・MTPR の本体 blobs から、材質 1 つの引数と
        テクスチャの割当を 1 回で解く（material_resolve.rs。2026-11-23）。部品が無ければ None。"""
        base = bytes(base_data)
        blobs = [bytes(blob) for blob in blobs]
        raw = native_kernels.material_resolve(bytes(shader_data), base, blobs, self._parameter_id_bytes,
                                              self._parameter_sizes_c, self._parameter_records_c,
                                              len(self._parameter_names), self._texture_id_bytes,
                                              len(self._texture_names))
        if raw is None:
            return None
        return ResolvedMaterial(self, raw, base, blobs)

    def texture_bindings(self, material_data) -> list[dict] | None:
        """material_runtime.material_texture_bindings と同じ一覧。ASCII でない参照があれば None。"""
        rows = native_kernels.material_overrides(material_data, self._texture_id_bytes, self._texture_sizes, 1)
        if rows is None:
            return None
        data = bytes(material_data)
        result = []
        for index, name in enumerate(self._texture_names):
            status, record, start, end, major, minor, path_hash, _reserved = rows[index * 8:index * 8 + 8]
            if status == 2:
                return None
            if status != 1:
                continue
            result.append({
                "parameter_name": name,
                "parameter_id_hex": self.texture_ids[name]["parameter_id_hex"],
                "path": data[start:end].decode("utf-8"),
                "path_hash": None if path_hash < 0 else int(path_hash),
                "record_offset": int(record),
                "version": [int(major), int(minor)],
                "type": "Texture2D",
            })
        return result


_PARAM_ROW = 52  # 旗（1）＋（型 1＋値 16）× 3
_TEXTURE_ROW = struct.Struct("<BBIIIBBq")


def _decode_value(kind: int, raw: bytes, size: int):
    """decode_shader_default・_override_value_at と同じ式（size 4 は浮動小数 4 つ、型 3 は真偽、ほかは浮動小数）。"""
    if size == 4:
        return [round(float(v), 9) for v in struct.unpack("<4f", raw)]
    if kind == 0x03:
        return bool(struct.unpack("<I", raw[:4])[0])
    return round(float(struct.unpack("<f", raw[:4])[0]), 9)


class ResolvedMaterial:
    """ShaderPlan.resolve の結果（lo4_material_resolve の出力。値は読むときに数にする）。

    引数の番号 index は plan の ids の順。slot は 0 既定値、1 親の上書き、2 MTPR の上書き。
    """

    __slots__ = ("plan", "raw", "base", "blobs", "_textures_at")

    def __init__(self, plan: "ShaderPlan", raw: bytes, base: bytes, blobs: list[bytes]) -> None:
        self.plan = plan
        self.raw = raw
        self.base = base
        self.blobs = blobs
        self._textures_at = _PARAM_ROW * len(plan._parameter_names)

    def flags(self, index: int) -> int:
        """bit0 既定値あり、bit1 親の上書きあり、bit2 MTPR の上書きあり、bit3 親の上書きは別名の付いた記録、
        bit4 MTPR の上書きは別名の付いた記録（2026-11-30）。"""
        return self.raw[index * _PARAM_ROW]

    def value(self, index: int, slot: int):
        """index 番目の引数の slot の値（無ければ None）。"""
        if not (self.raw[index * _PARAM_ROW] >> slot) & 1:
            return None
        at = index * _PARAM_ROW + 1 + 17 * slot
        return _decode_value(self.raw[at], self.raw[at + 1:at + 17], self.plan._parameter_sizes[index])

    def counts(self, held: set[int] | frozenset[int] = frozenset()) -> tuple[int, int, int]:
        """(親の上書きの数, MTPR の上書きの数, どちらかのある数)。

        held の番号の引数は、別名の付いた記録の上書きを数えない（表示に入れない引数。2026-11-30）。
        """
        base_count = inline_count = merged_count = 0
        for index in range(len(self.plan._parameter_names)):
            flags = self.raw[index * _PARAM_ROW]
            if index in held:
                if flags & 8:
                    flags &= ~2
                if flags & 16:
                    flags &= ~4
            base_count += (flags >> 1) & 1
            inline_count += (flags >> 2) & 1
            merged_count += 1 if flags & 6 else 0
        return base_count, inline_count, merged_count

    def texture_bindings(self) -> list[dict] | None:
        """親→MTPR の順に重ねたテクスチャの割当（名前の順）。ASCII でない参照があれば None（Python の処理に任せる）。"""
        rows: list[dict] = []
        at = self._textures_at
        for name in self.plan._texture_names:
            status, source, record, start, end, major, minor, path_hash = _TEXTURE_ROW.unpack_from(self.raw, at)
            at += _TEXTURE_ROW.size
            if status == 2:
                return None
            if status != 1:
                continue
            data = self.base if source == 0 else self.blobs[source - 1]
            rows.append({
                "parameter_name": name,
                "parameter_id_hex": self.plan.texture_ids[name]["parameter_id_hex"],
                "path": data[start:end].decode("utf-8"),
                "path_hash": None if path_hash < 0 else int(path_hash),
                "record_offset": int(record),
                "version": [int(major), int(minor)],
                "type": "Texture2D",
            })
        rows.sort(key=lambda row: row["parameter_name"])
        return rows


_PLANS: "OrderedDict[tuple[bytes, bytes], ShaderPlan | None]" = OrderedDict()
_PLANS_LIMIT = 32
_PLANS_LOCK = threading.Lock()


def _build_plan(shader: bytes, xml: bytes) -> ShaderPlan | None:
    raw = native_kernels.shader_ids(shader, xml)
    if raw is None:
        return None
    elements, at = _elements_from(raw, xml)
    count = _U32.unpack_from(raw, at)[0]
    at += 4
    parameter_ids: dict[str, dict] = {}
    texture_ids: dict[str, dict] = {}
    parameter_attribs: list[dict] = []
    for _ in range(count):
        index, kind, found, param_id, record_pos, name_pos = _ID_ROW.unpack_from(raw, at)
        at += _ID_ROW.size
        attrib = elements[index][3]
        if kind == 0:
            parameter_attribs.append(attrib)
        if not found:
            continue
        xml_name = attrib.get("parametername") or ""
        if kind == 0:
            parameter_ids[xml_name] = {
                "xml_name": xml_name,
                "parameter_id_hex": param_id.hex(),
                "default_record_offset": record_pos,
                "size": int(attrib.get("size", "0") or 0),
                "referenced": str(attrib.get("referenced", "")).casefold() == "true",
                "name_offset": name_pos,
            }
        else:
            texture_ids[xml_name] = {
                "xml_name": xml_name,
                "parameter_id_hex": param_id.hex(),
                "default_record_offset": record_pos,
                "referenced": str(attrib.get("referenced", "")).casefold() == "true",
                "name_offset": name_pos,
            }
    return ShaderPlan(parameter_ids, texture_ids, parameter_attribs)


def shader_plan(shader_data, xml_data) -> ShaderPlan | None:
    """シェーダーの引数の番号の表（同じバイト列の結果はプロセスの中で覚える）。部品が無い・扱わない XML なら None。

    中の辞書は呼び出し側で変えないこと（覚えた物を共有する）。size の属性が数でないなどで Python の処理がエラーに
    なる XML も None（呼び出し側の Python が今までのエラーを出す）。
    """
    if not available() or type(shader_data) is not bytes or type(xml_data) is not bytes:
        return None
    key = (shader_data, xml_data)
    with _PLANS_LOCK:
        if key in _PLANS:
            _PLANS.move_to_end(key)
            return _PLANS[key]
    try:
        plan = _build_plan(shader_data, xml_data)
    except (ValueError, UnicodeDecodeError):
        plan = None
    with _PLANS_LOCK:
        _PLANS[key] = plan
        while len(_PLANS) > _PLANS_LIMIT:
            _PLANS.popitem(last=False)
    return plan


# ---- 材質の中の文字列 ----

def material_refs(data) -> tuple[str, list[str], list[str]] | None:
    """(シェーダーの系統, シェーダーの Game: の参照, Swatch の Game: の参照)。shader_family_from_material・
    _shader_refs_from_material・_texture_refs_from_material と同じ。扱えなければ None。"""
    raw = native_kernels.material_refs(data)
    if raw is None:
        return None
    data = bytes(data)
    start, length = _SPAN.unpack_from(raw, 0)
    family = data[start:start + length].decode("ascii")
    at = 8
    lists = []
    for _ in range(2):
        count = _U32.unpack_from(raw, at)[0]
        at += 4
        refs = []
        for _ in range(count):
            start, length = _SPAN.unpack_from(raw, at)
            at += 8
            refs.append(data[start:start + length].decode("ascii"))
        lists.append(refs)
    return family, lists[0], lists[1]


# ---- MTPR と DFPR ----

def mtpr_records(raw, *, strict: bool) -> list[dict] | None:
    """MTPR の記録。strict が偽なら body_trim_default_color._read_parameters_tolerant、真なら
    source_tire_shader_binding._read_parameters と同じ一覧。形式が想定と違えば None。"""
    out = native_kernels.mtpr_records(raw, strict=strict)
    if out is None:
        return None
    raw = bytes(raw)
    count = _U32.unpack_from(out, 0)[0]
    at = 4
    rows = []
    for _ in range(count):
        key, typ, size, kind, value = _MTPR_ROW.unpack_from(out, at)
        at += _MTPR_ROW.size
        if strict:
            if typ in (0, 1, 5, 9):
                parsed = list(struct.unpack("<4f", value))
            elif typ == 2:
                parsed = struct.unpack("<f", value[:4])[0]
            elif typ in (3, 4):
                parsed = struct.unpack("<i", value[:4])[0]
            elif typ == 6:
                start, length = _SPAN.unpack_from(value, 0)
                parsed = raw[start:start + length].decode("utf-8")
            elif typ == 7:
                parsed = list(struct.unpack("<ii", value[:8]))
            elif typ == 11:
                parsed = list(struct.unpack("<ff", value[:8]))
            elif typ == 8:
                parsed = {"gradient_entries": _U32.unpack_from(value, 0)[0]}
            else:
                return None
            rows.append({"parameter_crc32": f"{key:08x}", "type": typ, "value": parsed, "bytes": size})
        else:
            if typ in (0, 1, 5, 9, 12):
                parsed = list(struct.unpack("<4f", value))
            elif typ in (2, 3, 4):
                parsed = struct.unpack("<f", value[:4])[0] if typ == 2 else struct.unpack("<i", value[:4])[0]
            elif typ == 11:
                parsed = list(struct.unpack("<ff", value[:8]))
            else:
                parsed = None
            rows.append({"parameter_crc32": f"{key:08x}", "type": typ, "value": parsed})
    return rows


def dfpr_rows(raw) -> list[tuple[int, int, bytes]] | None:
    """DFPR 2.1 の記録 [(名前の CRC32, 型, 値の生のバイト列（文字列は本体の中の位置・長さ）)]。形式が違えば None。"""
    out = native_kernels.dfpr_records(raw)
    if out is None:
        return None
    count = _U32.unpack_from(out, 0)[0]
    at = 4
    rows = []
    for _ in range(count):
        key, kind, _value_kind, value = _DFPR_ROW.unpack_from(out, at)
        at += _DFPR_ROW.size
        rows.append((key, kind, value))
    return rows


def dfpr_records(raw) -> list[dict] | None:
    """part_material_fields.decode_dfpr_records と同じ一覧。形式が違えば None。"""
    rows = dfpr_rows(raw)
    if rows is None:
        return None
    raw = bytes(raw)
    result = []
    for key, kind, value in rows:
        parsed: object = None
        if kind in (0, 1, 5, 7, 12):
            parsed = [float(v) for v in struct.unpack("<4f", value)]
        elif kind == 2:
            parsed = float(struct.unpack("<f", value[:4])[0])
        elif kind == 3:
            parsed = bool(struct.unpack("<I", value[:4])[0])
        elif kind == 4:
            parsed = int(struct.unpack("<i", value[:4])[0])
        elif kind == 11:
            parsed = [float(v) for v in struct.unpack("<2f", value[:8])]
        elif kind == 6:
            start, length = _SPAN.unpack_from(value, 0)
            parsed = raw[start:start + length].decode("ascii", "replace")
        result.append({"parameter_crc32": f"{key:08x}", "type": kind, "value": parsed})
    return result


def dfpr_color(raw, target_crc32: int) -> tuple[bool, list[float] | None]:
    """body_trim_default_color._shader_color_default の DFPR の探し方（型 0・1 で名前の CRC32 が同じ最初の記録）。

    (部品で読めたか, 値)。読めなければ (False, None)（呼び出し側の Python が読み直す）。
    """
    rows = dfpr_rows(raw)
    if rows is None:
        return False, None
    for key, kind, value in rows:
        if kind in (0, 1) and key == target_crc32:
            return True, list(struct.unpack("<4f", value))
    return True, None
