//! 車体の形の GLB から、読み手の無い UV の組を外し、同じ中身の UV の組を 1 つにまとめる（2026-11-29）。
//!
//! tools/livery/glb_texcoord_prune.prune_document と同じ判定・同じ順・同じバイト列。頂点を詰める段（glb_quantize.rs）の
//! 最後に、詰めた文書と BIN に対して行う。外す物・まとめる物・触らない物の決まりは glb_texcoord_prune.py の説明のとおり。
//!
//! 戻り：Ok(Some(詰め直した BIN))・Ok(None)（外す物が無い・骨組みや動きがある。文書は変えない）・
//! Err（Python と同じ結果を保てない形。呼び出し側は Python の処理で全部をやり直す）。

use alloc::collections::BTreeSet;
use alloc::string::String;
use alloc::vec::Vec;

use crate::glb_quantize::{follows_wheel, is_wheel_mesh, text_extra};
use crate::json::{self, Str, Value};

pub struct Unsupported;
type R<T> = Result<T, Unsupported>;

const PART_AO_KEY: &str = "lo4fh6_part_ao";
const RECORD_KEY: &str = "lo4fh6_texcoord_pruned";

/// Python の `x or []`（無い・偽なら空、並びでなければ扱わない）。
fn items<'v, 'a>(value: Option<&'v Value<'a>>) -> R<&'v [Value<'a>]> {
    match value {
        None => Ok(&[]),
        Some(Value::Array(list)) => Ok(list.as_slice()),
        Some(other) if !other.truthy() => Ok(&[]),
        Some(_) => Err(Unsupported),
    }
}

/// Python の `value == 0`（無ければ 0 とみなす）。
fn eq_zero(value: Option<&Value<'_>>) -> bool {
    match value {
        None => true,
        Some(Value::Int(v)) => *v == 0,
        Some(Value::Float(v)) => *v == 0.0,
        Some(Value::Bool(v)) => !*v,
        _ => false,
    }
}

/// ASCII の小文字（ASCII でなければ扱わない。Python の _ascii）。
fn lower_ascii(text: &str) -> R<String> {
    if !text.is_ascii() {
        return Err(Unsupported);
    }
    Ok(text.to_ascii_lowercase())
}

/// Python の _uv_number（TEXCOORD_ の後ろが ASCII の数字だけ）。
fn uv_number(name: &str) -> R<Option<u64>> {
    let Some(suffix) = name.strip_prefix("TEXCOORD_") else { return Ok(None) };
    if suffix.is_empty() || !suffix.bytes().all(|b| b.is_ascii_digit()) {
        return Ok(None);
    }
    let digits = suffix.trim_start_matches('0');
    if digits.len() > 18 {
        return Err(Unsupported);
    }
    Ok(Some(digits.bytes().fold(0u64, |acc, b| acc * 10 + (b - b'0') as u64)))
}

fn index_in(value: &Value<'_>, count: usize) -> R<usize> {
    match value {
        Value::Int(v) if *v >= 0 && (*v as usize) < count => Ok(*v as usize),
        _ => Err(Unsupported),
    }
}

fn set<'a>(holder: &mut Value<'a>, key: &'static str, value: Value<'a>) -> R<()> {
    if holder.set(Str::Raw(key), value) { Ok(()) } else { Err(Unsupported) }
}

/// 部品の陰の記録の models（小文字）。記録が無ければ空、形が違えば None（TEXCOORD_2 を外さない）。
fn part_ao_models(document: &Value<'_>) -> R<Option<BTreeSet<String>>> {
    let mut found = BTreeSet::new();
    for scene in items(document.get("scenes"))? {
        let Some(extras @ Value::Object(_)) = scene.get("extras") else { continue };
        let Some(record) = extras.get(PART_AO_KEY) else { continue };
        let models = match record {
            Value::Object(_) => match (record.get("version"), record.get("uv_channel"), record.get("models")) {
                (Some(Value::Int(1)), Some(Value::Int(2)), Some(Value::Object(models))) => models,
                _ => return Ok(None),
            },
            _ => return Ok(None),
        };
        for (name, _) in models.iter() {
            found.insert(lower_ascii(name.as_str())?);
        }
    }
    Ok(Some(found))
}

/// tools/livery/glb_texcoord_prune.prune_document と同じ。
pub fn prune(document: &mut Value<'_>, binary: &[u8]) -> R<Option<Vec<u8>>> {
    if document.get("skins").map(|v| v.truthy()).unwrap_or(false)
        || document.get("animations").map(|v| v.truthy()).unwrap_or(false)
    {
        return Ok(None);
    }
    let accessor_count = match document.get("accessors") {
        Some(Value::Array(list)) => list.len(),
        _ => return Err(Unsupported),
    };
    let view_count = match document.get("bufferViews") {
        Some(Value::Array(list)) => list.len(),
        _ => return Err(Unsupported),
    };
    match document.get("buffers") {
        Some(Value::Array(list)) if list.len() == 1 => {}
        _ => return Err(Unsupported),
    }
    let mesh_count = match document.get("meshes") {
        Some(Value::Array(list)) => list.len(),
        _ => return Err(Unsupported),
    };
    items(document.get("nodes"))?;

    // 形の確かめ（書き換えを始める前に済ませる。Python で None になる形はすべて扱わない）
    let mut view_spans: Vec<(usize, usize)> = Vec::with_capacity(view_count);
    for view in document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?.iter() {
        if !matches!(view, Value::Object(_)) || !eq_zero(view.get("buffer")) {
            return Err(Unsupported);
        }
        let offset = match view.get("byteOffset") {
            None => 0,
            Some(Value::Int(v)) if *v >= 0 => *v as usize,
            _ => return Err(Unsupported),
        };
        let length = match view.get("byteLength") {
            Some(Value::Int(v)) if *v >= 0 => *v as usize,
            _ => return Err(Unsupported),
        };
        if offset.checked_add(length).map(|end| end > binary.len()).unwrap_or(true) {
            return Err(Unsupported);
        }
        view_spans.push((offset, length));
    }
    let accessors = document.get("accessors").and_then(|v| v.as_array()).ok_or(Unsupported)?;
    for accessor in accessors.iter() {
        if !matches!(accessor, Value::Object(_)) || accessor.get("sparse").is_some() {
            return Err(Unsupported);
        }
        if let Some(view) = accessor.get("bufferView") {
            index_in(view, view_count)?;
        }
    }
    for image in items(document.get("images"))? {
        if let (Value::Object(_), Some(view)) = (image, image.get("bufferView")) {
            index_in(view, view_count)?;
        }
    }
    for mesh in document.get("meshes").and_then(|v| v.as_array()).ok_or(Unsupported)?.iter() {
        if !matches!(mesh, Value::Object(_)) {
            return Err(Unsupported);
        }
        for primitive in items(mesh.get("primitives"))? {
            if !matches!(primitive, Value::Object(_)) {
                return Err(Unsupported);
            }
            match primitive.get("attributes") {
                None => {}
                Some(Value::Object(attributes)) => {
                    for (_, index) in attributes.iter() {
                        index_in(index, accessor_count)?;
                    }
                }
                Some(_) => return Err(Unsupported),
            }
            match primitive.get("indices") {
                None if accessor_count > 0 => {}
                None => return Err(Unsupported),
                Some(index) => {
                    index_in(index, accessor_count)?;
                }
            }
            for target in items(primitive.get("targets"))? {
                let Value::Object(entries) = target else { return Err(Unsupported) };
                for (_, index) in entries.iter() {
                    index_in(index, accessor_count)?;
                }
            }
        }
    }
    let models = part_ao_models(document)?;
    let mut node_extras: Vec<Vec<&Value<'_>>> = alloc::vec![Vec::new(); mesh_count];
    for node in items(document.get("nodes"))? {
        if let (Value::Object(_), Some(Value::Int(mesh))) = (node, node.get("mesh")) {
            if *mesh >= 0 && (*mesh as usize) < mesh_count {
                if let Some(extras) = node.get("extras") {
                    node_extras[*mesh as usize].push(extras);
                }
            }
        }
    }
    let views = document.get("bufferViews").and_then(|v| v.as_array()).ok_or(Unsupported)?;

    // accessor の形（比べる鍵の JSON）と、区画のバイト列。区画が無ければ None（まとめない）
    let content = |index: usize| -> R<Option<(Vec<u8>, &[u8])>> {
        let accessor = &accessors[index];
        let Some(view_value) = accessor.get("bufferView") else { return Ok(None) };
        let view_index = index_in(view_value, view_count)?;
        let view = &views[view_index];
        let (offset, length) = view_spans[view_index];
        let field = |key: &str| accessor.get(key).cloned().unwrap_or(Value::Null);
        let shape = Value::Array(alloc::vec![
            field("componentType"),
            field("type"),
            field("count"),
            Value::Bool(accessor.get("normalized").map(|v| v.truthy()).unwrap_or(false)),
            accessor.get("byteOffset").cloned().unwrap_or(Value::Int(0)),
            view.get("byteStride").cloned().unwrap_or(Value::Null),
            Value::Int(length as i64),
            field("extras"),
            field("min"),
            field("max"),
        ]);
        let mut text = Vec::new();
        if !json::write_compact(&mut text, &shape, true) {
            return Err(Unsupported);
        }
        Ok(Some((text, &binary[offset..offset + length])))
    };

    // 外す・まとめる属性を決める（まだ書き換えない）
    let mut counts = [0i64; 3]; // TEXCOORD_4 以降・陰の記録に無い TEXCOORD_2・まとめた組
    let mut touched: BTreeSet<usize> = BTreeSet::new();
    let mut plans: Vec<(usize, usize, Vec<(Str<'static>, usize)>)> = Vec::new();
    let meshes = document.get("meshes").and_then(|v| v.as_array()).ok_or(Unsupported)?;
    for (mesh_index, mesh) in meshes.iter().enumerate() {
        if is_wheel_mesh(mesh).map_err(|_| Unsupported)? || follows_wheel(mesh).map_err(|_| Unsupported)? {
            continue;
        }
        if let Some(extras @ Value::Object(_)) = mesh.get("extras") {
            if let Some(part) = text_extra(extras, "lo4fh6_part_type", "lo4_part_type") {
                let part = lower_ascii(part)?;
                if part.starts_with("tire") || part.starts_with("wheel") {
                    continue;
                }
            }
        }
        let mut base = String::new();
        let mut sources: Vec<&Value<'_>> = Vec::new();
        if let Some(extras) = mesh.get("extras") {
            sources.push(extras);
        }
        sources.extend(node_extras[mesh_index].iter().copied());
        for extras in sources {
            if !matches!(extras, Value::Object(_)) {
                continue;
            }
            if let Some(value) = text_extra(extras, "lo4fh6_original_modelbin_basename", "lo4_original_modelbin_basename") {
                if !value.is_empty() {
                    base = lower_ascii(value)?;
                    break;
                }
            }
        }
        let keep_ao = match &models {
            None => true,
            Some(models) => models.contains(&base),
        };
        for (primitive_index, primitive) in items(mesh.get("primitives"))?.iter().enumerate() {
            if primitive.get("targets").map(|v| v.truthy()).unwrap_or(false) {
                continue;
            }
            let attributes: &[(Str<'_>, Value<'_>)] = match primitive.get("attributes") {
                Some(Value::Object(list)) => list.as_slice(),
                _ => &[],
            };
            let mut numbered: Vec<(u64, usize)> = Vec::new();
            for (position, (name, _)) in attributes.iter().enumerate() {
                if let Some(number) = uv_number(name.as_str())? {
                    numbered.push((number, position));
                }
            }
            numbered.sort_by_key(|item| item.0); // 安定な並べ替え（Python の sorted と同じ）
            let mut earlier: Vec<(Vec<u8>, &[u8], usize)> = Vec::new();
            let mut dropped = alloc::vec![false; attributes.len()];
            let mut replaced: Vec<Option<usize>> = alloc::vec![None; attributes.len()];
            let mut changed = false;
            for &(number, position) in numbered.iter() {
                let index = index_in(&attributes[position].1, accessor_count)?;
                if number >= 4 {
                    dropped[position] = true;
                    touched.insert(index);
                    counts[0] += 1;
                    changed = true;
                    continue;
                }
                if number == 2 && !keep_ao {
                    dropped[position] = true;
                    touched.insert(index);
                    counts[1] += 1;
                    changed = true;
                    continue;
                }
                let Some((shape, data)) = content(index)? else { continue };
                let first = earlier
                    .iter()
                    .find(|(other_shape, other_data, other)| *other == index || (*other_shape == shape && *other_data == data))
                    .map(|item| item.2);
                match first {
                    None => earlier.push((shape, data, index)),
                    Some(first) if first != index => {
                        replaced[position] = Some(first);
                        touched.insert(index);
                        counts[2] += 1;
                        changed = true;
                    }
                    Some(_) => {}
                }
            }
            if changed {
                let mut new_attributes = Vec::with_capacity(attributes.len());
                for (position, (name, value)) in attributes.iter().enumerate() {
                    if dropped[position] {
                        continue;
                    }
                    let index = match replaced[position] {
                        Some(first) => first,
                        None => index_in(value, accessor_count)?,
                    };
                    new_attributes.push((Str::Owned(String::from(name.as_str())), index));
                }
                plans.push((mesh_index, primitive_index, new_attributes));
            }
        }
    }
    if plans.is_empty() {
        return Ok(None);
    }

    // ここから文書を書き換える
    {
        let meshes = document.get_mut("meshes").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
        for (mesh_index, primitive_index, new_attributes) in plans.into_iter() {
            let primitive = meshes[mesh_index]
                .get_mut("primitives")
                .and_then(|v| v.as_array_mut())
                .and_then(|list| list.get_mut(primitive_index))
                .ok_or(Unsupported)?;
            let object = new_attributes.into_iter().map(|(name, index)| (name, Value::Int(index as i64))).collect();
            set(primitive, "attributes", Value::Object(object))?;
        }
    }
    // 使われている accessor
    let mut used = alloc::vec![false; accessor_count];
    for mesh in document.get("meshes").and_then(|v| v.as_array()).ok_or(Unsupported)?.iter() {
        for primitive in items(mesh.get("primitives"))? {
            if let Some(Value::Object(attributes)) = primitive.get("attributes") {
                for (_, index) in attributes.iter() {
                    used[index_in(index, accessor_count)?] = true;
                }
            }
            if let Some(index) = primitive.get("indices") {
                used[index_in(index, accessor_count)?] = true;
            }
            for target in items(primitive.get("targets"))? {
                for (_, index) in target.as_object().ok_or(Unsupported)?.iter() {
                    used[index_in(index, accessor_count)?] = true;
                }
            }
        }
    }
    let removed: Vec<usize> = touched.iter().copied().filter(|index| !used[*index]).collect();
    let mut is_removed = alloc::vec![false; accessor_count];
    for &index in removed.iter() {
        is_removed[index] = true;
    }
    let mut accessor_map = alloc::vec![-1i64; accessor_count];
    let mut next = 0i64;
    for index in 0..accessor_count {
        if !is_removed[index] {
            accessor_map[index] = next;
            next += 1;
        }
    }
    let accessor_view = |accessor: &Value<'_>| -> R<Option<usize>> {
        match accessor.get("bufferView") {
            None => Ok(None),
            Some(view) => Ok(Some(index_in(view, view_count)?)),
        }
    };
    let mut used_views = alloc::vec![false; view_count];
    {
        let accessors = document.get("accessors").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        for (index, accessor) in accessors.iter().enumerate() {
            if !is_removed[index] {
                if let Some(view) = accessor_view(accessor)? {
                    used_views[view] = true;
                }
            }
        }
        for image in items(document.get("images"))? {
            if let (Value::Object(_), Some(view)) = (image, image.get("bufferView")) {
                used_views[index_in(view, view_count)?] = true;
            }
        }
    }
    let mut removable_views = alloc::vec![false; view_count];
    {
        let accessors = document.get("accessors").and_then(|v| v.as_array()).ok_or(Unsupported)?;
        for &index in removed.iter() {
            if let Some(view) = accessor_view(&accessors[index])? {
                if !used_views[view] {
                    removable_views[view] = true;
                }
            }
        }
    }
    let mut view_map = alloc::vec![-1i64; view_count];
    let mut kept_view_indices: Vec<usize> = Vec::with_capacity(view_count);
    for index in 0..view_count {
        if !removable_views[index] {
            view_map[index] = kept_view_indices.len() as i64;
            kept_view_indices.push(index);
        }
    }
    // 残る区画を、BIN の中の位置の順に詰める（同じ位置なら番号の順）
    let mut order: Vec<usize> = (0..kept_view_indices.len()).collect();
    order.sort_by_key(|&i| (view_spans[kept_view_indices[i]].0, i));
    let mut packed: Vec<u8> = Vec::with_capacity(binary.len());
    let mut new_offsets = alloc::vec![0usize; kept_view_indices.len()];
    for &i in order.iter() {
        let (offset, length) = view_spans[kept_view_indices[i]];
        let pad = (4 - packed.len() % 4) % 4;
        packed.resize(packed.len() + pad, 0);
        new_offsets[i] = packed.len();
        packed.extend_from_slice(&binary[offset..offset + length]);
    }
    // 区画
    {
        let old = match document.remove_keep_slot("bufferViews") {
            Some(Value::Array(list)) => list,
            _ => return Err(Unsupported),
        };
        let mut kept = Vec::with_capacity(kept_view_indices.len());
        for (index, mut view) in old.into_iter().enumerate() {
            if removable_views[index] {
                continue;
            }
            let at = view_map[index] as usize;
            set(&mut view, "byteOffset", Value::Int(new_offsets[at] as i64))?;
            kept.push(view);
        }
        set(document, "bufferViews", Value::Array(kept))?;
    }
    // プリミティブの番号の付け替え
    {
        let meshes = document.get_mut("meshes").and_then(|v| v.as_array_mut()).ok_or(Unsupported)?;
        for mesh in meshes.iter_mut() {
            let Some(Value::Array(primitives)) = mesh.get_mut("primitives") else { continue };
            for primitive in primitives.iter_mut() {
                if let Some(Value::Object(attributes)) = primitive.get_mut("attributes") {
                    for (_, value) in attributes.iter_mut() {
                        let index = index_in(value, accessor_count)?;
                        *value = Value::Int(accessor_map[index]);
                    }
                }
                if let Some(value) = primitive.get_mut("indices") {
                    let index = index_in(value, accessor_count)?;
                    *value = Value::Int(accessor_map[index]);
                }
                if primitive.get("targets").map(|v| v.truthy()).unwrap_or(false) {
                    if let Some(Value::Array(targets)) = primitive.get_mut("targets") {
                        for target in targets.iter_mut() {
                            for (_, value) in target.as_object_mut().ok_or(Unsupported)?.iter_mut() {
                                let index = index_in(value, accessor_count)?;
                                *value = Value::Int(accessor_map[index]);
                            }
                        }
                    }
                }
            }
        }
    }
    // accessor（区画の番号の付け替え）
    {
        let old = match document.remove_keep_slot("accessors") {
            Some(Value::Array(list)) => list,
            _ => return Err(Unsupported),
        };
        let mut kept = Vec::with_capacity(old.len() - removed.len());
        for (index, mut accessor) in old.into_iter().enumerate() {
            if is_removed[index] {
                continue;
            }
            if let Some(value) = accessor.get_mut("bufferView") {
                let view = index_in(value, view_count)?;
                *value = Value::Int(view_map[view]);
            }
            kept.push(accessor);
        }
        set(document, "accessors", Value::Array(kept))?;
    }
    if let Some(Value::Array(images)) = document.get_mut("images") {
        for image in images.iter_mut() {
            if let Value::Object(_) = image {
                if let Some(value) = image.get_mut("bufferView") {
                    let view = index_in(value, view_count)?;
                    *value = Value::Int(view_map[view]);
                }
            }
        }
    }
    // 記録（Python と同じ鍵の順）
    let record = Value::Object(alloc::vec![
        (Str::Raw("texcoord_4_plus"), Value::Int(counts[0])),
        (Str::Raw("texcoord_2_without_part_ao"), Value::Int(counts[1])),
        (Str::Raw("shared_duplicates"), Value::Int(counts[2])),
        (Str::Raw("removed_accessors"), Value::Int(removed.len() as i64)),
        (Str::Raw("removed_bytes"), Value::Int(binary.len() as i64 - packed.len() as i64)),
    ]);
    if let Some(Value::Array(scenes)) = document.get_mut("scenes") {
        if let Some(scene @ Value::Object(_)) = scenes.get_mut(0) {
            if scene.get("extras").is_none() {
                set(scene, "extras", Value::Object(Vec::new()))?;
            }
            if let Some(extras @ Value::Object(_)) = scene.get_mut("extras") {
                set(extras, RECORD_KEY, record)?;
            }
        }
    }
    Ok(Some(packed))
}
