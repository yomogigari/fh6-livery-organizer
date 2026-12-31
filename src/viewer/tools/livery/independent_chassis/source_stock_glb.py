"""
全Stock原本幾何を用いる研究用GLB。ゲーム内部Pose／Shaderと同等なViewerではない。
原本で確認したShadow専用Meshを除き、幾何を無告知で省略しない。
剛体Bone・Carbin原作者行列を各Primitiveへ適用する。
Skin／Morph／非Root Attachment／原本Material／Shader／Glass／Mask画素は未適用・未検証と明示し、標準製品へ自動採用しない。
FH6原本バイトはPRIVATEとして保持する。
"""
from __future__ import annotations
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from pathlib import PurePosixPath
import stat
import struct
import sys
import zipfile
from array import array
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from .carbin_reader import parse_carbin
from .modelbin_geometry_decoder import parse_bundle,mesh_decode,mesh_lod,extract_raw_geometry,DecodeError
from .source_skeleton_pose import read_bones,world_bone_matrices,transform_source_geometry,original_modelbin_attachment_matrix,presentation_brake_matrices,presentation_control_arm_matrices
from .source_surface_stage import read_source_masks,source_uv_affine,original_shadow_only,native_uv3_side_allowance
from .source_material_stage import original_materials,resolve_mesh_material
from .source_deformation_stage import decode_original_skin,decode_original_morph,skin_attach_bone,mesh_bone_name
from .source_deformation_glb import append_source_deformation_accessors
from .original_shader_role_audit import OriginalShaderReferenceIndex,research_role_from_verified_family,research_shader_livery_permission
from .source_stock_scene import _source_entry,_highest_detail_lod,_scene_detail_lod
from .source_static_preview_selection import (select_static_stock_instances,select_part_option_overlay,select_static_model_meshes,
    original_part_type_from_carbin,original_static_instance_identity,
    source_static_hidden_surface_reason,clean_original_static_triangle_indices,
    original_material_binding_hash)
from .source_wheel_identity_bridge import source_wheel_or_brake_identity
from .source_static_role import static_mesh_role, static_livery_sides
from .source_runtime_deformation import apply_verified_source_deformation
from .source_pose_input_contract import validate_original_deformation_input
try:
    # 自前の Rust の部品でメッシュを作る道（2026-11-21）。Viewer の中（tools.livery）でだけ読み込める。研究の写し
    # （src/research/independent_chassis）や、independent_chassis だけを読み込んだときは、今までの Python の処理で作る。
    from ..native_mesh_geometry import NativeMeshPlanner, available as native_mesh_available
except ImportError:
    NativeMeshPlanner = None
try:
    # ModelBin の塊の一覧・Mesh の見出し・骨の姿勢を自前の部品で 1 回で読む（2026-11-23。Viewer の中だけ）
    from ..native_modelbin_scan import scan_modelbin as _scan_modelbin
except ImportError:
    _scan_modelbin = None

    def native_mesh_available():
        return False
try:
    # 出来上がりの SHA（同じ bytes のオブジェクトなら、変換の確かめが求め直さない）と、展開した ModelBin の中身の
    # 覚え（準備の間、部品の色の解析が使い回す）。Viewer の中（tools.livery）でだけ読み込める（2026-11-23）。
    # 研究の写しや independent_chassis だけを読み込んだときは、毎回求める・毎回展開する。
    from ..bytes_memo import sha256_hex as _memo_sha256_hex
    from ..material_runtime import shared_member_bytes as _shared_member_bytes
except ImportError:
    def _memo_sha256_hex(data):
        return sha256(data).hexdigest()

    def _shared_member_bytes(archive_path, member, read):
        return read()
try:
    # 自前の Rust の部品で GLB の文書（JSON）を組み立てる書き手（2026-11-23）。Viewer の中（tools.livery）でだけ読み込める。
    from ..native_convert_glb import make_writer as _make_native_writer
except ImportError:
    _make_native_writer = None
try:
    # 置き場所 1 つ分の Mesh の役割・隠す面・材質と覆い・記録（extras）を、自前の Rust の部品でまとめて求める
    # （2026-11-23）。Viewer の中（tools.livery）でだけ読み込める。無ければ、下の Mesh ごとの Python の処理で求める。
    from ..native_convert_select import NativeSelectPlanner as _NativeSelectPlanner
except ImportError:
    _NativeSelectPlanner = None
try:
    # 置き場所ごとの Mesh の繰り返し（見出しの解読・形・役割と記録・BIN と accessor の記録・数え上げ）と GLB の組み立てを、
    # 自前の Rust の部品の「変換の場」でまとめて行う（2026-11-28）。Viewer の中（tools.livery）でだけ読み込める。
    # 無い・扱えない車は、今までの処理（上の部品、無ければ Python）で作る。
    from ..native_convert_stock import open_session as _open_native_stock, available as _native_stock_available
except ImportError:
    _open_native_stock = None

MAX_RESEARCH_GLB_BYTES=256*1024*1024


# ---- 部品の陰の画像（Carbin の AOMapInfo。2026-11-29） ----
# 根拠（2026-11-29 の調べ。全車の Carbin と ZIP を数える開発用の道具で確かめた）：
# - 置き場所（CarRenderModel）ごとに AOMapInfo の一覧がある。全車 690 台・67,616 項目で、PartType は 1 件を除き
#   -1（ほかの部品の選択に依らない）、壊れた部品の GUID は全部 0。2 件ある置き場所（87 件）は既定（IsDefault、
#   LodTest=0・LodValue=31）と遠景用（LodTest=2）で、一番詳細な LOD だけを描く Viewer は既定の 1 枚を使う
#   （carbin_reader.ModelRef.ao_map）。
# - 画像は車の ZIP の Textures/AO（R8 か BC4 が主）。メッシュの UV の 3 番目（TEXCOORD_2）が [0, 1] に収まり、
#   三角形がほぼ重ならず（面積の和÷覆う面積 0.8〜1.0）、画像の島の形と一致する（ほかの UV は繰り返し・重なりあり）。
#   上下はほかの部品の画像と同じ（反転なし）。シェーダーの頂点の入力にも TEXCOORD2 がある。
# - 材質（ShaderBin）には部品の陰の画像の枠が無い（ゲームの側が置き場所ごとに渡す）。
# 記録の形（場面の extras の lo4fh6_part_ao）：
#   {'version': 1, 'uv_channel': 2, 'maps': [BC のまま渡す画像の記録（swatch_passthrough.descriptor、作り方 mask-r）
#    ＋陰のチャンネル channel（'r'・'b'・'a'）],
#    'models': {ModelBin のファイル名（小文字、拡張子なし）: maps の番号}, 'skipped': {理由: 数}}
# 同じ ModelBin のファイル名で陰の画像が違う置き場所（全車で 7 件）は、取り違えないよう陰を付けない。
# 車の ZIP に無い画像のうち、車用の共有の画像の ZIP（cars/_library/Textures.zip。車の材質と同じ階層。media/_library の
# 同じ名前の ZIP は使わない）の陰のフォルダーの物も渡す。2026-12-06 はブレーキ（ao_rotors・ao_calipers・libraryao/brakes）
# だけ、2026-12-07 から下回り・ナンバー・ロールケージ・ホイール等の陰のフォルダーすべて（PART_AO_LIBRARY_FOLDER_NAMES）。
# 全 705 車の Carbin の数え（2026-12-07）：ao_rotors 2,108 件・533 台、ao_calipers 1,952 件・516 台、
# libraryao/undercarriage 1,760 件・448 台（下回りの controlarms_a_ao）、ao_wheels 1,057 件・262 台、libraryao/brakes
# 796 件・110 台、genericassetao 692 件・298 台（ナンバー plate_a_ao・ロールケージ rollcage_a_ao・バンパーの枠等）、
# libraryao/wheels 352 件・88 台、libraryao 173 件・66 台（ナンバー plate_ao・default_ao）、ほかに車種ごとの
# libraryao/<車種>・z_<車種>/ao・ao（ライトバー等）。陰でない画像を指す参照（lightglows のライトの覆い 2 件、
# _fmnext/globaltexture の一様な灰色等 3 件）は渡さない（skipped の not_ao_folder）。
PART_AO_KEY='lo4fh6_part_ao'
# BC7（形式 9）の陰の画像は 4 チャンネルで、陰は B に入っている（2026-11-29 の調べ。全車の Textures/AO/Swatches の
# 陰の画像は BC7 が 9,199 枚・550 台、BC4 が 7,841 枚・459 台、符号つきの BC4 が 15 枚）。BC7 の R・G は 0.5 を
# 中心にした向きの値（中央値 127、外板の中は平ら）、B は外板の中が白・隙間が黒で BC4 の陰と同じ形、A は B より
# なだらかな別の遮り。R を陰に使うと外板が一様に半分の暗さになる（HYU_VelosterN_19 のドア・JAG_XJSFE_90 の側面で
# R の中央値 127、B の中央値 213〜234）。
PART_AO_BC7_CHANNEL='b'
# ホイールの BC7 の陰は A を使う（2026-12-31）。原本のシェーダー（car_standard の CarLightScenario の DXIL）は、4 チャンネルの
# 陰の画像の A をいつも全体の陰として使い、B は別の設定が有効な枝だけで使う（無効なら 1）。ホイールの B は、スポークの裏の面の
# すぐ奥にある羽根の板が真っ黒に焼かれていて（3359）、ゲームのサムネイルの白い板と合わない。ホイール以外の部品は、2026-11-29 に
# B で見え方を確かめているので B のまま。
PART_AO_WHEEL_BC7_CHANNEL='a'
PART_AO_UV_CHANNEL=2
# 1 枚の大きさの上限（ページが 1 枚の大きな画像にまとめる。陰はなだらかなので縮めても見え方は変わりにくい）
PART_AO_MAX_SIZE=512


def _part_ao_basename(game_path:str)->str:
    """ModelBin のファイル名（小文字、.modelbin を除く。GLB の記録の lo4fh6_original_modelbin_basename と同じ形）。"""
    name=game_path.replace('\\','/').rsplit('/',1)[-1].casefold()
    return name[:-len('.modelbin')] if name.endswith('.modelbin') else name


def _part_ao_member(game_path:str,media:str)->str|None:
    source=game_path.replace('\\','/').casefold()
    prefix='game:/media/cars/'+media.casefold()+'/'
    if not source.startswith(prefix):return None
    part=source[len(prefix):]
    if '/../' in '/'+part or not part.endswith('.swatchbin'):return None
    return part


# 車用の共有の画像の ZIP（車の ZIP と同じフォルダーの _library/Textures.zip）のうち、部品の陰に使ってよいフォルダー：
# 道のどこかのフォルダーの名前が次のどれかか、ao_ で始まる物（ao_rotors・ao_calipers・ao_wheels）
PART_AO_LIBRARY_PREFIX='game:/media/cars/_library/textures/'
PART_AO_LIBRARY_FOLDER_NAMES=frozenset({'ao','libraryao','genericassetao'})


def _part_ao_library_folder_ok(part:str)->bool:
    """cars/_library/textures の下の道（小文字）が、陰の画像のフォルダーの中か。"""
    folders=part.split('/')[:-1]
    return any(name in PART_AO_LIBRARY_FOLDER_NAMES or name.startswith('ao_') for name in folders)


def _part_ao_library_reference(game_path:str)->tuple[str|None,str]:
    """共有の陰の画像の、cars/_library/Textures.zip の中の名前（小文字）と、渡さないときの理由。"""
    source=game_path.replace('\\','/').casefold()
    if not source.startswith(PART_AO_LIBRARY_PREFIX):return None,'not_in_vehicle_archive'
    part=source[len(PART_AO_LIBRARY_PREFIX):]
    if '/../' in '/'+part or not part.endswith('.swatchbin'):return None,'not_in_vehicle_archive'
    if not _part_ao_library_folder_ok(part):return None,'not_ao_folder'
    return part,''


def _part_ao_library_member(game_path:str)->str|None:
    """共有の陰の画像の、cars/_library/Textures.zip の中の名前（小文字）。陰のフォルダーの外の参照なら None。"""
    return _part_ao_library_reference(game_path)[0]


# 陰の画像の開けた面を白にそろえる倍率：陰の島の画素（値が 8 より大きい画素）の中央の値を 1 とみなす（上限 3・下限 1。
# 値の幅が狭い画像は、上限を広げる。下の PART_AO_SCALE_WIDE_LIMIT）。
# 陰の画像は本来、開けた面では白に近い。HON_CivicTypeR_15 などは外板の平らな所まで灰色（ドアの中央値 96〜110/255）で
# 焼かれていて、そのまま掛けると外板がペイントの色ごと一様に暗くなった。2026-11-29 に 2 つの案を撮って比べた：
# 上位 5% の値を 1 とする案は外板の下半分の暗さが残り（2163 で明るさが 3 以上下がった画素 13〜15%）、中央の値で割る案は
# 外板が戻り（同 4〜5%）、ホイールハウス・隙間・下回りの陰は残った。Xbox の見本（4354・3960）の外板の ΔE はどちらも
# 陰なしと差 0.1 以内。中央の値の案にした。上限は、ほとんど真っ黒な画像を持ち上げすぎないため。
PART_AO_SCALE_RANGE=(1.0,3.0)
PART_AO_REFERENCE_PERCENTILE=50  # 中央の値
# 値の幅が狭い画像（陰の島の 99% の値が 255/3 より低い）は、上限 3 では一番明るい所も灰色のままで、部品全体が黒く
# つぶれる。共有の画像の下回り（libraryao/undercarriage の controlarms_a_ao は最大 57・中央値 26、undercarriage_a_ao は
# 最大 25）や、車の ZIP の下回り・排気管の画像の約 3%（2026-12-07 に 2,052 枚を数えた）がそう。その画像だけ、
# 99% の値が白になる所まで上限を広げる（最大 8 倍。陰の形・濃淡の比は変えない）。99% の値が 255/3 以上の画像は今までどおり。
PART_AO_BRIGHT_PERCENTILE=99
PART_AO_SCALE_WIDE_LIMIT=8.0
PART_AO_SCALE_WORKERS=4  # 倍率を並べて求める糸の数


def _part_ao_scale(data:bytes,channel:str)->float:
    """陰の画像の開けた面（陰の島の中央の値）を 1 にそろえる倍率（1〜3。値の幅が狭い画像は 8 まで。読めなければ 1）。"""
    try:
        from ..fh6_swatch import decode_swatch_image
        image,_meta=decode_swatch_image(data,mode='RGBA')
        if image is None:return 1.0
        if max(image.size)>256:image=image.resize((256,256))
        values=np.asarray(image)[:,:,{'b':2,'a':3}.get(channel,0)].astype(np.float32)
        values=values[values>8]
        if values.size<64:return 1.0
        top,bright=(float(value) for value in np.percentile(values,[PART_AO_REFERENCE_PERCENTILE,PART_AO_BRIGHT_PERCENTILE]))
    except Exception:  # noqa: BLE001  倍率が求められない画像はそのまま使う
        return 1.0
    return part_ao_scale_from_values(top,bright)


def part_ao_scale_from_values(median:float,bright:float)->float:
    """陰の島の中央の値と 99% の値（0〜255）から倍率を決める（PART_AO_SCALE_RANGE・PART_AO_SCALE_WIDE_LIMIT の説明）。"""
    low,high=PART_AO_SCALE_RANGE
    high=max(high,min(PART_AO_SCALE_WIDE_LIMIT,255.0/max(bright,1.0)))
    return round(min(high,max(low,255.0/max(median,1.0))),3)


def _casefold_infos(archive)->dict:
    return {info.filename.replace('\\','/').casefold():info for info in archive.infolist()}


class _PartAoLibrary:
    """共有の陰の画像を読む cars/_library/Textures.zip（要るときだけ開く。無い・読めないなら何も渡さない）。"""

    def __init__(self,archive_path):
        self.path=Path(archive_path).parent/'_library'/'Textures.zip'
        self._zip=None;self._names=None

    def find(self,member:str):
        if self._names is None:
            self._names={}
            try:
                try:
                    # 目次（約 7 万項目）は同じファイルのあいだ使い回す（材質の読み取りと同じ覚え）
                    from ..material_runtime import _archive_derived,_zip_file
                except ImportError:  # 研究の写しだけを読み込んだとき
                    self._zip=zipfile.ZipFile(self.path)
                    self._names=_casefold_infos(self._zip)
                else:
                    self._zip=_zip_file(self.path)
                    self._names=_archive_derived(self._zip,'part_ao_casefold_infos',_casefold_infos)
            except (OSError,zipfile.BadZipFile):
                self._zip=None;self._names={}
        info=self._names.get(member)
        return (self._zip,info) if info is not None and self._zip is not None else None

    def close(self):
        if self._zip is not None:self._zip.close()


def _part_ao_add(passthrough,by_member:dict,maps:list,scale_jobs:list,member:str,source_zip,source_path,info,ref:str,
                 bc7_channel:str=PART_AO_BC7_CHANNEL)->int:
    """陰の画像 1 枚を maps に足し（同じ画像・同じチャンネルは 1 回）、番号を返す。渡せない画像は -1。"""
    index=by_member.get((member,bc7_channel))
    if index is not None:return index
    data=source_zip.read(info)
    entry=passthrough.source_entry(data,ref,passthrough.zip_location(source_path,info),sha256(data).hexdigest())
    if entry is None:
        index=-1
    else:
        desc=passthrough.descriptor('mask-r',[entry],PART_AO_MAX_SIZE)
        # 陰の値のチャンネル：BC7（形式 9）は B（ホイールは A）、BC4・R8 などの 1 チャンネルの物は R（PART_AO_BC7_CHANNEL の説明）
        desc['channel']=bc7_channel if entry['encoding']==9 else 'r'
        # 開けた面を白にそろえる倍率（_part_ao_scale）は、あとで糸に並べて求める
        scale_jobs.append((desc,data))
        index=len(maps);maps.append(desc)
    by_member[(member,bc7_channel)]=index
    return index


def part_ao_record(archive_path,archive,names:dict,media:str,instances)->dict|None:
    """描く置き場所（ModelRef の並び）の陰の画像の記録。渡せる物が 1 つも無い・部品が無いときは None。

    names は ZIP の項目の名前（小文字）→ ZipInfo。"""
    try:
        from .. import swatch_passthrough as passthrough
    except ImportError:  # 研究の写しだけを読み込んだとき
        return None
    wanted:dict[str,str|None]={};wheels:set[str]=set()
    for instance in instances:
        ref=getattr(instance,'ao_map','') or ''
        base=_part_ao_basename(instance.path)
        if '/wheels/' in instance.path.replace('\\','/').casefold():wheels.add(base)
        if base not in wanted:wanted[base]=ref
        elif (wanted[base] or '').casefold()!=ref.casefold():wanted[base]=None  # 同じファイル名で違う画像：付けない
    maps:list[dict]=[];by_member:dict[tuple[str,str],int]={};models:dict[str,int]={};skipped:Counter=Counter()
    scale_jobs:list[tuple[dict,bytes]]=[]
    library=_PartAoLibrary(archive_path);from_library=0
    try:
        for base,ref in sorted(wanted.items()):
            if ref is None:skipped['ambiguous_modelbin_name']+=1;continue
            if not ref:skipped['no_ao_map']+=1;continue
            member=_part_ao_member(ref,media)
            info=names.get(member) if member else None
            source_zip,source_path=archive,archive_path
            if info is None:
                shared,reason=_part_ao_library_reference(ref)
                found=library.find(shared) if shared else None
                if found is None:
                    skipped['library_not_found' if shared else reason]+=1;continue
                source_zip,info=found;source_path=library.path;member='library:'+shared
            index=_part_ao_add(passthrough,by_member,maps,scale_jobs,member,source_zip,source_path,info,ref,
                               PART_AO_WHEEL_BC7_CHANNEL if base in wheels else PART_AO_BC7_CHANNEL)
            if index<0:skipped['unsupported_texture']+=1;continue
            models[base]=index
            if member.startswith('library:'):from_library+=1
    finally:
        library.close()
    if not maps:return None
    # 倍率（ページは min(1, 値×倍率) で陰にする）。復号（Rust）と縮小（Pillow）は GIL を放すので、糸に並べる
    # （1 台 20〜50 枚で約 0.15 秒かかっていた。2026-11-29）。値は 1 枚ずつ求めるのと同じ。
    if len(scale_jobs)>1:
        with ThreadPoolExecutor(max_workers=min(PART_AO_SCALE_WORKERS,len(scale_jobs)),
                                thread_name_prefix='lo4fh6-part-ao') as pool:
            scales=list(pool.map(lambda job:_part_ao_scale(job[1],job[0]['channel']),scale_jobs))
    else:
        scales=[_part_ao_scale(data,desc['channel']) for desc,data in scale_jobs]
    for (desc,_data),scale in zip(scale_jobs,scales):desc['scale']=scale
    record={'version':1,'uv_channel':PART_AO_UV_CHANNEL,'maps':maps,'models':models,'skipped':dict(skipped)}
    # 共有の画像（cars/_library/Textures.zip）を付けた ModelBin の数（2026-12-06。12-07 から陰のフォルダーすべて）
    if from_library:record['library_models']=from_library
    return record


class StockGlbResearchError(ValueError):pass

class _NativeStockUnsupported(Exception):
    """変換の場（自前の部品）が扱えない入力。車 1 台を今までの処理でやり直す（外には出さない）。"""

def _near_identity4(matrix) -> bool:
    """np.allclose(matrix, np.eye(4), atol=1e-7, rtol=0.) と同じ判定（4×4 の小さな行列で numpy を呼ばない。
    2026-11-23。差の絶対値が 1e-7 以下か。NaN・無限大は近くない）。"""
    values=np.asarray(matrix)
    if values.shape!=(4,4) or values.dtype.kind not in 'fiu':
        return bool(np.allclose(values,np.eye(4),atol=1e-7,rtol=0.))
    rows=values.tolist()
    for i in range(4):
        row=rows[i]
        for j in range(4):
            if not abs(row[j]-(1.0 if i==j else 0.0))<=1e-7:
                return False
    return True


def _loose_has_slod_partner(names, entry: str) -> bool:
    """ばらの部品のファイルに、一番詳しい段階を持つ __SLOD の相方（同じ名前＋__SLOD）が原本の ZIP にあるか。"""
    key = str(entry).casefold()
    if not key.endswith('.modelbin') or key.endswith('__slod.modelbin'):
        return False
    return key[:-len('.modelbin')] + '__slod.modelbin' in names


class _Writer:
    def __init__(self):
        # BIN は区切りの一覧で持ち、詰める（pack）ときに 1 回で並べる（2026-11-23。以前は bytearray に書き足していて、
        # 伸ばすたびに全部を写し直していた。出来上がりのバイト列は同じ）
        self._chunks=[]
        self._length=0
        self.views=[]
        self.accessors=[]
        self.nodes=[]
        self.meshes=[]

    @property
    def binary(self):
        """これまでに詰めた BIN（写し）。"""
        return bytearray(b''.join(self._chunks))

    def _pad4(self):
        pad=-self._length%4
        if pad:
            self._chunks.append(bytes(pad));self._length+=pad

    def accessor(self,values,kind,component,target,bounds=False):
        source=np.ascontiguousarray(values)
        if source.size==0 or source.nbytes>MAX_RESEARCH_GLB_BYTES:
            raise StockGlbResearchError('source mesh has unsupported vertex/index buffer size')
        self._pad4()
        offset=self._length
        if offset+source.nbytes>MAX_RESEARCH_GLB_BYTES:
            raise StockGlbResearchError('research full-stock GLB would exceed safety limit')
        data=source.tobytes();self._chunks.append(data);self._length+=len(data)
        view={'buffer':0,'byteOffset':offset,'byteLength':source.nbytes}
        if target is not None: view['target']=target
        self.views.append(view)
        accessor={'bufferView':len(self.views)-1,'componentType':component,'count':len(source),'type':kind}
        if bounds:
            if source.ndim==1:
                accessor['min']=[int(source.min())];accessor['max']=[int(source.max())]
            else:
                accessor['min']=[float(x) for x in source.min(axis=0)]
                accessor['max']=[float(x) for x in source.max(axis=0)]
        self.accessors.append(accessor)
        return len(self.accessors)-1

    def append(self,positions,normals,indices,uvs,extras):
        xyz=np.asarray(positions,dtype='<f4');norm=np.asarray(normals,dtype='<f4')
        idx=np.asarray(indices,dtype='<u2' if len(xyz)<65536 else '<u4').reshape(-1)
        if xyz.ndim!=2 or xyz.shape[1]!=3 or norm.shape!=xyz.shape or len(xyz)==0 or len(idx)%3 or not len(idx) or int(idx.max())>=len(xyz):
            raise StockGlbResearchError('invalid source-authored mesh shape/indices')
        if not np.isfinite(xyz).all() or not np.isfinite(norm).all():
            raise StockGlbResearchError('nonfinite source geometry')
        attributes={'POSITION':self.accessor(xyz,'VEC3',5126,34962,True),
                    'NORMAL':self.accessor(norm,'VEC3',5126,34962)}
        for channel,raw in sorted(uvs.items()):
            uv=np.asarray(raw,dtype='<f4')
            if channel<0 or channel>4 or uv.shape!=(len(xyz),2) or not np.isfinite(uv).all():
                raise StockGlbResearchError('native UV source dropped or incompatible')
            attributes[f'TEXCOORD_{channel}']=self.accessor(uv,'VEC2',5126,34962)
        index=self.accessor(idx,'SCALAR',5123 if idx.dtype.itemsize==2 else 5125,34963,True)
        self._add_mesh(attributes,index,extras)

    def _store(self,data,count,kind,component,target,bounds=None):
        """accessor と同じ並び・同じ確かめで、出来上がったバイト列（小さい端からの値）を詰める（2026-11-21）。"""
        size=len(data)
        if count==0 or size==0 or size>MAX_RESEARCH_GLB_BYTES:
            raise StockGlbResearchError('source mesh has unsupported vertex/index buffer size')
        self._pad4()
        offset=self._length
        if offset+size>MAX_RESEARCH_GLB_BYTES:
            raise StockGlbResearchError('research full-stock GLB would exceed safety limit')
        self._chunks.append(data);self._length+=size
        view={'buffer':0,'byteOffset':offset,'byteLength':size}
        if target is not None: view['target']=target
        self.views.append(view)
        accessor={'bufferView':len(self.views)-1,'componentType':component,'count':count,'type':kind}
        if bounds is not None:
            accessor['min'],accessor['max']=bounds
        self.accessors.append(accessor)
        return len(self.accessors)-1

    def append_native(self,geometry,extras):
        """自前の Rust の部品の結果（native_mesh_geometry.NativeMeshGeometry）を、append と同じ形で詰める（2026-11-21）。

        部品は append と同じ型（位置・法線・UV は 32 ビットの小数、番号は頂点が 65536 未満なら 16 ビット）と、
        位置・番号の最小・最大を返す。
        """
        n=geometry.vertex_count
        if (n==0 or not geometry.index_count or geometry.index_count%3 or geometry.index_max>=n
                or geometry.index_width!=(2 if n<65536 else 4)):
            raise StockGlbResearchError('invalid source-authored mesh shape/indices')
        attributes={'POSITION':self._store(geometry.positions,n,'VEC3',5126,34962,
                        ([float(x) for x in geometry.position_min],[float(x) for x in geometry.position_max])),
                    'NORMAL':self._store(geometry.normals,n,'VEC3',5126,34962)}
        for channel,raw in sorted(geometry.uvs.items()):
            attributes[f'TEXCOORD_{channel}']=self._store(raw,n,'VEC2',5126,34962)
        index=self._store(geometry.indices,geometry.index_count,'SCALAR',
                          5123 if geometry.index_width==2 else 5125,34963,
                          ([int(geometry.index_min)],[int(geometry.index_max)]))
        self._add_mesh(attributes,index,extras)

    def _add_mesh(self,attributes,index,extras):
        ordinal=len(self.nodes)
        if extras.get('lo4fh6_source_static_instance_verified') is True:
            # 元参照製品 Program.AppendMeshes: ModelBin basename + 生Mesh名。
            # NodeとMeshの両名称を保ち、製品側が車輪名/パネル名を認識可能にする。
            # 参照製品はModelBin原本ZIPエントリの大文字小文字を保持して命名する。
            # 検索用casefoldパスを表示名に転用すると車輪・外板の名前が退化する。
            source_name=extras.get('lo4fh6_original_modelbin_basename')
            mesh_label=extras['lo4fh6_source_mesh_name']
            if not isinstance(source_name,str) or not source_name or not mesh_label:
                raise StockGlbResearchError('original static mesh name is unavailable')
            mesh_name=f'{source_name} :: {mesh_label}'
        else:
            mesh_name=extras['lo4fh6_source_mesh_name'] if extras.get('lo4fh6_part_type')=='WheelStyle' else extras['lo4fh6_instance_identity']
        node_name=mesh_name if extras.get('lo4fh6_source_static_instance_verified') is True else extras['lo4fh6_instance_identity']
        self.nodes.append({'mesh':ordinal,'name':node_name,'extras':extras})
        self.meshes.append({'name':mesh_name,'primitives':[{'attributes':attributes,'indices':index,'mode':4}],'extras':extras})

    def attach_original_deformation(self, skin, morph, vertex_count):
        """元Skin/Morph参照を非描画accessorとして保全する。GLB画素・製品経路は変えない。"""
        if not self.meshes or len(self.meshes)!=len(self.nodes):
            raise StockGlbResearchError('deformation binding has no matching source mesh')
        refs=append_source_deformation_accessors(self,skin=skin,morph=morph,vertex_count=vertex_count)
        if refs:
            self.meshes[-1]['extras']['lo4fh6_original_deformation_accessors']=refs
            self.nodes[-1]['extras']['lo4fh6_original_deformation_accessors']=refs

    def pack(self,scene_options,*,original_source_options=None,static_undeformed=False,part_option_overlay=None,
             part_ao=None):
        if not self.meshes:
            raise StockGlbResearchError('no original Stock meshes to assemble')
        self._pad4()
        extras={'lo4fh6_format':'lo4fh6_source_chassis_scene_v1',
                'lo4fh6_part_options':scene_options,
                **({'lo4fh6_original_carbin_part_options':original_source_options}
                   if original_source_options is not None else {}),
                # 部品の選択肢の重ね合わせ（その選択肢で加わる部品だけ）。Viewerは置き換える純正の部品を隠す。
                **({'lo4fh6_part_option_overlay':part_option_overlay}
                   if part_option_overlay is not None else {}),
                'lo4fh6_research_only':'SOURCE_GEOMETRY_COVERAGE__NOT_GAME_RUNTIME_POSE_OR_SHADER',
                'lo4fh6_deformations':('Original Skin/Morph declarations kept; the static preview needs no runtime pose, source payload NOT DECODED' if static_undeformed else 'Skin/Morph source-linked, coefficients/pose UNAPPLIED'),
                'lo4fh6_original_masks':'Resource presence only, NOT native mask pixels',
                'lo4fh6_release_approval':False,
                # 部品の陰の画像（Carbin の AOMapInfo。part_ao_maps）
                **({PART_AO_KEY:part_ao} if part_ao is not None else {})}
        doc={'asset':{'version':'2.0','generator':'LO4FH6 firstparty source-geometry coverage research'},
             'buffers':[{'byteLength':self._length}],'bufferViews':self.views,'accessors':self.accessors,
             'scene':0,'scenes':[{'nodes':list(range(len(self.nodes))),'extras':extras}],
             'nodes':self.nodes,'meshes':self.meshes}
        js=json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
        js+=b' '*(-len(js)%4)
        if len(js)+self._length+28>MAX_RESEARCH_GLB_BYTES:
            raise StockGlbResearchError('GLB including metadata exceeds research limit')
        return b''.join([struct.pack('<4sII',b'glTF',2,28+len(js)+self._length),struct.pack('<I4s',len(js),b'JSON'),js,
                         struct.pack('<I4s',self._length,b'BIN\0'),*self._chunks])


def _new_writer():
    """書き手。自前の部品があれば、同じ窓口で文書の JSON を部品が組み立てる書き手。無ければ今までの _Writer。"""
    if _make_native_writer is not None:
        return _make_native_writer(_Writer, StockGlbResearchError, MAX_RESEARCH_GLB_BYTES)
    return _Writer()


# 原本で地面（車の座標の Y=0 付近）より 2 m 以上下に置かれた部品は、ゲームでは見えない（カメラは地面より上）。
# 静止プレビューで描くとカメラの範囲が広がり、車が画面の外に出る（NIS_Patrol_72 の trunkCustom_a の低詳細版
# （Carbin の lod_flags は LODS のみ）は頂点が 10 m 下。2026-11-18 の全車体の撮影で車が写らなかった）。
STATIC_PARKED_BELOW_GROUND_Y = -2.0



class _ModelBinPrefetch:
    """原本の ZIP の ModelBin を、別の糸（zlib の展開は GIL を外す）で先に展開しておく（2026-11-28）。

    take(info) は、先に展開した中身を 1 回だけ返す（頼んでいない・失敗したときは None で、呼び出し側が今までどおり読む。
    中身は同じ ZIP の同じ項目を z.read で読んだ物で、CRC も確かめる）。with を抜けるとき、残りの展開を待たずに止める
    （ZIP を閉じる前に糸を終える）。
    """

    WORKERS = 4

    def __init__(self):
        self._pool = None
        self._futures = {}

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)
            self._pool = None
        self._futures = {}

    def start(self, z, infos):
        if self._pool is not None or len(infos) < 2:
            return
        self._pool = ThreadPoolExecutor(max_workers=self.WORKERS, thread_name_prefix='lo4fh6-modelbin-read')
        for info in infos:
            self._futures[info.filename] = self._pool.submit(z.read, info)

    def take(self, info):
        future = self._futures.pop(info.filename, None)
        if future is None:
            return None
        try:
            return future.result()
        except Exception:  # noqa: BLE001  呼び出し側が同じ項目を読み直す（同じ例外はそこで出る）
            return None

def build_research_stock_geometry_glb(original:Path|str, *, preserve_original_deformation:bool=False, source_shader_reference:bytes|None=None, shader_role_trial:bool=False, source_wheel_identity_trial:bool=False, verified_deformation_inputs:dict|None=None,
                                      source_original_static_selection:bool=False, source_part_selection:dict[str,int]|None=None,
                                      source_loose_entries:list[str]|None=None,
                                      source_part_overlay_only:bool=False)->tuple[bytes,dict]:
    """
    原本照合済みの表示Stock幾何をすべて対象とする。
    描画・Windows実機の受入を主張しない。
    """
    options=dict(preserve_original_deformation=preserve_original_deformation,source_shader_reference=source_shader_reference,
                 shader_role_trial=shader_role_trial,source_wheel_identity_trial=source_wheel_identity_trial,
                 verified_deformation_inputs=verified_deformation_inputs,
                 source_original_static_selection=source_original_static_selection,source_part_selection=source_part_selection,
                 source_loose_entries=source_loose_entries,source_part_overlay_only=source_part_overlay_only)
    # 製品の道（静止の部品・変形の入力なし・Shader の照合なし）は、自前の部品の変換の場でまとめて作る（2026-11-28）。
    # 場が扱えない入力が 1 つでもあれば、車 1 台を今までの処理でやり直す（出来上がり・例外は今までの処理の物）。
    if (_open_native_stock is not None and _NativeSelectPlanner is not None and source_original_static_selection
            and not preserve_original_deformation and verified_deformation_inputs is None
            and source_shader_reference is None and native_mesh_available() and _native_stock_available()):
        try:
            return _build_stock_geometry_glb(original,native_stock=True,**options)
        except _NativeStockUnsupported:
            pass
    return _build_stock_geometry_glb(original,native_stock=False,**options)


def _build_stock_geometry_glb(original, *, preserve_original_deformation, source_shader_reference, shader_role_trial,
                              source_wheel_identity_trial, verified_deformation_inputs, source_original_static_selection,
                              source_part_selection, source_loose_entries, source_part_overlay_only, native_stock):
    """build_research_stock_geometry_glb の本体。native_stock が真なら、自前の部品の変換の場で作る（扱えなければ
    _NativeStockUnsupported）。"""
    writer=_new_writer();c=Counter()
    if verified_deformation_inputs is not None and not isinstance(verified_deformation_inputs,dict):
        raise StockGlbResearchError('source deformation evidence must be an explicit mesh-keyed dictionary')
    used_deformation_keys=set();wheel_corners=set();deformation_requirements=[]
    wheel_source_identities=set();unmapped_source_wheel_bones=set()
    skipped_nondrawable_source_meshes=[]
    if source_loose_entries is not None and (not source_original_static_selection or source_part_selection):
        raise StockGlbResearchError('loose ModelBin preview cannot mix with Carbin part selection')
    if source_part_selection and not source_original_static_selection:
        raise StockGlbResearchError('explicit Carbin upgrade selection requires original static source mode')
    if source_part_overlay_only and (not source_original_static_selection or source_loose_entries is not None
                                     or not isinstance(source_part_selection,dict) or len(source_part_selection)!=1):
        raise StockGlbResearchError('part option overlay requires exactly one Carbin part selection')
    part_option_overlay=None
    shader_index=OriginalShaderReferenceIndex(source_shader_reference) if source_shader_reference is not None else None
    if shader_role_trial and shader_index is None:
        raise StockGlbResearchError('source Shader role trial requires exact PRIVATE ModelBin/MaterialBin reference')
    with zipfile.ZipFile(original) as z, _ModelBinPrefetch() as prefetch:
        names={}
        for info in z.infolist():
            if info.is_dir():continue
            key=info.filename.casefold()
            if (key in names or info.filename != info.filename.replace('\\','/') or
                info.filename.startswith('/') or ':' in info.filename or
                '.' in PurePosixPath(info.filename).parts or
                '..' in PurePosixPath(info.filename).parts or
                stat.S_IFMT(info.external_attr>>16)==stat.S_IFLNK or
                info.flag_bits&1 or info.file_size>512*1024*1024):
                raise StockGlbResearchError('unsafe/ambiguous original vehicle archive')
            names[key]=info
        carbins=[x for x in names if x.endswith('.carbin') and '/' not in x]
        if len(carbins)!=1:raise StockGlbResearchError('original ZIP must contain exactly one source Carbin')
        scene=parse_carbin(z.read(names[carbins[0]]));lod=_scene_detail_lod(scene)
        if source_loose_entries is not None:
            # 参照製品の ExtractLooseMeshes：CarBody・Identity・BoneId -1・選択肢なし。
            # 元Carbinの姿勢を流用せず、既存Mesh decoderとGLB encoderだけを共有。
            from .carbin_reader import ModelRef
            if (not isinstance(source_loose_entries, list) or not source_loose_entries
                    or any(not isinstance(name, str) or not name for name in source_loose_entries)):
                raise StockGlbResearchError('loose ModelBin selection must be a nonempty list')
            normalized = [name.casefold() for name in source_loose_entries]
            if (len(normalized) != len(set(normalized))
                    or any(not name.startswith('scene/') or not name.endswith('.modelbin')
                           or name not in names or '..' in PurePosixPath(name).parts
                           for name in normalized)):
                raise StockGlbResearchError('loose original ModelBin entries missing or ambiguous')
            identity = (1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.)
            loose_models = [
                ModelRef(path='game:/media/cars/'+scene['media']+'/'+entry,
                    matrix=identity,bone='',bone_id=-1,lod_flags=0,draw_groups=1,
                    material_bindings=(),part_group=0,stock=True,option_ids=(),
                    snap_to_parent=False,model_version=0,part_type_raw=2,window_hint=False)
                for entry in normalized
            ]
            scene = {**scene,
                'models': loose_models,
                'parts': [{'kind':'base','group':0,'part_type_raw':2}],
                'options': []}
        # 車全体を 1 つの段階（lod、車の Carbin の一番詳しい段階）にそろえて、部品と Mesh を選ぶ（2026-11-22）
        if source_part_overlay_only:
            # 部品の選択肢の重ね合わせ：その選択肢で加わる部品だけを、Carbinの配置のまま描く。
            (overlay_family,overlay_option),=source_part_selection.items()
            overlay_added,overlay_replaced=select_part_option_overlay(
                scene,_source_entry,family=overlay_family,option_id=overlay_option,lod_stage=lod)
            original_static_by_identity={original_static_instance_identity(instance): instance
                                         for instance,_ in overlay_added}
            part_option_overlay={'schema':'lo4fh6.part-option-overlay.v1','family':overlay_family,
                                 'option_id':overlay_option,'added_instances':len(overlay_added),
                                 'replaced_instance_identities':overlay_replaced}
        else:
            original_static_by_identity=(
                {original_static_instance_identity(instance): instance
                 for instance,_ in select_static_stock_instances(scene,_source_entry,selected_part_ids=source_part_selection,
                    allow_source_slod=source_loose_entries is not None,lod_stage=lod)}
                if source_original_static_selection else {}
            )
        processed_static_keys=set()
        # ブレーキのディスク・キャリパーと足回りのコントロールアームは、ゲームの表示と同じくホイールの位置から置く
        # （presentation_brake_matrices・presentation_control_arm_matrices）。
        skeleton_cache={}
        # 自前の部品で読んだ ModelBin（読めた Mesh の見出しは部品の物を使い、読めなかった物は今までの処理で読む）
        scans={}
        def _modelbin_bytes(entry):
            # 展開した中身は、準備の間（shared_archive_reads の中）だけ覚え、部品の色の解析が使い回す（2026-11-23）。
            # 別の糸で先に展開した物があれば、それを受け取る
            return _shared_member_bytes(original,names[entry].filename,lambda:prefetch.take(names[entry]) or z.read(names[entry]))
        def _modelbin_scan(entry,raw_bytes):
            scan=scans.get(entry)
            if scan is None and _scan_modelbin is not None:
                scan=_scan_modelbin(raw_bytes)
                if scan is not None:scans[entry]=scan
            return scan
        def _skeleton_bones(path):
            if path not in skeleton_cache:
                # ホイール・ディスクの ModelBin は後の変換でも読む。同じ展開と、自前の部品の読み（骨）を使い回す
                # （以前はここで展開し直し、Python で束と骨を読んでいた。骨の値は同じ。2026-11-28）
                entry=path.casefold()
                raw_bytes=_modelbin_bytes(entry) if entry in names else None
                scan=_modelbin_scan(entry,raw_bytes) if raw_bytes else None
                if scan is not None and scan.bones is not None:
                    skeleton_cache[path]=scan.bones
                else:
                    skels=[b for b in (scan.blobs if scan is not None else parse_bundle(raw_bytes)) if b.tag=='Skel'] if raw_bytes else []
                    skeleton_cache[path]=read_bones(raw_bytes,skels[0]) if len(skels)==1 else []
            return skeleton_cache[path]
        presentation_records=[(key,instance,_source_entry(instance.path,scene['media']))
                              for key,instance in original_static_by_identity.items()]
        # 選んだ部品の ModelBin を別の糸で先に展開する（下の置き場所の順の読みが、展開を待たずに使う。2026-11-28）
        prefetch.start(z,[names[entry] for entry in dict.fromkeys(e for _,_,e in presentation_records) if entry in names])
        def _presentation_part_type(raw_type):
            return original_part_type_from_carbin(raw_type)[0] if type(raw_type) is int else ''
        brake_matrices=(
            presentation_brake_matrices(presentation_records,_presentation_part_type,_skeleton_bones)
            if source_original_static_selection else {}
        )
        control_arm_matrices=(
            presentation_control_arm_matrices(presentation_records,_presentation_part_type,_skeleton_bones)
            if source_original_static_selection else {}
        )
        if shader_index is not None and shader_index.car_id!=scene['ordinal']:
            raise StockGlbResearchError('Shader reference belongs to a different original car source')
        mask=read_source_masks(z)
        source_option_keys={(f'original_part_{o["part_type_raw"]}',o['id']) for o in scene['options']}
        if len(source_option_keys)!=len(scene['options']):
            raise StockGlbResearchError('duplicate source Stock/Upgrade part option')
        part_options=[{'part_type':original_part_type_from_carbin(o['part_type_raw'])[0] if source_original_static_selection else f'original_part_{o["part_type_raw"]}',
            'part_type_value':original_part_type_from_carbin(o['part_type_raw'])[1] if source_original_static_selection else o['part_type_raw'],
            'id':o['id'],'level':o['level'],
            'is_stock':o['stock'],'car_body_id':o['body_id'],'parent_is_stock':o['parent_stock']}
            for o in scene['options']]
        cache={}
        # 製品の道（静止の部品・変形の入力なし）では、メッシュ 1 つ分の数値の処理を自前の Rust の部品で行う（2026-11-21）。
        # 部品が無い（公開のソースだけの配布など）・扱えないメッシュは、今までの Python の処理で作る。
        native_mesh_route=(source_original_static_selection and not preserve_original_deformation
                           and verified_deformation_inputs is None and native_mesh_available())
        native_planners={}
        # 製品の道（Shader の照合なし）では、置き場所 1 つ分の Mesh の役割・隠す面・材質と覆い・記録（extras）と
        # 数え上げを、自前の Rust の部品でまとめて求める（2026-11-23）。部品が無い・扱えない置き場所は、下の Mesh ごとの
        # Python の処理で求める（例外とその文言も Python の処理が出す）。
        select_planner=None
        if native_mesh_route and _NativeSelectPlanner is not None and shader_index is None:
            select_planner=_NativeSelectPlanner(loose=source_loose_entries is not None,mask_xml_sha256=mask.xml_sha256)
            if not select_planner.available:select_planner=None
        stock=None
        if native_stock:
            stock=_open_native_stock(select_planner,limit=MAX_RESEARCH_GLB_BYTES) if select_planner is not None else None
            if stock is None:raise _NativeStockUnsupported()
        # 同じ ModelBin を使う置き場所ごとに、全部の Mesh の見出しを読み直していた（4212 で 926 個を約 4 回ずつ）。
        # 見出し（Mesh）は書き換えられない値なので、ModelBin と位置ごとに覚えて使い回す。読む順は同じ（2026-11-20）。
        mesh_memo={}
        def _decoded_mesh(path,raw,blob):
            key=(path,blob.offset)
            mesh=mesh_memo.get(key)
            if mesh is None:
                scan=scans.get(path)
                mesh=scan.mesh(blob) if scan is not None else None
                if mesh is None:mesh=mesh_decode(raw,blob)
                mesh_memo[key]=mesh
            return mesh
        def _mesh_lod(path,raw,blob):
            scan=scans.get(path)
            found=scan.lod(blob) if scan is not None else None
            return found if found is not None else mesh_lod(raw,blob)
        for ordinal,instance in enumerate(scene['models']):
            c['declared_source_instances']+=1
            p=_source_entry(instance.path,scene['media'])
            if source_original_static_selection:
                # 参照製品は同一InstanceKeyの複数原本記録からPartOptionIdsを統合する場合がある。
                # 統合後の不変ModelRefは別Pythonオブジェクトのためid(instance)を選択キーに使わない。
                # 描画するのは最初の原本記録だけだが、Option情報は統合済みの完全な値を使用する。
                key=original_static_instance_identity(instance)
                if key not in original_static_by_identity or key in processed_static_keys:
                    c['lo4_static_instances_not_selected']+=1;continue
                processed_static_keys.add(key)
                instance=original_static_by_identity[key]
            else:
                if not instance.stock:
                    c['non_stock_source_instances_not_selected']+=1;continue
                if instance.lod_flags and not instance.lod_flags&lod:
                    c['stock_instances_other_lod']+=1;continue
            # 未選択の任意Variant ModelBinがなくてもStock Previewを拒否しない。
            # 選択された原本バイトだけは必須とし、参照製品のRecordUnresolvedに対応する。
            # 欠落の事実を隠さず報告する。
            if p not in names:
                raise StockGlbResearchError('selected original Carbin ModelBin referenced file missing')
            for option_id in instance.option_ids:
                if (f'original_part_{instance.part_type_raw}',option_id) not in source_option_keys:
                    raise StockGlbResearchError('source Stock instance has unknown part option')
            c['stock_instances']+=1
            if p not in cache:
                raw=_modelbin_bytes(p)
                scan=_modelbin_scan(p,raw)
                blobs=scan.blobs if scan is not None else parse_bundle(raw)
                skels=[b for b in blobs if b.tag=='Skel']
                if len(skels)!=1:raise StockGlbResearchError('Stock ModelBin has ambiguous original skeleton')
                if scan is not None and scan.bones is not None:
                    source_bones,bones=scan.bones,scan.world
                else:
                    source_bones=read_bones(raw,skels[0])
                    bones=world_bone_matrices(source_bones)
                mats=original_materials(raw,blobs)
                # 描く段階（lod）でない Mesh は見出しの全部を解かない（mesh_lod で段階だけを読む。選ぶ Mesh は同じ。
                # 1 台で解く見出しが約 1500 → 約 700。2026-11-23）
                original_static_offsets = (
                    {m.blob.offset for m in select_static_model_meshes(
                        [_decoded_mesh(p,raw,b) for b in blobs if b.tag=='Mesh' and _mesh_lod(p,raw,b)&lod],lod
                    )} if source_original_static_selection else None
                )
                if (source_loose_entries is not None and source_original_static_selection
                        and not original_static_offsets and not _loose_has_slod_partner(names, p)):
                    # ばらの部品で、この段階の Mesh も __SLOD の相方も無いファイル（例：hoodLiner_race・barlightcf_front は
                    # LOD0 以下だけを持つ）は、そのファイルが持つ一番詳しい段階で描く（描かないと部品が消える。2026-11-27）
                    own = [_mesh_lod(p,raw,b) for b in blobs if b.tag=='Mesh']
                    own_bits = [v & -v for v in own if v]
                    if own_bits:
                        best = min(own_bits)
                        original_static_offsets = {m.blob.offset for m in select_static_model_meshes(
                            [_decoded_mesh(p,raw,b) for b in blobs if b.tag=='Mesh' and _mesh_lod(p,raw,b)&best],best)}
                        c['lo4_loose_entries_own_best_lod']+=bool(original_static_offsets)
                stock_model=stock_picks=None
                if stock is not None:
                    # 変換の場に ModelBin と骨の姿勢を覚えさせ、描く Mesh（選んだ・番号のある物）の塊の番号を描く順で覚える
                    stock_model=stock.model(raw,bones)
                    if stock_model is None:raise _NativeStockUnsupported()
                    stock_picks=array('I',[i for i,b in enumerate(blobs)
                        if b.tag=='Mesh' and b.offset in original_static_offsets and _decoded_mesh(p,raw,b).index_count])
                    # 根に載りスキンで動くメッシュ（詳しい段階のウイング・ミラーなど）は、記録の骨の名前を付け先の骨にする
                    # （ページが開く部品と結ぶ。2026-12-08）
                    for pick in stock_picks:
                        attach=skin_attach_bone(raw,_decoded_mesh(p,raw,blobs[pick]),blobs,source_bones)
                        if attach is not None and not stock.bone_alias(stock_model,pick,attach):
                            raise _NativeStockUnsupported()
                cache[p]=(raw,blobs,bones,mats,source_bones,original_static_offsets,stock_model,stock_picks)
            raw,blobs,bones,mats,source_bones,original_static_offsets,stock_model,stock_picks=cache[p]
            attachment = (
                original_modelbin_attachment_matrix(source_bones,bones,
                    instance.bone,instance.bone_id)
                if source_original_static_selection else None
            )
            instance_matrix=np.array(instance.matrix,dtype=np.float64).reshape((4,4))
            if source_original_static_selection and key in brake_matrices:
                instance_matrix=brake_matrices[key]
                c['lo4_static_brake_presentation_transform']+=1
            elif source_original_static_selection and key in control_arm_matrices:
                instance_matrix=control_arm_matrices[key]
                c['lo4_static_control_arm_presentation_transform']+=1
            if source_original_static_selection:
                if attachment is None:
                    c['lo4_static_modelbin_attachment_no_match_kept_carbin']+=1
                else:
                    # 参照製品: instance.Transform * FindBoneWorld(ModelBin)
                    instance_matrix=instance_matrix@attachment
                    c['lo4_static_modelbin_attachment_bound']+=1
                    if not _near_identity4(attachment):
                        c['lo4_static_modelbin_attachment_nonidentity']+=1
            # 参照製品が選択した原本Meshは、生成GLBへ1対1で収録する。
            # 欠落・全縮退を暗黙に成功扱いせず、車種共通で安全停止する。
            if source_original_static_selection:
                c['lo4_static_source_selected_mesh_records']+=len(original_static_offsets)
                c['lo4_static_expected_source_meshes']+=len(original_static_offsets)
            represented=0
            skipped_this_instance=0
            selected=None
            if stock is not None:
                # 置き場所 1 つ分を、変換の場の 1 回の呼び出しで行う（下の 2 つの道と同じ結果。扱えなければ車ごとやり直す）
                stock_wheel_binding=None
                if stock_picks and source_wheel_identity_trial:
                    try:
                        stock_wheel_binding=source_wheel_or_brake_identity(instance,p,blobs[stock_picks[0]].offset)
                    except ValueError:
                        raise _NativeStockUnsupported() from None
                done=stock.instance(stock_model,raw,stock_picks,instance_matrix,
                    source_entry=p,filename=names[p].filename,identity=key,instance=instance,
                    attachment_bound=attachment is not None,
                    attachment_nonidentity=attachment is not None and not _near_identity4(attachment),
                    wheel_binding=stock_wheel_binding is not None,materials=mats)
                if done is None:raise _NativeStockUnsupported()
                represented,skipped_this_instance=done
                if stock_wheel_binding is not None and stock_wheel_binding['part_type']=='WheelStyle':
                    wheel_source_identities.add(stock_wheel_binding['instance_identity'])
                    if stock_wheel_binding['original_corner'] is None:
                        unmapped_source_wheel_bones.add(stock_wheel_binding['original_bone'])
                    else:
                        wheel_corners.add(stock_wheel_binding['original_corner'])
                    c['source_wheelstyle_mesh_bindings']+=len(stock_picks)
            elif select_planner is not None:
                # 置き場所の全部の Mesh の幾何を先に求め（今までどおり Rust のメッシュの部品）、役割・隠す面・材質と覆い・
                # 記録を部品で 1 回で求める。1 つでも扱えなければ、この置き場所は下の Mesh ごとの処理で求める。
                staged=[]
                for b in blobs:
                    if b.tag!='Mesh' or b.offset not in original_static_offsets:continue
                    m=_decoded_mesh(p,raw,b)
                    if not m.index_count:continue
                    native=None
                    if 0<=m.bone<len(bones):
                        planner=native_planners.get(p)
                        if planner is None:planner=native_planners[p]=NativeMeshPlanner(raw,blobs)
                        native=planner.geometry(m,bone_matrix=bones[m.bone],instance_matrix=instance_matrix)
                    if native is None:
                        staged=None;break
                    staged.append((m,b,native))
                # ホイール・ブレーキの識別は置き場所で決まる（Mesh ごとに同じ値）。失敗する置き場所は Python の処理で
                # 同じ例外を出す
                staged_wheel_binding=None
                if staged and source_wheel_identity_trial:
                    try:
                        staged_wheel_binding=source_wheel_or_brake_identity(instance,p,staged[0][1].offset)
                    except ValueError:
                        staged=None
                if staged is not None:
                    selected=select_planner.instance(
                        source_entry=p,filename=names[p].filename,identity=key,instance=instance,
                        attachment_bound=attachment is not None,
                        attachment_nonidentity=attachment is not None and not _near_identity4(attachment),
                        wheel_binding=staged_wheel_binding is not None,materials=mats,meshes=staged,
                        bone_names=[bone.name for bone in source_bones])
            if selected is not None:
                selected_counts,selected_skipped,selected_extras=selected
                for (m,b,native),extras in zip(staged,selected_extras):
                    if extras is None:continue
                    if m.skin_count:
                        # 根に載りスキンで動くメッシュは、記録の骨の名前を付け先の骨にする（2026-12-08）
                        extras['lo4fh6_original_rigid_bone_name']=mesh_bone_name(raw,m,blobs,source_bones)
                    writer.append_native(native,extras)
                    represented+=1
                c.update(selected_counts)
                skipped_nondrawable_source_meshes.extend(selected_skipped)
                skipped_this_instance=len(selected_skipped)
                if staged_wheel_binding is not None and staged_wheel_binding['part_type']=='WheelStyle':
                    # 下の Mesh ごとの処理と同じ（除いた Mesh も数える）
                    wheel_source_identities.add(staged_wheel_binding['instance_identity'])
                    if staged_wheel_binding['original_corner'] is None:
                        unmapped_source_wheel_bones.add(staged_wheel_binding['original_bone'])
                    else:
                        wheel_corners.add(staged_wheel_binding['original_corner'])
                    c['source_wheelstyle_mesh_bindings']+=len(staged)
            # 部品で求めた置き場所は、下の Mesh ごとの処理を通らない
            for b in (() if selected is not None or stock is not None else blobs):
                if b.tag!='Mesh':continue
                # 選んでいない Mesh（描く段階でない・索引が無い）は解かない（選んだ Mesh は上で解いて覚えてある）
                if source_original_static_selection and b.offset not in original_static_offsets:continue
                m=_decoded_mesh(p,raw,b)
                if not m.index_count:continue
                if not source_original_static_selection and not(m.lod&lod):continue
                # 自前の Rust の部品で、解読・UV・姿勢・三角形の整理・範囲をまとめて求める（扱えなければ None）
                native=None
                if native_mesh_route and 0<=m.bone<len(bones):
                    planner=native_planners.get(p)
                    if planner is None:planner=native_planners[p]=NativeMeshPlanner(raw,blobs)
                    native=planner.geometry(m,bone_matrix=bones[m.bone],instance_matrix=instance_matrix)
                if native is not None:
                    decoded=None
                    shadow_only=original_shadow_only(m,{'missing_source_normal':native.missing_normal})
                else:
                    decoded=extract_raw_geometry(raw,m,blobs)
                    shadow_only=original_shadow_only(m,decoded)
                if shadow_only:
                    if not source_original_static_selection:
                        c['original_verified_shadow_only_meshes_not_rendered']+=1;continue
                    # MeshにNORMAL Semanticがない場合、参照製品 ModelImporterはNormal=0を返す。
                    # 参照製品 TransformNormalsはUnitYに置換し、ClassifyRoleは原本ShadowをHiddenとする。
                    # Static PreviewのMesh網羅性のため幾何は保持するが、欠落Normalを可視面の証拠にしない。
                    # 自前の部品は、元の法線が無いメッシュの法線を 0 として同じ計算をする。
                    if decoded is not None:
                        decoded={**decoded,'missing_source_normal':False,
                            'arrays':{**decoded['arrays'],('NORMAL',0):
                                np.zeros_like(decoded['arrays'][('POSITION',0)])}}
                    c['lo4_static_hidden_shadow_meshes']+=1
                if m.bone<0 or m.bone>=len(bones):
                    raise StockGlbResearchError('original Mesh has unresolved rigid bone')
                material=None if shadow_only else resolve_mesh_material(m,mats)
                if not shadow_only and material is None:
                    raise StockGlbResearchError('visible original surface has no source MatI identity')
                if not shadow_only and not material.source_blob_bytes:
                    # 原本MatIが存在しID・名前が解決されても、Shaderペイロードが空の場合がある。
                    # 参照製品はそのMeshも描画するが、PBR・Texture・Materialを捏造せず、欠落バイトを明記する。
                    c['original_visible_matI_empty_payload_meshes']+=1
                # Hidden Shadowには原本NORMALがなく、表示対象にもならない。
                # 参照製品はメタデータとTriangleを出力するがStatic表示用には変形しない。
                # Skin／Morphの宣言はすべて記録し、実行時Pose検証済みとはみなさない。
                if shadow_only:
                    skin=morph=None
                    c['lo4_static_hidden_shadow_skin_source_unapplied']+=int(m.skin_count>0)
                    c['lo4_static_hidden_shadow_morph_source_unapplied']+=int(m.morph_count>0)
                    if source_original_static_selection:
                        # Hidden Shadowも参照製品に選択された元Meshである。
                        # Static出力には実行時Skin／Morphが不要でも、原本の宣言を欠落・検証済みと誤認しない。
                        c['lo4_static_skin_declared_payload_not_decoded']+=int(m.skin_count>0)
                        c['lo4_static_morph_declared_payload_not_decoded']+=int(m.morph_count>0)
                elif (source_original_static_selection and not preserve_original_deformation
                      and verified_deformation_inputs is None):
                    # 参照製品 AppendMeshesは元RawPositions/NormalとModelBin剛体行列
                    # のみを静止GLBに使う。実行時Skin/Morphを推測・適用しない。
                    # 原本宣言値はMetaに保存し、未解析を成功済みと偽らない。
                    skin=morph=None
                    c['lo4_static_skin_declared_payload_not_decoded']+=int(m.skin_count>0)
                    c['lo4_static_morph_declared_payload_not_decoded']+=int(m.morph_count>0)
                else:
                    skin=decode_original_skin(raw,m,blobs,bone_count=len(bones))
                    morph=decode_original_morph(raw,m,blobs)
                if skin and skin.vertex_count!=decoded['vertices']:
                    raise StockGlbResearchError('Skin source vertex count differs from geometry')
                if morph and morph.vertex_count!=decoded['vertices']:
                    raise StockGlbResearchError('Morph source vertex count differs from geometry')
                uv=native.uvs if native is not None else source_uv_affine(decoded,m)
                hidden_reason = (
                    source_static_hidden_surface_reason(b.name or '',
                        material.name if material is not None else '',p)
                    if source_original_static_selection and not shadow_only else None
                )
                if hidden_reason is not None:
                    c['lo4_static_hidden_'+hidden_reason+'_meshes']+=1
                role='hidden' if shadow_only or hidden_reason else 'trim'
                if role!='hidden' and material is not None and material.name.casefold().startswith('carpaint'):
                    if not source_original_static_selection and (3 not in uv or not(mask.available_sides&0x3f)):
                        raise StockGlbResearchError('known carPaint requires original UV3+11-side mask; not silently downgraded')
                    role='paint'
                c['original_paint_matI_uv3_meshes']+=role=='paint'
                original_shader=shader_index.bind(p,raw,material.name) if shader_index is not None and material is not None else None
                if shader_index is not None:
                    c['original_shader_reference_resolved_meshes']+=original_shader is not None
                    c['original_shader_reference_unresolved_meshes']+=original_shader is None and not shadow_only
                    if shader_role_trial and role!='hidden':
                        previous_role=role
                        role=research_role_from_verified_family(role,original_shader,
                            has_uv3=3 in uv,source_mask_sides=mask.available_sides)
                        if role!=previous_role:
                            c['source_shader_role_trial_'+role+'_meshes']+=1
                # 参照製品静止GLB互換は製品用の原本Shader分類と別契約。
                # 実原本Maskの存在だけでRoleや許可11面を縮小しない。
                if source_original_static_selection:
                    # 参照製品 ModelImporterのMatI未解決時の既定名はUnknown。
                    # Shadowは通常非表示だが互換Meshメタデータも一致させる。
                    native_material_name = material.name if material is not None else 'Unknown'
                    original_part_name = original_part_type_from_carbin(instance.part_type_raw)[0]
                    native_binding = (original_material_binding_hash(
                        native_material_name, instance.material_bindings) if material is not None else 0)
                    static_role = static_mesh_role(
                        p, b.name or '', native_material_name,
                        material_binding_hash=native_binding, has_uv3=3 in uv,
                        window_hint=instance.window_hint,
                        parent_materialbin=material.parent_materialbin if material is not None else '',
                        part_type=original_part_name)
                    role = 'hidden' if shadow_only or hidden_reason else static_role
                    original_static_sides = static_livery_sides(
                        role, b.name or '', original_part_name, has_uv3=3 in uv)
                else:
                    original_static_sides = None
                # CarPaint以外の原本Shaderをゲーム準拠のGlass／PBRと断定しない。
                c['unverified_native_shader_visible_meshes']+=role not in ('paint','hidden')
                mesh_key=f'{p} / instance{ordinal} / Mesh{b.offset}'
                deform_report={}
                if skin is not None or morph is not None:
                    deformation_requirements.append({
                        'mesh_key':mesh_key,
                        'original_modelbin_sha256':sha256(raw).hexdigest(),
                        'original_mesh_offset':b.offset,
                        'source_skin':skin is not None,
                        'source_morph':morph is not None,
                        'original_skin_sha256':skin.buffer_sha256 if skin else None,
                        'original_morph_sha256':morph.buffer_sha256 if morph else None,
                        'source_bone_count':len(bones),
                    })
                if verified_deformation_inputs is not None:
                    runtime=verified_deformation_inputs.get(mesh_key)
                    if (skin is not None or morph is not None) and runtime is None:
                        raise StockGlbResearchError('原本Skin/MorphがあるMeshに実係数/Bind Pose証拠がありません: '+mesh_key)
                    if runtime is not None:
                        if (not isinstance(runtime,dict) or runtime.get('original_modelbin_sha256')!=sha256(raw).hexdigest()
                                or runtime.get('original_mesh_offset')!=b.offset):
                            raise StockGlbResearchError('原本Mesh/ModelBin署名と実変形証拠の対応が不一致')
                        matched_source=validate_original_deformation_input(
                            raw,b.offset,source_bones,skin,morph,runtime)
                        xyz,norm,deform_report=apply_verified_source_deformation(
                            decoded['arrays'][('POSITION',0)],decoded['arrays'][('NORMAL',0)],
                            skin=skin,morph=morph,source_bind_world=runtime.get('source_bind_world'),
                            source_pose_world=runtime.get('source_pose_world'),
                            original_morph_slot_weights=runtime.get('original_morph_slot_weights'),
                            original_morph_slot_semantics=runtime.get('original_morph_slot_semantics'),
                            original_morph_higher_slot_modulation=runtime.get('original_morph_higher_slot_modulation'))
                        decoded={**decoded,'arrays':{**decoded['arrays'],('POSITION',0):xyz,('NORMAL',0):norm}}
                        used_deformation_keys.add(mesh_key)
                        c['source_bind_candidate_matched_meshes']+=int(matched_source['source_bind_candidate_matches_bytes'])
                        c['source_morph_sha_matched_meshes']+=int(morph is not None)
                        c['verified_skin_runtime_meshes']+=bool(deform_report.get('skin_applied_vertices'))
                        c['verified_morph_runtime_meshes']+=bool(deform_report.get('morph_applied_vertices'))
                wheel_binding=source_wheel_or_brake_identity(instance,p,b.offset) if source_wheel_identity_trial else None
                if wheel_binding is not None and wheel_binding['part_type']=='WheelStyle':
                    wheel_source_identities.add(wheel_binding['instance_identity'])
                    if wheel_binding['original_corner'] is None:
                        unmapped_source_wheel_bones.add(wheel_binding['original_bone'])
                    else:
                        wheel_corners.add(wheel_binding['original_corner'])
                    c['source_wheelstyle_mesh_bindings']+=1
                if native is not None:
                    pose=idx=None
                    native_triangle_count=native.source_triangle_count
                    triangle_count=native.index_count//3
                else:
                    pose=transform_source_geometry(decoded,bone_matrix=bones[m.bone],
                        instance_matrix=instance_matrix,
                        source_position_scale=m.scale)
                    idx=np.asarray(decoded['indices'],dtype=np.int64).reshape((-1,3)).copy()
                    native_triangle_count=len(idx)
                    if source_original_static_selection:
                        idx=clean_original_static_triangle_indices(idx)
                    triangle_count=len(idx)
                if source_original_static_selection:
                    c['lo4_static_source_triangles']+=native_triangle_count
                    c['lo4_static_triangles_degenerate_or_duplicate_removed']+=native_triangle_count-triangle_count
                    if not triangle_count:
                        # 参照製品のCleanTriangleIndices／AppendMeshesは有効TriangleのないPrimitiveを除外する。
                        # 幾何欠損ではないため、元Meshの識別子と除外Triangle数を根拠として保持し、面を捏造しない。
                        c['lo4_static_wholly_invalid_meshes_skipped']+=1
                        c['lo4_static_expected_source_meshes']-=1
                        skipped_this_instance+=1
                        skipped_nondrawable_source_meshes.append({
                            'modelbin_entry':p,'mesh_offset':b.offset,
                            'mesh_name':b.name or '',
                            'source_triangle_count':native_triangle_count,
                            'reason':'ALL_TRIANGLES_DEGENERATE_AFTER_LO4FH6_CLEAN',
                        })
                        continue
                elif pose['winding_reversed']:
                    idx[:,[1,2]]=idx[:,[2,1]]
                if (source_original_static_selection and role in ('trim','dark','glass')
                        and (native.vertex_count if native is not None else len(pose['positions']))
                        and (native.position_max[1] if native is not None
                             else float(np.max(np.asarray(pose['positions'])[:,1]))) < STATIC_PARKED_BELOW_GROUND_Y):
                    role='hidden';hidden_reason='parked_below_ground'
                    c['lo4_static_hidden_parked_below_ground_meshes']+=1
                if source_original_static_selection:
                    c['lo4_static_classified_'+role+'_meshes']+=1
                nonroot=bool(instance.snap_to_parent or instance.bone_id>1)
                extras={'lo4fh6_role':role,'lo4fh6_source_entry':(names[p].filename if source_original_static_selection else p),
                    'lo4fh6_instance_identity':('legacy:'+names[p].filename if source_loose_entries is not None else original_static_instance_identity(instance)) if source_original_static_selection else wheel_binding['instance_identity'] if wheel_binding else mesh_key,
                    'lo4fh6_source_mesh_name':b.name or '',
                    **({'lo4fh6_original_modelbin_basename':PurePosixPath(names[p].filename).stem}
                       if source_original_static_selection else {}),
                    'lo4fh6_material_name':material.name if material is not None else ('Unknown' if source_original_static_selection else 'Shadow'),
                    **({'lo4fh6_material_binding_hash':f'{original_material_binding_hash(material.name,instance.material_bindings):016X}' if material is not None else '0000000000000000'} if source_original_static_selection else {}),
                    'lo4fh6_stock_part':True,'lo4fh6_part_type':original_part_type_from_carbin(instance.part_type_raw)[0] if source_original_static_selection else wheel_binding['part_type'] if wheel_binding else f'original_part_{instance.part_type_raw}',
                    **({'lo4fh6_original_part_type_raw':instance.part_type_raw, 'lo4fh6_original_source_mesh_offset':b.offset} if wheel_binding else {}),
                    'lo4fh6_part_option_ids':[] if source_original_static_selection else list(instance.option_ids),
                    **({'lo4fh6_original_carbin_selected_option_ids':list(instance.option_ids)}
                       if source_original_static_selection else {}),
                    'lo4fh6_draw_groups':instance.draw_groups,
                    'lo4fh6_allowed_sides':(original_static_sides[0] if original_static_sides is not None else
                        research_shader_livery_permission(role, original_shader, has_uv3=3 in uv, mask_available_sides=mask.available_sides) if shader_role_trial else native_uv3_side_allowance(role,uv,mask)),
                    'lo4fh6_projection_sides':original_static_sides[1] if original_static_sides is not None else 0,
                    'lo4fh6_original_material_sha256':material.source_blob_sha256 if material is not None else '',
                    'lo4fh6_original_material_payload_unavailable':bool(
                        material is not None and not material.source_blob_bytes),
                    'lo4fh6_source_shadow_only_hidden':bool(shadow_only),
                    'lo4fh6_source_static_hidden_reason':hidden_reason or '',
                    'lo4fh6_original_hidden_shadow_skin_elements':m.skin_count if shadow_only else 0,
                    'lo4fh6_original_hidden_shadow_morph_targets':m.morph_count if shadow_only else 0,
                    'lo4fh6_source_static_instance_verified':bool(source_original_static_selection),
                    'lo4fh6_original_loose_modelbin_verified':bool(source_loose_entries is not None),
                    'lo4fh6_source_static_modelbin_attachment_bound':attachment is not None,
                    'lo4fh6_source_static_modelbin_attachment_nonidentity':(
                        attachment is not None and not _near_identity4(attachment)
                    ),
                    'lo4fh6_original_matI_id':material.id if material is not None else -1,
                    'lo4fh6_original_mask_xml_sha256':mask.xml_sha256,
                    'lo4fh6_original_bucket_bits':m.bucket,
                    'lo4fh6_original_bucket_order':m.bucket_order,
                    'lo4fh6_original_rigid_bone_id':m.bone,
                    # 骨の名前（部品の ModelBin の骨格の、m.bone の番号の骨。ページが開く部品の記録と結ぶ。2026-12-07）
                    # 根に載りスキンで動くメッシュは付け先の骨（skin_attach_bone。2026-12-08）
                    'lo4fh6_original_rigid_bone_name':mesh_bone_name(raw,m,blobs,source_bones),
                    'lo4fh6_original_mesh_lod':m.lod,
                    **({'lo4fh6_original_skin_declared':bool(m.skin_count),
                        'lo4fh6_original_morph_declared':bool(m.morph_count),
                        'lo4fh6_static_deformation_payload_not_decoded':bool(
                            source_original_static_selection and not preserve_original_deformation
                            and verified_deformation_inputs is None)}
                       if source_original_static_selection else {}),
                    'lo4fh6_skin_source_verified':skin is not None,
                    'lo4fh6_original_skin_sha256':skin.buffer_sha256 if skin else '',
                    'lo4fh6_skin_runtime_transform_applied':bool(deform_report.get('skin_applied_vertices')),
                    'lo4fh6_morph_source_verified':morph is not None,
                    'lo4fh6_original_morph_sha256':morph.buffer_sha256 if morph else '',
                    'lo4fh6_morph_runtime_transform_applied':bool(deform_report.get('morph_applied_vertices')),
                    'lo4fh6_nonroot_attachment_unverified':nonroot,
                    'lo4fh6_original_material_shader_gpu_unverified':True,
                    'lo4fh6_original_shader_source_evidence':original_shader if shader_index is not None else None,
                    'lo4fh6_shader_role_trial_unapproved':bool(shader_role_trial),
                    'lo4fh6_original_glass_livery_pixel_verified':False,
                    'lo4fh6_original_wheel_fitment_unverified':True,
                    'lo4fh6_not_game_runtime_appearance':True,
                }
                # 明示的な検証条件：このGLBは原本構造の網羅性確認専用。
                if native is not None:
                    writer.append_native(native,extras)
                else:
                    writer.append(pose['positions'],pose['normals'],idx.ravel(),uv,extras)
                if preserve_original_deformation:
                    writer.attach_original_deformation(skin,morph,decoded['vertices'])
                    c['source_skin_payload_staged_meshes']+=skin is not None
                    c['source_morph_payload_staged_meshes']+=morph is not None
                c['source_stock_visible_meshes']+=1
                c['source_stock_visible_vertices']+=native.vertex_count if native is not None else len(pose['positions'])
                c['source_stock_visible_triangles']+=triangle_count
                c['original_skin_data_unapplied_meshes']+=(bool(m.skin_count) if source_original_static_selection else skin is not None) and not bool(deform_report.get('skin_applied_vertices'))
                c['original_morph_data_unapplied_meshes']+=(bool(m.morph_count) if source_original_static_selection else morph is not None) and not bool(deform_report.get('morph_applied_vertices'))
                c['original_nonroot_attachment_unverified_meshes']+=nonroot
                represented+=1
            if source_original_static_selection and represented+skipped_this_instance!=len(original_static_offsets):
                raise StockGlbResearchError(
                    'Static preview original Mesh coverage incomplete: '
                    f'{p}: selected {len(original_static_offsets)}, emitted {represented}, '
                    f'non-drawable {skipped_this_instance}')
            if not represented:
                if source_loose_entries is not None and not original_static_offsets:
                    # ばらの部品（ボディキットの重ね合わせ）には、この段階の Mesh を 1 つも持たない ModelBin がある
                    # （例：FER_488Pista_19 の wing_race は LOD1 以下だけで、一番詳しい段階は wing_race__SLOD にある）。
                    # ゲームは Mesh.lod & 段階 の Mesh だけを描くので、描かずに数える（面を作らない。2026-11-24）。
                    c['lo4_loose_entries_without_stage_meshes']+=1
                    continue
                raise StockGlbResearchError('stock instance has no renderable original surface')
        # 部品の陰の画像（Carbin の AOMapInfo）の記録。描く置き場所の分だけ（2026-11-29、part_ao_maps）
        drawn_instances=(list(original_static_by_identity.values()) if source_original_static_selection
                         else [m for m in scene['models'] if m.stock])
        part_ao=part_ao_record(original,z,names,scene['media'],drawn_instances)
    if stock is not None:
        # 変換の場が数えた分（全部の置き場所の合計）と、除いた Mesh の記録を受け取る
        tallied=stock.report()
        if tallied is None:raise _NativeStockUnsupported()
        c.update(tallied[0]);skipped_nondrawable_source_meshes.extend(tallied[1])
    if source_loose_entries is not None and not c['source_stock_visible_meshes']:
        # 描ける Mesh が 1 つも無いばらの部品の組は、空の GLB を作らずに止める
        raise StockGlbResearchError('loose ModelBin entries have no renderable original surface')
    if verified_deformation_inputs is not None and used_deformation_keys!=set(verified_deformation_inputs):
        raise StockGlbResearchError('未使用の原本Skin/Morph実変形証拠があります')
    standard_four_corners=bool(
        source_wheel_identity_trial and len(wheel_source_identities)==4
        and not unmapped_source_wheel_bones
        and wheel_corners=={'front_left','front_right','rear_left','rear_right'}
    )
    if source_wheel_identity_trial:
        # 参照製品のStatic幾何はWheelの装着Topologyと独立している。
        # 3輪・6輪の元幾何を保全し、原本識別が異なる場合に4輪FEOW配置の一致を主張しない。
        c['source_wheelstyle_unique_instance_count']=len(wheel_source_identities)
        c['source_wheelstyle_unmapped_corner_bone_count']=len(unmapped_source_wheel_bones)
        c['source_wheelstyle_four_corner_fitment_eligible']=int(standard_four_corners)
        for entry in writer.meshes:
            if entry['extras'].get('lo4fh6_part_type')=='WheelStyle':
                entry['extras']['lo4fh6_feow_standard_four_corner_eligible']=standard_four_corners
    if source_original_static_selection and (
            c['stock_instances']!=len(original_static_by_identity)
            or c['source_stock_visible_meshes']!=c['lo4_static_expected_source_meshes']):
        raise StockGlbResearchError('Static preview original Stock/Mesh coverage mismatch')
    # 参照製品原著ではpartOptionsを初期化した後、選択オプションを追加しない。
    # 古い互換APIへCarbinの選択情報を偽装せず、原本は研究専用で別保持。
    pack_options=dict(original_source_options=part_options if source_original_static_selection else None,
                      static_undeformed=bool(source_original_static_selection and
                          not preserve_original_deformation and verified_deformation_inputs is None),
                      part_option_overlay=part_option_overlay,part_ao=part_ao)
    if stock is not None:
        # 変換の場が文書と BIN を組み立てる（ホイールの Mesh の記録の「標準の 4 輪か」も、場が書き足す）
        glb=stock.pack([],feow=standard_four_corners if source_wheel_identity_trial else None,
                       loose=source_loose_entries is not None,**pack_options)
        if glb is None:raise _NativeStockUnsupported()
    else:
        glb=writer.pack([] if source_original_static_selection else part_options,**pack_options)
    report={'schema':'lo4fh6.firstparty-stock-geometry-glb-research.v1',
        'source_car_id':scene['ordinal'],'source_lod':lod,
        'source_mask_xml_sha256':mask.xml_sha256,
        'original_skeleton_blobs_and_matI_used':True,
        'original_matI_empty_source_payload_count':c.get('original_visible_matI_empty_payload_meshes',0),
        'source_option_reference_issues':scene.get('option_reference_issues',[]),
        'source_nondrawable_triangle_meshes':skipped_nondrawable_source_meshes,
        'wheel_topology':{
            'standard_four_corner_eligible':standard_four_corners,
            'original_unique_wheelstyle_instances':len(wheel_source_identities),
            'original_verified_standard_corners':sorted(wheel_corners),
            'source_bones_without_standard_corner':sorted(unmapped_source_wheel_bones),
            'feow_assembly_applied':False,
        },
        'counts':dict(sorted(c.items())),
        'source_deformation_requirements':deformation_requirements,
        'glb_bytes':len(glb),'glb_sha256':_memo_sha256_hex(glb),
        'GLB_COVERAGE':'LO4FH6_STATIC_PREVIEW_MESH_LOD_AND_HIDDEN_SHADOW__NOT_XBOX'
            if source_original_static_selection else 'ALL_VISIBLE_SOURCE_STOCK_GEOMETRY__STATIC_RIGID_POSE_NOT_XBOX',
        'Skin_Morph_runtime':('ORIGINAL_DECLARATIONS_PRESERVED__PAYLOAD_NOT_DECODED__NOT_APPLIED' if source_original_static_selection and not preserve_original_deformation and verified_deformation_inputs is None else 'EXPLICIT_SOURCE_POSE_AND_SLOT_WEIGHTS_APPLIED' if c.get('verified_skin_runtime_meshes',0) or c.get('verified_morph_runtime_meshes',0) else 'NOT_APPLIED__ORIGINAL_SOURCE_VERIFIED'),
        'Materials_Shader_glass':'NOT_VERIFIED',
        'Original_wheel_tire_FEOW':(
            'FOUR_SOURCE_WHEELSTYLE_IDENTITIES_ONLY__MORPH_TIRE_FEOW_STAGE_NOT_APPLIED'
            if standard_four_corners else
            'NONSTANDARD_OR_INCOMPLETE_WHEEL_TOPOLOGY__FEOW_NOT_VERIFIED'
            if source_wheel_identity_trial else
            'NOT_ACCEPTED_IN_THIS_RESEARCH_GLB'
        ),
        'GPU_Windows_Xbox':'NOT_PERFORMED','release_status':'REVIEW_REQUIRED',
        'lo4_static_preview_selection':bool(source_original_static_selection),
        'source_loose_entry_mode':bool(source_loose_entries is not None),
        'source_loose_entry_count':len(source_loose_entries or []),
        'lo4_static_preview_is_xbox_match':False}
    if preserve_original_deformation:
        report['deformation_payload']='SOURCE_ACCESSORS_ONLY__NOT_RUNTIME_APPLIED'
    if shader_index is not None:
        report['original_shader_family_reference']='SOURCE_MODELBIN_SHA_AND_MATI__RESEARCH_ONLY_NOT_GPU_CLASSIFICATION'
    if shader_role_trial:
        report['original_shader_role_trial']='SOURCE_UV3_MASK_AVAILABILITY_ONLY__NOT_NATIVE_BLEND_PIXELS_GPU'
        report['glass_livery_permission']='DENY_UNTIL_SOURCE_PIXEL_EVIDENCE__NOT_PRODUCT_APPROVED'
    return glb,report


def main(argv:list[str]|None=None)->int:
    parser=argparse.ArgumentParser(description='研究用：原本Stock静止ジオメトリGLB（製品へは使用不可）')
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--research-static-stock-unverified',action='store_true',required=True)
    parser.add_argument('--research-original-static-preview-selection','--research-lo4fh6-static-preview-selection',dest='research_original_static_preview_selection',action='store_true',
                        help='参照製品のStock/LOD/非表示Shadow選択だけを独自実装（研究未承認）')
    parser.add_argument('--research-source-shader-role-trial',action='store_true',
                        help='原本Shader族＋UV3＋Mask存在で研究用paint/glass候補を生成（未承認）')
    parser.add_argument('--research-original-shader-reference',type=Path,
                        help='元ModelBin SHA照合済みPRIVATE Shader族索引。製品ロールには未接続')
    parser.add_argument('--research-preserve-original-deformation-data',action='store_true',
                        help='原本Skin/Morphを非描画アクセサへ保全（PRIVATE研究のみ）')
    args=parser.parse_args(argv)
    try:
        if not args.research_static_stock_unverified:
            raise StockGlbResearchError('explicit unverified research-only flag required')
        out=args.output.resolve();report=args.report.resolve()
        if out.suffix.casefold()!='.glb' or report.suffix.casefold()!='.json' or out==report or out.exists() or report.exists() or out.is_symlink() or report.is_symlink():
            raise StockGlbResearchError('new distinct GLB and JSON output paths required; overwrite prohibited')
        glb,evidence=build_research_stock_geometry_glb(args.archive,preserve_original_deformation=args.research_preserve_original_deformation_data,
            source_shader_reference=args.research_original_shader_reference.read_bytes() if args.research_original_shader_reference is not None else None,
            shader_role_trial=args.research_source_shader_role_trial,
            source_original_static_selection=args.research_original_static_preview_selection)
        out.parent.mkdir(parents=True,exist_ok=True);report.parent.mkdir(parents=True,exist_ok=True)
        with out.open('xb') as f:f.write(glb)
        with report.open('x',encoding='utf-8-sig') as f:
            json.dump(evidence,f,ensure_ascii=True,sort_keys=True,indent=2);f.write('\n')
        sys.stdout.write(json.dumps(evidence,ensure_ascii=True,sort_keys=True)+'\n')
        return 0
    except (OSError,ValueError,zipfile.BadZipFile,DecodeError) as exc:
        sys.stderr.write(('Research full-source GLB refused: '+str(exc)).encode('ascii','backslashreplace').decode('ascii')+'\n')
        return 2

if __name__=='__main__':raise SystemExit(main())
