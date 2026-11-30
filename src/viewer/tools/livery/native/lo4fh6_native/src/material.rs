//! 材質の値の読み取り（2026-11-22）。
//!
//! 今までの Python の処理と同じ判定・同じ順で、原本のバイト列から位置・番号・生の値を取り出す。値を数にする所
//! （struct の読み取り・round）と辞書を作る所は Python に残す（tools/livery/native_material.py）。
//! 少しでも想定外なら負の値を返し、呼び出し側は今までの Python の処理で読み直す（エラーの文言も今までどおり）。
//!
//! - lo4_grub_table：ModelBin・MatI の束（burG）の項目の表。wheel_morph_internal._parse_blobs・
//!   material_runtime._embedded_bundle_payloads と同じ検査。
//! - lo4_xml_elements：シェーダーの XML の要素と属性の位置。今の原本の形（ASCII・実体参照なし・名前空間なし）だけを
//!   読み、それ以外は Python の ElementTree に任せる。
//! - lo4_shader_ids：XML の Parameter・Texture の名前から ShaderBin の中の番号と既定値の記録の位置を探す
//!   （material_runtime._shader_parameter_ids_uncached・_shader_texture_parameter_ids_uncached と同じ）。
//! - lo4_material_overrides：材質の上書きの記録の位置（decode_material_override・
//!   decode_material_texture_override と同じ探し方）。
//! - lo4_material_refs：材質の中の文字列から、シェーダーの系統・Game:\ の参照（ascii_strings・
//!   shader_family_from_material・_game_refs_from_material と同じ）。
//! - lo4_mtpr_records：MTPR の記録（body_trim_default_color._read_parameters_tolerant・
//!   source_tire_shader_binding._read_parameters と同じ）。
//! - lo4_dfpr_records：ShaderBin の DFPR 2.1 の記録（part_material_fields.decode_dfpr_records と同じ）。

use alloc::vec::Vec;

/// 書き出し先（足りなくても数え続け、必要な大きさを返す）。
pub(crate) struct Out {
    ptr: *mut u8,
    cap: usize,
    pos: usize,
}

impl Out {
    pub(crate) fn new(ptr: *mut u8, cap: usize) -> Out {
        Out { ptr: if cap == 0 { core::ptr::null_mut() } else { ptr }, cap, pos: 0 }
    }

    pub(crate) fn bytes(&mut self, data: &[u8]) {
        if !self.ptr.is_null() && self.pos + data.len() <= self.cap {
            unsafe { core::ptr::copy_nonoverlapping(data.as_ptr(), self.ptr.add(self.pos), data.len()) };
        }
        self.pos += data.len();
    }

    pub(crate) fn u8(&mut self, value: u8) {
        self.bytes(&[value]);
    }

    fn u16(&mut self, value: u16) {
        self.bytes(&value.to_le_bytes());
    }

    pub(crate) fn u32(&mut self, value: u32) {
        self.bytes(&value.to_le_bytes());
    }

    /// 書き終えたときの戻り値：入りきれば書いた大きさ、入らなければ -3（needed に必要な大きさ）。
    pub(crate) fn finish(&self, needed: *mut usize) -> i64 {
        if !needed.is_null() {
            unsafe { *needed = self.pos };
        }
        if self.pos <= self.cap && !self.ptr.is_null() {
            self.pos as i64
        } else if self.pos == 0 {
            0
        } else {
            -3
        }
    }
}

#[inline]
fn u16_at(data: &[u8], at: usize) -> u16 {
    u16::from_le_bytes([data[at], data[at + 1]])
}

#[inline]
fn u32_at(data: &[u8], at: usize) -> u32 {
    u32::from_le_bytes([data[at], data[at + 1], data[at + 2], data[at + 3]])
}

/// data の中で needle が最初に現れる start 以降の位置（bytes.find と同じ）。
pub(crate) fn find(data: &[u8], needle: &[u8], start: usize) -> Option<usize> {
    let n = needle.len();
    if n == 0 {
        return if start <= data.len() { Some(start) } else { None };
    }
    if data.len() < n || start > data.len() - n {
        return None;
    }
    let first = needle[0];
    let mut i = start;
    let last = data.len() - n;
    while i <= last {
        if data[i] == first && &data[i..i + n] == needle {
            return Some(i);
        }
        i += 1;
    }
    None
}

// ---- ModelBin・MatI の束（burG） ----

const TAG_GRUB: u32 = 0x47727562;

/// 束の項目の表。flags の bit0：付属情報（名前・番号など）も読む（_parse_blobs）。max_count：項目の数の上限
/// （_parse_blobs は 20000、_embedded_bundle_payloads は 4096）。
///
/// 出力：項目の数（u32）、項目ごとに 種類（u32）・版（u8 ×2）・付属情報の数（u16）・本体の位置（u32）・大きさ（u32）、
/// flags の bit0 なら続けて付属情報ごとに 種類（u32）・位置（u32）・大きさ（u32）。
/// 戻り値：書いた大きさ、-1 引数、-2 形式（Python が今までのエラーを出す）、-3 out が小さい（needed に大きさ）。
///
/// # Safety
/// data は len バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_grub_table(
    data: *const u8,
    len: usize,
    flags: u32,
    max_count: u32,
    out: *mut u8,
    cap: usize,
    needed: *mut usize,
) -> i64 {
    if data.is_null() {
        return -1;
    }
    let data = core::slice::from_raw_parts(data, len);
    let n = data.len();
    if n < 16 || u32_at(data, 0) != TAG_GRUB {
        return -2;
    }
    let (major, minor) = (data[4], data[5]);
    let (count, headers) = if major > 1 || (major == 1 && minor >= 1) {
        if n < 20 {
            return -2;
        }
        (u32_at(data, 16) as usize, 20usize)
    } else {
        (u16_at(data, 6) as usize, 16usize)
    };
    if count > max_count as usize || headers + count * 24 > n {
        return -2;
    }
    let with_meta = flags & 1 != 0;
    let mut writer = Out::new(out, cap);
    writer.u32(count as u32);
    for index in 0..count {
        let base = headers + index * 24;
        let tag = u32_at(data, base);
        let (bmaj, bmin) = (data[base + 4], data[base + 5]);
        let meta_count = u16_at(data, base + 6) as usize;
        let meta_offset = u32_at(data, base + 8) as usize;
        let data_offset = u32_at(data, base + 12) as usize;
        let compressed = u32_at(data, base + 16);
        let uncompressed = u32_at(data, base + 20);
        let size = if uncompressed != 0 { uncompressed } else { compressed } as usize;
        if compressed != uncompressed && uncompressed != 0 {
            return -2;
        }
        if data_offset + size > n {
            return -2;
        }
        writer.u32(tag);
        writer.u8(bmaj);
        writer.u8(bmin);
        writer.u16(meta_count as u16);
        writer.u32(data_offset as u32);
        writer.u32(size as u32);
        if with_meta {
            for i in 0..meta_count {
                let at = meta_offset + i * 8;
                if at + 8 > n {
                    return -2;
                }
                let meta_tag = u32_at(data, at);
                let meta_flags = u16_at(data, at + 4) as usize;
                let relative = u16_at(data, at + 6) as usize;
                let meta_size = meta_flags >> 4;
                let start = at + relative;
                if start + meta_size > n {
                    return -2;
                }
                writer.u32(meta_tag);
                writer.u32(start as u32);
                writer.u32(meta_size as u32);
            }
        }
    }
    writer.finish(needed)
}

// ---- シェーダーの XML（今の原本の形だけ） ----

struct Element {
    depth: u16,
    parent: i32,
    tag: (usize, usize),
    attrs: Vec<(usize, usize, usize, usize)>,
}

#[inline]
fn is_space(c: u8) -> bool {
    c == b' ' || c == b'\t' || c == b'\r' || c == b'\n'
}

#[inline]
fn name_start(c: u8) -> bool {
    c.is_ascii_alphabetic() || c == b'_'
}

#[inline]
fn name_char(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'_' || c == b'-' || c == b'.'
}

/// 名前（ASCII の英字か _ で始まり、英数字・_・-・. が続く）の終わり。名前でなければ None。
fn read_name(xml: &[u8], at: usize) -> Option<usize> {
    if at >= xml.len() || !name_start(xml[at]) {
        return None;
    }
    let mut end = at + 1;
    while end < xml.len() && name_char(xml[end]) {
        end += 1;
    }
    // 名前空間の接頭辞（:）は扱わない
    if end < xml.len() && xml[end] == b':' {
        return None;
    }
    Some(end)
}

fn skip_space(xml: &[u8], mut at: usize) -> usize {
    while at < xml.len() && is_space(xml[at]) {
        at += 1;
    }
    at
}

/// コメント（<!-- … -->）の後ろの位置。中の -- は XML の誤りなので扱わない。
fn skip_comment(xml: &[u8], at: usize) -> Option<usize> {
    let body = at + 4;
    let end = find(xml, b"--", body)?;
    if end + 2 < xml.len() && xml[end + 2] == b'>' {
        Some(end + 3)
    } else {
        None
    }
}

/// 処理命令（<? … ?>）の後ろの位置。先頭の XML 宣言は、符号化の指定が UTF-8 か無いときだけ。
fn skip_pi(xml: &[u8], at: usize, first: bool) -> Option<usize> {
    let end = find(xml, b"?>", at + 2)?;
    let body = &xml[at + 2..end];
    let target_end = body.iter().position(|&c| is_space(c)).unwrap_or(body.len());
    let target = &body[..target_end];
    if target.eq_ignore_ascii_case(b"xml") {
        if !first || target != b"xml" {
            return None;
        }
        // encoding="…" があれば utf-8 だけ
        if let Some(pos) = find(body, b"encoding", 0) {
            let rest = &body[pos + 8..];
            let mut i = 0;
            while i < rest.len() && (is_space(rest[i]) || rest[i] == b'=') {
                i += 1;
            }
            if i >= rest.len() || !(rest[i] == b'"' || rest[i] == b'\'') {
                return None;
            }
            let quote = rest[i];
            let close = rest[i + 1..].iter().position(|&c| c == quote)?;
            let value = &rest[i + 1..i + 1 + close];
            if !value.eq_ignore_ascii_case(b"utf-8") {
                return None;
            }
        }
    }
    Some(end + 2)
}

/// XML を要素の表にする。扱わない形なら None。
fn parse_xml(xml: &[u8]) -> Option<Vec<Element>> {
    // ASCII で、制御文字はタブ・改行だけ。実体参照（&）・CDATA・DOCTYPE は扱わない。
    for &c in xml.iter() {
        if c >= 0x80 || (c < 0x20 && !is_space(c)) || c == b'&' {
            return None;
        }
    }
    let n = xml.len();
    let mut elements: Vec<Element> = Vec::new();
    let mut stack: Vec<usize> = Vec::new();
    let mut at = 0usize;
    let mut root_done = false;
    let mut first = true;
    while at < n {
        if xml[at] != b'<' {
            // 文字の部分：根の外は空白だけ。]]> は誤り。
            let next = find(xml, b"<", at).unwrap_or(n);
            let text = &xml[at..next];
            if stack.is_empty() && !text.iter().all(|&c| is_space(c)) {
                return None;
            }
            if find(text, b"]]>", 0).is_some() {
                return None;
            }
            at = next;
            first = false;
            continue;
        }
        if xml[at..].starts_with(b"<!--") {
            at = skip_comment(xml, at)?;
            first = false;
            continue;
        }
        if xml[at..].starts_with(b"<?") {
            at = skip_pi(xml, at, first && at == 0)?;
            first = false;
            continue;
        }
        first = false;
        if xml[at..].starts_with(b"<!") {
            return None;
        }
        if xml[at..].starts_with(b"</") {
            let name_end = read_name(xml, at + 2)?;
            let open = stack.pop()?;
            let (ts, te) = elements[open].tag;
            if &xml[ts..te] != &xml[at + 2..name_end] {
                return None;
            }
            let close = skip_space(xml, name_end);
            if close >= n || xml[close] != b'>' {
                return None;
            }
            at = close + 1;
            if stack.is_empty() {
                root_done = true;
            }
            continue;
        }
        // 開始の札
        if root_done {
            return None;
        }
        let name_end = read_name(xml, at + 1)?;
        let mut element = Element {
            depth: stack.len() as u16,
            parent: match stack.last() {
                Some(&parent) => parent as i32,
                None => -1,
            },
            tag: (at + 1, name_end),
            attrs: Vec::new(),
        };
        let mut cursor = name_end;
        let empty;
        loop {
            let spaced = cursor < n && is_space(xml[cursor]);
            cursor = skip_space(xml, cursor);
            if cursor >= n {
                return None;
            }
            if xml[cursor] == b'>' {
                empty = false;
                cursor += 1;
                break;
            }
            if xml[cursor] == b'/' {
                if cursor + 1 < n && xml[cursor + 1] == b'>' {
                    empty = true;
                    cursor += 2;
                    break;
                }
                return None;
            }
            if !spaced {
                return None;
            }
            let attr_end = read_name(xml, cursor)?;
            let attr = (cursor, attr_end);
            if xml[attr.0..attr.1].starts_with(b"xmlns") {
                return None;
            }
            let mut eq = skip_space(xml, attr_end);
            if eq >= n || xml[eq] != b'=' {
                return None;
            }
            eq = skip_space(xml, eq + 1);
            if eq >= n || !(xml[eq] == b'"' || xml[eq] == b'\'') {
                return None;
            }
            let quote = xml[eq];
            let value_start = eq + 1;
            let value_end = value_start + xml[value_start..].iter().position(|&c| c == quote)?;
            let value = &xml[value_start..value_end];
            // < は誤り。タブ・改行は属性の値の正規化（空白にする）が要るので扱わない。
            if value.iter().any(|&c| c == b'<' || c == b'\t' || c == b'\r' || c == b'\n') {
                return None;
            }
            for &(s, e, _, _) in element.attrs.iter() {
                if &xml[s..e] == &xml[attr.0..attr.1] {
                    return None; // 同じ属性が 2 つは誤り
                }
            }
            if element.attrs.try_reserve(1).is_err() {
                return None;
            }
            element.attrs.push((attr.0, attr.1, value_start, value_end));
            cursor = value_end + 1;
        }
        if elements.try_reserve(1).is_err() || elements.len() >= 1_000_000 {
            return None;
        }
        elements.push(element);
        let index = elements.len() - 1;
        if empty {
            if stack.is_empty() {
                root_done = true;
            }
        } else {
            if stack.try_reserve(1).is_err() || stack.len() >= 256 {
                return None;
            }
            stack.push(index);
        }
        at = cursor;
    }
    if !stack.is_empty() || !root_done || elements.is_empty() {
        return None;
    }
    Some(elements)
}

fn write_elements(writer: &mut Out, elements: &[Element]) {
    writer.u32(elements.len() as u32);
    for element in elements.iter() {
        writer.u16(element.depth);
        writer.u32(element.parent as u32);
        writer.u32(element.tag.0 as u32);
        writer.u32((element.tag.1 - element.tag.0) as u32);
        writer.u16(element.attrs.len() as u16);
        for &(ns, ne, vs, ve) in element.attrs.iter() {
            writer.u32(ns as u32);
            writer.u32((ne - ns) as u32);
            writer.u32(vs as u32);
            writer.u32((ve - vs) as u32);
        }
    }
}

/// シェーダーの XML の要素と属性の位置。
///
/// 出力：要素の数（u32）、要素ごとに 深さ（u16）・親の番号（u32、根は 0xFFFFFFFF）・名前の位置と長さ（u32 ×2）・
/// 属性の数（u16）、属性ごとに 名前の位置と長さ・値の位置と長さ（u32 ×4）。値は実体参照も正規化も無い ASCII。
/// 戻り値：書いた大きさ、-1 引数、-2 扱わない形（Python の ElementTree で読む）、-3 out が小さい。
///
/// # Safety
/// xml は len バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_xml_elements(xml: *const u8, len: usize, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if xml.is_null() {
        return -1;
    }
    let xml = core::slice::from_raw_parts(xml, len);
    let elements = match parse_xml(xml) {
        Some(elements) => elements,
        None => return -2,
    };
    let mut writer = Out::new(out, cap);
    write_elements(&mut writer, &elements);
    writer.finish(needed)
}

// ---- 引数の名前から ShaderBin の中の番号 ----

const BASE_SUFFIXES: [&[u8]; 14] = [
    b"ColorParam", b"CarLightParam", b"Vector2", b"Vector3", b"Vector4", b"_floatVal", b"floatVal", b"Bool",
    b"_Texture", b"Texture", b"_Value", b"Value", b"_HeightScale", b"HeightScale",
];

/// material_runtime.shader_base_name と同じ（ASCII の名前だけ）。
fn shader_base_name(name: &[u8]) -> &[u8] {
    let mut name = name;
    let mut changed = true;
    while changed && !name.is_empty() {
        changed = false;
        for suffix in BASE_SUFFIXES.iter() {
            if name.ends_with(suffix) && name.len() > suffix.len() {
                name = &name[..name.len() - suffix.len()];
                changed = true;
                break;
            }
        }
    }
    while let Some((&b'_', rest)) = name.split_last() {
        name = rest;
    }
    name
}

/// _shader_parameter_ids_uncached の候補の探し方（名前の後ろの 4 バイトが番号、03 04 番号 01 の記録があるもの、
/// 位置の一番後ろ）。(名前の位置, 番号, 記録の位置)。
fn resolve_id(shader: &[u8], base: &[u8]) -> Option<(usize, [u8; 4], usize)> {
    let mut best: Option<(usize, [u8; 4], usize)> = None;
    let mut start = 0usize;
    while let Some(pos) = find(shader, base, start) {
        let end = pos + base.len();
        if end + 4 <= shader.len() {
            let id = [shader[end], shader[end + 1], shader[end + 2], shader[end + 3]];
            let prefix = [3u8, 4, id[0], id[1], id[2], id[3], 1];
            if let Some(record) = find(shader, &prefix, 0) {
                best = Some((pos, id, record));
            }
        }
        start = pos + 1;
    }
    best
}

/// XML の Parameter・Texture（根より下の全部、文書の順）の番号を ShaderBin から探す。
///
/// 出力：lo4_xml_elements と同じ要素の表、続けて 行の数（u32）、行ごとに 要素の番号（u32）・種類（u8、0 Parameter、
/// 1 Texture）・見つかったか（u8）・番号（4 バイト）・記録の位置（u32）・名前の位置（u32）。
/// 名前（parametername）の無い・基の名前が空の要素も行にする（見つからない扱い）。
/// 戻り値：書いた大きさ、-1 引数、-2 扱わない形、-3 out が小さい。
///
/// # Safety
/// shader・xml はそれぞれの長さのバイト列、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_shader_ids(
    shader: *const u8,
    shader_len: usize,
    xml: *const u8,
    xml_len: usize,
    out: *mut u8,
    cap: usize,
    needed: *mut usize,
) -> i64 {
    if shader.is_null() || xml.is_null() {
        return -1;
    }
    let shader = core::slice::from_raw_parts(shader, shader_len);
    let xml = core::slice::from_raw_parts(xml, xml_len);
    let elements = match parse_xml(xml) {
        Some(elements) => elements,
        None => return -2,
    };
    let mut writer = Out::new(out, cap);
    write_elements(&mut writer, &elements);
    let mut rows: Vec<(u32, u8, Option<(usize, [u8; 4], usize)>)> = Vec::new();
    for (index, element) in elements.iter().enumerate() {
        if element.parent < 0 {
            continue; // findall(".//…") は根そのものを含まない
        }
        let tag = &xml[element.tag.0..element.tag.1];
        let kind = if tag == b"Parameter" {
            0u8
        } else if tag == b"Texture" {
            1u8
        } else {
            continue;
        };
        let mut name: &[u8] = b"";
        for &(ns, ne, vs, ve) in element.attrs.iter() {
            if &xml[ns..ne] == b"parametername" {
                name = &xml[vs..ve];
            }
        }
        let base = shader_base_name(name);
        let found = if base.is_empty() { None } else { resolve_id(shader, base) };
        if rows.try_reserve(1).is_err() {
            return -1;
        }
        rows.push((index as u32, kind, found));
    }
    writer.u32(rows.len() as u32);
    for (index, kind, found) in rows.iter() {
        writer.u32(*index);
        writer.u8(*kind);
        match found {
            Some((name_pos, id, record)) => {
                writer.u8(1);
                writer.bytes(id);
                writer.u32(*record as u32);
                writer.u32(*name_pos as u32);
            }
            None => {
                writer.u8(0);
                writer.bytes(&[0, 0, 0, 0]);
                writer.u32(0);
                writer.u32(0);
            }
        }
    }
    writer.finish(needed)
}

// ---- 材質の上書きの記録の位置 ----

/// _read_7bit_uint と同じ（5 バイトまで）。(値, 長さ)。
fn read_7bit(data: &[u8], offset: usize) -> Option<(usize, usize)> {
    let mut value = 0usize;
    let mut shift = 0u32;
    for index in 0..5 {
        let pos = offset + index;
        if pos >= data.len() {
            return None;
        }
        let byte = data[pos];
        value |= ((byte & 0x7F) as usize) << shift;
        if byte & 0x80 == 0 {
            return Some((value, index + 1));
        }
        shift += 7;
    }
    None
}

/// decode_material_texture_override の 1 つ分。見つからなければ 0、見つかれば 1、ASCII でない参照（Python の
/// casefold と UTF-8 の扱いに任せる）は 2。
pub(crate) fn texture_override(data: &[u8], id: &[u8; 4], row: &mut [i64; 7]) -> u8 {
    let n = data.len();
    let mut start = 0usize;
    loop {
        let hash_pos = match find(data, id, start) {
            Some(pos) => pos,
            None => return 0,
        };
        start = hash_pos + 1;
        if hash_pos < 2 || hash_pos + 4 > n {
            continue;
        }
        let record_pos = hash_pos - 2;
        let major = data[record_pos];
        let minor = data[record_pos + 1];
        if !(1..=4).contains(&major) {
            continue;
        }
        let mut cursor = hash_pos + 4;
        if major > 3 || (major == 3 && minor >= 1) {
            if cursor >= n {
                continue;
            }
            let has_unknown = data[cursor] != 0;
            cursor += 1;
            if has_unknown {
                cursor += 4;
            }
        }
        if cursor >= n || data[cursor] != 6 {
            continue;
        }
        cursor += 1;
        if major >= 3 {
            cursor += 16;
        }
        if cursor >= n {
            continue;
        }
        let (count, size) = match read_7bit(data, cursor) {
            Some(value) => value,
            None => continue,
        };
        let path_start = cursor + size;
        let path_end = path_start + count;
        if count == 0 || path_end > n {
            continue;
        }
        let path = &data[path_start..path_end];
        if path.iter().any(|&c| c >= 0x80) {
            return 2;
        }
        // ".swatchbin" が（大文字・小文字を区別せずに）含まれること
        let mut has_suffix = false;
        if path.len() >= 10 {
            for i in 0..=path.len() - 10 {
                if path[i..i + 10].eq_ignore_ascii_case(b".swatchbin") {
                    has_suffix = true;
                    break;
                }
            }
        }
        if !has_suffix {
            continue;
        }
        let hash = if major >= 2 && path_end + 4 <= n { u32_at(data, path_end) as i64 } else { -1 };
        *row = [record_pos as i64, path_start as i64, path_end as i64, major as i64, minor as i64, hash, 0];
        return 1;
    }
}

/// 別名の付いた記録の別名の数の上限と、受け付ける型（material_runtime の _NAMED_OVERRIDE_MAX_ALIASES・
/// _NAMED_OVERRIDE_TYPES と同じ。2026-11-30）。
const NAMED_MAX_ALIASES: usize = 4;

fn named_type(kind: u8) -> bool {
    kind <= 3
}

/// 引数の番号 id の上書きの記録の位置（03 04 の位置。material_runtime.find_material_override_record と同じ規則）。
///
/// 記録の形は 03 04 <番号 4> <別名の数 n> <別名 4×n> <型 1> <16 バイト> <値（value_size バイト）>。
/// (1) 別名の無い記録（03 04 番号 00）の最初の物。値が入りきれば、それを使う。
/// (2) 無ければ、別名の付いた記録（n が 1〜4、型が 0〜3、値が入りきる）の最初の物。
pub(crate) fn override_record(data: &[u8], id: &[u8], value_size: usize) -> Option<usize> {
    let n = data.len();
    let plain = [3u8, 4, id[0], id[1], id[2], id[3], 0];
    if let Some(pos) = find(data, &plain, 0) {
        if pos + 24 + value_size <= n {
            return Some(pos);
        }
    }
    let prefix = [3u8, 4, id[0], id[1], id[2], id[3]];
    let mut start = 0usize;
    loop {
        let pos = find(data, &prefix, start)?;
        if pos + 7 > n {
            return None;
        }
        start = pos + 1;
        let count = data[pos + 6] as usize;
        if !(1..=NAMED_MAX_ALIASES).contains(&count) {
            continue;
        }
        let type_pos = pos + 7 + 4 * count;
        if type_pos >= n || !named_type(data[type_pos]) {
            continue;
        }
        if pos + 24 + 4 * count + value_size <= n {
            return Some(pos);
        }
    }
}

/// override_record の位置からの (型, 生の値, 別名の付いた記録か)。
pub(crate) fn override_at(data: &[u8], pos: usize, value_size: usize) -> (u8, &[u8], bool) {
    let shift = 4 * data[pos + 6] as usize;
    let value_pos = pos + 24 + shift;
    (data[pos + 7 + shift], &data[value_pos..value_pos + value_size], shift != 0)
}

/// 材質の上書きの記録の位置を、番号ごとにまとめて探す。
///
/// ids は 4 バイトの番号を count 個、sizes は番号ごとの引数の大きさ（Parameter の size。テクスチャは無視）。
/// mode 0：数の上書き（decode_material_override：override_record の位置。別名の付いた記録も読む。2026-11-30）。
///   出力は番号ごとに i64 1 つ（位置、無ければ -1）。
/// mode 1：テクスチャの上書き（decode_material_texture_override）。出力は番号ごとに i64 8 つ（状態 0 無し・1 有り・
///   2 Python に任せる、記録の位置、参照の始まり、終わり、版 2 つ、参照の CRC（無ければ -1）、予備）。
/// 戻り値：0 成功、-1 引数。
///
/// # Safety
/// data は len バイト、ids は 4 × count バイト、sizes は i32 の count 個、out は mode に合う大きさの i64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_material_overrides(
    data: *const u8,
    len: usize,
    ids: *const u8,
    sizes: *const i32,
    count: usize,
    mode: u32,
    out: *mut i64,
) -> i64 {
    if data.is_null() || (count > 0 && (ids.is_null() || sizes.is_null() || out.is_null())) {
        return -1;
    }
    let data = core::slice::from_raw_parts(data, len);
    if count == 0 {
        return 0;
    }
    let ids = core::slice::from_raw_parts(ids, count * 4);
    let sizes = core::slice::from_raw_parts(sizes, count);
    match mode {
        0 => {
            let out = core::slice::from_raw_parts_mut(out, count);
            for index in 0..count {
                let id = &ids[index * 4..index * 4 + 4];
                let value_size = if sizes[index] == 4 { 16 } else { 4 };
                out[index] = match override_record(data, id, value_size) {
                    Some(pos) => pos as i64,
                    None => -1,
                };
            }
            0
        }
        1 => {
            let out = core::slice::from_raw_parts_mut(out, count * 8);
            for index in 0..count {
                let id = [ids[index * 4], ids[index * 4 + 1], ids[index * 4 + 2], ids[index * 4 + 3]];
                let mut row = [0i64; 7];
                let status = texture_override(data, &id, &mut row);
                out[index * 8] = status as i64;
                out[index * 8 + 1..index * 8 + 8].copy_from_slice(&row);
            }
            0
        }
        _ => -1,
    }
}

// ---- 材質の中の文字列（ascii_strings の 6 文字以上の印字できる並び） ----

fn ascii_runs(data: &[u8]) -> Vec<(usize, usize)> {
    let mut runs = Vec::new();
    let mut i = 0usize;
    while i < data.len() {
        if (0x20..=0x7E).contains(&data[i]) {
            let start = i;
            while i < data.len() && (0x20..=0x7E).contains(&data[i]) {
                i += 1;
            }
            if i - start >= 6 {
                runs.push((start, i));
            }
        } else {
            i += 1;
        }
    }
    runs
}

fn find_ci(data: &[u8], needle: &[u8], start: usize) -> Option<usize> {
    let n = needle.len();
    if data.len() < n || start > data.len() - n {
        return None;
    }
    (start..=data.len() - n).find(|&i| data[i..i + n].eq_ignore_ascii_case(needle))
}

/// _game_refs_from_material と同じ（(?i)game:\\[^\x00\r\n]*?<拡張子>、小文字で同じものは最初の 1 つ）。
fn game_refs(data: &[u8], runs: &[(usize, usize)], suffix: &[u8], refs: &mut Vec<(usize, usize)>) {
    for &(start, end) in runs.iter() {
        let value = &data[start..end];
        let mut pos = 0usize;
        while let Some(head) = find_ci(value, b"game:\\", pos) {
            let tail = match find_ci(value, suffix, head + 6) {
                Some(tail) => tail,
                None => break,
            };
            let span = (start + head, start + tail + suffix.len());
            let candidate = &data[span.0..span.1];
            if !refs.iter().any(|&(s, e)| data[s..e].eq_ignore_ascii_case(candidate)) {
                refs.push(span);
            }
            pos = tail + suffix.len();
        }
    }
}

/// 材質（MaterialBin・MTPR）の中の文字列から、シェーダーの系統と Game:\ の参照を取り出す。
///
/// 出力：系統（u32 の位置・長さ。無ければ長さ 0）、シェーダーの参照の数（u32）と各位置・長さ、Swatch の参照の数と
/// 各位置・長さ。戻り値：書いた大きさ、-1 引数、-3 out が小さい。
///
/// # Safety
/// data は len バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_material_refs(data: *const u8, len: usize, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    let data = core::slice::from_raw_parts(data, len);
    let runs = ascii_runs(data);
    // shader_family_from_material：".shaderbin" を含む最初の並び（\ を / にして分けた後ろから 2 つ目）
    let mut family = (0usize, 0usize);
    for &(start, end) in runs.iter() {
        let value = &data[start..end];
        if find_ci(value, b".shaderbin", 0).is_none() {
            continue;
        }
        // 区切り（/ と \）の位置
        let mut separators: Vec<usize> = Vec::new();
        for (i, &c) in value.iter().enumerate() {
            if c == b'/' || c == b'\\' {
                separators.push(i);
            }
        }
        if separators.is_empty() {
            continue;
        }
        let last = separators[separators.len() - 1];
        let before = if separators.len() >= 2 { separators[separators.len() - 2] + 1 } else { 0 };
        family = (start + before, start + last);
        break;
    }
    let mut shaders: Vec<(usize, usize)> = Vec::new();
    let mut textures: Vec<(usize, usize)> = Vec::new();
    game_refs(data, &runs, b".shaderbin", &mut shaders);
    game_refs(data, &runs, b".swatchbin", &mut textures);
    let mut writer = Out::new(out, cap);
    writer.u32(family.0 as u32);
    writer.u32((family.1 - family.0) as u32);
    for list in [&shaders, &textures].iter() {
        writer.u32(list.len() as u32);
        for &(s, e) in list.iter() {
            writer.u32(s as u32);
            writer.u32((e - s) as u32);
        }
    }
    writer.finish(needed)
}

// ---- MTPR と DFPR の記録 ----

struct Reader<'a> {
    raw: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, size: usize) -> Option<&'a [u8]> {
        let end = self.pos.checked_add(size)?;
        if end > self.raw.len() {
            return None;
        }
        let slice = &self.raw[self.pos..end];
        self.pos = end;
        Some(slice)
    }

    fn byte(&mut self) -> Option<u8> {
        Some(self.take(1)?[0])
    }

    /// _length7（.NET の 7 ビットずつの長さ。5 バイトまで）。
    fn length7(&mut self) -> Option<usize> {
        let mut value = 0usize;
        for i in 0..5 {
            let byte = self.byte()?;
            value |= ((byte & 0x7F) as usize) << (7 * i);
            if byte & 0x80 == 0 {
                return Some(value);
            }
        }
        None
    }
}

/// 値の種類（Python に返す）：0 無し、1 浮動小数 4 つ、2 浮動小数、3 整数（i32）、4 浮動小数 2 つ、5 整数 2 つ、
/// 6 文字列（位置・長さ）、7 配列の数。
fn write_value(writer: &mut Out, kind: u8, raw: &[u8]) {
    writer.u8(kind);
    let mut value = [0u8; 16];
    value[..raw.len()].copy_from_slice(raw);
    writer.bytes(&value);
}

/// zlib.crc32 と同じ（IEEE、反転あり）。
fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data.iter() {
        crc ^= byte as u32;
        for _ in 0..8 {
            let mask = (!(crc & 1)).wrapping_add(1);
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

/// 試験用：crc32 の値。
///
/// # Safety
/// data は len バイトを指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_crc32(data: *const u8, len: usize) -> u32 {
    if data.is_null() {
        return 0;
    }
    crc32(core::slice::from_raw_parts(data, len))
}

/// MTPR の記録。mode 0：_read_parameters_tolerant（色・数の値だけ。参照は読み飛ばす）、mode 1：
/// source_tire_shader_binding._read_parameters（大きさ・件数・重複・参照の範囲と CRC を確かめる）。
///
/// 出力：行の数（u32）、行ごとに 名前の CRC32（u32）・型（u8）・記録の大きさ（u32）・値の種類（u8）・値（16 バイト）。
/// 値が文字列のときは値の先頭 8 バイトに位置・長さ（u32 ×2）。
/// 戻り値：書いた大きさ、-1 引数、-2 形式（Python が今までのエラーを出す）、-3 out が小さい。
///
/// # Safety
/// raw は len バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_mtpr_records(raw: *const u8, len: usize, mode: u32, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if raw.is_null() || mode > 1 {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    let strict = mode == 1;
    if strict && !(1..=1024 * 1024).contains(&raw.len()) {
        return -2;
    }
    let count = if raw.is_empty() { 0 } else { raw[0] as usize };
    if strict && count > 256 {
        return -2;
    }
    let mut reader = Reader { raw, pos: 1 };
    let mut writer = Out::new(out, cap);
    writer.u32(count as u32);
    let mut seen: Vec<u32> = Vec::new();
    for _ in 0..count {
        let start = reader.pos;
        let header = match reader.take(6) {
            Some(header) => header,
            None => return -2,
        };
        let (major, minor) = (header[0], header[1]);
        let key = u32_at(header, 2);
        if !(1..=4).contains(&major) {
            return -2;
        }
        if strict {
            if seen.contains(&key) {
                return -2;
            }
            if seen.try_reserve(1).is_err() {
                return -1;
            }
            seen.push(key);
        }
        if major > 3 || (major == 3 && minor >= 1) {
            match reader.byte() {
                Some(0) => {}
                Some(_) => {
                    if reader.take(4).is_none() {
                        return -2;
                    }
                }
                None => return -2,
            }
        }
        let typ = match reader.byte() {
            Some(typ) => typ,
            None => return -2,
        };
        if major >= 3 && reader.take(16).is_none() {
            return -2;
        }
        let mut value_kind = 0u8;
        let mut value: [u8; 16] = [0; 16];
        let mut value_len = 0usize;
        match typ {
            0 | 1 | 5 | 9 | 12 if !(strict && typ == 12) => {
                let chunk = match reader.take(16) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                value_kind = 1;
                value.copy_from_slice(chunk);
                value_len = 16;
            }
            2 | 3 | 4 => {
                let chunk = match reader.take(4) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                value_kind = if typ == 2 { 2 } else { 3 };
                value[..4].copy_from_slice(chunk);
                value_len = 4;
            }
            6 => {
                let length = match reader.length7() {
                    Some(length) => length,
                    None => return -2,
                };
                if strict {
                    if !(15..=1024).contains(&length) {
                        return -2;
                    }
                    let begin = reader.pos;
                    let text = match reader.take(length) {
                        Some(text) => text,
                        None => return -2,
                    };
                    // 参照は ASCII だけ扱う（UTF-8 と casefold の細かい扱いは Python に任せる）
                    if text.iter().any(|&c| c >= 0x80) {
                        return -2;
                    }
                    let prefix = b"game:\\media\\cars\\_library\\textures\\";
                    if text.len() < prefix.len() || !text[..prefix.len()].eq_ignore_ascii_case(prefix)
                        || text.len() < 10 || !text[text.len() - 10..].eq_ignore_ascii_case(b".swatchbin")
                    {
                        return -2;
                    }
                    if find(text, b"..", 0).is_some() || text.iter().any(|&c| c == b'/' || c == 0) {
                        return -2;
                    }
                    if major >= 2 {
                        let checksum = match reader.take(4) {
                            Some(checksum) => u32_at(checksum, 0),
                            None => return -2,
                        };
                        let mut lowered: Vec<u8> = Vec::new();
                        if lowered.try_reserve(text.len()).is_err() {
                            return -1;
                        }
                        for &c in text.iter() {
                            lowered.push(c.to_ascii_lowercase());
                        }
                        if checksum != crc32(&lowered) {
                            return -2;
                        }
                    }
                    value_kind = 6;
                    value[..4].copy_from_slice(&(begin as u32).to_le_bytes());
                    value[4..8].copy_from_slice(&(length as u32).to_le_bytes());
                    value_len = 8;
                } else {
                    if reader.take(length).is_none() {
                        return -2;
                    }
                    if major >= 2 && reader.take(4).is_none() {
                        return -2;
                    }
                }
            }
            7 => {
                let chunk = match reader.take(8) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                if strict {
                    value_kind = 5;
                    value[..8].copy_from_slice(chunk);
                    value_len = 8;
                }
                if (major > 1 || (major == 1 && minor >= 1)) && reader.take(4).is_none() {
                    return -2;
                }
            }
            11 => {
                let chunk = match reader.take(8) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                value_kind = 4;
                value[..8].copy_from_slice(chunk);
                value_len = 8;
                if major == 1 && reader.take(8).is_none() {
                    return -2;
                }
            }
            8 => {
                let entries = match reader.take(4) {
                    Some(chunk) => u32_at(chunk, 0) as usize,
                    None => return -2,
                };
                if strict && entries > 256 {
                    return -2;
                }
                if reader.take(16 * entries).is_none() {
                    return -2;
                }
                if strict {
                    value_kind = 7;
                    value[..4].copy_from_slice(&(entries as u32).to_le_bytes());
                    value_len = 4;
                }
            }
            _ => return -2,
        }
        writer.u32(key);
        writer.u8(typ);
        writer.u32((reader.pos - start) as u32);
        write_value(&mut writer, value_kind, &value[..value_len]);
    }
    if strict && raw.len() - reader.pos > 32 {
        return -2;
    }
    writer.finish(needed)
}

/// ShaderBin の DFPR 2.1 の記録（decode_dfpr_records と同じ）。
///
/// 出力：行の数（u32）、行ごとに 名前の CRC32（u32）・型（u8）・値の種類（u8）・値（16 バイト。文字列は位置・長さ）。
/// 戻り値：書いた大きさ、-1 引数、-2 形式（版が 3 でない・未知の型・途中で切れている）、-3 out が小さい。
///
/// # Safety
/// raw は len バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_dfpr_records(raw: *const u8, len: usize, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if raw.is_null() {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    let mut reader = Reader { raw, pos: 0 };
    let count = match reader.take(2) {
        Some(chunk) => u16_at(chunk, 0) as usize,
        None => return -2,
    };
    let mut writer = Out::new(out, cap);
    writer.u32(count as u32);
    for _ in 0..count {
        let version = match reader.take(2) {
            Some(version) => version,
            None => return -2,
        };
        if version[0] != 3 {
            return -2;
        }
        let key = match reader.take(4) {
            Some(chunk) => u32_at(chunk, 0),
            None => return -2,
        };
        match reader.byte() {
            Some(0) => {}
            Some(_) => {
                if reader.take(4).is_none() {
                    return -2;
                }
            }
            None => return -2,
        }
        let kind = match reader.byte() {
            Some(kind) => kind,
            None => return -2,
        };
        if reader.take(16).is_none() {
            return -2;
        }
        writer.u32(key);
        writer.u8(kind);
        match kind {
            0 | 1 | 5 | 7 | 12 => {
                let chunk = match reader.take(16) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                write_value(&mut writer, 1, chunk);
            }
            2 | 3 | 4 => {
                let chunk = match reader.take(4) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                write_value(&mut writer, if kind == 2 { 2 } else { 3 }, chunk);
            }
            11 => {
                let chunk = match reader.take(8) {
                    Some(chunk) => chunk,
                    None => return -2,
                };
                write_value(&mut writer, 4, chunk);
            }
            8 => {
                let entries = match reader.take(4) {
                    Some(chunk) => u32_at(chunk, 0) as usize,
                    None => return -2,
                };
                if reader.take(4 * entries).is_none() {
                    return -2;
                }
                write_value(&mut writer, 0, &[]);
            }
            6 => {
                let length = match reader.length7() {
                    Some(length) => length,
                    None => return -2,
                };
                let begin = reader.pos;
                if reader.take(length).is_none() || reader.take(4).is_none() {
                    return -2;
                }
                let mut span = [0u8; 8];
                span[..4].copy_from_slice(&(begin as u32).to_le_bytes());
                span[4..].copy_from_slice(&(length as u32).to_le_bytes());
                write_value(&mut writer, 6, &span);
            }
            _ => return -2,
        }
    }
    writer.finish(needed)
}
