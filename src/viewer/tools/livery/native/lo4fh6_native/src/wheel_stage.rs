//! ホイールの位置合わせの段の全体（2026-11-28）。
//!
//! tools/livery/wheel_morph_internal.py の _apply_wheelstyle_morph_to_glb が車体の GLB に行う書き換えを、文書を
//! Python の辞書にせずに部品の中で行う。Python に残すのは決め方（どのメッシュがホイールか・車輪の割り当て・GameDB の
//! 配置の判定と報告）と、ZIP の読み・ファイルの書き出し・検査の呼び出しだけ。
//!
//! - lo4_wheel_stage_open：GLB を _glb_payloads と同じ検査で読み、旧名を提示した形（adopt）の木と BIN の写しを持つ。
//! - lo4_wheel_stage_plan：決め方が読む所だけの小さな文書（メッシュごとの名前・extras の 5 つの鍵・primitive の
//!   POSITION）を JSON で渡す。
//! - lo4_wheel_stage_morph：対象の primitive ごとに、原本の形の候補を選び（_morph_geometry_candidates）、アフィン変換を
//!   当てはめ（fit_target・instance_affine）、描かない面を隠し（_hide_wheelstyle_render_pass）、POSITION・NORMAL を
//!   変形して書き戻す（_write_vec3）。結果（当てはめの誤差など）を JSON で返す。
//! - lo4_wheel_stage_shift：GameDB の配置で、メッシュ 1 つの POSITION を動かして extras に記録する
//!   （_apply_gamedb_wheel_placement の中の繰り返し 1 回分）。
//! - lo4_wheel_stage_finish：表示しないメッシュを除き（glb_compact.drop_hidden_meshes）、独立した名前に戻し（seal）、
//!   GLB に組み立てる（_write_glb と同じバイト列）。
//!
//! 数の計算は convert_wheel.rs の関数をそのまま使う（Python が 1 つずつ呼んだときと同じビット列）。少しでも
//! 想定外の形（Python なら例外になる形・型の変換が要る形）なら負の値を返し、呼び出し側は今までの処理でやり直す
//! （例外とその文言は Python の処理が出す）。

use alloc::boxed::Box;
use alloc::string::String;
use alloc::vec::Vec;

use crate::compact;
use crate::convert_wheel::{
    stage_affine_errors, stage_affine_fit, stage_extract, stage_morph_normals, stage_morph_positions,
    stage_source_degenerate, StageGeometry,
};
use crate::doc;
use crate::glb::{self, copy_out};
use crate::glbcheck;
use crate::json::{self, Str, Value};

/// 扱わない（Python の処理に任せる）。
#[derive(Debug)]
struct Skip;

type R<T> = Result<T, Skip>;

pub struct Stage {
    // 木は GLB のバイト列（Python が閉じるまで持つ）を指す
    tree: Value<'static>,
    bin: Vec<u8>,
    // GameDB の配置で動かした POSITION の accessor と、その移動
    shifted: Vec<(i64, [f64; 3])>,
    text: Vec<u8>,
    // 出来上がりの GLB の JSON の本文と BIN（GLB の形には、受け取る側の領域へ直接組み立てる。大きな写しを 1 回減らす）
    result_json: Vec<u8>,
    result_bin: Vec<u8>,
    finished: bool,
    info: Vec<u8>,
    failed: bool,
}

// ---- 値の読み（Python の型の変換が要らない形だけ） ----

fn object<'v, 'a>(value: &'v Value<'a>) -> R<&'v Vec<(Str<'a>, Value<'a>)>> {
    value.as_object().ok_or(Skip)
}

fn array<'v, 'a>(value: Option<&'v Value<'a>>) -> R<&'v Vec<Value<'a>>> {
    match value {
        Some(Value::Array(items)) => Ok(items),
        _ => Err(Skip),
    }
}

fn exact_int(value: Option<&Value<'_>>) -> R<i64> {
    match value {
        Some(Value::Int(number)) => Ok(*number),
        _ => Err(Skip),
    }
}

/// `int(d.get(k) or 0)`（無い・None・0 は 0。整数でなければ扱わない）。
fn int_or_zero(value: Option<&Value<'_>>) -> R<i64> {
    match value {
        None | Some(Value::Null) => Ok(0),
        Some(Value::Int(number)) => Ok(*number),
        _ => Err(Skip),
    }
}

fn text<'v>(value: Option<&'v Value<'_>>) -> R<&'v str> {
    match value {
        Some(Value::Str(found)) => Ok(found.as_str()),
        _ => Err(Skip),
    }
}

fn number(value: Option<&Value<'_>>) -> R<f64> {
    match value {
        Some(Value::Float(found)) if found.is_finite() => Ok(*found),
        Some(Value::Int(found)) => Ok(*found as f64),
        _ => Err(Skip),
    }
}

fn index_in(value: Option<&Value<'_>>, len: usize) -> R<usize> {
    let index = exact_int(value)?;
    if index < 0 || index as usize >= len {
        return Err(Skip);
    }
    Ok(index as usize)
}

/// `holder.setdefault("extras", {})`（辞書でなければ扱わない）。
fn extras_mut<'v, 'a>(holder: &'v mut Value<'a>) -> R<&'v mut Value<'a>> {
    match holder {
        Value::Object(items) => {
            if !items.iter().any(|(name, _)| name.as_str() == "extras") {
                items.push((Str::Raw("extras"), Value::Object(Vec::new())));
            }
        }
        _ => return Err(Skip),
    }
    match holder.get_mut("extras") {
        Some(extras @ Value::Object(_)) => Ok(extras),
        _ => Err(Skip),
    }
}

fn put<'a>(extras: &mut Value<'a>, key: &'static str, value: Value<'a>) {
    extras.set(Str::Raw(key), value);
}

fn owned<'a>(text: &str) -> Value<'a> {
    Value::Str(Str::Owned(String::from(text)))
}

/// str.casefold() どうしの比べ。ASCII でない文字があって同じ文字列でないときは扱わない。
fn casefold_eq(a: &str, b: &str) -> R<bool> {
    if a.is_ascii() && b.is_ascii() {
        return Ok(a.eq_ignore_ascii_case(b));
    }
    if a == b {
        return Ok(true);
    }
    Err(Skip)
}

// ---- accessor（portable_mesh_converter の _validate_accessor・_accessor_array と同じ検査） ----

struct Place {
    start: usize,
    stride: usize,
    count: usize,
}

fn accessor_place(tree: &Value<'_>, bin_len: usize, index: Option<&Value<'_>>, component_type: i64, value_type: &str) -> R<Place> {
    let accessors = array(tree.get("accessors"))?;
    let views = array(tree.get("bufferViews"))?;
    let accessor = &accessors[index_in(index, accessors.len())?];
    object(accessor)?;
    let view = &views[index_in(accessor.get("bufferView"), views.len())?];
    object(view)?;
    let found_type = exact_int(accessor.get("componentType"))?;
    let component_size: i64 = match found_type {
        5121 => 1,
        5123 => 2,
        5125 | 5126 => 4,
        _ => return Err(Skip),
    };
    let found_value_type = text(accessor.get("type"))?;
    let component_count: i64 = match found_value_type {
        "SCALAR" => 1,
        "VEC2" => 2,
        "VEC3" => 3,
        "VEC4" => 4,
        _ => return Err(Skip),
    };
    let count = exact_int(accessor.get("count"))?;
    let view_offset = int_or_zero(view.get("byteOffset"))?;
    let view_length = exact_int(view.get("byteLength"))?;
    let accessor_offset = int_or_zero(accessor.get("byteOffset"))?;
    let item = component_size * component_count;
    let stride = match int_or_zero(view.get("byteStride"))? {
        0 => item,
        other => other,
    };
    if int_or_zero(view.get("buffer"))? != 0 || count <= 0 || view_offset < 0 || view_length <= 0 || accessor_offset < 0
        || stride < item
    {
        return Err(Skip);
    }
    let required = (count - 1).checked_mul(stride).and_then(|v| v.checked_add(accessor_offset)).and_then(|v| v.checked_add(item)).ok_or(Skip)?;
    if required > view_length || view_offset.checked_add(view_length).ok_or(Skip)? > bin_len as i64 {
        return Err(Skip);
    }
    for key in ["min", "max"] {
        match accessor.get(key) {
            None | Some(Value::Null) => {}
            Some(Value::Array(values)) => {
                if values.len() as i64 != component_count {
                    return Err(Skip);
                }
                for value in values.iter() {
                    match value {
                        Value::Int(_) | Value::Bool(_) => {}
                        Value::Float(found) if found.is_finite() => {}
                        _ => return Err(Skip),
                    }
                }
            }
            Some(_) => return Err(Skip),
        }
    }
    if found_type != component_type || found_value_type != value_type {
        return Err(Skip);
    }
    Ok(Place { start: (view_offset + accessor_offset) as usize, stride: stride as usize, count: count as usize })
}

fn read_vec3(tree: &Value<'_>, bin: &[u8], index: Option<&Value<'_>>) -> R<Vec<f64>> {
    let place = accessor_place(tree, bin.len(), index, 5126, "VEC3")?;
    let mut out = Vec::with_capacity(place.count * 3);
    for row in 0..place.count {
        let at = place.start + row * place.stride;
        let bytes = bin.get(at..at + 12).ok_or(Skip)?;
        for c in 0..3 {
            out.push(f32::from_le_bytes([bytes[c * 4], bytes[c * 4 + 1], bytes[c * 4 + 2], bytes[c * 4 + 3]]) as f64);
        }
    }
    Ok(out)
}

fn read_indices(tree: &Value<'_>, bin: &[u8], index: Option<&Value<'_>>, component_type: i64) -> R<Vec<i64>> {
    let place = accessor_place(tree, bin.len(), index, component_type, "SCALAR")?;
    let size = if component_type == 5123 { 2 } else { 4 };
    let mut out = Vec::with_capacity(place.count);
    for row in 0..place.count {
        let at = place.start + row * place.stride;
        let bytes = bin.get(at..at + size).ok_or(Skip)?;
        out.push(if size == 2 {
            u16::from_le_bytes([bytes[0], bytes[1]]) as i64
        } else {
            u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as i64
        });
    }
    Ok(out)
}

/// _write_vec3：float32 にして書き、accessor の min・max を書き直す。
fn write_vec3(tree: &mut Value<'static>, bin: &mut [u8], accessor_index: i64, values: &[f64]) -> R<()> {
    let index_value = Value::Int(accessor_index);
    let place = accessor_place(tree, bin.len(), Some(&index_value), 5126, "VEC3")?;
    if place.count * 3 != values.len() || place.count == 0 {
        return Err(Skip);
    }
    let mut minimum = [0.0f32; 3];
    let mut maximum = [0.0f32; 3];
    for row in 0..place.count {
        let at = place.start + row * place.stride;
        let target = bin.get_mut(at..at + 12).ok_or(Skip)?;
        for c in 0..3 {
            let packed = values[row * 3 + c] as f32;
            if !packed.is_finite() {
                return Err(Skip); // min・max が NaN・無限になる。Python の処理に任せる
            }
            target[c * 4..c * 4 + 4].copy_from_slice(&packed.to_le_bytes());
            // numpy の min・max（行ごとの minps・maxps）は、等しい値（0.0 と -0.0）では後の行の値になる
            if row == 0 || packed <= minimum[c] {
                minimum[c] = packed;
            }
            if row == 0 || packed >= maximum[c] {
                maximum[c] = packed;
            }
        }
    }
    let accessor = match tree.get_mut("accessors") {
        Some(Value::Array(accessors)) => accessors.get_mut(accessor_index as usize).ok_or(Skip)?,
        _ => return Err(Skip),
    };
    let floats = |values: [f32; 3]| Value::Array(values.iter().map(|v| Value::Float(*v as f64)).collect());
    accessor.set(Str::Raw("min"), floats(minimum));
    accessor.set(Str::Raw("max"), floats(maximum));
    Ok(())
}

// ---- 開く・決め方に渡す小さな文書 ----

fn open(data: &'static [u8]) -> Option<Box<Stage>> {
    let ((json_start, json_len), (bin_start, bin_len)) = glbcheck::payload_ranges(data).ok()?;
    let mut tree = json::parse(&data[json_start..json_start + json_len])?;
    if !matches!(tree, Value::Object(_)) {
        return None;
    }
    let neutral = glbcheck::firstparty_neutral(&tree).ok()?;
    if neutral && (!doc::adopt_is_safe(&tree) || !doc::adopt(&mut tree)) {
        return None;
    }
    Some(Box::new(Stage {
        tree,
        bin: data[bin_start..bin_start + bin_len].to_vec(),
        shifted: Vec::new(),
        text: Vec::new(),
        result_json: Vec::new(),
        result_bin: Vec::new(),
        finished: false,
        info: Vec::new(),
        failed: false,
    }))
}

const PLAN_EXTRAS: [&str; 5] = [
    "lo4_part_type", "lo4_instance_identity", "lo4_source_entry", "lo4fh6_original_source_mesh_offset",
    "lo4fh6_source_mesh_name",
];

/// 決め方（Python）が読む所だけの文書。辞書でない物は null にする（Python は「辞書でなければ空」と読む）。
fn plan(tree: &Value<'_>) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(1 << 16);
    out.extend_from_slice(b"{\"meshes\":[");
    let meshes: &[Value<'_>] = match tree.get("meshes") {
        Some(Value::Array(meshes)) => meshes,
        _ => &[],
    };
    for (index, mesh) in meshes.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        if !matches!(mesh, Value::Object(_)) {
            out.extend_from_slice(b"null");
            continue;
        }
        out.push(b'{');
        let mut first = true;
        let mut key = |out: &mut Vec<u8>, name: &str| {
            if !first {
                out.push(b',');
            }
            first = false;
            json::write_string(out, name);
            out.push(b':');
        };
        if let Some(name) = mesh.get("name") {
            key(&mut out, "name");
            if !json::write_compact(&mut out, name, true) {
                return None;
            }
        }
        match mesh.get("extras") {
            None => {}
            Some(Value::Object(extras)) => {
                key(&mut out, "extras");
                out.push(b'{');
                let mut first_extra = true;
                for wanted in PLAN_EXTRAS.iter() {
                    if let Some((_, value)) = extras.iter().find(|(name, _)| name.as_str() == *wanted) {
                        if !first_extra {
                            out.push(b',');
                        }
                        first_extra = false;
                        json::write_string(&mut out, wanted);
                        out.push(b':');
                        if !json::write_compact(&mut out, value, true) {
                            return None;
                        }
                    }
                }
                out.push(b'}');
            }
            Some(_) => {
                key(&mut out, "extras");
                out.extend_from_slice(b"null");
            }
        }
        match mesh.get("primitives") {
            None => {}
            Some(Value::Array(primitives)) => {
                key(&mut out, "primitives");
                out.push(b'[');
                for (position, primitive) in primitives.iter().enumerate() {
                    if position > 0 {
                        out.push(b',');
                    }
                    match (primitive, primitive.get("attributes")) {
                        (Value::Object(_), Some(Value::Object(attributes))) => {
                            out.extend_from_slice(b"{\"attributes\":{");
                            if let Some((_, value)) = attributes.iter().find(|(name, _)| name.as_str() == "POSITION") {
                                out.extend_from_slice(b"\"POSITION\":");
                                if !json::write_compact(&mut out, value, true) {
                                    return None;
                                }
                            }
                            out.extend_from_slice(b"}}");
                        }
                        (Value::Object(_), _) => out.extend_from_slice(b"{}"),
                        _ => out.extend_from_slice(b"null"),
                    }
                }
                out.push(b']');
            }
            Some(_) => {
                key(&mut out, "primitives");
                out.extend_from_slice(b"null");
            }
        }
        out.push(b'}');
    }
    out.extend_from_slice(b"]}");
    Some(out)
}

// ---- 変形（_apply_wheelstyle_morph_to_glb の対象ごとの繰り返し） ----

struct Target<'p> {
    mesh: usize,
    primitive: usize,
    payload: usize,
    group: i64,
    offset: Option<i64>,
    source_name: &'p str,
    fallback_name: &'p str,
    diameter_weight: f64,
    width_weight: f64,
    identity_wheel: &'p str,
    wheel: &'p str,
    axle: &'p str,
}

struct Fit {
    baseline: Vec<f64>,
    rms: f64,
    maximum: f64,
    affine: [f64; 12],
    candidate: usize,
}

struct Morph<'p, 's> {
    stage: &'s mut Stage,
    targets: Vec<Target<'p>>,
    payloads: Vec<&'p [u8]>,
    geometries: Vec<Option<Vec<StageGeometry>>>,
    fits: Vec<Option<Fit>>,
}

fn primitive_of<'v, 'a>(tree: &'v Value<'a>, mesh: usize, primitive: usize) -> R<&'v Value<'a>> {
    let meshes = array(tree.get("meshes"))?;
    let found = array(meshes.get(mesh).ok_or(Skip)?.get("primitives"))?.get(primitive).ok_or(Skip)?;
    object(found)?;
    Ok(found)
}

fn mesh_mut<'v>(tree: &'v mut Value<'static>, mesh: usize) -> R<&'v mut Value<'static>> {
    match tree.get_mut("meshes") {
        Some(Value::Array(meshes)) => meshes.get_mut(mesh).ok_or(Skip),
        _ => Err(Skip),
    }
}

fn primitive_mut<'v>(tree: &'v mut Value<'static>, mesh: usize, primitive: usize) -> R<&'v mut Value<'static>> {
    match mesh_mut(tree, mesh)?.get_mut("primitives") {
        Some(Value::Array(primitives)) => primitives.get_mut(primitive).ok_or(Skip),
        _ => Err(Skip),
    }
}

impl<'p, 's> Morph<'p, 's> {
    fn ensure_geometries(&mut self, payload: usize) -> R<()> {
        if self.geometries.get(payload).ok_or(Skip)?.is_none() {
            let found = stage_extract(self.payloads.get(payload).ok_or(Skip)?).ok_or(Skip)?;
            self.geometries[payload] = Some(found);
        }
        Ok(())
    }

    fn geometry(&self, payload: usize, candidate: usize) -> R<&StageGeometry> {
        self.geometries.get(payload).and_then(|slot| slot.as_ref()).and_then(|list| list.get(candidate)).ok_or(Skip)
    }

    /// fit_target：原本の形の候補を選び、原本の基準の位置→GLB の位置のアフィン変換を当てはめる（結果を覚える）。
    fn fit_target(&mut self, at: usize) -> R<()> {
        if self.fits.get(at).ok_or(Skip)?.is_some() {
            return Ok(());
        }
        let payload = self.targets[at].payload;
        self.ensure_geometries(payload)?;
        let target = &self.targets[at];
        let tree = &self.stage.tree;
        let bin = &self.stage.bin;
        let primitive = primitive_of(tree, target.mesh, target.primitive)?;
        let attributes = match primitive.get("attributes") {
            Some(attributes @ Value::Object(_)) => attributes,
            _ => return Err(Skip),
        };
        let baseline = read_vec3(tree, bin, attributes.get("POSITION"))?;
        let vertex_count = baseline.len() / 3;
        let indices = match primitive.get("indices") {
            None | Some(Value::Null) => None,
            Some(value) => Some(value),
        };
        let mut triangle_count = 0i64;
        let mut index_component = 0i64;
        if let Some(reference) = indices {
            let accessors = array(tree.get("accessors"))?;
            let accessor = &accessors[index_in(Some(reference), accessors.len())?];
            object(accessor)?;
            let count = int_or_zero(accessor.get("count"))?;
            if count < 0 {
                return Err(Skip);
            }
            triangle_count = count / 3;
            if target.offset.is_some() {
                index_component = exact_int(accessor.get("componentType"))?;
            }
        }
        let geometries = self.geometries[payload].as_ref().ok_or(Skip)?;
        let mut candidates: Vec<usize> = Vec::new();
        match target.offset {
            Some(offset) => {
                // 原本のメッシュの位置の証拠がある GLB：位置・整理した番号・頂点の数が同じ 1 つだけ
                if offset < 0 || indices.is_none() || (index_component != 5123 && index_component != 5125) {
                    return Err(Skip);
                }
                let glb_indices = read_indices(tree, bin, indices, index_component)?;
                let selected: Vec<usize> = (0..geometries.len())
                    .filter(|&i| geometries[i].source_mesh_offset == offset as u64)
                    .collect();
                if selected.len() != 1 {
                    return Err(Skip);
                }
                let candidate = &geometries[selected[0]];
                if (!target.source_name.is_empty() && !casefold_eq(&candidate.name, target.source_name)?)
                    || candidate.vertex_count != vertex_count
                    || candidate.clean != glb_indices
                {
                    return Err(Skip);
                }
                candidates = selected;
            }
            None => {
                let selected: Vec<usize> = (0..geometries.len())
                    .filter(|&i| geometries[i].vertex_count == vertex_count && geometries[i].triangle_count == triangle_count)
                    .collect();
                for &i in selected.iter() {
                    if casefold_eq(&geometries[i].name, target.fallback_name)? {
                        candidates.push(i);
                    }
                }
                if candidates.is_empty() {
                    candidates = selected;
                }
            }
        }
        if candidates.is_empty() {
            return Err(Skip);
        }
        let mut best: Option<(f64, f64, [f64; 12], usize)> = None;
        for &i in candidates.iter() {
            let (affine, rms, maximum) = stage_affine_fit(&geometries[i].base_positions, &baseline).ok_or(Skip)?;
            if !rms.is_finite() || !maximum.is_finite() {
                return Err(Skip);
            }
            let better = match &best {
                None => true,
                Some((best_rms, best_max, _, _)) => rms < *best_rms || (rms == *best_rms && maximum < *best_max),
            };
            if better {
                best = Some((rms, maximum, affine, i));
            }
        }
        let (rms, maximum, affine, candidate) = best.ok_or(Skip)?;
        self.fits[at] = Some(Fit { baseline, rms, maximum, affine, candidate });
        Ok(())
    }

    fn degenerate(&self, at: usize) -> R<bool> {
        let fit = self.fits[at].as_ref().ok_or(Skip)?;
        let geometry = self.geometry(self.targets[at].payload, fit.candidate)?;
        stage_source_degenerate(&geometry.base_positions).ok_or(Skip)
    }

    /// instance_affine：同じホイールの配置で、形が平面・直線でないメッシュの当てはめ（誤差が最小の物）。
    fn instance_affine(&mut self, group: i64) -> R<Option<[f64; 12]>> {
        let mut best: Option<(f64, f64, [f64; 12])> = None;
        for at in 0..self.targets.len() {
            if self.targets[at].group != group {
                continue;
            }
            self.fit_target(at)?;
            if self.degenerate(at)? {
                continue;
            }
            let fit = self.fits[at].as_ref().ok_or(Skip)?;
            let better = match &best {
                None => true,
                Some((rms, maximum, _)) => fit.rms < *rms || (fit.rms == *rms && fit.maximum < *maximum),
            };
            if better {
                best = Some((fit.rms, fit.maximum, fit.affine));
            }
        }
        Ok(best.map(|(_, _, affine)| affine))
    }

    fn run(&mut self, source: &str, out: &mut Vec<u8>) -> R<()> {
        out.push(b'[');
        for at in 0..self.targets.len() {
            self.fit_target(at)?;
            let (mut rms, mut maximum, mut affine, candidate_index) = {
                let fit = self.fits[at].as_ref().ok_or(Skip)?;
                (fit.rms, fit.maximum, fit.affine, fit.candidate)
            };
            let mut used_reference = false;
            if self.degenerate(at)? {
                if let Some(reference) = self.instance_affine(self.targets[at].group)? {
                    let fit = self.fits[at].as_ref().ok_or(Skip)?;
                    let geometry = self.geometry(self.targets[at].payload, candidate_index)?;
                    let (ref_rms, ref_max) = stage_affine_errors(&reference, &geometry.base_positions, &fit.baseline).ok_or(Skip)?;
                    if ref_rms <= 5e-4 && ref_max <= 2e-3 {
                        affine = reference;
                        rms = ref_rms;
                        maximum = ref_max;
                        used_reference = true;
                    }
                }
            }
            let target = &self.targets[at];
            let (mesh_index, primitive_index) = (target.mesh, target.primitive);
            let geometry = self
                .geometries
                .get(target.payload)
                .and_then(|slot| slot.as_ref())
                .and_then(|list| list.get(candidate_index))
                .ok_or(Skip)?;
            let fit = self.fits[at].as_ref().ok_or(Skip)?;
            let tree = &mut self.stage.tree;
            let bin = &mut self.stage.bin;
            let vertex_count = fit.baseline.len() / 3;
            let flags = geometry.bucket_flags as i64;
            {
                let extras = extras_mut(primitive_mut(tree, mesh_index, primitive_index)?)?;
                put(extras, "lo4_wheel_material_id", Value::Int(geometry.material_id));
                put(extras, "lo4_wheel_material_name", owned(&geometry.material_name));
                let extras = extras_mut(mesh_mut(tree, mesh_index)?)?;
                put(extras, "lo4_wheel_material_id", Value::Int(geometry.material_id));
                put(extras, "lo4_wheel_material_name", owned(&geometry.material_name));
            }
            if !(rms <= 5e-4 && maximum <= 2e-3) {
                return Err(Skip);
            }
            let shadow_only = geometry.name == "Shadow"
                && geometry.material_id == -1
                && (flags & 0x08) != 0
                && (flags & 0x10) == 0
                && geometry.normals.is_none();
            let mut kind = 0i64;
            let mut changed = 0u64;
            let mut normal_updated = false;
            if shadow_only {
                let extras = extras_mut(mesh_mut(tree, mesh_index)?)?;
                put(extras, "lo4_wheel_render_pass_bucket_flags", Value::Int(flags));
                put(extras, "lo4_wheel_render_pass_original_mesh_name", owned(&geometry.name));
                hide_render_pass(tree, mesh_index, "original-shadow-only")?;
                kind = 1;
            } else if flags & 0x04 != 0 {
                let extras = extras_mut(mesh_mut(tree, mesh_index)?)?;
                put(extras, "lo4_wheel_render_pass_bucket_flags", Value::Int(flags));
                hide_render_pass(tree, mesh_index, "transparent-static-view")?;
                kind = 2;
            } else {
                let (morphed, moved) =
                    stage_morph_positions(geometry, target.diameter_weight, target.width_weight, &affine, &fit.baseline).ok_or(Skip)?;
                if moved == 0 {
                    return Err(Skip);
                }
                changed = moved;
                let (position, normal) = {
                    let primitive = primitive_of(tree, mesh_index, primitive_index)?;
                    let attributes = primitive.get("attributes").ok_or(Skip)?;
                    let normal = match attributes.get("NORMAL") {
                        None => None,
                        Some(value) => Some(value.clone()),
                    };
                    (exact_int(attributes.get("POSITION"))?, normal)
                };
                write_vec3(tree, bin, position, &morphed)?;
                if let (Some(normal), true) = (normal, geometry.normals.is_some()) {
                    let baseline_normals = read_vec3(tree, bin, Some(&normal))?;
                    if baseline_normals.len() != geometry.vertex_count * 3 {
                        return Err(Skip);
                    }
                    if let Some(mapped) =
                        stage_morph_normals(geometry, target.diameter_weight, target.width_weight, &baseline_normals).ok_or(Skip)?
                    {
                        write_vec3(tree, bin, exact_int(Some(&normal))?, &mapped)?;
                        normal_updated = true;
                    }
                }
                let extras = extras_mut(mesh_mut(tree, mesh_index)?)?;
                put(extras, "lo4_wheel_morph_source", owned(source));
                put(extras, "lo4_wheel_morph_identity_wheel", owned(target.identity_wheel));
                put(extras, "lo4_wheel_morph_wheel", owned(target.wheel));
                put(extras, "lo4_wheel_morph_axle", owned(target.axle));
                put(extras, "lo4_wheel_render_pass_bucket_flags", Value::Int(flags));
                let extras = extras_mut(primitive_mut(tree, mesh_index, primitive_index)?)?;
                put(extras, "lo4_wheel_morph_source", owned(source));
                put(extras, "lo4_wheel_morph_identity_wheel", owned(target.identity_wheel));
                put(extras, "lo4_wheel_morph_wheel", owned(target.wheel));
                put(extras, "lo4_wheel_morph_axle", owned(target.axle));
                put(extras, "lo4_wheel_render_pass_bucket_flags", Value::Int(flags));
            }
            if at > 0 {
                out.push(b',');
            }
            out.extend_from_slice(b"{\"kind\":");
            json::write_int(out, kind);
            out.extend_from_slice(b",\"rms\":");
            let mut ok = json::write_float(out, rms, false);
            out.extend_from_slice(b",\"max\":");
            ok = ok && json::write_float(out, maximum, false);
            out.extend_from_slice(b",\"translation\":[");
            for c in 0..3 {
                if c > 0 {
                    out.push(b',');
                }
                ok = ok && json::write_float(out, affine[9 + c], false);
            }
            out.extend_from_slice(b"],\"vertices\":");
            json::write_int(out, vertex_count as i64);
            out.extend_from_slice(b",\"changed\":");
            json::write_int(out, changed as i64);
            out.extend_from_slice(b",\"flags\":");
            json::write_int(out, flags);
            out.extend_from_slice(if normal_updated { b",\"normal\":true" } else { b",\"normal\":false" });
            out.extend_from_slice(if used_reference { b",\"reference\":true}" } else { b",\"reference\":false}" });
            if !ok {
                return Err(Skip);
            }
        }
        out.push(b']');
        Ok(())
    }
}

/// `str(extras.get("lo4_role") or "")`（文字列でない真の値は扱わない）。
fn role_text(extras: &Value<'_>) -> R<String> {
    match extras.get("lo4_role") {
        None => Ok(String::new()),
        Some(Value::Str(found)) => Ok(String::from(found.as_str())),
        Some(value) if !value.truthy() => Ok(String::new()),
        Some(_) => Err(Skip),
    }
}

/// extras の「許可面」「投影面」を元の値の記録に写して 0 にする。
fn zero_sides(extras: &mut Value<'static>, key: &'static str, original_key: &'static str) {
    if let Some(value) = extras.get(key).cloned() {
        put(extras, original_key, value);
        put(extras, key, Value::Int(0));
    }
}

/// _hide_wheelstyle_render_pass：メッシュと、それを指すノードを表示しない役割にし、元の役割・面を記録する。
fn hide_render_pass(tree: &mut Value<'static>, mesh_index: usize, filter: &'static str) -> R<()> {
    let previous_role = {
        let mesh = mesh_mut(tree, mesh_index)?;
        match mesh.get("primitives") {
            Some(Value::Array(primitives)) if primitives.len() == 1 => {}
            _ => return Err(Skip),
        }
        let extras = extras_mut(mesh)?;
        let previous_role = role_text(extras)?;
        put(extras, "lo4_wheel_render_pass_filter", owned(filter));
        let flags = int_or_zero(extras.get("lo4_wheel_render_pass_bucket_flags"))?;
        put(extras, "lo4_wheel_render_pass_bucket_flags", Value::Int(flags));
        put(extras, "lo4_wheel_render_pass_original_role", owned(&previous_role));
        zero_sides(extras, "lo4_allowed_sides", "lo4_wheel_render_pass_original_allowed_sides");
        zero_sides(extras, "lo4_projection_sides", "lo4_wheel_render_pass_original_projection_sides");
        put(extras, "lo4_role", owned("hidden"));
        previous_role
    };
    let nodes = match tree.get_mut("nodes") {
        Some(Value::Array(nodes)) => nodes,
        _ => return Ok(()),
    };
    for node in nodes.iter_mut() {
        if !matches!(node, Value::Object(_)) {
            continue;
        }
        match node.get("mesh") {
            None | Some(Value::Null) | Some(Value::Str(_)) | Some(Value::Array(_)) | Some(Value::Object(_)) => continue,
            Some(Value::Int(found)) => {
                if *found != mesh_index as i64 {
                    continue;
                }
            }
            Some(_) => return Err(Skip), // 小数・真偽値は Python の == で整数と等しくなりうる
        }
        let extras = extras_mut(node)?;
        if extras.get("lo4_wheel_render_pass_original_role").is_none() {
            let role = match extras.get("lo4_role") {
                None => previous_role.clone(),
                Some(Value::Str(found)) if !found.as_str().is_empty() => String::from(found.as_str()),
                Some(value) if !value.truthy() => previous_role.clone(),
                Some(_) => return Err(Skip),
            };
            put(extras, "lo4_wheel_render_pass_original_role", owned(&role));
        }
        put(extras, "lo4_wheel_render_pass_filter", owned(filter));
        zero_sides(extras, "lo4_allowed_sides", "lo4_wheel_render_pass_original_allowed_sides");
        zero_sides(extras, "lo4_projection_sides", "lo4_wheel_render_pass_original_projection_sides");
        put(extras, "lo4_role", owned("hidden"));
    }
    Ok(())
}

fn morph(stage: &mut Stage, params: &[u8], payloads: Vec<&[u8]>) -> R<Vec<u8>> {
    let parsed = json::parse(params).ok_or(Skip)?;
    let source = text(parsed.get("source"))?;
    let mut targets = Vec::new();
    for row in array(parsed.get("targets"))?.iter() {
        let payload = exact_int(row.get("payload"))?;
        let mesh = exact_int(row.get("mesh"))?;
        let primitive = exact_int(row.get("primitive"))?;
        if payload < 0 || payload as usize >= payloads.len() || mesh < 0 || primitive < 0 {
            return Err(Skip);
        }
        targets.push(Target {
            mesh: mesh as usize,
            primitive: primitive as usize,
            payload: payload as usize,
            group: exact_int(row.get("group"))?,
            offset: match row.get("offset") {
                None | Some(Value::Null) => None,
                value => Some(exact_int(value)?),
            },
            source_name: text(row.get("source_name"))?,
            fallback_name: text(row.get("fallback_name"))?,
            diameter_weight: number(row.get("diameter_weight"))?,
            width_weight: number(row.get("width_weight"))?,
            identity_wheel: text(row.get("identity_wheel"))?,
            wheel: text(row.get("wheel"))?,
            axle: text(row.get("axle"))?,
        });
    }
    let count = targets.len();
    let mut geometries = Vec::with_capacity(payloads.len());
    geometries.resize_with(payloads.len(), || None);
    let mut fits = Vec::with_capacity(count);
    fits.resize_with(count, || None);
    let mut state = Morph { stage, targets, payloads, geometries, fits };
    let mut out = Vec::with_capacity(256 * count + 16);
    state.run(source, &mut out)?;
    Ok(out)
}

// ---- GameDB の配置（_apply_gamedb_wheel_placement の、メッシュ 1 つを動かす所） ----

/// 動かした頂点の数（0 以上）。動かす POSITION が無ければ -1。
fn shift(stage: &mut Stage, params: &[u8]) -> R<i64> {
    let parsed = json::parse(params).ok_or(Skip)?;
    let mesh_index = exact_int(parsed.get("mesh"))?;
    if mesh_index < 0 {
        return Err(Skip);
    }
    let mesh_index = mesh_index as usize;
    let delta_values = array(parsed.get("delta"))?;
    if delta_values.len() != 3 {
        return Err(Skip);
    }
    let delta = [number(delta_values.first())?, number(delta_values.get(1))?, number(delta_values.get(2))?];
    let revision = exact_int(parsed.get("revision"))?;
    let source = text(parsed.get("source"))?;
    let source_wheel = text(parsed.get("source_wheel"))?;
    let wheel = text(parsed.get("wheel"))?;
    // primitive ごとの POSITION の accessor（辞書でない primitive・attributes は Python も読み飛ばす）
    let mut positions: Vec<i64> = Vec::new();
    {
        let meshes = array(stage.tree.get("meshes"))?;
        let mesh = meshes.get(mesh_index).ok_or(Skip)?;
        object(mesh)?;
        if let Some(Value::Array(primitives)) = mesh.get("primitives") {
            for primitive in primitives.iter() {
                if let (Value::Object(_), Some(Value::Object(attributes))) = (primitive, primitive.get("attributes")) {
                    if let Some((_, value)) = attributes.iter().find(|(name, _)| name.as_str() == "POSITION") {
                        positions.push(exact_int(Some(value))?);
                    }
                }
            }
        }
    }
    let mut mesh_vertices = 0i64;
    let mut changed = false;
    for accessor_index in positions {
        if let Some((_, previous)) = stage.shifted.iter().find(|(index, _)| *index == accessor_index) {
            // np.allclose(previous, delta, atol=1e-12, rtol=0.0) でなければ Python は例外にする
            if !(0..3).all(|c| (previous[c] - delta[c]).abs() <= 1e-12) {
                return Err(Skip);
            }
            continue;
        }
        let index_value = Value::Int(accessor_index);
        let mut values = read_vec3(&stage.tree, &stage.bin, Some(&index_value))?;
        for row in values.chunks_exact_mut(3) {
            row[0] += delta[0];
            row[1] += delta[1];
            row[2] += delta[2];
        }
        write_vec3(&mut stage.tree, &mut stage.bin, accessor_index, &values)?;
        stage.shifted.push((accessor_index, delta));
        mesh_vertices += (values.len() / 3) as i64;
        changed = true;
    }
    if !changed {
        return Ok(-1);
    }
    let extras = extras_mut(mesh_mut(&mut stage.tree, mesh_index)?)?;
    put(extras, "lo4_wheel_gamedb_placement_revision", Value::Int(revision));
    put(extras, "lo4_wheel_gamedb_placement_source", owned(source));
    put(extras, "lo4_wheel_gamedb_placement_source_wheel", owned(source_wheel));
    put(extras, "lo4_wheel_gamedb_placement_wheel", owned(wheel));
    put(extras, "lo4_wheel_gamedb_placement_translation_glb", Value::Array(delta.iter().map(|v| Value::Float(*v)).collect()));
    Ok(mesh_vertices)
}

// ---- 書き出し（drop_hidden_meshes・seal・_write_glb） ----

fn finish(stage: &mut Stage) -> R<()> {
    let (packed, info) = compact::drop_hidden_meshes(&mut stage.tree, &stage.bin).ok_or(Skip)?;
    if !doc::seal(&mut stage.tree) {
        return Err(Skip);
    }
    stage.result_json = glb::dump(&stage.tree, true).ok_or(Skip)?;
    stage.result_bin = packed;
    stage.info = info;
    stage.finished = true;
    Ok(())
}

fn padded(len: usize) -> usize {
    len + (4 - len % 4) % 4
}

/// 出来上がりの GLB の長さ（glb::assemble と同じ形）。
fn result_len(stage: &Stage) -> usize {
    12 + 8 + padded(stage.result_json.len()) + 8 + padded(stage.result_bin.len())
}

/// 出来上がりの GLB を out へ組み立てる（glb::assemble と同じバイト列）。
///
/// # Safety
/// out は result_len(stage) バイトの書ける領域を指すこと。
unsafe fn assemble_into(stage: &Stage, out: *mut u8) {
    let total = result_len(stage);
    let json_len = padded(stage.result_json.len());
    let bin_len = padded(stage.result_bin.len());
    let mut at = 0usize;
    let mut write = |bytes: &[u8]| {
        if !bytes.is_empty() {
            core::ptr::copy_nonoverlapping(bytes.as_ptr(), out.add(at), bytes.len());
        }
        at += bytes.len();
    };
    write(b"glTF");
    write(&2u32.to_le_bytes());
    write(&(total as u32).to_le_bytes());
    write(&(json_len as u32).to_le_bytes());
    write(b"JSON");
    write(&stage.result_json);
    write(&b"   "[..json_len - stage.result_json.len()]);
    write(&(bin_len as u32).to_le_bytes());
    write(b"BIN\0");
    write(&stage.result_bin);
    write(&[0u8; 3][..bin_len - stage.result_bin.len()]);
}

// ---- C の窓口 ----

/// 車体の GLB を開く。data は Python が lo4_wheel_stage_close まで持ち続けること。扱わない GLB は null。
///
/// # Safety
/// data は len バイトの読める領域を指し、lo4_wheel_stage_close まで変わらないこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_open(data: *const u8, len: usize) -> *mut Stage {
    if data.is_null() {
        return core::ptr::null_mut();
    }
    let input: &'static [u8] = core::slice::from_raw_parts(data, len);
    match open(input) {
        Some(stage) => Box::into_raw(stage),
        None => core::ptr::null_mut(),
    }
}

/// 決め方が読む小さな文書（JSON）を作り、部品の中に置く。戻り値は長さ（lo4_wheel_stage_take の which = 2 で受け取る）、
/// 負は扱わない。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_plan(stage: *mut Stage) -> i64 {
    if stage.is_null() {
        return -1;
    }
    let stage = &mut *stage;
    match plan(&stage.tree) {
        Some(text) => {
            stage.text = text;
            stage.text.len() as i64
        }
        None => -1,
    }
}

/// 対象の primitive を変形する。params は JSON（{"source":…,"targets":[…]}）、payloads・sizes は原本の ModelBin
/// （count 個）。戻り値は結果の JSON の長さ（which = 2 で受け取る）、負は扱わない（文書は書きかけなので、段を
/// 今までの処理でやり直すこと）。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物。params は params_len バイト、payloads・sizes は count 個で、
/// payloads[i] は sizes[i] バイトの読める領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_morph(
    stage: *mut Stage,
    params: *const u8,
    params_len: usize,
    payloads: *const *const u8,
    sizes: *const usize,
    count: usize,
) -> i64 {
    if stage.is_null() || params.is_null() || (count > 0 && (payloads.is_null() || sizes.is_null())) {
        return -1;
    }
    let stage = &mut *stage;
    if stage.failed {
        return -1;
    }
    let params = core::slice::from_raw_parts(params, params_len);
    let mut inputs: Vec<&[u8]> = Vec::with_capacity(count);
    for i in 0..count {
        let pointer = *payloads.add(i);
        let size = *sizes.add(i);
        if pointer.is_null() {
            if size != 0 {
                return -1;
            }
            inputs.push(&[]);
        } else {
            inputs.push(core::slice::from_raw_parts(pointer, size));
        }
    }
    match morph(stage, params, inputs) {
        Ok(text) => {
            stage.text = text;
            stage.text.len() as i64
        }
        Err(Skip) => {
            stage.failed = true;
            -2
        }
    }
}

/// GameDB の配置で、メッシュ 1 つの POSITION を動かす。params は JSON（{"mesh","delta","revision","source",
/// "source_wheel","wheel"}）。戻り値は動かした頂点の数、動かす物が無ければ -1、扱わなければ -2。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物。params は params_len バイト。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_shift(stage: *mut Stage, params: *const u8, params_len: usize) -> i64 {
    if stage.is_null() || params.is_null() {
        return -2;
    }
    let stage = &mut *stage;
    if stage.failed {
        return -2;
    }
    match shift(stage, core::slice::from_raw_parts(params, params_len)) {
        Ok(vertices) => vertices,
        Err(Skip) => {
            stage.failed = true;
            -2
        }
    }
}

/// 表示しないメッシュを除き、独立した名前に戻して GLB を組み立てる。戻り値は GLB の長さ（which = 0 で受け取る。
/// 除いた記録は which = 1）、負は扱わない。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_finish(stage: *mut Stage) -> i64 {
    if stage.is_null() {
        return -1;
    }
    let stage = &mut *stage;
    if stage.failed {
        return -1;
    }
    stage.failed = true; // 木は書き出しの形になったので、もう使わない
    match finish(stage) {
        Ok(()) if result_len(stage) <= u32::MAX as usize => result_len(stage) as i64,
        _ => -2,
    }
}

/// 部品の中の結果を写す。which：0 = GLB、1 = 表示しないメッシュを除いた記録（JSON）、2 = 直前の plan・morph の JSON。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_take(stage: *mut Stage, which: u32, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if stage.is_null() {
        return -1;
    }
    let stage = &*stage;
    let data: &[u8] = match which {
        0 => {
            if !stage.finished {
                return -1;
            }
            let total = result_len(stage);
            if !needed.is_null() {
                *needed = total;
            }
            if total > cap || out.is_null() {
                return -3;
            }
            assemble_into(stage, out);
            return total as i64;
        }
        1 => &stage.info,
        2 => &stage.text,
        _ => return -1,
    };
    copy_out(data, out, cap, needed)
}

/// 開いた段を捨てる。
///
/// # Safety
/// stage は lo4_wheel_stage_open が返した物で、まだ捨てていないこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_stage_close(stage: *mut Stage) {
    if !stage.is_null() {
        drop(Box::from_raw(stage));
    }
}
