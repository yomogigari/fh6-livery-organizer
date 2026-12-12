"""ページへ渡す GLB の extras を、表示に要る物だけにする（2026-11-23）。

組み立てた GLB（車体＋原本タイヤ）の JSON 約 5 MB のうち、extras が約 4 MB を占めていた（666 メッシュ × 約 6 KB）。
中身は変換の証拠（原本の SHA・判定の理由など）が大半で、ページは読まない。さらに同じ辞書が node と mesh に 2 回、
独立した名前（lo4fh6_*）と旧名（lo4_*）の 2 通りで入り、4 倍になっていた。

ここでは、組み立てた GLB から「ページへ渡す写し」を作る：
- node・mesh・primitive の extras は、ページ（viewer.js と読み込むモジュール）が読む鍵と、組み立て後の GLB を読む Python の
  確かめ（材質の名前・結び付けの番号・役割）が使う鍵だけを残す（KEEP_SUFFIXES・KEEP_PREFIXES）。
- 旧名（lo4_*）は書かない。ページは読み込んだ後に自分で付ける（viewer.js の adaptFirstpartyChassisMetadata。Python の
  読み手は portable_mesh_converter.adopt_firstparty_chassis_metadata）。
- node の extras は、その node の mesh の extras と同じ値の鍵を省く（GLTFLoader は node と mesh の extras を同じ物の
  userData に重ねる）。
- scenes・materials・textures・images・samplers の extras は触らない（小さく、原本の照合が読む）。
- 除いた鍵は、開発用（LO4FH6_EVIDENCE=1）のときだけ、写しの隣の .evidence.json に書く。

写しは置き場（wheel-tire/Viewer-GLB）に、元の GLB の識別（大きさ・更新日時）を書いた目録と一緒に置き、同じ元の GLB なら
作り直さない。写しが作れない・置けないときは元の GLB をそのまま渡す（今までの道）。
元の GLB（Materialized-GLB・差分・証拠）は変えない。
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from .chunked_write import write_bytes_chunked
from . import bytes_memo
from .evidence_mode import evidence_enabled

FORMAT = "lo4fh6.viewer-glb-slim.v1"
STORE_DIR = "Viewer-GLB"
KEEP = 4  # 置き場に残す写しの数（Materialized-GLB と同じ。側面の文字のある車は 2 つを使う）
_CHASSIS_FORMAT = "lo4fh6_source_chassis_scene_v1"
_JSON_CHUNK = b"JSON"
_BIN_CHUNK = b"BIN\0"

# 残す鍵の末尾（lo4fh6_ を除いた部分）。
# - portable_mesh_converter._FIRSTPARTY_META_FIELDS（ページと Python が旧名でも読む鍵）
# - ページ（viewer.js と import するモジュール）に現れる lo4fh6_*／lo4_* の末尾すべて（2026-11-23 に機械的に集めた。
#   試験 test_viewer_glb_slim がページのファイルから集め直して、ここに無い鍵が増えたら落とす）
# - 組み立て後の GLB を読む Python の確かめ（source_paint_mesh_descriptor_stage の material_name・material_binding_hash、
#   source_mesh_stage_guard の role、source_tire_original_normal の swatch_passthrough）
KEEP_SUFFIXES = frozenset({
    "role", "source_entry", "source_mesh_name", "material_name", "part_type", "instance_identity", "stock_part",
    # 原本のメッシュの描く組（Bucket の旗。ページの sourceBucketAlphaPass が読む。2026-11-29）
    "original_bucket_bits",
    "part_option_ids", "draw_groups", "allowed_sides", "projection_sides", "material_binding_hash", "part_options",
    "base_visible", "source_wheel_name", "game_fit", "body_kit_overlay", "texcoord_affine", "position_affine",
    # 部品の陰の画像（2026-11-29）：node の ModelBin のファイル名で陰の画像を引く
    "original_modelbin_basename", "part_ao",
    # 開く部品（2026-12-07）：node の骨の名前で、開く部品の記録（契約の open_parts の bone_part）を引く
    "original_rigid_bone_name",
    "body_trim_original_color", "dxil_text_source_auto", "factory_livery_sticker_hidden", "factory_livery_sticker_shown",
    "feow_signed_auto_applied", "feow_standard_four_corner_eligible", "fitment_source", "format",
    "gpu_livery_production_runtime_v1", "gpu_paint_adapter_section_v1", "local_vehicle_assembly_v1",
    "local_vehicle_assembly_v2", "material_id", "mirror_factory_preview_unavailable", "mirror_housing_source_compare",
    "mirror_original_glb_material_retained", "named_mirror_paint", "no_livery_carbon_trim", "original_feow_two_textures",
    "original_matI_id", "original_material", "original_material_sha256", "original_source_wheel_texture",
    "original_source_wheel_texture_applied", "original_tire_diagnostic_material_retained", "original_tire_normal_research",
    "part_option_overlay", "part_option_replaced_by", "research_source_material_role", "role_recovery",
    "role_recovery_blocked", "section_render_contract_v3", "shader_role_trial_unapproved", "signed_mirror_factory_color",
    "source_accessory_compare", "source_chassis_scene_v1", "source_draw_bucket",
    "source_mask_and_saved_alpha_sections_present", "source_mesh_finish_standard_auto", "source_nonpaint_trim_guarded",
    "source_original_tire_normal_expected_mesh_count", "source_original_tire_normal_expected_wheel_role_count",
    "source_per_fragment_mask_and_alpha_sampling_required", "source_signed_normal_auto",
    "source_static_instance_verified", "source_stock_body_webgl2_session_v1", "source_text_slide",
    "source_text_uv_tiling", "source_tire_standard_required", "viewer_display_profile_v1", "swatch_passthrough",
    "livery_overlay", "livery_overlay_added",
})
KEEP_PREFIXES = ("wheel_", "tire_")


def keep_key(key: str) -> bool:
    """この鍵をページへ渡す GLB に残すか（lo4fh6_ 以外の鍵はすべて残す。旧名 lo4_* は残さない）。"""
    if key.startswith("lo4fh6_"):
        suffix = key[7:]
        return suffix in KEEP_SUFFIXES or suffix.startswith(KEEP_PREFIXES)
    return not key.startswith("lo4_")


def _slim_extras(extras: object, removed: dict) -> object:
    if not isinstance(extras, dict):
        return extras
    kept = {}
    for key, value in extras.items():
        if keep_key(key):
            kept[key] = value
        elif not key.startswith("lo4_"):
            removed[key] = value
    return kept


def is_chassis_scene(document: dict) -> bool:
    return any(isinstance(scene, dict) and isinstance(scene.get("extras"), dict)
               and scene["extras"].get("lo4fh6_format") == _CHASSIS_FORMAT
               for scene in document.get("scenes") or [])


def slim_document(document: dict) -> dict | None:
    """document（GLB の JSON）の node・mesh・primitive の extras を、表示に要る物だけにする（その場で書き換える）。

    除いた鍵（旧名を除く）を {"meshes": {番号: {鍵: 値}}, "nodes": {...}, "primitives": {"mesh/primitive": {...}}} で返す。
    第一者の車体の場面（lo4fh6_source_chassis_scene_v1）でなければ何もせず None。
    """
    if not is_chassis_scene(document):
        return None
    evidence: dict = {"format": FORMAT, "meshes": {}, "nodes": {}, "primitives": {}}
    meshes = document.get("meshes") or []
    for index, mesh in enumerate(meshes):
        if not isinstance(mesh, dict):
            continue
        if isinstance(mesh.get("extras"), dict):
            removed: dict = {}
            mesh["extras"] = _slim_extras(mesh["extras"], removed)
            if removed:
                evidence["meshes"][str(index)] = removed
        for number, primitive in enumerate(mesh.get("primitives") or []):
            if isinstance(primitive, dict) and isinstance(primitive.get("extras"), dict):
                removed = {}
                primitive["extras"] = _slim_extras(primitive["extras"], removed)
                if removed:
                    evidence["primitives"][f"{index}/{number}"] = removed
    for index, node in enumerate(document.get("nodes") or []):
        if not isinstance(node, dict) or not isinstance(node.get("extras"), dict):
            continue
        removed = {}
        kept = _slim_extras(node["extras"], removed)
        mesh_index = node.get("mesh")
        if type(mesh_index) is int and 0 <= mesh_index < len(meshes) and isinstance(meshes[mesh_index], dict):
            mesh_extras = meshes[mesh_index].get("extras")
            if isinstance(mesh_extras, dict):
                # mesh の extras と同じ値の鍵は node に書かない（GLTFLoader が同じ物の userData に重ねる）
                kept = {key: value for key, value in kept.items()
                        if key not in mesh_extras or mesh_extras[key] != value}
        if kept:
            node["extras"] = kept
        else:
            del node["extras"]
        if removed:
            evidence["nodes"][str(index)] = removed
    return evidence


def read_chunks(data: bytes) -> tuple[bytes, bytes] | None:
    """GLB の JSON の区画と BIN の区画（形が違えば None）。"""
    if len(data) < 28 or data[:4] != b"glTF" or struct.unpack_from("<I", data, 4)[0] != 2:
        return None
    if struct.unpack_from("<I", data, 8)[0] != len(data):
        return None
    json_length, json_kind = struct.unpack_from("<I4s", data, 12)
    if json_kind != _JSON_CHUNK or 20 + json_length + 8 > len(data):
        return None
    at = 20 + json_length
    bin_length, bin_kind = struct.unpack_from("<I4s", data, at)
    if bin_kind != _BIN_CHUNK or at + 8 + bin_length != len(data):
        return None
    return data[20:at], data[at + 8:]


_NATIVE_KEEP = json.dumps([sorted(KEEP_SUFFIXES), list(KEEP_PREFIXES)], separators=(",", ":")).encode("utf-8")


def _native_slim_json(json_chunk: bytes) -> bytes | None:
    """slim_document と書き出しを自前の部品で行う（slim.rs。結果は同じバイト列）。部品が無い・扱わない形なら None。"""
    from . import native_kernels
    library = native_kernels.library()
    if library is None:
        return None
    return native_kernels._buffer_call(library.lo4_glb_slim_json,
                                       (json_chunk, len(json_chunk), _NATIVE_KEEP, len(_NATIVE_KEEP)), len(json_chunk))


def slim_glb(data: bytes) -> tuple[bytes, dict | None] | None:
    """GLB のバイト列から、ページへ渡す写しと除いた鍵の記録を作る（対象でなければ None）。BIN の区画は同じ。

    除いた鍵の記録は開発用（LO4FH6_EVIDENCE=1）で使う。それ以外のときは、自前の部品で作り、記録は None。
    """
    chunks = read_chunks(data)
    if chunks is None:
        return None
    json_chunk, binary = chunks
    if json_chunk.find(_CHASSIS_FORMAT.encode("ascii")) < 0:
        return None
    evidence = None
    text = None if evidence_enabled() else _native_slim_json(json_chunk)
    if text is None:
        document = json.loads(json_chunk)
        evidence = slim_document(document)
        if evidence is None:
            return None
        text = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    return b"".join((struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(binary)),
                     struct.pack("<I4s", len(text), _JSON_CHUNK), text,
                     struct.pack("<I4s", len(binary), _BIN_CHUNK), binary)), evidence


def _identity(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_size, stat.st_mtime_ns


def _trim_store(store: Path, keep: Path) -> None:
    """置き場に残すのは、最近使った KEEP 個まで（今使う写しは残す）。目録と証拠も一緒に消す。"""
    try:
        entries = [p for p in store.iterdir() if p.is_file() and p.suffix == ".glb" and p != keep]
    except OSError:
        return
    entries.sort(key=lambda p: max(p.stat().st_atime, p.stat().st_mtime), reverse=True)
    for old in entries[KEEP - 1:]:
        for victim in (old, old.with_name(old.name + ".json"), old.with_name(old.name + ".evidence.json")):
            try:
                victim.unlink()
            except OSError:
                pass


def viewer_glb(source: Path, data: bytes | None, store: Path) -> tuple[Path, bytes | None]:
    """組み立てた GLB（source。data はその中身か None）から、ページへ渡す写しの場所と中身を返す。

    写しは store/<元の名前> に置き、隣の .json に元の識別（大きさ・更新日時）と写しの大きさを書く。同じ元の GLB の写しが
    あれば、識別が同じときだけそのまま使う。写しが作れない（対象でない・形が違う・置けない）ときは (source, data)。
    """
    source = Path(source)
    identity = _identity(source)
    if identity is None:
        return source, data
    target = Path(store) / source.name
    manifest_path = target.with_name(target.name + ".json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        target_identity = _identity(target)
        if (manifest.get("format") == FORMAT and manifest.get("source_size") == identity[0]
                and manifest.get("source_mtime_ns") == identity[1] and target_identity is not None
                and manifest.get("size") == target_identity[0]):
            if not evidence_enabled() or bytes_memo.sha256_hex(target.read_bytes()) == manifest.get("sha256"):
                # 最近使った物として、最終アクセスの時刻だけを今にする（更新日時は変えない。glb_delta と同じ理由）
                from .vehicle_analysis_cache import set_access_time_now
                set_access_time_now(target)
                _trim_store(target.parent, target)
                return target, bytes_memo.peek_file(target)
    except (OSError, ValueError, TypeError):
        pass
    try:
        if data is None:
            data = bytes_memo.read_file(source)
        if _identity(source) != identity:
            return source, None
        made = slim_glb(data)
        if made is None:
            return source, data
        slim, evidence = made
        store = Path(store)
        store.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        write_bytes_chunked(partial, slim)
        partial.replace(target)
        manifest = {"format": FORMAT, "source": source.name, "source_size": identity[0], "source_mtime_ns": identity[1],
                    "size": len(slim), "sha256": bytes_memo.sha256_hex(slim) if evidence_enabled() else None,
                    "removed_extras_bytes": len(data) - len(slim)}
        if evidence_enabled():
            target.with_name(target.name + ".evidence.json").write_text(
                json.dumps(evidence, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        bytes_memo.remember_file(target, slim)
        _trim_store(store, target)
        return target, slim
    except (OSError, ValueError, TypeError, struct.error):
        return source, data


def store_for(tire_cache_root: Path) -> Path:
    """写しの置き場（車のキャッシュの wheel-tire/Viewer-GLB）。"""
    return Path(tire_cache_root) / STORE_DIR


__all__ = ["FORMAT", "KEEP_PREFIXES", "KEEP_SUFFIXES", "STORE_DIR", "keep_key", "read_chunks", "slim_document",
           "slim_glb", "store_for", "viewer_glb"]
