//! ホイールの位置合わせの数の処理（2026-11-23）。
//!
//! tools/livery/wheel_morph_internal.py の次の処理と同じ判定・同じ計算の順で求める。
//! - lo4_wheel_morph_geometries：_extract_morph_geometries（ModelBin の束・バッファー・頂点の並び・メッシュの見出しの
//!   読み取り、三角形の番号、頂点の位置・法線の解読、変形の差分の記録の足し込み）と、三角形の整理
//!   （independent_chassis.source_static_preview_selection.clean_original_static_triangle_indices）。
//! - lo4_wheel_affine_fit・lo4_wheel_affine_errors・lo4_wheel_source_degenerate：_affine_fit・_affine_errors・
//!   _affine_source_degenerate。最小二乗は片側ヤコビ法の特異値分解で解き、numpy の lstsq（rcond=None）と同じ
//!   最小ノルムの解・同じ切り捨ての規則にする（足す順の違いで最後の桁は違ってよい）。
//! - lo4_wheel_morph_positions・lo4_wheel_morph_normals：_apply_wheelstyle_morph_to_glb の POSITION・NORMAL の計算。
//! - lo4_wheel_identity_matrices：_parse_carbin_instance_identity の行列（16 個の 16 進の float32）の読み取り。
//!
//! 少しでも想定外の形なら 0 以外（または null）を返し、呼び出し側は今までの Python の処理を使う
//! （例外とその文言は Python の処理が出す）。

use std::collections::HashMap;
use std::collections::HashSet;
use std::vec::Vec;

use crate::glb::{into_buffer, Buffer};

const TAG_GRUB: u32 = 0x4772_7562;
const TAG_MESH: u32 = 0x4D65_7368;
const TAG_INDB: u32 = 0x496E_6442;
const TAG_VLAY: u32 = 0x564C_6179;
const TAG_ILAY: u32 = 0x494C_6179;
const TAG_VERB: u32 = 0x5665_7242;
const TAG_MBUF: u32 = 0x4D42_7566;
const META_NAME: u32 = 0x4E61_6D65;
const META_ID: u32 = 0x4964_2020;

/// 扱わない（Python の処理に任せる）。
#[derive(Debug)]
struct Skip;

type R<T> = Result<T, Skip>;

fn slice(data: &[u8], at: i64, length: i64) -> R<&[u8]> {
    if at < 0 || length < 0 {
        return Err(Skip);
    }
    let end = at.checked_add(length).ok_or(Skip)?;
    if end as u64 > data.len() as u64 {
        return Err(Skip);
    }
    Ok(&data[at as usize..end as usize])
}

fn u8_at(data: &[u8], at: i64) -> R<u8> {
    Ok(slice(data, at, 1)?[0])
}

fn u16_at(data: &[u8], at: i64) -> R<u16> {
    let b = slice(data, at, 2)?;
    Ok(u16::from_le_bytes([b[0], b[1]]))
}

fn i16_at(data: &[u8], at: i64) -> R<i16> {
    Ok(u16_at(data, at)? as i16)
}

fn u32_at(data: &[u8], at: i64) -> R<u32> {
    let b = slice(data, at, 4)?;
    Ok(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
}

fn i32_at(data: &[u8], at: i64) -> R<i32> {
    Ok(u32_at(data, at)? as i32)
}

fn f32_at(data: &[u8], at: i64) -> R<f32> {
    Ok(f32::from_bits(u32_at(data, at)?))
}

fn version_at_least(major: u8, minor: u8, wanted_major: u8, wanted_minor: u8) -> bool {
    major > wanted_major || (major == wanted_major && minor >= wanted_minor)
}

/// 半精度の浮動小数（IEEE 754 binary16）を f64 に戻す（struct の "<e" と同じ値）。
fn half(bits: u16) -> f64 {
    let negative = bits & 0x8000 != 0;
    let exponent = ((bits >> 10) & 0x1f) as i32;
    let mantissa = (bits & 0x3ff) as f64;
    let magnitude = if exponent == 0 {
        mantissa * (1.0 / 16_777_216.0)
    } else if exponent == 31 {
        if mantissa == 0.0 {
            f64::INFINITY
        } else {
            f64::NAN
        }
    } else {
        let mut scale = 1.0f64;
        if exponent >= 15 {
            for _ in 0..(exponent - 15) {
                scale *= 2.0;
            }
        } else {
            for _ in 0..(15 - exponent) {
                scale *= 0.5;
            }
        }
        (1.0 + mantissa / 1024.0) * scale
    };
    if negative {
        -magnitude
    } else {
        magnitude
    }
}

/// _snorm16：-1〜1 に切り詰めた value / 32767。
fn snorm16(value: i16) -> f64 {
    let v = value as f64 / 32767.0;
    if v > 1.0 {
        1.0
    } else if v < -1.0 {
        -1.0
    } else {
        v
    }
}

fn format_size(fmt: i32) -> i64 {
    match fmt {
        6 => 12,
        10 | 13 | 16 => 8,
        24 | 28 | 35 | 37 => 4,
        _ => 4,
    }
}

// ---- ModelBin の束（_parse_blobs と同じ検査） ----

struct Blob {
    tag: u32,
    major: u8,
    minor: u8,
    /// 付属情報の名前（末尾の 0 を除いた生のバイト列）。無ければ空。
    name: Vec<u8>,
    identifier: Option<u32>,
    start: usize,
    size: usize,
}

fn parse_blobs(data: &[u8]) -> R<Vec<Blob>> {
    if data.len() < 16 || u32_at(data, 0)? != TAG_GRUB {
        return Err(Skip);
    }
    let (major, minor) = (data[4], data[5]);
    let (count, headers_start) = if version_at_least(major, minor, 1, 1) {
        if data.len() < 20 {
            return Err(Skip);
        }
        (u32_at(data, 16)? as i64, 20i64)
    } else {
        (u16_at(data, 6)? as i64, 16i64)
    };
    if count > 20000 || headers_start + count * 24 > data.len() as i64 {
        return Err(Skip);
    }
    let mut blobs = Vec::with_capacity(count as usize);
    for index in 0..count {
        let base = headers_start + index * 24;
        let tag = u32_at(data, base)?;
        let blob_major = u8_at(data, base + 4)?;
        let blob_minor = u8_at(data, base + 5)?;
        let meta_count = u16_at(data, base + 6)? as i64;
        let meta_offset = u32_at(data, base + 8)? as i64;
        let data_offset = u32_at(data, base + 12)? as i64;
        let compressed = u32_at(data, base + 16)?;
        let uncompressed = u32_at(data, base + 20)?;
        let size = if uncompressed != 0 { uncompressed } else { compressed } as i64;
        if compressed != uncompressed && uncompressed != 0 {
            return Err(Skip);
        }
        if data_offset + size > data.len() as i64 {
            return Err(Skip);
        }
        let mut name: Option<&[u8]> = None;
        let mut identifier_raw: Option<&[u8]> = None;
        for item in 0..meta_count {
            let meta_base = meta_offset + item * 8;
            if meta_base + 8 > data.len() as i64 {
                return Err(Skip);
            }
            let meta_tag = u32_at(data, meta_base)?;
            let flags = u16_at(data, meta_base + 4)? as i64;
            let relative = u16_at(data, meta_base + 6)? as i64;
            let meta_size = flags >> 4;
            let start = meta_base + relative;
            if start + meta_size > data.len() as i64 {
                return Err(Skip);
            }
            let raw = &data[start as usize..(start + meta_size) as usize];
            // 辞書と同じく、同じ種類は後の物が残る。
            if meta_tag == META_NAME {
                name = Some(raw);
            } else if meta_tag == META_ID {
                identifier_raw = Some(raw);
            }
        }
        let mut name_bytes: Vec<u8> = name.map(|raw| raw.to_vec()).unwrap_or_default();
        while name_bytes.last() == Some(&0) {
            name_bytes.pop();
        }
        let identifier = match identifier_raw {
            Some(raw) if raw.len() >= 4 => Some(u32::from_le_bytes([raw[0], raw[1], raw[2], raw[3]])),
            _ => None,
        };
        blobs.push(Blob {
            tag,
            major: blob_major,
            minor: blob_minor,
            name: name_bytes,
            identifier,
            start: data_offset as usize,
            size: size as usize,
        });
    }
    Ok(blobs)
}

// ---- バッファー（_parse_buffer） ----

#[derive(Clone, Copy)]
struct Buf {
    stride: i64,
    fmt: i32,
    raw_start: usize,
    raw_len: i64,
}

fn parse_buffer(data: &[u8], blob: &Blob) -> R<Buf> {
    let body = &data[blob.start..blob.start + blob.size];
    if body.len() < 12 {
        return Err(Skip);
    }
    let length = i32_at(body, 0)? as i64;
    let size = i32_at(body, 4)? as i64;
    let stride = u16_at(body, 8)? as i64;
    let header_size: i64 = if blob.major >= 1 { 16 } else { 12 };
    let fmt = if blob.major >= 1 { i32_at(body, 12)? } else { 0 };
    if length < 0 || size < 0 || header_size + size > body.len() as i64 {
        return Err(Skip);
    }
    let raw_size = if size != 0 { size } else { length * stride };
    if header_size + raw_size > body.len() as i64 {
        return Err(Skip);
    }
    Ok(Buf { stride, fmt, raw_start: blob.start + header_size as usize, raw_len: raw_size })
}

// ---- 頂点の並び（_parse_layout） ----

#[derive(Clone, Copy, PartialEq)]
enum Semantic {
    Position,
    Normal,
    Other,
}

#[derive(Clone, Copy)]
struct Element {
    semantic: Semantic,
    input_slot: i64,
    fmt: i32,
    offset: i64,
}

fn parse_layout(data: &[u8], blob: &Blob) -> R<Vec<Element>> {
    let body = &data[blob.start..blob.start + blob.size];
    if body.len() < 2 {
        return Err(Skip);
    }
    let mut offset: i64 = 0;
    let semantic_count = u16_at(body, offset)?;
    offset += 2;
    let mut semantics: Vec<Semantic> = Vec::with_capacity(semantic_count as usize);
    for _ in 0..semantic_count {
        if offset + 4 > body.len() as i64 {
            return Err(Skip);
        }
        let count = i32_at(body, offset)? as i64;
        offset += 4;
        if count < 0 || offset + count > body.len() as i64 {
            return Err(Skip);
        }
        let text = &body[offset as usize..(offset + count) as usize];
        offset += count;
        semantics.push(if text == b"POSITION" {
            Semantic::Position
        } else if text == b"NORMAL" {
            Semantic::Normal
        } else {
            Semantic::Other
        });
    }
    if offset + 2 > body.len() as i64 {
        return Err(Skip);
    }
    let element_count = u16_at(body, offset)?;
    offset += 2;
    let mut raw: Vec<(i16, i16, i32)> = Vec::with_capacity(element_count as usize);
    for _ in 0..element_count {
        if offset + 20 > body.len() as i64 {
            return Err(Skip);
        }
        let semantic_name = i16_at(body, offset)?;
        let input_slot = i16_at(body, offset + 4)?;
        let fmt = i32_at(body, offset + 8)?;
        offset += 20;
        raw.push((semantic_name, input_slot, fmt));
    }
    let mut slot_offsets: HashMap<i16, i64> = HashMap::new();
    let mut elements = Vec::with_capacity(raw.len());
    for (semantic_name, input_slot, fmt) in raw {
        let size = format_size(fmt);
        let item_offset = *slot_offsets.get(&input_slot).unwrap_or(&0);
        slot_offsets.insert(input_slot, item_offset + size);
        let semantic = if semantic_name >= 0 && (semantic_name as usize) < semantics.len() {
            semantics[semantic_name as usize]
        } else {
            Semantic::Other
        };
        elements.push(Element { semantic, input_slot: input_slot as i64, fmt, offset: item_offset });
    }
    Ok(elements)
}

// ---- メッシュの見出し（_parse_mesh） ----

#[derive(Clone, Copy)]
struct Usage {
    index: i64,
    input_slot: i64,
    stride: i64,
    offset: i64,
}

struct Mesh {
    material_id: i64,
    bucket_flags: u16,
    is_morph_damage: bool,
    morph_count: i64,
    index_buffer_offset: i64,
    index_draw_offset: i64,
    indexed_vertex_offset: i64,
    index_count: i64,
    is_32bit_indices: bool,
    vertex_layout_index: i64,
    usages: Vec<Usage>,
    morph_buffer_index: i64,
    scale: [f64; 3],
    translate: [f64; 3],
}

fn parse_mesh(data: &[u8], blob: &Blob) -> R<Mesh> {
    let body = &data[blob.start..blob.start + blob.size];
    let (major, minor) = (blob.major, blob.minor);
    let length = body.len() as i64;
    let mut off: i64 = 0;
    let groups = if version_at_least(major, minor, 1, 13) { i32_at(body, off)? as i64 } else { 1 };
    if version_at_least(major, minor, 1, 13) {
        off += 4;
    }
    if groups <= 0 || groups > 1000 {
        return Err(Skip);
    }
    let mut primary: Option<(i64, Option<i64>)> = None;
    for _ in 0..groups {
        if version_at_least(major, minor, 1, 9) {
            if off + 8 > length {
                return Err(Skip);
            }
            let first = i16_at(body, off)? as i64;
            let second = i16_at(body, off + 2)? as i64;
            if primary.is_none() {
                primary = Some((first, Some(second)));
            }
            off += 8;
        } else {
            if off + 2 > length {
                return Err(Skip);
            }
            let first = i16_at(body, off)? as i64;
            if primary.is_none() {
                primary = Some((first, None));
            }
            off += 2;
        }
    }
    let material_id = match primary {
        Some((_, Some(second))) => second,
        Some((first, None)) => first,
        None => -1,
    };
    if off + 9 > length {
        return Err(Skip);
    }
    off += 2; // 固定の骨
    off += 2; // LOD の印
    off += 2; // LOD の範囲
    let bucket_flags = u16_at(body, off)?;
    off += 2;
    off += 1; // 描く順
    let mut morph_count: i64 = 0;
    if version_at_least(major, minor, 1, 2) {
        off += 1; // スキンの要素の数
        if version_at_least(major, minor, 1, 10) {
            morph_count = u32_at(body, off)? as i64;
            off += 4;
        } else {
            morph_count = u8_at(body, off)? as i64;
            off += 1;
        }
    }
    let mut is_morph_damage = true;
    if version_at_least(major, minor, 1, 3) {
        is_morph_damage = u8_at(body, off)? != 0;
        off += 1;
    }
    let is_32 = u8_at(body, off)? != 0;
    off += 1;
    off += 2; // 形の種類
    if off + 24 > length {
        return Err(Skip);
    }
    let index_buffer_offset = i32_at(body, off + 4)? as i64;
    let index_draw_offset = i32_at(body, off + 8)? as i64;
    let indexed_vertex_offset = i32_at(body, off + 12)? as i64;
    let index_count = i32_at(body, off + 16)? as i64;
    off += 24;
    if version_at_least(major, minor, 1, 6) {
        off += 8;
    }
    if version_at_least(major, minor, 1, 11) {
        if off + 4 > length {
            return Err(Skip);
        }
        let referenced = u32_at(body, off)? as i64;
        off += 4 + referenced * 4;
    }
    if off + 8 > length {
        return Err(Skip);
    }
    let vertex_layout_index = i32_at(body, off)? as i64;
    let usage_count = i32_at(body, off + 4)? as i64;
    off += 8;
    let record_size: i64 = if version_at_least(major, minor, 1, 12) { 20 } else { 16 };
    let mut usages = Vec::new();
    for _ in 0..usage_count.max(0) {
        if off + record_size > length {
            return Err(Skip);
        }
        usages.push(Usage {
            index: i32_at(body, off)? as i64,
            input_slot: u32_at(body, off + 4)? as i64,
            stride: u32_at(body, off + 8)? as i64,
            offset: u32_at(body, off + 12)? as i64,
        });
        off += record_size;
    }
    let mut morph_buffer_index: i64 = -1;
    if version_at_least(major, minor, 1, 4) {
        if off + 8 > length {
            return Err(Skip);
        }
        morph_buffer_index = i32_at(body, off)? as i64;
        off += 8;
    }
    if off + 4 > length {
        return Err(Skip);
    }
    let constant_buffers = i32_at(body, off)? as i64;
    off += 4 + constant_buffers.max(0) * 4;
    if version_at_least(major, minor, 1, 1) {
        off += 4;
    }
    if version_at_least(major, minor, 1, 5) {
        off += 80;
    }
    let mut scale = [1.0f64; 3];
    let mut translate = [0.0f64; 3];
    if version_at_least(major, minor, 1, 8) {
        if off + 32 > length {
            return Err(Skip);
        }
        for axis in 0..3 {
            scale[axis] = f32_at(body, off + 4 * axis as i64)? as f64;
            translate[axis] = f32_at(body, off + 16 + 4 * axis as i64)? as f64;
        }
    }
    Ok(Mesh {
        material_id,
        bucket_flags,
        is_morph_damage,
        morph_count,
        index_buffer_offset,
        index_draw_offset,
        indexed_vertex_offset,
        index_count,
        is_32bit_indices: is_32,
        vertex_layout_index,
        usages,
        morph_buffer_index,
        scale,
        translate,
    })
}

// ---- 三角形の整理（clean_original_static_triangle_indices） ----

/// 3 つの番号が違う三角形のうち、並べた 3 つの番号の組が最初に現れた物を元の順で残し、向きを (A, C, B) にする。
fn clean_triangles(local: &[i64]) -> Vec<i64> {
    let mut seen: HashSet<(i64, i64, i64)> = HashSet::with_capacity(local.len() / 3);
    let mut out = Vec::with_capacity(local.len());
    for tri in local.chunks_exact(3) {
        let (a, b, c) = (tri[0], tri[1], tri[2]);
        if a == b || a == c || b == c {
            continue;
        }
        let mut key = [a, b, c];
        key.sort_unstable();
        if seen.insert((key[0], key[1], key[2])) {
            out.push(a);
            out.push(c);
            out.push(b);
        }
    }
    out
}

// ---- 変形の形（_extract_morph_geometries） ----

struct Geometry {
    name: Vec<u8>,
    material_name: Vec<u8>,
    vertex_count: usize,
    triangle_count: i64,
    source_mesh_offset: u64,
    bucket_flags: u16,
    material_id: i64,
    clean: Vec<i64>,
    base_positions: Vec<f64>,
    diameter_position: Vec<f64>,
    width_position: Vec<f64>,
    normals: Option<(Vec<f64>, Vec<f64>, Vec<f64>)>,
}

/// 頂点の要素の最初の場所（バッファーの中）と間隔（_vertex_array と同じ解決・同じ範囲の確かめ）。
fn vertex_place(
    data: &[u8],
    blobs: &[Blob],
    vb_by_id: &HashMap<i64, Buf>,
    mesh: &Mesh,
    element: &Element,
    minimum: i64,
    count: i64,
) -> R<(usize, i64)> {
    let usage = mesh.usages.iter().find(|u| u.input_slot == element.input_slot).ok_or(Skip)?;
    let buffer = match vb_by_id.get(&usage.index) {
        Some(found) => *found,
        None => {
            if usage.index >= 0 && (usage.index as usize) < blobs.len() && blobs[usage.index as usize].tag == TAG_VERB {
                parse_buffer(data, &blobs[usage.index as usize])?
            } else {
                return Err(Skip);
            }
        }
    };
    let stride = if buffer.stride != 0 { buffer.stride } else { usage.stride };
    if stride < 0 || count <= 0 {
        return Err(Skip);
    }
    let first = usage.offset + (minimum + mesh.indexed_vertex_offset) * stride + element.offset;
    let last = first + (count - 1) * stride;
    if first < 0 || last + format_size(element.fmt) > buffer.raw_len {
        return Err(Skip);
    }
    Ok((buffer.raw_start + first as usize, stride))
}

fn extract(data: &[u8]) -> R<Vec<Geometry>> {
    let blobs = parse_blobs(data)?;
    let index_blob = match blobs.iter().find(|b| b.tag == TAG_INDB) {
        Some(found) => found,
        None => return Ok(Vec::new()),
    };
    let index_buffer = parse_buffer(data, index_blob)?;
    let mut layouts: Vec<Vec<Element>> = Vec::new();
    let mut layout_by_id: HashMap<i64, usize> = HashMap::new();
    let mut vb_by_id: HashMap<i64, Buf> = HashMap::new();
    let mut morph_by_id: HashMap<i64, Buf> = HashMap::new();
    let mut parsed_morphs: Vec<Buf> = Vec::new();
    let mut material_name_by_id: HashMap<i64, &[u8]> = HashMap::new();
    for blob in &blobs {
        if blob.tag == TAG_VLAY || blob.tag == TAG_ILAY {
            let layout = parse_layout(data, blob)?;
            if let Some(identifier) = blob.identifier {
                layout_by_id.insert(identifier as i64, layouts.len());
            }
            layouts.push(layout);
        } else if blob.tag == TAG_VERB {
            if let Some(identifier) = blob.identifier {
                vb_by_id.insert(identifier as i64, parse_buffer(data, blob)?);
            }
        } else if blob.tag == TAG_MBUF {
            let parsed = parse_buffer(data, blob)?;
            if let Some(identifier) = blob.identifier {
                morph_by_id.insert(identifier as i64, parsed);
            }
            parsed_morphs.push(parsed);
        }
        if let Some(identifier) = blob.identifier {
            if !blob.name.is_empty() {
                material_name_by_id.insert(identifier as i64, &blob.name);
            }
        }
    }
    let mut output = Vec::new();
    for mesh_blob in blobs.iter().filter(|b| b.tag == TAG_MESH) {
        let mesh = parse_mesh(data, mesh_blob)?;
        if mesh.morph_count <= 0 || mesh.is_morph_damage || mesh.morph_buffer_index < 0 {
            continue;
        }
        let layout = match layout_by_id.get(&mesh.vertex_layout_index) {
            Some(&at) => Some(&layouts[at]),
            None => {
                if mesh.vertex_layout_index >= 0 && (mesh.vertex_layout_index as usize) < layouts.len() {
                    Some(&layouts[mesh.vertex_layout_index as usize])
                } else {
                    None
                }
            }
        };
        let layout = match layout {
            Some(found) if !found.is_empty() => found,
            _ => continue,
        };
        let position = layout.iter().find(|e| e.semantic == Semantic::Position).copied();
        let normal = layout.iter().find(|e| e.semantic == Semantic::Normal).copied();
        let position = match position {
            Some(found) if found.fmt == 6 || found.fmt == 13 => found,
            _ => continue,
        };
        // 三角形の番号（_read_indices）
        let index_stride: i64 = if mesh.is_32bit_indices { 4 } else { 2 };
        let start = mesh.index_buffer_offset + mesh.index_draw_offset * index_stride;
        let end = start + mesh.index_count * index_stride;
        if mesh.index_count <= 0 || start < 0 || end > index_buffer.raw_len {
            return Err(Skip);
        }
        let raw_indices = &data[index_buffer.raw_start + start as usize..index_buffer.raw_start + end as usize];
        let indices: Vec<i64> = if mesh.is_32bit_indices {
            raw_indices.chunks_exact(4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]) as i64).collect()
        } else {
            raw_indices.chunks_exact(2).map(|b| u16::from_le_bytes([b[0], b[1]]) as i64).collect()
        };
        let minimum = *indices.iter().min().ok_or(Skip)?;
        let maximum = *indices.iter().max().ok_or(Skip)?;
        if indices.len() % 3 != 0 {
            return Err(Skip);
        }
        let local: Vec<i64> = indices.iter().map(|v| v - minimum).collect();
        let clean = clean_triangles(&local);
        let count = maximum - minimum + 1;
        if count <= 0 {
            continue;
        }
        let n = count as usize;
        let use_scale = mesh.scale.iter().any(|v| v.abs() > 0.0);
        // 位置
        let (pos_at, pos_stride) = vertex_place(data, &blobs, &vb_by_id, &mesh, &position, minimum, count)?;
        let mut base_positions = vec![0.0f64; n * 3];
        let mut pos_w = vec![1.0f64; n];
        for row in 0..n {
            let at = (pos_at as i64 + row as i64 * pos_stride) as usize;
            if position.fmt == 13 {
                let mut raw4 = [0.0f64; 4];
                for (k, value) in raw4.iter_mut().enumerate() {
                    *value = snorm16(i16::from_le_bytes([data[at + 2 * k], data[at + 2 * k + 1]]));
                }
                for axis in 0..3 {
                    base_positions[row * 3 + axis] = if use_scale {
                        raw4[axis] * mesh.scale[axis] + mesh.translate[axis]
                    } else {
                        raw4[axis]
                    };
                }
                pos_w[row] = raw4[3];
            } else {
                for axis in 0..3 {
                    let b = &data[at + 4 * axis..at + 4 * axis + 4];
                    base_positions[row * 3 + axis] = f32::from_le_bytes([b[0], b[1], b[2], b[3]]) as f64;
                }
            }
        }
        // 法線
        let mut base_normals: Option<Vec<f64>> = None;
        if let Some(normal) = normal {
            if normal.fmt == 10 || normal.fmt == 37 {
                let (nrm_at, nrm_stride) = vertex_place(data, &blobs, &vb_by_id, &mesh, &normal, minimum, count)?;
                let mut values = vec![0.0f64; n * 3];
                for row in 0..n {
                    let at = (nrm_at as i64 + row as i64 * nrm_stride) as usize;
                    let v = if normal.fmt == 37 {
                        [
                            pos_w[row],
                            snorm16(i16::from_le_bytes([data[at], data[at + 1]])),
                            snorm16(i16::from_le_bytes([data[at + 2], data[at + 3]])),
                        ]
                    } else {
                        [
                            half(u16::from_le_bytes([data[at], data[at + 1]])),
                            half(u16::from_le_bytes([data[at + 2], data[at + 3]])),
                            half(u16::from_le_bytes([data[at + 4], data[at + 5]])),
                        ]
                    };
                    let length = (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).sqrt();
                    let out = &mut values[row * 3..row * 3 + 3];
                    if length > 1e-12 {
                        out[0] = v[0] / length;
                        out[1] = v[1] / length;
                        out[2] = v[2] / length;
                    } else {
                        out[0] = 1.0;
                        out[1] = 0.0;
                        out[2] = 0.0;
                    }
                }
                base_normals = Some(values);
            }
        }
        // 変形の差分（_selector_delta_records）
        let morph = match morph_by_id.get(&mesh.morph_buffer_index) {
            Some(found) => *found,
            None => {
                if (mesh.morph_buffer_index as usize) < parsed_morphs.len() {
                    parsed_morphs[mesh.morph_buffer_index as usize]
                } else {
                    continue;
                }
            }
        };
        if morph.fmt != 10 {
            return Err(Skip);
        }
        if mesh.morph_count <= 0 || mesh.morph_count > 16 {
            return Err(Skip);
        }
        let targets = mesh.morph_count;
        let required_stride = targets * 16;
        if morph.stride < required_stride {
            return Err(Skip);
        }
        let first_vertex = minimum + mesh.indexed_vertex_offset;
        if first_vertex < 0 || morph.stride <= 0 {
            return Err(Skip);
        }
        let last_end = (first_vertex + count - 1) * morph.stride + required_stride;
        if last_end > morph.raw_len {
            return Err(Skip);
        }
        let mut p0 = vec![0.0f64; n * 3];
        let mut p1 = vec![0.0f64; n * 3];
        let mut n0 = vec![0.0f64; n * 3];
        let mut n1 = vec![0.0f64; n * 3];
        for row in 0..n {
            let vertex_at = morph.raw_start + ((first_vertex + row as i64) * morph.stride) as usize;
            for pass in 0..2usize {
                for target in 0..targets as usize {
                    let at = vertex_at + pass * (targets as usize * 8) + target * 8;
                    let selector = half(u16::from_le_bytes([data[at + 6], data[at + 7]]));
                    let zero = if selector.is_finite() && selector.abs() <= 1e-3 {
                        true
                    } else if selector.is_finite() && (selector - 1.0).abs() <= 1e-3 {
                        false
                    } else {
                        return Err(Skip);
                    };
                    let sink = match (pass, zero) {
                        (0, true) => &mut p0,
                        (0, false) => &mut p1,
                        (_, true) => &mut n0,
                        (_, false) => &mut n1,
                    };
                    for axis in 0..3 {
                        sink[row * 3 + axis] += half(u16::from_le_bytes([data[at + 2 * axis], data[at + 2 * axis + 1]]));
                    }
                }
            }
        }
        let material_name = material_name_by_id.get(&mesh.material_id).map(|v| v.to_vec()).unwrap_or_default();
        let name = if mesh_blob.name.is_empty() { b"Mesh".to_vec() } else { mesh_blob.name.clone() };
        output.push(Geometry {
            name,
            material_name,
            vertex_count: n,
            triangle_count: mesh.index_count / 3,
            source_mesh_offset: mesh_blob.start as u64,
            bucket_flags: mesh.bucket_flags,
            material_id: mesh.material_id,
            clean,
            base_positions,
            diameter_position: p0,
            width_position: p1,
            normals: base_normals.map(|values| (values, n0, n1)),
        });
    }
    Ok(output)
}

fn push_u32(out: &mut Vec<u8>, value: u32) {
    out.extend_from_slice(&value.to_le_bytes());
}

fn push_f64s(out: &mut Vec<u8>, values: &[f64]) {
    for value in values {
        out.extend_from_slice(&value.to_le_bytes());
    }
}

fn pad8(out: &mut Vec<u8>) {
    while out.len() % 8 != 0 {
        out.push(0);
    }
}

/// 変形の形を、見出し＋配列の並びで書く。
///
/// u32 形の数、続いて形ごとに：u32 名前の長さ・u32 材質名の長さ・u32 頂点の数・i32 三角形の数・u64 原本の位置・
/// u32 描く組の印・i32 材質の番号・u32 法線の有無・u32 整理した番号の数（ここまで 40 バイト）、名前・材質名
/// （8 バイト境界まで 0 を足す）、i64 整理した番号、f64 の基準の位置・直径の差分・幅の差分（各 3×頂点の数）、
/// 法線があれば f64 の基準の法線・直径の差分・幅の差分。
fn serialize(geometries: &[Geometry]) -> R<Vec<u8>> {
    let mut out = Vec::new();
    push_u32(&mut out, geometries.len() as u32);
    pad8(&mut out);
    for g in geometries {
        if g.material_id < i32::MIN as i64 || g.material_id > i32::MAX as i64 || g.triangle_count > i32::MAX as i64 {
            return Err(Skip);
        }
        push_u32(&mut out, g.name.len() as u32);
        push_u32(&mut out, g.material_name.len() as u32);
        push_u32(&mut out, g.vertex_count as u32);
        push_u32(&mut out, g.triangle_count as i32 as u32);
        out.extend_from_slice(&g.source_mesh_offset.to_le_bytes());
        push_u32(&mut out, g.bucket_flags as u32);
        push_u32(&mut out, g.material_id as i32 as u32);
        push_u32(&mut out, if g.normals.is_some() { 1 } else { 0 });
        push_u32(&mut out, g.clean.len() as u32);
        out.extend_from_slice(&g.name);
        out.extend_from_slice(&g.material_name);
        pad8(&mut out);
        for value in &g.clean {
            out.extend_from_slice(&value.to_le_bytes());
        }
        push_f64s(&mut out, &g.base_positions);
        push_f64s(&mut out, &g.diameter_position);
        push_f64s(&mut out, &g.width_position);
        if let Some((base, diameter, width)) = &g.normals {
            push_f64s(&mut out, base);
            push_f64s(&mut out, diameter);
            push_f64s(&mut out, width);
        }
    }
    Ok(out)
}

/// _extract_morph_geometries と同じ変形の形を、入れ物にして返す（len に長さを書く）。扱わないときは null。
///
/// # Safety
/// payload は size バイトの読める領域を指すこと。len は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_morph_geometries(payload: *const u8, size: usize, len: *mut usize) -> *mut Buffer {
    if payload.is_null() {
        return core::ptr::null_mut();
    }
    let data = core::slice::from_raw_parts(payload, size);
    match extract(data).and_then(|geometries| serialize(&geometries)) {
        Ok(bytes) => into_buffer(bytes, len),
        Err(Skip) => core::ptr::null_mut(),
    }
}

// ---- 最小二乗（numpy の lstsq と同じ最小ノルムの解） ----

/// 片側ヤコビ法：行の並びの m×n の a の列を互いに直交させ（a ← a·V）、V（n×n、行の並び）を返す。
fn jacobi(a: &mut [f64], m: usize, n: usize) -> Vec<f64> {
    let mut v = vec![0.0f64; n * n];
    for i in 0..n {
        v[i * n + i] = 1.0;
    }
    for _sweep in 0..80 {
        let mut rotated = false;
        for p in 0..n {
            for q in p + 1..n {
                let (mut alpha, mut beta, mut gamma) = (0.0f64, 0.0f64, 0.0f64);
                for i in 0..m {
                    let x = a[i * n + p];
                    let y = a[i * n + q];
                    alpha += x * x;
                    beta += y * y;
                    gamma += x * y;
                }
                if gamma == 0.0 || gamma.abs() <= f64::EPSILON * (alpha * beta).sqrt() {
                    continue;
                }
                rotated = true;
                let zeta = (beta - alpha) / (2.0 * gamma);
                let t = zeta.signum() / (zeta.abs() + (1.0 + zeta * zeta).sqrt());
                let c = 1.0 / (1.0 + t * t).sqrt();
                let s = c * t;
                for i in 0..m {
                    let x = a[i * n + p];
                    let y = a[i * n + q];
                    a[i * n + p] = c * x - s * y;
                    a[i * n + q] = s * x + c * y;
                }
                for i in 0..n {
                    let x = v[i * n + p];
                    let y = v[i * n + q];
                    v[i * n + p] = c * x - s * y;
                    v[i * n + q] = s * x + c * y;
                }
            }
        }
        if !rotated {
            break;
        }
    }
    v
}

fn column_norms(a: &[f64], m: usize, n: usize) -> Vec<f64> {
    (0..n).map(|j| (0..m).map(|i| a[i * n + j] * a[i * n + j]).sum::<f64>().sqrt()).collect()
}

/// a（m×n）·x ≒ b（m×k）の最小ノルムの最小二乗の解 x（n×k、行の並び）。特異値が rcond×最大 以下の方向は使わない
/// （numpy の lstsq の rcond=None は rcond = 機械イプシロン×max(m, n)）。
fn lstsq(a: &[f64], m: usize, n: usize, b: &[f64], k: usize) -> R<Vec<f64>> {
    if a.iter().any(|v| !v.is_finite()) || b.iter().any(|v| !v.is_finite()) {
        return Err(Skip);
    }
    let mut u = a.to_vec();
    let v = jacobi(&mut u, m, n);
    let sigma = column_norms(&u, m, n);
    let largest = sigma.iter().cloned().fold(0.0f64, f64::max);
    let cutoff = f64::EPSILON * (m.max(n) as f64) * largest;
    let mut x = vec![0.0f64; n * k];
    for j in 0..n {
        if !(sigma[j] > cutoff) {
            continue;
        }
        let sq = sigma[j] * sigma[j];
        for c in 0..k {
            let mut dot = 0.0f64;
            for i in 0..m {
                dot += u[i * n + j] * b[i * k + c];
            }
            let coef = dot / sq;
            for r in 0..n {
                x[r * k + c] += v[r * n + j] * coef;
            }
        }
    }
    Ok(x)
}

/// [x, y, z, 1]·matrix（4×3）と target の差の長さの、二乗平均の平方根と最大（_affine_errors）。
fn affine_errors(matrix: &[f64], source: &[f64], target: &[f64], count: usize) -> (f64, f64) {
    let mut total = 0.0f64;
    let mut maximum = 0.0f64;
    let mut nan = false;
    for i in 0..count {
        let s = &source[i * 3..i * 3 + 3];
        let mut squared = 0.0f64;
        for c in 0..3 {
            let predicted = s[0] * matrix[c] + s[1] * matrix[3 + c] + s[2] * matrix[6 + c] + matrix[9 + c];
            let delta = predicted - target[i * 3 + c];
            squared += delta * delta;
        }
        let error = squared.sqrt();
        total += error * error;
        if error.is_nan() {
            nan = true;
        } else if error > maximum {
            maximum = error;
        }
    }
    let rms = (total / count as f64).sqrt();
    (rms, if nan { f64::NAN } else { maximum })
}

/// _affine_fit：最大 512 個の見本（np.linspace の整数への切り捨てと同じ番号）で 4×3 の行列を当てはめ、全部の頂点の
/// 誤差を求める。out は 14 個：行列（4×3、行の並び）・二乗平均の平方根・最大。戻り値 0 成功。
///
/// # Safety
/// source・target は 3×count 個、out は 14 個の f64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_affine_fit(source: *const f64, target: *const f64, count: usize, out: *mut f64) -> i32 {
    if source.is_null() || target.is_null() || out.is_null() || count < 4 {
        return 1;
    }
    let source = core::slice::from_raw_parts(source, count * 3);
    let target = core::slice::from_raw_parts(target, count * 3);
    let samples = count.min(512);
    let step = (count - 1) as f64 / (samples - 1) as f64;
    let mut design = vec![0.0f64; samples * 4];
    let mut rhs = vec![0.0f64; samples * 3];
    for i in 0..samples {
        let row = if i == samples - 1 { count - 1 } else { (i as f64 * step) as usize };
        design[i * 4..i * 4 + 3].copy_from_slice(&source[row * 3..row * 3 + 3]);
        design[i * 4 + 3] = 1.0;
        rhs[i * 3..i * 3 + 3].copy_from_slice(&target[row * 3..row * 3 + 3]);
    }
    let matrix = match lstsq(&design, samples, 4, &rhs, 3) {
        Ok(found) => found,
        Err(Skip) => return 2,
    };
    let (rms, maximum) = affine_errors(&matrix, source, target, count);
    let out = core::slice::from_raw_parts_mut(out, 14);
    out[..12].copy_from_slice(&matrix);
    out[12] = rms;
    out[13] = maximum;
    0
}

/// _affine_errors。out は 2 個（二乗平均の平方根・最大）。
///
/// # Safety
/// matrix は 12 個、source・target は 3×count 個、out は 2 個の f64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_affine_errors(
    matrix: *const f64,
    source: *const f64,
    target: *const f64,
    count: usize,
    out: *mut f64,
) -> i32 {
    if matrix.is_null() || source.is_null() || target.is_null() || out.is_null() || count == 0 {
        return 1;
    }
    let matrix = core::slice::from_raw_parts(matrix, 12);
    let source = core::slice::from_raw_parts(source, count * 3);
    let target = core::slice::from_raw_parts(target, count * 3);
    let (rms, maximum) = affine_errors(matrix, source, target, count);
    let out = core::slice::from_raw_parts_mut(out, 2);
    out[0] = rms;
    out[1] = maximum;
    0
}

/// _affine_source_degenerate：重心を引いた位置の最小の特異値が max(1e-9, 最大×1e-6) 以下なら 1、違えば 0。
/// 扱わない（値が有限でない）ときは負。
///
/// # Safety
/// source は 3×count 個の f64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_source_degenerate(source: *const f64, count: usize) -> i32 {
    if source.is_null() {
        return -1;
    }
    if count < 4 {
        return 1;
    }
    let source = core::slice::from_raw_parts(source, count * 3);
    if source.iter().any(|v| !v.is_finite()) {
        return -2;
    }
    let mut mean = [0.0f64; 3];
    for i in 0..count {
        for c in 0..3 {
            mean[c] += source[i * 3 + c];
        }
    }
    for value in mean.iter_mut() {
        *value /= count as f64;
    }
    let mut centred: Vec<f64> = (0..count * 3).map(|at| source[at] - mean[at % 3]).collect();
    jacobi(&mut centred, count, 3);
    let sigma = column_norms(&centred, count, 3);
    let largest = sigma.iter().cloned().fold(0.0f64, f64::max);
    let smallest = sigma.iter().cloned().fold(f64::INFINITY, f64::min);
    if smallest <= (1e-9f64).max(largest * 1e-6) {
        1
    } else {
        0
    }
}

/// POSITION の変形：（基準＋直径の差分×直径の重み＋幅の差分×幅の重み）を [x, y, z, 1]·affine で GLB の位置にし、out に
/// 書く。baseline から 1e-8 より動いた頂点の数を changed に書く。戻り値 0 成功。
///
/// # Safety
/// base・diameter・width・baseline・out は 3×count 個、affine は 12 個の f64、changed は u64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_morph_positions(
    base: *const f64,
    diameter: *const f64,
    width: *const f64,
    count: usize,
    diameter_weight: f64,
    width_weight: f64,
    affine: *const f64,
    baseline: *const f64,
    out: *mut f64,
    changed: *mut u64,
) -> i32 {
    if base.is_null() || diameter.is_null() || width.is_null() || affine.is_null() || baseline.is_null()
        || out.is_null() || changed.is_null()
    {
        return 1;
    }
    let base = core::slice::from_raw_parts(base, count * 3);
    let diameter = core::slice::from_raw_parts(diameter, count * 3);
    let width = core::slice::from_raw_parts(width, count * 3);
    let affine = core::slice::from_raw_parts(affine, 12);
    let baseline = core::slice::from_raw_parts(baseline, count * 3);
    let out = core::slice::from_raw_parts_mut(out, count * 3);
    let mut moved: u64 = 0;
    for i in 0..count {
        let mut local = [0.0f64; 3];
        for c in 0..3 {
            local[c] = base[i * 3 + c] + diameter[i * 3 + c] * diameter_weight + width[i * 3 + c] * width_weight;
        }
        let mut squared = 0.0f64;
        for c in 0..3 {
            let value = local[0] * affine[c] + local[1] * affine[3 + c] + local[2] * affine[6 + c] + affine[9 + c];
            out[i * 3 + c] = value;
            let delta = value - baseline[i * 3 + c];
            squared += delta * delta;
        }
        if squared.sqrt() > 1e-8 {
            moved += 1;
        }
    }
    *changed = moved;
    0
}

fn normalize_rows(values: &mut [f64]) {
    for row in values.chunks_exact_mut(3) {
        let length = (row[0] * row[0] + row[1] * row[1] + row[2] * row[2]).sqrt();
        if length > 1e-12 {
            row[0] /= length;
            row[1] /= length;
            row[2] /= length;
        }
    }
}

fn apply3(values: &[f64], map: &[f64]) -> Vec<f64> {
    let mut out = vec![0.0f64; values.len()];
    for (row, target) in values.chunks_exact(3).zip(out.chunks_exact_mut(3)) {
        for c in 0..3 {
            target[c] = row[0] * map[c] + row[1] * map[3 + c] + row[2] * map[6 + c];
        }
    }
    out
}

/// NORMAL の変形：基準の法線→GLB の法線の 3×3 の対応を最小二乗で求め、当てはまり（向きの内積の平均）が 0.95 以上
/// なら、変形した法線を対応で GLB の向きにして out に書き 1 を返す。当てはまらなければ 0、扱わなければ負。
///
/// # Safety
/// base・diameter・width・baseline・out は 3×count 個の f64 を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_morph_normals(
    base: *const f64,
    diameter: *const f64,
    width: *const f64,
    count: usize,
    diameter_weight: f64,
    width_weight: f64,
    baseline: *const f64,
    out: *mut f64,
) -> i32 {
    if base.is_null() || diameter.is_null() || width.is_null() || baseline.is_null() || out.is_null() || count == 0 {
        return -1;
    }
    let base = core::slice::from_raw_parts(base, count * 3);
    let diameter = core::slice::from_raw_parts(diameter, count * 3);
    let width = core::slice::from_raw_parts(width, count * 3);
    let baseline = core::slice::from_raw_parts(baseline, count * 3);
    let map = match lstsq(base, count, 3, baseline, 3) {
        Ok(found) => found,
        Err(Skip) => return -2,
    };
    let mut predicted = apply3(base, &map);
    normalize_rows(&mut predicted);
    let mut total = 0.0f64;
    for (p, b) in predicted.chunks_exact(3).zip(baseline.chunks_exact(3)) {
        total += p[0] * b[0] + p[1] * b[1] + p[2] * b[2];
    }
    let mean_dot = total / count as f64;
    if !(mean_dot >= 0.95) {
        return 0;
    }
    let mut morphed = vec![0.0f64; count * 3];
    for at in 0..count * 3 {
        morphed[at] = base[at] + diameter[at] * diameter_weight + width[at] * width_weight;
    }
    normalize_rows(&mut morphed);
    let mut mapped = apply3(&morphed, &map);
    normalize_rows(&mut mapped);
    core::slice::from_raw_parts_mut(out, count * 3).copy_from_slice(&mapped);
    1
}

// ---- Carbin の配置の識別の行列（_parse_carbin_instance_identity） ----

fn hex_value(c: u8) -> Option<u32> {
    match c {
        b'0'..=b'9' => Some((c - b'0') as u32),
        b'a'..=b'f' => Some((c - b'a' + 10) as u32),
        b'A'..=b'F' => Some((c - b'A' + 10) as u32),
        _ => None,
    }
}

/// 「8 桁の 16 進を , で 16 個」の欄なら、大きい桁が先の float32 として 16 個を返す。
fn matrix_token(token: &[u8]) -> Option<[f64; 16]> {
    if token.len() != 16 * 9 - 1 {
        return None;
    }
    let mut values = [0.0f64; 16];
    for (k, value) in values.iter_mut().enumerate() {
        let word = &token[k * 9..k * 9 + 8];
        if k < 15 && token[k * 9 + 8] != b',' {
            return None;
        }
        let mut bits: u32 = 0;
        for &c in word {
            bits = (bits << 4) | hex_value(c)?;
        }
        *value = f32::from_bits(bits) as f64;
    }
    Some(values)
}

/// 識別の文字列（前後の空白を除いた物）ごとに、| で分けた欄を後ろから見て最初の行列の欄を読む。out は 17×count 個：
/// 1 個目が 1（行列があって全部が有限）か 0、続いて 16 個の値。戻り値 0 成功。
///
/// # Safety
/// text は size バイト、offsets は count + 1 個の u32（各文字列の始まりと最後の終わり）、out は 17×count 個の f64 を
/// 指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_wheel_identity_matrices(
    text: *const u8,
    size: usize,
    offsets: *const u32,
    count: usize,
    out: *mut f64,
) -> i32 {
    if (text.is_null() && size != 0) || offsets.is_null() || (out.is_null() && count != 0) {
        return 1;
    }
    let text: &[u8] = if size == 0 { &[] } else { core::slice::from_raw_parts(text, size) };
    let offsets = core::slice::from_raw_parts(offsets, count + 1);
    if count == 0 {
        return 0;
    }
    let out = core::slice::from_raw_parts_mut(out, count * 17);
    for i in 0..count {
        let (start, end) = (offsets[i] as usize, offsets[i + 1] as usize);
        if start > end || end > text.len() {
            return 2;
        }
        let row = &mut out[i * 17..i * 17 + 17];
        row.iter_mut().for_each(|v| *v = 0.0);
        let identity = &text[start..end];
        let found = identity.rsplit(|&c| c == b'|').find_map(matrix_token);
        if let Some(values) = found {
            if values.iter().all(|v| v.is_finite()) {
                row[0] = 1.0;
                row[1..].copy_from_slice(&values);
            }
        }
    }
    0
}

// ---- ホイールの位置合わせの段の全体（wheel_stage.rs）から使う窓口（2026-11-28） ----
//
// 上の C の窓口と同じ計算を、Rust の中から呼ぶ。計算は上の関数そのものなので、Python が 1 つずつ呼んだときと
// 同じビット列になる。

/// 変形の形（_MorphGeometry と同じ中身）。
pub(crate) struct StageGeometry {
    pub name: String,
    pub material_name: String,
    pub vertex_count: usize,
    pub triangle_count: i64,
    pub source_mesh_offset: u64,
    pub bucket_flags: u16,
    pub material_id: i64,
    pub clean: Vec<i64>,
    pub base_positions: Vec<f64>,
    pub diameter_position: Vec<f64>,
    pub width_position: Vec<f64>,
    pub normals: Option<(Vec<f64>, Vec<f64>, Vec<f64>)>,
}

/// _extract_morph_geometries（native_wheel.morph_geometries が受け取れる形だけ。名前が UTF-8 でない物も扱わない）。
pub(crate) fn stage_extract(data: &[u8]) -> Option<Vec<StageGeometry>> {
    let geometries = extract(data).ok()?;
    let mut out = Vec::with_capacity(geometries.len());
    for g in geometries {
        if g.material_id < i32::MIN as i64 || g.material_id > i32::MAX as i64 || g.triangle_count > i32::MAX as i64
            || g.triangle_count < i32::MIN as i64 || g.vertex_count > u32::MAX as usize || g.clean.len() > u32::MAX as usize
        {
            return None;
        }
        if g.base_positions.len() != g.vertex_count * 3 || g.diameter_position.len() != g.vertex_count * 3
            || g.width_position.len() != g.vertex_count * 3
        {
            return None;
        }
        if let Some((base, diameter, width)) = &g.normals {
            if base.len() != g.vertex_count * 3 || diameter.len() != g.vertex_count * 3 || width.len() != g.vertex_count * 3 {
                return None;
            }
        }
        out.push(StageGeometry {
            name: String::from_utf8(g.name).ok()?,
            material_name: String::from_utf8(g.material_name).ok()?,
            vertex_count: g.vertex_count,
            triangle_count: g.triangle_count,
            source_mesh_offset: g.source_mesh_offset,
            bucket_flags: g.bucket_flags,
            material_id: g.material_id,
            clean: g.clean,
            base_positions: g.base_positions,
            diameter_position: g.diameter_position,
            width_position: g.width_position,
            normals: g.normals,
        });
    }
    Some(out)
}

/// _affine_fit（行列 4×3・二乗平均の平方根・最大）。頂点が 4 つ未満・数が違う・値が有限でないときは None。
pub(crate) fn stage_affine_fit(source: &[f64], target: &[f64]) -> Option<([f64; 12], f64, f64)> {
    let count = source.len() / 3;
    if source.len() != target.len() || source.len() % 3 != 0 || count < 4 {
        return None;
    }
    let mut out = [0.0f64; 14];
    // SAFETY: source・target は 3×count 個、out は 14 個。
    if unsafe { lo4_wheel_affine_fit(source.as_ptr(), target.as_ptr(), count, out.as_mut_ptr()) } != 0 {
        return None;
    }
    let mut matrix = [0.0f64; 12];
    matrix.copy_from_slice(&out[..12]);
    Some((matrix, out[12], out[13]))
}

/// _affine_errors。
pub(crate) fn stage_affine_errors(matrix: &[f64; 12], source: &[f64], target: &[f64]) -> Option<(f64, f64)> {
    let count = source.len() / 3;
    if source.len() != target.len() || source.len() % 3 != 0 || count == 0 {
        return None;
    }
    Some(affine_errors(matrix, source, target, count))
}

/// _affine_source_degenerate（値が有限でないときは None）。
pub(crate) fn stage_source_degenerate(source: &[f64]) -> Option<bool> {
    if source.len() % 3 != 0 {
        return None;
    }
    // SAFETY: source は 3×count 個。
    match unsafe { lo4_wheel_source_degenerate(source.as_ptr(), source.len() / 3) } {
        0 => Some(false),
        1 => Some(true),
        _ => None,
    }
}

/// _morph_positions（変形した GLB の位置と、動いた頂点の数）。
pub(crate) fn stage_morph_positions(
    g: &StageGeometry,
    diameter_weight: f64,
    width_weight: f64,
    affine: &[f64; 12],
    baseline: &[f64],
) -> Option<(Vec<f64>, u64)> {
    let count = g.vertex_count;
    if baseline.len() != count * 3 {
        return None;
    }
    let mut out = vec![0.0f64; count * 3];
    let mut changed: u64 = 0;
    // SAFETY: どの配列も 3×count 個（stage_extract と上で確かめた）、affine は 12 個。
    let code = unsafe {
        lo4_wheel_morph_positions(
            g.base_positions.as_ptr(), g.diameter_position.as_ptr(), g.width_position.as_ptr(), count, diameter_weight,
            width_weight, affine.as_ptr(), baseline.as_ptr(), out.as_mut_ptr(), &mut changed,
        )
    };
    if code != 0 {
        return None;
    }
    Some((out, changed))
}

/// _morph_normals。Some(Some(法線))：書き換える、Some(None)：当てはまらないので書き換えない、None：扱わない。
pub(crate) fn stage_morph_normals(
    g: &StageGeometry,
    diameter_weight: f64,
    width_weight: f64,
    baseline: &[f64],
) -> Option<Option<Vec<f64>>> {
    let (base, diameter, width) = g.normals.as_ref()?;
    let count = g.vertex_count;
    if count == 0 || baseline.len() != count * 3 {
        return None;
    }
    let mut out = vec![0.0f64; count * 3];
    // SAFETY: どの配列も 3×count 個。
    let code = unsafe {
        lo4_wheel_morph_normals(
            base.as_ptr(), diameter.as_ptr(), width.as_ptr(), count, diameter_weight, width_weight, baseline.as_ptr(),
            out.as_mut_ptr(),
        )
    };
    match code {
        1 => Some(Some(out)),
        0 => Some(None),
        _ => None,
    }
}
