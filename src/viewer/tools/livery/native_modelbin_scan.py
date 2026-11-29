"""ModelBin 1 つの塊の一覧・Mesh の見出し・骨の姿勢を、自前の部品（convert_decode.rs の lo4_modelbin_scan）で 1 回で読む
（2026-11-23。車体の変換の「車の読みと解読」）。

independent_chassis の parse_bundle・mesh_decode・read_bones・world_bone_matrices と同じ形（Blob・Mesh・Bone・
4×4 の numpy の行列）を返す。部品が無い・束の形が違うときは None（呼び出し側は今までの処理で読み、同じエラーを出す）。
Mesh・骨のうち部品が読めなかった物は None（呼び出し側が今までの処理で読み直して、同じエラーを出す）。
Mesh は、使うときに作る（記録はまとまったバイト列のまま持つ）。
"""
from __future__ import annotations

import struct

import numpy as np

from . import native_kernels
from .independent_chassis.modelbin_geometry_decoder import Blob, Mesh, Usage
from .independent_chassis.source_skeleton_pose import Bone

_HEAD = struct.Struct("<4sIIIII")
_BLOB = struct.Struct("<4sBBHIIqi")
_MESH_HEAD = struct.Struct("<III")
_FIXED = struct.Struct("<hHHBBIBBH6iII")
_USAGE = struct.Struct("<iIIII")
_TAIL_IDS = struct.Struct("<iI")
_LINK = struct.Struct("<hhhH")


class ModelBinScan:
    """lo4_modelbin_scan の結果。blobs は parse_bundle と同じ一覧。"""

    __slots__ = ("blobs", "_records", "_meshes", "bones", "world", "bones_failed")

    def __init__(self, blobs, records, bones, world, bones_failed):
        self.blobs = blobs
        self._records = records  # 塊の位置（offset） → 記録の memoryview（読めなかった Mesh は None）
        self._meshes: dict[int, Mesh] = {}
        self.bones = bones
        self.world = world
        self.bones_failed = bones_failed

    def mesh(self, blob: Blob) -> Mesh | None:
        """mesh_decode(raw, blob) と同じ Mesh。部品が読まなかった・読めなかった Mesh は None。"""
        found = self._meshes.get(blob.offset)
        if found is not None:
            return found
        record = self._records.get(blob.offset)
        if record is None:
            return None
        mesh = _mesh_from_record(blob, record)
        self._meshes[blob.offset] = mesh
        return mesh

    def lod(self, blob: Blob) -> int | None:
        """mesh_lod(raw, blob) と同じ値（読めなかった Mesh は None）。"""
        record = self._records.get(blob.offset)
        if record is None:
            return None
        groups = struct.unpack_from("<I", record, 0)[0]
        return struct.unpack_from("<H", record, 4 + 8 * groups + 2)[0]


def _mesh_from_record(blob: Blob, record) -> Mesh:
    groups = struct.unpack_from("<I", record, 0)[0]
    at = 4
    values = struct.unpack_from(f"<{4 * groups}h", record, at)
    material_groups = tuple(tuple(values[i:i + 4]) for i in range(0, 4 * groups, 4))
    at += 8 * groups
    (bone, lod, bucket, order, skin, morph, damage, index32, topo,
     idx_id, idx_off, idx_draw, vtx_off, count, prims, refcount, nref) = _FIXED.unpack_from(record, at)
    at += _FIXED.size
    refs = struct.unpack_from(f"<{nref}I", record, at) if nref else ()
    at += 4 * nref
    layout, nuse = _TAIL_IDS.unpack_from(record, at)
    at += _TAIL_IDS.size
    usages = tuple(Usage(*_USAGE.unpack_from(record, at + 20 * i)) for i in range(nuse))
    at += 20 * nuse
    mid, sid = struct.unpack_from("<ii", record, at)
    at += 8
    floats = struct.unpack_from("<28f", record, at)
    uvs = tuple(tuple(floats[i:i + 4]) for i in range(0, 20, 4))
    return Mesh(blob, material_groups[0], material_groups, bone, lod, bucket, order, skin, morph, bool(damage),
                4 if index32 else 2, topo, idx_id, idx_off, idx_draw, vtx_off, count, prims, refcount, tuple(refs),
                layout, usages, mid, sid, uvs, tuple(floats[20:24]), tuple(floats[24:28]))


def scan_modelbin(raw) -> ModelBinScan | None:
    lib = native_kernels.library()
    if lib is None or not hasattr(lib, "lo4_modelbin_scan"):
        return None
    data = raw if isinstance(raw, bytes) else bytes(raw)
    out = native_kernels._buffer_call(lib.lo4_modelbin_scan, (data, len(data)), 4096 + len(data) // 2)
    if out is None:
        return None
    view = memoryview(out)
    magic, version, blob_count, mesh_count, bone_state, bone_count = _HEAD.unpack_from(view, 0)
    if magic != b"LMSC" or version != 1:
        return None
    at = _HEAD.size
    blobs = []
    for _ in range(blob_count):
        tag, major, minor, _pad, offset, length, meta_id, name_len = _BLOB.unpack_from(view, at)
        at += _BLOB.size
        name = None
        if name_len >= 0:
            name = bytes(view[at:at + name_len]).decode("latin-1")
            at += name_len
        blobs.append(Blob(tag.decode("latin-1"), (major, minor), offset, length,
                          None if meta_id < 0 else int(meta_id), name))
    records = {}
    for _ in range(mesh_count):
        index, status, body_len = _MESH_HEAD.unpack_from(view, at)
        at += _MESH_HEAD.size
        if status == 0:
            records[blobs[index].offset] = view[at:at + body_len]
            at += body_len
    bones = world = None
    if bone_state == 1:
        bones, world = [], []
        for _ in range(bone_count):
            name_len = struct.unpack_from("<I", view, at)[0]
            at += 4
            name = bytes(view[at:at + name_len]).decode("latin-1")
            at += name_len
            parent, first, nxt, _pad = _LINK.unpack_from(view, at)
            at += _LINK.size
            matrices = np.frombuffer(view, dtype="<f8", count=32, offset=at).reshape(2, 4, 4)
            at += 256
            bones.append(Bone(name, parent, first, nxt, np.array(matrices[0])))
            world.append(np.array(matrices[1]))
    return ModelBinScan(blobs, records, bones, world, bone_state == 2)
