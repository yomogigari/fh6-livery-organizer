#!/usr/bin/env python3
"""原本Tireの側面文字（TextTexture 2枚）を、受入済みGLBの文字MatIへ接続する。

受入済みGLB・原本・製品既定は変更しない。Texture 2枚とMeshBlobごとのUV affineは
原本ModelBinから照合する。実行時のCarParametersDataは推定値であり、ゲーム値と称さない。
当初はstreet_FE_OW（FEOW）1原本専用だった。原本MatIのTextSwitch=1から作った証拠で
同じ処理を全Tireへ一般化した（Texture SHAは証拠から、件数は4輪×文字MatI数）。
"""
from __future__ import annotations
import hashlib, io, json, os, struct, zipfile
from pathlib import Path
from .source_tire_mati_sidewall_preview import (
    read_glb, source_manifest, read_original_text_extract, attach_variant, TEXT_PARAMS,
    SourceTextError, sha, _glb, verify_original_shader
)
from .source_tire_mesh_uv_affine import mesh_affines
from . import wheel_morph_internal as wm

ROLE_WHEELS=('front_left','front_right','rear_left','rear_right')
# FEOW（street_FE_OW）の文字Texture 2枚。回帰テストの照合用で、処理の条件には使わない。
T30_SHA='d56d24584af7dc779a2a51a825d9f673f092807e12d97891bbeb6d74a2d9d72c'
T29_SHA='d6e93c32f243dfe6de2ad651e6635ddac14b8ded3e0e032cbe8484ab3f2a53d4'


def build_from_originals(glb_path:Path, model_zip:Path, source_report_path,
                         extracted_zip:Path,shader_source_zip:Path) -> tuple[bytes,dict]:
    report,lookup=source_manifest(model_zip,source_report_path)
    verify_original_shader(shader_source_zip,report)
    requested=set(report['unique_sidewall_mati_text_swatch_paths'])
    textures=read_original_text_extract(extracted_zip,requested)
    original=glb_path.read_bytes()
    baseline_doc,baseline_bin=read_glb(original)
    preview,ab=attach_variant(original,report,lookup,textures,TEXT_PARAMS[0])
    doc,bb=read_glb(preview)
    if ab['sidewall_mesh_count']<4:
        raise SourceTextError('原本の文字MatIが4輪分ありません')
    material_rows=[]
    bywheel={}
    original_models={}
    with zipfile.ZipFile(model_zip) as z:
        for m in report['source_mati_entries']:
            original_models[m['modelbin_sha256']]=z.read(m['source_member'])
    index_for_29={}
    for mesh in doc.get('meshes',[]):
        x=mesh.get('extras',{})
        if x.get('lo4_part_type')!='Tire' or x.get('lo4_role')=='hidden':
            continue
        model_sha=x.get('lo4_tire_original_modelbin_sha256')
        if model_sha not in lookup:
            raise SourceTextError('Tire original ModelBin SHA invalid')
        record=lookup[model_sha]['texts'].get(x.get('lo4_tire_original_material_id'))
        if record is None:
            continue
        wheel=x.get('lo4_tire_source_wheel')
        if wheel not in ROLE_WHEELS:
            raise SourceTextError('Unverified original wheel')
        if model_sha not in original_models or sha(original_models[model_sha])!=model_sha:
            raise SourceTextError('Tire original ModelBin SHA invalid')
        t29_path=record['slots'][TEXT_PARAMS[1]]['source_relative'].casefold()
        t30_path=record['slots'][TEXT_PARAMS[0]]['source_relative'].casefold()
        t29_sha=textures[t29_path]['sha256'];t30_sha=textures[t30_path]['sha256']
        if t29_path not in index_for_29:
            image=textures[t29_path]['rgba_png']
            bb.extend(b'\0'*(-len(bb)%4))
            offset=len(bb);bb.extend(image)
            v=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':len(image)})
            i=len(doc['images']);doc['images'].append({'bufferView':v,'mimeType':'image/png',
                'extras':{'original_swatch_sha256':t29_sha,'original_mati_parameter':TEXT_PARAMS[1]}})
            t=len(doc['textures']);doc['textures'].append({'source':i})
            index_for_29[t29_path]=t
        if len(mesh.get('primitives',[]))!=1:
            raise SourceTextError('Multiple sidewall primitives are not supported without evidence')
        prim=mesh['primitives'][0]
        if 'TEXCOORD_0' not in prim.get('attributes',{}):
            raise SourceTextError('Original sidewall UV0 absent')
        blob,affine=mesh_affines(wm._parse_blobs(original_models[model_sha]),
                                record['material_id'],prim,doc,bb)
        uv=[float(v) for v in affine[0]]
        if any(abs(v)>16 for v in uv):raise SourceTextError('Unbounded source affine')
        mat=doc['materials'][prim['material']]
        extras=mat.setdefault('extras',{})
        if extras.get('source_swatch_sha256')!=t30_sha or extras.get('original_modelbin_sha256')!=model_sha:
            raise SourceTextError('Signed t30 material proof lost')
        tiling=[float(v) for v in record['text_uv_tiling']]
        slide=float(record['text_slide'])
        if (len(tiling)!=2 or any(not 0.001<=v<=100 for v in tiling)
                or not -16<=slide<=16):
            raise SourceTextError('原本MatIの文字繰り返し数/ずらし量が範囲外')
        mat['emissiveTexture']={'index':index_for_29[t29_path],'texCoord':0}
        mat['emissiveFactor']=[0,0,0]
        extras.update({'lo4fh6_original_feow_two_textures':True,
           'feow_dxil_t30_swatch_sha256':t30_sha,'feow_dxil_t29_swatch_sha256':t29_sha,
           # 原本MatI→親MaterialBin→ShaderBin DFPRで解決した文字の繰り返し数とずらし量。
           'lo4fh6_source_text_uv_tiling':tiling,'lo4fh6_source_text_slide':slide,
           'lo4fh6_source_text_mati_role':record['role'],
           'feow_dxil_original_mesh_affine_uv0':uv,
           'feow_dxil_source_meshblob_index':int(blob.index),
           'feow_dxil_original_texcoord':'TEXCOORD_0',
           'feow_dxil_shader_pso_sha256':'a320f94b94ba20631e89c3a0108a6032c39afd8646272dd3feb11e93b6f7d59f',
           'feow_dxil_shader_vso_sha256':'096800d7498a51dc453295af36d1bc963ed62cee3da5ff2c8bae51a66b273dda',
           'feow_dxil_runtime_source':'UNKNOWN_NOT_IN_MODEL_ASSETS',
           'feow_dxil_shader_equivalent':False,
           'feow_dxil_product_default_on':False})
        material_rows.append({'wheel':wheel,'original_meshblob_index':blob.index,
            'modelbin_sha256':model_sha,'material_id':record['material_id'],
            'source_affine_uv0':uv,'source_images':[t30_sha,t29_sha],
            'text_uv_tiling':tiling,'text_slide':slide})
        bywheel.setdefault(wheel,[]).append(mat)
    if set(bywheel)!=set(ROLE_WHEELS) or len({len(v) for v in bywheel.values()})!=1:
        raise SourceTextError('原本の文字MatIが4輪で揃っていません')
    out=_glb(doc,bb)
    post,post_bin=read_glb(out)
    if bytes(post_bin[:len(baseline_bin)])!=bytes(baseline_bin):
        raise SourceTextError('Original accepted geometry BIN modified')
    if post['nodes']!=baseline_doc['nodes'] or post['accessors']!=baseline_doc['accessors']:
        raise SourceTextError('Accepted node pose or accessors modified')
    text_keys={(k,mid) for k in lookup for mid in lookup[k]['texts']}
    for before,after in zip(baseline_doc['meshes'],post['meshes']):
        bx=before.get('extras',{})
        if (bx.get('lo4_part_type')!='Tire'
                or (bx.get('lo4_tire_original_modelbin_sha256'),bx.get('lo4_tire_original_material_id')) not in text_keys):
            if before!=after:raise SourceTextError('Unrelated geometry or materials modified')
    proof={'schema':'lo4fh6.original-feow-dxil-sidewall-two-textures-glb.v1',
      'original_glb_sha256':sha(original),'research_glb_sha256':sha(out),
      'source_original2_zip_sha256':sha(extracted_zip.read_bytes()),
      'source_tire_modelbin_zip_sha256':sha(model_zip.read_bytes()),
      'original_shaderbin_sha256':report['shaderbin_sha256'],
      'shader_source_archive_sha256':sha(shader_source_zip.read_bytes()),
      'original_wheelstyle_mesh_count':sum(m.get('extras',{}).get('lo4_part_type')=='WheelStyle' for m in doc['meshes']),
      'tire_mesh_count':sum(m.get('extras',{}).get('lo4_part_type')=='Tire' for m in doc['meshes']),
      'sidewall_count':len(material_rows),
      'source_texture_sha256':sorted({x for row in material_rows for x in row['source_images']}),
      'source_mesh_affine':material_rows,'original_geometry_bin_prefix_identical':True,
      'runtime_carparameters_proven':False,'default_off':True,'xbox_approved':False,'windows_verified':False}
    return out,proof


def edit_feow_sidewall(doc: dict, binary: bytearray, model_zip: Path, source_report,
                       textures: dict, shader_source_zip: Path) -> dict:
    """側面文字（TextTexture 2 枚）を、組み立て前の文書（旧名を提示した形）と BIN の上で付ける（2026-11-28）。

    build_from_originals（attach_variant で 1 枚目を付けた GLB を作り、読み直して 2 枚目を付けて、もう一度組み立てる）と
    同じ書き換えを、GLB に戻さずに続けて行う。タイヤの段を 1 回の組み立てにまとめる道（source_tire_single_assembly）が
    使う。原本の照合（ModelBin・ShaderBin の SHA、MatI の役割、4 輪の文字 MatI、UV の affine と範囲）は同じ。車体・
    ホイール・文字でないタイヤの部品は、材質の番号も含めて触らない（車体の部品は部品の身代わりが守る）。
    textures は original_text_images_from_game の戻り値（参照 → 画像）。証拠の要点を返す。
    """
    import copy
    report,lookup=source_manifest(model_zip,source_report)
    verify_original_shader(shader_source_zip,report)
    requested=set(report['unique_sidewall_mati_text_swatch_paths'])
    if set(textures)!=requested:
        raise SourceTextError('左右MatI原本文字画像に欠落があります')
    if not isinstance(doc.get('materials'),list) or not isinstance(doc.get('meshes'),list):
        raise SourceTextError('元GLB構造が不正')
    doc.setdefault('images',[]);doc.setdefault('textures',[]);doc.setdefault('bufferViews',[])
    # 1 枚目（attach_variant と同じ。文字の MatI の材質を写し、TextTexture0 を baseColor に付ける）
    parameter=TEXT_PARAMS[0]
    image_map={};updated=0;kept_wheels=0;kept_other_tires=0
    text_meshes=[]
    for mesh in doc['meshes']:
        ex=mesh.get('extras',{})
        part=ex.get('lo4_part_type')
        if part=='WheelStyle':kept_wheels+=1
        if part!='Tire' or ex.get('lo4_role')=='hidden':continue
        source_hash=ex.get('lo4_tire_original_modelbin_sha256')
        role=ex.get('lo4_tire_original_material_name')
        material_id=ex.get('lo4_tire_original_material_id')
        if source_hash not in lookup:raise SourceTextError('GLB元TireのModelBin SHAが出典にありません')
        expected=lookup[source_hash]['texts'].get(material_id)
        if expected is None:
            kept_other_tires+=1
            continue
        if role!=expected['role']:
            raise SourceTextError('GLB元Tireの文字MatIの役割名が出典と異なります')
        image_path=expected['slots'][parameter]['source_relative'].casefold()
        if image_path not in textures:raise SourceTextError('原本MatI由来文字SwatchBinが不在')
        img_data=textures[image_path]
        if image_path not in image_map:
            binary.extend(b'\0'*(-len(binary)%4))
            start=len(binary);binary.extend(img_data['rgba_png'])
            view=len(doc['bufferViews'])
            doc['bufferViews'].append({'buffer':0,'byteOffset':start,'byteLength':len(img_data['rgba_png'])})
            im_idx=len(doc['images'])
            doc['images'].append({'bufferView':view,'mimeType':'image/png',
                'extras':{'original_swatch_sha256':img_data['sha256'],
                          'original_mat_i_parameter':parameter,'research_only':True}})
            tex_idx=len(doc['textures'])
            doc['textures'].append({'source':im_idx})
            image_map[image_path]=tex_idx
        material_count=len(doc['materials'])
        for prim in mesh.get('primitives',[]):
            if not isinstance(prim.get('attributes',{}).get('TEXCOORD_0'),int):
                raise SourceTextError('sidewall元Tire UV0が存在しません')
            old_id=prim.get('material')
            if not isinstance(old_id,int) or not 0<=old_id<material_count:
                raise SourceTextError('sidewall元材質が不正')
            mat=copy.deepcopy(doc['materials'][old_id])
            mat['name']='Research-only MatI Sidewall '+parameter
            pbr=mat.setdefault('pbrMetallicRoughness',{})
            pbr['baseColorTexture']={'index':image_map[image_path],'texCoord':0}
            pbr['baseColorFactor']=[1,1,1,1]
            mat['extras']={'lo4fh6_source_tire_sidewall_text_research':True,
                  'original_mati_parameter':parameter,
                  'original_mati_id':material_id,
                  'original_modelbin_sha256':source_hash,
                  'source_shaderbin_sha256':report['shaderbin_sha256'],
                  'source_swatch_sha256':img_data['sha256'],
                  'source_mati_text_switch':1,'source_texcoord':'UV0_RESEARCH_UNVERIFIED',
                  'shader_equivalent':False,'xbox_approved':False}
            prim['material']=len(doc['materials']);doc['materials'].append(mat)
            updated+=1
        text_meshes.append(mesh)
    if updated < 4 or kept_wheels<1:
        raise SourceTextError(f'4輪sidewall一致数が不正: sidewall={updated}, other_tires={kept_other_tires}, wheels={kept_wheels}')
    # 2 枚目（build_from_originals と同じ。TextTexture を emissive に付け、原本の UV の affine と文字の繰り返しを記録）
    material_rows=[];bywheel={};original_models={}
    with zipfile.ZipFile(model_zip) as z:
        for m in report['source_mati_entries']:
            original_models[m['modelbin_sha256']]=z.read(m['source_member'])
    index_for_29={}
    for mesh in text_meshes:
        x=mesh.get('extras',{})
        model_sha=x.get('lo4_tire_original_modelbin_sha256')
        record=lookup[model_sha]['texts'].get(x.get('lo4_tire_original_material_id'))
        wheel=x.get('lo4_tire_source_wheel')
        if wheel not in ROLE_WHEELS:
            raise SourceTextError('Unverified original wheel')
        if model_sha not in original_models or sha(original_models[model_sha])!=model_sha:
            raise SourceTextError('Tire original ModelBin SHA invalid')
        t29_path=record['slots'][TEXT_PARAMS[1]]['source_relative'].casefold()
        t30_path=record['slots'][TEXT_PARAMS[0]]['source_relative'].casefold()
        t29_sha=textures[t29_path]['sha256'];t30_sha=textures[t30_path]['sha256']
        if t29_path not in index_for_29:
            image=textures[t29_path]['rgba_png']
            binary.extend(b'\0'*(-len(binary)%4))
            offset=len(binary);binary.extend(image)
            v=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':len(image)})
            i=len(doc['images']);doc['images'].append({'bufferView':v,'mimeType':'image/png',
                'extras':{'original_swatch_sha256':t29_sha,'original_mati_parameter':TEXT_PARAMS[1]}})
            t=len(doc['textures']);doc['textures'].append({'source':i})
            index_for_29[t29_path]=t
        if len(mesh.get('primitives',[]))!=1:
            raise SourceTextError('Multiple sidewall primitives are not supported without evidence')
        prim=mesh['primitives'][0]
        if 'TEXCOORD_0' not in prim.get('attributes',{}):
            raise SourceTextError('Original sidewall UV0 absent')
        blob,affine=mesh_affines(wm._parse_blobs(original_models[model_sha]),
                                record['material_id'],prim,doc,binary)
        uv=[float(v) for v in affine[0]]
        if any(abs(v)>16 for v in uv):raise SourceTextError('Unbounded source affine')
        mat=doc['materials'][prim['material']]
        extras=mat.setdefault('extras',{})
        if extras.get('source_swatch_sha256')!=t30_sha or extras.get('original_modelbin_sha256')!=model_sha:
            raise SourceTextError('Signed t30 material proof lost')
        tiling=[float(v) for v in record['text_uv_tiling']]
        slide=float(record['text_slide'])
        if (len(tiling)!=2 or any(not 0.001<=v<=100 for v in tiling)
                or not -16<=slide<=16):
            raise SourceTextError('原本MatIの文字繰り返し数/ずらし量が範囲外')
        mat['emissiveTexture']={'index':index_for_29[t29_path],'texCoord':0}
        mat['emissiveFactor']=[0,0,0]
        extras.update({'lo4fh6_original_feow_two_textures':True,
           'feow_dxil_t30_swatch_sha256':t30_sha,'feow_dxil_t29_swatch_sha256':t29_sha,
           'lo4fh6_source_text_uv_tiling':tiling,'lo4fh6_source_text_slide':slide,
           'lo4fh6_source_text_mati_role':record['role'],
           'feow_dxil_original_mesh_affine_uv0':uv,
           'feow_dxil_source_meshblob_index':int(blob.index),
           'feow_dxil_original_texcoord':'TEXCOORD_0',
           'feow_dxil_shader_pso_sha256':'a320f94b94ba20631e89c3a0108a6032c39afd8646272dd3feb11e93b6f7d59f',
           'feow_dxil_shader_vso_sha256':'096800d7498a51dc453295af36d1bc963ed62cee3da5ff2c8bae51a66b273dda',
           'feow_dxil_runtime_source':'UNKNOWN_NOT_IN_MODEL_ASSETS',
           'feow_dxil_shader_equivalent':False,
           'feow_dxil_product_default_on':False})
        material_rows.append({'wheel':wheel,'original_meshblob_index':blob.index,
            'modelbin_sha256':model_sha,'material_id':record['material_id'],
            'source_affine_uv0':uv,'source_images':[t30_sha,t29_sha],
            'text_uv_tiling':tiling,'text_slide':slide})
        bywheel.setdefault(wheel,[]).append(mat)
    if set(bywheel)!=set(ROLE_WHEELS) or len({len(v) for v in bywheel.values()})!=1:
        raise SourceTextError('原本の文字MatIが4輪で揃っていません')
    doc['buffers'][0]['byteLength']=len(binary)
    return {'schema':'lo4fh6.original-feow-dxil-sidewall-two-textures-glb.v1',
            'sidewall_count':len(material_rows),
            'source_texture_sha256':sorted({x for row in material_rows for x in row['source_images']}),
            'source_mesh_affine':material_rows}


def cached_original2_research_glb(source_glb:Path, source_model_zip:Path,
                                  source_report,source_extracted_zip:Path,
                                  output_root:Path,shader_source_zip:Path)->Path:
    paths=[source_glb,source_model_zip,source_extracted_zip,shader_source_zip]
    if not isinstance(source_report,dict):paths.append(source_report)
    if not all(p.is_file() and not p.is_symlink() for p in paths):
        raise SourceTextError('Original source paths are missing or links')
    signature=sha(source_glb.read_bytes())[:16]+'-'+sha(source_extracted_zip.read_bytes())[:16]+'-'+sha(shader_source_zip.read_bytes())[:12]
    # r2: 原本MatIの文字繰り返し数・ずらし量をextrasへ記録（それ以前のcacheは再利用しない）。
    result=output_root/'FEOW-DXIL-Research-r2'/signature
    target=result/'feow-original2-dxil-sidewall-RESEARCH.glb'
    proof_file=result/'feow-original2-dxil-sidewall-RESEARCH.json'
    # 差分で保存する（車体の形の GLB と同じ中身を持たない。組み立てた GLB は元と 1 バイトも違わない。2026-11-20）。
    # 土台は、入力の GLB（組み立てた標準タイヤ）の名前から引く。分からなければ従来どおり丸ごと保存する。
    from .glb_delta import (MATERIALIZED_DIR, GlbDeltaBaseMismatch, GlbDeltaError, delta_base_for, materialize,
                            place_materialized, write_delta_file)
    delta_file=result/'feow-original2-dxil-sidewall-RESEARCH.glbdelta'
    store=output_root/MATERIALIZED_DIR
    # 土台（車体の形の GLB）は圧縮して置いてあることがあるので、展開した中身を読む（2026-12-24）
    from .bytes_memo import read_file
    base=delta_base_for(source_glb.name)
    if result.exists() and any(result.iterdir()):  # 空のフォルダー（途中で止まった跡）は作り直す
        if not (proof_file.is_file() and (target.is_file() or delta_file.is_file())):
            raise SourceTextError('Incomplete research cache; no overwrite')
        proof=json.loads(proof_file.read_text(encoding='utf-8'))
        if proof.get('original_glb_sha256')!=sha(source_glb.read_bytes()):
            raise SourceTextError('Research cache signature mismatch; no overwrite')
        if target.is_file():
            if proof.get('research_glb_sha256')!=sha(target.read_bytes()):
                raise SourceTextError('Research cache signature mismatch; no overwrite')
            return target
        if base is not None:
            try:
                return materialize(delta_file,base,store,str(proof.get('research_glb_sha256') or ''))
            except GlbDeltaBaseMismatch:
                pass
            except (GlbDeltaError,OSError,ValueError) as exc:
                raise SourceTextError('Research cache delta mismatch; no overwrite') from exc
        # 土台が無い・作り直された：同じ入力から作り直す（出来上がりは記録の SHA と同じでなければ止める）
        payload,_=build_from_originals(source_glb,source_model_zip,source_report,source_extracted_zip,shader_source_zip)
        if sha(payload)!=proof.get('research_glb_sha256'):
            raise SourceTextError('Research cache signature mismatch; no overwrite')
        if base is not None:
            write_delta_file(delta_file,payload,read_file(base))
            return place_materialized(store,payload,sha(payload),base)
        target.write_bytes(payload)
        return target
    payload,evidence=build_from_originals(source_glb,source_model_zip,source_report,source_extracted_zip,shader_source_zip)
    result.mkdir(parents=True,exist_ok=True)
    if base is not None:
        manifest=write_delta_file(delta_file,payload,read_file(base))
        evidence=dict(evidence,stored_as_glb_delta=True,glb_delta_base_sha256=manifest['base_sha256'])
        proof_file.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        return place_materialized(store,payload,sha(payload),base)
    target.write_bytes(payload)
    proof_file.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return target
