//! 表示しないメッシュ（役割 hidden）を GLB から除く（部品の版 6、2026-11-22）。
//!
//! tools/livery/glb_compact.py の drop_hidden_meshes と同じ判定・同じ順で、文書をその場で書き換え、詰め直した BIN と
//! 記録の JSON（{"removed_meshes","removed_bytes","removed_nodes","removed_accessors","mesh_map":[新しい番号か -1]}）を
//! 返す。少しでも想定外の形（数でない番号など）なら None（呼び出し側は Python の処理でやり直す）。

use alloc::vec;
use alloc::vec::Vec;

use crate::json::{self, Str, Value};

fn role_is_hidden(extras: Option<&Value<'_>>) -> Option<bool> {
    let extras = match extras {
        None | Some(Value::Null) => return Some(false),
        Some(extras @ Value::Object(_)) => extras,
        Some(_) => return Some(false), // 辞書でなければ役割は ""
    };
    let pick = |key: &str| extras.get(key).filter(|value| value.truthy());
    let role = pick("lo4fh6_role").or_else(|| pick("lo4_role"));
    Some(matches!(role, Some(Value::Str(text)) if text.as_str() == "hidden"))
}

fn int_of(value: &Value<'_>) -> Option<i64> {
    match value {
        Value::Int(number) => Some(*number),
        _ => None,
    }
}

fn set<'a>(object: &mut Value<'a>, key: &'static str, value: Value<'a>) -> Option<()> {
    if object.set(Str::Raw(key), value) {
        Some(())
    } else {
        None
    }
}

fn list_or_empty<'v, 'a>(document: &'v Value<'a>, key: &str) -> Option<&'v [Value<'a>]> {
    match document.get(key) {
        None => Some(&[]),
        Some(Value::Array(items)) => Some(items),
        Some(value) if !value.truthy() => Some(&[]),
        Some(_) => None,
    }
}

fn identity_info(count: usize) -> Vec<u8> {
    let mut out = Vec::new();
    out.extend_from_slice(b"{\"removed_meshes\":0,\"removed_bytes\":0,\"mesh_map\":[");
    for index in 0..count {
        if index > 0 {
            out.push(b',');
        }
        json::write_int(&mut out, index as i64);
    }
    out.extend_from_slice(b"]}");
    out
}

/// drop_hidden_meshes と同じ。文書を書き換え、(詰め直した BIN, 記録の JSON) を返す。
pub fn drop_hidden_meshes(document: &mut Value<'_>, binary: &[u8]) -> Option<(Vec<u8>, Vec<u8>)> {
    let mesh_count = list_or_empty(document, "meshes")?.len();
    let sparse = list_or_empty(document, "accessors")?
        .iter()
        .any(|accessor| matches!(accessor, Value::Object(_)) && accessor.get("sparse").map(|v| v.truthy()).unwrap_or(false));
    if document.get("skins").map(|v| v.truthy()).unwrap_or(false)
        || document.get("animations").map(|v| v.truthy()).unwrap_or(false)
        || sparse
    {
        return Some((Vec::from(binary), identity_info(mesh_count)));
    }
    let mut hidden = vec![false; mesh_count];
    for (index, mesh) in list_or_empty(document, "meshes")?.iter().enumerate() {
        if !matches!(mesh, Value::Object(_)) {
            return None;
        }
        hidden[index] = role_is_hidden(mesh.get("extras"))?;
    }
    let hidden_count = hidden.iter().filter(|flag| **flag).count();
    if hidden_count == 0 || hidden_count == mesh_count {
        return Some((Vec::from(binary), identity_info(mesh_count)));
    }
    // メッシュ
    let mut mesh_map = vec![-1i64; mesh_count];
    let mut next = 0i64;
    for index in 0..mesh_count {
        if !hidden[index] {
            mesh_map[index] = next;
            next += 1;
        }
    }
    let old_meshes = match document.remove_keep_slot("meshes") {
        Some(Value::Array(items)) => items,
        _ => return None,
    };
    let kept_meshes: Vec<Value<'_>> = old_meshes.into_iter().enumerate().filter(|(i, _)| !hidden[*i]).map(|(_, m)| m).collect();

    // ノード（子を持つノードはメッシュの参照だけを外して残す）
    let old_nodes: Vec<Value<'_>> = match document.get("nodes") {
        None => Vec::new(),
        Some(Value::Array(_)) => match document.remove_keep_slot("nodes") {
            Some(Value::Array(items)) => items,
            _ => return None,
        },
        Some(value) if !value.truthy() => Vec::new(),
        Some(_) => return None,
    };
    let node_count = old_nodes.len();
    let mut node_map = vec![-1i64; node_count];
    let mut kept_nodes: Vec<Value<'_>> = Vec::with_capacity(node_count);
    for (index, mut node) in old_nodes.into_iter().enumerate() {
        if !matches!(node, Value::Object(_)) {
            return None;
        }
        if let Some(mesh_value) = node.get("mesh") {
            let mesh = int_of(mesh_value)?;
            let is_hidden = mesh >= 0 && (mesh as usize) < mesh_count && hidden[mesh as usize];
            if is_hidden {
                if node.get("children").map(|v| v.truthy()).unwrap_or(false) {
                    node.remove("mesh");
                } else {
                    continue;
                }
            }
        }
        node_map[index] = kept_nodes.len() as i64;
        kept_nodes.push(node);
    }
    for node in kept_nodes.iter_mut() {
        if let Some(mesh_value) = node.get("mesh") {
            let mesh = int_of(mesh_value)?;
            if mesh < 0 || mesh as usize >= mesh_count || mesh_map[mesh as usize] < 0 {
                return None; // Python は KeyError
            }
            let mapped = mesh_map[mesh as usize];
            *node.get_mut("mesh")? = Value::Int(mapped);
        }
        if let Some(children) = node.get("children") {
            let children = children.as_array()?;
            let mut mapped = Vec::with_capacity(children.len());
            for child in children.iter() {
                let child = int_of(child)?;
                if child >= 0 && (child as usize) < node_count && node_map[child as usize] >= 0 {
                    mapped.push(Value::Int(node_map[child as usize]));
                }
            }
            if mapped.is_empty() {
                node.remove("children");
            } else {
                *node.get_mut("children")? = Value::Array(mapped);
            }
        }
    }
    let removed_nodes = node_count - kept_nodes.len();
    match document.get_mut("scenes") {
        None => {}
        Some(Value::Array(scenes)) => {
            for scene in scenes.iter_mut() {
                if let Some(nodes) = scene.get("nodes") {
                    let nodes = nodes.as_array()?;
                    let mut mapped = Vec::with_capacity(nodes.len());
                    for node in nodes.iter() {
                        let node = int_of(node)?;
                        if node >= 0 && (node as usize) < node_count && node_map[node as usize] >= 0 {
                            mapped.push(Value::Int(node_map[node as usize]));
                        }
                    }
                    *scene.get_mut("nodes")? = Value::Array(mapped);
                }
            }
        }
        Some(value) if !value.truthy() => {}
        Some(_) => return None,
    }

    // アクセサー（残るメッシュが使うものだけ）
    let old_accessors: Vec<Value<'_>> = match document.get("accessors") {
        None => Vec::new(),
        Some(Value::Array(_)) => match document.remove_keep_slot("accessors") {
            Some(Value::Array(items)) => items,
            _ => return None,
        },
        Some(value) if !value.truthy() => Vec::new(),
        Some(_) => return None,
    };
    let accessor_count = old_accessors.len();
    let mut used = vec![false; accessor_count];
    let mut mark = |value: &Value<'_>| -> Option<()> {
        let index = int_of(value)?;
        if index >= 0 && (index as usize) < accessor_count {
            used[index as usize] = true;
            Some(())
        } else {
            None // 残らない番号は、付け替えで KeyError になる
        }
    };
    for mesh in kept_meshes.iter() {
        let primitives = match mesh.get("primitives") {
            None => continue,
            Some(Value::Array(items)) => items,
            Some(value) if !value.truthy() => continue,
            Some(_) => return None,
        };
        for primitive in primitives.iter() {
            if !matches!(primitive, Value::Object(_)) {
                return None;
            }
            match primitive.get("attributes") {
                None => {}
                Some(Value::Object(attributes)) => {
                    for (_, value) in attributes.iter() {
                        mark(value)?;
                    }
                }
                Some(value) if !value.truthy() => {}
                Some(_) => return None,
            }
            if let Some(value) = primitive.get("indices") {
                mark(value)?;
            }
            match primitive.get("targets") {
                None => {}
                Some(Value::Array(targets)) => {
                    for target in targets.iter() {
                        for (_, value) in target.as_object()?.iter() {
                            mark(value)?;
                        }
                    }
                }
                Some(value) if !value.truthy() => {}
                Some(_) => return None,
            }
        }
    }
    let mut accessor_map = vec![-1i64; accessor_count];
    let mut kept_accessors: Vec<Value<'_>> = Vec::with_capacity(accessor_count);
    for (index, accessor) in old_accessors.into_iter().enumerate() {
        if used[index] {
            accessor_map[index] = kept_accessors.len() as i64;
            kept_accessors.push(accessor);
        }
    }
    let remap = |value: &Value<'_>| -> Option<Value<'static>> {
        let index = int_of(value)?;
        Some(Value::Int(accessor_map[index as usize]))
    };
    let mut kept_meshes = kept_meshes;
    for mesh in kept_meshes.iter_mut() {
        let primitives = match mesh.get_mut("primitives") {
            Some(Value::Array(items)) => items,
            _ => continue,
        };
        for primitive in primitives.iter_mut() {
            let mut attributes_new: Vec<(Str<'_>, Value<'_>)> = Vec::new();
            if let Some(Value::Object(attributes)) = primitive.get("attributes") {
                for (name, value) in attributes.iter() {
                    attributes_new.push((name.clone(), remap(value)?));
                }
            }
            set(primitive, "attributes", Value::Object(attributes_new))?;
            if let Some(value) = primitive.get("indices") {
                let mapped = remap(value)?;
                *primitive.get_mut("indices")? = mapped;
            }
            if primitive.get("targets").map(|v| v.truthy()).unwrap_or(false) {
                let mut targets_new = Vec::new();
                for target in primitive.get("targets")?.as_array()?.iter() {
                    let mut entries = Vec::new();
                    for (name, value) in target.as_object()?.iter() {
                        entries.push((name.clone(), remap(value)?));
                    }
                    targets_new.push(Value::Object(entries));
                }
                *primitive.get_mut("targets")? = Value::Array(targets_new);
            }
        }
    }

    // bufferView（残るアクセサーと画像が使うものだけ）。BIN を元の順で詰め直す
    let old_views: Vec<Value<'_>> = match document.get("bufferViews") {
        None => Vec::new(),
        Some(Value::Array(_)) => match document.remove_keep_slot("bufferViews") {
            Some(Value::Array(items)) => items,
            _ => return None,
        },
        Some(value) if !value.truthy() => Vec::new(),
        Some(_) => return None,
    };
    let view_count = old_views.len();
    let mut used_views = vec![false; view_count];
    for accessor in kept_accessors.iter() {
        if let Some(value) = accessor.get("bufferView") {
            let view = int_of(value)?;
            if view < 0 || view as usize >= view_count {
                return None;
            }
            used_views[view as usize] = true;
        }
    }
    let images_list = list_or_empty(document, "images")?;
    for image in images_list.iter() {
        if let Some(value) = image.get("bufferView") {
            let view = int_of(value)?;
            if view < 0 || view as usize >= view_count {
                return None;
            }
            used_views[view as usize] = true;
        }
    }
    for (index, view) in old_views.iter().enumerate() {
        if used_views[index] {
            let buffer = match view.get("buffer") {
                None => 0,
                Some(value) => int_of(value)?,
            };
            if buffer != 0 {
                return None;
            }
        }
    }
    let mut view_map = vec![-1i64; view_count];
    let mut kept_views: Vec<Value<'_>> = Vec::with_capacity(view_count);
    let mut packed: Vec<u8> = Vec::with_capacity(binary.len());
    for (index, mut view) in old_views.into_iter().enumerate() {
        if !used_views[index] {
            continue;
        }
        let start = match view.get("byteOffset") {
            None => 0,
            Some(value) => int_of(value)?,
        };
        let length = int_of(view.get("byteLength")?)?;
        if start < 0 || length < 0 || (start + length) as usize > binary.len() {
            return None;
        }
        while packed.len() % 4 != 0 {
            packed.push(0);
        }
        set(&mut view, "byteOffset", Value::Int(packed.len() as i64))?;
        packed.extend_from_slice(&binary[start as usize..(start + length) as usize]);
        view_map[index] = kept_views.len() as i64;
        kept_views.push(view);
    }
    while packed.len() % 4 != 0 {
        packed.push(0);
    }
    for accessor in kept_accessors.iter_mut() {
        if let Some(value) = accessor.get("bufferView") {
            let view = int_of(value)?;
            *accessor.get_mut("bufferView")? = Value::Int(view_map[view as usize]);
        }
    }
    if let Some(Value::Array(images)) = document.get_mut("images") {
        for image in images.iter_mut() {
            if let Some(value) = image.get("bufferView") {
                let view = int_of(value)?;
                *image.get_mut("bufferView")? = Value::Int(view_map[view as usize]);
            }
        }
    }
    let removed_accessors = accessor_count - kept_accessors.len();
    set(document, "meshes", Value::Array(kept_meshes))?;
    set(document, "nodes", Value::Array(kept_nodes))?;
    set(document, "accessors", Value::Array(kept_accessors))?;
    set(document, "bufferViews", Value::Array(kept_views))?;
    if document.get("buffers").map(|v| v.truthy()).unwrap_or(false) {
        let first = document.get_mut("buffers")?.as_array_mut()?.first_mut()?;
        if !matches!(first, Value::Object(_)) {
            return None;
        }
        set(first, "byteLength", Value::Int(packed.len() as i64))?;
    }
    let removed_bytes = binary.len() as i64 - packed.len() as i64;
    match document.get_mut("scenes") {
        None => {}
        Some(Value::Array(scenes)) => {
            for scene in scenes.iter_mut() {
                if !matches!(scene, Value::Object(_)) {
                    return None;
                }
                if scene.get("extras").is_none() {
                    set(scene, "extras", Value::Object(Vec::new()))?;
                }
                let extras = scene.get_mut("extras")?;
                if let Value::Object(_) = extras {
                    let previous = |key: &str, extras: &Value<'_>| -> Option<i64> {
                        match extras.get(key) {
                            None => Some(0),
                            Some(value) if !value.truthy() => Some(0),
                            Some(value) => int_of(value),
                        }
                    };
                    let meshes_before = previous("lo4fh6_hidden_meshes_removed", extras)?;
                    set(extras, "lo4fh6_hidden_meshes_removed", Value::Int(hidden_count as i64 + meshes_before))?;
                    let bytes_before = previous("lo4fh6_hidden_mesh_bytes_removed", extras)?;
                    set(extras, "lo4fh6_hidden_mesh_bytes_removed", Value::Int(removed_bytes + bytes_before))?;
                }
            }
        }
        Some(value) if !value.truthy() => {}
        Some(_) => return None,
    }
    let mut info = Vec::new();
    info.extend_from_slice(b"{\"removed_meshes\":");
    json::write_int(&mut info, hidden_count as i64);
    info.extend_from_slice(b",\"removed_bytes\":");
    json::write_int(&mut info, removed_bytes);
    info.extend_from_slice(b",\"removed_nodes\":");
    json::write_int(&mut info, removed_nodes as i64);
    info.extend_from_slice(b",\"removed_accessors\":");
    json::write_int(&mut info, removed_accessors as i64);
    info.extend_from_slice(b",\"mesh_map\":[");
    for (index, value) in mesh_map.iter().enumerate() {
        if index > 0 {
            info.push(b',');
        }
        json::write_int(&mut info, *value);
    }
    info.extend_from_slice(b"]}");
    Some((packed, info))
}
