//! ページへ渡す GLB の文書（JSON）の extras を、表示に要る物だけにする（部品の版 15、2026-12-04）。
//!
//! viewer_glb_slim.slim_document と同じ処理。残す鍵の一覧は Python の KEEP_SUFFIXES・KEEP_PREFIXES を渡してもらう
//! （一覧を 2 か所に持たない）。除いた鍵の記録（開発用）は作らない。要るときは Python の処理を使う。

use alloc::vec::Vec;

use crate::json::{self, Str, Value};

const CHASSIS_FORMAT: &str = "lo4fh6_source_chassis_scene_v1";

struct Keep<'a> {
    /// 並べた鍵の末尾（二分探索）
    suffixes: Vec<&'a str>,
    prefixes: Vec<&'a str>,
}

impl Keep<'_> {
    fn key(&self, key: &str) -> bool {
        match key.strip_prefix("lo4fh6_") {
            Some(suffix) => {
                self.suffixes.binary_search(&suffix).is_ok() || self.prefixes.iter().any(|head| suffix.starts_with(head))
            }
            None => !key.starts_with("lo4_"),
        }
    }
}

fn slim_extras(item: &mut Value<'_>, keep: &Keep<'_>) {
    if let Some(fields) = item.get_mut("extras").and_then(|extras| extras.as_object_mut()) {
        fields.retain(|(key, _)| keep.key(key.as_str()));
    }
}

/// その場で書き換える。対象の場面でない・扱わない形なら None（Python の処理に任せる）。
fn slim(document: &mut Value<'_>, keep: &Keep<'_>) -> Option<()> {
    let chassis = document.get("scenes")?.as_array()?.iter().any(|scene| {
        scene.get("extras").and_then(|extras| extras.get("lo4fh6_format")).and_then(|value| value.as_str())
            == Some(CHASSIS_FORMAT)
    });
    if !chassis {
        return None;
    }
    let mut empty = Vec::new();
    let mut meshes = match document.get_mut("meshes") {
        Some(value) => core::mem::take(value.as_array_mut()?),
        None => core::mem::take(&mut empty),
    };
    for mesh in meshes.iter_mut() {
        slim_extras(mesh, keep);
        if let Some(value) = mesh.get_mut("primitives") {
            for primitive in value.as_array_mut()?.iter_mut() {
                slim_extras(primitive, keep);
            }
        }
    }
    if let Some(value) = document.get_mut("nodes") {
        for node in value.as_array_mut()?.iter_mut() {
            slim_extras(node, keep);
            let mesh = match node.get("mesh") {
                Some(Value::Int(index)) if *index >= 0 => meshes.get(*index as usize),
                _ => None,
            };
            let shared = mesh.and_then(|mesh| mesh.get("extras")).and_then(|extras| extras.as_object());
            let emptied = match node.get_mut("extras").and_then(|extras| extras.as_object_mut()) {
                Some(fields) => {
                    if let Some(shared) = shared {
                        // mesh の extras と同じ値の鍵は node に書かない
                        let mut kept: Vec<(Str<'_>, Value<'_>)> = Vec::with_capacity(fields.len());
                        for (key, value) in core::mem::take(fields) {
                            let same = match shared.iter().find(|(name, _)| name.as_str() == key.as_str()) {
                                Some((_, other)) => json::py_equal(other, &value)?,
                                None => false,
                            };
                            if !same {
                                kept.push((key, value));
                            }
                        }
                        *fields = kept;
                    }
                    fields.is_empty()
                }
                None => false,
            };
            if emptied {
                node.remove("extras");
            }
        }
    }
    if let Some(value) = document.get_mut("meshes") {
        *value.as_array_mut()? = meshes;
    }
    Some(())
}

fn strings<'a>(value: &'a Value<'_>) -> Option<Vec<&'a str>> {
    value.as_array()?.iter().map(|item| item.as_str()).collect()
}

/// data（GLB の JSON の区画）から、ページへ渡す文書を作って out に書く。keep は [[鍵の末尾…], [鍵の頭…]]（JSON）。
/// 戻り値は copy_out と同じ（-1 は対象でない・扱わない形）。
///
/// # Safety
/// data は len バイト、keep は keep_len バイト、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_slim_json(data: *const u8, len: usize, keep: *const u8, keep_len: usize, out: *mut u8,
                                           cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() || keep.is_null() {
        return -1;
    }
    let lists = match json::parse(core::slice::from_raw_parts(keep, keep_len)) {
        Some(value) => value,
        None => return -1,
    };
    let keep = match lists.as_array().map(|items| items.as_slice()) {
        Some([suffixes, prefixes]) => match (strings(suffixes), strings(prefixes)) {
            (Some(mut suffixes), Some(prefixes)) => {
                suffixes.sort_unstable();
                Keep { suffixes, prefixes }
            }
            _ => return -1,
        },
        _ => return -1,
    };
    let mut document = match json::parse(core::slice::from_raw_parts(data, len)) {
        Some(value) => value,
        None => return -1,
    };
    if slim(&mut document, &keep).is_none() {
        return -1;
    }
    let mut text = Vec::with_capacity(len / 2);
    if !json::write_compact(&mut text, &document, true) {
        return -1;
    }
    crate::glb::copy_out(&text, out, cap, needed)
}
