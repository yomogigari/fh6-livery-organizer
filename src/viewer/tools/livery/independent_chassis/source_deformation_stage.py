"""FH6 の元データの Skin・Morph の記録の結び付け。実行時の姿勢は推測しない。

ModelBin の Mesh の元の識別子、正確な番号の範囲、元の半精度の浮動小数、
幅、骨格の範囲が、すべて合ってから結び付けを出す。
このモジュールは、ゲームの実行時の関節の姿勢・変形の係数・シェーダーを計算しない。
確かめた並びの形と、このプロジェクトの今までの
original-skin-half-decoder の研究をもとにした自前のコード。元のゲームのバイトは同梱しない。
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import numpy as np
from .modelbin_geometry_decoder import Blob, Mesh, DecodeError, data, mesh_index_range


@dataclass(frozen=True)
class SkinBinding:
    original_buffer_id: int
    original_record_start: int
    vertex_count: int
    skeleton_bone_count: int
    buffer_sha256: str
    bone_indices: np.ndarray  # 形 (vertex_count, 1|2)。元のままの識別子
    weights: np.ndarray  # 形 (vertex_count, 1|2)。元の、正規化した半精度の浮動小数


@dataclass(frozen=True)
class MorphBinding:
    original_buffer_id: int
    original_record_start: int
    vertex_count: int
    target_count: int
    buffer_sha256: str
    position_deltas: np.ndarray   # 形 (n, targets, 3)。元のままの、ローカルの差
    normal_deltas: np.ndarray     # 形 (n, targets, 3)。元のままの、ローカルの差
    position_weight_indices: np.ndarray
    normal_weight_indices: np.ndarray
    is_damage: bool  # true はネイティブの損傷のシェーダー・係数の経路で、ふつうの取り付けではない


def _identified_buffer(raw: bytes, mesh: Mesh, blobs: list[Blob], *, kind: str):
    if kind == 'Skin':
        source_id=mesh.skin_id
        count=mesh.skin_count
    elif kind == 'MBuf':
        source_id=mesh.morph_id
        count=mesh.morph_count
    else:
        raise DecodeError('unknown original deformation kind')
    if count == 0:
        if source_id != -1:
            raise DecodeError(f'zero source {kind} count has a buffer reference')
        return None
    if not 0 < count <= 32 or source_id < 0:
        raise DecodeError(f'unsupported source {kind} elements or missing original buffer id')
    candidates=[b for b in blobs if b.tag==kind and b.meta_id==source_id]
    if len(candidates)!=1:
        raise DecodeError(f'{kind} reference is missing or not unique; no ordinal fallback')
    b=candidates[0]
    if b.v!=(1,1):
        raise DecodeError(f'unsupported original {kind} buffer version')
    payload=data(raw,b)
    if len(payload)<16:
        raise DecodeError(f'original {kind} header truncated')
    # ForzaTools の BufferHeader v1.1。形式と小さな要素の数を正とする。
    import struct
    num,bytes_count,stride,sub,unused,fmt=struct.unpack_from('<iiHBBi',payload)
    if (num<1 or num>3_000_000 or bytes_count<1 or bytes_count>128*1024*1024
        or unused!=0 or len(payload)!=16+bytes_count or num*stride!=bytes_count):
        raise DecodeError(f'{kind} buffer length/subheader inconsistency')
    lo,hi=mesh_index_range(raw,mesh,blobs)
    first=lo+mesh.vertex_offset
    last=hi+mesh.vertex_offset
    if first<0 or last>=num or last<first:
        raise DecodeError(f'{kind} source vertex indices do not fit the referenced buffer')
    return b,payload,first,last+1,sub,fmt,stride


def decode_original_skin(raw: bytes,mesh: Mesh,blobs: list[Blob],*,bone_count:int)->SkinBinding|None:
    """番号付きの元の Skin の半精度の重み・Bone の ID を読む。バインドポーズはかけない。"""
    if not 1<=bone_count<=2048:
        raise DecodeError('source skin skeleton has invalid bone count')
    source=_identified_buffer(raw,mesh,blobs,kind='Skin')
    if source is None:
        return None
    blob,payload,first,end,sub,fmt,stride=source
    if fmt!=34 or stride!=mesh.skin_count*4 or sub!=mesh.skin_count or mesh.skin_count not in (1,2):
        raise DecodeError('unsupported original Skin weight/pair format')
    n=end-first
    raw_pairs=np.ndarray((n,mesh.skin_count,2),dtype='<f2',buffer=payload,
                         offset=16+first*stride,strides=(stride,4,2)).astype('f4')
    weights=raw_pairs[:,:,0]
    joints=raw_pairs[:,:,1]
    if (not np.isfinite(raw_pairs).all() or np.any(weights<0) or np.any(weights>1)
        or np.any(joints<0) or np.any(joints>=bone_count)
        or np.any(joints!=np.floor(joints))
        or np.any(np.abs(weights.sum(axis=1)-1)>0.002)):
        raise DecodeError('original Skin half weights or Bone IDs are invalid')
    return SkinBinding(mesh.skin_id,first,n,bone_count,sha256(payload).hexdigest(),
                       joints.astype('i4'),weights.copy())


def decode_original_morph(raw: bytes,mesh: Mesh,blobs: list[Blob])->MorphBinding|None:
    """元の位置・法線の半精度の差と、ネイティブの重みの番号のスロットを残す。

    これらの記録は、確かめたゲームの係数と、損傷か取り付けかを分けた
    元データが無いと計算できない。係数を 0 と決めつけない。
    """
    source=_identified_buffer(raw,mesh,blobs,kind='MBuf')
    if source is None:
        return None
    blob,payload,first,end,sub,fmt,stride=source
    targets=mesh.morph_count
    if fmt!=10 or sub!=2*targets or stride!=16*targets:
        raise DecodeError('unsupported original MBuf target/half-delta layout')
    n=end-first
    values=np.ndarray((n,2*targets,4),dtype='<f2',buffer=payload,
                      offset=16+first*stride,strides=(stride,8,2)).astype('f4')
    if not np.isfinite(values).all():
        raise DecodeError('original Morph contains nonfinite delta or weight slot')
    slots=values[:,:,3]
    if np.any(slots<0) or np.any(slots>=32) or np.any(slots!=np.floor(slots)):
        raise DecodeError('original Morph references an unsupported weight slot')
    return MorphBinding(mesh.morph_id,first,n,targets,sha256(payload).hexdigest(),
                        values[:,:targets,:3].copy(),values[:,targets:,:3].copy(),
                        slots[:,:targets].astype('i4'),slots[:,targets:].astype('i4'),
                       bool(mesh.is_morph_damage))


def skin_attach_bone(raw: bytes, mesh: Mesh, blobs: list[Blob], bones) -> int | None:
    """骨格の根（親の無い骨）に載り、スキンで動くメッシュの、付け先の骨の番号（2026-12-08）。

    詳しい段階のウイング・ミラーなどは、メッシュの骨が根（<root>）で、頂点はスキンでその部品だけの骨（boneWing_001・
    boneMirrorL_001 など）に付く。その骨は部品の骨格で車の骨（boneTrunk・root_boneMirrorL）の子。重みの一番大きい骨から
    親へたどり、このメッシュの重みに出てこない最初の骨を付け先とする（ゲームでトランク・ドアと一緒に動く骨）。
    スキンが無い・根でない・読めないメッシュは None（今までどおりメッシュの骨を使う）。"""
    if mesh.skin_count <= 0 or not 0 <= mesh.bone < len(bones) or bones[mesh.bone].parent >= 0:
        return None
    try:
        skin = decode_original_skin(raw, mesh, blobs, bone_count=len(bones))
    except DecodeError:
        return None
    if skin is None or not skin.vertex_count:
        return None
    totals = np.bincount(skin.bone_indices.reshape(-1), weights=skin.weights.reshape(-1).astype(np.float64),
                         minlength=len(bones))
    used = set(int(index) for index in np.nonzero(totals > 0)[0])
    if not used:
        return None
    index = int(np.argmax(totals))
    seen = 0
    while index in used:
        index = bones[index].parent
        seen += 1
        if index < 0 or seen > len(bones):
            return None
    return index


def mesh_bone_name(raw: bytes, mesh: Mesh, blobs: list[Blob], bones) -> str:
    """GLB の lo4fh6_original_rigid_bone_name に書く骨の名前。根に載りスキンで動くメッシュは付け先の骨
    （skin_attach_bone）、ほかはメッシュの骨。番号が外なら空（2026-12-08）。"""
    attach = skin_attach_bone(raw, mesh, blobs, bones)
    index = attach if attach is not None else mesh.bone
    return bones[index].name if 0 <= index < len(bones) else ''
