//! 車体の変換の「車の読みと解読」（2026-11-23）。ModelBin（burG の束）1 つの、塊の一覧・全部の Mesh の見出し・骨の
//! 姿勢（骨ごとの局所の行列と、親をたどった世界の行列）を 1 回で読む。
//!
//! 読み方は independent_chassis の modelbin_geometry_decoder（parse_bundle・_metadata・mesh_decode）と
//! source_skeleton_pose（read_bones・world_bone_matrices）と同じ。束の形が違うときは -1（Python は今までの処理で
//! 同じエラーを出す）。Mesh・骨は 1 つずつ「読めた／読めない」を書き、読めない物は Python が今までの処理で読み直す。
//!
//! 出力（little endian）：
//! - 見出し：b"LMSC"・版 u32（1）・塊の数 u32・Mesh の記録の数 u32・骨の状態 u32（0 骨なし、1 読めた、2 読めない）・
//!   骨の数 u32
//! - 塊ごと：名前 4 バイト（読む向きに直した物）・major u8・minor u8・0 u16・位置 u32・長さ u32・Id i64（無ければ -1）・
//!   名前の長さ i32（無ければ -1）・名前のバイト列（latin-1 のまま）
//! - Mesh の記録ごと：塊の番号 u32・状態 u32（0 読めた、1 読めない）・記録の長さ u32・記録（状態 0 のときだけ）
//!   記録：組の数 u32・組（i16 × 4 × 組の数）・骨 i16・段階 u16・bucket u16・順 u8・skin u8・morph u32・damage u8・
//!   index32 u8・topology u16・idx_id i32・idx_off i32・idx_draw i32・vtx_off i32・count i32・prims i32・refcount u32・
//!   参照の数 u32・参照（u32 × 数）・layout i32・使い方の数 u32・使い方（i32 u32 u32 u32 u32 × 数）・mid i32・sid i32・
//!   UV（f32 × 20）・scale（f32 × 4）・translate（f32 × 4）
//! - 骨（状態 1 のとき）：骨ごとに 名前の長さ u32・名前・parent i16・first i16・next i16・0 u16・局所（f64 × 16）・
//!   世界（f64 × 16）

use std::vec::Vec;

struct Reader<'a> {
    data: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
    fn new(data: &'a [u8]) -> Self {
        Reader { data, pos: 0 }
    }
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
    /// Read.count と同じ（0 以上 max 以下の i32）
    fn count(&mut self, max: i32) -> Option<u32> {
        let n = self.i32()?;
        if n < 0 || n > max {
            return None;
        }
        Some(n as u32)
    }
    /// Read.text と同じ（0〜8192 の長さの i32 と、そのバイト列）
    fn text(&mut self) -> Option<&'a [u8]> {
        let n = self.i32()?;
        if !(0..=8192).contains(&n) {
            return None;
        }
        self.take(n as usize)
    }
}

fn put_u32(out: &mut Vec<u8>, v: u32) {
    out.extend_from_slice(&v.to_le_bytes());
}

fn put_i32(out: &mut Vec<u8>, v: i32) {
    out.extend_from_slice(&v.to_le_bytes());
}

pub(crate) struct BlobInfo<'a> {
    pub(crate) tag: [u8; 4],
    pub(crate) major: u8,
    pub(crate) minor: u8,
    pub(crate) offset: u32,
    pub(crate) length: u32,
    pub(crate) meta_id: Option<u32>,
    pub(crate) name: Option<&'a [u8]>,
}

/// parse_bundle と _metadata と同じ。形が違えば None。
pub(crate) fn parse_bundle(raw: &[u8]) -> Option<Vec<BlobInfo<'_>>> {
    if raw.len() < 20 || &raw[..4] != b"burG" {
        return None;
    }
    let (maj, minr) = (raw[4], raw[5]);
    if (maj, minr) < (1, 1) {
        return None;
    }
    let le32 = |at: usize| -> u32 { u32::from_le_bytes([raw[at], raw[at + 1], raw[at + 2], raw[at + 3]]) };
    let header_bytes = le32(8) as u64;
    let total = le32(12) as u64;
    let nb = le32(16) as u64;
    if total != raw.len() as u64 || nb > 65535 || (20 + 24 * nb > header_bytes && header_bytes > total) {
        return None;
    }
    if !(20 + 24 * nb <= header_bytes && header_bytes <= total) {
        return None;
    }
    let header_end = header_bytes as usize;
    let mut blobs = Vec::with_capacity(nb as usize);
    for i in 0..nb as usize {
        let at = 20 + i * 24;
        let tag = [raw[at + 3], raw[at + 2], raw[at + 1], raw[at]];
        let major = raw[at + 4];
        let minor = raw[at + 5];
        let nmeta = u16::from_le_bytes([raw[at + 6], raw[at + 7]]) as usize;
        let moff = le32(at + 8) as usize;
        let doff = le32(at + 12) as u64;
        let clen = le32(at + 16) as u64;
        let ulen = le32(at + 20) as u64;
        if doff < header_bytes || doff + clen.max(ulen) > total {
            return None;
        }
        // _metadata
        let mut meta_id = None;
        let mut name: Option<&[u8]> = None;
        for j in 0..nmeta {
            let position = moff.checked_add(8 * j)?;
            if position + 8 > header_end {
                return None;
            }
            let mtag = [raw[position + 3], raw[position + 2], raw[position + 1], raw[position]];
            let flags = u16::from_le_bytes([raw[position + 4], raw[position + 5]]) as usize;
            let rel = u16::from_le_bytes([raw[position + 6], raw[position + 7]]) as usize;
            let data_len = flags >> 4;
            let value_pos = position + rel;
            if value_pos + data_len > header_end {
                return None;
            }
            let value = &raw[value_pos..value_pos + data_len];
            if &mtag == b"Id  " {
                if data_len < 4 {
                    return None;
                }
                meta_id = Some(u32::from_le_bytes([value[0], value[1], value[2], value[3]]));
            } else if &mtag == b"Name" {
                let mut r = Reader::new(value);
                name = Some(match r.text() {
                    Some(text) => text,
                    None => value,
                });
            }
        }
        if ulen != 0 && ulen != clen {
            return None;
        }
        blobs.push(BlobInfo { tag, major, minor, offset: doff as u32, length: clen.max(ulen) as u32, meta_id, name });
    }
    Some(blobs)
}

/// mesh_decode と同じ読みと確かめ。読めれば記録を out に足して true。
pub(crate) fn mesh_record(data: &[u8], v13: bool, out: &mut Vec<u8>) -> bool {
    fn inner(data: &[u8], v13: bool, out: &mut Vec<u8>) -> Option<()> {
        let mut r = Reader::new(data);
        let groups = if v13 { r.count(1024)? } else { 1 };
        if groups < 1 {
            return None;
        }
        put_u32(out, groups);
        for _ in 0..groups * 4 {
            out.extend_from_slice(&r.i16()?.to_le_bytes());
        }
        let bone = r.i16()?;
        let lod = r.u16()?;
        r.take(2)?;
        let bucket = r.u16()?;
        let order = r.u8()?;
        let skin = r.u8()?;
        let morph = r.u32()?;
        let damage = r.u8()?;
        let index32 = r.u8()?;
        let topo = r.u16()?;
        if damage > 1 {
            return None;
        }
        let mut six = [0i32; 6];
        for value in six.iter_mut() {
            *value = r.i32()?;
        }
        r.f32()?;
        let refcount = r.u32()?;
        let nref = r.count(8_000_000)?;
        out.extend_from_slice(&bone.to_le_bytes());
        out.extend_from_slice(&lod.to_le_bytes());
        out.extend_from_slice(&bucket.to_le_bytes());
        out.push(order);
        out.push(skin);
        put_u32(out, morph);
        out.push(damage);
        out.push(index32);
        out.extend_from_slice(&topo.to_le_bytes());
        for value in six {
            put_i32(out, value);
        }
        put_u32(out, refcount);
        put_u32(out, nref);
        out.extend_from_slice(r.take(4 * nref as usize)?);
        let layout = r.i32()?;
        let nuse = r.count(64)?;
        put_i32(out, layout);
        put_u32(out, nuse);
        out.extend_from_slice(r.take(20 * nuse as usize)?);
        let mid = r.i32()?;
        let sid = r.i32()?;
        put_i32(out, mid);
        put_i32(out, sid);
        let ncb = r.count(1024)?;
        r.take(4 * ncb as usize)?;
        r.u32()?; // 元データのメッシュの番号
        out.extend_from_slice(r.take(4 * 28)?); // UV 20・scale 4・translate 4
        if r.pos != data.len() {
            return None;
        }
        let (idx_off, idx_draw, count) = (six[1], six[2], six[4]);
        if count < 0 || count > 20_000_000 || idx_draw < 0 || idx_off < 0 {
            return None;
        }
        if count > 0 && (index32 > 1 || topo != 4) {
            return None;
        }
        Some(())
    }
    let start = out.len();
    if inner(data, v13, out).is_some() {
        true
    } else {
        out.truncate(start);
        false
    }
}

/// 骨格の塊の骨の名前の、塊の中の位置と長さ（read_bones と同じ読み方。2026-12-07、開く部品の骨の名前を GLB の
/// 記録に足すため）。読めなければ None。
pub(crate) fn skeleton_name_spans(data: &[u8]) -> Option<Vec<(usize, usize)>> {
    let mut r = Reader::new(data);
    let count = r.u16()? as usize;
    if !(1..=32767).contains(&count) {
        return None;
    }
    let mut spans = Vec::with_capacity(count);
    for _ in 0..count {
        let name = r.text()?;
        if name.is_empty() {
            return None;
        }
        spans.push((r.pos - name.len(), name.len()));
        r.take(6 + 64)?;
    }
    Some(spans)
}

/// read_bones と world_bone_matrices と同じ。読めなければ None。
fn bones_record(data: &[u8], out: &mut Vec<u8>) -> Option<u32> {
    let mut r = Reader::new(data);
    let count = r.u16()? as usize;
    if !(1..=32767).contains(&count) {
        return None;
    }
    let mut names = Vec::with_capacity(count);
    let mut links = Vec::with_capacity(count);
    let mut locals: Vec<[f64; 16]> = Vec::with_capacity(count);
    for _ in 0..count {
        let name = r.text()?;
        let (parent, first, next) = (r.i16()?, r.i16()?, r.i16()?);
        let mut local = [0f64; 16];
        for value in local.iter_mut() {
            *value = r.f32()? as f64;
            if !value.is_finite() {
                return None;
            }
        }
        if name.is_empty() {
            return None;
        }
        names.push(name);
        links.push((parent, first, next));
        locals.push(local);
    }
    if r.pos < data.len() {
        if data.len() - r.pos < 4 {
            return None;
        }
        let length = r.u32()? as usize;
        if length > data.len() - r.pos {
            return None;
        }
        r.take(length)?;
        if r.pos < data.len() && data[r.pos..].iter().any(|&b| b != 0) {
            return None;
        }
    }
    // world_bone_matrices（world[i] = local[i] @ world[parent]）
    let mut world: Vec<Option<[f64; 16]>> = vec![None; count];
    let mut states = vec![0u8; count];
    for first in 0..count {
        if states[first] == 2 {
            continue;
        }
        let mut chain = Vec::new();
        let mut idx = first as i64;
        while idx != -1 && states.get(idx as usize).copied() != Some(2) {
            if idx < 0 || idx as usize >= count {
                return None;
            }
            if states[idx as usize] == 1 {
                return None;
            }
            states[idx as usize] = 1;
            chain.push(idx as usize);
            idx = links[idx as usize].0 as i64;
        }
        for &i in chain.iter().rev() {
            let local = &locals[i];
            let parent = links[i].0;
            world[i] = Some(if parent == -1 {
                *local
            } else {
                let p = world[parent as usize]?;
                let mut m = [0f64; 16];
                for row in 0..4 {
                    for col in 0..4 {
                        let mut s = 0f64;
                        for k in 0..4 {
                            s += local[row * 4 + k] * p[k * 4 + col];
                        }
                        m[row * 4 + col] = s;
                    }
                }
                m
            });
            states[i] = 2;
        }
    }
    for i in 0..count {
        put_u32(out, names[i].len() as u32);
        out.extend_from_slice(names[i]);
        let (parent, first, next) = links[i];
        out.extend_from_slice(&parent.to_le_bytes());
        out.extend_from_slice(&first.to_le_bytes());
        out.extend_from_slice(&next.to_le_bytes());
        out.extend_from_slice(&0u16.to_le_bytes());
        for value in locals[i] {
            out.extend_from_slice(&value.to_le_bytes());
        }
        for value in world[i]? {
            out.extend_from_slice(&value.to_le_bytes());
        }
    }
    Some(count as u32)
}

/// ModelBin 1 つを読む（上の出力の形）。戻り値は copy_out と同じ（-1 は束の形が違う）。
///
/// # Safety
/// raw は len バイト、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_modelbin_scan(raw: *const u8, len: usize, out: *mut u8, cap: usize,
                                           needed: *mut usize) -> i64 {
    if raw.is_null() {
        return -1;
    }
    let raw = core::slice::from_raw_parts(raw, len);
    let blobs = match parse_bundle(raw) {
        Some(blobs) => blobs,
        None => return -1,
    };
    let mut text = Vec::with_capacity(64 + blobs.len() * 48);
    text.extend_from_slice(b"LMSC");
    put_u32(&mut text, 1);
    put_u32(&mut text, blobs.len() as u32);
    let mesh_count_at = text.len();
    put_u32(&mut text, 0);
    let bone_state_at = text.len();
    put_u32(&mut text, 0);
    put_u32(&mut text, 0);
    for blob in &blobs {
        text.extend_from_slice(&blob.tag);
        text.push(blob.major);
        text.push(blob.minor);
        text.extend_from_slice(&0u16.to_le_bytes());
        put_u32(&mut text, blob.offset);
        put_u32(&mut text, blob.length);
        text.extend_from_slice(&blob.meta_id.map(|v| v as i64).unwrap_or(-1).to_le_bytes());
        match blob.name {
            Some(name) => {
                put_i32(&mut text, name.len() as i32);
                text.extend_from_slice(name);
            }
            None => put_i32(&mut text, -1),
        }
    }
    let mut meshes = 0u32;
    for (index, blob) in blobs.iter().enumerate() {
        if &blob.tag != b"Mesh" || !(blob.major == 1 && (blob.minor == 12 || blob.minor == 13)) {
            continue;
        }
        meshes += 1;
        put_u32(&mut text, index as u32);
        let status_at = text.len();
        put_u32(&mut text, 1);
        put_u32(&mut text, 0);
        let body_at = text.len();
        let data = &raw[blob.offset as usize..(blob.offset + blob.length) as usize];
        if mesh_record(data, blob.minor == 13, &mut text) {
            let body_len = (text.len() - body_at) as u32;
            text[status_at..status_at + 4].copy_from_slice(&0u32.to_le_bytes());
            text[status_at + 4..status_at + 8].copy_from_slice(&body_len.to_le_bytes());
        }
    }
    text[mesh_count_at..mesh_count_at + 4].copy_from_slice(&meshes.to_le_bytes());
    let skels: Vec<&BlobInfo> = blobs.iter().filter(|b| &b.tag == b"Skel").collect();
    if skels.len() == 1 {
        let skel = skels[0];
        let mut state = 2u32;
        let mut count = 0u32;
        if skel.major == 1 {
            let data = &raw[skel.offset as usize..(skel.offset + skel.length) as usize];
            let start = text.len();
            match bones_record(data, &mut text) {
                Some(n) => {
                    state = 1;
                    count = n;
                }
                None => text.truncate(start),
            }
        }
        text[bone_state_at..bone_state_at + 4].copy_from_slice(&state.to_le_bytes());
        text[bone_state_at + 4..bone_state_at + 8].copy_from_slice(&count.to_le_bytes());
    }
    crate::glb::copy_out(&text, out, cap, needed)
}
