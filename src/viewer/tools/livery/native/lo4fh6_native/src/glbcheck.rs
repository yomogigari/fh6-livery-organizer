//! 車体の GLB の検査（部品の版 6、2026-11-22）。
//!
//! tools/livery/portable_mesh_converter.py の `_glb_payloads`（入れ物）・`adopt_firstparty_chassis_metadata`（旧名の
//! 提示）・`validate_product_chassis_glb_provenance`（製品の受け入れ）・`_validate_local_chassis_glb`（幾何と面の
//! 決まり）を、同じ判定・同じ順で行う。
//!
//! 「通った」（0）を返すのは、Python の処理が同じ 7 つの数を返して通るときだけ。それ以外（不正な形・Python なら
//! 例外になる形・少しでも想定外の型）は 0 以外を返し、呼び出し側が Python の処理で検査し直す（例外とその文言は
//! Python の処理が出す）。

use alloc::vec::Vec;

use crate::glb::u32_at;
use crate::json::{self, py_equal, Value};

pub const SCOPE_STOCK: &str = "ORIGINAL_STOCK_STATIC__VIEWER_FUNCTIONAL_CANDIDATE";
pub const SCOPE_LOOSE: &str = "ORIGINAL_MODELBIN_LOOSE_OVERLAY__VIEWER_FUNCTIONAL_CANDIDATE";
const FIRSTPARTY_FORMAT: &str = "lo4fh6_source_chassis_scene_v1";
const META_FIELDS: [&str; 17] = [
    "role", "source_entry", "source_mesh_name", "material_name", "part_type", "instance_identity", "stock_part",
    "part_option_ids", "draw_groups", "allowed_sides", "projection_sides", "material_binding_hash", "part_options",
    "base_visible", "source_wheel_name", "game_fit", "body_kit_overlay",
];

/// 不合格・扱わない（Python の処理に任せる）。
pub struct Fail;
pub type Check<T> = Result<T, Fail>;

#[inline]
fn fail<T>() -> Check<T> {
    Err(Fail)
}

/// `_firstparty_serialized_suffix`：旧名（lo4_*）と対になる名前か。
pub fn serialized_suffix(suffix: &str) -> bool {
    META_FIELDS.contains(&suffix) || suffix.starts_with("wheel_") || suffix.starts_with("tire_")
}

/// `_firstparty_is_neutral`：scenes のどれかの extras.lo4fh6_format が第一者の形か。
pub fn firstparty_neutral(document: &Value<'_>) -> Check<bool> {
    match document.get("scenes") {
        None => Ok(false),
        Some(Value::Array(scenes)) => Ok(scenes.iter().any(|scene| {
            matches!(scene.get("extras"), Some(Value::Object(_)))
                && scene.get("extras").and_then(|extras| extras.get("lo4fh6_format")).and_then(|v| v.as_str())
                    == Some(FIRSTPARTY_FORMAT)
        })),
        _ => fail(), // 配列でない scenes を Python は鍵などとして回す。扱わない
    }
}

/// 旧名の提示（adopt）を考えた extras の読み。`lo4_<suffix>` を読むとき、第一者の GLB なら `lo4fh6_<suffix>` の値。
pub struct Adopted {
    pub neutral: bool,
}

impl Adopted {
    /// `extras.get("lo4_" + suffix)`（adopt の後）。
    pub fn get<'v, 'a>(&self, extras: &'v Value<'a>, suffix: &str) -> Option<&'v Value<'a>> {
        let items = extras.as_object()?;
        if self.neutral && serialized_suffix(suffix) {
            if let Some((_, value)) = items.iter().find(|(name, _)| has_prefix_suffix(name.as_str(), "lo4fh6_", suffix)) {
                return Some(value);
            }
        }
        items.iter().find(|(name, _)| has_prefix_suffix(name.as_str(), "lo4_", suffix)).map(|(_, value)| value)
    }
}

#[inline]
fn has_prefix_suffix(name: &str, prefix: &str, suffix: &str) -> bool {
    name.len() == prefix.len() + suffix.len() && name.starts_with(prefix) && name.ends_with(suffix)
}

/// adopt で例外になる（同じ旧名が別の値で既にある）extras が無いかを、全部の記録で確かめる。
pub fn adopt_conflicts(document: &Value<'_>) -> Check<()> {
    let check = |extras: &Value<'_>| -> Check<()> {
        let items = match extras.as_object() {
            Some(items) => items,
            None => return Ok(()),
        };
        for (name, value) in items.iter() {
            let name = name.as_str();
            if let Some(suffix) = name.strip_prefix("lo4fh6_") {
                if serialized_suffix(suffix) {
                    if let Some((_, legacy)) = items.iter().find(|(other, _)| has_prefix_suffix(other.as_str(), "lo4_", suffix)) {
                        if py_equal(legacy, value) != Some(true) {
                            return fail();
                        }
                    }
                }
            }
        }
        Ok(())
    };
    for section in ["scenes", "nodes", "meshes"] {
        let items = match document.get(section) {
            None => continue,
            Some(Value::Array(items)) => items,
            Some(_) => return fail(),
        };
        for item in items.iter() {
            if let Some(extras @ Value::Object(_)) = item.get("extras") {
                check(extras)?;
            }
            if section == "meshes" {
                if let Value::Object(_) = item {
                    match item.get("primitives") {
                        None => {}
                        Some(Value::Array(primitives)) => {
                            for primitive in primitives.iter() {
                                if let Some(extras @ Value::Object(_)) = primitive.get("extras") {
                                    check(extras)?;
                                }
                            }
                        }
                        Some(_) => return fail(),
                    }
                }
            }
        }
    }
    Ok(())
}

/// GLB の入れ物を読む（`_glb_payloads` と同じ判定）。JSON の値と BIN のバイト列。
pub fn payloads(data: &[u8]) -> Check<(Value<'_>, &[u8])> {
    let ((json_start, json_len), (bin_start, bin_len)) = payload_ranges(data)?;
    let parsed = json::parse(&data[json_start..json_start + json_len]).ok_or(Fail)?;
    if !matches!(parsed, Value::Object(_)) {
        return fail();
    }
    Ok((parsed, &data[bin_start..bin_start + bin_len]))
}

/// `_glb_payloads` と同じ入れ物の検査をし、JSON（末尾の NUL・空白を除いた範囲）と BIN の範囲を返す。
pub fn payload_ranges(data: &[u8]) -> Check<((usize, usize), (usize, usize))> {
    if data.len() < 20 || &data[..4] != b"glTF" || u32_at(data, 4) != Some(2) || u32_at(data, 8) != Some(data.len() as u32) {
        return fail();
    }
    if data.len() > u32::MAX as usize {
        return fail();
    }
    let mut cursor = 12usize;
    let mut document: Option<(usize, usize)> = None;
    let mut binary: Option<(usize, usize)> = None;
    while cursor + 8 <= data.len() {
        let length = u32_at(data, cursor).ok_or(Fail)? as usize;
        let kind = u32_at(data, cursor + 4).ok_or(Fail)?;
        cursor += 8;
        if length % 4 != 0 || cursor + length > data.len() {
            return fail();
        }
        let start = cursor;
        let payload = &data[cursor..cursor + length];
        cursor += length;
        if kind == crate::glb::JSON_CHUNK {
            if document.is_some() {
                return fail();
            }
            let mut end = payload.len();
            while end > 0 && matches!(payload[end - 1], 0 | b' ' | b'\t' | b'\r' | b'\n') {
                end -= 1;
            }
            document = Some((start, end));
        } else if kind == crate::glb::BIN_CHUNK {
            if binary.is_some() {
                return fail();
            }
            binary = Some((start, length));
        }
    }
    if cursor != data.len() {
        return fail();
    }
    match (document, binary) {
        (Some(document), Some(binary)) => Ok((document, binary)),
        _ => fail(),
    }
}

/// Python の `str(x or "")`：文字列か偽の値だけを扱う（ほかの型は str() の結果が Python の表し方になるので扱わない）。
fn str_or_empty<'v>(value: Option<&'v Value<'_>>) -> Check<&'v str> {
    match value {
        None => Ok(""),
        Some(Value::Str(text)) => Ok(text.as_str()),
        Some(other) if !other.truthy() => match other {
            // 偽の値の str() は "" ではない物がある（0 → "0"）。`x or ""` なので偽なら ""
            _ => Ok(""),
        },
        Some(_) => fail(),
    }
}

/// `(document.get(key) or {})` を辞書として読む（偽の値は空の辞書、辞書でない真の値は扱わない）。
fn dict_or_empty<'v, 'a>(value: Option<&'v Value<'a>>) -> Check<Option<&'v Value<'a>>> {
    match value {
        None => Ok(None),
        Some(object @ Value::Object(_)) => Ok(Some(object)),
        Some(other) if !other.truthy() => Ok(None),
        Some(_) => fail(),
    }
}

/// Python の `int(x)`（整数・真偽値・整数の小数だけ。文字列などは扱わない）。
fn py_int(value: &Value<'_>) -> Check<i64> {
    match value {
        Value::Int(number) => Ok(*number),
        Value::Bool(flag) => Ok(*flag as i64),
        Value::Float(number) => {
            if !number.is_finite() || number.abs() >= 9.0e15 {
                return fail();
            }
            Ok(*number as i64) // 0 の方へ切り捨て（Python の int(float) と同じ）
        }
        _ => fail(),
    }
}

/// `int(x or default)`。
fn py_int_or(value: Option<&Value<'_>>, default: i64) -> Check<i64> {
    match value {
        None => Ok(default),
        Some(value) if !value.truthy() => Ok(default),
        Some(value) => py_int(value),
    }
}

/// `_array_index`：真偽値でない整数で、0 以上・長さ未満。
fn array_index(value: Option<&Value<'_>>, len: usize) -> Check<usize> {
    match value {
        Some(Value::Int(number)) if *number >= 0 && (*number as u64) < len as u64 => Ok(*number as usize),
        _ => fail(),
    }
}

fn array<'v, 'a>(document: &'v Value<'a>, key: &str) -> Check<&'v Vec<Value<'a>>> {
    match document.get(key) {
        Some(Value::Array(items)) => Ok(items),
        _ => fail(),
    }
}

fn is_true(value: Option<&Value<'_>>) -> bool {
    matches!(value, Some(Value::Bool(true)))
}

fn is_false(value: Option<&Value<'_>>) -> bool {
    matches!(value, Some(Value::Bool(false)))
}

fn str_eq(value: Option<&Value<'_>>, text: &str) -> bool {
    matches!(value, Some(Value::Str(s)) if s.as_str() == text)
}

/// `value in {SCOPE_STOCK, SCOPE_LOOSE}`（ハッシュできない値は Python で例外になるので扱わない）。
fn in_scopes(value: Option<&Value<'_>>) -> Check<bool> {
    match value {
        Some(Value::Array(_)) | Some(Value::Object(_)) => fail(),
        _ => Ok(str_eq(value, SCOPE_STOCK) || str_eq(value, SCOPE_LOOSE)),
    }
}

fn extras_dict<'v, 'a>(item: &'v Value<'a>) -> Check<Option<&'v Value<'a>>> {
    // `item.get("extras")` が None なら {}、辞書でなければ不正
    match item.get("extras") {
        None | Some(Value::Null) => Ok(None),
        Some(extras @ Value::Object(_)) => Ok(Some(extras)),
        Some(_) => fail(),
    }
}

/// `validate_product_chassis_glb_provenance`。
fn product_provenance(document: &Value<'_>) -> Check<()> {
    let asset = match document.get("asset") {
        Some(asset @ Value::Object(_)) => asset,
        _ => return fail(),
    };
    let generator = str_or_empty(asset.get("generator"))?;
    let is_firstparty = generator.starts_with("LO4FH6 firstparty");
    let scenes = match document.get("scenes") {
        Some(Value::Array(scenes)) => scenes,
        _ => return fail(),
    };
    let mut seen_explicit_acceptance = false;
    let mut source_static_preview = false;
    for scene in scenes.iter() {
        if !matches!(scene, Value::Object(_)) {
            return fail();
        }
        let extras = extras_dict(scene)?;
        let get = |key: &str| extras.and_then(|e| e.get(key));
        let scope = get("lo4fh6_static_preview_scope");
        let source_static = is_firstparty
            && is_true(get("lo4fh6_static_preview_source_verified"))
            && in_scopes(scope)?
            && (!str_eq(scope, SCOPE_LOOSE) || is_true(get("lo4fh6_loose_entry_source_verified")))
            && is_false(get("lo4fh6_release_approval"))
            && is_false(get("lo4fh6_xbox_visual_approval"))
            && get("lo4fh6_research_only").is_none();
        if get("lo4fh6_research_only").is_some() || (is_false(get("lo4fh6_release_approval")) && !source_static) {
            return fail();
        }
        source_static_preview |= source_static;
        seen_explicit_acceptance |= is_true(get("lo4fh6_release_approval")) || source_static;
    }
    if is_firstparty && !seen_explicit_acceptance {
        return fail();
    }
    const RESEARCH_FLAGS: [&str; 5] = [
        "lo4fh6_not_game_runtime_appearance",
        "lo4fh6_nonroot_attachment_unverified",
        "lo4fh6_original_material_shader_gpu_unverified",
        "lo4fh6_original_wheel_fitment_unverified",
        "lo4fh6_shader_role_trial_unapproved",
    ];
    let loose_scene = scenes.iter().any(|scene| {
        matches!(scene, Value::Object(_))
            && matches!(scene.get("extras"), Some(Value::Object(_)))
            && str_eq(scene.get("extras").and_then(|e| e.get("lo4fh6_static_preview_scope")), SCOPE_LOOSE)
    });
    for category in ["nodes", "meshes"] {
        let items = match document.get(category) {
            Some(Value::Array(items)) => items,
            _ => return fail(),
        };
        for item in items.iter() {
            if !matches!(item, Value::Object(_)) {
                continue; // 後の幾何の検査で拒む
            }
            let extras = extras_dict(item)?;
            let get = |key: &str| extras.and_then(|e| e.get(key));
            let disallowed: &[&str] = if source_static_preview {
                if !is_true(get("lo4fh6_source_static_instance_verified")) && !is_true(get("lo4fh6_lo4_static_instance_verified")) {
                    return fail();
                }
                if loose_scene && !is_true(get("lo4fh6_original_loose_modelbin_verified")) {
                    return fail();
                }
                &RESEARCH_FLAGS[4..]
            } else {
                &RESEARCH_FLAGS
            };
            if disallowed.iter().any(|flag| is_true(get(flag))) {
                return fail();
            }
        }
    }
    Ok(())
}

const ROLE_NAMES: [&str; 5] = ["paint", "glass", "hidden", "dark", "trim"];

fn component_bytes(kind: i64) -> Check<usize> {
    match kind {
        5120 | 5121 => Ok(1),
        5122 | 5123 => Ok(2),
        5125 => Ok(4),
        5126 => Ok(4),
        _ => fail(),
    }
}

/// glb_quantize.accepted_component：法線（normal）・UV3 の accessor の componentType と normalized が受ける形か
/// （小数は正規化なし、詰めた整数は正規化あり。2026-11-28 の KHR_mesh_quantization）。
fn accepted_component(accessor: &Value<'_>, normal: bool) -> Check<bool> {
    let component = py_int_or(accessor.get("componentType"), 0)?;
    let normalized = accessor.get("normalized");
    Ok(match component {
        5126 => matches!(normalized, None | Some(Value::Null) | Some(Value::Bool(false)) | Some(Value::Int(0)))
            || matches!(normalized, Some(Value::Float(v)) if *v == 0.0),
        5120 | 5122 => is_true(normalized),
        5121 | 5123 => !normal && is_true(normalized),
        _ => false,
    })
}

/// glb_quantize.accepted_component(位置, POSITION_COMPONENTS)：小数は正規化なし、詰めた 16 ビットの符号付き整数は
/// 正規化あり（2026-11-28）。
fn accepted_position(accessor: &Value<'_>) -> Check<bool> {
    let component = py_int_or(accessor.get("componentType"), 0)?;
    let normalized = accessor.get("normalized");
    Ok(match component {
        5126 => matches!(normalized, None | Some(Value::Null) | Some(Value::Bool(false)) | Some(Value::Int(0)))
            || matches!(normalized, Some(Value::Float(v)) if *v == 0.0),
        5122 => is_true(normalized),
        _ => false,
    })
}

fn component_count(kind: &Value<'_>) -> Check<usize> {
    match kind.as_str() {
        Some("SCALAR") => Ok(1),
        Some("VEC2") => Ok(2),
        Some("VEC3") => Ok(3),
        Some("VEC4") => Ok(4),
        _ => fail(),
    }
}

/// `_validate_accessor`。accessor の辞書を返す。
fn validate_accessor<'v, 'a>(document: &'v Value<'a>, binary: &[u8], index: Option<&Value<'_>>) -> Check<&'v Value<'a>> {
    let accessors = array(document, "accessors")?;
    let views = array(document, "bufferViews")?;
    let accessor = &accessors[array_index(index, accessors.len())?];
    if !matches!(accessor, Value::Object(_)) {
        return fail();
    }
    let view = &views[array_index(accessor.get("bufferView"), views.len())?];
    if !matches!(view, Value::Object(_)) {
        return fail();
    }
    let component_size = component_bytes(py_int(accessor.get("componentType").ok_or(Fail)?)?)? as i64;
    let components = component_count(accessor.get("type").ok_or(Fail)?)? as i64;
    let count = py_int(accessor.get("count").ok_or(Fail)?)?;
    let view_offset = py_int_or(view.get("byteOffset"), 0)?;
    let view_length = py_int(view.get("byteLength").ok_or(Fail)?)?;
    let accessor_offset = py_int_or(accessor.get("byteOffset"), 0)?;
    let stride = py_int_or(view.get("byteStride"), component_size * components)?;
    const LIMIT: i64 = 1 << 40;
    if [count, view_offset, view_length, accessor_offset, stride].iter().any(|v| v.abs() > LIMIT) {
        return fail();
    }
    let required = accessor_offset + if count != 0 { (count - 1) * stride } else { 0 } + component_size * components;
    if py_int_or(view.get("buffer"), 0)? != 0
        || count <= 0
        || view_offset < 0
        || view_length <= 0
        || accessor_offset < 0
        || stride < component_size * components
        || required > view_length
        || view_offset + view_length > binary.len() as i64
    {
        return fail();
    }
    for key in ["min", "max"] {
        match accessor.get(key) {
            None | Some(Value::Null) => {}
            Some(Value::Array(values)) => {
                if values.len() as i64 != components {
                    return fail();
                }
                for value in values.iter() {
                    match value {
                        Value::Int(_) | Value::Bool(_) => {}
                        Value::Float(number) if number.is_finite() => {}
                        _ => return fail(),
                    }
                }
            }
            Some(_) => return fail(),
        }
    }
    Ok(accessor)
}

/// `_actual_index_max`（番号は 16・32 ビットだけ。呼ぶ前に型を確かめてある）。
fn actual_index_max(document: &Value<'_>, binary: &[u8], index: Option<&Value<'_>>) -> Check<i64> {
    let accessors = array(document, "accessors")?;
    let views = array(document, "bufferViews")?;
    let accessor = &accessors[array_index(index, accessors.len())?];
    let view = &views[array_index(accessor.get("bufferView"), views.len())?];
    let component_type = py_int(accessor.get("componentType").ok_or(Fail)?)?;
    let count = py_int(accessor.get("count").ok_or(Fail)?)?;
    let component_size = component_bytes(component_type)? as i64;
    let stride = py_int_or(view.get("byteStride"), component_size)?;
    let start = py_int_or(view.get("byteOffset"), 0)? + py_int_or(accessor.get("byteOffset"), 0)?;
    if !(component_type == 5123 || component_type == 5125) || count <= 0 || start < 0 || stride <= 0 {
        return fail();
    }
    let read = |at: i64| -> Check<i64> {
        let at = at as usize;
        if component_type == 5123 {
            let bytes = binary.get(at..at + 2).ok_or(Fail)?;
            Ok(u16::from_le_bytes([bytes[0], bytes[1]]) as i64)
        } else {
            Ok(u32_at(binary, at).ok_or(Fail)? as i64)
        }
    };
    let step = if stride == component_size { component_size } else { stride };
    let mut maximum = -1i64;
    for offset in 0..count {
        let value = read(start + offset * step)?;
        if value > maximum {
            maximum = value;
        }
    }
    Ok(maximum)
}

/// 側面の宣言（`lo4_allowed_sides`・`lo4_projection_sides`）を 0〜0x7FF の整数にする。None は宣言なし。
fn side_declaration(value: Option<&Value<'_>>) -> Check<Option<i64>> {
    let number = match value {
        None | Some(Value::Null) => return Ok(None),
        Some(Value::Int(number)) => *number,
        Some(Value::Float(number)) => {
            if !number.is_finite() || number.abs() > 1.0e9 || (*number as i64) as f64 != *number {
                return fail();
            }
            *number as i64
        }
        Some(_) => return fail(),
    };
    if !(0..=0x7FF).contains(&number) {
        return fail();
    }
    Ok(Some(number))
}

/// 検査の結果（`_validate_local_chassis_glb` の戻り値の 7 つの数）。
#[repr(C)]
#[derive(Default)]
pub struct ChassisCounts {
    pub mesh_count: i64,
    pub paint_meshes: i64,
    pub glass_meshes: i64,
    pub triangle_count: i64,
    pub direct_uv3_meshes: i64,
    pub projected_livery_meshes: i64,
    pub part_option_count: i64,
}

/// `_validate_local_chassis_glb` の本体。scope：0 なし、1 SCOPE_STOCK、2 SCOPE_LOOSE、それ以外は不正。
pub fn validate_chassis(document: &Value<'_>, binary: &[u8], require_product_accepted: bool, scope: i32) -> Check<ChassisCounts> {
    let adopted = Adopted { neutral: firstparty_neutral(document)? };
    if adopted.neutral {
        adopt_conflicts(document)?;
    }
    if require_product_accepted {
        product_provenance(document)?;
    }
    let asset = dict_or_empty(document.get("asset"))?;
    if scope != 0 {
        let required = match scope {
            1 => SCOPE_STOCK,
            2 => SCOPE_LOOSE,
            _ => return fail(),
        };
        if !require_product_accepted {
            return fail();
        }
        let generator = str_or_empty(asset.and_then(|a| a.get("generator")))?;
        if !generator.starts_with("LO4FH6 firstparty original-static functional Viewer candidate") {
            return fail();
        }
        let scenes = match document.get("scenes") {
            Some(Value::Array(scenes)) if scenes.len() == 1 => scenes,
            _ => return fail(),
        };
        let extras = match scenes[0].get("extras") {
            Some(extras @ Value::Object(_)) if matches!(scenes[0], Value::Object(_)) => extras,
            _ => return fail(),
        };
        if !is_true(extras.get("lo4fh6_static_preview_source_verified")) || !str_eq(extras.get("lo4fh6_static_preview_scope"), required) {
            return fail();
        }
    }
    if str_or_empty(asset.and_then(|a| a.get("version")))? != "2.0" {
        return fail();
    }
    let buffers = array(document, "buffers")?;
    let first = buffers.first().ok_or(Fail)?;
    if !matches!(first, Value::Object(_)) {
        return fail();
    }
    let declared = py_int(first.get("byteLength").ok_or(Fail)?)?;
    if buffers.len() != 1 || declared < 0 || declared > binary.len() as i64 {
        return fail();
    }
    let nodes = array(document, "nodes")?;
    let meshes = array(document, "meshes")?;
    let scenes = array(document, "scenes")?;
    let mut option_keys: Vec<(&str, i64)> = Vec::new();
    if !scenes.is_empty() {
        let scene_index = match document.get("scene") {
            None => 0,
            value => array_index(value, scenes.len())?,
        };
        let scene = &scenes[scene_index];
        if !matches!(scene, Value::Object(_)) {
            return fail();
        }
        let scene_extras = dict_or_empty(scene.get("extras"))?;
        let raw_options = scene_extras.and_then(|extras| adopted.get(extras, "part_options"));
        match raw_options {
            None => {}
            Some(value) if !value.truthy() => {}
            Some(Value::Array(options)) => {
                for option in options.iter() {
                    if !matches!(option, Value::Object(_)) {
                        return fail();
                    }
                }
                for option in options.iter() {
                    let part_name = match option.get("part_type") {
                        Some(Value::Str(text)) => text.as_str().trim_matches(py_whitespace),
                        _ => return fail(),
                    };
                    let part_type = py_int(option.get("part_type_value").ok_or(Fail)?)?;
                    let option_id = py_int(option.get("id").ok_or(Fail)?)?;
                    let level = py_int(option.get("level").ok_or(Fail)?)?;
                    if part_name.is_empty() || part_type < 0 || level < 0 || option_keys.iter().any(|k| k.0 == part_name && k.1 == option_id) {
                        return fail();
                    }
                    option_keys.push((part_name, option_id));
                }
            }
            Some(_) => return fail(),
        }
    }
    let mut source_static_preview = false;
    let mut overlay_source_preview = false;
    for scene in scenes.iter() {
        if let (Value::Object(_), Some(extras @ Value::Object(_))) = (scene, scene.get("extras")) {
            let scope_value = extras.get("lo4fh6_static_preview_scope");
            if is_true(extras.get("lo4fh6_static_preview_source_verified")) && in_scopes(scope_value)? {
                source_static_preview = true;
            }
            if str_eq(scope_value, SCOPE_LOOSE) && is_true(extras.get("lo4fh6_loose_entry_source_verified")) {
                overlay_source_preview = true;
            }
        }
    }
    // ノードの役割・側面の宣言（同じメッシュを指すノードが複数あれば後の物）
    let mut node_role: Vec<Option<&str>> = alloc::vec![None; meshes.len()];
    let mut node_allowed: Vec<Option<&Value<'_>>> = alloc::vec![None; meshes.len()];
    let mut node_projection: Vec<Option<&Value<'_>>> = alloc::vec![None; meshes.len()];
    for node in nodes.iter() {
        if !matches!(node, Value::Object(_)) || node.get("mesh").is_none() {
            continue;
        }
        let extras = dict_or_empty(node.get("extras"))?;
        let role = str_or_empty(extras.and_then(|e| adopted.get(e, "role")))?;
        let mesh_index = array_index(node.get("mesh"), meshes.len())?;
        node_role[mesh_index] = Some(role);
        if let Some(extras) = extras {
            if let Some(value) = adopted.get(extras, "allowed_sides") {
                node_allowed[mesh_index] = Some(value);
            }
            if let Some(value) = adopted.get(extras, "projection_sides") {
                node_projection[mesh_index] = Some(value);
            }
        }
    }
    let generator = str_or_empty(asset.and_then(|a| a.get("generator")))?;
    let research_scene = scenes.iter().any(|scene| {
        matches!(scene, Value::Object(_))
            && matches!(scene.get("extras"), Some(Value::Object(_)))
            && is_false(scene.get("extras").and_then(|e| e.get("lo4fh6_release_approval")))
            && scene.get("extras").and_then(|e| e.get("lo4fh6_research_only")).map(|v| v.truthy()).unwrap_or(false)
    });
    let mut counts = ChassisCounts { mesh_count: meshes.len() as i64, ..Default::default() };
    for (index, mesh) in meshes.iter().enumerate() {
        if !matches!(mesh, Value::Object(_)) {
            return fail();
        }
        let extras = dict_or_empty(mesh.get("extras"))?;
        let get = |suffix: &str| extras.and_then(|e| adopted.get(e, suffix));
        // role = str(extras.get("lo4_role") or roles.get(index) or "")
        let own_role = get("role");
        let role: &str = match own_role {
            Some(Value::Str(text)) if !text.as_str().is_empty() => text.as_str(),
            Some(value) if value.truthy() => return fail(),
            _ => node_role[index].unwrap_or(""),
        };
        if !ROLE_NAMES.contains(&role) {
            return fail();
        }
        // extras.get("lo4_allowed_sides", allowed_sides.get(index))：鍵があれば値が None でもその値
        let has_key = |suffix: &str| -> bool { extras.map(|e| adopted.get(e, suffix).is_some()).unwrap_or(false) };
        let raw_allowed = if has_key("allowed_sides") { get("allowed_sides") } else { node_allowed[index] };
        let raw_projection = if has_key("projection_sides") { get("projection_sides") } else { node_projection[index] };
        let part_type = str_or_empty(get("part_type"))?.trim_matches(py_whitespace);
        match get("part_option_ids") {
            // 偽の値（None・[]・0・""・{}）は `or []` で空の一覧になる
            None => {}
            Some(value) if !value.truthy() => {}
            Some(Value::Array(ids)) => {
                for id in ids.iter() {
                    if !matches!(id, Value::Int(_)) {
                        return fail();
                    }
                }
                if part_type.is_empty() {
                    return fail();
                }
                for id in ids.iter() {
                    let id = id.as_exact_int().ok_or(Fail)?;
                    if !option_keys.iter().any(|k| k.0 == part_type && k.1 == id) {
                        return fail();
                    }
                }
            }
            Some(_) => return fail(),
        }
        let declared_allowed = side_declaration(raw_allowed)?;
        let declared_projection = side_declaration(raw_projection)?;
        let primitives = match mesh.get("primitives") {
            Some(Value::Array(items)) if !items.is_empty() => items,
            _ => return fail(),
        };
        let mut has_uv3 = false;
        for primitive in primitives.iter() {
            if !matches!(primitive, Value::Object(_)) {
                return fail();
            }
            let mode = match primitive.get("mode") {
                None => 4,
                Some(value) => py_int(value)?,
            };
            if mode != 4 {
                return fail();
            }
            let attributes = match dict_or_empty(primitive.get("attributes"))? {
                Some(attributes) => attributes,
                None => return fail(),
            };
            let position_ref = attributes.get("POSITION");
            let normal_ref = attributes.get("NORMAL");
            let indices_ref = match primitive.get("indices") {
                None | Some(Value::Null) => return fail(),
                value => value,
            };
            if position_ref.is_none() || normal_ref.is_none() {
                return fail();
            }
            let position = validate_accessor(document, binary, position_ref)?;
            let normal = validate_accessor(document, binary, normal_ref)?;
            let indices = validate_accessor(document, binary, indices_ref)?;
            let type_is = |accessor: &Value<'_>, kind: &str| str_eq(accessor.get("type"), kind);
            let component = |accessor: &Value<'_>| py_int_or(accessor.get("componentType"), 0);
            let count = |accessor: &Value<'_>| py_int_or(accessor.get("count"), 0);
            let index_component = component(indices)?;
            if !type_is(position, "VEC3")
                || !accepted_position(position)?
                || !type_is(normal, "VEC3")
                || !accepted_component(normal, true)?
                || count(normal)? != count(position)?
                || !type_is(indices, "SCALAR")
                || !(index_component == 5123 || index_component == 5125)
                || count(indices)? % 3 != 0
            {
                return fail();
            }
            // index_max = declared_maximum[0]（無ければ -1）。真偽値・数でなければ不合格
            let index_max = match indices.get("max") {
                Some(Value::Array(values)) if !values.is_empty() => match &values[0] {
                    Value::Int(number) => *number,
                    Value::Float(number) if number.is_finite() && number.abs() < 9.0e15 => *number as i64,
                    _ => return fail(),
                },
                _ => -1,
            };
            let actual_max = actual_index_max(document, binary, indices_ref)?;
            if index_max != actual_max || actual_max >= py_int(position.get("count").ok_or(Fail)?)? {
                return fail();
            }
            counts.triangle_count += py_int(indices.get("count").ok_or(Fail)?)?.div_euclid(3);
            if let Some(uv3_ref) = attributes.get("TEXCOORD_3") {
                let uv3 = validate_accessor(document, binary, Some(uv3_ref))?;
                if !type_is(uv3, "VEC2") || !accepted_component(uv3, false)? || count(uv3)? != count(position)? {
                    return fail();
                }
                has_uv3 = true;
            }
        }
        let valid_mask: i64 = match role {
            "paint" => 0x3F,
            "glass" => 0x7C0,
            _ => 0,
        };
        let source_trial = role == "glass"
            && declared_allowed == Some(0)
            && !require_product_accepted
            && {
                let direct = |key: &str| extras.and_then(|e| e.get(key));
                match direct("lo4fh6_original_shader_source_evidence") {
                    Some(evidence @ Value::Object(_)) => {
                        str_eq(evidence.get("source_shader_family"), "car_window")
                            && is_false(evidence.get("game_shader_gpu_verified"))
                            && is_false(evidence.get("original_mask_pixels_verified"))
                            && is_true(direct("lo4fh6_shader_role_trial_unapproved"))
                            && is_false(direct("lo4fh6_original_glass_livery_pixel_verified"))
                            && generator.starts_with("LO4FH6 firstparty")
                            && research_scene
                    }
                    _ => false,
                }
            };
        let is_surface = role == "paint" || role == "glass";
        if let Some(allowed) = declared_allowed {
            if allowed & !valid_mask != 0
                || (is_surface
                    && allowed == 0
                    && !source_trial
                    && !(source_static_preview && (role == "glass" || (role == "paint" && has_uv3))))
            {
                return fail();
            }
        }
        if let Some(projection) = declared_projection {
            if projection & !valid_mask != 0 {
                return fail();
            }
        }
        if is_surface
            && !has_uv3
            && declared_projection.unwrap_or(0) == 0
            && !(source_static_preview && role == "glass" && declared_allowed == Some(0))
        {
            return fail();
        }
        if role == "paint" {
            counts.paint_meshes += 1;
        } else if role == "glass" {
            counts.glass_meshes += 1;
        }
        if is_surface {
            counts.direct_uv3_meshes += has_uv3 as i64;
            counts.projected_livery_meshes += (!has_uv3) as i64;
        }
    }
    let no_source_paint_capability = source_static_preview
        && counts.paint_meshes == 0
        && scenes.iter().all(|scene| match (scene, scene.get("extras")) {
            (Value::Object(_), Some(extras @ Value::Object(_))) => {
                extras.get("lo4fh6_original_paint_surface_mesh_count").map(|v| py_equal(v, &Value::Int(0)) == Some(true)).unwrap_or(false)
                    && is_false(extras.get("lo4fh6_paint_livery_supported"))
                    && str_eq(extras.get("lo4fh6_paint_capability"), "NO_SOURCE_PAINT_SURFACE__LIVERY_APPLICATION_UNSUPPORTED")
            }
            _ => false,
        });
    if meshes.is_empty() || (counts.paint_meshes == 0 && !overlay_source_preview && !no_source_paint_capability) {
        return fail();
    }
    counts.part_option_count = option_keys.len() as i64;
    Ok(counts)
}

/// Python の str.strip() が除く空白（ASCII の分。ほかの空白の文字を含む名前は扱わない）。
fn py_whitespace(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c' | '\x1c' | '\x1d' | '\x1e' | '\x1f' | '\u{85}' | '\u{a0}')
        || (c as u32 > 0x7f && is_unicode_space(c))
}

fn is_unicode_space(c: char) -> bool {
    matches!(c as u32, 0x1680 | 0x2000..=0x200a | 0x2028 | 0x2029 | 0x202f | 0x205f | 0x3000)
}

/// 車体の GLB を検査する（`_validate_local_chassis_glb` と同じ）。
/// flags：1 ビット目 require_product_accepted。scope：0 なし、1 原本の Stock、2 原本の部品の重ね合わせ。
/// 戻り値：0 通った（out に 7 つの数）、1 Python の処理で検査し直す（不合格・扱わない形）。
///
/// # Safety
/// data は len バイト、out は ChassisCounts 1 つ分の領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_validate_chassis(data: *const u8, len: usize, flags: u32, scope: i32, out: *mut ChassisCounts) -> i32 {
    if data.is_null() || out.is_null() {
        return 1;
    }
    let input = core::slice::from_raw_parts(data, len);
    let (document, binary) = match payloads(input) {
        Ok(parts) => parts,
        Err(_) => return 1,
    };
    match validate_chassis(&document, binary, flags & 1 != 0, scope) {
        Ok(counts) => {
            *out = counts;
            0
        }
        Err(_) => 1,
    }
}
