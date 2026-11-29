//! 原本タイヤの段の UV の合わせ（2026-11-23、タイヤの段の後半）。
//!
//! tools/livery/source_tire_mesh_uv_affine.mesh_affines が、原本 ModelBin の MeshBlob と車体の GLB のタイヤの
//! primitive が同じ物かを決めるときの計算を、1 回の呼び出しで行う。Python から呼ぶ入口は
//! tools/livery/native_tire_uv.py。Python の処理（source_tire_uv_bridge._attrs と、その後の np.allclose）では、
//! 頂点ごとに memoryview を切って struct.unpack していたので、タイヤ 12 個 × UV 4 ch × 数千頂点の Python の
//! 繰り返しが 1 台あたり約 30 ms かかっていた。
//!
//! 行うこと（_attrs と同じ順・同じ判定）：
//! - 索引バッファーのこのメッシュの番号（16 か 32 ビット）を読み、最小（first）と、最大 − 最小 + 1（count）を求める。
//! - count が GLB の UV の頂点数と違えば「合わない」。
//! - UV の ch ごとに、頂点 first + 行 + indexed_vertex_offset の R16G16_UNORM（DXGI 35）を読み、u16 / 65535 を
//!   32 ビットの小数（numpy の float32 の割り算と同じ丸め）にして、GLB の UV（float32）と |差| <= 1e-6 で比べる。
//!   1 つでも外れれば「合わない」（np.allclose(atol=1e-6, rtol=0) と同じ。NaN・無限は合わない）。
//! - 索引が空・範囲の外・形が想定外なら 0 以外を返し、Python の処理に任せる（例外とその文言は Python が出す）。
//!
//! ModelBin の束（Blob）・頂点レイアウト・バッファーの見出しの解読は Python（wheel_morph_internal）のまま。
//! ここに渡るのは、解読済みの位置と長さだけ。

use core::slice;

/// UV の ch 1 つ分の入力（Python の native_tire_uv.TireUvChannel と同じ並び）。
#[repr(C)]
pub struct TireUvChannel {
    /// 頂点バッファーの中身（見出しを除いた raw）の先頭と長さ。
    pub data: *const u8,
    pub len: u64,
    /// 頂点 1 つの大きさ（buffer.stride か usage.stride）。
    pub stride: u64,
    /// usage.offset + 要素の位置。頂点の番号 × stride はここに足していない。
    pub base: i64,
    /// GLB の UV（float32 の [u, v] × expected_count、詰めて並ぶ）。
    pub expected: *const f32,
}

/// メッシュ 1 つ分の入力（Python の native_tire_uv.TireUvParams と同じ並び）。
#[repr(C)]
pub struct TireUvParams {
    /// 索引バッファーの raw の中の、このメッシュの最初の番号の位置（バイト）と、番号の数・幅（2 か 4）。
    pub index_offset: u64,
    pub index_count: u64,
    pub index_width: u32,
    /// UV の ch の数（channels の要素の数）。
    pub channel_count: u32,
    /// 頂点の番号に足す値（mesh.indexed_vertex_offset）。
    pub indexed_vertex_offset: i64,
    /// GLB の UV の頂点数。
    pub expected_count: u64,
    /// 許す差（np.allclose の atol。float32 で比べる）。
    pub tolerance: f32,
    pub reserved: u32,
}

/// 結果。
#[repr(C)]
pub struct TireUvResult {
    /// 1 なら全部の ch が合った。0 なら合わない（頂点数が違う・値が外れた）。
    pub matched: u32,
    /// 外れた ch（合ったとき・頂点数が違うときは -1）。
    pub mismatched_channel: i32,
    /// 番号の最小と、最大 − 最小 + 1。
    pub first: u64,
    pub count: u64,
}

const MAX_INDICES: u64 = 50_000_000;
const MAX_CHANNELS: u32 = 8;
/// R16G16_UNORM（DXGI 35）の大きさ。
const ELEMENT_SIZE: u64 = 4;

/// 索引を読んで (最小, 最大) を返す。範囲の外・幅が想定外・空なら None。
fn index_range(index: &[u8], offset: u64, count: u64, width: u32) -> Option<(u64, u64)> {
    if count == 0 || count > MAX_INDICES || (width != 2 && width != 4) {
        return None;
    }
    let end = offset.checked_add(count.checked_mul(width as u64)?)?;
    if end > index.len() as u64 {
        return None;
    }
    let start = offset as usize;
    let mut low = u64::MAX;
    let mut high = 0u64;
    if width == 2 {
        for chunk in index[start..end as usize].chunks_exact(2) {
            let value = u16::from_le_bytes([chunk[0], chunk[1]]) as u64;
            low = low.min(value);
            high = high.max(value);
        }
    } else {
        for chunk in index[start..end as usize].chunks_exact(4) {
            let value = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]) as u64;
            low = low.min(value);
            high = high.max(value);
        }
    }
    Some((low, high))
}

/// 1 つの ch の UV を GLB の UV と比べる。Some(true) 合う、Some(false) 合わない、None は範囲の外（扱えない）。
fn channel_matches(channel: &TireUvChannel, first: u64, count: u64, vertex_offset: i64, tolerance: f32) -> Option<bool> {
    if channel.data.is_null() || channel.expected.is_null() || channel.stride == 0 {
        return None;
    }
    let data = unsafe { slice::from_raw_parts(channel.data, channel.len as usize) };
    let expected = unsafe { slice::from_raw_parts(channel.expected, (count as usize) * 2) };
    let stride = channel.stride as i128;
    let mut matched = true;
    for row in 0..count {
        let vertex_id = first as i128 + row as i128 + vertex_offset as i128;
        let address = channel.base as i128 + vertex_id * stride;
        if address < 0 || address + ELEMENT_SIZE as i128 > data.len() as i128 {
            return None;
        }
        let at = address as usize;
        // u16 / 65535 を float32 で割る（numpy の float32 の配列 / 65535.0 と同じ丸め）
        let u = u16::from_le_bytes([data[at], data[at + 1]]) as f32 / 65535.0f32;
        let v = u16::from_le_bytes([data[at + 2], data[at + 3]]) as f32 / 65535.0f32;
        let row2 = (row as usize) * 2;
        // np.allclose(x, y, atol, rtol=0)：|x − y| <= atol（float32）。NaN・無限は合わない。
        if !((u - expected[row2]).abs() <= tolerance) || !((v - expected[row2 + 1]).abs() <= tolerance) {
            matched = false;
            break;
        }
    }
    Some(matched)
}

/// 原本 MeshBlob の UV と GLB の UV の合わせ。0 を返したときだけ out が有効。0 以外は扱えない入力（Python の処理へ）。
#[no_mangle]
pub unsafe extern "C" fn lo4_tire_uv_match(
    index: *const u8,
    index_len: usize,
    params: *const TireUvParams,
    channels: *const TireUvChannel,
    out: *mut TireUvResult,
) -> i32 {
    if index.is_null() || params.is_null() || channels.is_null() || out.is_null() {
        return 1;
    }
    let params = &*params;
    if params.channel_count == 0 || params.channel_count > MAX_CHANNELS || !params.tolerance.is_finite() {
        return 2;
    }
    let index = slice::from_raw_parts(index, index_len);
    let (low, high) = match index_range(index, params.index_offset, params.index_count, params.index_width) {
        Some(range) => range,
        None => return 3,
    };
    let count = high - low + 1;
    let result = &mut *out;
    result.first = low;
    result.count = count;
    result.mismatched_channel = -1;
    if count != params.expected_count {
        // Python：count != len(expected_uvs[0]) → continue
        result.matched = 0;
        return 0;
    }
    let channels = slice::from_raw_parts(channels, params.channel_count as usize);
    for (number, channel) in channels.iter().enumerate() {
        match channel_matches(channel, low, count, params.indexed_vertex_offset, params.tolerance) {
            Some(true) => {}
            Some(false) => {
                result.matched = 0;
                result.mismatched_channel = number as i32;
                return 0;
            }
            None => return 4,
        }
    }
    result.matched = 1;
    0
}
