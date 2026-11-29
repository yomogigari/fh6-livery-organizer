//! GLB の差分（tools/livery/glb_delta.py）の計算の部分（2026-11-23）。
//!
//! Python に残すのは、ファイルの読み書き・共有の置き場（_put_shared・_get_shared）・SHA-256・zlib・目録（JSON）。
//! ここでは次の 2 つを行う。どちらも、扱えない形（GLB でない・JSON チャンクが無い・参照が範囲の外）なら
//! 結果を返さず、Python の処理に任せる（例外とその文言は Python の処理が出す）。
//!
//! - lo4_glb_delta_plan：make_delta の区切りの計算（_chunks・_views・_prefix_delta と、区画の照らし合わせ）。
//!   出来上がり（target）を [種類, 位置, 長さ] の区画に分け、自前のバイト列を作る。
//!   - 近道（_prefix_delta）：target の BIN が base の BIN をそのまま先頭に持つときは、[自前, 土台の BIN 全体, 後ろ]。
//!   - それ以外：土台の区画（bufferView）を (長さ, 中身のハッシュ) で引き、target の区画と中身が同じ（バイト列で
//!     確かめる）物を土台の参照にする。Python の SHA-1 の代わりに 64 ビットのハッシュを使うが、必ずバイト列を
//!     比べるので、同じ中身の物だけが参照になる（区切り方が Python と違うことはあってもよい。apply_delta で元に戻る）。
//!   - 共有の区画：画像の区画で shared_min 以上（shared_min が 0 なら使わない）の物は種類 "s" にする。位置には
//!     target の中の位置を書き、Python が共有の置き場に置いて SHA-256 の名前に差し替える。
//! - lo4_glb_delta_assemble：apply_delta の組み立て直し。土台・自前のバイト列・共有の区画（Python が読んで
//!   確かめ済み）から、区画の順に出来上がりを書く。
//!
//! 出力の形（lo4_glb_delta_plan の入れ物）：
//!   [近道なら 1 の u64][区画の数 n の u64][種類 i64, 位置 i64, 長さ i64] × n、続けて自前のバイト列。
//!   種類は 0 が自前（位置は自前のバイト列の中）、1 が土台（位置は土台の中）、2 が共有（位置は target の中）。

use std::collections::{HashMap, HashSet};

use crate::glb::{self, into_buffer, Buffer, BIN_CHUNK};
use crate::stage::views_values;

pub const KIND_OWN: i64 = 0;
pub const KIND_BASE: i64 = 1;
pub const KIND_SHARED: i64 = 2;

/// 区画の割り付けの途中の状態。
struct Plan {
    prefix: bool,
    segments: Vec<[i64; 3]>,
    own: Vec<u8>,
}

impl Plan {
    fn new() -> Plan {
        Plan { prefix: false, segments: Vec::new(), own: Vec::new() }
    }

    /// target[start..end] を自前のバイト列に入れる（直前も自前で続いていれば伸ばす。glb_delta.add_own と同じ）。
    fn add_own(&mut self, target: &[u8], start: usize, end: usize) {
        if end <= start {
            return;
        }
        let length = (end - start) as i64;
        let at = self.own.len() as i64;
        match self.segments.last_mut() {
            Some(last) if last[0] == KIND_OWN && last[1] + last[2] == at => last[2] += length,
            _ => self.segments.push([KIND_OWN, at, length]),
        }
        self.own.extend_from_slice(&target[start..end]);
    }

    /// 土台の position から size バイト（直前の土台の参照と続いていれば伸ばす。glb_delta.add_base と同じ）。
    fn add_base(&mut self, position: usize, size: usize) {
        let (position, size) = (position as i64, size as i64);
        match self.segments.last_mut() {
            Some(last) if last[0] == KIND_BASE && last[1] + last[2] == position => last[2] += size,
            _ => self.segments.push([KIND_BASE, position, size]),
        }
    }

    fn add_shared(&mut self, absolute: usize, size: usize) {
        self.segments.push([KIND_SHARED, absolute as i64, size as i64]);
    }

    /// 入れ物に書く形にする。
    fn into_bytes(self) -> Vec<u8> {
        let mut out = Vec::with_capacity(16 + 24 * self.segments.len() + self.own.len());
        out.extend_from_slice(&(self.prefix as u64).to_le_bytes());
        out.extend_from_slice(&(self.segments.len() as u64).to_le_bytes());
        for segment in self.segments.iter() {
            for value in segment.iter() {
                out.extend_from_slice(&value.to_le_bytes());
            }
        }
        out.extend_from_slice(&self.own);
        out
    }
}

/// glb_delta._views の結果（BIN の開始・長さ、区画の (開始, 長さ)、画像の区画の集合）。
struct Views {
    bin_start: usize,
    bin_length: usize,
    views: Vec<(usize, usize)>,
    images: HashSet<(usize, usize)>,
}

fn views(data: &[u8]) -> Option<Views> {
    let values = views_values(data)?;
    if values.len() < 4 {
        return None;
    }
    let (bin_start, bin_length) = (values[0], values[1]);
    let (n, m) = (values[2], values[3]);
    if bin_start < 0 || bin_length < 0 || n < 0 || m < 0 {
        return None;
    }
    let (n, m) = (n as usize, m as usize);
    if values.len() != 4 + 2 * (n + m) {
        return None;
    }
    let pair = |index: usize| -> Option<(usize, usize)> {
        let (start, size) = (values[4 + 2 * index], values[5 + 2 * index]);
        if start < 0 || size < 0 {
            return None;
        }
        Some((start as usize, size as usize))
    };
    let mut views = Vec::with_capacity(n);
    for index in 0..n {
        views.push(pair(index)?);
    }
    let mut images = HashSet::with_capacity(m);
    for index in n..n + m {
        images.insert(pair(index)?);
    }
    Some(Views { bin_start: bin_start as usize, bin_length: bin_length as usize, views, images })
}

fn bin_chunk(data: &[u8]) -> Option<Option<glb::Chunk>> {
    let chunks = glb::chunks(data)?;
    Some(chunks.iter().find(|c| c.kind == BIN_CHUNK).copied())
}

/// 区画の中身の 64 ビットのハッシュ（照らし合わせの索引の鍵。同じ鍵でも、使う前に必ずバイト列を比べる）。
fn content_hash(data: &[u8]) -> u64 {
    const K: u64 = 0x517c_c1b7_2722_0a95;
    let mut hash: u64 = data.len() as u64;
    let mut words = data.chunks_exact(8);
    for word in &mut words {
        let value = u64::from_le_bytes([word[0], word[1], word[2], word[3], word[4], word[5], word[6], word[7]]);
        hash = (hash.rotate_left(5) ^ value).wrapping_mul(K);
    }
    let rest = words.remainder();
    if !rest.is_empty() {
        let mut tail = [0u8; 8];
        tail[..rest.len()].copy_from_slice(rest);
        hash = (hash.rotate_left(5) ^ u64::from_le_bytes(tail)).wrapping_mul(K);
    }
    hash
}

/// 画像の区画を共有の置き場に置くか（glb_delta の `shared_store is not None and size >= SHARED_MIN_BYTES and
/// (start, size) in image_views` と同じ。shared_min が 0 なら置かない）。
fn goes_shared(views: &Views, start: usize, size: usize, shared_min: usize) -> bool {
    shared_min > 0 && size >= shared_min && views.images.contains(&(start, size))
}

/// _prefix_delta と同じ。当てはまらなければ Ok(None)、扱えない形なら Err。
fn prefix_plan(target: &[u8], base: &[u8], shared_min: usize) -> Result<Option<Plan>, ()> {
    let target_bin = match bin_chunk(target) {
        Some(chunk) => chunk,
        None => return Ok(None), // GLB でない：Python の _prefix_delta も None（その後の _views が例外を出す）
    };
    let base_bin = match bin_chunk(base) {
        Some(chunk) => chunk,
        None => return Ok(None),
    };
    let (target_bin, base_bin) = match (target_bin, base_bin) {
        (Some(t), Some(b)) if b.length > 0 && t.length >= b.length => (t, b),
        _ => return Ok(None),
    };
    let (bin_start, base_start, base_length) = (target_bin.start, base_bin.start, base_bin.length);
    if target[bin_start..bin_start + base_length] != base[base_start..base_start + base_length] {
        return Ok(None);
    }
    let info = views(target).ok_or(())?;
    let mut plan = Plan::new();
    plan.prefix = true;
    plan.add_own(target, 0, bin_start); // BIN より前（GLB の見出し・JSON チャンク・BIN の見出し）
    plan.add_base(base_start, base_length);
    let mut cursor = bin_start + base_length;
    let mut sorted = info.views.clone();
    sorted.sort_unstable();
    for &(start, size) in sorted.iter() {
        let absolute = bin_start.checked_add(start).ok_or(())?;
        if absolute < cursor {
            continue; // 土台の BIN の中の区画（と、それに重なる区画）は、土台の分で入れ済み
        }
        let end = absolute.checked_add(size).ok_or(())?;
        if end > target.len() {
            return Err(());
        }
        plan.add_own(target, cursor, absolute);
        if goes_shared(&info, start, size, shared_min) {
            plan.add_shared(absolute, size);
        } else {
            plan.add_own(target, absolute, end);
        }
        cursor = end;
    }
    plan.add_own(target, cursor, target.len());
    Ok(Some(plan))
}

/// make_delta の区画の照らし合わせ（近道が当てはまらないとき）。扱えない形なら None。
fn match_plan(target: &[u8], base: &[u8], shared_min: usize) -> Option<Plan> {
    let info = views(target)?;
    let base_info = views(base)?;
    // 土台の区画を (長さ, 中身のハッシュ) で引けるようにする（同じ中身の区画が複数あれば最初のもの）
    let mut index: HashMap<(usize, u64), usize> = HashMap::with_capacity(base_info.views.len());
    for &(start, size) in base_info.views.iter() {
        let position = base_info.bin_start.checked_add(start)?;
        let chunk = base.get(position..position.checked_add(size)?)?;
        index.entry((size, content_hash(chunk))).or_insert(position);
    }
    let mut plan = Plan::new();
    let mut cursor = 0usize;
    if info.bin_length > 0 {
        let bin_start = info.bin_start;
        plan.add_own(target, 0, bin_start); // BIN より前（GLB の見出し・JSON チャンク・BIN の見出し）
        cursor = bin_start;
        let mut sorted = info.views.clone();
        sorted.sort_unstable();
        for &(start, size) in sorted.iter() {
            let absolute = bin_start.checked_add(start)?;
            if absolute < cursor {
                continue; // 重なる区画は、前の区画で入れ済み
            }
            let end = absolute.checked_add(size)?;
            let chunk = target.get(absolute..end)?;
            plan.add_own(target, cursor, absolute);
            let found = index.get(&(size, content_hash(chunk))).copied();
            match found {
                Some(position) if base.get(position..position + size) == Some(chunk) => plan.add_base(position, size),
                _ => {
                    if goes_shared(&info, start, size, shared_min) {
                        plan.add_shared(absolute, size);
                    } else {
                        plan.add_own(target, absolute, end);
                    }
                }
            }
            cursor = end;
        }
    }
    plan.add_own(target, cursor, target.len());
    Some(plan)
}

/// make_delta の区切りの計算。入れ物（lo4_buffer_take で写し、lo4_buffer_free で捨てる）を返し、len に長さを書く。
/// 扱えない形なら null（Python の処理で作り、例外もそこで出す）。shared_min は共有の置き場に置く画像の区画の
/// 最小の大きさ（0 なら共有を使わない）。
///
/// # Safety
/// target は target_len バイト、base は base_len バイトの領域。len は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_delta_plan(target: *const u8, target_len: usize, base: *const u8, base_len: usize,
                                            shared_min: usize, len: *mut usize) -> *mut Buffer {
    if target.is_null() || base.is_null() {
        return core::ptr::null_mut();
    }
    let target = core::slice::from_raw_parts(target, target_len);
    let base = core::slice::from_raw_parts(base, base_len);
    let plan = match prefix_plan(target, base, shared_min) {
        Err(()) => return core::ptr::null_mut(),
        Ok(Some(plan)) => plan,
        Ok(None) => match match_plan(target, base, shared_min) {
            Some(plan) => plan,
            None => return core::ptr::null_mut(),
        },
    };
    into_buffer(plan.into_bytes(), len)
}

/// apply_delta の組み立て直し。segments は [種類, 位置, 長さ] × segment_count の i64（種類 2 の位置は共有の区画の
/// 番号）。out に出来上がりを書き、書いた長さを返す。-3 は out が足りない（needed に要る大きさ）、-1 は参照が
/// 範囲の外・種類が不正（Python の処理が例外を出す）。
///
/// # Safety
/// base・own は各長さの領域、blobs と blob_lens は blob_count 個（各 blobs[i] は blob_lens[i] バイト）、
/// segments は 3 × segment_count 個の i64、out は cap バイトの書ける領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_glb_delta_assemble(base: *const u8, base_len: usize, own: *const u8, own_len: usize,
                                                blobs: *const *const u8, blob_lens: *const usize, blob_count: usize,
                                                segments: *const i64, segment_count: usize,
                                                out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if base.is_null() || (own.is_null() && own_len > 0) || segments.is_null() {
        return -1;
    }
    if blob_count > 0 && (blobs.is_null() || blob_lens.is_null()) {
        return -1;
    }
    let base = core::slice::from_raw_parts(base, base_len);
    let own: &[u8] = if own_len > 0 { core::slice::from_raw_parts(own, own_len) } else { &[] };
    let (blob_pointers, blob_lengths): (&[*const u8], &[usize]) = if blob_count > 0 {
        (core::slice::from_raw_parts(blobs, blob_count), core::slice::from_raw_parts(blob_lens, blob_count))
    } else {
        (&[], &[])
    };
    let segment_values = core::slice::from_raw_parts(segments, segment_count.saturating_mul(3));
    // 先に参照を全部確かめ、出来上がりの長さを求める
    let mut total: usize = 0;
    let mut sources: Vec<&[u8]> = Vec::with_capacity(segment_count);
    for triple in segment_values.chunks_exact(3) {
        let (kind, position, length) = (triple[0], triple[1], triple[2]);
        if position < 0 || length < 0 {
            return -1;
        }
        let (position, length) = (position as usize, length as usize);
        let source: &[u8] = match kind {
            KIND_OWN => own,
            KIND_BASE => base,
            KIND_SHARED => {
                if position >= blob_count || (blob_pointers[position].is_null() && blob_lengths[position] > 0) {
                    return -1;
                }
                let blob = core::slice::from_raw_parts(blob_pointers[position], blob_lengths[position]);
                if blob.len() != length {
                    return -1;
                }
                sources.push(blob);
                total = match total.checked_add(length) {
                    Some(value) => value,
                    None => return -1,
                };
                continue;
            }
            _ => return -1,
        };
        let end = match position.checked_add(length) {
            Some(value) if value <= source.len() => value,
            _ => return -1,
        };
        sources.push(&source[position..end]);
        total = match total.checked_add(length) {
            Some(value) => value,
            None => return -1,
        };
    }
    if !needed.is_null() {
        *needed = total;
    }
    if total > cap || (out.is_null() && total > 0) {
        return -3;
    }
    let mut at = 0usize;
    for piece in sources.iter() {
        if !piece.is_empty() {
            core::ptr::copy_nonoverlapping(piece.as_ptr(), out.add(at), piece.len());
        }
        at += piece.len();
    }
    total as i64
}
