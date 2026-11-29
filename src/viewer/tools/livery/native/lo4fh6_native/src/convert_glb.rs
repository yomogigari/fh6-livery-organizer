//! 車体の変換の GLB の文書（JSON）の組み立て（2026-11-23）。
//!
//! independent_chassis.source_stock_glb._Writer.pack が json.dumps(doc) で書いていた文書を、数の並びと、Python が
//! 1 回の json.dumps で書いた「行」の JSON から組み立てる。包みは tools/livery/native_convert_glb.py。
//!
//! - bufferView と accessor は、1 つの accessor に 1 つの bufferView（_Writer の作り）の記録から書く。
//!   最小・最大は、整数（Python の int）と小数（Python の float、repr と同じ最短の桁）を区別して書く。
//! - 行の JSON は [型の名前の並び, [[node の名前, mesh の名前, primitives, mesh の extras(, node の extras)], ...]]。
//!   node と mesh が同じ extras の辞書を指すときは、Python は 1 回だけ書く（部品が同じ所を 2 回写す）。
//!   部品は値の切れ目だけを探し（文字列の中は飛ばす）、中身はそのまま写す。
//! - 出来上がりは、json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False) と同じ並び・同じ形。
//!   GLB の入れ物（見出し・チャンク）は Python が BIN の区切りと一緒に 1 回で並べる。
//! - 想定外の入力（数の並びの長さ・行の形が合わない、小数が有限でない、整数が大きすぎる）は null を返し、
//!   呼び出し側は今までの Python の処理で書く。

use alloc::vec::Vec;

use crate::glb;
use crate::json::{write_float, write_int};

/// 入力の形の版（Python の包みと合わせる）。
pub(crate) const LAYOUT: u64 = 2;
/// target が無い bufferView の印。
pub(crate) const NO_TARGET: u64 = u64::MAX;
/// 1 つの accessor の記録の長さ（u64 の数）。
const ACCESSOR_WORDS: usize = 9;

struct Words<'a> {
    data: &'a [u64],
    at: usize,
}

impl<'a> Words<'a> {
    fn next(&mut self) -> Option<u64> {
        let value = *self.data.get(self.at)?;
        self.at += 1;
        Some(value)
    }

    fn take(&mut self, count: usize) -> Option<&'a [u64]> {
        let end = self.at.checked_add(count)?;
        let slice = self.data.get(self.at..end)?;
        self.at = end;
        Some(slice)
    }
}

/// json.dumps（区切りの空白なし）の出力の切れ目を探す読み手。値の中身は確かめない（写すだけ）。
struct Scan<'a> {
    text: &'a [u8],
    at: usize,
}

impl<'a> Scan<'a> {
    fn eat(&mut self, byte: u8) -> Option<()> {
        if *self.text.get(self.at)? != byte {
            return None;
        }
        self.at += 1;
        Some(())
    }

    fn peek(&self) -> Option<u8> {
        self.text.get(self.at).copied()
    }

    /// 文字列の終わり（閉じの " の次）まで進む。self.at は開きの " を指すこと。
    fn skip_string(&mut self) -> Option<()> {
        self.at += 1;
        loop {
            match *self.text.get(self.at)? {
                b'"' => {
                    self.at += 1;
                    return Some(());
                }
                b'\\' => self.at += 2,
                _ => self.at += 1,
            }
        }
    }

    /// 値 1 つを飛ばし、その範囲を返す。
    fn value(&mut self) -> Option<&'a [u8]> {
        let start = self.at;
        match self.peek()? {
            b'"' => self.skip_string()?,
            b'[' | b'{' => {
                let mut depth = 0usize;
                loop {
                    match *self.text.get(self.at)? {
                        b'"' => {
                            self.skip_string()?;
                            continue;
                        }
                        b'[' | b'{' => depth += 1,
                        b']' | b'}' => {
                            depth = depth.checked_sub(1)?;
                            if depth == 0 {
                                self.at += 1;
                                break;
                            }
                        }
                        _ => {}
                    }
                    self.at += 1;
                }
            }
            _ => {
                while !matches!(self.peek()?, b',' | b']' | b'}') {
                    self.at += 1;
                }
            }
        }
        if self.at == start || self.at > self.text.len() {
            return None;
        }
        Some(&self.text[start..self.at])
    }
}

/// 1 つの行（node と mesh の 1 組）の断片。
struct Row<'a> {
    node_name: &'a [u8],
    mesh_name: &'a [u8],
    primitives: &'a [u8],
    mesh_extras: &'a [u8],
    node_extras: &'a [u8],
}

/// 行の JSON を読む：[型の名前の並び, 行の並び]。
fn rows(text: &[u8]) -> Option<(Vec<&[u8]>, Vec<Row<'_>>)> {
    let mut scan = Scan { text, at: 0 };
    scan.eat(b'[')?;
    scan.eat(b'[')?;
    let mut kinds = Vec::new();
    if scan.peek()? != b']' {
        loop {
            if scan.peek()? != b'"' {
                return None;
            }
            kinds.push(scan.value()?);
            if scan.peek()? == b',' {
                scan.at += 1;
            } else {
                break;
            }
        }
    }
    scan.eat(b']')?;
    scan.eat(b',')?;
    scan.eat(b'[')?;
    let mut out = Vec::new();
    if scan.peek()? != b']' {
        loop {
            scan.eat(b'[')?;
            let mut parts: [&[u8]; 5] = [&[]; 5];
            let mut count = 0;
            loop {
                if count == 5 {
                    return None;
                }
                parts[count] = scan.value()?;
                count += 1;
                if scan.peek()? == b',' {
                    scan.at += 1;
                } else {
                    break;
                }
            }
            scan.eat(b']')?;
            if count < 4 {
                return None;
            }
            out.push(Row {
                node_name: parts[0],
                mesh_name: parts[1],
                primitives: parts[2],
                mesh_extras: parts[3],
                node_extras: if count == 5 { parts[4] } else { parts[3] },
            });
            if scan.peek()? == b',' {
                scan.at += 1;
            } else {
                break;
            }
        }
    }
    scan.eat(b']')?;
    scan.eat(b']')?;
    if scan.at != text.len() {
        return None;
    }
    Some((kinds, out))
}

fn int(out: &mut Vec<u8>, value: u64) -> Option<()> {
    let value = i64::try_from(value).ok()?;
    write_int(out, value);
    Some(())
}

/// 最小・最大の 1 つの並び（[a,b,c]）。kind 1 は整数、2 は小数。
fn bounds(out: &mut Vec<u8>, values: &[f64], kind: u64) -> Option<()> {
    out.push(b'[');
    for (index, &value) in values.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        match kind {
            1 => {
                // 2^53 以下の整数だけを受ける（Python の包みが確かめてから入れる）
                if !(value.abs() <= 9_007_199_254_740_992.0) || value != (value as i64) as f64 {
                    return None;
                }
                write_int(out, value as i64);
            }
            2 => {
                if !write_float(out, value, false) {
                    return None;
                }
            }
            _ => return None,
        }
    }
    out.push(b']');
    Some(())
}

/// 文書の JSON を組み立てる（4 バイトの倍数になるよう空白で埋める）。
///
/// 数の並び（words）：
///   [LAYOUT, BIN の長さ, accessor の数, node の数]
///   accessor ごとに 9 個：[byteOffset, byteLength, target（無ければ u64::MAX）, componentType, count,
///                         型の名前の番号, 最小・最大の種類（0 なし・1 整数・2 小数）, 成分の数, floats の開始位置]
///   node ごとに 1 個：[mesh の番号]
/// rows：行の JSON（上の説明）。node の数と行の数は同じ。
/// head：作り手の名前（JSON の文字列）と場面の extras（JSON）を続けた物。generator_len が前半の長さ。
pub(crate) fn document(words: &[u64], floats: &[f64], rows_text: &[u8], head: &[u8], generator_len: usize) -> Option<Vec<u8>> {
    let mut words = Words { data: words, at: 0 };
    if words.next()? != LAYOUT {
        return None;
    }
    let buffer_len = words.next()?;
    let accessor_count = usize::try_from(words.next()?).ok()?;
    let node_count = usize::try_from(words.next()?).ok()?;
    let accessors = words.take(accessor_count.checked_mul(ACCESSOR_WORDS)?)?;
    let node_meshes = words.take(node_count)?;
    if words.at != words.data.len() || generator_len > head.len() {
        return None;
    }
    let (generator, scene_extras) = head.split_at(generator_len);
    if generator.is_empty() || scene_extras.is_empty() {
        return None;
    }
    let (kinds, rows) = rows(rows_text)?;
    if rows.len() != node_count {
        return None;
    }

    let mut out = Vec::with_capacity(rows_text.len() * 2 + accessor_count * 200 + head.len() + 256);
    out.extend_from_slice(b"{\"asset\":{\"version\":\"2.0\",\"generator\":");
    out.extend_from_slice(generator);
    out.extend_from_slice(b"},\"buffers\":[{\"byteLength\":");
    int(&mut out, buffer_len)?;
    out.extend_from_slice(b"}],\"bufferViews\":[");
    for (index, record) in accessors.chunks_exact(ACCESSOR_WORDS).enumerate() {
        if index > 0 {
            out.push(b',');
        }
        out.extend_from_slice(b"{\"buffer\":0,\"byteOffset\":");
        int(&mut out, record[0])?;
        out.extend_from_slice(b",\"byteLength\":");
        int(&mut out, record[1])?;
        if record[2] != NO_TARGET {
            out.extend_from_slice(b",\"target\":");
            int(&mut out, record[2])?;
        }
        out.push(b'}');
    }
    out.extend_from_slice(b"],\"accessors\":[");
    for (index, record) in accessors.chunks_exact(ACCESSOR_WORDS).enumerate() {
        if index > 0 {
            out.push(b',');
        }
        out.extend_from_slice(b"{\"bufferView\":");
        int(&mut out, index as u64)?;
        out.extend_from_slice(b",\"componentType\":");
        int(&mut out, record[3])?;
        out.extend_from_slice(b",\"count\":");
        int(&mut out, record[4])?;
        out.extend_from_slice(b",\"type\":");
        out.extend_from_slice(kinds.get(usize::try_from(record[5]).ok()?)?);
        let kind = record[6];
        if kind != 0 {
            let width = usize::try_from(record[7]).ok()?;
            let start = usize::try_from(record[8]).ok()?;
            let end = start.checked_add(width.checked_mul(2)?)?;
            let values = floats.get(start..end)?;
            out.extend_from_slice(b",\"min\":");
            bounds(&mut out, &values[..width], kind)?;
            out.extend_from_slice(b",\"max\":");
            bounds(&mut out, &values[width..], kind)?;
        }
        out.push(b'}');
    }
    out.extend_from_slice(b"],\"scene\":0,\"scenes\":[{\"nodes\":[");
    for index in 0..node_count {
        if index > 0 {
            out.push(b',');
        }
        int(&mut out, index as u64)?;
    }
    out.extend_from_slice(b"],\"extras\":");
    out.extend_from_slice(scene_extras);
    out.extend_from_slice(b"}],\"nodes\":[");
    for (index, row) in rows.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        out.extend_from_slice(b"{\"mesh\":");
        int(&mut out, node_meshes[index])?;
        out.extend_from_slice(b",\"name\":");
        out.extend_from_slice(row.node_name);
        out.extend_from_slice(b",\"extras\":");
        out.extend_from_slice(row.node_extras);
        out.push(b'}');
    }
    out.extend_from_slice(b"],\"meshes\":[");
    for (index, row) in rows.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        // primitives は空でない並び
        if row.primitives.len() < 3 || row.primitives[0] != b'[' || row.primitives[1] == b']' {
            return None;
        }
        out.extend_from_slice(b"{\"name\":");
        out.extend_from_slice(row.mesh_name);
        out.extend_from_slice(b",\"primitives\":");
        out.extend_from_slice(row.primitives);
        out.extend_from_slice(b",\"extras\":");
        out.extend_from_slice(row.mesh_extras);
        out.push(b'}');
    }
    out.extend_from_slice(b"]}");
    while out.len() % 4 != 0 {
        out.push(b' ');
    }
    Some(out)
}

/// 車体の変換の GLB の文書の JSON を組み立てて入れ物で返す（失敗は null）。
///
/// # Safety
/// それぞれのポインターは、続く長さ（要素の数）の読める領域を指すこと（長さ 0 なら null でもよい）。len は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_convert_glb_document(words: *const u64, words_len: usize, floats: *const f64,
                                                  floats_len: usize, rows: *const u8, rows_len: usize,
                                                  head: *const u8, head_len: usize, generator_len: usize,
                                                  len: *mut usize) -> *mut glb::Buffer {
    unsafe fn slice<'a, T>(data: *const T, count: usize) -> Option<&'a [T]> {
        if count == 0 {
            return Some(&[]);
        }
        if data.is_null() {
            return None;
        }
        Some(core::slice::from_raw_parts(data, count))
    }
    let parts = (slice(words, words_len), slice(floats, floats_len), slice(rows, rows_len), slice(head, head_len));
    let (Some(words), Some(floats), Some(rows), Some(head)) = parts else {
        return core::ptr::null_mut();
    };
    match document(words, floats, rows, head, generator_len) {
        Some(text) => glb::into_buffer(text, len),
        None => core::ptr::null_mut(),
    }
}
