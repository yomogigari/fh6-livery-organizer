//! 車体の変換の本体の流れ（2026-11-28、車体の変換の残りの流れ）。
//!
//! independent_chassis の standard_converter.execute_request が、メッシュの変換（source_stock_glb）の前後で行う
//! 「原本の目録の確かめ」「Carbin の読み取り」「変換する部品の選び方」を、Python と同じ判定で求める。
//! - lo4_carbin_scene：carbin_reader.parse_carbin と同じ読み取り。場面を JSON の文字列で返す（Python は json.loads して、
//!   置き場所の一覧を ModelRef にするだけ）。
//! - lo4_carbin_select：source_static_preview_selection.select_static_stock_instances（置き場所の選び方・__slod の組・
//!   同じ置き場所のまとめ）と select_part_option_overlay（部品の選択肢で加わる部品・置き換えられる部品）。
//!   原本のパスの解決は source_stock_scene._source_entry と同じ。
//! - lo4_convert_inventory：standard_converter._source_selection の、原本の ZIP の項目の確かめと、根の Carbin の特定。
//!
//! Python が例外を出す入力（形式の違い・範囲の外・選べる部品が無い、など）と、ASCII でない文字列で判定が変わりうる
//! 入力では -1 を返し、Python が今までの処理で同じ例外・同じ結果を出す。

use std::string::String;
use std::vec::Vec;

use crate::convert_select::part_type_name;
use crate::json::{write_float, write_int, write_string};

const MAX_CARBIN_BYTES: usize = 16 * 1024 * 1024;

// ---- Carbin の読み取り（carbin_reader と同じ） ----

struct Reader<'a> {
    raw: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Option<&'a [u8]> {
        if n > self.raw.len() - self.pos {
            return None;
        }
        let part = &self.raw[self.pos..self.pos + n];
        self.pos += n;
        Some(part)
    }
    fn b(&mut self) -> Option<u8> {
        Some(self.take(1)?[0])
    }
    fn h(&mut self) -> Option<u16> {
        let v = self.take(2)?;
        Some(u16::from_le_bytes([v[0], v[1]]))
    }
    fn u(&mut self) -> Option<u32> {
        let v = self.take(4)?;
        Some(u32::from_le_bytes([v[0], v[1], v[2], v[3]]))
    }
    fn i(&mut self) -> Option<i32> {
        Some(self.u()? as i32)
    }
    fn q(&mut self) -> Option<u64> {
        let v = self.take(8)?;
        let mut bytes = [0u8; 8];
        bytes.copy_from_slice(v);
        Some(u64::from_le_bytes(bytes))
    }
    fn boolean(&mut self) -> Option<bool> {
        match self.b()? {
            0 => Some(false),
            1 => Some(true),
            _ => None,
        }
    }
    /// 長さ（i32、0〜8192）＋ latin-1 の文字列
    fn text(&mut self) -> Option<&'a [u8]> {
        let n = self.i()?;
        if !(0..=8192).contains(&n) {
            return None;
        }
        self.take(n as usize)
    }
    fn count(&mut self, limit: u32) -> Option<u32> {
        let n = self.u()?;
        if n > limit {
            return None;
        }
        Some(n)
    }
    fn bounds(&mut self) -> Option<()> {
        self.take(32).map(|_| ())
    }
}

struct Model<'a> {
    path: &'a [u8],
    matrix: [u32; 16],
    bone: &'a [u8],
    bone_id: i16,
    lod: u16,
    draw_groups: i32,
    materials: Vec<(&'a [u8], u64)>,
    group: u32,
    stock: bool,
    option_ids: Vec<i32>,
    snap: bool,
    version: u16,
    part_type: u32,
    window_hint: bool,
    // 部品の陰の画像（AOMapInfo のうち既定の物。無ければ最初の物、項目が無ければ空）の参照（2026-11-29）
    ao_map: &'a [u8],
}

struct Part {
    upgrade: bool,
    group: u32,
    marker: u8,
    part_type: u32,
    count: u32,
}

struct Opt {
    part_type: u32,
    group: u32,
    level: u8,
    stock: bool,
    id: i32,
    body_id: i32,
    parent_stock: bool,
}

struct Issue<'a> {
    group: u32,
    part_type: u32,
    path: &'a [u8],
    unknown: Vec<i32>,
}

struct Scene<'a> {
    ordinal: u32,
    media: &'a [u8],
    skeleton: &'a [u8],
    lod: u16,
    parts: Vec<Part>,
    options: Vec<Opt>,
    models: Vec<Model<'a>>,
    issues: Vec<Issue<'a>>,
    consumed: usize,
}

fn ends_with_modelbin(path: &[u8]) -> bool {
    let suffix = b".modelbin";
    path.len() >= suffix.len() && path[path.len() - suffix.len()..].eq_ignore_ascii_case(suffix)
}

fn model<'a>(r: &mut Reader<'a>, group: u32, stock: bool, option_ids: Vec<i32>, part_type: u32) -> Option<Model<'a>> {
    let version = r.h()?;
    if !(15..=21).contains(&version) {
        return None;
    }
    let path = r.text()?;
    let mut matrix = [0u32; 16];
    for word in matrix.iter_mut() {
        *word = r.u()?;
        if !f32::from_bits(*word).is_finite() {
            return None;
        }
    }
    let lod = r.h()?;
    let bone = r.text()?;
    let bone_id = r.h()? as i16;
    let snap = r.boolean()?;
    let draw_groups = r.i()?;
    for _ in 0..r.count(10000)? {
        r.text()?;
        let n = r.count(1024 * 1024)?;
        r.take(n as usize)?;
    }
    let mut materials = Vec::new();
    for _ in 0..r.count(10000)? {
        let name = r.text()?;
        let value = if version >= 21 { r.q()? } else { r.u()? as u64 };
        materials.push((name, value));
    }
    if r.boolean()? {
        r.take(8)?;
    }
    r.take(4)?;
    let mut ao_map: &[u8] = b"";
    let mut ao_default = false;
    for at in 0..r.count(10000)? {
        let ao_version = r.h()?;
        let ao_path = r.text()?;
        r.take(8)?;
        r.take(if ao_version >= 2 { 16 } else { 3 })?;
        let is_default = r.boolean()?;
        if ao_version >= 3 {
            r.take(2)?;
        }
        if at == 0 || (is_default && !ao_default) {
            ao_map = ao_path;
            ao_default = is_default;
        }
    }
    let window_hint = r.boolean()?;
    r.take(2 + 16)?;
    r.text()?;
    r.take(16)?;
    r.take(16 + 4)?;
    r.take(4)?;
    if version >= 16 {
        for _ in 0..r.count(10000)? {
            r.take(16)?;
        }
    }
    if version >= 17 {
        r.take(1)?;
    }
    if version >= 18 {
        r.take(4)?;
    }
    if version >= 21 {
        r.take(4)?;
        r.text()?;
    }
    if path.is_empty() || !ends_with_modelbin(path) {
        return None;
    }
    Some(Model { path, matrix, bone, bone_id, lod, draw_groups, materials, group, stock, option_ids, snap, version,
                 part_type, window_hint, ao_map })
}

fn unique(values: impl Iterator<Item = i32>) -> Vec<i32> {
    let mut out: Vec<i32> = Vec::new();
    for value in values {
        if !out.contains(&value) {
            out.push(value);
        }
    }
    out
}

fn parse(raw: &[u8]) -> Option<Scene<'_>> {
    if raw.len() > MAX_CARBIN_BYTES {
        return None;
    }
    let mut r = Reader { raw, pos: 0 };
    if r.h()? != 7 {
        return None;
    }
    r.take(16)?;
    r.boolean()?;
    let ordinal = r.u()?;
    let media = r.text()?;
    let skeleton = r.text()?;
    let lod = r.h()?;
    let mut models = Vec::new();
    let mut parts = Vec::new();
    let mut options = Vec::new();
    let mut issues = Vec::new();
    let base_count = r.count(500)?;
    for index in 0..base_count {
        let marker = r.b()?;
        let part_version = r.h()?;
        let part_type = r.u()?;
        if !(1..=3).contains(&part_version) {
            return None;
        }
        let count = r.count(300)?;
        for _ in 0..count {
            models.push(model(&mut r, index, true, Vec::new(), part_type)?);
        }
        if part_version >= 2 {
            r.bounds()?;
        }
        parts.push(Part { upgrade: false, group: index, marker, part_type, count });
    }
    let upgrade_count = r.count(100)?;
    for group_index in 0..upgrade_count {
        let group = base_count + group_index;
        let version = r.h()?;
        let part_type = r.u()?;
        if !(1..=4).contains(&version) {
            return None;
        }
        let first_option = options.len();
        for _ in 0..r.count(100)? {
            let up_version = r.h()?;
            let level = r.b()?;
            let stock = r.boolean()?;
            let id = r.i()?;
            let body_id = r.i()?;
            let parent_stock = r.boolean()?;
            if !(1..=4).contains(&up_version) {
                return None;
            }
            if up_version < 3 {
                for _ in 0..r.count(200)? {
                    models.push(model(&mut r, group, stock, vec![id], part_type)?);
                }
            }
            if up_version >= 2 {
                r.bounds()?;
            }
            options.push(Opt { part_type, group, level, stock, id, body_id, parent_stock });
        }
        if version >= 3 {
            for _ in 0..r.count(500)? {
                let mut chosen = Vec::new();
                for _ in 0..r.count(100)? {
                    chosen.push(r.i()?);
                }
                let group_options = &options[first_option..];
                let known = |id: &i32| group_options.iter().any(|o| o.id == *id);
                let valid = unique(chosen.iter().copied().filter(|id| known(id)));
                let unknown = unique(chosen.iter().copied().filter(|id| !known(id)));
                let stock = group_options.iter().any(|o| o.stock && valid.contains(&o.id));
                let keep = chosen.is_empty() || !valid.is_empty();
                let shared = model(&mut r, group, stock, valid, part_type)?;
                if !unknown.is_empty() {
                    issues.push(Issue { group, part_type, path: shared.path, unknown });
                }
                if keep {
                    models.push(shared);
                }
            }
        }
        parts.push(Part { upgrade: true, group, marker: 0, part_type, count: (options.len() - first_option) as u32 });
    }
    r.boolean()?;
    r.boolean()?;
    if r.pos != raw.len() || models.is_empty() {
        return None;
    }
    Some(Scene { ordinal, media, skeleton, lod, parts, options, models, issues, consumed: r.pos })
}

// ---- JSON の書き ----

/// latin-1 のバイト列を、Python の bytes.decode('latin-1') と同じ文字列にして書く
fn write_latin1(out: &mut Vec<u8>, text: &[u8]) {
    if text.is_ascii() {
        // ASCII はそのまま UTF-8
        write_string(out, unsafe { core::str::from_utf8_unchecked(text) });
    } else {
        let decoded: String = text.iter().map(|&byte| byte as char).collect();
        write_string(out, &decoded);
    }
}

fn key(out: &mut Vec<u8>, name: &str, first: bool) {
    out.push(if first { b'{' } else { b',' });
    write_string(out, name);
    out.push(b':');
}

fn write_bool(out: &mut Vec<u8>, value: bool) {
    out.extend_from_slice(if value { b"true" } else { b"false" });
}

fn write_u64(out: &mut Vec<u8>, value: u64) {
    if value <= i64::MAX as u64 {
        write_int(out, value as i64);
    } else {
        // i64 を超える値は、上の桁と下の 18 桁に分けて書く
        write_int(out, (value / 1_000_000_000_000_000_000) as i64);
        let low = value % 1_000_000_000_000_000_000;
        let mut digits = [b'0'; 18];
        let mut rest = low;
        for slot in digits.iter_mut().rev() {
            *slot = b'0' + (rest % 10) as u8;
            rest /= 10;
        }
        out.extend_from_slice(&digits);
    }
}

fn write_ids(out: &mut Vec<u8>, ids: &[i32]) {
    out.push(b'[');
    for (index, id) in ids.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        write_int(out, *id as i64);
    }
    out.push(b']');
}

fn scene_json(scene: &Scene<'_>) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(1024 + scene.models.len() * 640);
    key(&mut out, "version", true);
    write_int(&mut out, 7);
    key(&mut out, "ordinal", false);
    write_int(&mut out, scene.ordinal as i64);
    key(&mut out, "media", false);
    write_latin1(&mut out, scene.media);
    key(&mut out, "skeleton", false);
    write_latin1(&mut out, scene.skeleton);
    key(&mut out, "lod", false);
    write_int(&mut out, scene.lod as i64);
    key(&mut out, "parts", false);
    out.push(b'[');
    for (index, part) in scene.parts.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        key(&mut out, "kind", true);
        write_string(&mut out, if part.upgrade { "upgrade" } else { "base" });
        key(&mut out, "group", false);
        write_int(&mut out, part.group as i64);
        if !part.upgrade {
            key(&mut out, "marker", false);
            write_int(&mut out, part.marker as i64);
        }
        key(&mut out, "part_type_raw", false);
        write_int(&mut out, part.part_type as i64);
        key(&mut out, if part.upgrade { "options" } else { "models" }, false);
        write_int(&mut out, part.count as i64);
        out.push(b'}');
    }
    out.push(b']');
    key(&mut out, "options", false);
    out.push(b'[');
    for (index, option) in scene.options.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        key(&mut out, "part_type_raw", true);
        write_int(&mut out, option.part_type as i64);
        key(&mut out, "group", false);
        write_int(&mut out, option.group as i64);
        key(&mut out, "level", false);
        write_int(&mut out, option.level as i64);
        key(&mut out, "stock", false);
        write_bool(&mut out, option.stock);
        key(&mut out, "id", false);
        write_int(&mut out, option.id as i64);
        key(&mut out, "body_id", false);
        write_int(&mut out, option.body_id as i64);
        key(&mut out, "parent_stock", false);
        write_bool(&mut out, option.parent_stock);
        out.push(b'}');
    }
    out.push(b']');
    // 置き場所は ModelRef の引数の並びの配列で渡す（Python が ModelRef にする）
    key(&mut out, "models", false);
    out.push(b'[');
    for (index, item) in scene.models.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        out.push(b'[');
        write_latin1(&mut out, item.path);
        out.extend_from_slice(b",[");
        for (at, word) in item.matrix.iter().enumerate() {
            if at > 0 {
                out.push(b',');
            }
            if !write_float(&mut out, f32::from_bits(*word) as f64, false) {
                return None;
            }
        }
        out.extend_from_slice(b"],");
        write_latin1(&mut out, item.bone);
        out.push(b',');
        write_int(&mut out, item.bone_id as i64);
        out.push(b',');
        write_int(&mut out, item.lod as i64);
        out.push(b',');
        write_int(&mut out, item.draw_groups as i64);
        out.extend_from_slice(b",[");
        for (at, (name, value)) in item.materials.iter().enumerate() {
            if at > 0 {
                out.push(b',');
            }
            out.push(b'[');
            write_latin1(&mut out, name);
            out.push(b',');
            write_u64(&mut out, *value);
            out.push(b']');
        }
        out.extend_from_slice(b"],");
        write_int(&mut out, item.group as i64);
        out.push(b',');
        write_bool(&mut out, item.stock);
        out.push(b',');
        write_ids(&mut out, &item.option_ids);
        out.push(b',');
        write_bool(&mut out, item.snap);
        out.push(b',');
        write_int(&mut out, item.version as i64);
        out.push(b',');
        write_int(&mut out, item.part_type as i64);
        out.push(b',');
        write_bool(&mut out, item.window_hint);
        out.push(b',');
        write_latin1(&mut out, item.ao_map);
        out.push(b']');
    }
    out.push(b']');
    key(&mut out, "option_reference_issues", false);
    out.push(b'[');
    for (index, issue) in scene.issues.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        key(&mut out, "group", true);
        write_int(&mut out, issue.group as i64);
        key(&mut out, "part_type_raw", false);
        write_int(&mut out, issue.part_type as i64);
        key(&mut out, "source_modelbin_path", false);
        write_latin1(&mut out, issue.path);
        key(&mut out, "unknown_option_ids", false);
        write_ids(&mut out, &issue.unknown);
        out.push(b'}');
    }
    out.push(b']');
    key(&mut out, "bytes_consumed", false);
    write_int(&mut out, scene.consumed as i64);
    out.push(b'}');
    Some(out)
}

// ---- 部品の選び方（source_static_preview_selection と同じ） ----

/// 選んだ置き場所 1 つ（同じ置き場所をまとめた後）
struct Row {
    index: usize,
    path: String,
    identity: String,
    /// まとめたときに選択肢の番号・純正の印が変わった（Python は dataclasses.replace で作り直す）
    changed: bool,
    stock: bool,
    option_ids: Vec<i32>,
}

/// source_stock_scene._source_entry と同じ（ASCII の範囲だけ。それ以外・確かめられないパスは None）
fn source_entry(path: &[u8], media: &[u8]) -> Option<String> {
    if !path.is_ascii() || !media.is_ascii() {
        return None;
    }
    let source: Vec<u8> = path.iter().map(|&b| if b == b'\\' { b'/' } else { b.to_ascii_lowercase() }).collect();
    let mut prefix: Vec<u8> = b"game:/media/cars/".to_vec();
    prefix.extend(media.iter().map(|b| b.to_ascii_lowercase()));
    prefix.push(b'/');
    if !source.starts_with(&prefix) {
        return None;
    }
    let part = String::from_utf8(source[prefix.len()..].to_vec()).ok()?;
    if !part.starts_with("scene/") || !part.ends_with(".modelbin") || part.contains("/../") {
        return None;
    }
    Some(part)
}

/// original_static_instance_identity と同じ文字列
fn identity(item: &Model<'_>) -> Option<String> {
    if !item.path.is_ascii() || !item.bone.is_ascii() || item.part_type > 44 {
        return None;
    }
    part_type_name(item.part_type as i32)?;
    let current = item.part_type + if item.part_type >= 42 { 1 } else { 0 };
    let mut out = String::with_capacity(item.path.len() + item.bone.len() + 16 * 9 + 16);
    for &byte in item.path {
        out.push(if byte == b'\\' { '/' } else { byte.to_ascii_lowercase() as char });
    }
    out.push('|');
    for &byte in item.bone {
        out.push(byte.to_ascii_lowercase() as char);
    }
    out.push('|');
    out.push_str(&format!("{}|{}|", item.bone_id, current));
    for (at, word) in item.matrix.iter().enumerate() {
        if at > 0 {
            out.push(',');
        }
        out.push_str(&format!("{:08X}", word));
    }
    Some(out)
}

/// select_static_stock_instances と同じ。selections は（小文字の部品の種類の名前, 選択肢の番号）。
fn select(scene: &Scene<'_>, selections: &[(String, i64)], allow_slod: bool, include_far: bool, stage: i64)
          -> Option<Vec<Row>> {
    // 部品の組ごとの既定の選択肢（選択肢が現れた順の組ごと）
    let mut groups: Vec<(u32, Vec<&Opt>)> = Vec::new();
    for option in &scene.options {
        match groups.iter_mut().find(|(group, _)| *group == option.group) {
            Some((_, rows)) => rows.push(option),
            None => groups.push((option.group, vec![option])),
        }
    }
    let mut matched = vec![false; selections.len()];
    let mut default_upgrade: Vec<(u32, i32)> = Vec::new();
    for (group, rows) in &groups {
        for (at, row) in rows.iter().enumerate() {
            if rows[..at].iter().any(|other| other.id == row.id) {
                return None;
            }
        }
        let mut chosen = rows[0];
        for row in rows.iter() {
            if (!row.stock, row.level, row.id) < (!chosen.stock, chosen.level, chosen.id) {
                chosen = row;
            }
        }
        if !selections.is_empty() {
            let definition = scene.parts.iter().find(|part| part.group == *group)?;
            if definition.part_type > 44 {
                return None;
            }
            let family = part_type_name(definition.part_type as i32)?.to_ascii_lowercase();
            if let Some(at) = selections.iter().position(|(name, _)| *name == family) {
                let wanted = selections[at].1;
                let mut matches = rows.iter().filter(|row| row.id as i64 == wanted);
                chosen = matches.next()?;
                if matches.next().is_some() {
                    return None;
                }
                matched[at] = true;
            }
        }
        default_upgrade.push((*group, chosen.id));
    }
    if matched.iter().any(|done| !done) || stage <= 0 {
        return None;
    }
    let mut selected: Vec<(usize, String)> = Vec::new();
    for (index, item) in scene.models.iter().enumerate() {
        let part = scene.parts.iter().find(|part| part.group == item.group)?;
        if part.upgrade {
            let default = match default_upgrade.iter().find(|(group, _)| *group == item.group) {
                Some((_, id)) => *id,
                None => continue,
            };
            if !item.option_ids.is_empty() && !item.option_ids.contains(&default) {
                continue;
            }
        } else if !item.stock || !item.option_ids.is_empty() {
            return None;
        }
        let flags = item.lod as i64;
        if !include_far && flags != 0 && flags & stage == 0 {
            continue;
        }
        selected.push((index, source_entry(item.path, scene.media)?));
    }
    if !allow_slod {
        // __slod 版は、同じ段階で選んだ通常版と lod_flags が同じなら除く
        let mut flags: Vec<(&str, u16)> = Vec::new();
        for (index, path) in &selected {
            let lod = scene.models[*index].lod;
            match flags.iter_mut().find(|(name, _)| *name == path.as_str()) {
                Some(entry) => entry.1 |= lod,
                None => flags.push((path.as_str(), lod)),
            }
        }
        let mut keep = Vec::with_capacity(selected.len());
        for (_, path) in &selected {
            let mut kept = true;
            if path.contains("__slod") {
                let partner = path.replace("__slod", "");
                if let Some((_, partner_flags)) = flags.iter().find(|(name, _)| *name == partner.as_str()) {
                    let own = flags.iter().find(|(name, _)| *name == path.as_str())?.1;
                    kept = !include_far && *partner_flags != own;
                }
            }
            keep.push(kept);
        }
        drop(flags);
        let mut at = 0;
        selected.retain(|_| {
            at += 1;
            keep[at - 1]
        });
    }
    if selected.is_empty() {
        return None;
    }
    // 同じ置き場所（パス・骨・部品の種類・行列）は最初の 1 つにまとめ、選択肢の番号と純正の印を合わせる
    let mut rows: Vec<Row> = Vec::with_capacity(selected.len());
    for (index, path) in selected {
        let item = &scene.models[index];
        let name = identity(item)?;
        match rows.iter_mut().find(|row| row.identity == name) {
            None => rows.push(Row { index, path, identity: name, changed: false, stock: item.stock,
                                    option_ids: item.option_ids.clone() }),
            Some(row) => {
                if row.path != path {
                    return None;
                }
                let mut combined = row.option_ids.clone();
                combined.extend_from_slice(&item.option_ids);
                combined.sort_unstable();
                combined.dedup();
                let stock = row.stock || item.stock;
                if combined != row.option_ids || stock != row.stock {
                    row.option_ids = combined;
                    row.stock = stock;
                    row.changed = true;
                }
            }
        }
    }
    Some(rows)
}

fn write_rows(out: &mut Vec<u8>, rows: &[&Row]) {
    out.push(b'[');
    for (at, row) in rows.iter().enumerate() {
        if at > 0 {
            out.push(b',');
        }
        out.push(b'[');
        write_int(out, row.index as i64);
        out.push(b',');
        write_string(out, &row.path);
        if row.changed {
            out.push(b',');
            write_bool(out, row.stock);
            out.push(b',');
            write_ids(out, &row.option_ids);
        }
        out.push(b']');
    }
    out.push(b']');
}

const FLAG_ALLOW_SLOD: u32 = 1;
const FLAG_INCLUDE_FAR: u32 = 2;
const FLAG_OVERLAY: u32 = 4;

/// params：印 "LCSL"・版 1・旗・段階（0 なら Carbin の一番詳しい段階）・選択の数、続けて選択（長さ＋小文字の名前、番号）
fn select_json(raw: &[u8], params: &[u8]) -> Option<Vec<u8>> {
    if params.len() < 20 || &params[..4] != b"LCSL" {
        return None;
    }
    let word = |at: usize| u32::from_le_bytes([params[at], params[at + 1], params[at + 2], params[at + 3]]);
    if word(4) != 1 {
        return None;
    }
    let flags = word(8);
    let mut stage = word(12) as i32 as i64;
    let count = word(16) as usize;
    let mut at = 20;
    let mut selections: Vec<(String, i64)> = Vec::new();
    for _ in 0..count {
        if params.len() < at + 4 {
            return None;
        }
        let size = word(at) as usize;
        at += 4;
        if params.len() < at + size + 8 {
            return None;
        }
        let name = core::str::from_utf8(&params[at..at + size]).ok()?;
        if !name.is_ascii() {
            return None;
        }
        at += size;
        let mut value = [0u8; 8];
        value.copy_from_slice(&params[at..at + 8]);
        at += 8;
        selections.push((String::from(name), i64::from_le_bytes(value)));
    }
    if at != params.len() {
        return None;
    }
    let scene = parse(raw)?;
    if stage == 0 {
        // static_lod_stage・_highest_detail_lod と同じ（宣言のうち一番詳しい段階）
        stage = (0..7).map(|bit| 1i64 << bit).find(|bit| scene.lod as i64 & bit != 0)?;
    }
    let allow_slod = flags & FLAG_ALLOW_SLOD != 0;
    let include_far = flags & FLAG_INCLUDE_FAR != 0;
    let mut out = Vec::new();
    if flags & FLAG_OVERLAY != 0 {
        // select_part_option_overlay：純正の選択と、選択肢を 1 つ指定した選択を比べる
        if selections.len() != 1 || include_far {
            return None;
        }
        let stock = select(&scene, &[], allow_slod, false, stage)?;
        let chosen = select(&scene, &selections, allow_slod, false, stage)?;
        let added: Vec<&Row> = chosen.iter().filter(|row| !stock.iter().any(|other| other.identity == row.identity))
            .collect();
        let mut replaced: Vec<&str> = stock.iter().filter(|row| !chosen.iter().any(|other| other.identity == row.identity))
            .map(|row| row.identity.as_str()).collect();
        replaced.sort_unstable();
        key(&mut out, "rows", true);
        write_rows(&mut out, &added);
        key(&mut out, "replaced", false);
        out.push(b'[');
        for (index, name) in replaced.iter().enumerate() {
            if index > 0 {
                out.push(b',');
            }
            write_string(&mut out, name);
        }
        out.extend_from_slice(b"]}");
    } else {
        let rows = select(&scene, &selections, allow_slod, include_far, stage)?;
        let all: Vec<&Row> = rows.iter().collect();
        key(&mut out, "rows", true);
        write_rows(&mut out, &all);
        out.push(b'}');
    }
    Some(out)
}

// ---- 原本の ZIP の項目の確かめ（standard_converter._source_selection と同じ） ----

const MAX_SOURCE_FILES: usize = 25000;
const MAX_MEMBER_BYTES: u64 = 512 * 1024 * 1024;

/// data：印 "LINV"・版 1・項目の数 n・名前の全体の長さ、続けて名前（改行で区切った UTF-8）、n 個の旗（u16）、
/// n 個の外の属性（u32）、n 個の大きさ（u64）。戻り値は根の Carbin の項目の位置。
fn inventory(data: &[u8]) -> Option<i64> {
    if data.len() < 16 || &data[..4] != b"LINV" {
        return None;
    }
    let word = |at: usize| u32::from_le_bytes([data[at], data[at + 1], data[at + 2], data[at + 3]]);
    if word(4) != 1 {
        return None;
    }
    let count = word(8) as usize;
    let names_len = word(12) as usize;
    if count == 0 || count > MAX_SOURCE_FILES || data.len() != 16 + names_len + count * 14 {
        return None;
    }
    let names = &data[16..16 + names_len];
    if !names.is_ascii() {
        return None;
    }
    let flag_at = 16 + names_len;
    let attr_at = flag_at + count * 2;
    let size_at = attr_at + count * 4;
    let mut lowered: Vec<Vec<u8>> = Vec::with_capacity(count);
    let mut root: Option<usize> = None;
    let mut roots = 0;
    for (index, name) in names.split(|&byte| byte == b'\n').enumerate() {
        if index >= count {
            return None;
        }
        let flag = u16::from_le_bytes([data[flag_at + index * 2], data[flag_at + index * 2 + 1]]);
        let attr = word(attr_at + index * 4);
        let mut size = [0u8; 8];
        size.copy_from_slice(&data[size_at + index * 8..size_at + index * 8 + 8]);
        if name.is_empty() || name.contains(&b'\\') || name[0] == b'/' || name.contains(&b':')
            || name.split(|&byte| byte == b'/').any(|part| part == b"..")
            || flag & 1 != 0 || (attr >> 16) & 0o170000 == 0o120000 || u64::from_le_bytes(size) > MAX_MEMBER_BYTES {
            return None;
        }
        let lower = name.to_ascii_lowercase();
        if lower.ends_with(b".carbin") && !lower.contains(&b'/') {
            root = Some(index);
            roots += 1;
        }
        lowered.push(lower);
    }
    if lowered.len() != count || roots != 1 {
        return None;
    }
    // 大文字と小文字を区別しない名前の重なり（並べて隣を比べる）
    let mut order: Vec<&[u8]> = lowered.iter().map(|name| name.as_slice()).collect();
    order.sort_unstable();
    if order.windows(2).any(|pair| pair[0] == pair[1]) {
        return None;
    }
    root.map(|index| index as i64)
}

// ---- 書き出しの関数 ----

/// Carbin を読み、場面を JSON の文字列で out に写す（carbin_reader.parse_carbin と同じ読み取り）。
/// 戻り値は copy_out と同じ（-3 は容量の不足）。-1 は Python が今までの処理で行う入力。
///
/// # Safety
/// raw は len バイト、out は cap バイトの領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_carbin_scene(raw: *const u8, len: usize, out: *mut u8, cap: usize,
                                          needed: *mut usize) -> i64 {
    if raw.is_null() {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    match parse(raw).and_then(|scene| scene_json(&scene)) {
        Some(text) => crate::glb::copy_out(&text, out, cap, needed),
        None => -1,
    }
}

/// Carbin から、静止のプレビューで描く置き場所を選ぶ（select_static_stock_instances・select_part_option_overlay と同じ）。
/// 出力は JSON の文字列 `{"rows":[[置き場所の位置, 原本のパス(, 純正の印, [選択肢の番号])],…](,"replaced":[…])}`。
///
/// # Safety
/// raw は len バイト、params は params_len バイト、out は cap バイトの領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_carbin_select(raw: *const u8, len: usize, params: *const u8, params_len: usize,
                                           out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if raw.is_null() || params.is_null() {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    let params = core::slice::from_raw_parts(params, params_len);
    match select_json(raw, params) {
        Some(text) => crate::glb::copy_out(&text, out, cap, needed),
        None => -1,
    }
}

/// 原本の ZIP の項目（フォルダーを除く）を確かめ、根の Carbin の項目の位置を返す。-1 は Python が今までの処理で行う入力。
///
/// # Safety
/// data は len バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_convert_inventory(data: *const u8, len: usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    inventory(core::slice::from_raw_parts(data, len)).unwrap_or(-1)
}
