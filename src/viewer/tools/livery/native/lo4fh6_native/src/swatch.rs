//! ゲームの画像（SwatchBin）の読み取りと復号（2026-11-22）。
//!
//! - 見出しの読み取り（lo4_swatch_probe）：fh_livery_preview_core/swatch_texture.py の read_texture_surface と同じ
//!   手順・同じ判定（項目の表 → BCXT → HCXT → 幅・高さ・形式・並べ替えの印・画素の範囲）。
//! - 一番上の段の復号（lo4_swatch_decode）：今までの「DDS の見出しを付けて Pillow で開き、convert する」処理と
//!   同じ画素。Pillow の BCn の復号（libImaging/BcnDecode.c。ファイルの頭に CC0（パブリックドメイン）と明記）と同じ
//!   整数の計算・同じ並びで、BC1・BC3・BC4・BC5（符号つきも）・BC7・非圧縮の RGBA8 を扱う。BC7 の表（分け方・目印・重み）は
//!   BPTC の規格の表。端が 4 の倍数でない画像は、Pillow と同じく範囲の中の画素だけを書く。
//! - 2026-11-29：形式の番号 0 は BC1（以前は BC4 と取り違えていた）。BC3（2）・符号つきの BC4（4）・非圧縮の R8（19）を足した。
//!   Pillow が開けない符号つきの BC4 は、符号つきの BC5 と同じく端の値に 128 を足して補う（-1〜1 を 0〜255 へ）。R8 は (l,l,l,255)。
//! - 法線の作り直し（BC5 の XY から正の Z）：tools/livery/fh6_swatch.py の _normal_tables と同じ式・同じ丸め
//!   （Python の round と同じ偶数への丸め）で表を作って引く。
//! - 度数分布（lo4_swatch_histogram）：復号した RGB の各チャンネルの 0〜255 の個数。平均の計算は Python に残す。
//!
//! 扱わない形式・並べ替えあり・画素が足りない・大きすぎる画像は 0 以外を返す。呼び出し側は今までの Python の
//! 処理（Pillow）で復号し直す（エラーの文言も今までどおり）。

use alloc::vec::Vec;

const MAGIC: &[u8; 4] = b"burG";
const TEXTURE_ENTRY: &[u8; 4] = b"BCXT";
const TEXTURE_INFO: &[u8; 4] = b"HCXT";
const DIRECTORY_ROW: usize = 24;
const INFO_ROW: usize = 8;
const INFO_BODY_MIN: usize = 64;
const MAX_ENTRIES: usize = 1024;
/// 復号する画像の画素数の上限（Pillow の画像の大きさの警告より小さく）。
const MAX_PIXELS: u64 = 64 * 1024 * 1024;

/// 見出しの読み取りの結果（Python の SwatchSurface と同じ値。画素は位置と大きさだけ）。
#[repr(C)]
pub struct SwatchInfo {
    pub version_major: u32,
    pub version_minor: u32,
    pub entry_count: u32,
    pub width: u32,
    pub height: u32,
    pub tiled: u32,
    pub encoding: i64,
    pub pixel_offset: u64,
    pub pixel_size: u64,
    pub pixel_range_valid: u32,
    pub reserved: u32,
}

#[inline]
fn u16_at(data: &[u8], at: usize) -> u16 {
    u16::from_le_bytes([data[at], data[at + 1]])
}

#[inline]
fn u32_at(data: &[u8], at: usize) -> u32 {
    u32::from_le_bytes([data[at], data[at + 1], data[at + 2], data[at + 3]])
}

/// read_texture_surface と同じ。0 成功、1 "not burG"、2 "no BCXT texture blob"。
fn probe(data: &[u8], info: &mut SwatchInfo) -> i32 {
    let n = data.len();
    if n < 20 || &data[..4] != MAGIC {
        return 1;
    }
    let (major, minor) = (data[4], data[5]);
    let (count, table) = if (major, minor) >= (1, 1) { (u32_at(data, 16) as usize, 20usize) } else { (u16_at(data, 6) as usize, 16usize) };
    let limit = if count < MAX_ENTRIES { count } else { MAX_ENTRIES };
    for index in 0..limit {
        let row = table + index * DIRECTORY_ROW;
        if row + DIRECTORY_ROW > n || &data[row..row + 4] != TEXTURE_ENTRY {
            continue;
        }
        let info_count = u16_at(data, row + 6) as usize;
        let info_offset = u32_at(data, row + 8) as usize;
        let body_offset = u32_at(data, row + 12) as u64;
        let size_a = u32_at(data, row + 16) as u64;
        let size_b = u32_at(data, row + 20) as u64;
        // _texture_info_at
        let mut texture_info: Option<usize> = None;
        for i in 0..info_count {
            let at = info_offset + i * INFO_ROW;
            if at + INFO_ROW > n {
                break;
            }
            if &data[at..at + 4] == TEXTURE_INFO {
                texture_info = Some(at + u16_at(data, at + 6) as usize);
                break;
            }
        }
        let body = match texture_info {
            Some(at) if at + INFO_BODY_MIN <= n => at,
            _ => continue,
        };
        let width = u32_at(data, body + 0x18);
        let height = u32_at(data, body + 0x1C);
        let layout = u16_at(data, body + 0x24);
        let converted = u32_at(data, body + 0x28) as i32;
        let slices = body + u32_at(data, body + 0x38) as usize;
        if slices + 4 > n {
            continue;
        }
        let encoding = if converted > 1 { converted as i64 - 2 } else { u32_at(data, slices) as i64 };
        let size = if size_b != 0 { size_b } else { size_a };
        info.version_major = major as u32;
        info.version_minor = minor as u32;
        info.entry_count = count as u32;
        info.width = width;
        info.height = height;
        info.tiled = (layout >> 14) as u32;
        info.encoding = encoding;
        info.pixel_offset = body_offset;
        info.pixel_size = size;
        info.pixel_range_valid = (size > 0 && body_offset + size <= n as u64) as u32;
        return 0;
    }
    2
}

/// 符号つきの見出しの読み取り（Python から）。戻り値は probe と同じ。
///
/// # Safety
/// data は len バイト、info は SwatchInfo 1 つ分の書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_probe(data: *const u8, len: usize, info: *mut SwatchInfo) -> i32 {
    if data.is_null() || info.is_null() {
        return 3;
    }
    let data = core::slice::from_raw_parts(data, len);
    probe(data, &mut *info)
}

// ---- 1 つの塊（4×4）の復号（libImaging/BcnDecode.c と同じ計算） ----

#[derive(Clone, Copy, Default)]
pub(crate) struct Rgba {
    pub(crate) r: u8,
    pub(crate) g: u8,
    pub(crate) b: u8,
    pub(crate) a: u8,
}

/// decode_bc3_alpha と同じ。dst の各画素の channel 番目（0〜3）に書く。
fn decode_bc3_alpha(dst: &mut [Rgba; 16], src: &[u8], channel: usize, sign: bool) {
    let (a0, a1): (u16, u16) = if sign {
        (((src[0] as i8) as i16 + 128) as u16, ((src[1] as i8) as i16 + 128) as u16)
    } else {
        (src[0] as u16, src[1] as u16)
    };
    let lut1 = (src[2] as u32) | ((src[3] as u32) << 8) | ((src[4] as u32) << 16);
    let lut2 = (src[5] as u32) | ((src[6] as u32) << 8) | ((src[7] as u32) << 16);
    let mut a = [0u8; 8];
    a[0] = a0 as u8;
    a[1] = a1 as u8;
    if a0 > a1 {
        a[2] = ((6 * a0 + a1) / 7) as u8;
        a[3] = ((5 * a0 + 2 * a1) / 7) as u8;
        a[4] = ((4 * a0 + 3 * a1) / 7) as u8;
        a[5] = ((3 * a0 + 4 * a1) / 7) as u8;
        a[6] = ((2 * a0 + 5 * a1) / 7) as u8;
        a[7] = ((a0 + 6 * a1) / 7) as u8;
    } else {
        a[2] = ((4 * a0 + a1) / 5) as u8;
        a[3] = ((3 * a0 + 2 * a1) / 5) as u8;
        a[4] = ((2 * a0 + 3 * a1) / 5) as u8;
        a[5] = ((a0 + 4 * a1) / 5) as u8;
        a[6] = 0;
        a[7] = 0xff;
    }
    for n in 0..8 {
        let value = a[((lut1 >> (3 * n)) & 7) as usize];
        set_channel(&mut dst[n], channel, value);
        let value = a[((lut2 >> (3 * n)) & 7) as usize];
        set_channel(&mut dst[8 + n], channel, value);
    }
}

/// decode_565 と同じ（5・6・5 ビットの色を 8 ビットへ。上の桁を下へ写す）。
#[inline]
fn decode_565(v: u16) -> Rgba {
    let r = ((v & 0xf800) >> 8) as u8;
    let g = ((v & 0x07e0) >> 3) as u8;
    let b = ((v & 0x001f) << 3) as u8;
    Rgba { r: r | (r >> 5), g: g | (g >> 6), b: b | (b >> 5), a: 0xff }
}

/// decode_bc1_color と同じ（BC1 の色の塊 8 バイト）。separate_alpha（BC3 の色の塊）なら、いつも 4 色の形で読む。
/// BC1 で c0 <= c1 のときは 3 色と透明の黒（Pillow と同じ）。
fn decode_bc1_color(dst: &mut [Rgba; 16], src: &[u8], separate_alpha: bool) {
    let c0 = u16::from_le_bytes([src[0], src[1]]);
    let c1 = u16::from_le_bytes([src[2], src[3]]);
    let lut = u32::from_le_bytes([src[4], src[5], src[6], src[7]]);
    let mut p = [decode_565(c0), decode_565(c1), Rgba::default(), Rgba::default()];
    let (r0, g0, b0) = (p[0].r as u16, p[0].g as u16, p[0].b as u16);
    let (r1, g1, b1) = (p[1].r as u16, p[1].g as u16, p[1].b as u16);
    if c0 > c1 || separate_alpha {
        p[2] = Rgba { r: ((2 * r0 + r1) / 3) as u8, g: ((2 * g0 + g1) / 3) as u8, b: ((2 * b0 + b1) / 3) as u8, a: 0xff };
        p[3] = Rgba { r: ((r0 + 2 * r1) / 3) as u8, g: ((g0 + 2 * g1) / 3) as u8, b: ((b0 + 2 * b1) / 3) as u8, a: 0xff };
    } else {
        p[2] = Rgba { r: ((r0 + r1) / 2) as u8, g: ((g0 + g1) / 2) as u8, b: ((b0 + b1) / 2) as u8, a: 0xff };
        p[3] = Rgba { r: 0, g: 0, b: 0, a: 0 };
    }
    for (n, pixel) in dst.iter_mut().enumerate() {
        *pixel = p[((lut >> (2 * n)) & 3) as usize];
    }
}

#[inline]
fn set_channel(pixel: &mut Rgba, channel: usize, value: u8) {
    match channel {
        0 => pixel.r = value,
        1 => pixel.g = value,
        2 => pixel.b = value,
        _ => pixel.a = value,
    }
}

// BC7（BcnDecode.c の bc7_modes と表をそのまま写す）
struct Bc7Mode {
    ns: u8,
    pb: u8,
    rb: u8,
    isb: u8,
    cb: u8,
    ab: u8,
    epb: u8,
    spb: u8,
    ib: u8,
    ib2: u8,
}

const BC7_MODES: [Bc7Mode; 8] = [
    Bc7Mode { ns: 3, pb: 4, rb: 0, isb: 0, cb: 4, ab: 0, epb: 1, spb: 0, ib: 3, ib2: 0 },
    Bc7Mode { ns: 2, pb: 6, rb: 0, isb: 0, cb: 6, ab: 0, epb: 0, spb: 1, ib: 3, ib2: 0 },
    Bc7Mode { ns: 3, pb: 6, rb: 0, isb: 0, cb: 5, ab: 0, epb: 0, spb: 0, ib: 2, ib2: 0 },
    Bc7Mode { ns: 2, pb: 6, rb: 0, isb: 0, cb: 7, ab: 0, epb: 1, spb: 0, ib: 2, ib2: 0 },
    Bc7Mode { ns: 1, pb: 0, rb: 2, isb: 1, cb: 5, ab: 6, epb: 0, spb: 0, ib: 2, ib2: 3 },
    Bc7Mode { ns: 1, pb: 0, rb: 2, isb: 0, cb: 7, ab: 8, epb: 0, spb: 0, ib: 2, ib2: 2 },
    Bc7Mode { ns: 1, pb: 0, rb: 0, isb: 0, cb: 7, ab: 7, epb: 1, spb: 0, ib: 4, ib2: 0 },
    Bc7Mode { ns: 2, pb: 6, rb: 0, isb: 0, cb: 5, ab: 5, epb: 1, spb: 0, ib: 2, ib2: 0 },
];

const BC7_SI2: [u16; 64] = [
    0xcccc, 0x8888, 0xeeee, 0xecc8, 0xc880, 0xfeec, 0xfec8, 0xec80, 0xc800, 0xffec, 0xfe80, 0xe800, 0xffe8, 0xff00,
    0xfff0, 0xf000, 0xf710, 0x008e, 0x7100, 0x08ce, 0x008c, 0x7310, 0x3100, 0x8cce, 0x088c, 0x3110, 0x6666, 0x366c,
    0x17e8, 0x0ff0, 0x718e, 0x399c, 0xaaaa, 0xf0f0, 0x5a5a, 0x33cc, 0x3c3c, 0x55aa, 0x9696, 0xa55a, 0x73ce, 0x13c8,
    0x324c, 0x3bdc, 0x6996, 0xc33c, 0x9966, 0x0660, 0x0272, 0x04e4, 0x4e40, 0x2720, 0xc936, 0x936c, 0x39c6, 0x639c,
    0x9336, 0x9cc6, 0x817e, 0xe718, 0xccf0, 0x0fcc, 0x7744, 0xee22,
];

const BC7_SI3: [u32; 64] = [
    0xaa685050, 0x6a5a5040, 0x5a5a4200, 0x5450a0a8, 0xa5a50000, 0xa0a05050, 0x5555a0a0, 0x5a5a5050, 0xaa550000,
    0xaa555500, 0xaaaa5500, 0x90909090, 0x94949494, 0xa4a4a4a4, 0xa9a59450, 0x2a0a4250, 0xa5945040, 0x0a425054,
    0xa5a5a500, 0x55a0a0a0, 0xa8a85454, 0x6a6a4040, 0xa4a45000, 0x1a1a0500, 0x0050a4a4, 0xaaa59090, 0x14696914,
    0x69691400, 0xa08585a0, 0xaa821414, 0x50a4a450, 0x6a5a0200, 0xa9a58000, 0x5090a0a8, 0xa8a09050, 0x24242424,
    0x00aa5500, 0x24924924, 0x24499224, 0x50a50a50, 0x500aa550, 0xaaaa4444, 0x66660000, 0xa5a0a5a0, 0x50a050a0,
    0x69286928, 0x44aaaa44, 0x66666600, 0xaa444444, 0x54a854a8, 0x95809580, 0x96969600, 0xa85454a8, 0x80959580,
    0xaa141414, 0x96960000, 0xaaaa1414, 0xa05050a0, 0xa0a5a5a0, 0x96000000, 0x40804080, 0xa9a8a9a8, 0xaaaaaa44,
    0x2a4a5254,
];

const BC7_AI0: [u8; 64] = [
    15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 2, 8, 2, 2, 8, 8, 15, 2, 8, 2, 2, 8, 8, 2, 2,
    15, 15, 6, 8, 2, 8, 15, 15, 2, 8, 2, 2, 2, 15, 15, 6, 6, 2, 6, 8, 15, 15, 2, 2, 15, 15, 15, 15, 15, 2, 2, 15,
];

const BC7_AI1: [u8; 64] = [
    3, 3, 15, 15, 8, 3, 15, 15, 8, 8, 6, 6, 6, 5, 3, 3, 3, 3, 8, 15, 3, 3, 6, 10, 5, 8, 8, 6, 8, 5, 15, 15, 8, 15, 3,
    5, 6, 10, 8, 15, 15, 3, 15, 5, 15, 15, 15, 15, 3, 15, 5, 5, 5, 8, 5, 10, 5, 10, 8, 13, 15, 12, 3, 3,
];

const BC7_AI2: [u8; 64] = [
    15, 8, 8, 3, 15, 15, 3, 8, 15, 15, 15, 15, 15, 15, 15, 8, 15, 8, 15, 3, 15, 8, 15, 8, 3, 15, 6, 10, 15, 15, 10, 8,
    15, 3, 15, 10, 10, 8, 9, 10, 6, 15, 8, 15, 3, 6, 6, 8, 15, 3, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 3, 15, 15, 8,
];

// 重みの表（BcnDecode.c の bc7_weights2・3・4。引く番号は 2・3・4 ビットなので、後ろの 0 は使わない）
const BC7_WEIGHTS2: [u8; 16] = [0, 21, 43, 64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
const BC7_WEIGHTS3: [u8; 16] = [0, 9, 18, 27, 37, 46, 55, 64, 0, 0, 0, 0, 0, 0, 0, 0];
const BC7_WEIGHTS4: [u8; 16] = [0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64];

fn bc7_weights(n: u8) -> &'static [u8; 16] {
    match n {
        2 => &BC7_WEIGHTS2,
        3 => &BC7_WEIGHTS3,
        _ => &BC7_WEIGHTS4,
    }
}

/// get_bits と同じ（塊の 16 バイトを小さい端からの 128 ビットの整数にして取り出す。BC7 の各形は合わせて 128 ビット
/// ちょうどで、Pillow の get_bits も塊の外は読まない）。
#[inline(always)]
fn get_bits(src: u128, bit: usize, count: u8) -> u8 {
    if count == 0 || bit >= 128 {
        return 0;
    }
    (((src >> bit) as u32) & ((1u32 << count) - 1)) as u8
}

#[inline]
fn expand_quantized(v: u8, bits: u8) -> u8 {
    let v = ((v as u32) << (8 - bits as u32)) as u8;
    v | ((v as u32 >> bits as u32) as u8)
}

#[inline]
fn bc7_lerp(e0: Rgba, e1: Rgba, s0: u8, s1: u8) -> Rgba {
    let (s0, s1) = (s0 as u32, s1 as u32);
    let t0 = 64 - s0;
    let t1 = 64 - s1;
    Rgba {
        r: ((t0 * e0.r as u32 + s0 * e1.r as u32 + 32) >> 6) as u8,
        g: ((t0 * e0.g as u32 + s0 * e1.g as u32 + 32) >> 6) as u8,
        b: ((t0 * e0.b as u32 + s0 * e1.b as u32 + 32) >> 6) as u8,
        a: ((t1 * e0.a as u32 + s1 * e1.a as u32 + 32) >> 6) as u8,
    }
}

fn decode_bc7_block(col: &mut [Rgba; 16], block: &[u8]) {
    let mut bytes = [0u8; 16];
    bytes.copy_from_slice(&block[..16]);
    let src = u128::from_le_bytes(bytes);
    let first = bytes[0];
    if first == 0 {
        for pixel in col.iter_mut() {
            *pixel = Rgba { r: 0, g: 0, b: 0, a: 255 };
        }
        return;
    }
    let mut bit = 0usize;
    while first & (1u8 << bit) == 0 {
        bit += 1;
    }
    bit += 1;
    let mode = bit - 1;
    let info = &BC7_MODES[mode];
    let mut cb = info.cb;
    let mut ab = info.ab;
    let cw = bc7_weights(info.ib);
    let aw = bc7_weights(if ab != 0 && info.ib2 != 0 { info.ib2 } else { info.ib });
    let partition = get_bits(src, bit, info.pb);
    bit += info.pb as usize;
    let rotation = get_bits(src, bit, info.rb);
    bit += info.rb as usize;
    let index_sel = get_bits(src, bit, info.isb);
    bit += info.isb as usize;
    let numep = (info.ns as usize) << 1;
    let mut endpoints = [Rgba::default(); 6];
    for i in 0..numep {
        endpoints[i].r = get_bits(src, bit, cb);
        bit += cb as usize;
    }
    for i in 0..numep {
        endpoints[i].g = get_bits(src, bit, cb);
        bit += cb as usize;
    }
    for i in 0..numep {
        endpoints[i].b = get_bits(src, bit, cb);
        bit += cb as usize;
    }
    for i in 0..numep {
        if ab != 0 {
            endpoints[i].a = get_bits(src, bit, ab);
            bit += ab as usize;
        } else {
            endpoints[i].a = 255;
        }
    }
    #[inline]
    fn assign_p(x: &mut u8, val: u8) {
        *x = (((*x as u32) << 1) | val as u32) as u8;
    }
    if info.epb != 0 {
        cb += 1;
        if ab != 0 {
            ab += 1;
        }
        for i in 0..numep {
            let val = get_bits(src, bit, 1);
            bit += 1;
            assign_p(&mut endpoints[i].r, val);
            assign_p(&mut endpoints[i].g, val);
            assign_p(&mut endpoints[i].b, val);
            if ab != 0 {
                assign_p(&mut endpoints[i].a, val);
            }
        }
    }
    if info.spb != 0 {
        cb += 1;
        if ab != 0 {
            ab += 1;
        }
        let mut i = 0;
        while i < numep {
            let val = get_bits(src, bit, 1);
            bit += 1;
            for j in 0..2 {
                assign_p(&mut endpoints[i + j].r, val);
                assign_p(&mut endpoints[i + j].g, val);
                assign_p(&mut endpoints[i + j].b, val);
                if ab != 0 {
                    assign_p(&mut endpoints[i + j].a, val);
                }
            }
            i += 2;
        }
    }
    for i in 0..numep {
        endpoints[i].r = expand_quantized(endpoints[i].r, cb);
        endpoints[i].g = expand_quantized(endpoints[i].g, cb);
        endpoints[i].b = expand_quantized(endpoints[i].b, cb);
        if ab != 0 {
            endpoints[i].a = expand_quantized(endpoints[i].a, ab);
        }
    }
    let mut cibit = bit;
    let mut aibit = cibit + 16 * info.ib as usize - info.ns as usize;
    // 塊の中の分け方（subset）と目印の画素（anchor。ビットが 1 つ少ない）は、塊ごとに 1 回だけ求める
    let p = partition as usize;
    let (subsets, step, mask): (u32, usize, u32) = match info.ns {
        2 => (BC7_SI2[p] as u32, 1, 1),
        3 => (BC7_SI3[p], 2, 3),
        _ => (0, 0, 0),
    };
    let (anchor1, anchor2) = match info.ns {
        2 => (BC7_AI0[p] as usize, 16usize),
        3 => (BC7_AI1[p] as usize, BC7_AI2[p] as usize),
        _ => (16usize, 16usize),
    };
    let with_alpha_index = ab != 0 && info.ib2 != 0;
    for i in 0..16 {
        let s = (((subsets >> (step * i)) & mask) as usize) << 1;
        let ib = if i == 0 || i == anchor1 || i == anchor2 { info.ib - 1 } else { info.ib };
        let i0 = get_bits(src, cibit, ib) as usize & 15;
        cibit += ib as usize;
        let (e0, e1) = (endpoints[s], endpoints[s + 1]);
        let mut pixel = if with_alpha_index {
            let ib2 = if i == 0 { info.ib2 - 1 } else { info.ib2 };
            let i1 = get_bits(src, aibit, ib2) as usize & 15;
            aibit += ib2 as usize;
            if index_sel != 0 {
                bc7_lerp(e0, e1, aw[i1], cw[i0])
            } else {
                bc7_lerp(e0, e1, cw[i0], aw[i1])
            }
        } else {
            bc7_lerp(e0, e1, cw[i0], cw[i0])
        };
        match rotation {
            1 => core::mem::swap(&mut pixel.r, &mut pixel.a),
            2 => core::mem::swap(&mut pixel.g, &mut pixel.a),
            3 => core::mem::swap(&mut pixel.b, &mut pixel.a),
            _ => {}
        }
        col[i] = pixel;
    }
}

// ---- 画像全体の復号 ----

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Kind {
    Bc4,
    Bc5,
    Bc5Signed,
    Bc7,
    Rgba8,
    Bc1,
    Bc3,
    Bc4Signed,
    R8,
}

/// SwatchBin の形式の番号（fh6_swatch.decode_swatch_image の DXGI の対応と同じ）。
/// 0 は BC1（DXGI 71。2026-11-29 まで BC4 と取り違えていた）、2 は BC3（77）、3 は BC4（80）、4 は符号つきの BC4（81）、
/// 19 は非圧縮の 1 チャンネル R8（61）。
fn kind_of(encoding: i64) -> Option<Kind> {
    match encoding {
        0 => Some(Kind::Bc1),
        2 => Some(Kind::Bc3),
        3 => Some(Kind::Bc4),
        4 => Some(Kind::Bc4Signed),
        5 => Some(Kind::Bc5),
        6 => Some(Kind::Bc5Signed),
        9 => Some(Kind::Bc7),
        13 => Some(Kind::Rgba8),
        19 => Some(Kind::R8),
        _ => None,
    }
}

/// Python の round（偶数への丸め）と同じ。0 以上で 2 の 52 乗より小さい有限の値だけ。
#[inline]
fn round_half_even(x: f64) -> f64 {
    let f = (x as u64) as f64;
    let diff = x - f;
    if diff > 0.5 {
        f + 1.0
    } else if diff < 0.5 {
        f
    } else if (f as u64) % 2 == 0 {
        f
    } else {
        f + 1.0
    }
}

#[inline]
fn sqrt(x: f64) -> f64 {
    // SSE2 の平方根（IEEE 754 の正しい丸め。Python の math.sqrt と同じ値）
    unsafe {
        use core::arch::x86_64::{_mm_cvtsd_f64, _mm_set_sd, _mm_sqrt_sd};
        let v = _mm_set_sd(x);
        _mm_cvtsd_f64(_mm_sqrt_sd(v, v))
    }
}

/// fh6_swatch._normal_tables と同じ表（R・G の表 256、B の表 256×256）。
fn normal_tables(signed: bool, xy: &mut [u8; 256], z: &mut Vec<u8>) -> bool {
    let mut axis = [0.0f64; 256];
    for (value, slot) in axis.iter_mut().enumerate() {
        let v = value as f64;
        *slot = if signed {
            let t = (v - 128.0) / 127.0;
            // max(-1.0, min(1.0, t))
            let m = if t < 1.0 { t } else { 1.0 };
            if m > -1.0 { m } else { -1.0 }
        } else {
            v / 127.5 - 1.0
        };
    }
    for value in 0..256 {
        xy[value] = round_half_even((axis[value] * 0.5 + 0.5) * 255.0) as u8;
    }
    if z.try_reserve_exact(65536).is_err() {
        return false;
    }
    z.clear();
    for r in 0..256 {
        let x = axis[r];
        for g in 0..256 {
            let y = axis[g];
            let t = 1.0 - x * x - y * y;
            let s = sqrt(if t > 0.0 { t } else { 0.0 });
            z.push(round_half_even((s * 0.5 + 0.5) * 255.0) as u8);
        }
    }
    true
}

pub(crate) struct Surface<'a> {
    pub(crate) kind: Kind,
    pub(crate) width: usize,
    pub(crate) height: usize,
    pub(crate) pixels: &'a [u8],
}

/// 復号できる画像の情報。できなければ 0 以外（10 形式、11 並べ替え、12 画素の範囲、13 大きさ、14 画素が足りない、
/// 1・2 は見出しの読み取りの失敗）。
pub(crate) fn surface(data: &[u8]) -> Result<Surface<'_>, i32> {
    let mut info = SwatchInfo {
        version_major: 0,
        version_minor: 0,
        entry_count: 0,
        width: 0,
        height: 0,
        tiled: 0,
        encoding: 0,
        pixel_offset: 0,
        pixel_size: 0,
        pixel_range_valid: 0,
        reserved: 0,
    };
    let status = probe(data, &mut info);
    if status != 0 {
        return Err(status);
    }
    if info.pixel_range_valid == 0 {
        return Err(12);
    }
    if info.tiled != 0 {
        return Err(11);
    }
    let kind = match kind_of(info.encoding) {
        Some(kind) => kind,
        None => return Err(10),
    };
    let (width, height) = (info.width as u64, info.height as u64);
    if width == 0 || height == 0 || width * height > MAX_PIXELS {
        return Err(13);
    }
    let blocks = ((width + 3) / 4) * ((height + 3) / 4);
    let needed = match kind {
        Kind::Bc1 | Kind::Bc4 | Kind::Bc4Signed => blocks * 8,
        Kind::Bc3 | Kind::Bc5 | Kind::Bc5Signed | Kind::Bc7 => blocks * 16,
        Kind::Rgba8 => width * height * 4,
        Kind::R8 => width * height,
    };
    if info.pixel_size < needed {
        return Err(14);
    }
    let start = info.pixel_offset as usize;
    let end = start + info.pixel_size as usize;
    Ok(Surface { kind, width: width as usize, height: height as usize, pixels: &data[start..end] })
}

/// 塊ごとの復号（Pillow で開いて RGBA に convert したときと同じ値。BC4 は (l,l,l,255)、BC5 は (r,g,0,255)、符号つきの
/// BC5 は (r,g,128,255)）。normals なら BC5 の画素を法線（xy[r], xy[g], z）にする。
/// f には塊の左上の位置と 16 画素を渡す（RGBA8 は 4×4 の塊に分けて渡し、範囲の外の画素は 0）。
pub(crate) fn for_each_block<F: FnMut(usize, usize, &[Rgba; 16])>(surface: &Surface, normals: bool, mut f: F) -> bool {
    let (width, height) = (surface.width, surface.height);
    let blocks_x = (width + 3) / 4;
    let blocks_y = (height + 3) / 4;
    let mut xy = [0u8; 256];
    let mut z: Vec<u8> = Vec::new();
    let normals = normals && matches!(surface.kind, Kind::Bc5 | Kind::Bc5Signed);
    if normals && !normal_tables(surface.kind == Kind::Bc5Signed, &mut xy, &mut z) {
        return false;
    }
    let block_bytes = match surface.kind {
        Kind::Bc1 | Kind::Bc4 | Kind::Bc4Signed => 8,
        _ => 16,
    };
    let mut col = [Rgba::default(); 16];
    for by in 0..blocks_y {
        for bx in 0..blocks_x {
            match surface.kind {
                Kind::R8 => {
                    // 1 チャンネルの非圧縮（Pillow の L を RGBA にしたのと同じ (l,l,l,255)）。範囲の外の画素は 0
                    for j in 0..4 {
                        for i in 0..4 {
                            let (x, y) = (bx * 4 + i, by * 4 + j);
                            col[j * 4 + i] = if x < width && y < height {
                                let l = surface.pixels[y * width + x];
                                Rgba { r: l, g: l, b: l, a: 255 }
                            } else {
                                Rgba::default()
                            };
                        }
                    }
                }
                Kind::Bc1 => {
                    let at = (by * blocks_x + bx) * block_bytes;
                    decode_bc1_color(&mut col, &surface.pixels[at..at + 8], false);
                }
                Kind::Bc3 => {
                    let at = (by * blocks_x + bx) * block_bytes;
                    let block = &surface.pixels[at..at + 16];
                    decode_bc1_color(&mut col, &block[8..16], true);
                    decode_bc3_alpha(&mut col, &block[..8], 3, false);
                }
                Kind::Bc4Signed => {
                    // 符号つきの BC4：符号つきの BC5 と同じく、端の値に 128 を足してから補う（-1〜1 を 0〜255 へ）
                    let at = (by * blocks_x + bx) * block_bytes;
                    decode_bc3_alpha(&mut col, &surface.pixels[at..at + 8], 0, true);
                    for pixel in col.iter_mut() {
                        *pixel = Rgba { r: pixel.r, g: pixel.r, b: pixel.r, a: 255 };
                    }
                }
                Kind::Rgba8 => {
                    for j in 0..4 {
                        for i in 0..4 {
                            let (x, y) = (bx * 4 + i, by * 4 + j);
                            col[j * 4 + i] = if x < width && y < height {
                                let o = (y * width + x) * 4;
                                let p = &surface.pixels[o..o + 4];
                                Rgba { r: p[0], g: p[1], b: p[2], a: p[3] }
                            } else {
                                Rgba::default()
                            };
                        }
                    }
                }
                Kind::Bc4 => {
                    let at = (by * blocks_x + bx) * block_bytes;
                    decode_bc3_alpha(&mut col, &surface.pixels[at..at + 8], 0, false);
                    for pixel in col.iter_mut() {
                        *pixel = Rgba { r: pixel.r, g: pixel.r, b: pixel.r, a: 255 };
                    }
                }
                Kind::Bc5 | Kind::Bc5Signed => {
                    let at = (by * blocks_x + bx) * block_bytes;
                    let block = &surface.pixels[at..at + 16];
                    let sign = surface.kind == Kind::Bc5Signed;
                    let fill = if sign { 128u8 } else { 0u8 };
                    for pixel in col.iter_mut() {
                        *pixel = Rgba { r: fill, g: fill, b: fill, a: fill };
                    }
                    decode_bc3_alpha(&mut col, &block[..8], 0, sign);
                    decode_bc3_alpha(&mut col, &block[8..16], 1, sign);
                    for pixel in col.iter_mut() {
                        pixel.a = 255;
                        if normals {
                            let (r, g) = (pixel.r as usize, pixel.g as usize);
                            pixel.r = xy[r];
                            pixel.g = xy[g];
                            pixel.b = z[r * 256 + g];
                        }
                    }
                }
                Kind::Bc7 => {
                    let at = (by * blocks_x + bx) * block_bytes;
                    decode_bc7_block(&mut col, &surface.pixels[at..at + 16]);
                }
            }
            f(bx * 4, by * 4, &col);
        }
    }
    true
}

/// 塊の画素を、幅 × 高さ × channels（3 RGB・4 RGBA）の出力へ書く（範囲の中の画素だけ。Pillow の put_block と同じ）。
fn decode_into(surface: &Surface, normals: bool, channels: usize, out: &mut [u8]) -> bool {
    let (width, height) = (surface.width, surface.height);
    if surface.kind == Kind::Rgba8 {
        let pixels = &surface.pixels[..width * height * 4];
        if channels == 4 {
            out.copy_from_slice(pixels);
        } else {
            for (dst, src) in out.chunks_exact_mut(3).zip(pixels.chunks_exact(4)) {
                dst.copy_from_slice(&src[..3]);
            }
        }
        return true;
    }
    if surface.kind == Kind::R8 {
        for (dst, &l) in out.chunks_exact_mut(channels).zip(surface.pixels[..width * height].iter()) {
            dst[0] = l;
            dst[1] = l;
            dst[2] = l;
            if channels == 4 {
                dst[3] = 255;
            }
        }
        return true;
    }
    for_each_block(surface, normals, |x0, y0, col| {
        for j in 0..4 {
            let y = y0 + j;
            if y >= height {
                break;
            }
            let row = y * width;
            for i in 0..4 {
                let x = x0 + i;
                if x >= width {
                    break;
                }
                let pixel = col[j * 4 + i];
                let o = (row + x) * channels;
                out[o] = pixel.r;
                out[o + 1] = pixel.g;
                out[o + 2] = pixel.b;
                if channels == 4 {
                    out[o + 3] = pixel.a;
                }
            }
        }
    })
}

/// 復号の結果の形（Python に返す）。
#[repr(C)]
pub struct DecodeInfo {
    pub width: u32,
    pub height: u32,
    pub channels: u32,
    pub kind: u32, // 0 BC4、1 BC5、2 符号つき BC5、3 BC7、4 RGBA8、5 BC1、6 BC3、7 符号つき BC4、8 R8
}

fn kind_code(kind: Kind) -> u32 {
    match kind {
        Kind::Bc4 => 0,
        Kind::Bc5 => 1,
        Kind::Bc5Signed => 2,
        Kind::Bc7 => 3,
        Kind::Rgba8 => 4,
        Kind::Bc1 => 5,
        Kind::Bc3 => 6,
        Kind::Bc4Signed => 7,
        Kind::R8 => 8,
    }
}

/// SwatchBin の一番上の段を復号する。
///
/// channels：3 なら RGB、4 なら RGBA（Pillow の convert("RGB")・convert("RGBA") と同じ値）。
/// flags の bit0：BC5 を法線にする（fh6_swatch.decode_swatch_image と同じ。このときは常に RGB）。
/// 先に out を null にして呼ぶと、info に大きさだけを入れて 15 を返す（out の大きさ = 幅 × 高さ × チャンネル数）。
/// 戻り値：0 成功。1・2 見出し、10〜14 扱わない画像（surface）、15 大きさだけ、16 out が小さい、17 割り当て、3 引数。
///
/// # Safety
/// data は len バイト、out は out_len バイト（null も可）、info は DecodeInfo 1 つ分の書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_decode(
    data: *const u8,
    len: usize,
    channels: u32,
    flags: u32,
    out: *mut u8,
    out_len: usize,
    info: *mut DecodeInfo,
) -> i32 {
    if data.is_null() || info.is_null() || !(channels == 3 || channels == 4) {
        return 3;
    }
    let data = core::slice::from_raw_parts(data, len);
    let surface = match surface(data) {
        Ok(surface) => surface,
        Err(code) => return code,
    };
    let normals = flags & 1 != 0 && matches!(surface.kind, Kind::Bc5 | Kind::Bc5Signed);
    let channels = if normals { 3 } else { channels } as usize;
    let info = &mut *info;
    info.width = surface.width as u32;
    info.height = surface.height as u32;
    info.channels = channels as u32;
    info.kind = kind_code(surface.kind);
    let size = surface.width * surface.height * channels;
    if out.is_null() {
        return 15;
    }
    if out_len < size {
        return 16;
    }
    let out = core::slice::from_raw_parts_mut(out, size);
    if decode_into(&surface, normals, channels, out) { 0 } else { 17 }
}

/// SwatchBin の一番上の段を RGB に復号し、R・G・B の各値（0〜255）の個数を counts（3 × 256）に数える。
/// flags の bit0：BC5 を法線にする。戻り値は lo4_swatch_decode と同じ（15・16 は無い）。
///
/// # Safety
/// data は len バイト、counts は u64 の 768 個、info は DecodeInfo 1 つ分の書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_histogram(
    data: *const u8,
    len: usize,
    flags: u32,
    counts: *mut u64,
    info: *mut DecodeInfo,
) -> i32 {
    if data.is_null() || counts.is_null() || info.is_null() {
        return 3;
    }
    let data = core::slice::from_raw_parts(data, len);
    let surface = match surface(data) {
        Ok(surface) => surface,
        Err(code) => return code,
    };
    let normals = flags & 1 != 0 && matches!(surface.kind, Kind::Bc5 | Kind::Bc5Signed);
    let info = &mut *info;
    info.width = surface.width as u32;
    info.height = surface.height as u32;
    info.channels = 3;
    info.kind = kind_code(surface.kind);
    let counts = core::slice::from_raw_parts_mut(counts, 768);
    for value in counts.iter_mut() {
        *value = 0;
    }
    let (width, height) = (surface.width, surface.height);
    let mut red = [0u64; 256];
    let mut green = [0u64; 256];
    let mut blue = [0u64; 256];
    let done = for_each_block(&surface, normals, |x0, y0, col| {
        let full = x0 + 4 <= width && y0 + 4 <= height;
        for (index, pixel) in col.iter().enumerate() {
            if !full && (x0 + index % 4 >= width || y0 + index / 4 >= height) {
                continue;
            }
            red[pixel.r as usize] += 1;
            green[pixel.g as usize] += 1;
            blue[pixel.b as usize] += 1;
        }
    });
    if !done {
        return 17;
    }
    counts[..256].copy_from_slice(&red);
    counts[256..512].copy_from_slice(&green);
    counts[512..].copy_from_slice(&blue);
    0
}

/// 試験用：法線の表（signed が 0 以外なら符号つき）を xy（256）と z（65536）に書く。0 成功。
///
/// # Safety
/// xy は 256 バイト、z は 65536 バイトの書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_normal_tables(signed: i32, xy: *mut u8, z: *mut u8) -> i32 {
    if xy.is_null() || z.is_null() {
        return 3;
    }
    let mut table = [0u8; 256];
    let mut zs: Vec<u8> = Vec::new();
    if !normal_tables(signed != 0, &mut table, &mut zs) {
        return 17;
    }
    core::slice::from_raw_parts_mut(xy, 256).copy_from_slice(&table);
    core::slice::from_raw_parts_mut(z, 65536).copy_from_slice(&zs);
    0
}
