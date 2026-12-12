//! 車体の形の GLB の区画（bufferView）を、glTF の標準の拡張 EXT_meshopt_compression の形に詰める・戻す
//! （部品の版 16、2026-12-05）。
//!
//! 詰め方は Khronos の拡張の仕様（KhronosGroup/glTF の extensions/2.0/Vendor/EXT_meshopt_compression/README.md の
//! Appendix A のビットの並び）から書いた。頂点の属性は ATTRIBUTES（版 0、見出し 0xa0）、三角形のリストの番号は
//! TRIANGLES（見出し 0xe1）、それ以外の番号は INDICES（見出し 0xd1）。頂点の順番・三角形の順番・三角形の中の頂点の
//! 順番は変えない（戻すと元のバイト列とまったく同じになる）。
//!
//! - lo4_glb_view_pack：GLB を詰めた GLB にする。BIN（buffer 0）には詰めた流れだけを置き、元の区画は中身を持たない
//!   控えの buffer 1（fallback）を指す。JSON は元の文字列に、拡張の記述を足すだけ（並べ直さない）。扱わない形
//!   （画像の区画・複数の accessor が使う区画・区画の間の 0 でない詰め物など）は 1（詰めない）を返す。
//! - lo4_glb_view_unpack：詰めた GLB を、詰める前とまったく同じバイト列に戻す（足した記述を文字列から外し、区画を
//!   展開して元の位置に置く）。
//!
//! 区画ごとに独立して詰める・戻すので、区画の組を糸に分けて並べて行う。

use alloc::vec::Vec;
use core::sync::atomic::{AtomicUsize, Ordering};

use crate::glb;
use crate::json::{self, Value};

const EXT: &str = "EXT_meshopt_compression";
const MODE_ATTRIBUTES: u8 = 0;
const MODE_TRIANGLES: u8 = 1;
const MODE_INDICES: u8 = 2;
const MODE_NAMES: [&str; 3] = ["ATTRIBUTES", "TRIANGLES", "INDICES"];
/// 詰めた区画の記述の始まり（戻すときに、この文字列から次の "}}," までを "\"buffer\":0," に戻す）。
const VIEW_PREFIX: &[u8] = b"{\"buffer\":1,\"extensions\":{\"EXT_meshopt_compression\":{";
const VIEW_ORIGINAL: &[u8] = b"{\"buffer\":0,";
const FALLBACK_SUFFIX: &[u8] = b",\"extensions\":{\"EXT_meshopt_compression\":{\"fallback\":true}}}]";
const LIST_INSERT: &[u8] = b",\"EXT_meshopt_compression\"";
const COMPONENT_BYTES: [(i64, usize); 6] = [(5120, 1), (5121, 1), (5122, 2), (5123, 2), (5125, 4), (5126, 4)];
/// 糸に分けるのは、全体がこれより大きいときだけ
const PARALLEL_MIN_BYTES: usize = 1 << 20;
const MAX_THREADS: usize = 8;

/// 1 つの区画の詰め方（元の BIN の中の位置・長さ・1 要素のバイト数・要素の数・形）。
#[derive(Clone, Copy)]
struct ViewPlan {
    offset: usize,
    length: usize,
    stride: usize,
    count: usize,
    mode: u8,
}

// ---------------------------------------------------------------------------------------------
// 頂点の属性（ATTRIBUTES、版 0）
// ---------------------------------------------------------------------------------------------

#[inline]
fn zigzag8(delta: u8) -> u8 {
    (delta << 1) ^ (((delta as i8) >> 7) as u8)
}

#[inline]
fn unzigzag8(value: u8) -> u8 {
    (value >> 1) ^ (0u8.wrapping_sub(value & 1))
}

fn block_elements(stride: usize) -> usize {
    core::cmp::min((8192 / stride) & !15, 256)
}

fn tail_bytes(stride: usize) -> usize {
    core::cmp::max(stride, 32)
}

/// 16 個の差分（zigzag 済み）の組の形：0 はすべて 0、1 は 2 ビット、2 は 4 ビット、3 はそのまま 16 バイト。
fn group_mode(deltas: &[u8]) -> u8 {
    if deltas.iter().all(|&d| d == 0) {
        return 0;
    }
    let size2 = 4 + deltas.iter().filter(|&&d| d >= 3).count();
    let size4 = 8 + deltas.iter().filter(|&&d| d >= 15).count();
    if size2 <= size4 && size2 <= 16 {
        1
    } else if size4 <= 16 {
        2
    } else {
        3
    }
}

fn write_group(out: &mut Vec<u8>, deltas: &[u8], mode: u8) {
    match mode {
        0 => {}
        1 => {
            for quad in deltas.chunks_exact(4) {
                let s = |d: u8| core::cmp::min(d, 3);
                out.push((s(quad[0]) << 6) | (s(quad[1]) << 4) | (s(quad[2]) << 2) | s(quad[3]));
            }
            out.extend(deltas.iter().copied().filter(|&d| d >= 3));
        }
        2 => {
            for pair in deltas.chunks_exact(2) {
                let s = |d: u8| core::cmp::min(d, 15);
                out.push((s(pair[0]) << 4) | s(pair[1]));
            }
            out.extend(deltas.iter().copied().filter(|&d| d >= 15));
        }
        _ => out.extend_from_slice(deltas),
    }
}

fn encode_attributes(data: &[u8], count: usize, stride: usize) -> Vec<u8> {
    let mut out = Vec::with_capacity(data.len() / 2 + 64);
    out.push(0xa0);
    let max_block = block_elements(stride);
    // 最初の塊の差分の元（末尾に置く基準の要素）は、最初の要素そのもの
    let mut previous = [0u8; 256];
    previous[..stride].copy_from_slice(&data[..stride]);
    let mut deltas = [0u8; 256];
    let mut start = 0usize;
    while start < count {
        let n = core::cmp::min(count - start, max_block);
        let groups = (n + 15) / 16;
        for k in 0..stride {
            let mut last = previous[k];
            for i in 0..n {
                let value = data[(start + i) * stride + k];
                deltas[i] = zigzag8(value.wrapping_sub(last));
                last = value;
            }
            for slot in deltas.iter_mut().take(groups * 16).skip(n) {
                *slot = 0;
            }
            let header_at = out.len();
            out.resize(header_at + (groups + 3) / 4, 0);
            for g in 0..groups {
                let group = &deltas[g * 16..g * 16 + 16];
                let mode = group_mode(group);
                out[header_at + g / 4] |= mode << ((g % 4) * 2);
                write_group(&mut out, group, mode);
            }
        }
        previous[..stride].copy_from_slice(&data[(start + n - 1) * stride..(start + n) * stride]);
        start += n;
    }
    let tail = tail_bytes(stride);
    out.resize(out.len() + tail - stride, 0);
    out.extend_from_slice(&data[..stride]);
    out
}

fn decode_attributes(src: &[u8], count: usize, stride: usize, out: &mut [u8]) -> Option<()> {
    if stride == 0 || stride % 4 != 0 || stride > 256 || out.len() != count.checked_mul(stride)? {
        return None;
    }
    let tail = tail_bytes(stride);
    if src.len() < 1 + tail || src[0] != 0xa0 {
        return None;
    }
    let end = src.len() - tail;
    let mut previous = [0u8; 256];
    previous[..stride].copy_from_slice(&src[src.len() - stride..]);
    let max_block = block_elements(stride);
    let mut deltas = [0u8; 256];
    let mut at = 1usize;
    let mut start = 0usize;
    while start < count {
        let n = core::cmp::min(count - start, max_block);
        let groups = (n + 15) / 16;
        let header_len = (groups + 3) / 4;
        for k in 0..stride {
            if at + header_len > end {
                return None;
            }
            let header = &src[at..at + header_len];
            at += header_len;
            for g in 0..groups {
                let mode = (header[g / 4] >> ((g % 4) * 2)) & 3;
                let group = &mut deltas[g * 16..g * 16 + 16];
                match mode {
                    0 => group.fill(0),
                    1 | 2 => {
                        let (bits, packed) = if mode == 1 { (2u32, 4usize) } else { (4u32, 8usize) };
                        let sentinel = ((1u32 << bits) - 1) as u8;
                        if at + packed > end {
                            return None;
                        }
                        let per_byte = 8 / bits as usize;
                        for (i, slot) in group.iter_mut().enumerate() {
                            let byte = src[at + i / per_byte];
                            let shift = 8 - bits as usize * (i % per_byte + 1);
                            *slot = (byte >> shift) & sentinel;
                        }
                        at += packed;
                        for slot in group.iter_mut() {
                            if *slot == sentinel {
                                if at >= end {
                                    return None;
                                }
                                *slot = src[at];
                                at += 1;
                            }
                        }
                    }
                    _ => {
                        if at + 16 > end {
                            return None;
                        }
                        group.copy_from_slice(&src[at..at + 16]);
                        at += 16;
                    }
                }
            }
            let mut value = previous[k];
            for i in 0..n {
                value = value.wrapping_add(unzigzag8(deltas[i]));
                out[(start + i) * stride + k] = value;
            }
        }
        previous[..stride].copy_from_slice(&out[(start + n - 1) * stride..(start + n) * stride]);
        start += n;
    }
    if at != end {
        return None;
    }
    Some(())
}

// ---------------------------------------------------------------------------------------------
// 三角形のリストの番号（TRIANGLES、見出し 0xe1）
// ---------------------------------------------------------------------------------------------

#[inline]
fn zigzag32(delta: u32) -> u32 {
    (delta << 1) ^ (((delta as i32) >> 31) as u32)
}

#[inline]
fn unzigzag32(value: u32) -> u32 {
    (value >> 1) ^ 0u32.wrapping_sub(value & 1)
}

fn push_varint(out: &mut Vec<u8>, mut value: u32) {
    while value >= 0x80 {
        out.push((value as u8) | 0x80);
        value >>= 7;
    }
    out.push(value as u8);
}

fn read_varint(src: &[u8], at: &mut usize, end: usize) -> Option<u32> {
    let mut value = 0u32;
    let mut shift = 0u32;
    loop {
        if *at >= end || shift > 28 {
            return None;
        }
        let byte = src[*at];
        *at += 1;
        value |= ((byte & 0x7f) as u32) << shift;
        if byte & 0x80 == 0 {
            return Some(value);
        }
        shift += 7;
    }
}

/// 復号の側と同じに動かす状態（最近の辺 16・最近の頂点 16・次の新しい番号・最後の明示の番号）。
struct TriangleState {
    edges: [(u32, u32); 16],
    edge_at: usize,
    edge_count: usize,
    vertices: [u32; 16],
    vertex_at: usize,
    vertex_count: usize,
    next: u32,
    last: u32,
}

impl TriangleState {
    fn new() -> Self {
        TriangleState { edges: [(0, 0); 16], edge_at: 0, edge_count: 0, vertices: [0; 16], vertex_at: 0,
                        vertex_count: 0, next: 0, last: 0 }
    }

    #[inline]
    fn edge(&self, index: usize) -> (u32, u32) {
        self.edges[(self.edge_at + 15 - index) & 15]
    }

    #[inline]
    fn vertex(&self, index: usize) -> u32 {
        self.vertices[(self.vertex_at + 15 - index) & 15]
    }

    fn push_edge(&mut self, a: u32, b: u32) {
        self.edges[self.edge_at] = (a, b);
        self.edge_at = (self.edge_at + 1) & 15;
        self.edge_count = core::cmp::min(self.edge_count + 1, 16);
    }

    fn push_vertex(&mut self, v: u32) {
        self.vertices[self.vertex_at] = v;
        self.vertex_at = (self.vertex_at + 1) & 15;
        self.vertex_count = core::cmp::min(self.vertex_count + 1, 16);
    }

    fn find_edge(&self, a: u32, b: u32) -> Option<usize> {
        (0..core::cmp::min(self.edge_count, 15)).find(|&x| self.edge(x) == (a, b))
    }

    /// 最近の頂点の中の位置（first..=last の範囲で、入っている物だけ）。
    fn find_vertex(&self, v: u32, first: usize, last: usize) -> Option<usize> {
        if self.vertex_count == 0 {
            return None;
        }
        (first..=core::cmp::min(last, self.vertex_count.saturating_sub(1))).find(|&y| self.vertex(y) == v)
    }
}

/// 三角形の番号を詰める。table が None のときは、表（codeaux）を決めるための数え上げだけをする。
fn encode_triangle_codes(indices: &[u32], table: Option<&[u8; 16]>, counts: &mut [u32; 256]) -> (Vec<u8>, Vec<u8>) {
    let mut codes = Vec::with_capacity(indices.len() / 3);
    let mut data = Vec::new();
    let mut s = TriangleState::new();
    for tri in indices.chunks_exact(3) {
        let (a, b, c) = (tri[0], tri[1], tri[2]);
        if let Some(x) = s.find_edge(a, b) {
            let low;
            if c == s.next {
                low = 0u8;
                s.next = s.next.wrapping_add(1);
                s.push_vertex(c);
            } else if let Some(y) = s.find_vertex(c, 1, 12) {
                low = y as u8;
            } else if c == s.last.wrapping_sub(1) {
                low = 0xd;
                s.last = c;
                s.push_vertex(c);
            } else if c == s.last.wrapping_add(1) {
                low = 0xe;
                s.last = c;
                s.push_vertex(c);
            } else {
                low = 0xf;
                push_varint(&mut data, zigzag32(c.wrapping_sub(s.last)));
                s.last = c;
                s.push_vertex(c);
            }
            codes.push(((x as u8) << 4) | low);
            s.push_edge(c, b);
            s.push_edge(a, c);
            continue;
        }
        // 辺が最近の辺に無い：a は次の新しい番号（0xfY・0xfe）か明示（0xff）
        let a_next = a == s.next;
        let mut next = s.next;
        if a_next {
            next = next.wrapping_add(1);
        }
        let zb = if b == next {
            next = next.wrapping_add(1);
            0u8
        } else if let Some(i) = s.find_vertex(b, 0, 13) {
            i as u8 + 1
        } else {
            0xf
        };
        let next_before_c = next;
        let mut zc = if c == next {
            next = next.wrapping_add(1);
            0u8
        } else if let Some(i) = s.find_vertex(c, 0, 13) {
            i as u8 + 1
        } else {
            0xf
        };
        if !a_next && zb == 0 && zc == 0 {
            // 0xff の続きの 1 バイトが 0 だと「次の番号を 0 に戻す」印になる。c を明示にして避ける
            zc = 0xf;
            next = next_before_c;
        }
        let zw = (zb << 4) | zc;
        let slot = if a_next && zb != 0xf && zc != 0xf {
            counts[zw as usize] += 1;
            table.and_then(|t| t[..14].iter().position(|&v| v == zw))
        } else {
            None
        };
        match slot {
            Some(y) => codes.push(0xf0 | y as u8),
            None => {
                codes.push(if a_next { 0xfe } else { 0xff });
                data.push(zw);
            }
        }
        if !a_next {
            push_varint(&mut data, zigzag32(a.wrapping_sub(s.last)));
            s.last = a;
        }
        if zb == 0xf {
            push_varint(&mut data, zigzag32(b.wrapping_sub(s.last)));
            s.last = b;
        }
        if zc == 0xf {
            push_varint(&mut data, zigzag32(c.wrapping_sub(s.last)));
            s.last = c;
        }
        s.next = next;
        s.push_vertex(a);
        if zb == 0 || zb == 0xf {
            s.push_vertex(b);
        }
        if zc == 0 || zc == 0xf {
            s.push_vertex(c);
        }
        s.push_edge(b, a);
        s.push_edge(c, b);
        s.push_edge(a, c);
    }
    (codes, data)
}

/// 表（codeaux）：多く使う組を 14 個まで。0x00 は必ず入れる（0xfe の続きの 0 は「番号を 0 に戻す」印のため）。
fn triangle_table(counts: &[u32; 256]) -> [u8; 16] {
    let mut order: Vec<u8> = (0..=255u8).filter(|&v| counts[v as usize] > 0 && v != 0).collect();
    order.sort_by(|&x, &y| counts[y as usize].cmp(&counts[x as usize]).then(x.cmp(&y)));
    let mut table = [0u8; 16];
    for (slot, value) in order.iter().take(13).enumerate() {
        table[slot + 1] = *value;
    }
    table
}

fn encode_triangles(indices: &[u32]) -> Vec<u8> {
    let mut counts = [0u32; 256];
    encode_triangle_codes(indices, None, &mut counts);
    let table = triangle_table(&counts);
    let (codes, data) = encode_triangle_codes(indices, Some(&table), &mut [0u32; 256]);
    let mut out = Vec::with_capacity(1 + codes.len() + data.len() + 16);
    out.push(0xe1);
    out.extend_from_slice(&codes);
    out.extend_from_slice(&data);
    out.extend_from_slice(&table);
    out
}

fn decode_triangles(src: &[u8], count: usize, out: &mut [u32]) -> Option<()> {
    if count % 3 != 0 || out.len() != count || src.len() < 1 + count / 3 + 16 || src[0] != 0xe1 {
        return None;
    }
    let table = &src[src.len() - 16..];
    if table[14] != 0 || table[15] != 0 {
        return None;
    }
    let end = src.len() - 16;
    let mut data_at = 1 + count / 3;
    let mut s = TriangleState::new();
    for t in 0..count / 3 {
        let code = src[1 + t];
        let high = (code >> 4) as usize;
        let low = code & 15;
        let (a, b, c);
        if high < 15 {
            if high >= s.edge_count {
                return None;
            }
            let edge = s.edge(high);
            a = edge.0;
            b = edge.1;
            match low {
                0 => {
                    c = s.next;
                    s.next = s.next.wrapping_add(1);
                    s.push_vertex(c);
                }
                1..=12 => {
                    if low as usize >= s.vertex_count {
                        return None;
                    }
                    c = s.vertex(low as usize);
                }
                0xd | 0xe => {
                    c = if low == 0xd { s.last.wrapping_sub(1) } else { s.last.wrapping_add(1) };
                    s.last = c;
                    s.push_vertex(c);
                }
                _ => {
                    c = s.last.wrapping_add(unzigzag32(read_varint(src, &mut data_at, end)?));
                    s.last = c;
                    s.push_vertex(c);
                }
            }
            s.push_edge(c, b);
            s.push_edge(a, c);
        } else {
            let (explicit_a, zw) = if low < 14 {
                (false, table[low as usize])
            } else {
                if data_at >= end {
                    return None;
                }
                let zw = src[data_at];
                data_at += 1;
                (low == 15, zw)
            };
            if low >= 14 && zw == 0 {
                s.next = 0;
            }
            let zb = (zw >> 4) as usize;
            let zc = (zw & 15) as usize;
            let from_fifo = |s: &TriangleState, z: usize| -> Option<u32> {
                if z - 1 >= s.vertex_count {
                    None
                } else {
                    Some(s.vertex(z - 1))
                }
            };
            let mut ta = 0;
            if !explicit_a {
                ta = s.next;
                s.next = s.next.wrapping_add(1);
            }
            let mut tb = 0;
            if zb == 0 {
                tb = s.next;
                s.next = s.next.wrapping_add(1);
            } else if zb < 15 {
                tb = from_fifo(&s, zb)?;
            }
            let mut tc = 0;
            if zc == 0 {
                tc = s.next;
                s.next = s.next.wrapping_add(1);
            } else if zc < 15 {
                tc = from_fifo(&s, zc)?;
            }
            if explicit_a {
                ta = s.last.wrapping_add(unzigzag32(read_varint(src, &mut data_at, end)?));
                s.last = ta;
            }
            if zb == 15 {
                tb = s.last.wrapping_add(unzigzag32(read_varint(src, &mut data_at, end)?));
                s.last = tb;
            }
            if zc == 15 {
                tc = s.last.wrapping_add(unzigzag32(read_varint(src, &mut data_at, end)?));
                s.last = tc;
            }
            a = ta;
            b = tb;
            c = tc;
            s.push_vertex(a);
            if zb == 0 || zb == 15 {
                s.push_vertex(b);
            }
            if zc == 0 || zc == 15 {
                s.push_vertex(c);
            }
            s.push_edge(b, a);
            s.push_edge(c, b);
            s.push_edge(a, c);
        }
        out[t * 3] = a;
        out[t * 3 + 1] = b;
        out[t * 3 + 2] = c;
    }
    if data_at != end {
        return None;
    }
    Some(())
}

// ---------------------------------------------------------------------------------------------
// 三角形のリストでない番号（INDICES、見出し 0xd1）。基準は 1 つ目だけを使う
// ---------------------------------------------------------------------------------------------

fn encode_indices(indices: &[u32]) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(indices.len() + 8);
    out.push(0xd1);
    let mut last = 0u32;
    for &index in indices {
        let delta = index.wrapping_sub(last) as i32;
        if !(-(1 << 30)..(1 << 30)).contains(&delta) {
            return None;
        }
        push_varint(&mut out, zigzag32(delta as u32) << 1);
        last = index;
    }
    out.extend_from_slice(&[0, 0, 0, 0]);
    Some(out)
}

fn decode_indices(src: &[u8], count: usize, out: &mut [u32]) -> Option<()> {
    if out.len() != count || src.len() < 1 + count + 4 || src[0] != 0xd1 {
        return None;
    }
    let end = src.len() - 4;
    let mut at = 1usize;
    let mut last = [0u32; 2];
    for slot in out.iter_mut() {
        let value = read_varint(src, &mut at, end)?;
        let base = (value & 1) as usize;
        let delta = (value >> 2) ^ 0u32.wrapping_sub((value >> 1) & 1);
        last[base] = last[base].wrapping_add(delta);
        *slot = last[base];
    }
    if at != end {
        return None;
    }
    Some(())
}

// ---------------------------------------------------------------------------------------------
// 区画 1 つの詰め・戻し
// ---------------------------------------------------------------------------------------------

fn read_index_values(data: &[u8], stride: usize) -> Vec<u32> {
    if stride == 2 {
        data.chunks_exact(2).map(|b| u16::from_le_bytes([b[0], b[1]]) as u32).collect()
    } else {
        data.chunks_exact(4).map(|b| u32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect()
    }
}

fn write_index_values(values: &[u32], stride: usize, out: &mut [u8]) -> Option<()> {
    if stride == 2 {
        for (value, slot) in values.iter().zip(out.chunks_exact_mut(2)) {
            if *value > 0xffff {
                return None;
            }
            slot.copy_from_slice(&(*value as u16).to_le_bytes());
        }
    } else {
        for (value, slot) in values.iter().zip(out.chunks_exact_mut(4)) {
            slot.copy_from_slice(&value.to_le_bytes());
        }
    }
    Some(())
}

fn encode_view(data: &[u8], plan: &ViewPlan) -> Option<Vec<u8>> {
    match plan.mode {
        MODE_ATTRIBUTES => Some(encode_attributes(data, plan.count, plan.stride)),
        MODE_TRIANGLES => Some(encode_triangles(&read_index_values(data, plan.stride))),
        _ => encode_indices(&read_index_values(data, plan.stride)),
    }
}

/// 詰めた流れ（src）を、区画の中身（out。長さ = stride × count）へ戻す。
pub fn decode_view(src: &[u8], count: usize, stride: usize, mode: u8, out: &mut [u8]) -> Option<()> {
    if out.len() != count.checked_mul(stride)? {
        return None;
    }
    match mode {
        MODE_ATTRIBUTES => decode_attributes(src, count, stride, out),
        MODE_TRIANGLES | MODE_INDICES => {
            if stride != 2 && stride != 4 {
                return None;
            }
            let mut values = alloc::vec![0u32; count];
            if mode == MODE_TRIANGLES {
                decode_triangles(src, count, &mut values)?;
            } else {
                decode_indices(src, count, &mut values)?;
            }
            write_index_values(&values, stride, out)
        }
        _ => None,
    }
}

fn thread_count(total_bytes: usize, items: usize) -> usize {
    if total_bytes < PARALLEL_MIN_BYTES || items < 2 {
        return 1;
    }
    std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1).clamp(1, MAX_THREADS).min(items)
}

/// 区画を順に詰める（糸に分けて並べる。結果は区画の順）。
fn encode_views(bin: &[u8], plans: &[ViewPlan]) -> Option<Vec<Vec<u8>>> {
    let total: usize = plans.iter().map(|p| p.length).sum();
    let threads = thread_count(total, plans.len());
    if threads <= 1 {
        return plans.iter().map(|p| encode_view(&bin[p.offset..p.offset + p.length], p)).collect();
    }
    let cursor = AtomicUsize::new(0);
    let mut results: Vec<Option<Vec<u8>>> = Vec::new();
    results.resize_with(plans.len(), || None);
    let parts: Vec<Vec<(usize, Option<Vec<u8>>)>> = std::thread::scope(|scope| {
        let handles: Vec<_> = (0..threads)
            .map(|_| {
                scope.spawn(|| {
                    let mut done = Vec::new();
                    loop {
                        let index = cursor.fetch_add(1, Ordering::Relaxed);
                        if index >= plans.len() {
                            break;
                        }
                        let p = &plans[index];
                        done.push((index, encode_view(&bin[p.offset..p.offset + p.length], p)));
                    }
                    done
                })
            })
            .collect();
        handles.into_iter().map(|h| h.join().unwrap_or_default()).collect()
    });
    for part in parts {
        for (index, value) in part {
            results[index] = value;
        }
    }
    results.into_iter().collect()
}

/// 戻す区画 1 つ（詰めた流れの位置・長さと、元の位置の要素の数・幅・形）。
struct Unpack {
    source: usize,
    source_length: usize,
    target: usize,
    target_length: usize,
    count: usize,
    stride: usize,
    mode: u8,
}

/// 区画を戻す。out は元の BIN の大きさ（0 で埋めた物）。区画は元の位置の順に並べ、重ならないこと。
fn decode_views(packed: &[u8], items: &[Unpack], out: &mut [u8]) -> Option<()> {
    let total: usize = items.iter().map(|u| u.target_length).sum();
    let threads = thread_count(total, items.len());
    // 元の位置の順に、重ならない区画の書き場所に分ける
    let mut slices: Vec<&mut [u8]> = Vec::with_capacity(items.len());
    let mut rest: &mut [u8] = out;
    let mut consumed = 0usize;
    for item in items {
        if item.target < consumed {
            return None;
        }
        let (_, tail) = core::mem::take(&mut rest).split_at_mut(item.target - consumed);
        if tail.len() < item.target_length {
            return None;
        }
        let (head, after) = tail.split_at_mut(item.target_length);
        slices.push(head);
        rest = after;
        consumed = item.target + item.target_length;
    }
    let run = |item: &Unpack, slot: &mut [u8]| -> bool {
        let source = match packed.get(item.source..item.source + item.source_length) {
            Some(source) => source,
            None => return false,
        };
        decode_view(source, item.count, item.stride, item.mode, slot).is_some()
    };
    if threads <= 1 {
        return items.iter().zip(slices).all(|(item, slot)| run(item, slot)).then_some(());
    }
    // 大きさで糸に分ける（元の位置の順のまま、続きの区画の組ごと）
    let share = (total + threads - 1) / threads;
    let mut groups: Vec<Vec<(&Unpack, &mut [u8])>> = Vec::new();
    let mut current: Vec<(&Unpack, &mut [u8])> = Vec::new();
    let mut size = 0usize;
    for (item, slot) in items.iter().zip(slices) {
        size += item.target_length;
        current.push((item, slot));
        if size >= share {
            groups.push(core::mem::take(&mut current));
            size = 0;
        }
    }
    if !current.is_empty() {
        groups.push(current);
    }
    let run = &run;
    let ok = std::thread::scope(|scope| {
        let handles: Vec<_> = groups
            .into_iter()
            .map(|group| scope.spawn(move || group.into_iter().all(|(item, slot)| run(item, slot))))
            .collect();
        handles.into_iter().all(|h| h.join().unwrap_or(false))
    });
    ok.then_some(())
}

// ---------------------------------------------------------------------------------------------
// GLB 全体
// ---------------------------------------------------------------------------------------------

fn find(haystack: &[u8], needle: &[u8], from: usize) -> Option<usize> {
    if needle.is_empty() || haystack.len() < needle.len() || from > haystack.len() - needle.len() {
        return None;
    }
    let first = needle[0];
    let last_start = haystack.len() - needle.len();
    let mut at = from;
    while at <= last_start {
        // 先頭のバイトが合う位置だけを比べる
        let offset = haystack[at..=last_start].iter().position(|&b| b == first)?;
        at += offset;
        if &haystack[at..at + needle.len()] == needle {
            return Some(at);
        }
        at += 1;
    }
    None
}

fn count_of(haystack: &[u8], needle: &[u8]) -> usize {
    let mut n = 0;
    let mut at = 0;
    while let Some(found) = find(haystack, needle, at) {
        n += 1;
        at = found + needle.len();
    }
    n
}

fn int_of(value: Option<&Value<'_>>) -> Option<i64> {
    value.and_then(|v| v.as_exact_int())
}

/// JSON の文字列の本体（末尾の詰めの空白を除く）。GLB の書き方（4 バイトの境目まで空白）と合わなければ None。
fn json_body(chunk: &[u8]) -> Option<&[u8]> {
    let mut end = chunk.len();
    while end > 0 && chunk[end - 1] == b' ' {
        end -= 1;
    }
    let body = &chunk[..end];
    if (body.len() + 3) / 4 * 4 != chunk.len() {
        return None;
    }
    Some(body)
}

fn write_uint(out: &mut Vec<u8>, value: usize) {
    json::write_int(out, value as i64);
}

#[inline]
fn is_ws(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | b'\r')
}

fn skip_ws(data: &[u8], mut at: usize) -> usize {
    while at < data.len() && is_ws(data[at]) {
        at += 1;
    }
    at
}

/// data[at] から始まる値の終わりの位置（値の木は作らずに飛ばす。文字列の中の括弧・引用符も正しく飛ばす）。
fn skip_value(data: &[u8], start: usize) -> Option<usize> {
    let mut at = start;
    match *data.get(at)? {
        b'"' => {
            at += 1;
            loop {
                match *data.get(at)? {
                    b'\\' => at += 2,
                    b'"' => return Some(at + 1),
                    _ => at += 1,
                }
            }
        }
        b'{' | b'[' => {
            let mut depth = 0usize;
            loop {
                match *data.get(at)? {
                    b'"' => {
                        at = skip_value(data, at)?;
                        continue;
                    }
                    b'{' | b'[' => depth += 1,
                    b'}' | b']' => {
                        depth -= 1;
                        if depth == 0 {
                            return Some(at + 1);
                        }
                    }
                    _ => {}
                }
                at += 1;
            }
        }
        _ => {
            while at < data.len() && !matches!(data[at], b',' | b'}' | b']') && !is_ws(data[at]) {
                at += 1;
            }
            (at > start).then_some(at)
        }
    }
}

/// 最上位の辞書の鍵と値の範囲（鍵は引用符の中の生のバイト列）。辞書でない・同じ鍵が 2 つある形は None。
fn top_members(body: &[u8]) -> Option<Vec<(&[u8], usize, usize)>> {
    let mut at = skip_ws(body, 0);
    if body.get(at) != Some(&b'{') {
        return None;
    }
    at = skip_ws(body, at + 1);
    let mut out: Vec<(&[u8], usize, usize)> = Vec::new();
    if body.get(at) == Some(&b'}') {
        return (skip_ws(body, at + 1) == body.len()).then_some(out);
    }
    loop {
        let key_end = skip_value(body, at)?;
        if body[at] != b'"' {
            return None;
        }
        let key = &body[at + 1..key_end - 1];
        at = skip_ws(body, key_end);
        if body.get(at) != Some(&b':') {
            return None;
        }
        let value_start = skip_ws(body, at + 1);
        let value_end = skip_value(body, value_start)?;
        if out.iter().any(|(name, _, _)| *name == key) {
            return None;
        }
        out.push((key, value_start, value_end));
        at = skip_ws(body, value_end);
        match body.get(at) {
            Some(b',') => at = skip_ws(body, at + 1),
            Some(b'}') => return (skip_ws(body, at + 1) == body.len()).then_some(out),
            _ => return None,
        }
    }
}

/// 配列（data[start] が '['）の要素の範囲。
fn array_elements(data: &[u8], start: usize, end: usize) -> Option<Vec<(usize, usize)>> {
    if data.get(start) != Some(&b'[') {
        return None;
    }
    let mut at = skip_ws(data, start + 1);
    let mut out = Vec::new();
    if data.get(at) == Some(&b']') {
        return (at + 1 == end).then_some(out);
    }
    loop {
        let item_end = skip_value(data, at)?;
        out.push((at, item_end));
        at = skip_ws(data, item_end);
        match data.get(at) {
            Some(b',') => at = skip_ws(data, at + 1),
            Some(b']') => return (at + 1 == end).then_some(out),
            _ => return None,
        }
    }
}

/// 詰めた GLB。扱わない形は Ok(None)、壊れた GLB は Err。
///
/// JSON は要る鍵（bufferViews・accessors・buffers・拡張の一覧・images）だけを値にする（部品の記録などの大きな
/// meshes・nodes は飛ばすだけ）。
fn pack(data: &[u8]) -> Result<Option<Vec<u8>>, ()> {
    let chunks = glb::chunks(data).ok_or(())?;
    if chunks.len() != 2 || chunks[0].kind != glb::JSON_CHUNK || chunks[1].kind != glb::BIN_CHUNK {
        return Ok(None);
    }
    let json_chunk = &data[chunks[0].start..chunks[0].start + chunks[0].length];
    let bin = &data[chunks[1].start..chunks[1].start + chunks[1].length];
    let body = match json_body(json_chunk) {
        Some(body) => body,
        None => return Ok(None),
    };
    if core::str::from_utf8(body).is_err() || find(body, EXT.as_bytes(), 0).is_some() {
        return Ok(None);
    }
    let members = match top_members(body) {
        Some(members) => members,
        None => return Ok(None),
    };
    let member = |name: &str| members.iter().find(|(key, _, _)| *key == name.as_bytes()).map(|&(_, s, e)| (s, e));
    if let Some((start, end)) = member("images") {
        if body[start..end].iter().any(|&b| b == b'{') {
            return Ok(None);
        }
    }
    let (Some(views_span), Some(accessors_span), Some(buffers_span), Some(used_span), Some(required_span)) = (
        member("bufferViews"), member("accessors"), member("buffers"), member("extensionsUsed"),
        member("extensionsRequired"))
    else {
        return Ok(None);
    };
    let (Some(view_spans), Some(used_spans), Some(required_spans)) = (
        array_elements(body, views_span.0, views_span.1),
        array_elements(body, used_span.0, used_span.1),
        array_elements(body, required_span.0, required_span.1))
    else {
        return Ok(None);
    };
    if view_spans.is_empty() || used_spans.is_empty() || required_spans.is_empty() {
        return Ok(None);
    }
    let mut views = Vec::with_capacity(view_spans.len());
    for &(start, end) in &view_spans {
        match json::parse(&body[start..end]) {
            Some(value) => views.push(value),
            None => return Ok(None),
        }
    }
    let accessors = match json::parse(&body[accessors_span.0..accessors_span.1]) {
        Some(Value::Array(items)) => items,
        _ => return Ok(None),
    };
    let plans = match view_plans(&views, &accessors, bin.len()) {
        Some(plans) => plans,
        None => return Ok(None),
    };
    // buffers は {"byteLength":N} の 1 つだけ。BIN は N を 4 バイトの境目まで 0 で詰めた物
    let declared = match json::parse(&body[buffers_span.0..buffers_span.1]) {
        Some(Value::Array(items)) if items.len() == 1 => {
            int_of(items[0].get("byteLength")).filter(|&n| n >= 0).ok_or(())? as usize
        }
        _ => return Ok(None),
    };
    let mut expected_buffers = Vec::new();
    expected_buffers.extend_from_slice(b"[{\"byteLength\":");
    write_uint(&mut expected_buffers, declared);
    expected_buffers.extend_from_slice(b"}]");
    if body[buffers_span.0..buffers_span.1] != expected_buffers[..] || (declared + 3) / 4 * 4 != bin.len() {
        return Ok(None);
    }
    let (buffer_start, buffer_end) = (buffers_span.0 + 1, buffers_span.1 - 1);
    // 区画の外（区画の間・末尾の詰め）は 0 であること（戻すときは 0 で埋める）
    let mut covered = 0usize;
    for plan in &plans {
        if bin[covered..plan.offset].iter().any(|&b| b != 0) {
            return Ok(None);
        }
        covered = plan.offset + plan.length;
    }
    if bin[covered..].iter().any(|&b| b != 0) {
        return Ok(None);
    }
    for &(start, _) in view_spans.iter() {
        if !body[start..].starts_with(VIEW_ORIGINAL) {
            return Ok(None);
        }
    }
    let encoded = match encode_views(bin, &plans) {
        Some(encoded) => encoded,
        None => return Ok(None),
    };
    // 詰めた BIN（区画ごとに 4 バイトの境目へ）
    let mut packed_bin = Vec::with_capacity(encoded.iter().map(|e| e.len() + 3).sum());
    let mut places = Vec::with_capacity(encoded.len());
    for stream in &encoded {
        places.push((packed_bin.len(), stream.len()));
        packed_bin.extend_from_slice(stream);
        while packed_bin.len() % 4 != 0 {
            packed_bin.push(0);
        }
    }
    // JSON：元の文字列に足すだけ（位置の順）
    let mut edits: Vec<(usize, usize, Vec<u8>)> = Vec::with_capacity(plans.len() + 3);
    for (index, &(start, _)) in view_spans.iter().enumerate() {
        let plan = &plans[index];
        let mut text = Vec::with_capacity(160);
        text.extend_from_slice(VIEW_PREFIX);
        text.extend_from_slice(b"\"buffer\":0,\"byteOffset\":");
        write_uint(&mut text, places[index].0);
        text.extend_from_slice(b",\"byteLength\":");
        write_uint(&mut text, places[index].1);
        text.extend_from_slice(b",\"byteStride\":");
        write_uint(&mut text, plan.stride);
        text.extend_from_slice(b",\"count\":");
        write_uint(&mut text, plan.count);
        text.extend_from_slice(b",\"mode\":\"");
        text.extend_from_slice(MODE_NAMES[plan.mode as usize].as_bytes());
        text.extend_from_slice(b"\"}},");
        edits.push((start, start + VIEW_ORIGINAL.len(), text));
    }
    let mut buffers_text = Vec::with_capacity(128);
    buffers_text.extend_from_slice(b"{\"byteLength\":");
    write_uint(&mut buffers_text, packed_bin.len());
    buffers_text.extend_from_slice(b"},{\"byteLength\":");
    write_uint(&mut buffers_text, declared);
    buffers_text.extend_from_slice(&FALLBACK_SUFFIX[..FALLBACK_SUFFIX.len() - 1]);
    edits.push((buffer_start, buffer_end, buffers_text));
    for spans in [&used_spans, &required_spans] {
        let (_, end) = *spans.last().ok_or(())?;
        edits.push((end, end, LIST_INSERT.to_vec()));
    }
    edits.sort_by_key(|e| e.0);
    let mut text = Vec::with_capacity(body.len() + edits.iter().map(|e| e.2.len()).sum::<usize>());
    let mut at = 0usize;
    for (start, end, insert) in &edits {
        if *start < at {
            return Ok(None);
        }
        text.extend_from_slice(&body[at..*start]);
        text.extend_from_slice(insert);
        at = *end;
    }
    text.extend_from_slice(&body[at..]);
    // 足した記述を外すと元の文字列に戻ることを確かめる（戻せない形なら詰めない）
    match restore_json(&text) {
        Some(restored) if restored == body => {}
        _ => return Ok(None),
    }
    Ok(Some(glb::assemble(&text, Some(&packed_bin))))
}

/// 区画ごとの詰め方。扱わない形（複数の accessor が使う区画・半端な長さ・重なりなど）は None。
///
/// 番号の区画（target が ELEMENT_ARRAY_BUFFER の 16・32 ビットの SCALAR）は、数が 3 の倍数なら TRIANGLES、
/// ほかは INDICES。TRIANGLES の流れは 3 つ組の並びなら何でも元に戻せるので、primitive の形は見ない。
fn view_plans(views: &[Value<'_>], accessors: &[Value<'_>], bin_len: usize) -> Option<Vec<ViewPlan>> {
    let mut owner: Vec<Option<usize>> = alloc::vec![None; views.len()];
    for (index, accessor) in accessors.iter().enumerate() {
        let view = accessor.get("bufferView")?.as_exact_int().filter(|&v| v >= 0 && (v as usize) < views.len())? as usize;
        if owner[view].is_some() || accessor.get("sparse").is_some()
            || accessor.get("byteOffset").is_some_and(|v| v.as_exact_int() != Some(0)) {
            return None;
        }
        owner[view] = Some(index);
    }
    let mut plans = Vec::with_capacity(views.len());
    let mut end = 0usize;
    for (view_index, view) in views.iter().enumerate() {
        let object = view.as_object()?;
        for (name, _) in object {
            if !matches!(name.as_str(), "buffer" | "byteOffset" | "byteLength" | "byteStride" | "target") {
                return None;
            }
        }
        if int_of(view.get("buffer"))? != 0 {
            return None;
        }
        let offset = match view.get("byteOffset") {
            None => 0,
            Some(v) => v.as_exact_int().filter(|&n| n >= 0)? as usize,
        };
        let length = int_of(view.get("byteLength")).filter(|&n| n > 0)? as usize;
        if offset < end || offset.checked_add(length)? > bin_len {
            return None;
        }
        end = offset + length;
        let accessor = &accessors[owner[view_index]?];
        let component = int_of(accessor.get("componentType"))?;
        let size = COMPONENT_BYTES.iter().find(|(c, _)| *c == component)?.1;
        let width = match accessor.get("type")?.as_str()? {
            "SCALAR" => 1,
            "VEC2" => 2,
            "VEC3" => 3,
            "VEC4" => 4,
            "MAT2" => 4,
            "MAT3" => 9,
            "MAT4" => 16,
            _ => return None,
        };
        let count = int_of(accessor.get("count")).filter(|&n| n > 0)? as usize;
        let stride = match view.get("byteStride") {
            None => size * width,
            Some(v) => v.as_exact_int().filter(|&n| n > 0)? as usize,
        };
        if stride.checked_mul(count)? != length {
            return None;
        }
        let index_kind = width == 1 && (component == 5123 || component == 5125) && view.get("byteStride").is_none()
            && int_of(view.get("target")) == Some(34963);
        let mode = if index_kind && count % 3 == 0 {
            MODE_TRIANGLES
        } else if index_kind {
            MODE_INDICES
        } else if stride % 4 == 0 && stride <= 256 {
            MODE_ATTRIBUTES
        } else {
            return None;
        };
        plans.push(ViewPlan { offset, length, stride, count, mode });
    }
    Some(plans)
}

/// 詰めた GLB の JSON の文字列から、足した記述を外す（元の文字列に戻す）。足した形と違えば None。
fn restore_json(text: &[u8]) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(text.len());
    let mut at = 0usize;
    // 区画の記述
    while let Some(found) = find(text, VIEW_PREFIX, at) {
        let close = find(text, b"}},", found + VIEW_PREFIX.len())?;
        if text[found + VIEW_PREFIX.len()..close].iter().any(|&b| b == b'{' || b == b'}') {
            return None;
        }
        out.extend_from_slice(&text[at..found]);
        out.extend_from_slice(VIEW_ORIGINAL);
        at = close + 3;
    }
    out.extend_from_slice(&text[at..]);
    // buffers：{"byteLength":C},{"byteLength":N,"extensions":{…fallback…}}] → {"byteLength":N}]
    let head = b"\"buffers\":[{\"byteLength\":";
    let start = find(&out, head, 0)?;
    if find(&out, head, start + 1).is_some() {
        return None;
    }
    let mut cursor = start + head.len();
    while cursor < out.len() && out[cursor].is_ascii_digit() {
        cursor += 1;
    }
    let middle = b"},{\"byteLength\":";
    if !out[cursor..].starts_with(middle) {
        return None;
    }
    let number_start = cursor + middle.len();
    let mut number_end = number_start;
    while number_end < out.len() && out[number_end].is_ascii_digit() {
        number_end += 1;
    }
    if number_end == number_start || !out[number_end..].starts_with(FALLBACK_SUFFIX) {
        return None;
    }
    let mut restored = Vec::with_capacity(out.len());
    restored.extend_from_slice(&out[..start + head.len()]);
    restored.extend_from_slice(&out[number_start..number_end]);
    restored.extend_from_slice(b"}]");
    restored.extend_from_slice(&out[number_end + FALLBACK_SUFFIX.len()..]);
    // 拡張の一覧（extensionsUsed・extensionsRequired）に足した名前
    if count_of(&restored, LIST_INSERT) != 2 {
        return None;
    }
    let mut result = Vec::with_capacity(restored.len());
    let mut at = 0usize;
    while let Some(found) = find(&restored, LIST_INSERT, at) {
        result.extend_from_slice(&restored[at..found]);
        at = found + LIST_INSERT.len();
    }
    result.extend_from_slice(&restored[at..]);
    if find(&result, EXT.as_bytes(), 0).is_some() {
        return None;
    }
    Some(result)
}

/// "名前":値 の並び（"a":1,"b":"x"）から、数の値を読む（文字列の値は mode だけ）。
fn ext_fields(text: &[u8]) -> Option<([Option<usize>; 6], Option<u8>)> {
    // 0 buffer・1 byteOffset・2 byteLength・3 byteStride・4 count・5 target
    let mut numbers = [None; 6];
    let mut mode = None;
    for item in text.split(|&b| b == b',') {
        let colon = item.iter().position(|&b| b == b':')?;
        let (key, value) = (&item[..colon], &item[colon + 1..]);
        let slot = match key {
            b"\"buffer\"" => 0,
            b"\"byteOffset\"" => 1,
            b"\"byteLength\"" => 2,
            b"\"byteStride\"" => 3,
            b"\"count\"" => 4,
            b"\"target\"" => 5,
            b"\"mode\"" => {
                mode = Some(match value {
                    b"\"ATTRIBUTES\"" => MODE_ATTRIBUTES,
                    b"\"TRIANGLES\"" => MODE_TRIANGLES,
                    b"\"INDICES\"" => MODE_INDICES,
                    _ => return None,
                });
                continue;
            }
            _ => return None,
        };
        if value.is_empty() || value.len() > 15 || !value.iter().all(|b| b.is_ascii_digit()) || numbers[slot].is_some() {
            return None;
        }
        numbers[slot] = Some(core::str::from_utf8(value).ok()?.parse().ok()?);
    }
    Some((numbers, mode))
}

/// 詰めた GLB を元のバイト列に戻す。詰めた形でなければ None。
///
/// JSON は値の木にせず、足した記述（この部品が書いた決まった形）から区画の場所を拾う。
fn unpack(data: &[u8]) -> Option<Vec<u8>> {
    let chunks = glb::chunks(data)?;
    if chunks.len() != 2 || chunks[0].kind != glb::JSON_CHUNK || chunks[1].kind != glb::BIN_CHUNK {
        return None;
    }
    let json_chunk = &data[chunks[0].start..chunks[0].start + chunks[0].length];
    let packed = &data[chunks[1].start..chunks[1].start + chunks[1].length];
    let body = json_body(json_chunk)?;
    let original_json = restore_json(body)?;
    // 控えの buffer の長さ（元の BIN の長さ）
    let head = b"\"buffers\":[{\"byteLength\":";
    let start = find(body, head, 0)? + head.len();
    let separator: &[u8] = b"},{\"byteLength\":";
    let middle = find(body, separator, start)? + separator.len();
    let mut number_end = middle;
    while number_end < body.len() && body[number_end].is_ascii_digit() {
        number_end += 1;
    }
    let declared: usize = core::str::from_utf8(&body[middle..number_end]).ok()?.parse().ok()?;
    let mut items = Vec::new();
    let mut at = 0usize;
    while let Some(found) = find(body, VIEW_PREFIX, at) {
        let inner_start = found + VIEW_PREFIX.len();
        let close = find(body, b"}},", inner_start)?;
        let (ext, mode) = ext_fields(&body[inner_start..close])?;
        let rest_start = close + 3;
        let rest_end = rest_start + body[rest_start..].iter().position(|&b| b == b'}')?;
        let (parent, parent_mode) = ext_fields(&body[rest_start..rest_end])?;
        if ext[0] != Some(0) || parent_mode.is_some() || parent[0].is_some() || ext[5].is_some() || ext[1].is_none() {
            return None;
        }
        let mode = mode?;
        let (count, stride) = (ext[4]?, ext[3]?);
        let target = parent[1].unwrap_or(0);
        let target_length = parent[2]?;
        if parent[3].is_some_and(|s| s != stride) || count.checked_mul(stride)? != target_length
            || target.checked_add(target_length)? > declared || count == 0 {
            return None;
        }
        items.push(Unpack { source: ext[1]?, source_length: ext[2]?, target, target_length, count, stride, mode });
        at = rest_end;
    }
    if items.is_empty() {
        return None;
    }
    items.sort_by_key(|u| u.target);
    let mut bin = alloc::vec![0u8; (declared + 3) / 4 * 4];
    decode_views(packed, &items, &mut bin)?;
    Some(glb::assemble(&original_json, Some(&bin)))
}

/// GLB の区画を EXT_meshopt_compression の形に詰める。status：0 は詰めた、1 は扱わない形（詰めない）、-1 は壊れた入力。
///
/// # Safety
/// data は len バイトの読める領域、out_len と status は書ける場所（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_view_pack(data: *const u8, len: usize, out_len: *mut usize, status: *mut i32) -> *mut glb::Buffer {
    let write_status = |value: i32| {
        if !status.is_null() {
            *status = value;
        }
    };
    if data.is_null() || len == 0 {
        write_status(-1);
        return core::ptr::null_mut();
    }
    match pack(core::slice::from_raw_parts(data, len)) {
        Ok(Some(output)) => {
            write_status(0);
            glb::into_buffer(output, out_len)
        }
        Ok(None) => {
            write_status(1);
            core::ptr::null_mut()
        }
        Err(()) => {
            write_status(-1);
            core::ptr::null_mut()
        }
    }
}

/// 詰めた GLB を元のバイト列に戻す。status：0 は戻した、-1 は詰めた形でない・壊れた入力。
///
/// # Safety
/// data は len バイトの読める領域、out_len と status は書ける場所（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_view_unpack(data: *const u8, len: usize, out_len: *mut usize, status: *mut i32) -> *mut glb::Buffer {
    let write_status = |value: i32| {
        if !status.is_null() {
            *status = value;
        }
    };
    if data.is_null() || len == 0 {
        write_status(-1);
        return core::ptr::null_mut();
    }
    match unpack(core::slice::from_raw_parts(data, len)) {
        Some(output) => {
            write_status(0);
            glb::into_buffer(output, out_len)
        }
        None => {
            write_status(-1);
            core::ptr::null_mut()
        }
    }
}

/// 試験用：区画 1 つの流れを詰める（mode 0・1・2）。扱えなければ null。
///
/// # Safety
/// data は len バイトの読める領域、out_len は書ける場所（null でもよい）。
#[no_mangle]
pub unsafe extern "C" fn lo4_view_encode(data: *const u8, len: usize, count: usize, stride: usize, mode: u32,
                                         out_len: *mut usize) -> *mut glb::Buffer {
    if data.is_null() || len == 0 || mode > 2 || count == 0 || stride.checked_mul(count) != Some(len) {
        return core::ptr::null_mut();
    }
    if mode == 0 && (stride % 4 != 0 || stride > 256) || mode != 0 && stride != 2 && stride != 4
        || mode == 1 && count % 3 != 0 {
        return core::ptr::null_mut();
    }
    let plan = ViewPlan { offset: 0, length: len, stride, count, mode: mode as u8 };
    match encode_view(core::slice::from_raw_parts(data, len), &plan) {
        Some(output) => glb::into_buffer(output, out_len),
        None => core::ptr::null_mut(),
    }
}

