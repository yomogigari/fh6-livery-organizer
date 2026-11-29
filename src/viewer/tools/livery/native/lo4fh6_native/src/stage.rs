//! ホイール・タイヤ・変換の段の GLB の確かめと書き換え（部品の版 6、2026-11-22）。
//!
//! どれも、今までの Python の関数と同じ判定で、通るとき（扱える形のとき）だけ結果を返す。それ以外は 0 以外を
//! 返し、呼び出し側が今までの Python の処理で行う（例外とその文言は Python の処理が出す）。
//!
//! - lo4_glb_wheel_texture_check：source_tire_local_runtime.verify_local_original_wheel_material_proof の数え方。
//! - lo4_doc_check：source_tire_original_normal.build_original_tire_normal_glb・source_tire_composite.
//!   build_original_tire_compound_research の、作った GLB を読み直して元と比べる確かめ。
//! - lo4_glb_section：GLB の JSON の 1 つの鍵の値（旧名の提示なし）。
//! - lo4_glb_views：glb_delta._views（BIN の位置と、bufferView・画像の区画）。
//! - lo4_glb_functional_preview：independent_chassis.standard_converter._functional_static_preview_glb の書き換えと
//!   _validate_glb_container の確かめ。

use alloc::vec::Vec;

use crate::doc::{self, Doc};
use crate::glb::{self, copy_out, u32_at};
use crate::json::{self, py_equal, Str, Value};

const WHEEL_ORIGIN: &str = "fh6-local-original-modelbin-materialbin-shaderbin-texture2d-v1";

fn exact_int(value: Option<&Value<'_>>) -> Option<i64> {
    match value {
        Some(Value::Int(number)) => Some(*number),
        _ => None,
    }
}

/// `x.get(key, {})` を辞書として読む（無ければ空、辞書でない値は Python で例外になるので扱わない）。
fn dict_get<'v, 'a>(item: &'v Value<'a>, key: &str) -> Result<Option<&'v Value<'a>>, ()> {
    match item.get(key) {
        None => Ok(None),
        Some(object @ Value::Object(_)) => Ok(Some(object)),
        Some(_) => Err(()),
    }
}

fn list_get<'v, 'a>(item: &'v Value<'a>, key: &str) -> Result<&'v [Value<'a>], ()> {
    match item.get(key) {
        None => Ok(&[]),
        Some(Value::Array(items)) => Ok(items),
        Some(_) => Err(()),
    }
}

/// verify_local_original_wheel_material_proof の数（署名付きの材質を使う WheelStyle の primitive、署名付きの材質）。
fn wheel_texture_counts(data: &[u8]) -> Result<(i64, i64), ()> {
    let document = doc::read_glb_document(data).ok_or(())?;
    let (tree, binary) = (&document.0, document.1);
    let neutral = crate::glbcheck::firstparty_neutral(tree).map_err(|_| ())?;
    if neutral && !doc::adopt_is_safe(tree) {
        return Err(()); // read_glb の旧名の提示が例外になる
    }
    let materials = list_get(tree, "materials")?;
    let mut signed = Vec::with_capacity(materials.len());
    for material in materials.iter() {
        if !matches!(material, Value::Object(_)) {
            return Err(());
        }
        let extras = dict_get(material, "extras")?;
        let origin = extras.and_then(|e| e.get("lo4fh6_original_source_wheel_texture"));
        signed.push(matches!(origin, Some(Value::Str(text)) if text.as_str() == WHEEL_ORIGIN));
    }
    let signed_count = signed.iter().filter(|flag| **flag).count() as i64;
    let textures = list_get(tree, "textures")?;
    let images = list_get(tree, "images")?;
    let views = list_get(tree, "bufferViews")?;
    let buffers = list_get(tree, "buffers")?;
    let mut referenced = 0i64;
    for mesh in list_get(tree, "meshes")?.iter() {
        if !matches!(mesh, Value::Object(_)) {
            return Err(());
        }
        let extras = dict_get(mesh, "extras")?;
        let part = extras.and_then(|e| e.as_object()).and_then(|items| doc::adopted_get(items, "lo4_part_type", neutral));
        if !matches!(part, Some(Value::Str(text)) if text.as_str() == "WheelStyle") {
            continue;
        }
        for primitive in list_get(mesh, "primitives")?.iter() {
            if !matches!(primitive, Value::Object(_)) {
                return Err(());
            }
            let material_index = match primitive.get("material") {
                None | Some(Value::Null) => continue,
                Some(Value::Int(number)) => *number,
                Some(Value::Str(_)) => continue, // 文字列は番号の集合に入らない
                Some(_) => return Err(()),
            };
            if material_index < 0 || material_index as usize >= signed.len() || !signed[material_index as usize] {
                continue;
            }
            let attributes = dict_get(primitive, "attributes")?;
            let uv = attributes.and_then(|a| a.get("TEXCOORD_0"));
            let material = &materials[material_index as usize];
            let pbr = dict_get(material, "pbrMetallicRoughness")?;
            let texture_ref = match pbr {
                Some(pbr) => dict_get(pbr, "baseColorTexture")?,
                None => None,
            };
            let index = texture_ref.and_then(|t| t.get("index"));
            let (uv, index) = match (exact_int(uv), exact_int(index)) {
                (Some(uv), Some(index)) => (uv, index),
                _ => return Err(()),
            };
            let _ = uv;
            if index < 0 || index as usize >= textures.len() {
                return Err(());
            }
            let texture = &textures[index as usize];
            if !matches!(texture, Value::Object(_)) {
                return Err(());
            }
            let image_index = exact_int(texture.get("source")).ok_or(())?;
            if image_index < 0 || image_index as usize >= images.len() {
                return Err(());
            }
            let image = &images[image_index as usize];
            if !matches!(image, Value::Object(_)) {
                return Err(());
            }
            let view_index = exact_int(image.get("bufferView")).ok_or(())?;
            if view_index < 0 || view_index as usize >= views.len() {
                return Err(());
            }
            if !matches!(image.get("mimeType"), Some(Value::Str(text)) if text.as_str() == "image/png") {
                return Err(());
            }
            let view = &views[view_index as usize];
            if !matches!(view, Value::Object(_)) {
                return Err(());
            }
            let offset = match view.get("byteOffset") {
                None => 0,
                value => exact_int(value).ok_or(())?,
            };
            let length = exact_int(view.get("byteLength")).ok_or(())?;
            if view.get("buffer").map(|b| py_equal(b, &Value::Int(0)) != Some(true)).unwrap_or(true) {
                return Err(());
            }
            if offset < 0 || length < 24 || (offset + length) as usize > binary.len() || buffers.is_empty() {
                return Err(());
            }
            let first = &buffers[0];
            if !matches!(first, Value::Object(_)) {
                return Err(());
            }
            let declared = match first.get("byteLength") {
                None => -1,
                Some(Value::Int(number)) => *number,
                Some(_) => return Err(()),
            };
            if declared < offset + length {
                return Err(());
            }
            let payload = &binary[offset as usize..(offset + length) as usize];
            let n = payload.len();
            if &payload[..8] != b"\x89PNG\r\n\x1a\n" || &payload[n - 12..n - 8] != b"\x00\x00\x00\x00" || &payload[n - 8..n - 4] != b"IEND" {
                return Err(());
            }
            referenced += 1;
        }
    }
    Ok((referenced, signed_count))
}

/// verify_local_original_wheel_material_proof の数を求める。戻り値 0 で out に 2 つの数（参照された primitive・署名付きの
/// 材質）、0 以外は Python の処理で確かめ直す。
///
/// # Safety
/// data は len バイト、out は 2 つの i64 の領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_wheel_texture_check(data: *const u8, len: usize, out: *mut i64) -> i32 {
    if data.is_null() || out.is_null() {
        return 1;
    }
    match wheel_texture_counts(core::slice::from_raw_parts(data, len)) {
        Ok((referenced, signed)) => {
            *out = referenced;
            *out.add(1) = signed;
            0
        }
        Err(()) => 1,
    }
}

fn tire_part(mesh: &Value<'_>, neutral: bool) -> Result<bool, ()> {
    let extras = dict_get(mesh, "extras")?;
    let part = extras.and_then(|e| e.as_object()).and_then(|items| doc::adopted_get(items, "lo4_part_type", neutral));
    Ok(matches!(part, Some(Value::Str(text)) if text.as_str() == "Tire"))
}

/// 旧名を提示した形どうしで、配列（nodes・meshes）が Python の == で同じか。
fn adopted_array_equal(a: Option<&Value<'_>>, a_neutral: bool, b: Option<&Value<'_>>, b_neutral: bool, is_mesh: bool) -> bool {
    match (a, b) {
        (None, None) => true,
        (Some(Value::Array(x)), Some(Value::Array(y))) => {
            x.len() == y.len()
                && x.iter().zip(y.iter()).all(|(p, q)| doc::adopted_item_equal(p, a_neutral, q, b_neutral, is_mesh) == Some(true))
        }
        (Some(x), Some(y)) => py_equal(x, y) == Some(true),
        _ => false,
    }
}

/// 作った GLB（直前の lo4_doc_commit の結果）を読み直し、開いた元の GLB と比べる（どちらも旧名を提示した形で比べる）。
/// mode 1：法線の段（BIN の先頭・nodes・accessors・Tire 以外のメッシュが同じ）。
/// mode 2：複合の段（BIN の先頭・meshes・nodes・accessors・法線の研究の印の無い材質が同じ）。
/// mode 3：法線の段と複合の段を 1 回にまとめて組み立てた標準タイヤ（mode 1 の確かめと、mode 2 の材質の確かめ。
/// 2026-11-23）。
/// 戻り値：0 同じ、1 違う・扱わない（Python の処理で確かめ直す）。
///
/// # Safety
/// doc は lo4_doc_open が返し、lo4_doc_commit で GLB を作った物。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_check(doc: *mut Doc, mode: u32) -> i32 {
    if doc.is_null() {
        return 1;
    }
    let doc = &*doc;
    let output = doc.result_bytes();
    let (source_tree, source_bin, source_neutral) = doc.source();
    let parsed = match doc::read_glb_document(output) {
        Some(parsed) => parsed,
        None => return 1,
    };
    let (after, after_bin) = (&parsed.0, parsed.1);
    let after_neutral = match crate::glbcheck::firstparty_neutral(after) {
        Ok(flag) => flag,
        Err(_) => return 1,
    };
    if after_neutral && !doc::adopt_is_safe(after) {
        return 1;
    }
    if after_bin.len() < source_bin.len() || &after_bin[..source_bin.len()] != source_bin {
        return 1;
    }
    let accessors_same = match (source_tree.get("accessors"), after.get("accessors")) {
        (None, None) => true,
        (Some(x), Some(y)) => py_equal(x, y) == Some(true),
        _ => false,
    };
    let nodes_same = adopted_array_equal(source_tree.get("nodes"), source_neutral, after.get("nodes"), after_neutral, false);
    if !accessors_same || !nodes_same {
        return 1;
    }
    match mode {
        1 | 3 => {
            let (old, new) = match (source_tree.get("meshes"), after.get("meshes")) {
                (Some(Value::Array(old)), Some(Value::Array(new))) => (old, new),
                _ => return 1,
            };
            for (old_mesh, new_mesh) in old.iter().zip(new.iter()) {
                match tire_part(old_mesh, source_neutral) {
                    Ok(true) => {}
                    Ok(false) => {
                        if doc::adopted_item_equal(old_mesh, source_neutral, new_mesh, after_neutral, true) != Some(true) {
                            return 1;
                        }
                    }
                    Err(()) => return 1,
                }
            }
            if mode == 3 && !research_free_materials_same(source_tree, after) {
                return 1;
            }
            0
        }
        2 => {
            if !adopted_array_equal(source_tree.get("meshes"), source_neutral, after.get("meshes"), after_neutral, true) {
                return 1;
            }
            if !research_free_materials_same(source_tree, after) {
                return 1;
            }
            0
        }
        _ => 1,
    }
}

/// 元の材質のうち、法線の研究の印（lo4fh6_original_tire_normal_research）が無い物が、作った GLB の同じ位置の材質と
/// 同じか（複合の段の Python の確かめと同じ）。
fn research_free_materials_same(source_tree: &Value, after: &Value) -> bool {
    let old = match source_tree.get("materials") {
        Some(Value::Array(old)) => old,
        _ => return false, // Python の before['materials'] は KeyError
    };
    let new = match after.get("materials") {
        Some(Value::Array(new)) => new,
        _ => return false,
    };
    for (index, material) in old.iter().enumerate() {
        if !matches!(material, Value::Object(_)) {
            return false;
        }
        let extras = match dict_get(material, "extras") {
            Ok(extras) => extras,
            Err(()) => return false,
        };
        let research = extras.and_then(|e| e.get("lo4fh6_original_tire_normal_research")).map(|v| v.truthy()).unwrap_or(false);
        if research {
            continue;
        }
        match new.get(index) {
            Some(other) if py_equal(material, other) == Some(true) => {}
            _ => return false,
        }
    }
    true
}

/// GLB の JSON の 1 つの鍵の値を、Python の json.dumps と同じ形で書く（旧名の提示はしない。materials などに使う）。
/// 鍵が無ければ "null"。戻り値は copy_out と同じ、-1 は扱わない形。
///
/// # Safety
/// data は len バイト、key は key_len バイト、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_section(data: *const u8, len: usize, key: *const u8, key_len: usize, out: *mut u8, cap: usize,
                                         needed: *mut usize) -> i64 {
    if data.is_null() || key.is_null() {
        return -1;
    }
    let input = core::slice::from_raw_parts(data, len);
    let key = match core::str::from_utf8(core::slice::from_raw_parts(key, key_len)) {
        Ok(key) => key,
        Err(_) => return -1,
    };
    let document = match doc::read_glb_document(input) {
        Some(document) => document.0,
        None => return -1,
    };
    let mut text = Vec::new();
    match document.get(key) {
        None => text.extend_from_slice(b"null"),
        Some(value) => {
            if !json::write_compact(&mut text, value, true) {
                return -1;
            }
        }
    }
    copy_out(&text, out, cap, needed)
}

/// glb_delta._views と同じ。出力：[BIN の開始, BIN の長さ, 区画の数 n, 画像の区画の数 m, (開始, 長さ) × n, (開始, 長さ) × m]
/// の i64。BIN が無ければ [0, 0, 0, 0]。戻り値は書いた i64 の数、-1 は扱わない（Python の処理で）、-3 は足りない。
///
/// # Safety
/// data は len バイト、out は cap 個の i64 の領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_views(data: *const u8, len: usize, out: *mut i64, cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    let input = core::slice::from_raw_parts(data, len);
    match views_values(input) {
        Some(values) => write_i64(&values, out, cap, needed),
        None => -1,
    }
}

/// glb_delta._views と同じ値の並び（lo4_glb_views の出力と同じ。差分の部品 glb_delta.rs からも使う。2026-11-23）。
/// 扱わない形（GLB でない・JSON チャンクが無い・区画の値が整数でない）は None。
pub fn views_values(input: &[u8]) -> Option<Vec<i64>> {
    let chunks = glb::chunks(input)?;
    let json_chunk = *chunks.iter().find(|c| c.kind == glb::JSON_CHUNK)?;
    let bin_chunk = match chunks.iter().find(|c| c.kind == glb::BIN_CHUNK) {
        Some(chunk) => *chunk,
        None => return Some(alloc::vec![0i64, 0, 0, 0]),
    };
    let document = json::parse(&input[json_chunk.start..json_chunk.start + json_chunk.length])?;
    let py_int = |value: Option<&Value<'_>>, default: i64| -> Option<i64> {
        match value {
            None => Some(default),
            Some(Value::Int(number)) => Some(*number),
            Some(Value::Bool(flag)) => Some(*flag as i64),
            _ => None,
        }
    };
    let list_or_empty = |key: &str| -> Option<&[Value<'_>]> {
        match document.get(key) {
            None => Some(&[]),
            Some(Value::Array(items)) => Some(items),
            Some(value) if !value.truthy() => Some(&[]),
            Some(_) => None,
        }
    };
    let views_list = match list_or_empty("bufferViews") {
        Some(items) => items,
        None => return None,
    };
    let mut views: Vec<(i64, i64)> = Vec::new();
    let mut by_index: Vec<Option<(i64, i64)>> = alloc::vec![None; views_list.len()];
    for (index, view) in views_list.iter().enumerate() {
        if !matches!(view, Value::Object(_)) {
            return None;
        }
        let buffer = match py_int(view.get("buffer"), 0) {
            Some(buffer) => buffer,
            None => return None,
        };
        if buffer != 0 {
            continue;
        }
        let (start, size) = match (py_int(view.get("byteOffset"), 0), py_int(view.get("byteLength"), 0)) {
            (Some(start), Some(size)) => (start, size),
            _ => return None,
        };
        if size > 0 && start >= 0 && start + size <= bin_chunk.length as i64 {
            views.push((start, size));
            by_index[index] = Some((start, size));
        }
    }
    let mut images: Vec<(i64, i64)> = Vec::new();
    let images_list = match list_or_empty("images") {
        Some(items) => items,
        None => return None,
    };
    for image in images_list.iter() {
        if let Value::Object(_) = image {
            match image.get("bufferView") {
                Some(Value::Int(index)) => {
                    if *index >= 0 && (*index as usize) < by_index.len() {
                        if let Some(region) = by_index[*index as usize] {
                            if !images.contains(&region) {
                                images.push(region);
                            }
                        }
                    }
                }
                Some(Value::Bool(_)) => return None, // isinstance(True, int) は真。扱わない
                _ => {}
            }
        }
    }
    let mut values: Vec<i64> = Vec::with_capacity(4 + 2 * (views.len() + images.len()));
    values.extend_from_slice(&[bin_chunk.start as i64, bin_chunk.length as i64, views.len() as i64, images.len() as i64]);
    for (start, size) in views.iter().chain(images.iter()) {
        values.push(*start);
        values.push(*size);
    }
    Some(values)
}

unsafe fn write_i64(values: &[i64], out: *mut i64, cap: usize, needed: *mut usize) -> i64 {
    if !needed.is_null() {
        *needed = values.len();
    }
    if values.len() > cap || out.is_null() {
        return -3;
    }
    core::ptr::copy_nonoverlapping(values.as_ptr(), out, values.len());
    values.len() as i64
}

/// `_validate_glb_container` と同じ確かめ（通れば true）。document は glb_bytes の JSON を読んだ物と同じ木
/// （書き出した木。読み直さない）。
fn container_ok(glb_bytes: &[u8], document: &Value<'_>) -> bool {
    if glb_bytes.len() < 20 || glb_bytes.len() % 4 != 0 || &glb_bytes[..4] != b"glTF" || u32_at(glb_bytes, 4) != Some(2)
        || u32_at(glb_bytes, 8) != Some(glb_bytes.len() as u32)
    {
        return false;
    }
    let mut cursor = 12usize;
    let mut chunks: Vec<(&[u8], &[u8])> = Vec::new();
    while cursor < glb_bytes.len() {
        if cursor + 8 > glb_bytes.len() {
            return false;
        }
        let length = match u32_at(glb_bytes, cursor) {
            Some(length) => length as usize,
            None => return false,
        };
        let kind = &glb_bytes[cursor + 4..cursor + 8];
        cursor += 8;
        if length % 4 != 0 || cursor + length > glb_bytes.len() {
            return false;
        }
        chunks.push((kind, &glb_bytes[cursor..cursor + length]));
        cursor += length;
    }
    if chunks.is_empty() || chunks[0].0 != b"JSON" || chunks.len() > 2 {
        return false;
    }
    if chunks.len() == 2 && chunks[1].0 != b"BIN\0" {
        return false;
    }
    if core::str::from_utf8(chunks[0].1).is_err() {
        return false;
    }
    if !matches!(document, Value::Object(_)) {
        return false;
    }
    match document.get("asset") {
        Some(asset @ Value::Object(_)) => {
            if !matches!(asset.get("version"), Some(Value::Str(text)) if text.as_str() == "2.0") {
                return false;
            }
        }
        _ => return false,
    }
    let buffers = match document.get("buffers") {
        None => &[][..],
        Some(Value::Array(items)) => &items[..],
        Some(_) => return false,
    };
    if buffers.len() != if chunks.len() == 2 { 1 } else { 0 } {
        return false;
    }
    if let Some(first) = buffers.first() {
        let bin = chunks[1].1;
        match first.get("byteLength") {
            Some(Value::Int(length)) if matches!(first, Value::Object(_)) => {
                if *length < 0 || *length as usize > bin.len() || bin.len() as i64 - *length > 3 {
                    return false;
                }
            }
            _ => return false,
        }
    }
    true
}

/// 変換の後の書き換え（_functional_static_preview_glb の後半）と _validate_glb_container。
/// params（JSON）：{"mesh_count":整数,"source_paint_count":整数,"loose":真偽,"topology":null か
/// {"eligible":真偽,"instances":値}}。Python が前半の確かめ（証拠の数）をしてから呼ぶ。
/// 戻り値は作った GLB の入れ物（lo4_buffer_take で受け取り、lo4_buffer_free で捨てる。len に長さ）、null は扱わない。
///
/// # Safety
/// glb・params はそれぞれの長さの読める領域、len は 1 つの usize の領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_functional_preview(glb_data: *const u8, glb_len: usize, params: *const u8, params_len: usize,
                                                    len: *mut usize) -> *mut glb::Buffer {
    if glb_data.is_null() || params.is_null() {
        return core::ptr::null_mut();
    }
    let input = core::slice::from_raw_parts(glb_data, glb_len);
    let params = match json::parse(core::slice::from_raw_parts(params, params_len)) {
        Some(params) => params,
        None => return core::ptr::null_mut(),
    };
    match functional_preview(input, &params) {
        Some(output) => glb::into_buffer(output, len),
        None => core::ptr::null_mut(),
    }
}

fn functional_preview(glb_bytes: &[u8], params: &Value<'_>) -> Option<Vec<u8>> {
    if glb_bytes.len() < 28 || &glb_bytes[..4] != b"glTF" || u32_at(glb_bytes, 8)? as usize != glb_bytes.len() {
        return None;
    }
    let json_len = u32_at(glb_bytes, 12)? as usize;
    if &glb_bytes[16..20] != b"JSON" || 20 + json_len + 8 > glb_bytes.len() {
        return None;
    }
    let mut document = json::parse(&glb_bytes[20..20 + json_len])?;
    if !matches!(document, Value::Object(_)) {
        return None;
    }
    let mesh_count = exact_int(params.get("mesh_count"))?;
    let paint_count = exact_int(params.get("source_paint_count"))?;
    let loose = params.get("loose")?.is_true();
    match (document.get("scenes"), document.get("meshes")) {
        (Some(Value::Array(scenes)), Some(Value::Array(meshes))) if scenes.len() == 1 && meshes.len() as i64 == mesh_count => {}
        _ => return None,
    }
    if loose {
        let meshes = document.get("meshes")?.as_array()?;
        let all = meshes.iter().all(|mesh| {
            matches!(mesh, Value::Object(_))
                && matches!(mesh.get("extras"), Some(Value::Object(_)))
                && mesh.get("extras").and_then(|e| e.get("lo4fh6_original_loose_modelbin_verified")).map(|v| v.is_true()).unwrap_or(false)
        });
        if !all {
            return None;
        }
    }
    {
        let scenes = document.get_mut("scenes")?.as_array_mut()?;
        let scene = &mut scenes[0];
        if !matches!(scene, Value::Object(_)) {
            return None;
        }
        let extras = scene.get_mut("extras")?;
        if !matches!(extras, Value::Object(_)) {
            return None;
        }
        if !extras.get("lo4fh6_research_only").map(|v| v.truthy()).unwrap_or(false) || !extras.get("lo4fh6_release_approval")?.is_false() {
            return None;
        }
        extras.remove("lo4fh6_research_only")?;
        let set = |extras: &mut Value<'_>, key: &'static str, value: Value<'static>| extras.set(Str::Raw(key), value);
        set(extras, "lo4fh6_static_preview_source_verified", Value::Bool(true));
        set(extras, "lo4fh6_original_paint_surface_mesh_count", Value::Int(paint_count));
        set(extras, "lo4fh6_paint_livery_supported", Value::Bool(paint_count != 0));
        set(
            extras,
            "lo4fh6_paint_capability",
            Value::Str(Str::Raw(if paint_count != 0 {
                "SOURCE_PAINT_SURFACE_PRESENT__XBOX_UNVERIFIED"
            } else {
                "NO_SOURCE_PAINT_SURFACE__LIVERY_APPLICATION_UNSUPPORTED"
            })),
        );
        if let Some(topology @ Value::Object(_)) = params.get("topology") {
            let eligible = match topology.get("eligible") {
                Some(Value::Bool(flag)) => *flag,
                _ => return None,
            };
            // 原本の WheelStyle の数は整数だけを扱う（ほかの値は Python の処理で書く）
            let instances = exact_int(topology.get("instances"))?;
            set(extras, "lo4fh6_standard_four_corner_feow_eligible", Value::Bool(eligible));
            set(extras, "lo4fh6_original_wheelstyle_instance_count", Value::Int(instances));
        }
        set(
            extras,
            "lo4fh6_static_preview_scope",
            Value::Str(Str::Raw(if loose {
                "ORIGINAL_MODELBIN_LOOSE_OVERLAY__VIEWER_FUNCTIONAL_CANDIDATE"
            } else {
                "ORIGINAL_STOCK_STATIC__VIEWER_FUNCTIONAL_CANDIDATE"
            })),
        );
        if loose {
            set(extras, "lo4fh6_loose_entry_source_verified", Value::Bool(true));
        }
        set(extras, "lo4fh6_release_approval", Value::Bool(false));
        set(extras, "lo4fh6_xbox_visual_approval", Value::Bool(false));
    }
    let asset = document.get_mut("asset")?;
    if !matches!(asset, Value::Object(_)) {
        return None;
    }
    asset.set(Str::Raw("generator"), Value::Str(Str::Raw("LO4FH6 firstparty original-static functional Viewer candidate")));
    let mut encoded = glb::dump(&document, false)?;
    while encoded.len() % 4 != 0 {
        encoded.push(b' ');
    }
    let source_bin = &glb_bytes[20 + json_len..];
    let total = 20 + encoded.len() + source_bin.len();
    let mut output = Vec::with_capacity(total);
    output.extend_from_slice(b"glTF");
    output.extend_from_slice(&2u32.to_le_bytes());
    output.extend_from_slice(&(total as u32).to_le_bytes());
    output.extend_from_slice(&(encoded.len() as u32).to_le_bytes());
    output.extend_from_slice(b"JSON");
    output.extend_from_slice(&encoded);
    output.extend_from_slice(source_bin);
    if !container_ok(&output, &document) {
        return None;
    }
    Some(output)
}
