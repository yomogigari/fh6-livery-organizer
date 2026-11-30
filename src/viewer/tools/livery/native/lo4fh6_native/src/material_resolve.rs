//! 材質の解き方（2026-11-23、C1）。
//!
//! 1 つの材質（MatI）の引数の値を、親の材質（MaterialBin）と MatI の中の MTPR から 1 回の呼び出しで決める。
//! material_runtime.inspect_embedded_material_instance_runtime が、引数ごとに 既定値（ShaderBin の記録）・親の上書き・
//! MTPR の上書き（後ろの MTPR が勝つ）を読み、効く値を選び、テクスチャの割当を親→MTPR の順に重ねていたのと同じ判定・
//! 同じ順。値を数にする所（struct の読み取り・round）と辞書を作る所は Python に残す
//! （tools/livery/native_material.py の ShaderPlan.resolve）。
//!
//! - 既定値：decode_shader_default と同じ（記録の位置に 03 04、型は +11、値は +28 から 4 か 16 バイト）。
//! - 上書き：decode_material_override・_override_value_at と同じ（material.rs の override_record の位置。別名の付いた
//!   記録は、別名の数 n の 4n バイトだけ型と値の位置がずれる。2026-11-30）。
//! - テクスチャ：decode_material_texture_override（material.rs の texture_override）と同じ。親、MTPR の順に見て、
//!   後ろにあるものが勝つ（Python の by_name の上書きと同じ）。ASCII でない参照があれば、その材質は Python に任せる。
//!
//! 想定外（引数の null・数の不一致）は -1 を返し、呼び出し側は今までの Python の処理で求める。

use alloc::vec::Vec;

use crate::material::{override_at, override_record, texture_override, Out};

/// 引数の値 1 つ分：型（u8）と生の値（4 か 16 バイト。16 バイトに詰めて返す）。
fn write_slot(writer: &mut Out, found: Option<(u8, &[u8])>) {
    let mut value = [0u8; 16];
    let kind = match found {
        Some((kind, raw)) => {
            value[..raw.len()].copy_from_slice(raw);
            kind
        }
        None => 0,
    };
    writer.u8(kind);
    writer.bytes(&value);
}

/// decode_shader_default の、記録の位置からの型と生の値。無ければ None。
fn shader_default(shader: &[u8], record: usize, value_size: usize) -> Option<(u8, &[u8])> {
    if record + 28 > shader.len() || shader[record] != 3 || shader[record + 1] != 4 {
        return None;
    }
    let value_pos = record + 28;
    if value_pos + value_size > shader.len() {
        return None;
    }
    Some((shader[record + 11], &shader[value_pos..value_pos + value_size]))
}

/// decode_material_override の、材質の中の型と生の値と、別名の付いた記録か。無ければ None。
fn material_override<'a>(data: &'a [u8], id: &[u8], value_size: usize) -> Option<(u8, &'a [u8], bool)> {
    let pos = override_record(data, id, value_size)?;
    Some(override_at(data, pos, value_size))
}

/// 材質 1 つの引数とテクスチャの割当を解く。
///
/// 入力：shader は ShaderBin、base は親の材質、blobs・blob_lens は MTPR の本体（blob_count 個、文書の順）。
/// param_ids は 4 バイトの番号を param_count 個、param_sizes は引数の大きさ（4 なら 16 バイト、ほかは 4 バイト）、
/// param_records は既定値の記録の位置。texture_ids は Texture の番号を texture_count 個。
///
/// 出力：
/// - 引数ごと（param_count 行、52 バイト）：旗（u8。bit0 既定値あり、bit1 親の上書きあり、bit2 MTPR の上書きあり、
///   bit3 親の上書きは別名の付いた記録、bit4 MTPR の上書きは別名の付いた記録）、
///   既定値の型（u8）と値（16 バイト）、親の上書きの型と値、MTPR の上書きの型と値（後ろの MTPR が勝つ）。
/// - テクスチャごと（texture_count 行、24 バイト）：状態（u8。0 無し、1 あり、2 Python に任せる）、出どころ（u8。
///   0 親、1 + k は k 番目の MTPR）、記録の位置（u32）、参照の始まり（u32）と終わり（u32。出どころのバイト列の中）、
///   版 2 つ（u8）、参照の CRC（i64。無ければ -1）。
/// 戻り値：書いた大きさ、-1 引数、-3 out が小さい（needed に必要な大きさ）。
///
/// # Safety
/// shader・base はそれぞれの長さのバイト列、blobs は blob_count 個の指す先（それぞれ blob_lens の長さ）、param_ids は
/// 4 × param_count バイト、param_sizes は i32、param_records は u32 の param_count 個、texture_ids は 4 × texture_count
/// バイト、out は cap バイト（null も可）、needed は usize 1 つ分を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_material_resolve(
    shader: *const u8,
    shader_len: usize,
    base: *const u8,
    base_len: usize,
    blobs: *const *const u8,
    blob_lens: *const usize,
    blob_count: usize,
    param_ids: *const u8,
    param_sizes: *const i32,
    param_records: *const u32,
    param_count: usize,
    texture_ids: *const u8,
    texture_count: usize,
    out: *mut u8,
    cap: usize,
    needed: *mut usize,
) -> i64 {
    if shader.is_null() || base.is_null() {
        return -1;
    }
    if blob_count > 0 && (blobs.is_null() || blob_lens.is_null()) {
        return -1;
    }
    if param_count > 0 && (param_ids.is_null() || param_sizes.is_null() || param_records.is_null()) {
        return -1;
    }
    if texture_count > 0 && texture_ids.is_null() {
        return -1;
    }
    let shader = core::slice::from_raw_parts(shader, shader_len);
    let base = core::slice::from_raw_parts(base, base_len);
    let mut sources: Vec<&[u8]> = Vec::new();
    if sources.try_reserve(blob_count + 1).is_err() {
        return -1;
    }
    sources.push(base);
    for index in 0..blob_count {
        let pointer = *blobs.add(index);
        let length = *blob_lens.add(index);
        if pointer.is_null() && length > 0 {
            return -1;
        }
        sources.push(if length == 0 { &[] } else { core::slice::from_raw_parts(pointer, length) });
    }
    let param_ids = if param_count == 0 { &[][..] } else { core::slice::from_raw_parts(param_ids, param_count * 4) };
    let param_sizes = if param_count == 0 { &[][..] } else { core::slice::from_raw_parts(param_sizes, param_count) };
    let param_records = if param_count == 0 { &[][..] } else { core::slice::from_raw_parts(param_records, param_count) };
    let texture_ids = if texture_count == 0 { &[][..] } else { core::slice::from_raw_parts(texture_ids, texture_count * 4) };

    let mut writer = Out::new(out, cap);

    // ---- 引数：既定値・親の上書き・MTPR の上書き ----
    for index in 0..param_count {
        let id = &param_ids[index * 4..index * 4 + 4];
        let value_size = if param_sizes[index] == 4 { 16 } else { 4 };
        let default = shader_default(shader, param_records[index] as usize, value_size);
        let base_found = material_override(base, id, value_size);
        // MTPR は文書の順に見て、値のある最後のものが勝つ（Python の for found in inline_records と同じ）
        let mut inline_found: Option<(u8, &[u8], bool)> = None;
        for blob in sources[1..].iter() {
            if let Some(found) = material_override(blob, id, value_size) {
                inline_found = Some(found);
            }
        }
        let base_named = matches!(base_found, Some((_, _, true)));
        let inline_named = matches!(inline_found, Some((_, _, true)));
        let base_value = base_found.map(|(kind, raw, _)| (kind, raw));
        let inline_value = inline_found.map(|(kind, raw, _)| (kind, raw));
        let flags = (default.is_some() as u8)
            | ((base_value.is_some() as u8) << 1)
            | ((inline_value.is_some() as u8) << 2)
            | ((base_named as u8) << 3)
            | ((inline_named as u8) << 4);
        writer.u8(flags);
        write_slot(&mut writer, default);
        write_slot(&mut writer, base_value);
        write_slot(&mut writer, inline_value);
    }

    // ---- テクスチャの割当：親、MTPR の順に重ねる（後ろが勝つ） ----
    for index in 0..texture_count {
        let id = [texture_ids[index * 4], texture_ids[index * 4 + 1], texture_ids[index * 4 + 2], texture_ids[index * 4 + 3]];
        let mut status = 0u8;
        let mut source = 0u8;
        let mut row = [0i64; 7];
        for (position, data) in sources.iter().enumerate() {
            let mut candidate = [0i64; 7];
            match texture_override(data, &id, &mut candidate) {
                0 => {}
                1 => {
                    status = 1;
                    source = position as u8;
                    row = candidate;
                }
                _ => {
                    status = 2;
                    break;
                }
            }
        }
        writer.u8(status);
        writer.u8(source);
        if status == 1 {
            writer.u32(row[0] as u32);
            writer.u32(row[1] as u32);
            writer.u32(row[2] as u32);
            writer.u8(row[3] as u8);
            writer.u8(row[4] as u8);
            writer.bytes(&row[5].to_le_bytes());
        } else {
            writer.bytes(&[0u8; 14]);
            writer.bytes(&(-1i64).to_le_bytes());
        }
    }

    writer.finish(needed)
}
