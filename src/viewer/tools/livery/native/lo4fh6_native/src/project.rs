//! GLB の文書（JSON）の一部だけを取り出す（部品の版 8、2026-11-23）。
//!
//! 車体の GLB の文書は 4〜5 MB あり、Python の json.loads で全部を Python の値にすると 1 回 25〜30 ms かかる
//! （GIL を持ったまま）。準備では、描画の目録の仕上げの確かめ・形の段の確かめ・部品の選択肢の目録・部品の色の解析の
//! 材質の一覧などが、それぞれ全部を読み直し、使うのは部品の extras の数個の鍵だけだった。
//! ここでは、文書を読み（json.rs の parse。Python の json.loads と同じ値。扱わない形は None）、「型」で指した所だけを
//! json.dumps と同じ形の文字列にして返す。Python はその小さな文字列を json.loads で読む。
//!
//! 型（spec）の決まり：
//! - true：その値を丸ごと写す。
//! - 辞書 {鍵: 型}：値が辞書なら、値の鍵の順のまま、型にある鍵だけを残し、それぞれに型を当てる。辞書でなければ丸ごと。
//! - 要素 1 つの配列 [型]：値が配列なら、要素ごとに型を当てる。配列でなければ丸ごと。
//! - ほかの型：丸ごと。
//!
//! 取り出した値を読む Python の処理は、取り出す前の文書を読んだときと同じ結果になる（使う鍵だけを型に入れる。
//! 値が辞書・配列でないときは丸ごと写すので、型の違いによる例外も同じに出る）。

use alloc::vec::Vec;

use crate::json::{self, Value};

fn write_projected(out: &mut Vec<u8>, value: &Value<'_>, spec: &Value<'_>) -> bool {
    match (spec, value) {
        (Value::Object(fields), Value::Object(items)) => {
            out.push(b'{');
            let mut first = true;
            for (key, item) in items.iter() {
                let sub = match fields.iter().find(|(name, _)| name.as_str() == key.as_str()) {
                    Some((_, sub)) => sub,
                    None => continue,
                };
                if !first {
                    out.push(b',');
                }
                first = false;
                json::write_string(out, key.as_str());
                out.push(b':');
                if !write_projected(out, item, sub) {
                    return false;
                }
            }
            out.push(b'}');
            true
        }
        (Value::Array(subs), Value::Array(items)) if subs.len() == 1 => {
            out.push(b'[');
            for (index, item) in items.iter().enumerate() {
                if index > 0 {
                    out.push(b',');
                }
                if !write_projected(out, item, &subs[0]) {
                    return false;
                }
            }
            out.push(b']');
            true
        }
        _ => json::write_compact(out, value, true),
    }
}

/// data（JSON の本文、UTF-8。前後の空白は許す）を読み、spec（上の型、JSON）で指した所だけを json.dumps（
/// ensure_ascii=False、区切りは "," と ":"）と同じ形で out に書く。戻り値は copy_out と同じ（-1 は扱わない形）。
///
/// # Safety
/// data は len バイト、spec は spec_len バイト、out は cap バイトの領域。
#[no_mangle]
pub unsafe extern "C" fn lo4_json_project(data: *const u8, len: usize, spec: *const u8, spec_len: usize, out: *mut u8,
                                          cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() || spec.is_null() {
        return -1;
    }
    let value = match json::parse(core::slice::from_raw_parts(data, len)) {
        Some(value) => value,
        None => return -1,
    };
    let spec = match json::parse(core::slice::from_raw_parts(spec, spec_len)) {
        Some(spec) => spec,
        None => return -1,
    };
    let mut text = Vec::with_capacity(4096);
    if !write_projected(&mut text, &value, &spec) {
        return -1;
    }
    crate::glb::copy_out(&text, out, cap, needed)
}
