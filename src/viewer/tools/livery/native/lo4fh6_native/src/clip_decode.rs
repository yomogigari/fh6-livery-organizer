//! 車の動きの記録（carclips_<ID>.clipd）の、圧縮した骨の動きの塊の展開（部品の版 17、2026-12-07）。
//!
//! tools/livery/clip_pose_decode.py の decode_clip と同じ形だけを扱う（形式の版 10・型 12、回転は w を落とした
//! 可変のビット幅、位置・大きさは可変のビット幅、区切りは 1 つ以上、外のデータベース・間引いた標本なし）。
//! 計算は 32 ビットの小数で、展開の決まった順（区切りの範囲 → 塊の範囲 → w を戻す → 長さ 1 に直す）に行う。
//! 掛けて足すのは融合積和を使わず、掛けてから足す。
//!
//! 出力：見出し 16 バイト（骨の数 u32・標本の数 u32・標本の速さ f32・0 u32）の後に、標本ごと・骨ごとの
//! 10 個の f32（回転 x・y・z・w、位置 x・y・z、大きさ x・y・z）。扱えない・壊れている塊は -1（Python の処理が
//! 理由の文言付きで例外を出す）。

use std::vec::Vec;

const TAG: u32 = 0xAC11_AC11;
const VERSION: u16 = 10;
const TRACK_TYPE: u8 = 12;
const ROTATION_VARIABLE: u32 = 3;
const VECTOR_VARIABLE: u32 = 1;
const RAW_BITS: u8 = 31;
const TRANSFORM_AT: usize = 32;
const TRANSFORM_SIZE: usize = 52;
const SEGMENT_SIZE: usize = 16;
const DEFAULT: u8 = 0;
const CONSTANT: u8 = 1;
const ANIMATED: u8 = 2;

fn u8_at(d: &[u8], at: usize) -> Option<u8> {
    d.get(at).copied()
}

fn u16_at(d: &[u8], at: usize) -> Option<u16> {
    let b = d.get(at..at.checked_add(2)?)?;
    Some(u16::from_le_bytes([b[0], b[1]]))
}

fn u32_at(d: &[u8], at: usize) -> Option<u32> {
    let b = d.get(at..at.checked_add(4)?)?;
    Some(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
}

fn f32_at(d: &[u8], at: usize) -> Option<f32> {
    let v = f32::from_bits(u32_at(d, at)?);
    if v.is_finite() {
        Some(v)
    } else {
        None
    }
}

fn fnv1a_32(data: &[u8]) -> u32 {
    let mut h: u32 = 0x811C_9DC5;
    for &b in data {
        h = (h ^ b as u32).wrapping_mul(0x0100_0193);
    }
    h
}

fn align(value: usize, size: usize) -> usize {
    (value + size - 1) / size * size
}

/// 上位のビットから並んだビット列の、bit から n ビット（n ≤ 32）。
fn bits_at(d: &[u8], bit: usize, n: u32) -> Option<u32> {
    let end = bit.checked_add(n as usize)?;
    let first = bit >> 3;
    let last = (end + 7) >> 3;
    if last > d.len() || last - first > 5 {
        return None;
    }
    let mut chunk: u64 = 0;
    for &b in &d[first..last] {
        chunk = (chunk << 8) | b as u64;
    }
    let shift = (last << 3) - end;
    let mask = if n == 32 { 0xFFFF_FFFFu64 } else { (1u64 << n) - 1 };
    Some(((chunk >> shift) & mask) as u32)
}

fn unpack3(d: &[u8], bit: usize, n: u32) -> Option<[f32; 3]> {
    let inv = 1.0f32 / (((1u32 << n) - 1) as f32);
    Some([
        bits_at(d, bit, n)? as f32 * inv,
        bits_at(d, bit + n as usize, n)? as f32 * inv,
        bits_at(d, bit + 2 * n as usize, n)? as f32 * inv,
    ])
}

fn raw3(d: &[u8], bit: usize) -> Option<[f32; 3]> {
    let v = [
        f32::from_bits(bits_at(d, bit, 32)?),
        f32::from_bits(bits_at(d, bit + 32, 32)?),
        f32::from_bits(bits_at(d, bit + 64, 32)?),
    ];
    if v.iter().all(|x| x.is_finite()) {
        Some(v)
    } else {
        None
    }
}

/// w を戻して長さ 1 に直す（1 − x² − y² − z² の順に引き、絶対値の平方根）。
fn quat(x: f32, y: f32, z: f32) -> Option<[f32; 4]> {
    let mut w2 = 1.0f32 - x * x;
    w2 -= y * y;
    w2 -= z * z;
    let w = w2.abs().sqrt();
    let dot = w * w + (z * z + (y * y + x * x));
    let len = dot.sqrt();
    if !(len > 0.0) {
        return None;
    }
    let inv = 1.0f32 / len;
    Some([x * inv, y * inv, z * inv, w * inv])
}

struct Segment {
    pose_bits: usize,
    rotation_bits: usize,
    translation_bits: usize,
    formats: usize,
    ranges: usize,
    animated: usize,
}

/// 位置・大きさの動く骨 1 本（値・生か・使ったビット数）。
fn vector_sample(d: &[u8], anim: &[u8], bit: usize, bits: u8, seg: usize, multiple: bool) -> Option<([f32; 3], bool, usize)> {
    if bits == 0 {
        if !multiple {
            return None;
        }
        let inv = 1.0f32 / 65535.0;
        return Some((
            [u16_at(d, seg)? as f32 * inv, u16_at(d, seg + 2)? as f32 * inv, u16_at(d, seg + 4)? as f32 * inv],
            false,
            0,
        ));
    }
    if bits == RAW_BITS {
        return Some((raw3(anim, bit)?, true, 96));
    }
    if bits > 23 {
        return None;
    }
    let mut v = unpack3(anim, bit, bits as u32)?;
    if multiple {
        let inv = 1.0f32 / 255.0;
        for k in 0..3 {
            let low = u8_at(d, seg + k)? as f32 * inv;
            let wide = u8_at(d, seg + 3 + k)? as f32 * inv;
            v[k] = v[k] * wide + low;
        }
    }
    Some((v, false, 3 * bits as usize))
}

/// 塊を展開して、出力の並び（見出し＋値）を作る。
pub(crate) fn decode(blob: &[u8]) -> Option<Vec<u8>> {
    if blob.len() < TRANSFORM_AT + TRANSFORM_SIZE {
        return None;
    }
    let size = u32_at(blob, 0)? as usize;
    if size > blob.len() || size < TRANSFORM_AT + TRANSFORM_SIZE {
        return None;
    }
    let d = &blob[..size];
    if u32_at(d, 8)? != TAG || fnv1a_32(&d[8..]) != u32_at(d, 4)? {
        return None;
    }
    if u16_at(d, 12)? != VERSION || u8_at(d, 14)? != 0 || u8_at(d, 15)? != TRACK_TYPE {
        return None;
    }
    let tracks = u32_at(d, 16)? as usize;
    let samples = u32_at(d, 20)? as usize;
    let rate = f32_at(d, 24)?;
    let misc = u32_at(d, 28)?;
    let has_scale = misc & 1 != 0;
    let default_scale = ((misc >> 1) & 1) as f32;
    if (misc >> 4) & 15 != ROTATION_VARIABLE || (misc >> 3) & 1 != VECTOR_VARIABLE
        || (has_scale && (misc >> 2) & 1 != VECTOR_VARIABLE) || misc & (1 << 8) != 0 || misc & (1 << 10) != 0 {
        return None;
    }
    if !(1..=4096).contains(&tracks) || !(1..=100_000).contains(&samples) || !(rate > 0.0) {
        return None;
    }
    let b = TRANSFORM_AT;
    let field = |i: usize| u32_at(d, b + 4 * i);
    let segments = field(0)? as usize;
    let variable_count = field(1)? as usize;
    let rotation_count = field(2)? as usize;
    let translation_count = field(3)? as usize;
    let mut scale_count = field(4)? as usize;
    let constant_rotations = field(5)? as usize;
    let constant_translations = field(6)? as usize;
    let mut constant_scales = field(7)? as usize;
    let database_at = field(8)? as i32;
    let segment_headers_at = field(9)? as i32;
    let types_at = field(10)? as i32;
    let constant_at = field(11)? as i32;
    let range_at = field(12)? as i32;
    if !has_scale {
        scale_count = 0;
        constant_scales = 0;
    }
    if segments < 1 || segments > samples || !(database_at == 0 || database_at == -1) {
        return None;
    }
    let offset = |o: i32| -> Option<usize> {
        if o < 0 {
            None
        } else {
            Some(b + o as usize)
        }
    };
    let mut starts = Vec::with_capacity(segments);
    if segments > 1 {
        for i in 0..segments {
            starts.push(u32_at(d, b + TRANSFORM_SIZE + 4 * i)? as usize);
        }
        if starts[0] != 0 || starts.windows(2).any(|w| w[1] <= w[0]) || *starts.last()? >= samples {
            return None;
        }
    } else {
        starts.push(0);
    }
    let multiple = segments > 1;
    let rotation_padded = align(rotation_count, 4);
    if variable_count < rotation_padded + translation_count + scale_count {
        return None;
    }
    let headers = offset(segment_headers_at)?;
    let mut views = Vec::with_capacity(segments);
    for i in 0..segments {
        let at = headers + SEGMENT_SIZE * i;
        let start = offset(u32_at(d, at + 12)? as i32)?;
        let formats = start;
        let ranges = align(formats + variable_count, 2);
        let animated = align(ranges + if multiple { 6 * variable_count } else { 0 }, 4);
        if animated > size {
            return None;
        }
        views.push(Segment {
            pose_bits: u32_at(d, at)? as usize,
            rotation_bits: u32_at(d, at + 4)? as usize,
            translation_bits: u32_at(d, at + 8)? as usize,
            formats,
            ranges,
            animated,
        });
    }
    // 骨の種類（16 本ずつ 32 ビット、上位のビットから）
    let entries = (tracks + 15) / 16;
    let types = offset(types_at)?;
    let kind = |group: usize, t: usize| -> Option<u8> {
        Some(((u32_at(d, types + 4 * (group * entries + t / 16))? >> (30 - 2 * (t % 16))) & 3) as u8)
    };
    let mut kinds = Vec::with_capacity(tracks * 3);
    let mut counts = [[0usize; 4]; 3];
    for t in 0..tracks {
        for group in 0..3 {
            let k = if group < 2 || has_scale { kind(group, t)? } else { DEFAULT };
            counts[group][k as usize] += 1;
            kinds.push(k);
        }
    }
    if counts[0][ANIMATED as usize] != rotation_count || counts[1][ANIMATED as usize] != translation_count
        || counts[2][ANIMATED as usize] != scale_count || counts[0][CONSTANT as usize] != constant_rotations
        || counts[1][CONSTANT as usize] != constant_translations || counts[2][CONSTANT as usize] != constant_scales
        || counts.iter().any(|c| c[3] != 0) {
        return None;
    }
    // 一定の値
    let mut at = offset(constant_at)?;
    let mut constant_rotation_values: Vec<[f32; 4]> = Vec::with_capacity(constant_rotations);
    let mut left = constant_rotations;
    while left > 0 {
        let group = left.min(4);
        for k in 0..group {
            let x = f32_at(d, at + 4 * k)?;
            let y = f32_at(d, at + 4 * (group + k))?;
            let z = f32_at(d, at + 4 * (2 * group + k))?;
            constant_rotation_values.push(quat(x, y, z)?);
        }
        at += 12 * group;
        left -= group;
    }
    let mut constant_vectors: Vec<[f32; 3]> = Vec::with_capacity(constant_translations + constant_scales);
    for _ in 0..constant_translations + constant_scales {
        constant_vectors.push([f32_at(d, at)?, f32_at(d, at + 4)?, f32_at(d, at + 8)?]);
        at += 12;
    }
    // 塊の範囲
    let mut at = offset(range_at)?;
    let mut rotation_ranges: Vec<[[f32; 3]; 2]> = Vec::with_capacity(rotation_count);
    let mut left = rotation_count;
    while left > 0 {
        let group = left.min(4);
        for k in 0..group {
            let mut r = [[0f32; 3]; 2];
            for c in 0..3 {
                r[0][c] = f32_at(d, at + 4 * (c * group + k))?;
                r[1][c] = f32_at(d, at + 4 * ((3 + c) * group + k))?;
            }
            rotation_ranges.push(r);
        }
        at += 24 * group;
        left -= group;
    }
    let mut vector_ranges: Vec<[[f32; 3]; 2]> = Vec::with_capacity(translation_count + scale_count);
    for _ in 0..translation_count + scale_count {
        vector_ranges.push([
            [f32_at(d, at)?, f32_at(d, at + 4)?, f32_at(d, at + 8)?],
            [f32_at(d, at + 12)?, f32_at(d, at + 16)?, f32_at(d, at + 20)?],
        ]);
        at += 24;
    }

    let mut out = Vec::with_capacity(16 + samples * tracks * 40);
    out.extend_from_slice(&(tracks as u32).to_le_bytes());
    out.extend_from_slice(&(samples as u32).to_le_bytes());
    out.extend_from_slice(&rate.to_le_bytes());
    out.extend_from_slice(&0u32.to_le_bytes());
    let inv255 = 1.0f32 / 255.0;
    let inv65535 = 1.0f32 / 65535.0;
    let mut rotations: Vec<[f32; 4]> = Vec::with_capacity(rotation_count);
    let mut vectors: Vec<[f32; 3]> = Vec::with_capacity(translation_count + scale_count);
    for sample in 0..samples {
        let segment = starts.iter().rposition(|&s| s <= sample)?;
        let v = &views[segment];
        let anim = &d[v.animated..];
        let key = sample - starts[segment];
        let mut bit = key.checked_mul(v.pose_bits)?;
        rotations.clear();
        for index in 0..rotation_count {
            let bits = u8_at(d, v.formats + index)?;
            let seg = v.ranges + 24 * (index / 4) + index % 4;
            let (mut xyz, use_segment, use_clip) = if bits == 0 {
                if !multiple {
                    return None;
                }
                let x = ((u8_at(d, seg)? as u32) << 8 | u8_at(d, seg + 4)? as u32) as f32 * inv65535;
                let y = ((u8_at(d, seg + 8)? as u32) << 8 | u8_at(d, seg + 12)? as u32) as f32 * inv65535;
                let z = ((u8_at(d, seg + 16)? as u32) << 8 | u8_at(d, seg + 20)? as u32) as f32 * inv65535;
                ([x, y, z], false, true)
            } else if bits == RAW_BITS {
                let value = raw3(anim, bit)?;
                bit += 96;
                (value, false, false)
            } else if bits > 23 {
                return None;
            } else {
                let value = unpack3(anim, bit, bits as u32)?;
                bit += 3 * bits as usize;
                (value, multiple, true)
            };
            if use_segment {
                for c in 0..3 {
                    let low = u8_at(d, seg + 4 * c)? as f32 * inv255;
                    let wide = u8_at(d, seg + 12 + 4 * c)? as f32 * inv255;
                    xyz[c] = xyz[c] * wide + low;
                }
            }
            if use_clip {
                let r = &rotation_ranges[index];
                for c in 0..3 {
                    xyz[c] = xyz[c] * r[1][c] + r[0][c];
                }
            }
            rotations.push(quat(xyz[0], xyz[1], xyz[2])?);
        }
        vectors.clear();
        let mut bit = key.checked_mul(v.pose_bits)? + v.rotation_bits;
        for index in 0..translation_count + scale_count {
            if index == translation_count {
                bit = key.checked_mul(v.pose_bits)? + v.rotation_bits + v.translation_bits;
            }
            let slot = rotation_padded + index;
            let bits = u8_at(d, v.formats + slot)?;
            let (mut value, raw, used) = vector_sample(d, anim, bit, bits, v.ranges + 6 * slot, multiple)?;
            bit += used;
            if !raw {
                let r = &vector_ranges[index];
                for c in 0..3 {
                    value[c] = value[c] * r[1][c] + r[0][c];
                }
            }
            vectors.push(value);
        }
        let mut used = [0usize; 6];
        for t in 0..tracks {
            let q = match kinds[3 * t] {
                ANIMATED => {
                    used[0] += 1;
                    rotations[used[0] - 1]
                }
                CONSTANT => {
                    used[1] += 1;
                    constant_rotation_values[used[1] - 1]
                }
                _ => [0.0, 0.0, 0.0, 1.0],
            };
            let tr = match kinds[3 * t + 1] {
                ANIMATED => {
                    used[2] += 1;
                    vectors[used[2] - 1]
                }
                CONSTANT => {
                    used[3] += 1;
                    constant_vectors[used[3] - 1]
                }
                _ => [0.0, 0.0, 0.0],
            };
            let sc = match kinds[3 * t + 2] {
                ANIMATED => {
                    used[4] += 1;
                    vectors[translation_count + used[4] - 1]
                }
                CONSTANT => {
                    used[5] += 1;
                    constant_vectors[constant_translations + used[5] - 1]
                }
                _ => [default_scale; 3],
            };
            for value in q.iter().chain(tr.iter()).chain(sc.iter()) {
                if !value.is_finite() {
                    return None;
                }
                out.extend_from_slice(&value.to_le_bytes());
            }
        }
    }
    Some(out)
}

/// 塊を展開する（出力の形はこのファイルの先頭）。扱えない・壊れている塊は -1、出力の領域が足りなければ -3。
///
/// # Safety
/// data は len バイト、out は cap バイトの書ける領域（cap が 0 なら null でもよい）、needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_clip_decode(data: *const u8, len: usize, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    let blob = core::slice::from_raw_parts(data, len);
    match decode(blob) {
        Some(bytes) => crate::glb::copy_out(&bytes, out, cap, needed),
        None => -1,
    }
}
