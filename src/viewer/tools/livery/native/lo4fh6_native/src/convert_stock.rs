//! 車体の形の GLB の組み立て（2026-11-28）。置き場所ごとの Mesh の繰り返しと、GLB の文書・BIN の組み立て。
//!
//! independent_chassis.source_stock_glb.build_research_stock_geometry_glb の製品の道（静止の部品・変形の入力なし・
//! Shader の照合なし）で、Python のまま動いていた次の流れを、1 台の変換の間だけ生きる「変換の場」にまとめる。
//! 包みは tools/livery/native_convert_stock.py。
//! - ModelBin ごと：塊の一覧（convert_decode::parse_bundle）と、骨の世界の行列（Python が求めた物）を覚える。
//! - 置き場所ごと：選んだ Mesh の見出しの解読（convert_decode::mesh_record）、IndB・VerB・VLay の解決と確かめ
//!   （native_mesh_geometry.NativeMeshPlanner と同じ）、メッシュの形（mesh::mesh_geometry）、役割・隠す面・材質・
//!   記録（convert_select::process_parts）、BIN と accessor の記録（_Writer.append_native・_store・_add_mesh と同じ）、
//!   数え上げ。
//! - 終わり：数え上げと除いた Mesh の記録（JSON）、GLB（convert_glb::document と同じ文書＋BIN）。
//!
//! 少しでも想定外（Python が例外を出す入力・部品が扱わないメッシュ）なら -1 を返す。場は使えなくなり、呼び出し側は
//! 車 1 台を今までの処理でやり直す（例外とその文言は Python の処理が出す）。

use std::string::String;
use std::vec::Vec;

use crate::convert_decode::{mesh_record, parse_bundle, skeleton_name_spans};
use crate::convert_glb;
use crate::convert_select::{self, Counts, MeshIn};
use crate::json::{write_int, write_string};
use crate::mesh::{self, MeshElement, MeshParams};

const MAX_VERTICES: i64 = 2_000_000;
const FLAG_STATIC_CLEAN: u32 = 1;
const MESH_MAGIC: u32 = 0x474D_4F4C;
const KIND_VEC3: u64 = 0;
const KIND_VEC2: u64 = 1;
const KIND_SCALAR: u64 = 2;
const KINDS: &[u8] = b"[\"VEC3\",\"VEC2\",\"SCALAR\"]";
const ARRAY_BUFFER: u64 = 34962;
const ELEMENT_ARRAY_BUFFER: u64 = 34963;
const FLOAT: u64 = 5126;
const UNSIGNED_SHORT: u64 = 5123;
const UNSIGNED_INT: u64 = 5125;

struct BlobLite {
    tag: [u8; 4],
    major: u8,
    minor: u8,
    offset: usize,
    length: usize,
    meta_id: Option<u32>,
    /// 名前の、ModelBin の中の位置と長さ
    name: Option<(usize, usize)>,
}

struct Usage {
    index: i32,
    slot: u32,
    offset: u32,
}

/// Mesh の見出し（modelbin_geometry_decoder.Mesh のうち使う物）。
struct MeshHead {
    groups: Vec<[i16; 4]>,
    bone: i16,
    lod: u16,
    bucket: u16,
    order: u8,
    skin: u8,
    morph: u32,
    index_width: u32,
    index_buffer_id: i32,
    index_byte_offset: i32,
    index_draw_offset: i32,
    vertex_offset: i32,
    index_count: i32,
    layout_id: i32,
    usages: Vec<Usage>,
    uv: [f32; 20],
    scale: [f32; 4],
    translate: [f32; 4],
}

/// VLay の要素 1 つ（semantic は mesh.rs の番号。POSITION・NORMAL・TEXCOORD・COLOR 以外は None）。
struct LayoutElement {
    semantic: Option<u32>,
    semantic_index: i16,
    slot: i16,
    format: u32,
    /// slot の中の詰めた位置（同じ名前・番号・slot の要素が重なるときは、最後の物の位置。Python の辞書と同じ）
    offset: usize,
}

struct Model {
    raw_len: usize,
    blobs: Vec<BlobLite>,
    index_buffers: Vec<usize>,
    vertex_buffers: Vec<usize>,
    layouts: Vec<usize>,
    world: Vec<[f64; 16]>,
    /// 骨の名前の、ModelBin の中の位置と長さ（骨の番号の順。2026-12-07）
    bone_names: Vec<(usize, usize)>,
    /// 記録の骨の名前に使う骨の番号を、塊の番号ごとに差し替える（根に載りスキンで動くメッシュの付け先の骨。
    /// Python の source_deformation_stage.skin_attach_bone が決める。2026-12-08）
    bone_alias: Vec<(usize, i32)>,
    /// 塊の番号ごとの覚え（外の None はまだ見ていない、中の None は読めない）
    mesh_memo: Vec<Option<Option<MeshHead>>>,
    stride_memo: Vec<Option<Option<u32>>>,
    layout_memo: Vec<Option<Option<Vec<LayoutElement>>>>,
}

struct Row {
    /// node と mesh の名前（JSON の文字列）
    name: Vec<u8>,
    primitives: Vec<u8>,
    extras: Vec<u8>,
    wheel_style: bool,
}

pub struct Session {
    limit: u64,
    failed: bool,
    models: Vec<Model>,
    /// BIN の区切り（メッシュ 1 つ分の出力そのまま。見出しの後ろが BIN の中身。写す回数を減らす）と、BIN の今の長さ
    chunks: Vec<Vec<u8>>,
    bin_len: usize,
    /// accessor の記録（convert_glb.rs の 9 個の数の組）
    accessors: Vec<u64>,
    floats: Vec<f64>,
    rows: Vec<Row>,
    counts: Counts,
    skipped: Vec<u8>,
    /// 直前の pack で組み立てた文書の JSON（4 バイトの倍数）
    json: Vec<u8>,
}

struct Cursor<'a> {
    data: &'a [u8],
    pos: usize,
}

impl<'a> Cursor<'a> {
    fn take(&mut self, n: usize) -> Option<&'a [u8]> {
        if self.pos.checked_add(n)? > self.data.len() {
            return None;
        }
        let out = &self.data[self.pos..self.pos + n];
        self.pos += n;
        Some(out)
    }
    fn u8(&mut self) -> Option<u8> {
        Some(self.take(1)?[0])
    }
    fn u16(&mut self) -> Option<u16> {
        let b = self.take(2)?;
        Some(u16::from_le_bytes([b[0], b[1]]))
    }
    fn i16(&mut self) -> Option<i16> {
        Some(self.u16()? as i16)
    }
    fn u32(&mut self) -> Option<u32> {
        let b = self.take(4)?;
        Some(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
    }
    fn i32(&mut self) -> Option<i32> {
        Some(self.u32()? as i32)
    }
    fn f32(&mut self) -> Option<f32> {
        Some(f32::from_bits(self.u32()?))
    }
}

/// convert_decode::mesh_record の記録を読む（native_modelbin_scan._mesh_from_record と同じ並び）。
fn mesh_head(record: &[u8]) -> Option<MeshHead> {
    let mut r = Cursor { data: record, pos: 0 };
    let group_count = r.u32()? as usize;
    let mut groups = Vec::with_capacity(group_count);
    for _ in 0..group_count {
        groups.push([r.i16()?, r.i16()?, r.i16()?, r.i16()?]);
    }
    let bone = r.i16()?;
    let lod = r.u16()?;
    let bucket = r.u16()?;
    let order = r.u8()?;
    let skin = r.u8()?;
    let morph = r.u32()?;
    let _damage = r.u8()?;
    let index32 = r.u8()?;
    let _topology = r.u16()?;
    let index_buffer_id = r.i32()?;
    let index_byte_offset = r.i32()?;
    let index_draw_offset = r.i32()?;
    let vertex_offset = r.i32()?;
    let index_count = r.i32()?;
    let _prims = r.i32()?;
    let _refcount = r.u32()?;
    let nref = r.u32()? as usize;
    r.take(nref.checked_mul(4)?)?;
    let layout_id = r.i32()?;
    let nuse = r.u32()? as usize;
    let mut usages = Vec::with_capacity(nuse);
    for _ in 0..nuse {
        let index = r.i32()?;
        let slot = r.u32()?;
        let _stride = r.u32()?;
        let offset = r.u32()?;
        let _reserved = r.u32()?;
        usages.push(Usage { index, slot, offset });
    }
    let _morph_id = r.i32()?;
    let _skin_id = r.i32()?;
    let mut floats = [0f32; 28];
    for value in floats.iter_mut() {
        *value = r.f32()?;
    }
    if r.pos != record.len() {
        return None;
    }
    let mut uv = [0f32; 20];
    uv.copy_from_slice(&floats[..20]);
    let mut scale = [0f32; 4];
    scale.copy_from_slice(&floats[20..24]);
    let mut translate = [0f32; 4];
    translate.copy_from_slice(&floats[24..28]);
    Some(MeshHead { groups, bone, lod, bucket, order, skin, morph, index_width: if index32 != 0 { 4 } else { 2 },
                    index_buffer_id, index_byte_offset, index_draw_offset, vertex_offset, index_count, layout_id, usages,
                    uv, scale, translate })
}

/// modelbin_geometry_decoder.buffer_header と同じ確かめ。通れば stride。
fn buffer_stride(raw: &[u8], blob: &BlobLite) -> Option<u32> {
    if !(&blob.tag == b"IndB" || &blob.tag == b"VerB" || &blob.tag == b"MBuf") || blob.major < 1 || blob.length < 16 {
        return None;
    }
    let mut r = Cursor { data: &raw[blob.offset..blob.offset + blob.length], pos: 0 };
    let count = r.i32()? as i64;
    let size = r.i32()? as i64;
    let stride = r.u16()? as i64;
    if count < 0 || size < 0 || 16 + size > blob.length as i64 || (stride != 0 && count * stride > size) {
        return None;
    }
    Some(stride as u32)
}

/// modelbin_geometry_decoder.layout_decode と、NativeMeshPlanner._layout の確かめ（形式・詰めた位置）。
fn layout_elements(raw: &[u8], blob: &BlobLite) -> Option<Vec<LayoutElement>> {
    if &blob.tag != b"VLay" || (blob.major, blob.minor) < (1, 1) {
        return None;
    }
    let mut r = Cursor { data: &raw[blob.offset..blob.offset + blob.length], pos: 0 };
    let name_count = r.u16()? as usize;
    let mut names: Vec<&[u8]> = Vec::with_capacity(name_count);
    for _ in 0..name_count {
        let n = r.i32()?;
        if !(0..=8192).contains(&n) {
            return None;
        }
        names.push(r.take(n as usize)?);
    }
    let element_count = r.u16()? as usize;
    // (名前の番号, 番号, slot, 形式, 明示の位置)
    let mut source: Vec<(usize, i16, i16, i32, i32)> = Vec::with_capacity(element_count);
    for _ in 0..element_count {
        let name_index = r.i16()?;
        let index = r.i16()?;
        let slot = r.i16()?;
        let _class = r.i16()?;
        let format = r.i32()?;
        let aligned = r.i32()?;
        let _step = r.i32()?;
        if name_index < 0 || name_index as usize >= names.len() || !(0..32).contains(&slot) || index < 0 {
            return None;
        }
        source.push((name_index as usize, index, slot, format, aligned));
    }
    r.take(element_count.checked_mul(4)?)?; // packed
    r.u32()?; // flags
    if r.pos != r.data.len() {
        return None;
    }
    // slot ごとに、並びの順で詰めた位置を求める
    let mut packed = [0usize; 32];
    let mut offsets: Vec<usize> = Vec::with_capacity(element_count);
    for &(_, _, _, format, _) in &source {
        if format < 0 || mesh::format_bytes(format as u32).is_none() {
            return None;
        }
    }
    for &(_, _, slot, format, aligned) in &source {
        let at = packed[slot as usize];
        if aligned >= 0 && aligned as usize != at {
            return None;
        }
        offsets.push(at);
        packed[slot as usize] = at + mesh::format_bytes(format as u32)?;
    }
    let mut out = Vec::with_capacity(element_count);
    for (position, &(name_index, index, slot, format, _)) in source.iter().enumerate() {
        let name = names[name_index];
        // 同じ鍵（名前・番号・slot）の最後の要素の位置（Python は辞書に入れ直す）
        let mut offset = offsets[position];
        for (later, &(other_name, other_index, other_slot, _, _)) in source.iter().enumerate().skip(position + 1) {
            if names[other_name] == name && other_index == index && other_slot == slot {
                offset = offsets[later];
            }
        }
        let semantic = match name {
            b"POSITION" => Some(0),
            b"NORMAL" => Some(1),
            b"TEXCOORD" => Some(2),
            b"COLOR" => Some(3),
            _ => None,
        };
        out.push(LayoutElement { semantic, semantic_index: index, slot, format: format as u32, offset });
    }
    Some(out)
}

/// NativeMeshPlanner._resolve と同じ（Id が同じ最初の物、無ければ並びの番号）。
fn resolve(blobs: &[BlobLite], list: &[usize], key: i32) -> Option<usize> {
    if key < 0 {
        return None;
    }
    for &index in list {
        if blobs[index].meta_id == Some(key as u32) {
            return Some(index);
        }
    }
    list.get(key as usize).copied()
}

fn le_u32(data: &[u8], at: usize) -> u32 {
    u32::from_le_bytes([data[at], data[at + 1], data[at + 2], data[at + 3]])
}

fn le_f32(data: &[u8], at: usize) -> f32 {
    f32::from_bits(le_u32(data, at))
}

/// メッシュ 1 つ分の形（data は mesh::mesh_geometry の出力：見出し・位置・法線・UV・番号）。
struct Shape {
    data: Vec<u8>,
    vertex_count: usize,
    index_count: usize,
    source_triangles: u32,
    missing_normal: bool,
    uv_mask: u32,
    index_width: usize,
    minimum: [f32; 3],
    maximum: [f32; 3],
    index_min: u32,
    index_max: u32,
}

impl Model {
    fn stride(&mut self, raw: &[u8], blob: usize) -> Option<u32> {
        if self.stride_memo[blob].is_none() {
            self.stride_memo[blob] = Some(buffer_stride(raw, &self.blobs[blob]));
        }
        self.stride_memo[blob].flatten()
    }

    fn ensure_mesh(&mut self, raw: &[u8], blob: usize) {
        if self.mesh_memo[blob].is_some() {
            return;
        }
        let info = &self.blobs[blob];
        let mut head = None;
        if &info.tag == b"Mesh" && info.major == 1 && (info.minor == 12 || info.minor == 13) {
            let mut record = Vec::with_capacity(info.length + 64);
            if mesh_record(&raw[info.offset..info.offset + info.length], info.minor == 13, &mut record) {
                head = mesh_head(&record);
            }
        }
        self.mesh_memo[blob] = Some(head);
    }

    fn ensure_layout(&mut self, raw: &[u8], blob: usize) {
        if self.layout_memo[blob].is_none() {
            self.layout_memo[blob] = Some(layout_elements(raw, &self.blobs[blob]));
        }
    }

    /// NativeMeshPlanner.geometry と同じ解決と確かめをして、形を求める。
    fn geometry(&mut self, raw: &[u8], blob: usize, instance: &[f64; 16]) -> Option<Shape> {
        self.ensure_mesh(raw, blob);
        // 見出しの値を先に写す（覚えの借りを放す）
        let (index_width, index_buffer_id, index_byte_offset, index_draw_offset, vertex_offset, index_count, layout_id, bone,
             uv, scale, translate) = {
            let head = self.mesh_memo[blob].as_ref()?.as_ref()?;
            (head.index_width, head.index_buffer_id, head.index_byte_offset, head.index_draw_offset, head.vertex_offset,
             head.index_count, head.layout_id, head.bone, head.uv, head.scale, head.translate)
        };
        if index_count <= 0 || bone < 0 || bone as usize >= self.world.len() {
            return None;
        }
        // 番号（mesh_index_range と同じ解決と確かめ）
        let index_blob = resolve(&self.blobs, &self.index_buffers, index_buffer_id)?;
        self.stride(raw, index_blob)?;
        let width = index_width as i64;
        let start = 16 + index_byte_offset as i64 + index_draw_offset as i64 * width;
        let end = start + index_count as i64 * width;
        let (index_blob_offset, index_blob_length) = (self.blobs[index_blob].offset, self.blobs[index_blob].length);
        if start < 16 || end > index_blob_length as i64 {
            return None;
        }
        let first = index_blob_offset + start as usize;
        let (mut imin, mut imax) = (u32::MAX, 0u32);
        for k in 0..index_count as usize {
            let value = if index_width == 4 {
                le_u32(raw, first + 4 * k)
            } else {
                u16::from_le_bytes([raw[first + 2 * k], raw[first + 2 * k + 1]]) as u32
            };
            if value < imin {
                imin = value;
            }
            if value > imax {
                imax = value;
            }
        }
        let vertex_count = imax as i64 - imin as i64 + 1;
        if !(0 < vertex_count && vertex_count <= MAX_VERTICES) {
            return None;
        }
        // 頂点の要素（extract_raw_geometry と同じ解決と確かめ）
        let layout_blob = resolve(&self.blobs, &self.layouts, layout_id)?;
        self.ensure_layout(raw, layout_blob);
        self.layout_memo[layout_blob].as_ref()?.as_ref()?;
        // slot → (VerB の塊, stride, usage の位置)
        let mut slots: Vec<(u32, usize, u32, u32)> = Vec::new();
        let usage_count = self.mesh_memo[blob].as_ref()?.as_ref()?.usages.len();
        for position in 0..usage_count {
            let (usage_index, usage_slot, usage_offset) = {
                let usage = &self.mesh_memo[blob].as_ref()?.as_ref()?.usages[position];
                (usage.index, usage.slot, usage.offset)
            };
            let vertex_blob = resolve(&self.blobs, &self.vertex_buffers, usage_index)?;
            let stride = self.stride(raw, vertex_blob)?;
            if stride == 0 || slots.iter().any(|entry| entry.0 == usage_slot) {
                return None;
            }
            slots.push((usage_slot, vertex_blob, stride, usage_offset));
        }
        let elements = self.layout_memo[layout_blob].as_ref()?.as_ref()?;
        let mut descriptors: Vec<MeshElement> = Vec::with_capacity(elements.len());
        let mut uv_channels = 0u32;
        for element in elements {
            let code = match element.semantic {
                Some(code) => code,
                None => continue,
            };
            if code == 2 {
                if !(0..=4).contains(&element.semantic_index) {
                    continue;
                }
                uv_channels |= 1 << element.semantic_index;
            }
            let &(_, vertex_blob, stride, usage_offset) = slots.iter().find(|entry| entry.0 as i64 == element.slot as i64)?;
            let base = 16 + usage_offset as i64 + vertex_offset as i64 * stride as i64 + element.offset as i64;
            descriptors.push(MeshElement { semantic: code, semantic_index: element.semantic_index as i32, format: element.format,
                                           stride, base, buffer_offset: self.blobs[vertex_blob].offset as u64,
                                           buffer_length: self.blobs[vertex_blob].length as u64 });
        }
        if descriptors.len() > 64 {
            return None;
        }
        let mut uv_affine = [0f64; 20];
        for (target, value) in uv_affine.iter_mut().zip(uv.iter()) {
            *target = *value as f64;
        }
        let params = MeshParams { index_offset: first as u64, index_count: index_count as u64, index_width,
                                  flags: FLAG_STATIC_CLEAN, scale, translate, bone: self.world[bone as usize],
                                  instance: *instance, uv_affine };
        let capacity = mesh::HEADER_SIZE + vertex_count as usize * (24 + 8 * uv_channels.count_ones() as usize)
            + index_count as usize * 4;
        let mut data = vec![0u8; capacity];
        if mesh::mesh_geometry(raw, &params, &descriptors, &mut data).is_err() {
            return None;
        }
        let out = &data[..];
        let index_width_out = le_u32(out, 24) as usize;
        if le_u32(out, 0) != MESH_MAGIC || !(index_width_out == 2 || index_width_out == 4) {
            return None;
        }
        let mut shape = Shape { data: Vec::new(), vertex_count: le_u32(out, 4) as usize,
                                index_count: le_u32(out, 8) as usize,
                            source_triangles: le_u32(out, 12), missing_normal: le_u32(out, 16) & 1 != 0,
                            uv_mask: le_u32(out, 20) & 31, index_width: index_width_out,
                            minimum: [le_f32(out, 32), le_f32(out, 36), le_f32(out, 40)],
                            maximum: [le_f32(out, 44), le_f32(out, 48), le_f32(out, 52)],
                            index_min: le_u32(out, 56), index_max: le_u32(out, 60) };
        let used = mesh::HEADER_SIZE + shape.vertex_count * (24 + 8 * shape.uv_mask.count_ones() as usize)
            + shape.index_count * shape.index_width;
        if used > capacity {
            return None;
        }
        data.truncate(used);
        shape.data = data;
        Some(shape)
    }
}

impl Session {
    /// _Writer._store と同じ（4 バイトの境目・大きさの確かめ・bufferView と accessor の記録）。accessor の番号を返す。
    /// BIN の中身は写さない（メッシュの出力を区切りとして持ち、GLB を書くときに並べる）。
    fn store(&mut self, size: usize, count: usize, kind: u64, component: u64, target: u64, bounds: Option<(u64, &[f64])>)
             -> Option<u64> {
        let size = size as u64;
        if count == 0 || size == 0 || size > self.limit {
            return None;
        }
        self.bin_len = (self.bin_len + 3) & !3;
        let offset = self.bin_len as u64;
        if offset + size > self.limit {
            return None;
        }
        self.bin_len += size as usize;
        let (bounds_kind, width, start) = match bounds {
            Some((bounds_kind, values)) => {
                let start = self.floats.len() as u64;
                self.floats.extend_from_slice(values);
                (bounds_kind, (values.len() / 2) as u64, start)
            }
            None => (0, 0, 0),
        };
        let index = (self.accessors.len() / 9) as u64;
        self.accessors.extend_from_slice(&[offset, size, target, component, count as u64, kind, bounds_kind, width, start]);
        Some(index)
    }

    fn instance<'a>(&mut self, model_index: usize, raw: &'a [u8], head: &'a [u8], matrix: &[f64; 16], picks: &[u32])
                    -> Option<i64> {
        let mut inst = convert_select::parse(head)?;
        if !inst.meshes.is_empty() {
            return None;
        }
        let part_name = convert_select::part_type_name(inst.part_type_raw)?;
        let filename: &'a str = inst.filename;
        let basename = convert_select::posix_stem(filename);
        self.instance_inner(model_index, raw, &mut inst, matrix, picks, part_name, basename)
    }

    #[allow(clippy::too_many_arguments)]
    fn instance_inner<'a>(&mut self, model_index: usize, raw: &'a [u8], inst: &mut convert_select::Instance<'a>,
                          matrix: &[f64; 16], picks: &[u32], part_name: &str, basename: &str)
                          -> Option<i64> {
        let mut shapes: Vec<Option<Shape>> = Vec::with_capacity(picks.len());
        {
            let model = self.models.get_mut(model_index)?;
            if model.raw_len != raw.len() {
                return None;
            }
            let mut meshes: Vec<MeshIn<'a>> = Vec::with_capacity(picks.len());
            for &pick in picks {
                let blob = pick as usize;
                if blob >= model.blobs.len() {
                    return None;
                }
                let shape = model.geometry(raw, blob, matrix)?;
                let name: &'a str = match model.blobs[blob].name {
                    Some((start, length)) => core::str::from_utf8(raw.get(start..start + length)?).ok()?,
                    None => "",
                };
                if !name.is_ascii() {
                    return None;
                }
                let head = model.mesh_memo[blob].as_ref()?.as_ref()?;
                let named_bone = model.bone_alias.iter().find(|&&(at, _)| at == blob).map(|&(_, bone)| bone)
                    .unwrap_or(head.bone as i32);
                let bone_name: &'a str = match model.bone_names.get(named_bone as usize) {
                    Some(&(start, length)) if named_bone >= 0 => core::str::from_utf8(raw.get(start..start + length)?).ok()?,
                    _ => "",
                };
                if !bone_name.is_ascii() {
                    return None;
                }
                meshes.push(MeshIn { offset: model.blobs[blob].offset as u32, bone: head.bone as i32, bone_name,
                                     lod: head.lod as u32,
                                     bucket: head.bucket as u32, order: head.order as u32, skin: head.skin as u32,
                                     morph: head.morph, groups: head.groups.clone(), name,
                                     missing_normal: shape.missing_normal, uv_mask: shape.uv_mask as u8,
                                     vertex_count: shape.vertex_count as u32, source_triangles: shape.source_triangles,
                                     index_count: shape.index_count as u32, max_y: shape.maximum[1] as f64 });
                shapes.push(Some(shape));
            }
            inst.meshes = meshes;
        }
        let parts = convert_select::process_parts(inst)?;
        if parts.spans.len() != shapes.len() {
            return None;
        }
        let wheel_style = part_name == "WheelStyle";
        let mut represented = 0i64;
        for (index, span) in parts.spans.iter().enumerate() {
            let (extras_start, extras_end) = match span {
                Some(span) => *span,
                None => continue,
            };
            let shape = shapes[index].take()?;
            let n = shape.vertex_count;
            // _Writer.append_native の確かめ
            if n == 0 || shape.index_count == 0 || shape.index_count % 3 != 0 || shape.index_max as usize >= n
                || shape.index_width != if n < 65536 { 2 } else { 4 } {
                return None;
            }
            // _Writer._add_mesh の名前（原本の ModelBin の名前 :: Mesh の名前）
            let mesh_name = inst.meshes[index].name;
            if basename.is_empty() || mesh_name.is_empty() {
                return None;
            }
            // 区切り（メッシュの出力）の中身は 4 バイトの倍数の並びなので、境目の詰めは区切りの前にだけ入る
            let chunk_start = (self.bin_len + 3) & !3;
            let bounds = [shape.minimum[0] as f64, shape.minimum[1] as f64, shape.minimum[2] as f64,
                          shape.maximum[0] as f64, shape.maximum[1] as f64, shape.maximum[2] as f64];
            let mut primitives = Vec::with_capacity(160);
            primitives.extend_from_slice(b"[{\"attributes\":{\"POSITION\":");
            write_int(&mut primitives, self.store(n * 12, n, KIND_VEC3, FLOAT, ARRAY_BUFFER, Some((2, &bounds)))? as i64);
            primitives.extend_from_slice(b",\"NORMAL\":");
            write_int(&mut primitives, self.store(n * 12, n, KIND_VEC3, FLOAT, ARRAY_BUFFER, None)? as i64);
            for channel in 0..5u32 {
                if shape.uv_mask & (1 << channel) == 0 {
                    continue;
                }
                primitives.extend_from_slice(b",\"TEXCOORD_");
                write_int(&mut primitives, channel as i64);
                primitives.extend_from_slice(b"\":");
                write_int(&mut primitives, self.store(n * 8, n, KIND_VEC2, FLOAT, ARRAY_BUFFER, None)? as i64);
            }
            let index_bounds = [shape.index_min as f64, shape.index_max as f64];
            let component = if shape.index_width == 2 { UNSIGNED_SHORT } else { UNSIGNED_INT };
            let accessor = self.store(shape.index_count * shape.index_width, shape.index_count, KIND_SCALAR, component,
                                      ELEMENT_ARRAY_BUFFER, Some((1, &index_bounds)))?;
            if self.bin_len - chunk_start != shape.data.len() - mesh::HEADER_SIZE {
                return None;
            }
            primitives.extend_from_slice(b"},\"indices\":");
            write_int(&mut primitives, accessor as i64);
            primitives.extend_from_slice(b",\"mode\":4}]");
            let mut name = Vec::with_capacity(basename.len() + mesh_name.len() + 8);
            let mut label = String::with_capacity(basename.len() + mesh_name.len() + 4);
            label.push_str(basename);
            label.push_str(" :: ");
            label.push_str(mesh_name);
            write_string(&mut name, &label);
            self.rows.push(Row { name, primitives, extras: parts.text[extras_start..extras_end].to_vec(), wheel_style });
            self.chunks.push(shape.data);
            represented += 1;
        }
        for (name, value) in &parts.counts.0 {
            self.counts.add(name, *value);
        }
        if !parts.skipped.is_empty() {
            if !self.skipped.is_empty() {
                self.skipped.push(b',');
            }
            self.skipped.extend_from_slice(&parts.skipped);
        }
        Some(represented | ((parts.skipped_count as i64) << 32))
    }

    /// 数え上げと、除いた Mesh の記録（JSON）。
    fn report(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(self.skipped.len() + 1024);
        out.extend_from_slice(b"{\"counts\":{");
        for (index, (name, value)) in self.counts.0.iter().enumerate() {
            convert_select::put_int(&mut out, name, *value, index == 0);
        }
        out.extend_from_slice(b"},\"skipped\":[");
        out.extend_from_slice(&self.skipped);
        out.extend_from_slice(b"]}");
        out
    }

    /// 文書の JSON を組み立てて覚え、GLB の全体の長さを返す（_Writer.pack と同じ並び）。
    /// feow：0 は足さない。1・2 は、ホイールの Mesh の記録に標準の 4 輪かどうか（偽・真）を足す。
    fn pack(&mut self, head: &[u8], generator_len: usize, feow: i32, limit: u64) -> Option<usize> {
        if self.rows.is_empty() || !(0..=2).contains(&feow) {
            return None;
        }
        self.bin_len = (self.bin_len + 3) & !3;
        let mut text_len = 64;
        for row in &self.rows {
            text_len += 2 * row.name.len() + row.primitives.len() + row.extras.len() + 64;
        }
        let mut text = Vec::with_capacity(text_len);
        text.push(b'[');
        text.extend_from_slice(KINDS);
        text.extend_from_slice(b",[");
        for (index, row) in self.rows.iter().enumerate() {
            if index > 0 {
                text.push(b',');
            }
            text.push(b'[');
            text.extend_from_slice(&row.name);
            text.push(b',');
            text.extend_from_slice(&row.name);
            text.push(b',');
            text.extend_from_slice(&row.primitives);
            text.push(b',');
            if feow != 0 && row.wheel_style {
                // 辞書に後から足した鍵は最後に並ぶ
                text.extend_from_slice(&row.extras[..row.extras.len() - 1]);
                text.extend_from_slice(b",\"lo4fh6_feow_standard_four_corner_eligible\":");
                text.extend_from_slice(if feow == 2 { b"true" } else { b"false" });
                text.push(b'}');
            } else {
                text.extend_from_slice(&row.extras);
            }
            text.push(b']');
        }
        text.extend_from_slice(b"]]");
        let node_count = self.rows.len();
        let mut words = Vec::with_capacity(4 + self.accessors.len() + node_count);
        words.extend_from_slice(&[convert_glb::LAYOUT, self.bin_len as u64, (self.accessors.len() / 9) as u64,
                                  node_count as u64]);
        words.extend_from_slice(&self.accessors);
        for index in 0..node_count {
            words.push(index as u64);
        }
        let json = convert_glb::document(&words, &self.floats, &text, head, generator_len)?;
        if json.len() as u64 + self.bin_len as u64 + 28 > limit {
            return None;
        }
        let total = 28 + json.len() + self.bin_len;
        self.json = json;
        Some(total)
    }
}

unsafe fn bytes<'a>(data: *const u8, len: usize) -> Option<&'a [u8]> {
    if len == 0 {
        return Some(&[]);
    }
    if data.is_null() {
        return None;
    }
    Some(core::slice::from_raw_parts(data, len))
}

/// 変換の場を作る。limit は GLB の大きさの上限（バイト）。
#[no_mangle]
pub extern "C" fn lo4_stock_new(limit: u64) -> *mut Session {
    Box::into_raw(Box::new(Session { limit, failed: false, models: Vec::new(), chunks: Vec::new(), bin_len: 0,
                                     accessors: Vec::new(), floats: Vec::new(), rows: Vec::new(),
                                     counts: Counts(Vec::with_capacity(48)), skipped: Vec::new(),
                                     json: Vec::new() }))
}

/// 変換の場を捨てる。
///
/// # Safety
/// session は lo4_stock_new が返した物で、まだ捨てていないこと（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_free(session: *mut Session) {
    if !session.is_null() {
        drop(Box::from_raw(session));
    }
}

/// ModelBin 1 つを覚える（塊の一覧と、骨の世界の行列）。戻り値は ModelBin の番号。束の形が違えば -1。
///
/// # Safety
/// session は生きている場、raw は len バイト、world は bone_count × 16 個の f64 の領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_model(session: *mut Session, raw: *const u8, len: usize, world: *const f64,
                                         bone_count: usize) -> i64 {
    if session.is_null() || raw.is_null() || (world.is_null() && bone_count != 0) {
        return -1;
    }
    let session = &mut *session;
    let raw = core::slice::from_raw_parts(raw, len);
    let parsed = match parse_bundle(raw) {
        Some(parsed) => parsed,
        None => return -1,
    };
    let base = raw.as_ptr() as usize;
    let mut blobs = Vec::with_capacity(parsed.len());
    let (mut index_buffers, mut vertex_buffers, mut layouts) = (Vec::new(), Vec::new(), Vec::new());
    for (index, blob) in parsed.iter().enumerate() {
        match &blob.tag {
            b"IndB" => index_buffers.push(index),
            b"VerB" => vertex_buffers.push(index),
            b"VLay" => layouts.push(index),
            _ => {}
        }
        blobs.push(BlobLite { tag: blob.tag, major: blob.major, minor: blob.minor, offset: blob.offset as usize,
                              length: blob.length as usize, meta_id: blob.meta_id,
                              name: blob.name.map(|name| (name.as_ptr() as usize - base, name.len())) });
    }
    let mut matrices = Vec::with_capacity(bone_count);
    if bone_count != 0 {
        let values = core::slice::from_raw_parts(world, bone_count * 16);
        for chunk in values.chunks_exact(16) {
            let mut matrix = [0f64; 16];
            matrix.copy_from_slice(chunk);
            matrices.push(matrix);
        }
    }
    // 骨の名前（Python の read_bones と同じ骨格の塊。骨格の塊が 1 つでない・読めない・骨の数が世界の行列と合わない
    // ModelBin は扱わない：Python の処理が同じ確かめをする）
    let skels: Vec<&BlobLite> = blobs.iter().filter(|blob| &blob.tag == b"Skel").collect();
    if skels.len() != 1 || skels[0].major != 1 {
        return -1;
    }
    let skel = skels[0];
    let bone_names = match skeleton_name_spans(&raw[skel.offset..skel.offset + skel.length]) {
        Some(spans) if spans.len() == bone_count => {
            spans.into_iter().map(|(start, length)| (skel.offset + start, length)).collect::<Vec<_>>()
        }
        _ => return -1,
    };
    let count = blobs.len();
    let mut mesh_memo = Vec::with_capacity(count);
    let mut layout_memo = Vec::with_capacity(count);
    for _ in 0..count {
        mesh_memo.push(None);
        layout_memo.push(None);
    }
    session.models.push(Model { raw_len: len, blobs, index_buffers, vertex_buffers, layouts, world: matrices, bone_names,
                                bone_alias: Vec::new(), mesh_memo, stride_memo: vec![None; count], layout_memo });
    session.models.len() as i64 - 1
}

/// 覚えた ModelBin の塊 blob の、記録の骨の名前に使う骨の番号を bone にする（2026-12-08）。戻り値は 0、扱えなければ -1。
///
/// # Safety
/// session は lo4_stock_new が返した生きている場（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_bone_alias(session: *mut Session, model: usize, blob: usize, bone: i32) -> i64 {
    if session.is_null() {
        return -1;
    }
    let session = &mut *session;
    let model = match session.models.get_mut(model) {
        Some(model) => model,
        None => return -1,
    };
    if blob >= model.blobs.len() || bone < 0 || bone as usize >= model.bone_names.len() {
        return -1;
    }
    model.bone_alias.retain(|&(at, _)| at != blob);
    model.bone_alias.push((blob, bone));
    0
}

/// 置き場所 1 つ分。head は convert_select.rs の入力（Mesh の数は 0）、matrix は置き場所の行列（16 個）、picks は
/// 描く Mesh の塊の番号（描く順）。戻り値は「書いた Mesh の数 ＋ 除いた Mesh の数 × 2^32」。扱えなければ -1
/// （場は使えなくなる）。
///
/// # Safety
/// session は生きている場、raw は len バイト（lo4_stock_model に渡した物と同じ中身）、head は head_len バイト、
/// matrix は 16 個の f64、picks は pick_count 個の u32 の領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_instance(session: *mut Session, model: usize, raw: *const u8, len: usize,
                                            head: *const u8, head_len: usize, matrix: *const f64, picks: *const u32,
                                            pick_count: usize) -> i64 {
    if session.is_null() || raw.is_null() || matrix.is_null() || (picks.is_null() && pick_count != 0) {
        return -1;
    }
    let session = &mut *session;
    if session.failed {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    let head = match bytes(head, head_len) {
        Some(head) => head,
        None => return -1,
    };
    let mut instance = [0f64; 16];
    instance.copy_from_slice(core::slice::from_raw_parts(matrix, 16));
    let picks = if pick_count == 0 { &[][..] } else { core::slice::from_raw_parts(picks, pick_count) };
    match session.instance(model, raw, head, &instance, picks) {
        Some(value) => value,
        None => {
            session.failed = true;
            -1
        }
    }
}

/// 数え上げと、除いた Mesh の記録（JSON）を out に写す（戻り値は copy_out と同じ）。
///
/// # Safety
/// session は生きている場、out は cap バイトの領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_report(session: *const Session, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if session.is_null() || (*session).failed {
        return -1;
    }
    crate::glb::copy_out(&(*session).report(), out, cap, needed)
}

/// GLB を組み立てる用意をして、全体の長さを返す。head は作り手の名前（JSON の文字列）と場面の extras（JSON）を
/// 続けた物。limit は GLB の大きさの上限。扱えない・上限を超えるなら -1（何度でも呼べる。場は使えるまま）。
///
/// # Safety
/// session は生きている場、head は head_len バイト。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_pack(session: *mut Session, head: *const u8, head_len: usize, generator_len: usize,
                                        feow: i32, limit: u64) -> i64 {
    if session.is_null() || (*session).failed {
        return -1;
    }
    let head = match bytes(head, head_len) {
        Some(head) => head,
        None => return -1,
    };
    (*session).json.clear();
    match (*session).pack(head, generator_len, feow, limit) {
        Some(total) => total as i64,
        None => -1,
    }
}

/// 直前の lo4_stock_pack の GLB を out に書く（戻り値は書いた長さ。cap が足りなければ -3）。
///
/// # Safety
/// session は生きている場、out は cap バイトの領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_stock_take(session: *const Session, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if session.is_null() || (*session).failed || (*session).json.is_empty() {
        return -1;
    }
    let session = &*session;
    let json = &session.json;
    let bin_len = session.bin_len;
    if bin_len % 4 != 0 {
        return -1;
    }
    let total = 28 + json.len() + bin_len;
    if !needed.is_null() {
        *needed = total;
    }
    if total > cap || out.is_null() || total > u32::MAX as usize {
        return -3;
    }
    let out = core::slice::from_raw_parts_mut(out, total);
    out[0..4].copy_from_slice(b"glTF");
    out[4..8].copy_from_slice(&2u32.to_le_bytes());
    out[8..12].copy_from_slice(&(total as u32).to_le_bytes());
    out[12..16].copy_from_slice(&(json.len() as u32).to_le_bytes());
    out[16..20].copy_from_slice(b"JSON");
    out[20..20 + json.len()].copy_from_slice(json);
    let at = 20 + json.len();
    out[at..at + 4].copy_from_slice(&(bin_len as u32).to_le_bytes());
    out[at + 4..at + 8].copy_from_slice(b"BIN\0");
    // 区切りを、記録したときと同じ並び（区切りの前を 4 バイトの境目まで 0 で詰める）で書く
    let body = &mut out[at + 8..];
    let mut position = 0usize;
    for chunk in &session.chunks {
        let data = &chunk[mesh::HEADER_SIZE..];
        let start = (position + 3) & !3;
        if start + data.len() > body.len() {
            return -1;
        }
        body[position..start].fill(0);
        body[start..start + data.len()].copy_from_slice(data);
        position = start + data.len();
    }
    if (position + 3) & !3 != body.len() {
        return -1;
    }
    body[position..].fill(0);
    total as i64
}
