"""車体の変換の「Mesh ごとの役割・隠す面・材質と覆い・記録（extras）」を、自前の部品（Rust、convert_select.rs の
lo4_convert_select）で、Carbin の置き場所（ModelRef）1 つ分まとめて求める包み（2026-11-23）。

source_stock_glb.build_research_stock_geometry_glb の製品の道（静止の部品・変形の入力なし・Shader の照合なし・ホイールの
識別の試行なし）で、メッシュの幾何（native_mesh_geometry）を求めた後の、Python に残っていた Mesh ごとの処理を置き換える。
- 置き場所ごとに 1 回だけ部品を呼ぶ。入力は 1 つのバイト列（材質の表は ModelBin ごと、結び付けの表は組ごとに 1 回詰めて
  使い回す）。出力は JSON の文字列で、Python は json.loads するだけ。
- 部品が無い・扱えない入力（判定に使う文字列が ASCII でない、材質が解決できない、など Python が例外を出す入力）のときは
  None を返し、呼び出し側は今までの Python の処理で同じ結果・同じ例外を出す。
- 結果の extras は、今までの辞書と同じ鍵・同じ並び。数え上げ（counts）は Counter.update で足す（0 の鍵も残る）。
"""
from __future__ import annotations

import ctypes
import json
import struct

from . import native_kernels

_HEAD = struct.Struct("<4sIIqiI")  # 印・版・旗・draw_groups・部品の種類（原本の値）・選択肢の数
_MESH_HEAD = struct.Struct("<IiIIIIII")  # 位置・骨・段階・bucket・順・skin・morph・組の数
_MESH_TAIL = struct.Struct("<BBHIIId")  # 法線なし・UV の有無（ビット）・0・頂点の数・元の三角形の数・番号の数・Y の最大
_FLAG_LOOSE = 1
_FLAG_ATTACHMENT_BOUND = 2
_FLAG_ATTACHMENT_NONIDENTITY = 4
_FLAG_NONROOT = 8
_FLAG_WINDOW_HINT = 16
_FLAG_WHEEL_BINDING = 32
_UINT64_MAX = (1 << 64) - 1
_INT64_MAX = (1 << 63) - 1
_DECLARED: dict = {}


def _function():
    """部品の lo4_convert_select（無い・古い部品なら None）。"""
    lib = native_kernels.library()
    if lib is None:
        return None
    found = _DECLARED.get(id(lib))
    if found is not None and found[0] is lib:
        return found[1]
    try:
        function = lib.lo4_convert_select
    except AttributeError:
        return None
    function.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                         ctypes.POINTER(ctypes.c_size_t)]
    function.restype = ctypes.c_int64
    _DECLARED[id(lib)] = (lib, function)
    return function


def available() -> bool:
    return _function() is not None


def _text(value) -> bytes | None:
    if type(value) is not str:
        return None
    data = value.encode("utf-8")
    return struct.pack("<I", len(data)) + data


def _int64(value) -> bool:
    return type(value) is int and -_INT64_MAX - 1 <= value <= _INT64_MAX


class NativeSelectPlanner:
    """1 台の変換の間、置き場所ごとに部品を呼ぶ。材質の表・結び付けの表は、同じ物なら 1 回だけ詰める。"""

    def __init__(self, *, loose: bool, mask_xml_sha256: str) -> None:
        self._function = _function()
        self._loose = bool(loose)
        self._mask = _text(mask_xml_sha256)
        self._materials: dict[int, tuple] = {}
        self._bindings: dict[tuple, bytes | None] = {}

    @property
    def available(self) -> bool:
        return self._function is not None and self._mask is not None

    def _materials_block(self, materials: dict) -> bytes | None:
        """source_material_stage.original_materials の表（id → MaterialRef）を詰める。形が違えば None。"""
        found = self._materials.get(id(materials))
        if found is not None and found[0] is materials:
            return found[1]
        parts = [struct.pack("<I", len(materials))]
        block = None
        try:
            for material_id, material in materials.items():
                name, sha, parent = _text(material.name), _text(material.source_blob_sha256), _text(material.parent_materialbin)
                size = material.source_blob_bytes
                if (name is None or sha is None or parent is None or not _int64(material_id)
                        or material.id != material_id or type(size) is not int or not 0 <= size <= _UINT64_MAX):
                    break
                parts.append(struct.pack("<q", material_id))
                parts.append(name)
                parts.append(sha)
                parts.append(struct.pack("<Q", size))
                parts.append(parent)
            else:
                block = b"".join(parts)
        except (AttributeError, struct.error):
            block = None
        self._materials[id(materials)] = (materials, block)
        return block

    def _bindings_block(self, bindings) -> bytes | None:
        """Carbin の材質の結び付け（(名前, 値) の組）を詰める。_original_binding_table と同じ形の確かめ。"""
        if not isinstance(bindings, tuple):
            return None
        try:
            found = self._bindings.get(bindings, False)
        except TypeError:
            return None
        if found is not False:
            return found
        parts = [struct.pack("<I", len(bindings))]
        block = None
        for pair in bindings:
            if (not isinstance(pair, tuple) or len(pair) != 2 or not isinstance(pair[0], str)
                    or type(pair[1]) is not int or not 0 <= pair[1] <= _UINT64_MAX):
                break
            parts.append(_text(pair[0]))
            parts.append(struct.pack("<Q", pair[1]))
        else:
            block = b"".join(parts)
        self._bindings[bindings] = block
        return block

    def head_parts(self, *, source_entry: str, filename: str, identity: str, instance, attachment_bound: bool,
                   attachment_nonidentity: bool, wheel_binding: bool, materials: dict) -> list | None:
        """置き場所 1 つ分の入力の、Mesh の一覧より前の部分（バイト列の一覧）。形が違えば None（2026-11-28 に分けた。
        変換の場 native_convert_stock も同じ物を使う）。"""
        if (type(instance.window_hint) is not bool or not _int64(instance.draw_groups)
                or type(instance.part_type_raw) is not int or not isinstance(instance.option_ids, tuple)
                or not all(_int64(value) for value in instance.option_ids)):
            return None
        flags = ((_FLAG_LOOSE if self._loose else 0) | (_FLAG_ATTACHMENT_BOUND if attachment_bound else 0)
                 | (_FLAG_ATTACHMENT_NONIDENTITY if attachment_nonidentity else 0)
                 | (_FLAG_NONROOT if (instance.snap_to_parent or instance.bone_id > 1) else 0)
                 | (_FLAG_WINDOW_HINT if instance.window_hint else 0)
                 | (_FLAG_WHEEL_BINDING if wheel_binding else 0))
        texts = (_text(source_entry), _text(filename), _text(identity))
        if any(text is None for text in texts) or self._mask is None:
            return None
        bindings = self._bindings_block(instance.material_bindings)
        table = self._materials_block(materials)
        if bindings is None or table is None:
            return None
        try:
            return [_HEAD.pack(b"LSEL", 2, flags, instance.draw_groups, instance.part_type_raw, len(instance.option_ids)),
                    struct.pack(f"<{len(instance.option_ids)}q", *instance.option_ids), *texts, self._mask, bindings, table]
        except (struct.error, TypeError, ValueError, OverflowError):
            return None

    def instance(self, *, source_entry: str, filename: str, identity: str, instance, attachment_bound: bool,
                 attachment_nonidentity: bool, wheel_binding: bool, materials: dict, meshes: list,
                 bone_names=()) -> tuple | None:
        """置き場所 1 つ分。meshes は (Mesh, Blob, NativeMeshGeometry) の一覧（描く順）。

        wheel_binding は、ホイール・ブレーキの識別（source_wheel_or_brake_identity）がある置き場所か（記録に原本の部品の
        種類と Mesh の位置が入る）。
        戻り値は (counts, skipped, extras の一覧)。extras は Mesh ごとの辞書（有効な三角形が無く除いた Mesh は None）。
        部品が扱えなければ None（呼び出し側は今までの処理）。
        """
        function = self._function
        if function is None:
            return None
        parts = self.head_parts(source_entry=source_entry, filename=filename, identity=identity, instance=instance,
                                attachment_bound=attachment_bound, attachment_nonidentity=attachment_nonidentity,
                                wheel_binding=wheel_binding, materials=materials)
        if parts is None:
            return None
        try:
            parts.append(struct.pack("<I", len(meshes)))
            append = parts.append
            for mesh, blob, geometry in meshes:
                groups = mesh.material_groups
                append(_MESH_HEAD.pack(blob.offset, mesh.bone, mesh.lod, mesh.bucket, mesh.bucket_order, mesh.skin_count,
                                       mesh.morph_count, len(groups)))
                if len(groups) == 1:
                    append(struct.pack("<4h", *groups[0]))
                else:
                    append(struct.pack(f"<{4 * len(groups)}h", *[value for group in groups for value in group]))
                name = _text(blob.name or "")
                # 骨の名前（その ModelBin の骨格の、mesh.bone の番号の骨。番号が外なら空。記録の
                # lo4fh6_original_rigid_bone_name。2026-12-07）
                bone_name = _text(bone_names[mesh.bone] if 0 <= mesh.bone < len(bone_names) else "")
                if name is None or bone_name is None:
                    return None
                append(name)
                append(bone_name)
                uv_mask = 0
                for channel in geometry.uvs:
                    uv_mask |= 1 << channel
                append(_MESH_TAIL.pack(geometry.missing_normal, uv_mask, 0, geometry.vertex_count,
                                       geometry.source_triangle_count, geometry.index_count, float(geometry.position_max[1])))
        except (struct.error, TypeError, ValueError, OverflowError):
            return None
        data = b"".join(parts)
        out = native_kernels._buffer_call(function, (data, len(data)), 1024 + 2400 * len(meshes))
        if out is None:
            return None
        try:
            result = json.loads(out)
        except ValueError:
            return None
        if (not isinstance(result, dict) or not isinstance(result.get("counts"), dict)
                or not isinstance(result.get("skipped"), list) or not isinstance(result.get("meshes"), list)
                or len(result["meshes"]) != len(meshes)):
            return None
        return result["counts"], result["skipped"], result["meshes"]
