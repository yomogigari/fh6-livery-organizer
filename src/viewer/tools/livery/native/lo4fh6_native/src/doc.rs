//! GLB の文書を部品に持たせ、Python には必要な部分だけを渡す（部品の版 6、2026-11-22）。
//!
//! ホイール・タイヤの段（wheel_morph_internal・source_tire_local_runtime・source_tire_original_normal・
//! source_tire_composite）は、車体の数百のメッシュのうちホイール・タイヤ（とブレーキなど）にしか触れない。
//! 今までは段ごとに GLB の JSON（3〜5 MB）を全部 Python の辞書に読み、全部を書き出していた。
//!
//! - 開く（lo4_doc_open）：GLB を読む段の読み方（read_glb・_glb_payloads）と同じ検査をし、旧名の提示
//!   （adopt_firstparty_chassis_metadata）で例外になる形でないかを確かめる。木は元のまま持ち、旧名の提示は書き出す
//!   ときに行う（値を写さない）。GLB のバイト列は Python が持ち続ける。
//! - 見せる（lo4_doc_view）：段が触れる物（ホイール・タイヤなどのメッシュとそのノード、それらが指す accessor・
//!   bufferView、画像の bufferView、メッシュ以外の全部）は旧名を提示した形で、ほかは「身代わり」にした JSON を返す。
//!   - メッシュ・ノードの身代わり：{"\u0000stub":[種類,番号],"\u0000len":元の鍵の数,(段が読む鍵だけ)}
//!   - accessor・bufferView の身代わり："\u0000s"（Python は位置を変えずに読み取り専用の物に置き換える）
//!   Python は身代わりを読み取り専用にし、決めた鍵より外に触れたら、その段を今までの Python の処理でやり直す
//!   （native_glb.py）。
//! - 書く（lo4_doc_commit）：Python が書き換えた文書の JSON を読み、身代わりを元の部品（旧名を提示した形）に
//!   差し替えて GLB に組み立てる。seal の印があれば、全体を独立した名前に戻す（seal_firstparty_chassis_metadata と
//!   同じ）。表示しないメッシュを除く印があれば、その前に glb_compact.drop_hidden_meshes と同じ処理をする。
//!   Python の処理で全部を書き出した物と同じバイト列になる。

use alloc::boxed::Box;
use alloc::string::String;
use alloc::vec::Vec;

use crate::glb::{self, copy_out, u32_at};
use crate::glbcheck::{self, serialized_suffix};
use crate::json::{self, py_equal, Str, Value};

pub const ARRAYS: [&str; 4] = ["meshes", "nodes", "accessors", "bufferViews"];
const STUB: &str = "\u{0}stub";
const STUB_LEN: &str = "\u{0}len";
const SLOT_STUB: &str = "\u{0}s";

/// 開く読み方：1 = source_tire_glb_bridge.read_glb、2 = portable_mesh_converter._glb_payloads。
pub const OPEN_READ_GLB: u32 = 1;
pub const OPEN_PAYLOADS: u32 = 2;
/// 見せ方：1 = タイヤの段（WheelStyle・Tire）、2 = ホイールの形の段（WheelStyle・Brakes・車輪に付く物）。
pub const VIEW_TIRE: u32 = 1;
pub const VIEW_MORPH: u32 = 2;
/// 書き方の印：1 = 全体を独立した名前に戻す（seal）、2 = 表示しないメッシュを除く（seal の前）。
pub const COMMIT_SEAL: u32 = 1;
pub const COMMIT_DROP_HIDDEN: u32 = 2;

pub struct Doc {
    // 木はバイト列を指すので、先に捨てる（宣言の順に捨てられる）
    tree: Value<'static>,
    data: &'static [u8],
    neutral: bool,
    // 元の JSON が json.dumps と同じ形なら、要素の元の文字列（meshes・nodes・accessors・bufferViews の順）
    spans: [Vec<(usize, usize)>; 4],
    json: &'static [u8],
    canonical: bool,
    bin_start: usize,
    bin_len: usize,
    full: [Vec<bool>; 4],
    view_text: Vec<u8>,
    result: Vec<u8>,
    info: Vec<u8>,
}

// ---- 旧名の提示（adopt）と独立した名前への戻し（seal） ----

fn record_extras<'v, 'a>(document: &'v mut Value<'a>, mut each: impl FnMut(&mut Vec<(Str<'a>, Value<'a>)>) -> bool) -> bool {
    for section in ["scenes", "nodes", "meshes"] {
        let items = match document.get_mut(section) {
            Some(Value::Array(items)) => items,
            _ => continue, // 配列でなければ Python も辞書の記録を見つけない
        };
        for item in items.iter_mut() {
            if !matches!(item, Value::Object(_)) {
                continue;
            }
            if let Some(Value::Object(extras)) = item.get_mut("extras") {
                if !each(extras) {
                    return false;
                }
            }
            if section == "meshes" {
                if let Some(Value::Array(primitives)) = item.get_mut("primitives") {
                    for primitive in primitives.iter_mut() {
                        if let Value::Object(_) = primitive {
                            if let Some(Value::Object(extras)) = primitive.get_mut("extras") {
                                if !each(extras) {
                                    return false;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    true
}

fn set_key<'a>(items: &mut Vec<(Str<'a>, Value<'a>)>, key: Str<'a>, value: Value<'a>) {
    if let Some(slot) = items.iter_mut().find(|(name, _)| name.as_str() == key.as_str()) {
        slot.1 = value;
    } else {
        items.push((key, value));
    }
}

#[inline]
fn modern_suffix(name: &str) -> Option<&str> {
    let suffix = name.strip_prefix("lo4fh6_")?;
    if serialized_suffix(suffix) {
        Some(suffix)
    } else {
        None
    }
}

#[inline]
fn legacy_suffix(name: &str) -> Option<&str> {
    let suffix = name.strip_prefix("lo4_")?;
    if serialized_suffix(suffix) {
        Some(suffix)
    } else {
        None
    }
}

fn find<'v, 'a>(items: &'v [(Str<'a>, Value<'a>)], prefix: &str, suffix: &str) -> Option<&'v Value<'a>> {
    items
        .iter()
        .find(|(name, _)| {
            let name = name.as_str();
            name.len() == prefix.len() + suffix.len() && name.starts_with(prefix) && name.ends_with(suffix)
        })
        .map(|(_, value)| value)
}

/// adopt_firstparty_chassis_metadata と同じ（その場で書き換える。旧名が別の値で既にあれば false）。
pub fn adopt(document: &mut Value<'_>) -> bool {
    match glbcheck::firstparty_neutral(document) {
        Ok(true) => {}
        Ok(false) => return true,
        Err(_) => return false,
    }
    record_extras(document, |extras| {
        let snapshot: Vec<(String, Value<'_>)> = extras
            .iter()
            .filter_map(|(name, value)| modern_suffix(name.as_str()).map(|suffix| (String::from(suffix), value.clone())))
            .collect();
        for (suffix, value) in snapshot {
            let mut legacy = String::from("lo4_");
            legacy.push_str(&suffix);
            if let Some((_, existing)) = extras.iter().find(|(name, _)| name.as_str() == legacy.as_str()) {
                if py_equal(existing, &value) != Some(true) {
                    return false;
                }
            }
            set_key(extras, Str::Owned(legacy), value);
        }
        true
    })
}

/// seal_firstparty_chassis_metadata と同じ（その場で書き換える）。
pub fn seal(document: &mut Value<'_>) -> bool {
    match glbcheck::firstparty_neutral(document) {
        Ok(true) => {}
        Ok(false) => return true,
        Err(_) => return false,
    }
    record_extras(document, |extras| {
        let snapshot: Vec<(String, Value<'_>)> = extras
            .iter()
            .filter(|(name, _)| legacy_suffix(name.as_str()).is_some())
            .map(|(name, value)| (String::from(name.as_str()), value.clone()))
            .collect();
        for (key, value) in snapshot {
            let mut modern = String::from("lo4fh6_");
            modern.push_str(&key[4..]);
            set_key(extras, Str::Owned(modern), value);
            if let Some(index) = extras.iter().position(|(name, _)| name.as_str() == key.as_str()) {
                extras.remove(index);
            }
        }
        true
    })
}

/// extras の書き出し方。
#[derive(Clone, Copy, PartialEq, Eq)]
enum Form {
    /// そのまま
    Plain,
    /// 旧名を提示した形（adopt）
    Adopt,
    /// その辞書に seal をした形
    Seal,
    /// 元の辞書に adopt をしてから seal をした形
    SealAdopt,
}

fn write_value(out: &mut Vec<u8>, value: &Value<'_>) -> bool {
    json::write_compact(out, value, true)
}

fn write_pair(out: &mut Vec<u8>, first: &mut bool, name: &str, value: &Value<'_>) -> bool {
    if !*first {
        out.push(b',');
    }
    *first = false;
    json::write_string(out, name);
    out.push(b':');
    write_value(out, value)
}

/// extras（辞書）を、Python の adopt・seal をした辞書を json.dumps したのと同じ形で書く。
fn write_extras(out: &mut Vec<u8>, items: &[(Str<'_>, Value<'_>)], form: Form) -> bool {
    out.push(b'{');
    let mut first = true;
    match form {
        Form::Plain => {
            for (name, value) in items.iter() {
                if !write_pair(out, &mut first, name.as_str(), value) {
                    return false;
                }
            }
        }
        Form::Adopt => {
            // 元の順。旧名は、対の新しい名前があればその値。そのあと、旧名の無い新しい名前の旧名を足す
            for (name, value) in items.iter() {
                let shown = match legacy_suffix(name.as_str()).and_then(|suffix| find(items, "lo4fh6_", suffix)) {
                    Some(modern) => modern,
                    None => value,
                };
                if !write_pair(out, &mut first, name.as_str(), shown) {
                    return false;
                }
            }
            for (name, value) in items.iter() {
                if let Some(suffix) = modern_suffix(name.as_str()) {
                    if find(items, "lo4_", suffix).is_none() {
                        if !first {
                            out.push(b',');
                        }
                        first = false;
                        out.push(b'"');
                        out.extend_from_slice(b"lo4_");
                        // 鍵の名前は元の文字列と同じエスケープで書く（"lo4fh6_" を外した残り）
                        let mut tail = Vec::new();
                        json::write_string(&mut tail, suffix);
                        out.extend_from_slice(&tail[1..]);
                        out.push(b':');
                        if !write_value(out, value) {
                            return false;
                        }
                    }
                }
            }
        }
        Form::Seal => {
            // 旧名を除き、対の新しい名前には旧名の値。旧名だけの物は、新しい名前で後ろに足す
            for (name, value) in items.iter() {
                if legacy_suffix(name.as_str()).is_some() {
                    continue;
                }
                let shown = match modern_suffix(name.as_str()).and_then(|suffix| find(items, "lo4_", suffix)) {
                    Some(legacy) => legacy,
                    None => value,
                };
                if !write_pair(out, &mut first, name.as_str(), shown) {
                    return false;
                }
            }
            for (name, value) in items.iter() {
                if let Some(suffix) = legacy_suffix(name.as_str()) {
                    if find(items, "lo4fh6_", suffix).is_none() && !write_modern(out, &mut first, suffix, value) {
                        return false;
                    }
                }
            }
        }
        Form::SealAdopt => {
            // adopt で旧名は新しい名前の値になり、seal で除かれる。旧名だけの物は新しい名前で後ろに足す
            for (name, value) in items.iter() {
                if legacy_suffix(name.as_str()).is_some() {
                    continue;
                }
                if !write_pair(out, &mut first, name.as_str(), value) {
                    return false;
                }
            }
            for (name, value) in items.iter() {
                if let Some(suffix) = legacy_suffix(name.as_str()) {
                    if find(items, "lo4fh6_", suffix).is_none() && !write_modern(out, &mut first, suffix, value) {
                        return false;
                    }
                }
            }
        }
    }
    out.push(b'}');
    true
}

fn write_modern(out: &mut Vec<u8>, first: &mut bool, suffix: &str, value: &Value<'_>) -> bool {
    if !*first {
        out.push(b',');
    }
    *first = false;
    out.extend_from_slice(b"\"lo4fh6_");
    let mut tail = Vec::new();
    json::write_string(&mut tail, suffix);
    out.extend_from_slice(&tail[1..]);
    out.push(b':');
    write_value(out, value)
}

/// 部品（scene・node・mesh）を書く。extras（mesh なら primitives の extras も）を form の形で書く。
fn write_item(out: &mut Vec<u8>, item: &Value<'_>, form: Form, is_mesh: bool) -> bool {
    let items = match item {
        Value::Object(items) => items,
        _ => return write_value(out, item),
    };
    if form == Form::Plain {
        return write_value(out, item);
    }
    out.push(b'{');
    let mut first = true;
    for (name, value) in items.iter() {
        if !first {
            out.push(b',');
        }
        first = false;
        json::write_string(out, name.as_str());
        out.push(b':');
        let ok = match (name.as_str(), value) {
            ("extras", Value::Object(extras)) => write_extras(out, extras, form),
            ("primitives", Value::Array(primitives)) if is_mesh => {
                out.push(b'[');
                let mut ok = true;
                for (index, primitive) in primitives.iter().enumerate() {
                    if index > 0 {
                        out.push(b',');
                    }
                    ok = match primitive {
                        Value::Object(_) => write_item(out, primitive, form, false),
                        _ => write_value(out, primitive),
                    };
                    if !ok {
                        break;
                    }
                }
                out.push(b']');
                ok
            }
            _ => write_value(out, value),
        };
        if !ok {
            return false;
        }
    }
    out.push(b'}');
    true
}

/// 旧名の提示で例外になる記録（同じ旧名が別の値で既にある）が無いか。
pub fn adopt_is_safe(document: &Value<'_>) -> bool {
    glbcheck::adopt_conflicts(document).is_ok()
}

// ---- 開く ----

/// source_tire_glb_bridge._read_glb_uncached と同じ検査。JSON の範囲と BIN の範囲。
fn read_glb_layout(data: &[u8]) -> Option<((usize, usize), (usize, usize))> {
    if data.len() < 28 || &data[..4] != b"glTF" || u32_at(data, 4)? != 2 || u32_at(data, 8)? as usize != data.len() {
        return None;
    }
    let json_len = u32_at(data, 12)? as usize;
    if &data[16..20] != b"JSON" || json_len % 4 != 0 {
        return None;
    }
    let p = 20 + json_len;
    let bin_len = u32_at(data, p)? as usize;
    if data.get(p + 4..p + 8)? != b"BIN\0" || p + 8 + bin_len != data.len() {
        return None;
    }
    Some(((20, json_len), (p + 8, bin_len)))
}

/// source_tire_glb_bridge._read_glb_uncached と同じ検査で読む（旧名の提示はしない）。JSON の木と BIN。
pub fn read_glb_document(data: &[u8]) -> Option<(Value<'_>, &[u8])> {
    let ((json_start, json_len), (bin_start, bin_len)) = read_glb_layout(data)?;
    let tree = json::parse(&data[json_start..json_start + json_len])?;
    if !matches!(tree, Value::Object(_)) {
        return None;
    }
    // len(j.get('buffers', [])) != 1 or j['buffers'][0]['byteLength'] > blen なら拒否
    let buffers = match tree.get("buffers") {
        Some(Value::Array(buffers)) if buffers.len() == 1 => buffers,
        _ => return None,
    };
    match buffers[0].get("byteLength") {
        Some(Value::Int(length)) if *length <= bin_len as i64 => {}
        _ => return None,
    }
    Some((tree, &data[bin_start..bin_start + bin_len]))
}

unsafe fn open(data: &'static [u8], mode: u32) -> Option<Box<Doc>> {
    let ((json_start, json_len), (bin_start, bin_len)) = match mode {
        OPEN_READ_GLB => read_glb_layout(data)?,
        OPEN_PAYLOADS => glbcheck::payload_ranges(data).ok()?,
        _ => return None,
    };
    let json_text: &'static [u8] = &data[json_start..json_start + json_len];
    let parsed = json::parse_with_spans(json_text)?;
    let tree = parsed.value;
    if !matches!(tree, Value::Object(_)) {
        return None;
    }
    if mode == OPEN_READ_GLB {
        // len(j.get('buffers', [])) != 1 or j['buffers'][0]['byteLength'] > blen なら拒否
        let buffers = match tree.get("buffers") {
            Some(Value::Array(buffers)) if buffers.len() == 1 => buffers,
            _ => return None,
        };
        match buffers[0].get("byteLength") {
            Some(Value::Int(length)) if *length <= bin_len as i64 => {}
            _ => return None,
        }
    }
    let mut spans: [Vec<(usize, usize)>; 4] = [Vec::new(), Vec::new(), Vec::new(), Vec::new()];
    if let Value::Object(members) = &tree {
        for ((name, value), row) in members.iter().zip(parsed.spans.into_iter()) {
            if let (Some(kind), Value::Array(items)) = (ARRAYS.iter().position(|array| *array == name.as_str()), value) {
                if row.len() == items.len() {
                    spans[kind] = row;
                }
            }
        }
    }
    let neutral = glbcheck::firstparty_neutral(&tree).ok()?;
    if neutral && !adopt_is_safe(&tree) {
        return None;
    }
    Some(Box::new(Doc {
        tree,
        data,
        neutral,
        spans,
        json: json_text,
        canonical: parsed.canonical,
        bin_start,
        bin_len,
        full: [Vec::new(), Vec::new(), Vec::new(), Vec::new()],
        view_text: Vec::new(),
        result: Vec::new(),
        info: Vec::new(),
    }))
}

// ---- 見せる ----

fn eq_fold(a: &str, b: &str) -> bool {
    a.len() == b.len() && a.bytes().zip(b.bytes()).all(|(x, y)| x.to_ascii_lowercase() == y.to_ascii_lowercase())
}

/// 段が触れるかもしれないメッシュか（多めに選ぶ。外した物に触れたら Python がやり直すので、結果は変わらない）。
fn mesh_is_full(mesh: &Value<'_>, kind: u32) -> bool {
    let extras = match mesh.get("extras") {
        Some(extras @ Value::Object(_)) => Some(extras),
        None => None,
        Some(_) => return true,
    };
    // タイヤの段は WheelStyle と Tire だけ、ホイールの形の段はブレーキも動かす
    let wheel_like = |name: &str| {
        eq_fold(name, "wheelstyle") || eq_fold(name, "tire") || (kind == VIEW_MORPH && eq_fold(name, "brakes"))
    };
    for key in ["lo4_part_type", "lo4fh6_part_type"] {
        match extras.and_then(|e| e.get(key)) {
            None | Some(Value::Null) => {}
            Some(Value::Str(text)) => {
                if wheel_like(text.as_str()) {
                    return true;
                }
            }
            Some(value) => {
                if value.truthy() {
                    return true; // 文字列でない部品の種類は、多めに渡す
                }
            }
        }
    }
    if kind == VIEW_MORPH {
        // 車輪に付く物（Carbin の取り付けの骨の名前の末尾が車輪を表す物・コントロールアームなど）
        for key in ["lo4_instance_identity", "lo4fh6_instance_identity"] {
            match extras.and_then(|e| e.get(key)) {
                None | Some(Value::Null) => {}
                Some(Value::Str(text)) => {
                    if identity_may_be_wheel(text.as_str()) {
                        return true;
                    }
                }
                Some(_) => return true,
            }
        }
    }
    false
}

/// `_parse_carbin_instance_identity` が車輪を返すかもしれない識別（骨の名前に車輪の印がある物を多めに拾う）。
fn identity_may_be_wheel(identity: &str) -> bool {
    let mut fields = identity.split('|');
    let _ = fields.next();
    let bone = match fields.next() {
        Some(bone) => bone.trim(),
        None => return false,
    };
    let lower: Vec<u8> = bone.bytes().map(|b| b.to_ascii_lowercase()).collect();
    let tail = |suffix: &[u8]| lower.ends_with(suffix);
    tail(b"lf") || tail(b"rf") || tail(b"lr") || tail(b"rr") || tail(b"lm") || tail(b"rm")
        || lower.windows(3).any(|w| w == b"hub")
        || lower.windows(4).any(|w| w == b"whee" || w == b"spin" || w == b"cont" || w == b"brak" || w == b"axle")
}

// タイヤの段が車体の部品で読む鍵（_validate_original_wheels は部品の種類より先に車輪の名前を読む）
const TIRE_EXTRAS: [&str; 6] = [
    "lo4fh6_part_type", "lo4_part_type", "lo4fh6_wheel_morph_wheel", "lo4_wheel_morph_wheel", "lo4fh6_wheel_morph_source",
    "lo4_wheel_morph_source",
];
const MORPH_EXTRAS: [&str; 6] = [
    "lo4fh6_part_type", "lo4_part_type", "lo4fh6_instance_identity", "lo4_instance_identity", "lo4fh6_role", "lo4_role",
];

/// 旧名を提示した extras での、ある鍵の値（無ければ None）。
pub fn adopted_get<'v, 'a>(items: &'v [(Str<'a>, Value<'a>)], name: &str, neutral: bool) -> Option<&'v Value<'a>> {
    if neutral {
        if let Some(suffix) = legacy_suffix(name) {
            if let Some(modern) = find(items, "lo4fh6_", suffix) {
                return Some(modern);
            }
        }
    }
    items.iter().find(|(key, _)| key.as_str() == name).map(|(_, value)| value)
}

/// 旧名を提示した extras の鍵の数。
fn adopted_len(items: &[(Str<'_>, Value<'_>)], neutral: bool) -> usize {
    if !neutral {
        return items.len();
    }
    items.len()
        + items
            .iter()
            .filter(|(name, _)| modern_suffix(name.as_str()).map(|suffix| find(items, "lo4_", suffix).is_none()).unwrap_or(false))
            .count()
}

fn write_stub(out: &mut Vec<u8>, kind: usize, index: usize, item: &Value<'_>, extras_keys: &[&str], neutral: bool) -> bool {
    let items = match item.as_object() {
        Some(items) => items,
        None => return false,
    };
    out.push(b'{');
    json::write_string(out, STUB);
    out.extend_from_slice(b":[");
    json::write_int(out, kind as i64);
    out.push(b',');
    json::write_int(out, index as i64);
    out.extend_from_slice(b"],");
    json::write_string(out, STUB_LEN);
    out.push(b':');
    json::write_int(out, items.len() as i64);
    for (name, value) in items.iter() {
        match (name.as_str(), value) {
            ("extras", Value::Object(extras)) => {
                out.extend_from_slice(b",\"extras\":{");
                json::write_string(out, STUB_LEN);
                out.push(b':');
                json::write_int(out, adopted_len(extras, neutral) as i64);
                for key in extras_keys.iter() {
                    if let Some(shown) = adopted_get(extras, key, neutral) {
                        out.push(b',');
                        json::write_string(out, key);
                        out.push(b':');
                        if !write_value(out, shown) {
                            return false;
                        }
                    }
                }
                out.push(b'}');
            }
            ("extras", _) | ("mesh", _) => {
                if name.as_str() == "mesh" && kind != 1 {
                    continue;
                }
                out.push(b',');
                json::write_string(out, name.as_str());
                out.push(b':');
                if !write_value(out, value) {
                    return false;
                }
            }
            _ => {}
        }
    }
    out.push(b'}');
    true
}

fn index_of(value: Option<&Value<'_>>) -> Option<usize> {
    match value {
        Some(Value::Int(number)) if *number >= 0 => Some(*number as usize),
        _ => None,
    }
}

fn array_len(tree: &Value<'_>, name: &str) -> usize {
    match tree.get(name) {
        Some(Value::Array(items)) => items.len(),
        _ => 0,
    }
}

impl Doc {
    /// 開いた元の木（旧名の提示をしていない形）と BIN。
    pub fn source(&self) -> (&Value<'static>, &[u8], bool) {
        (&self.tree, &self.data[self.bin_start..self.bin_start + self.bin_len], self.neutral)
    }

    /// 直前の lo4_doc_commit で作った GLB。
    pub fn result_bytes(&self) -> &[u8] {
        &self.result
    }

    /// 元の JSON が json.dumps と同じ形なら、要素の元の文字列をそのまま写す（写したら true）。
    fn copy_span(&self, out: &mut Vec<u8>, kind: usize, index: usize) -> bool {
        if !self.canonical {
            return false;
        }
        match self.spans[kind].get(index) {
            Some(&(start, end)) => {
                out.extend_from_slice(&self.json[start..end]);
                true
            }
            None => false,
        }
    }

    /// どの要素をそのまま渡すかを決める。
    fn choose(&mut self, kind: u32) {
        let lens: Vec<usize> = ARRAYS.iter().map(|name| array_len(&self.tree, name)).collect();
        for (slot, len) in self.full.iter_mut().zip(lens.iter()) {
            *slot = alloc::vec![false; *len];
        }
        let tree = &self.tree;
        // 骨組み・動き・疎な accessor があれば、全部をそのまま渡す（段がどこを読むか分からない）
        let unusual = tree.get("skins").map(|v| v.truthy()).unwrap_or(false)
            || tree.get("animations").map(|v| v.truthy()).unwrap_or(false)
            || matches!(tree.get("accessors"), Some(Value::Array(items)) if items.iter().any(|a| a.get("sparse").is_some()));
        if unusual {
            for slot in self.full.iter_mut() {
                for flag in slot.iter_mut() {
                    *flag = true;
                }
            }
            return;
        }
        if let Some(Value::Array(meshes)) = tree.get("meshes") {
            for (index, mesh) in meshes.iter().enumerate() {
                if !matches!(mesh, Value::Object(_)) || mesh_is_full(mesh, kind) {
                    self.full[0][index] = true;
                }
            }
        }
        if let Some(Value::Array(nodes)) = tree.get("nodes") {
            for (index, node) in nodes.iter().enumerate() {
                self.full[1][index] = match node {
                    Value::Object(_) => match node.get("mesh") {
                        None => false,
                        Some(value) => match index_of(Some(value)) {
                            Some(mesh) if mesh < lens[0] => self.full[0][mesh],
                            _ => true,
                        },
                    },
                    _ => true,
                };
            }
        }
        // そのまま渡すメッシュが指す accessor
        let mut all_accessors = false;
        if let Some(Value::Array(meshes)) = tree.get("meshes") {
            for (index, mesh) in meshes.iter().enumerate() {
                if !self.full[0][index] {
                    continue;
                }
                let primitives = match mesh.get("primitives") {
                    Some(Value::Array(primitives)) => primitives,
                    None => continue,
                    Some(_) => {
                        all_accessors = true;
                        continue;
                    }
                };
                for primitive in primitives.iter() {
                    let mut refs: Vec<&Value<'_>> = Vec::new();
                    match primitive.get("attributes") {
                        Some(Value::Object(attributes)) => refs.extend(attributes.iter().map(|(_, v)| v)),
                        None => {}
                        Some(_) => all_accessors = true,
                    }
                    if let Some(value) = primitive.get("indices") {
                        refs.push(value);
                    }
                    match primitive.get("targets") {
                        Some(Value::Array(targets)) => {
                            for target in targets.iter() {
                                match target.as_object() {
                                    Some(entries) => refs.extend(entries.iter().map(|(_, v)| v)),
                                    None => all_accessors = true,
                                }
                            }
                        }
                        None => {}
                        Some(_) => all_accessors = true,
                    }
                    for value in refs {
                        match index_of(Some(value)) {
                            Some(accessor) if accessor < lens[2] => self.full[2][accessor] = true,
                            _ => all_accessors = true,
                        }
                    }
                }
            }
        }
        if all_accessors {
            for flag in self.full[2].iter_mut() {
                *flag = true;
            }
        }
        // そのまま渡す accessor と画像が指す bufferView（番号でない物があれば全部）
        let mut all_views = false;
        if let Some(Value::Array(accessors)) = tree.get("accessors") {
            for (index, accessor) in accessors.iter().enumerate() {
                if !matches!(accessor, Value::Object(_)) {
                    self.full[2][index] = true;
                    all_views = true;
                    continue;
                }
                if self.full[2][index] {
                    match accessor.get("bufferView") {
                        None => {}
                        value => match index_of(value) {
                            Some(view) if view < lens[3] => self.full[3][view] = true,
                            _ => all_views = true,
                        },
                    }
                }
            }
        }
        if let Some(Value::Array(images)) = tree.get("images") {
            for image in images.iter() {
                match image.get("bufferView") {
                    None => {}
                    value => match index_of(value) {
                        Some(view) if view < lens[3] => self.full[3][view] = true,
                        _ => all_views = true,
                    },
                }
            }
        }
        if let Some(Value::Array(views)) = tree.get("bufferViews") {
            for (index, view) in views.iter().enumerate() {
                if !matches!(view, Value::Object(_)) {
                    self.full[3][index] = true;
                }
            }
        }
        if all_views {
            for flag in self.full[3].iter_mut() {
                *flag = true;
            }
        }
    }

    fn view(&mut self, kind: u32) -> Option<Vec<u8>> {
        self.choose(kind);
        let extras_keys: &[&str] = if kind == VIEW_MORPH { &MORPH_EXTRAS } else { &TIRE_EXTRAS };
        let adopt_form = if self.neutral { Form::Adopt } else { Form::Plain };
        let items = self.tree.as_object()?;
        let mut out = Vec::with_capacity(1 << 19);
        out.push(b'{');
        for (position, (name, value)) in items.iter().enumerate() {
            if position > 0 {
                out.push(b',');
            }
            json::write_string(&mut out, name.as_str());
            out.push(b':');
            let array_kind = ARRAYS.iter().position(|array| *array == name.as_str());
            let ok = match (array_kind, value) {
                (Some(kind_index), Value::Array(elements)) => {
                    out.push(b'[');
                    let mut ok = true;
                    for (index, element) in elements.iter().enumerate() {
                        if index > 0 {
                            out.push(b',');
                        }
                        ok = if self.full[kind_index][index] {
                            let form = if kind_index < 2 { adopt_form } else { Form::Plain };
                            if form == Form::Plain && self.copy_span(&mut out, kind_index, index) {
                                true
                            } else {
                                write_item(&mut out, element, form, kind_index == 0)
                            }
                        } else if kind_index < 2 {
                            write_stub(&mut out, kind_index, index, element, extras_keys, self.neutral)
                        } else {
                            json::write_string(&mut out, SLOT_STUB);
                            true
                        };
                        if !ok {
                            break;
                        }
                    }
                    out.push(b']');
                    ok
                }
                (None, Value::Array(elements)) if name.as_str() == "scenes" => {
                    out.push(b'[');
                    let mut ok = true;
                    for (index, element) in elements.iter().enumerate() {
                        if index > 0 {
                            out.push(b',');
                        }
                        ok = write_item(&mut out, element, adopt_form, false);
                        if !ok {
                            break;
                        }
                    }
                    out.push(b']');
                    ok
                }
                _ => write_value(&mut out, value),
            };
            if !ok {
                return None;
            }
        }
        out.push(b'}');
        Some(out)
    }

    /// Python の文書の配列の要素が身代わりなら、元の要素の番号（accessor・bufferView は位置）。
    fn stub_index(&self, kind: usize, position: usize, element: &Value<'_>) -> Result<Option<usize>, ()> {
        let (stub_kind, index) = match stub_marker(element) {
            Some(marker) => marker,
            None => return Ok(None),
        };
        let index = if index < 0 { position as i64 } else { index };
        if stub_kind != kind as i64 || index < 0 {
            return Err(());
        }
        let index = index as usize;
        if self.full[kind].get(index) != Some(&false) {
            return Err(());
        }
        if kind >= 2 && index != position {
            return Err(()); // accessor・bufferView の身代わりは動かさない
        }
        Ok(Some(index))
    }

    /// 書き出しながら差し替える（表示しないメッシュを除かないとき）。
    fn commit_streaming(&self, python: &Value<'_>, seal_all: bool) -> Option<Vec<u8>> {
        let items = python.as_object()?;
        let neutral_after = glbcheck::firstparty_neutral(python).ok()?;
        // Python の部品（旧名を提示した形）は seal の形、元の部品は adopt（→ seal）の形で書く
        let python_form = if seal_all && neutral_after { Form::Seal } else { Form::Plain };
        let original_form = match (self.neutral, seal_all && neutral_after) {
            (true, true) => Form::SealAdopt,
            (true, false) => Form::Adopt,
            (false, true) => Form::Seal,
            (false, false) => Form::Plain,
        };
        let mut out = Vec::with_capacity(self.data.len() / 4);
        out.push(b'{');
        for (position, (name, value)) in items.iter().enumerate() {
            if position > 0 {
                out.push(b',');
            }
            json::write_string(&mut out, name.as_str());
            out.push(b':');
            let array_kind = ARRAYS.iter().position(|array| *array == name.as_str());
            let ok = match (array_kind, value) {
                (Some(kind), Value::Array(elements)) => {
                    let originals = match self.tree.get(ARRAYS[kind]) {
                        Some(Value::Array(originals)) => &originals[..],
                        _ => &[][..],
                    };
                    out.push(b'[');
                    let mut ok = true;
                    for (index, element) in elements.iter().enumerate() {
                        if index > 0 {
                            out.push(b',');
                        }
                        ok = match self.stub_index(kind, index, element) {
                            Err(()) => false,
                            Ok(Some(original)) => match originals.get(original) {
                                Some(item) if kind < 2 => {
                                    let unchanged = original_form == Form::Plain
                                        || (original_form == Form::SealAdopt && !has_legacy_records(item, kind == 0));
                                    (unchanged && self.copy_span(&mut out, kind, original))
                                        || write_item(&mut out, item, original_form, kind == 0)
                                }
                                Some(item) => self.copy_span(&mut out, kind, original) || write_value(&mut out, item),
                                None => false,
                            },
                            Ok(None) if kind < 2 => write_item(&mut out, element, python_form, kind == 0),
                            Ok(None) => write_value(&mut out, element),
                        };
                        if !ok {
                            break;
                        }
                    }
                    out.push(b']');
                    ok
                }
                (None, Value::Array(elements)) if name.as_str() == "scenes" => {
                    out.push(b'[');
                    let mut ok = true;
                    for (index, element) in elements.iter().enumerate() {
                        if index > 0 {
                            out.push(b',');
                        }
                        ok = write_item(&mut out, element, python_form, false);
                        if !ok {
                            break;
                        }
                    }
                    out.push(b']');
                    ok
                }
                (Some(_), other) | (None, other) => !contains_stub(other) && write_value(&mut out, other),
            };
            if !ok {
                return None;
            }
        }
        out.push(b'}');
        Some(out)
    }

    /// 写して差し替え、表示しないメッシュを除いてから書く（ホイールの形の段の最後の書き出し）。
    fn commit_dropping(&mut self, mut python: Value<'_>, binary: &[u8], seal_all: bool) -> Option<(Vec<u8>, Vec<u8>)> {
        {
            let items = python.as_object_mut()?;
            for (name, value) in items.iter_mut() {
                let kind = match ARRAYS.iter().position(|array| *array == name.as_str()) {
                    Some(kind) => kind,
                    None => {
                        if contains_stub(value) {
                            return None;
                        }
                        continue;
                    }
                };
                let originals = match self.tree.get(ARRAYS[kind]) {
                    Some(Value::Array(originals)) => &originals[..],
                    _ => &[][..],
                };
                if let Value::Array(elements) = value {
                    for position in 0..elements.len() {
                        let index = match self.stub_index(kind, position, &elements[position]) {
                            Err(()) => return None,
                            Ok(None) => continue,
                            Ok(Some(index)) => index,
                        };
                        let mut item = originals.get(index)?.clone();
                        if kind < 2 && self.neutral {
                            // 元の部品に旧名の提示をする（Python の部品は提示済みで、もう一度しても変わらない）
                            let mut wrapper = Value::Object(alloc::vec![(
                                Str::Raw(if kind == 0 { "meshes" } else { "nodes" }),
                                Value::Array(alloc::vec![item]),
                            )]);
                            if !adopt_records_only(&mut wrapper) {
                                return None;
                            }
                            item = match wrapper {
                                Value::Object(mut entries) => match entries.pop()?.1 {
                                    Value::Array(mut one) => one.pop()?,
                                    _ => return None,
                                },
                                _ => return None,
                            };
                        }
                        elements[position] = item;
                    }
                } else if contains_stub(value) {
                    return None;
                }
            }
        }
        let (packed, info) = crate::compact::drop_hidden_meshes(&mut python, binary)?;
        if seal_all && !seal(&mut python) {
            return None;
        }
        let text = glb::dump(&python, true)?;
        Some((glb::assemble(&text, Some(&packed)), info))
    }

    fn commit(&mut self, python_json: &[u8], binary: &[u8], mode: u32) -> Option<()> {
        let python = json::parse(python_json)?;
        if !matches!(python, Value::Object(_)) {
            return None;
        }
        self.info.clear();
        if mode & COMMIT_DROP_HIDDEN != 0 {
            let (glb_bytes, info) = self.commit_dropping(python, binary, mode & COMMIT_SEAL != 0)?;
            self.result = glb_bytes;
            self.info = info;
        } else {
            let text = self.commit_streaming(&python, mode & COMMIT_SEAL != 0)?;
            self.result = glb::assemble(&text, Some(binary));
        }
        Some(())
    }
}

/// 第一者の形かを確かめずに、記録に adopt をする（呼ぶ側が第一者の GLB と分かっているとき）。
fn adopt_records_only(document: &mut Value<'_>) -> bool {
    record_extras(document, |extras| {
        let snapshot: Vec<(String, Value<'_>)> = extras
            .iter()
            .filter_map(|(name, value)| modern_suffix(name.as_str()).map(|suffix| (String::from(suffix), value.clone())))
            .collect();
        for (suffix, value) in snapshot {
            let mut legacy = String::from("lo4_");
            legacy.push_str(&suffix);
            if let Some((_, existing)) = extras.iter().find(|(name, _)| name.as_str() == legacy.as_str()) {
                if py_equal(existing, &value) != Some(true) {
                    return false;
                }
            }
            set_key(extras, Str::Owned(legacy), value);
        }
        true
    })
}

/// 部品の extras（mesh なら primitives の extras も）に、旧名（lo4_*）の鍵があるか（あれば seal(adopt(元)) が元と違う）。
fn has_legacy_records(item: &Value<'_>, is_mesh: bool) -> bool {
    let extras_has = |holder: &Value<'_>| -> bool {
        matches!(holder.get("extras"), Some(Value::Object(extras)) if extras.iter().any(|(name, _)| legacy_suffix(name.as_str()).is_some()))
    };
    if extras_has(item) {
        return true;
    }
    if is_mesh {
        if let Some(Value::Array(primitives)) = item.get("primitives") {
            return primitives.iter().any(|primitive| matches!(primitive, Value::Object(_)) && extras_has(primitive));
        }
    }
    false
}

fn stub_marker(element: &Value<'_>) -> Option<(i64, i64)> {
    let items = element.as_object()?;
    let (name, value) = items.first()?;
    if name.as_str() != STUB {
        return None;
    }
    let pair = value.as_array()?;
    if pair.len() != 2 {
        return None;
    }
    match (&pair[0], &pair[1]) {
        (Value::Int(kind), Value::Int(index)) => Some((*kind, *index)),
        _ => None,
    }
}

fn contains_stub(value: &Value<'_>) -> bool {
    match value {
        Value::Array(items) => items.iter().any(|item| stub_marker(item).is_some()),
        _ => false,
    }
}

// ---- 比べ（旧名を提示した形どうしの Python の ==） ----

/// 旧名を提示した extras の（鍵, 値）の一覧（値は元の木を指す）。
fn adopted_pairs<'v, 'a>(items: &'v [(Str<'a>, Value<'a>)], neutral: bool) -> Vec<(&'v str, &'v Value<'a>)> {
    let mut out: Vec<(&str, &Value<'_>)> = Vec::with_capacity(items.len() + 8);
    for (name, value) in items.iter() {
        out.push((name.as_str(), adopted_get(items, name.as_str(), neutral).unwrap_or(value)));
    }
    if neutral {
        for (name, value) in items.iter() {
            if let Some(suffix) = modern_suffix(name.as_str()) {
                if find(items, "lo4_", suffix).is_none() {
                    // 旧名の文字列は元の木に無いので、新しい名前の位置の印として後で比べる
                    out.push((name.as_str(), value));
                }
            }
        }
    }
    out
}

fn adopted_extras_equal(a: &[(Str<'_>, Value<'_>)], a_neutral: bool, b: &[(Str<'_>, Value<'_>)], b_neutral: bool) -> Option<bool> {
    // 旧名の別名（後ろに足す分）は、新しい名前と同じ値なので、鍵の集合と値を次のように比べる：
    //   提示の後の鍵の集合 = 元の鍵 ∪ {lo4_X : lo4fh6_X がある}。値は旧名なら新しい名前の値。
    let keys = |items: &[(Str<'_>, Value<'_>)], neutral: bool| -> usize { adopted_len(items, neutral) };
    if keys(a, a_neutral) != keys(b, b_neutral) {
        return Some(false);
    }
    let pairs_a = adopted_pairs(a, a_neutral);
    // a の元の鍵（と旧名の値）
    for (name, value) in pairs_a.iter().take(a.len()) {
        let other = match adopted_get(b, name, b_neutral) {
            Some(other) => other,
            None => return Some(false),
        };
        if !py_equal(value, other)? {
            return Some(false);
        }
    }
    // a で足される旧名（lo4_X、値は lo4fh6_X）：b にも同じ旧名があり、値が同じか
    for (name, value) in pairs_a.iter().skip(a.len()) {
        let suffix = modern_suffix(name)?;
        let mut legacy = String::from("lo4_");
        legacy.push_str(suffix);
        let other = match adopted_get(b, &legacy, b_neutral) {
            Some(other) => other,
            None => return Some(false),
        };
        if !py_equal(value, other)? {
            return Some(false);
        }
    }
    Some(true)
}

/// 旧名を提示した形どうしの部品（mesh・node・primitive）の Python の ==。
pub fn adopted_item_equal(a: &Value<'_>, a_neutral: bool, b: &Value<'_>, b_neutral: bool, is_mesh: bool) -> Option<bool> {
    let (x, y) = match (a, b) {
        (Value::Object(x), Value::Object(y)) => (x, y),
        _ => return py_equal(a, b),
    };
    if x.len() != y.len() {
        return Some(false);
    }
    for (name, value) in x.iter() {
        let other = match y.iter().find(|(key, _)| key.as_str() == name.as_str()) {
            Some((_, other)) => other,
            None => return Some(false),
        };
        let same = match (name.as_str(), value, other) {
            ("extras", Value::Object(p), Value::Object(q)) => adopted_extras_equal(p, a_neutral, q, b_neutral)?,
            ("primitives", Value::Array(p), Value::Array(q)) if is_mesh => {
                if p.len() != q.len() {
                    false
                } else {
                    let mut all = true;
                    for (s, t) in p.iter().zip(q.iter()) {
                        if !adopted_item_equal(s, a_neutral, t, b_neutral, false)? {
                            all = false;
                            break;
                        }
                    }
                    all
                }
            }
            _ => py_equal(value, other)?,
        };
        if !same {
            return Some(false);
        }
    }
    Some(true)
}

// ---- C の窓口 ----

/// GLB を開く。data は Python が lo4_doc_close まで持ち続けること。失敗は null（Python の処理に任せる）。
/// out_bin：BIN の位置と長さ（2 つの usize）。
///
/// # Safety
/// data は len バイトの読める領域を指し、lo4_doc_close まで変わらないこと。out_bin は 2 つの usize の領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_open(data: *const u8, len: usize, mode: u32, out_bin: *mut usize) -> *mut Doc {
    if data.is_null() || out_bin.is_null() {
        return core::ptr::null_mut();
    }
    let input: &'static [u8] = core::slice::from_raw_parts(data, len);
    match open(input, mode) {
        Some(doc) => {
            *out_bin = doc.bin_start;
            *out_bin.add(1) = doc.bin_len;
            Box::into_raw(doc)
        }
        None => core::ptr::null_mut(),
    }
}

/// 身代わり入りの文書の JSON を書く（kind：VIEW_TIRE・VIEW_MORPH）。戻り値は copy_out と同じ。-1 は扱わない。
///
/// # Safety
/// doc は lo4_doc_open が返した物、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_view(doc: *mut Doc, kind: u32, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if doc.is_null() {
        return -1;
    }
    let doc = &mut *doc;
    if doc.view_text.is_empty() {
        match doc.view(kind) {
            Some(text) => doc.view_text = text,
            None => return -1,
        }
    }
    let code = copy_out(&doc.view_text, out, cap, needed);
    if code >= 0 {
        doc.view_text = Vec::new();
    }
    code
}

/// Python が書き換えた文書（身代わり入りの JSON）と BIN から GLB を作り、部品の中に置く。戻り値は GLB の長さ、
/// -1 は扱わない（Python の処理でやり直す）。GLB は lo4_doc_take で受け取る。
///
/// # Safety
/// doc は lo4_doc_open が返した物。python_json・binary はそれぞれの長さの読める領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_commit(doc: *mut Doc, python_json: *const u8, python_len: usize, binary: *const u8,
                                        binary_len: usize, mode: u32) -> i64 {
    if doc.is_null() || python_json.is_null() || (binary.is_null() && binary_len > 0) {
        return -1;
    }
    let doc = &mut *doc;
    let text = core::slice::from_raw_parts(python_json, python_len);
    let bin: &[u8] = if binary_len == 0 { &[] } else { core::slice::from_raw_parts(binary, binary_len) };
    match doc.commit(text, bin, mode) {
        Some(()) => doc.result.len() as i64,
        None => {
            doc.result = Vec::new();
            -1
        }
    }
}

/// 作った GLB（または記録の JSON）を写す。which：0 = GLB、1 = 記録（表示しないメッシュを除いた数など）。
///
/// # Safety
/// doc は lo4_doc_open が返した物、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_take(doc: *mut Doc, which: u32, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if doc.is_null() {
        return -1;
    }
    let doc = &mut *doc;
    let data: &[u8] = if which == 0 { &doc.result } else { &doc.info };
    copy_out(data, out, cap, needed)
}

/// 開いた文書を捨てる。
///
/// # Safety
/// doc は lo4_doc_open が返した物で、まだ捨てていないこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_doc_close(doc: *mut Doc) {
    if !doc.is_null() {
        drop(Box::from_raw(doc));
    }
}
