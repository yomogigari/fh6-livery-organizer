"""FH6 の元の材質の ID → MatI の組。シェーダー・PBR の色は作らない。

材質の見た目が同じだとは言わない。この段は、シェーダー・テクスチャーの結び付けを
確かめるまで、元の中身の SHA と材質の識別を保つ。
"""
from __future__ import annotations
from dataclasses import dataclass
import re
from hashlib import sha256
from .modelbin_geometry_decoder import Blob,Mesh,parse_bundle,data,DecodeError

@dataclass(frozen=True)
class MaterialRef:
    id:int
    name:str
    source_blob_sha256:str
    source_blob_bytes:int
    nested_blob_tags:tuple[str,...]
    pbr_verified:bool=False
    # MatI の中の最初の Game:\...\*.materialbin の参照（親の材質）。無ければ空。
    parent_materialbin:str=''


_PARENT_MATERIALBIN=re.compile(rb'(?i)game:\\[^\x00\r\n]*?\.materialbin')


def original_materials(raw:bytes,blobs:list[Blob])->dict[int,MaterialRef]:
    result={}
    for b in blobs:
        if b.tag!='MatI':continue
        if b.meta_id is None or not b.name or b.meta_id in result:
            raise DecodeError('source material identity is missing or duplicated')
        payload=bytes(data(raw,b))
        if payload and not payload.startswith(b'burG'):
            raise DecodeError('original material payload lacks Forza Bundle signature')
        nested=parse_bundle(payload) if payload else []
        # 親の MaterialBin の参照（material_runtime._game_refs_from_material と同じ形の文字列）。
        parent=_PARENT_MATERIALBIN.search(payload) if payload else None
        result[b.meta_id]=MaterialRef(b.meta_id,b.name,sha256(payload).hexdigest(),len(payload),
                                      tuple(item.tag for item in nested),
                                      parent_materialbin=parent.group(0).decode('ascii','replace') if parent else '')
    return result


def resolve_mesh_material(mesh:Mesh,materials:dict[int,MaterialRef])->MaterialRef|None:
    if len(mesh.material_groups)<1:
        raise DecodeError('source Mesh has no MaterialGroup')
    # 参照製品の MeshBlob v1.9 以降は要素 [1] を使う。グループの中身が混ざっているときは、
    # サブメッシュごとの材質の対応が決まるまで断る。
    source_ids=set()
    for group in mesh.material_groups:
        if len(group)!=4:raise DecodeError('unexpected material group width')
        source_ids.add(group[1])
    if len(source_ids)!=1:
        raise DecodeError('multiple mesh MaterialGroup bindings require submesh association')
    material_id=next(iter(source_ids))
    if material_id<0:
        if mesh.blob.name=='Shadow' and mesh.bucket & 8 and not(mesh.bucket & 16):
            return None
        raise DecodeError('unresolved negative source material ID on visible surface')
    if material_id not in materials:
        raise DecodeError('visible mesh source MatI reference absent')
    # ProxyLOD の材質の記録には、空の物がある。シェーダーが無いという
    # 手がかりはそのまま残し、PBR の値を作ったり、メッシュを黙って落としたりしない。
    return materials[material_id]
