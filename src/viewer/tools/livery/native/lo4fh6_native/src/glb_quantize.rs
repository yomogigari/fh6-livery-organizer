//! 車体の形の GLB の頂点の数値を詰める（KHR_mesh_quantization。2026-11-28）。
//!
//! tools/livery/glb_quantize.quantize_glb_python と同じ判定・同じ計算の順・同じバイト列。包みは
//! tools/livery/native_glb_quantize.py。詰める物・詰めない物の決まりは glb_quantize.py の説明のとおり。
//!
//! 戻り：入れ物（詰めた GLB）。詰める物が無いときは null で status に 1、Python と同じ結果を保てない形
//! （想定外の型・sparse・非 ASCII の部品の種類・有限でない値など）は null で status に -1（呼び出し側は Python の処理）。

use alloc::string::String;
use alloc::vec::Vec;

use crate::glb::{self, u32_at};
use crate::json::{self, Str, Value};

const EXTENSION: &str = "KHR_mesh_quantization";
const AFFINE_KEY: &str = "lo4fh6_texcoord_affine";
/// 位置の戻し方（glb_quantize.POSITION_AFFINE_KEY）：[X の中心, X の半幅, Y の中心, Y の半幅, Z の中心, Z の半幅]
const POSITION_AFFINE_KEY: &str = "lo4fh6_position_affine";
const FLOAT: i64 = 5126;
const BYTE: i64 = 5120;
const SHORT: i64 = 5122;
const UNSIGNED_SHORT: i64 = 5123;

/// Python と同じ結果を保てない（Python の処理に任せる）。
pub(crate) struct Unsupported;
type R<T> = Result<T, Unsupported>;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Role {
    Position,
    Normal,
    Uv,
    UvAffine,
    Keep,
}

/// Python の `value == number`（整数・小数・真偽値）。
fn py_eq_int(value: Option<&Value<'_>>, number: i64) -> bool {
    match value {
        Some(Value::Int(v)) => *v == number,
        Some(Value::Float(v)) => *v == number as f64,
        Some(Value::Bool(v)) => (*v as i64) == number,
        _ => false,
    }
}

/// Python の `x or []` で回す並び（無い・偽なら空、並びでなければ扱わない）。
fn items<'v, 'a>(value: Option<&'v Value<'a>>) -> R<&'v [Value<'a>]> {
    match value {
        None => Ok(&[]),
        Some(Value::Array(list)) => Ok(list.as_slice()),
        Some(other) if !other.truthy() => Ok(&[]),
        Some(_) => Err(Unsupported),
    }
}

fn exact_int(value: Option<&Value<'_>>) -> Option<i64> {
    match value {
        Some(Value::Int(v)) => Some(*v),
        _ => None,
    }
}

pub(crate) fn is_wheel_mesh(mesh: &Value<'_>) -> R<bool> {
    let Some(extras @ Value::Object(_)) = mesh.get("extras") else { return Ok(false) };
    for key in ["lo4fh6_part_type", "lo4_part_type"] {
        if let Some(Value::Str(text)) = extras.get(key) {
            let text = text.as_str();
            if !text.is_ascii() {
                return Err(Unsupported); // casefold の違いを避ける
            }
            if text.eq_ignore_ascii_case("wheelstyle") {
                return Ok(true);
            }
        }
    }
    Ok(false)
}

/// Python の str.strip() と同じ結果を保てる文字列か（ASCII で、\x1c〜\x1f を含まない）。
fn plain_ascii(text: &str) -> bool {
    text.is_ascii() && !text.bytes().any(|b| (0x1c..=0x1f).contains(&b))
}

fn py_strip(text: &str) -> &str {
    text.trim_matches(|c: char| matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c'))
}

/// glb_quantize._text_extra（lo4fh6_ を先に、文字列の物）。
pub(crate) fn text_extra<'v>(extras: &'v Value<'_>, lo4fh6: &str, lo4: &str) -> Option<&'v str> {
    for key in [lo4fh6, lo4] {
        if let Some(Value::Str(text)) = extras.get(key) {
            return Some(text.as_str());
        }
    }
    None
}

/// glb_quantize._follows_wheel：車輪の置き方で一緒に動かす部品（Brakes・controlarm の骨に付く部品）か。
pub(crate) fn follows_wheel(mesh: &Value<'_>) -> R<bool> {
    let Some(extras @ Value::Object(_)) = mesh.get("extras") else { return Ok(false) };
    if let Some(part) = text_extra(extras, "lo4fh6_part_type", "lo4_part_type") {
        if !part.is_ascii() {
            return Err(Unsupported);
        }
        if part.eq_ignore_ascii_case("brakes") {
            return Ok(true);
        }
    }
    let Some(identity) = text_extra(extras, "lo4fh6_instance_identity", "lo4_instance_identity") else {
        return Ok(false);
    };
    if !plain_ascii(identity) {
        return Err(Unsupported);
    }
    let mut fields = py_strip(identity).split('|');
    fields.next();
    let Some(bone) = fields.next() else { return Ok(false) };
    let bone = py_strip(bone).as_bytes();
    Ok(bone.len() >= 10 && bone[..10].eq_ignore_ascii_case(b"controlarm"))
}

fn mark(roles: &mut Vec<Option<Role>>, index: Option<&Value<'_>>, role: Role) {
    let Some(index) = exact_int(index) else { return };
    if index < 0 {
        return;
    }
    let index = index as usize;
    if index >= roles.len() {
        // 範囲の外の番号は詰めない（Python も plan で飛ばす）
        return;
    }
    let slot = &mut roles[index];
    *slot = Some(match *slot {
        None => role,
        Some(previous) if previous == role => role,
        Some(Role::Uv) if role == Role::UvAffine => Role::Uv,
        Some(Role::UvAffine) if role == Role::Uv => Role::Uv,
        Some(_) => Role::Keep,
    });
}

/// wheel_pass（ホイールの段）では、ホイールの部品・車輪と一緒に動かす部品だけを最初の段と同じ決まりで詰め、
/// ほかのメッシュの属性はすべて Keep（Python の _roles と同じ）。
fn roles(document: &Value<'_>, accessor_count: usize, wheel_pass: bool) -> R<Vec<Option<Role>>> {
    let mut out = alloc::vec![None; accessor_count];
    for mesh in items(document.get("meshes"))? {
        if !matches!(mesh, Value::Object(_)) {
            continue;
        }
        let wheel = is_wheel_mesh(mesh)?;
        let moved = wheel || follows_wheel(mesh)?;
        for primitive in items(mesh.get("primitives"))? {
            if !matches!(primitive, Value::Object(_)) {
                continue;
            }
            if let Some(Value::Object(attributes)) = primitive.get("attributes") {
                for (name, index) in attributes.iter() {
                    let name = name.as_str();
                    let role = if wheel_pass {
                        if !moved {
                            Role::Keep
                        } else if name == "POSITION" {
                            Role::Position
                        } else if name == "NORMAL" {
                            Role::Normal
                        } else if name == "TEXCOORD_3" {
                            Role::Uv
                        } else if name.starts_with("TEXCOORD_") {
                            Role::UvAffine
                        } else {
                            Role::Keep
                        }
                    } else if wheel {
                        Role::Keep
                    } else if name == "POSITION" {
                        if moved { Role::Keep } else { Role::Position }
                    } else if name == "NORMAL" {
                        Role::Normal
                    } else if name == "TEXCOORD_3" {
                        Role::Uv
                    } else if name.starts_with("TEXCOORD_") {
                        Role::UvAffine
                    } else {
                        Role::Keep
                    };
                    mark(&mut out, Some(index), role);
                }
            }
            mark(&mut out, primitive.get("indices"), Role::Keep);
            for target in items(primitive.get("targets"))? {
                if let Value::Object(target) = target {
                    for (_, index) in target.iter() {
                        mark(&mut out, Some(index), Role::Keep);
                    }
                }
            }
        }
    }
    Ok(out)
}

/// 最近接・偶数への丸め（numpy の rint と同じ）。|x| <= 2^22 の範囲だけで使う（加えて引くと、既定の丸めの向きで
/// 整数に丸まる。1 値ずつ関数を呼ぶ round_ties_even より速い）。
#[inline]
fn rint32(x: f32) -> f32 {
    const MAGIC: f32 = 12_582_912.0; // 1.5 × 2^23
    (x + MAGIC) - MAGIC
}

/// rint32 の 64 ビット版（|x| <= 2^51）。
#[inline]
fn rint64(x: f64) -> f64 {
    const MAGIC: f64 = 6_755_399_441_055_744.0; // 1.5 × 2^52
    (x + MAGIC) - MAGIC
}

fn f32s(data: &[u8]) -> R<Vec<f32>> {
    let out: Vec<f32> = data.chunks_exact(4).map(|w| f32::from_le_bytes([w[0], w[1], w[2], w[3]])).collect();
    if out.iter().any(|v| !v.is_finite()) {
        return Err(Unsupported);
    }
    Ok(out)
}

fn set<'a>(holder: &mut Value<'a>, key: &'static str, value: Value<'a>) -> R<()> {
    if holder.set(Str::Raw(key), value) { Ok(()) } else { Err(Unsupported) }
}

/// 詰めた GLB（Some）・詰める物が無い（None）。
fn quantize(glb: &[u8], wheel_pass: bool) -> R<Option<Vec<u8>>> {
    if glb.len() < 28 || &glb[..4] != b"glTF" || u32_at(glb, 4) != Some(2) || u32_at(glb, 8) != Some(glb.len() as u32)
        || glb.len() > u32::MAX as usize
    {
        return Err(Unsupported);
    }
    let json_len = u32_at(glb, 12).ok_or(Unsupported)? as usize;
    let bin_at = 20 + json_len;
    if u32_at(glb, 16) != Some(glb::JSON_CHUNK) || bin_at + 8 > glb.len() {
        return Err(Unsupported);
    }
    let bin_len = u32_at(glb, bin_at).ok_or(Unsupported)? as usize;
    if u32_at(glb, bin_at + 4) != Some(glb::BIN_CHUNK) || bin_at + 8 + bin_len != glb.len() {
        return Err(Unsupported);
    }
    let json_text = &glb[20..bin_at];
    let parsed = json::parse_with_spans(json_text).ok_or(Unsupported)?;
    let canonical = parsed.canonical;
    let spans = parsed.spans;
    let mut document = parsed.value;
    if !matches!(document, Value::Object(_)) {
        return Err(Unsupported);
    }
    match document.get("extensionsUsed") {
        None | Some(Value::Null) => {}
        Some(Value::Array(names)) => {
            if !wheel_pass && names.iter().any(|name| matches!(name, Value::Str(text) if text.as_str() == EXTENSION)) {
                return Ok(None);
            }
        }
        Some(_) => return Err(Unsupported),
    }
    // 形の確かめ（Python の isinstance の判定と同じ所で None を返す）
    let accessor_count = match document.get("accessors") {
        Some(Value::Array(list)) => list.len(),
        _ => return Err(Unsupported),
    };
    let view_count = match document.get("bufferViews") {
        Some(Value::Array(list)) => list.len(),
        _ => return Err(Unsupported),
    };
    let buffer_len = match document.get("buffers") {
        Some(Value::Array(list)) if list.len() == 1 && matches!(list[0], Value::Object(_)) => {
            exact_int(list[0].get("byteLength")).ok_or(Unsupported)?
        }
        _ => return Err(Unsupported),
    };
    if buffer_len < 0 || buffer_len as usize > bin_len || bin_len - buffer_len as usize > 3 {
        return Err(Unsupported);
    }
    let buffer_len = buffer_len as usize;
    let binary = &glb[bin_at + 8..bin_at + 8 + buffer_len];

    // 区画ごとの使い手の数
    let mut users = alloc::vec![0usize; view_count];
    let mut use_view = |index: Option<&Value<'_>>| {
        if let Some(index) = exact_int(index) {
            if index >= 0 && (index as usize) < view_count {
                users[index as usize] += 1;
            }
        }
    };
    for accessor in document.get("accessors").and_then(|v| v.as_array()).ok_or(Unsupported)?.iter() {
        if !matches!(accessor, Value::Object(_)) || accessor.get("sparse").is_some() {
            return Err(Unsupported);
        }
        use_view(accessor.get("bufferView"));
    }
    for image in items(document.get("images"))? {
        if matches!(image, Value::Object(_)) {
            use_view(image.get("bufferView"));
        }
    }

    // 区画の並び（BIN の中で 4 バイトの区切りに隙間なく並ぶこと）
    let mut order: Vec<(i64, usize)> = Vec::with_capacity(view_count);
    {
        let views = document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        for (index, view) in views.iter().enumerate() {
            if !matches!(view, Value::Object(_)) {
                return Err(Unsupported);
            }
            if let Some(buffer) = view.get("buffer") {
                if !py_eq_int(Some(buffer), 0) {
                    return Err(Unsupported);
                }
            }
            let offset = match view.get("byteOffset") {
                None => 0,
                value => exact_int(value).ok_or(Unsupported)?,
            };
            let length = exact_int(view.get("byteLength")).ok_or(Unsupported)?;
            if offset < 0 || length <= 0 {
                return Err(Unsupported);
            }
            order.push((offset, index));
        }
        order.sort_unstable();
        let mut at: i64 = 0;
        for &(offset, index) in order.iter() {
            if offset != at + (4 - at % 4) % 4 {
                return Err(Unsupported);
            }
            at = offset + exact_int(views[index].get("byteLength")).ok_or(Unsupported)?;
        }
        if at > buffer_len as i64 || buffer_len as i64 - at > 3 {
            return Err(Unsupported);
        }
    }

    // 詰める accessor（区画の番号ごと）
    let roles = roles(&document, accessor_count, wheel_pass)?;
    let mut plan: Vec<Option<(usize, Role)>> = alloc::vec![None; view_count];
    let mut planned = 0usize;
    {
        let accessors = document.get("accessors").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        let views = document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        for (index, role) in roles.iter().enumerate() {
            let Some(role) = *role else { continue };
            if role == Role::Keep {
                continue;
            }
            let accessor = &accessors[index];
            let vec3 = matches!(role, Role::Normal | Role::Position);
            let kind = if vec3 { "VEC3" } else { "VEC2" };
            let type_ok = matches!(accessor.get("type"), Some(Value::Str(text)) if text.as_str() == kind);
            let normalized = accessor.get("normalized").map(|v| v.truthy()).unwrap_or(false);
            let offset_ok = match accessor.get("byteOffset") {
                None => true,
                value => py_eq_int(value, 0),
            };
            let view_index = exact_int(accessor.get("bufferView"));
            let count = exact_int(accessor.get("count"));
            let (Some(view_index), Some(count)) = (view_index, count) else { continue };
            if !py_eq_int(accessor.get("componentType"), FLOAT) || !type_ok || normalized || !offset_ok
                || view_index < 0 || view_index as usize >= view_count || users[view_index as usize] != 1
                || count <= 0
                || (role != Role::Position && !(wheel_pass && role == Role::Normal)
                    && (accessor.get("min").is_some() || accessor.get("max").is_some()))
                || accessor.get("extras").is_some()
            {
                continue;
            }
            let view = &views[view_index as usize];
            let width: i64 = if vec3 { 12 } else { 8 };
            let stride_ok = match view.get("byteStride") {
                None => true,
                value => py_eq_int(value, width),
            };
            if !py_eq_int(view.get("byteLength"), count * width) || !stride_ok {
                continue;
            }
            plan[view_index as usize] = Some((index, role));
            planned += 1;
        }
    }
    if planned == 0 {
        return Ok(None);
    }

    // 位置の格子（GLB 全体で 1 つ。詰める位置すべての軸ごとの最小・最大から、中心と半幅。Python と同じ計算）
    let mut centers = [0.0f64; 3];
    let mut halves = [0.0f64; 3];
    {
        let views = document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        let mut lows = [f32::INFINITY; 3];
        let mut highs = [f32::NEG_INFINITY; 3];
        let mut any = false;
        for (view_index, entry) in plan.iter().enumerate() {
            if !matches!(entry, Some((_, Role::Position))) {
                continue;
            }
            any = true;
            let view = &views[view_index];
            let offset = match view.get("byteOffset") {
                None => 0usize,
                value => exact_int(value).ok_or(Unsupported)? as usize,
            };
            let length = exact_int(view.get("byteLength")).ok_or(Unsupported)? as usize;
            for row in binary[offset..offset + length].chunks_exact(12) {
                for column in 0..3 {
                    let at = column * 4;
                    let value = f32::from_le_bytes([row[at], row[at + 1], row[at + 2], row[at + 3]]);
                    if !value.is_finite() {
                        return Err(Unsupported);
                    }
                    if value < lows[column] {
                        lows[column] = value;
                    }
                    if value > highs[column] {
                        highs[column] = value;
                    }
                }
            }
        }
        if any {
            for column in 0..3 {
                // -0.0 は +0.0 にそろえる（Python と同じ）
                let low = lows[column] as f64 + 0.0;
                let high = highs[column] as f64 + 0.0;
                centers[column] = (low + high) * 0.5 + 0.0;
                halves[column] = (high - low) * 0.5 + 0.0;
            }
        }
    }

    // BIN の組み立てと文書の書き換え
    let mut packed: Vec<u8> = Vec::with_capacity(buffer_len);
    for &(offset, view_index) in order.iter() {
        let length = {
            let views = document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?;
            exact_int(views[view_index].get("byteLength")).ok_or(Unsupported)? as usize
        };
        let offset = offset as usize;
        let data = &binary[offset..offset + length];
        while packed.len() % 4 != 0 {
            packed.push(0);
        }
        let start = packed.len();
        let mut stride: Option<i64> = None;
        let mut accessor_change: Option<(usize, i64, Option<[f64; 4]>)> = None;
        // 位置の accessor（番号・詰めた整数の最小・最大）
        let mut position_change: Option<(usize, [i64; 3], [i64; 3])> = None;
        match plan[view_index] {
            Some((accessor_index, Role::Position)) => {
                let values = f32s(data)?;
                let base = packed.len();
                packed.resize(base + values.len() / 3 * 8, 0);
                let out = &mut packed[base..];
                let mut mins = [i64::MAX; 3];
                let mut maxs = [i64::MIN; 3];
                for (row, slot) in values.chunks_exact(3).zip(out.chunks_exact_mut(8)) {
                    for column in 0..3 {
                        let scaled = if halves[column] > 0.0 {
                            (row[column] as f64 - centers[column]) / halves[column] * 32767.0
                        } else {
                            0.0
                        };
                        let q = rint64(scaled).clamp(-32767.0, 32767.0) as i16;
                        slot[column * 2..column * 2 + 2].copy_from_slice(&q.to_le_bytes());
                        mins[column] = mins[column].min(q as i64);
                        maxs[column] = maxs[column].max(q as i64);
                    }
                }
                stride = Some(8);
                position_change = Some((accessor_index, mins, maxs));
            }
            Some((accessor_index, Role::Normal)) => {
                let values = f32s(data)?;
                let base = packed.len();
                packed.resize(base + values.len() / 3 * 4, 0);
                let out = &mut packed[base..];
                for (row, slot) in values.chunks_exact(3).zip(out.chunks_exact_mut(4)) {
                    for column in 0..3 {
                        let q = rint32(row[column] * 127.0f32).clamp(-127.0, 127.0);
                        slot[column] = (q as i8) as u8;
                    }
                }
                stride = Some(4);
                accessor_change = Some((accessor_index, BYTE, None));
            }
            Some((accessor_index, role)) => {
                let values = f32s(data)?;
                let mut low = f32::INFINITY;
                let mut high = f32::NEG_INFINITY;
                for &value in values.iter() {
                    if value < low {
                        low = value;
                    }
                    if value > high {
                        high = value;
                    }
                }
                let base = packed.len();
                if low >= 0.0 && high <= 1.0 {
                    packed.resize(base + values.len() * 2, 0);
                    for (&value, slot) in values.iter().zip(packed[base..].chunks_exact_mut(2)) {
                        slot.copy_from_slice(&(rint32(value * 65535.0f32) as u16).to_le_bytes());
                    }
                    accessor_change = Some((accessor_index, UNSIGNED_SHORT, None));
                } else if low >= -1.0 && high <= 1.0 {
                    packed.resize(base + values.len() * 2, 0);
                    for (&value, slot) in values.iter().zip(packed[base..].chunks_exact_mut(2)) {
                        slot.copy_from_slice(&(rint32(value * 32767.0f32) as i16).to_le_bytes());
                    }
                    accessor_change = Some((accessor_index, SHORT, None));
                } else if role == Role::UvAffine {
                    let mut lows = [f32::INFINITY; 2];
                    let mut highs = [f32::NEG_INFINITY; 2];
                    for pair in values.chunks_exact(2) {
                        for column in 0..2 {
                            if pair[column] < lows[column] {
                                lows[column] = pair[column];
                            }
                            if pair[column] > highs[column] {
                                highs[column] = pair[column];
                            }
                        }
                    }
                    // -0.0 は +0.0 にそろえる（最小の求め方で符号が変わらないように。Python と同じ）
                    let lows = [lows[0] as f64 + 0.0, lows[1] as f64 + 0.0];
                    let spans = [highs[0] as f64 - lows[0] + 0.0, highs[1] as f64 - lows[1] + 0.0];
                    packed.resize(base + values.len() * 2, 0);
                    for (pair, slot) in values.chunks_exact(2).zip(packed[base..].chunks_exact_mut(4)) {
                        for column in 0..2 {
                            let scaled = if spans[column] > 0.0 {
                                (pair[column] as f64 - lows[column]) / spans[column] * 65535.0
                            } else {
                                0.0
                            };
                            slot[column * 2..column * 2 + 2].copy_from_slice(&(rint64(scaled) as u16).to_le_bytes());
                        }
                    }
                    accessor_change = Some((accessor_index, UNSIGNED_SHORT, Some([lows[0], spans[0], lows[1], spans[1]])));
                } else {
                    packed.extend_from_slice(data);
                }
            }
            None => packed.extend_from_slice(data),
        }
        let new_length = packed.len() - start;
        {
            let views = document.get_mut("bufferViews").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
            let view = &mut views[view_index];
            // Python と同じ順（byteStride を先に書く。鍵が無ければ書いた順に後ろへ足される）
            if let Some(stride) = stride {
                set(view, "byteStride", Value::Int(stride))?;
            }
            set(view, "byteOffset", Value::Int(start as i64))?;
            set(view, "byteLength", Value::Int(new_length as i64))?;
        }
        if let Some((accessor_index, component, affine)) = accessor_change {
            let accessors = document.get_mut("accessors").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
            let accessor = &mut accessors[accessor_index];
            if component == BYTE {
                // 法線の min・max は外す（ホイールの段だけが持つ。Python の accessor.pop と同じ）
                accessor.remove("min");
                accessor.remove("max");
            }
            set(accessor, "componentType", Value::Int(component))?;
            set(accessor, "normalized", Value::Bool(true))?;
            if let Some(affine) = affine {
                let list = Value::Array(affine.iter().map(|&v| Value::Float(v)).collect());
                set(accessor, "extras", Value::Object(alloc::vec![(Str::Raw(AFFINE_KEY), list)]))?;
            }
        }
        if let Some((accessor_index, mins, maxs)) = position_change {
            // Python と同じ順（componentType・normalized・min・max・extras）
            let accessors = document.get_mut("accessors").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
            let accessor = &mut accessors[accessor_index];
            set(accessor, "componentType", Value::Int(SHORT))?;
            set(accessor, "normalized", Value::Bool(true))?;
            set(accessor, "min", Value::Array(mins.iter().map(|&v| Value::Int(v)).collect()))?;
            set(accessor, "max", Value::Array(maxs.iter().map(|&v| Value::Int(v)).collect()))?;
            let grid = [centers[0], halves[0], centers[1], halves[1], centers[2], halves[2]];
            let list = Value::Array(grid.iter().map(|&v| Value::Float(v)).collect());
            set(accessor, "extras", Value::Object(alloc::vec![(Str::Raw(POSITION_AFFINE_KEY), list)]))?;
        }
    }
    // 読み手の無い UV の組を外し、同じ中身の組をまとめる（glb_texcoord_prune.rs。2026-11-29。ホイールの段では行わない）
    let pruned = if wheel_pass {
        false
    } else {
        match crate::glb_texcoord_prune::prune(&mut document, &packed).map_err(|_| Unsupported)? {
            Some(new) => {
                packed = new;
                true
            }
            None => false,
        }
    };
    let position = packed.len();
    {
        let buffers = document.get_mut("buffers").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
        set(&mut buffers[0], "byteLength", Value::Int(position as i64))?;
    }
    for key in ["extensionsUsed", "extensionsRequired"] {
        let name = Value::Str(Str::Owned(String::from(EXTENSION)));
        match document.get_mut(key) {
            Some(Value::Array(names)) => {
                // Python と同じ（もう名前があれば足さない。ホイールの段は最初の段の後に行う）
                if !names.iter().any(|item| matches!(item, Value::Str(text) if text.as_str() == EXTENSION)) {
                    names.push(name);
                }
            }
            _ => set(&mut document, key, Value::Array(alloc::vec![name]))?,
        }
    }
    let text = if canonical { dump_reusing(&document, json_text, &spans, !pruned)? } else { glb::dump(&document, false).ok_or(Unsupported)? };
    Ok(Some(glb::assemble(&text, Some(&packed))))
}

/// 最上位の鍵のうち、書き換えない大きな並び（meshes・nodes。UV の組を外したときは meshes を書き換えるので nodes だけ）は
/// 元の文字列を写して、文書の JSON を書く。
/// 元の文字列が json.dumps と同じ形（canonical）のときだけ使う。出来上がりは glb::dump と同じバイト列。
fn dump_reusing(document: &Value<'_>, source: &[u8], spans: &[Vec<(usize, usize)>], reuse_meshes: bool) -> R<Vec<u8>> {
    let Value::Object(members) = document else { return Err(Unsupported) };
    let mut out = Vec::with_capacity(source.len() + 4096);
    out.push(b'{');
    for (position, (name, value)) in members.iter().enumerate() {
        if position > 0 {
            out.push(b',');
        }
        json::write_string(&mut out, name.as_str());
        out.push(b':');
        let row = spans.get(position);
        match (name.as_str(), value, row) {
            ("meshes" | "nodes", Value::Array(items), Some(row))
                if row.len() == items.len() && (reuse_meshes || name.as_str() == "nodes") =>
            {
                out.push(b'[');
                for (index, &(start, end)) in row.iter().enumerate() {
                    if index > 0 {
                        out.push(b',');
                    }
                    out.extend_from_slice(source.get(start..end).ok_or(Unsupported)?);
                }
                out.push(b']');
            }
            _ => {
                if !json::write_compact(&mut out, value, false) {
                    return Err(Unsupported);
                }
            }
        }
    }
    out.push(b'}');
    Ok(out)
}

/// 車体の形の GLB の位置・法線・UV を詰める（glb_quantize.quantize_glb_python と同じバイト列）。
///
/// # Safety
/// data は len バイトの読める領域、out_len と status は書ける場所（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_quantize(data: *const u8, len: usize, out_len: *mut usize, status: *mut i32) -> *mut glb::Buffer {
    quantize_entry(data, len, out_len, status, false)
}

/// ホイールの位置合わせの済んだ車体の GLB で、ホイールの部品・車輪と一緒に動かす部品の小数の位置・法線・UV を詰める
/// （glb_quantize.quantize_glb_python の wheel_pass と同じバイト列。2026-11-30）。
///
/// # Safety
/// data は len バイトの読める領域、out_len と status は書ける場所（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_quantize_wheel(data: *const u8, len: usize, out_len: *mut usize, status: *mut i32) -> *mut glb::Buffer {
    quantize_entry(data, len, out_len, status, true)
}

unsafe fn quantize_entry(data: *const u8, len: usize, out_len: *mut usize, status: *mut i32, wheel_pass: bool) -> *mut glb::Buffer {
    let write_status = |value: i32| {
        if !status.is_null() {
            *status = value;
        }
    };
    if data.is_null() || len == 0 {
        write_status(-1);
        return core::ptr::null_mut();
    }
    let glb_bytes = core::slice::from_raw_parts(data, len);
    match quantize(glb_bytes, wheel_pass) {
        Ok(Some(output)) => {
            write_status(0);
            glb::into_buffer(output, out_len)
        }
        Ok(None) => {
            write_status(1);
            core::ptr::null_mut()
        }
        Err(Unsupported) => {
            write_status(-1);
            core::ptr::null_mut()
        }
    }
}
