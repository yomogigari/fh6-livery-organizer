//! GLB（glTF 2.0 のバイナリ）の入れ物の読み書きと、受け渡しの補助（部品の版 6、2026-11-22）。

use alloc::vec::Vec;

use crate::json::{self, Value};

/// 出力の写し。cap が足りれば写して長さを返し、足りなければ needed に要る大きさを書いて -3 を返す。
///
/// # Safety
/// out は cap バイトの書ける領域を指すこと（cap が 0 なら null でもよい）。needed は null でもよい。
pub unsafe fn copy_out(data: &[u8], out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if !needed.is_null() {
        *needed = data.len();
    }
    if data.len() > cap || (out.is_null() && !data.is_empty()) {
        return -3;
    }
    if !data.is_empty() {
        core::ptr::copy_nonoverlapping(data.as_ptr(), out, data.len());
    }
    data.len() as i64
}

/// 部品が作ったバイト列を、Python が受け取るまで持つ入れ物（lo4_buffer_take で写し、lo4_buffer_free で捨てる）。
pub struct Buffer {
    pub data: Vec<u8>,
}

/// 作ったバイト列を入れ物にして渡す（len に長さを書く）。
///
/// # Safety
/// len は null でもよい。
pub unsafe fn into_buffer(data: Vec<u8>, len: *mut usize) -> *mut Buffer {
    if !len.is_null() {
        *len = data.len();
    }
    alloc::boxed::Box::into_raw(alloc::boxed::Box::new(Buffer { data }))
}

/// 入れ物のバイト列を写す（copy_out と同じ戻り値）。
///
/// # Safety
/// buffer は部品が返した入れ物、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_buffer_take(buffer: *const Buffer, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if buffer.is_null() {
        return -1;
    }
    copy_out(&(*buffer).data, out, cap, needed)
}

/// 入れ物を捨てる。
///
/// # Safety
/// buffer は部品が返した入れ物で、まだ捨てていないこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_buffer_free(buffer: *mut Buffer) {
    if !buffer.is_null() {
        drop(alloc::boxed::Box::from_raw(buffer));
    }
}

/// GLB のチャンク（種類・データの開始位置・長さ）。
#[derive(Clone, Copy)]
pub struct Chunk {
    pub kind: u32,
    pub start: usize,
    pub length: usize,
}

pub const JSON_CHUNK: u32 = 0x4E4F_534A;
pub const BIN_CHUNK: u32 = 0x004E_4942;

#[inline]
pub fn u32_at(data: &[u8], at: usize) -> Option<u32> {
    let bytes = data.get(at..at + 4)?;
    Some(u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]))
}

/// 見出し（glTF・版 2・長さ）を確かめてチャンクを並べる（glb_delta._chunks と同じ判定）。
pub fn chunks(data: &[u8]) -> Option<Vec<Chunk>> {
    if data.len() < 12 || &data[..4] != b"glTF" || u32_at(data, 4)? != 2 || u32_at(data, 8)? as usize != data.len() {
        return None;
    }
    let mut out = Vec::new();
    let mut offset = 12usize;
    while offset < data.len() {
        if offset + 8 > data.len() {
            return None;
        }
        let length = u32_at(data, offset)? as usize;
        let kind = u32_at(data, offset + 4)?;
        let start = offset + 8;
        if start.checked_add(length)? > data.len() {
            return None;
        }
        out.push(Chunk { kind, start, length });
        offset = start + length;
    }
    Some(out)
}

/// GLB を組み立てる（JSON の本文は 4 バイトの境目まで空白で、BIN は 0 で詰める。BIN が None なら JSON だけ）。
pub fn assemble(json_text: &[u8], binary: Option<&[u8]>) -> Vec<u8> {
    let json_pad = (4 - json_text.len() % 4) % 4;
    let json_len = json_text.len() + json_pad;
    let (bin_len, bin_pad) = match binary {
        Some(bin) => {
            let pad = (4 - bin.len() % 4) % 4;
            (bin.len() + pad, pad)
        }
        None => (0, 0),
    };
    let total = 12 + 8 + json_len + if binary.is_some() { 8 + bin_len } else { 0 };
    let mut out = Vec::with_capacity(total);
    out.extend_from_slice(b"glTF");
    out.extend_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(total as u32).to_le_bytes());
    out.extend_from_slice(&(json_len as u32).to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(json_text);
    for _ in 0..json_pad {
        out.push(b' ');
    }
    if let Some(bin) = binary {
        out.extend_from_slice(&(bin_len as u32).to_le_bytes());
        out.extend_from_slice(b"BIN\0");
        out.extend_from_slice(bin);
        for _ in 0..bin_pad {
            out.push(0);
        }
    }
    out
}

/// JSON の本文を書き出す（compact、ensure_ascii=False）。
pub fn dump(value: &Value<'_>, allow_nan: bool) -> Option<Vec<u8>> {
    let mut text = Vec::with_capacity(1 << 20);
    if json::write_compact(&mut text, value, allow_nan) {
        Some(text)
    } else {
        None
    }
}
