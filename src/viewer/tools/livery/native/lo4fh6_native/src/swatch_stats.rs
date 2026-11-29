//! ゲームの画像（SwatchBin）の一番上の段の、画素の集計（2026-11-28）。
//!
//! 部品の色の解析（tools/livery/body_trim_default_color.py）が、復号した画素を Python のバイト列・numpy の配列に
//! してから求めていた値を、復号しながら数える（画素のバイト列を Python に渡さない）。復号は swatch.rs と同じ画素。
//!
//! - lo4_swatch_alpha_means：透明度で重みを付けた線形の平均（R・G・B）と、平均の不透明度
//!   （_alpha_weighted_means と同じ式）。画素を (色の値, 透明度) の組ごとに整数で数え、決まった順で足す。
//!   今までの numpy の内積は、足す順が BLAS の実装（CPU の種類）で変わる。ここは順が決まっているので、どの PC でも
//!   同じ値になる。今までの値との違いは、浮動小数の最後の桁の程度。
//! - lo4_swatch_histogram_rgba：R・G・B・A の各値（0〜255）の個数。lo4_swatch_histogram（R・G・B）に A を足したもの。
//!   1 回の復号で、色の平均（R・G・B の度数分布）と、切り抜きの有無（A や R の最小の値）の両方に使う。整数なので、
//!   今までの値（度数分布・part_material_fields.channel_summary の最小）と同じ。
//!
//! 扱わない画像は 0 以外を返す。呼び出し側は今までの Python の処理で求め直す。

use alloc::vec;
use alloc::vec::Vec;

use crate::swatch::{for_each_block, surface, Kind, Rgba, Surface};

/// 範囲の中の画素ごとに f を呼ぶ（BC の塊の、画像の外にはみ出た画素は渡さない）。
fn for_each_pixel<F: FnMut(&Rgba)>(surface: &Surface, normals: bool, mut f: F) -> bool {
    let (width, height) = (surface.width, surface.height);
    if surface.kind == Kind::Rgba8 {
        for p in surface.pixels[..width * height * 4].chunks_exact(4) {
            f(&Rgba { r: p[0], g: p[1], b: p[2], a: p[3] });
        }
        return true;
    }
    for_each_block(surface, normals, |x0, y0, col| {
        if x0 + 4 <= width && y0 + 4 <= height {
            for pixel in col.iter() {
                f(pixel);
            }
        } else {
            for (index, pixel) in col.iter().enumerate() {
                if x0 + index % 4 < width && y0 + index / 4 < height {
                    f(pixel);
                }
            }
        }
    })
}

/// 透明度で重みを付けた線形の平均と、平均の不透明度。
///
/// table：8 ビットの値（0〜255）ごとの線形の値（Python の _srgb_to_linear_table。べき乗の計算を Python と同じに
/// するため、表は Python から受け取る）。out：平均の R・G・B と、平均の不透明度の 4 つ。
/// 復号は法線にしない RGBA（BC4・BC7・RGBA8 だけ。BC5 は 10 を返す）。
/// 戻り値：0 成功。20 は重みが 0（全部が透明。今までの処理も値なし）。1・2 見出し、10〜14 扱わない画像、
/// 17 割り当て、3 引数。
///
/// # Safety
/// data は len バイト、table は f64 の 256 個、out は f64 の 4 個の書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_alpha_means(data: *const u8, len: usize, table: *const f64, out: *mut f64) -> i32 {
    if data.is_null() || table.is_null() || out.is_null() {
        return 3;
    }
    let data = core::slice::from_raw_parts(data, len);
    let table = core::slice::from_raw_parts(table, 256);
    let out = core::slice::from_raw_parts_mut(out, 4);
    let surface = match surface(data) {
        Ok(surface) => surface,
        Err(code) => return code,
    };
    if matches!(surface.kind, Kind::Bc5 | Kind::Bc5Signed) {
        return 10;
    }
    // (色の値 × 256 + 透明度) ごとの個数を、チャンネルごとに数える
    let mut red: Vec<u32> = vec![0u32; 65536];
    let mut green: Vec<u32> = vec![0u32; 65536];
    let mut blue: Vec<u32> = vec![0u32; 65536];
    let mut alpha_sum: u64 = 0;
    let done = for_each_pixel(&surface, false, |pixel| {
        let a = pixel.a as usize;
        alpha_sum += a as u64;
        red[(pixel.r as usize) << 8 | a] += 1;
        green[(pixel.g as usize) << 8 | a] += 1;
        blue[(pixel.b as usize) << 8 | a] += 1;
    });
    if !done {
        return 17;
    }
    let count = (surface.width * surface.height) as f64;
    let weight = alpha_sum as f64 / 255.0;
    if !(weight > 0.0) {
        return 20;
    }
    let mut alpha = [0f64; 256];
    for (a, value) in alpha.iter_mut().enumerate() {
        *value = a as f64 / 255.0;
    }
    for (channel, counts) in [&red, &green, &blue].iter().enumerate() {
        let mut sum = 0f64;
        for v in 0..256usize {
            let linear = table[v];
            let row = &counts[v << 8..(v << 8) + 256];
            for a in 1..256usize {
                let n = row[a];
                if n != 0 {
                    sum += linear * alpha[a] * n as f64;
                }
            }
        }
        out[channel] = sum / weight;
    }
    out[3] = weight / count;
    0
}

/// R・G・B・A の各値（0〜255）の個数を counts（4 × 256）に数える。
///
/// 復号は fh6_swatch.decode_swatch_image の RGBA と同じ（flags の bit0 で BC5 を法線の RGB にする。BC5 は A が無く、
/// A の個数は全部 0 のまま）。shape：幅・高さ・チャンネルの数（BC5 は 3、ほかは 4）の 3 つ。
/// 戻り値：0 成功。1・2 見出し、10〜14 扱わない画像、17 割り当て、3 引数。
///
/// # Safety
/// data は len バイト、counts は u64 の 1024 個、shape は u32 の 3 個の書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_swatch_histogram_rgba(
    data: *const u8,
    len: usize,
    flags: u32,
    counts: *mut u64,
    shape: *mut u32,
) -> i32 {
    if data.is_null() || counts.is_null() || shape.is_null() {
        return 3;
    }
    let data = core::slice::from_raw_parts(data, len);
    let counts = core::slice::from_raw_parts_mut(counts, 1024);
    let shape = core::slice::from_raw_parts_mut(shape, 3);
    let surface = match surface(data) {
        Ok(surface) => surface,
        Err(code) => return code,
    };
    let two_channel = matches!(surface.kind, Kind::Bc5 | Kind::Bc5Signed);
    let normals = flags & 1 != 0 && two_channel;
    let mut red = [0u64; 256];
    let mut green = [0u64; 256];
    let mut blue = [0u64; 256];
    let mut alpha = [0u64; 256];
    let done = for_each_pixel(&surface, normals, |pixel| {
        red[pixel.r as usize] += 1;
        green[pixel.g as usize] += 1;
        blue[pixel.b as usize] += 1;
        alpha[pixel.a as usize] += 1;
    });
    if !done {
        return 17;
    }
    counts[..256].copy_from_slice(&red);
    counts[256..512].copy_from_slice(&green);
    counts[512..768].copy_from_slice(&blue);
    if two_channel {
        for value in counts[768..].iter_mut() {
            *value = 0;
        }
    } else {
        counts[768..].copy_from_slice(&alpha);
    }
    shape[0] = surface.width as u32;
    shape[1] = surface.height as u32;
    shape[2] = if two_channel { 3 } else { 4 };
    0
}
