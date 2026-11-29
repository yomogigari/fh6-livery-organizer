//! Python の json と同じ結果になる JSON の読み書き（部品の版 6、2026-11-22）。
//!
//! - 読み：`json.loads` と同じ値（小数点・指数のある数は f64、ない数は整数。文字列の \u のエスケープを戻す。
//!   同じ名前の鍵・制御文字・不正な UTF-8・NaN などの定数・i64 に入らない整数は「扱わない」（None）として、
//!   呼び出し側が Python の処理に任せる）。
//! - 書き：`json.dumps(値, ensure_ascii=False, separators=(",", ":"))` と同じバイト列。小数は Python の repr
//!   （最短で元に戻る桁。指数は 10 進の位置が -4 以下か 16 より大きいとき）。文字列は `"`・`\`・制御文字だけを
//!   エスケープする（\u00XX の 16 進は小文字）。
//! - 比べ：Python の `==` と同じ（辞書は鍵の順を見ない、整数と小数は値で比べる、True は 1）。

use alloc::string::String;
use alloc::vec::Vec;
use core::fmt::Write;

/// 文字列（エスケープの無い物は元のバイト列をそのまま指す）。
#[derive(Clone, Debug)]
pub enum Str<'a> {
    Raw(&'a str),
    Owned(String),
}

impl<'a> Str<'a> {
    #[inline]
    pub fn as_str(&self) -> &str {
        match self {
            Str::Raw(text) => text,
            Str::Owned(text) => text.as_str(),
        }
    }
}

impl<'a> PartialEq<str> for Str<'a> {
    fn eq(&self, other: &str) -> bool {
        self.as_str() == other
    }
}

#[derive(Clone, Debug)]
pub enum Value<'a> {
    Null,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(Str<'a>),
    Array(Vec<Value<'a>>),
    Object(Vec<(Str<'a>, Value<'a>)>),
}

impl<'a> Value<'a> {
    pub fn get(&self, key: &str) -> Option<&Value<'a>> {
        match self {
            Value::Object(items) => items.iter().find(|(name, _)| name.as_str() == key).map(|(_, value)| value),
            _ => None,
        }
    }

    pub fn get_mut(&mut self, key: &str) -> Option<&mut Value<'a>> {
        match self {
            Value::Object(items) => items.iter_mut().find(|(name, _)| name.as_str() == key).map(|(_, value)| value),
            _ => None,
        }
    }

    pub fn as_array(&self) -> Option<&Vec<Value<'a>>> {
        match self {
            Value::Array(items) => Some(items),
            _ => None,
        }
    }

    pub fn as_array_mut(&mut self) -> Option<&mut Vec<Value<'a>>> {
        match self {
            Value::Array(items) => Some(items),
            _ => None,
        }
    }

    pub fn as_object(&self) -> Option<&Vec<(Str<'a>, Value<'a>)>> {
        match self {
            Value::Object(items) => Some(items),
            _ => None,
        }
    }

    pub fn as_object_mut(&mut self) -> Option<&mut Vec<(Str<'a>, Value<'a>)>> {
        match self {
            Value::Object(items) => Some(items),
            _ => None,
        }
    }

    pub fn as_str(&self) -> Option<&str> {
        match self {
            Value::Str(text) => Some(text.as_str()),
            _ => None,
        }
    }

    /// Python の `type(x) is int`（真偽値は含まない）。
    pub fn as_exact_int(&self) -> Option<i64> {
        match self {
            Value::Int(value) => Some(*value),
            _ => None,
        }
    }

    pub fn is_true(&self) -> bool {
        matches!(self, Value::Bool(true))
    }

    pub fn is_false(&self) -> bool {
        matches!(self, Value::Bool(false))
    }

    /// Python の真偽の判定（`if x:`・`x or y`）。
    pub fn truthy(&self) -> bool {
        match self {
            Value::Null => false,
            Value::Bool(value) => *value,
            Value::Int(value) => *value != 0,
            Value::Float(value) => *value != 0.0,
            Value::Str(text) => !text.as_str().is_empty(),
            Value::Array(items) => !items.is_empty(),
            Value::Object(items) => !items.is_empty(),
        }
    }

    /// 鍵を足すか置き換える（Python の `d[k] = v`。あれば位置はそのまま）。
    pub fn set(&mut self, key: Str<'a>, value: Value<'a>) -> bool {
        match self {
            Value::Object(items) => {
                if let Some(slot) = items.iter_mut().find(|(name, _)| name.as_str() == key.as_str()) {
                    slot.1 = value;
                } else {
                    items.push((key, value));
                }
                true
            }
            _ => false,
        }
    }

    /// 鍵の値を取り出し、位置には None を残す（あとで set で同じ位置に戻す）。
    pub fn remove_keep_slot(&mut self, key: &str) -> Option<Value<'a>> {
        let slot = self.get_mut(key)?;
        Some(core::mem::replace(slot, Value::Null))
    }

    /// 鍵を除く（Python の `d.pop(k)`）。あれば値を返す。
    pub fn remove(&mut self, key: &str) -> Option<Value<'a>> {
        match self {
            Value::Object(items) => {
                let index = items.iter().position(|(name, _)| name.as_str() == key)?;
                Some(items.remove(index).1)
            }
            _ => None,
        }
    }
}

// ---- 読み ----

struct Parser<'a> {
    text: &'a str,
    bytes: &'a [u8],
    at: usize,
    depth: usize,
    // 読みかけの配列・辞書の中身（入れ子の分も積む）。閉じたときに丁度の大きさの Vec へ移す
    values: Vec<Value<'a>>,
    members: Vec<(Str<'a>, Value<'a>)>,
    // 元の文字列が Python の json.dumps（ensure_ascii=False、区切りは "," と ":"）の出力と同じ形か
    canonical: bool,
    // 最上位の辞書の配列の値の、要素ごとの元の文字列の範囲（spans が Some のときだけ記録する）
    spans: Option<Vec<Vec<(usize, usize)>>>,
}

const MAX_DEPTH: usize = 900;

/// JSON の本文（UTF-8）を読む。前後の空白（空白・タブ・改行・復帰）は許す。扱わない形なら None。
pub fn parse(data: &[u8]) -> Option<Value<'_>> {
    let text = core::str::from_utf8(data).ok()?;
    let mut parser = Parser { text, bytes: data, at: 0, depth: 0, values: Vec::new(), members: Vec::new(),
                              canonical: true, spans: None };
    parser.skip_ws();
    let value = parser.value()?;
    parser.skip_ws();
    if parser.at != data.len() {
        return None;
    }
    Some(value)
}

/// 読んだ結果と、元の文字列の手がかり。
pub struct Parsed<'a> {
    pub value: Value<'a>,
    /// 値の部分（前後の空白を除く）が json.dumps の出力と同じ形か。真なら、要素の元の文字列をそのまま写せる
    pub canonical: bool,
    /// 最上位の辞書の i 番目の鍵の値が配列なら、その要素ごとの元の文字列の範囲（data の中の位置）
    pub spans: Vec<Vec<(usize, usize)>>,
}

/// parse と同じに読み、正準かどうかと、最上位の配列の要素の元の文字列の範囲も返す。
pub fn parse_with_spans(data: &[u8]) -> Option<Parsed<'_>> {
    let text = core::str::from_utf8(data).ok()?;
    let mut parser = Parser { text, bytes: data, at: 0, depth: 0, values: Vec::new(), members: Vec::new(),
                              canonical: true, spans: Some(Vec::new()) };
    parser.skip_ws();
    let value = parser.value()?;
    parser.skip_ws();
    if parser.at != data.len() {
        return None;
    }
    let spans = parser.spans.take().unwrap_or_default();
    Some(Parsed { value, canonical: parser.canonical, spans })
}

impl<'a> Parser<'a> {
    #[inline]
    fn skip_ws(&mut self) {
        let start = self.at;
        while self.at < self.bytes.len() {
            match self.bytes[self.at] {
                b' ' | b'\t' | b'\n' | b'\r' => self.at += 1,
                _ => break,
            }
        }
        if self.at != start && self.depth > 0 {
            self.canonical = false;
        }
    }

    fn value(&mut self) -> Option<Value<'a>> {
        let byte = *self.bytes.get(self.at)?;
        match byte {
            b'{' => self.object(),
            b'[' => self.array(),
            b'"' => Some(Value::Str(self.string()?)),
            b't' => self.word(b"true", Value::Bool(true)),
            b'f' => self.word(b"false", Value::Bool(false)),
            b'n' => self.word(b"null", Value::Null),
            b'-' | b'0'..=b'9' => self.number(),
            _ => None,
        }
    }

    fn word(&mut self, word: &[u8], value: Value<'a>) -> Option<Value<'a>> {
        if self.bytes.get(self.at..self.at + word.len())? == word {
            self.at += word.len();
            Some(value)
        } else {
            None
        }
    }

    fn object(&mut self) -> Option<Value<'a>> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return None;
        }
        self.at += 1;
        let base = self.members.len();
        self.skip_ws();
        if self.bytes.get(self.at) == Some(&b'}') {
            self.at += 1;
            self.depth -= 1;
            return Some(Value::Object(Vec::new()));
        }
        loop {
            if self.bytes.get(self.at) != Some(&b'"') {
                return None;
            }
            let key = self.string()?;
            self.skip_ws();
            if self.bytes.get(self.at) != Some(&b':') {
                return None;
            }
            self.at += 1;
            self.skip_ws();
            // 最上位の辞書の配列の値は、要素の範囲を記録する
            let record = self.depth == 1 && self.spans.is_some();
            if record {
                if let Some(spans) = self.spans.as_mut() {
                    spans.push(Vec::new());
                }
            }
            let value = if record && self.bytes.get(self.at) == Some(&b'[') { self.array_recorded()? } else { self.value()? };
            self.members.push((key, value));
            self.skip_ws();
            match self.bytes.get(self.at) {
                Some(b',') => {
                    self.at += 1;
                    self.skip_ws();
                }
                Some(b'}') => {
                    self.at += 1;
                    break;
                }
                _ => return None,
            }
        }
        if has_duplicate_keys(&self.members[base..]) {
            return None; // Python は後の値で置き換える。扱わない（Python の処理に任せる）
        }
        let mut items = Vec::with_capacity(self.members.len() - base);
        items.extend(self.members.drain(base..));
        self.depth -= 1;
        Some(Value::Object(items))
    }

    /// 最上位の配列を読み、要素ごとの元の文字列の範囲を spans の最後の行に記録する。
    fn array_recorded(&mut self) -> Option<Value<'a>> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return None;
        }
        self.at += 1;
        let base = self.values.len();
        self.skip_ws();
        if self.bytes.get(self.at) == Some(&b']') {
            self.at += 1;
            self.depth -= 1;
            return Some(Value::Array(Vec::new()));
        }
        loop {
            let start = self.at;
            let item = self.value()?;
            let end = self.at;
            if let Some(row) = self.spans.as_mut().and_then(|spans| spans.last_mut()) {
                row.push((start, end));
            }
            self.values.push(item);
            self.skip_ws();
            match self.bytes.get(self.at) {
                Some(b',') => {
                    self.at += 1;
                    self.skip_ws();
                }
                Some(b']') => {
                    self.at += 1;
                    break;
                }
                _ => return None,
            }
        }
        let mut items = Vec::with_capacity(self.values.len() - base);
        items.extend(self.values.drain(base..));
        self.depth -= 1;
        Some(Value::Array(items))
    }

    fn array(&mut self) -> Option<Value<'a>> {
        self.depth += 1;
        if self.depth > MAX_DEPTH {
            return None;
        }
        self.at += 1;
        let base = self.values.len();
        self.skip_ws();
        if self.bytes.get(self.at) == Some(&b']') {
            self.at += 1;
            self.depth -= 1;
            return Some(Value::Array(Vec::new()));
        }
        loop {
            let item = self.value()?;
            self.values.push(item);
            self.skip_ws();
            match self.bytes.get(self.at) {
                Some(b',') => {
                    self.at += 1;
                    self.skip_ws();
                }
                Some(b']') => {
                    self.at += 1;
                    break;
                }
                _ => return None,
            }
        }
        let mut items = Vec::with_capacity(self.values.len() - base);
        items.extend(self.values.drain(base..));
        self.depth -= 1;
        Some(Value::Array(items))
    }

    fn string(&mut self) -> Option<Str<'a>> {
        self.at += 1; // "
        let start = self.at;
        loop {
            let byte = *self.bytes.get(self.at)?;
            match byte {
                b'"' => {
                    let text = &self.text[start..self.at];
                    self.at += 1;
                    return Some(Str::Raw(text));
                }
                b'\\' => break,
                0..=0x1f => return None, // 制御文字（Python の strict は拒む）
                _ => self.at += 1,
            }
        }
        let mut out = String::from(&self.text[start..self.at]);
        loop {
            let byte = *self.bytes.get(self.at)?;
            match byte {
                b'"' => {
                    self.at += 1;
                    return Some(Str::Owned(out));
                }
                b'\\' => {
                    let escape = *self.bytes.get(self.at + 1)?;
                    self.at += 2;
                    if escape == b'u' {
                        let canonical_u = match self.bytes.get(self.at..self.at + 4) {
                            Some(digits) => {
                                digits[0] == b'0' && digits[1] == b'0' && matches!(digits[2], b'0' | b'1')
                                    && matches!(digits[3], b'0'..=b'9' | b'a'..=b'f')
                                    && !matches!(&digits[2..4], b"08" | b"09" | b"0a" | b"0c" | b"0d")
                            }
                            None => false,
                        };
                        if !canonical_u {
                            self.canonical = false;
                        }
                    } else if escape == b'/' {
                        self.canonical = false;
                    }
                    match escape {
                        b'"' => out.push('"'),
                        b'\\' => out.push('\\'),
                        b'/' => out.push('/'),
                        b'b' => out.push('\u{8}'),
                        b'f' => out.push('\u{c}'),
                        b'n' => out.push('\n'),
                        b'r' => out.push('\r'),
                        b't' => out.push('\t'),
                        b'u' => {
                            let first = self.hex4()?;
                            let code = if (0xd800..0xdc00).contains(&first) {
                                // 上位の代理。続けて下位の代理が無ければ扱わない（Python は孤立した代理を許すが UTF-8 にできない）
                                if self.bytes.get(self.at) != Some(&b'\\') || self.bytes.get(self.at + 1) != Some(&b'u') {
                                    return None;
                                }
                                self.at += 2;
                                let second = self.hex4()?;
                                if !(0xdc00..0xe000).contains(&second) {
                                    return None;
                                }
                                0x10000 + ((first - 0xd800) << 10) + (second - 0xdc00)
                            } else if (0xdc00..0xe000).contains(&first) {
                                return None;
                            } else {
                                first
                            };
                            out.push(char::from_u32(code)?);
                        }
                        _ => return None,
                    }
                }
                0..=0x1f => return None,
                _ => {
                    // 次のエスケープか終わりまでをまとめて写す（UTF-8 の境目は '"' と '\' の位置で保たれる）
                    let run_start = self.at;
                    while self.at < self.bytes.len() {
                        let b = self.bytes[self.at];
                        if b == b'"' || b == b'\\' || b < 0x20 {
                            break;
                        }
                        self.at += 1;
                    }
                    out.push_str(&self.text[run_start..self.at]);
                }
            }
        }
    }

    fn hex4(&mut self) -> Option<u32> {
        let digits = self.bytes.get(self.at..self.at + 4)?;
        let mut value = 0u32;
        for &digit in digits {
            let nibble = match digit {
                b'0'..=b'9' => digit - b'0',
                b'a'..=b'f' => digit - b'a' + 10,
                b'A'..=b'F' => digit - b'A' + 10,
                _ => return None,
            } as u32;
            value = value * 16 + nibble;
        }
        self.at += 4;
        Some(value)
    }

    fn number(&mut self) -> Option<Value<'a>> {
        let start = self.at;
        if self.bytes[self.at] == b'-' {
            self.at += 1;
        }
        match self.bytes.get(self.at) {
            Some(b'0') => self.at += 1,
            Some(b'1'..=b'9') => {
                while matches!(self.bytes.get(self.at), Some(b'0'..=b'9')) {
                    self.at += 1;
                }
            }
            _ => return None, // "-Infinity" などの定数は扱わない
        }
        let mut is_float = false;
        if self.bytes.get(self.at) == Some(&b'.') && matches!(self.bytes.get(self.at + 1), Some(b'0'..=b'9')) {
            is_float = true;
            self.at += 1;
            while matches!(self.bytes.get(self.at), Some(b'0'..=b'9')) {
                self.at += 1;
            }
        }
        if matches!(self.bytes.get(self.at), Some(b'e') | Some(b'E')) {
            let mut probe = self.at + 1;
            if matches!(self.bytes.get(probe), Some(b'+') | Some(b'-')) {
                probe += 1;
            }
            if matches!(self.bytes.get(probe), Some(b'0'..=b'9')) {
                is_float = true;
                self.at = probe;
                while matches!(self.bytes.get(self.at), Some(b'0'..=b'9')) {
                    self.at += 1;
                }
            }
        }
        let text = &self.text[start..self.at];
        if is_float {
            let value = text.parse::<f64>().ok()?;
            if self.canonical {
                // 正準の小数は Python の repr と同じ文字列
                let mut shown = Vec::with_capacity(32);
                if !write_float(&mut shown, value, true) || shown.as_slice() != text.as_bytes() {
                    self.canonical = false;
                }
            }
            Some(Value::Float(value))
        } else {
            if text == "-0" {
                self.canonical = false;
            }
            Some(Value::Int(text.parse::<i64>().ok()?))
        }
    }
}

fn has_duplicate_keys(items: &[(Str<'_>, Value<'_>)]) -> bool {
    if items.len() < 2 {
        return false;
    }
    // 鍵の FNV-1a の値で比べ、同じ値のときだけ文字列を比べる（64 個までは確保なし）
    let hash = |text: &str| -> u64 {
        let mut value: u64 = 0xcbf2_9ce4_8422_2325;
        for &byte in text.as_bytes() {
            value ^= byte as u64;
            value = value.wrapping_mul(0x0000_0100_0000_01b3);
        }
        value
    };
    if items.len() <= 64 {
        let mut hashes = [0u64; 64];
        for (index, (name, _)) in items.iter().enumerate() {
            let value = hash(name.as_str());
            for other in 0..index {
                if hashes[other] == value && items[other].0.as_str() == name.as_str() {
                    return true;
                }
            }
            hashes[index] = value;
        }
        return false;
    }
    let mut names: Vec<(u64, &str)> = items.iter().map(|(name, _)| (hash(name.as_str()), name.as_str())).collect();
    names.sort_unstable();
    names.windows(2).any(|pair| pair[0] == pair[1])
}

// ---- 書き ----

/// `json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=allow_nan)` と同じ。
/// allow_nan が偽で NaN・無限大があれば false（書いた分は捨てる）。
pub fn write_compact(out: &mut Vec<u8>, value: &Value<'_>, allow_nan: bool) -> bool {
    match value {
        Value::Null => out.extend_from_slice(b"null"),
        Value::Bool(true) => out.extend_from_slice(b"true"),
        Value::Bool(false) => out.extend_from_slice(b"false"),
        Value::Int(number) => write_int(out, *number),
        Value::Float(number) => {
            if !write_float(out, *number, allow_nan) {
                return false;
            }
        }
        Value::Str(text) => write_string(out, text.as_str()),
        Value::Array(items) => {
            out.push(b'[');
            for (index, item) in items.iter().enumerate() {
                if index > 0 {
                    out.push(b',');
                }
                if !write_compact(out, item, allow_nan) {
                    return false;
                }
            }
            out.push(b']');
        }
        Value::Object(items) => {
            out.push(b'{');
            for (index, (key, item)) in items.iter().enumerate() {
                if index > 0 {
                    out.push(b',');
                }
                write_string(out, key.as_str());
                out.push(b':');
                if !write_compact(out, item, allow_nan) {
                    return false;
                }
            }
            out.push(b'}');
        }
    }
    true
}

pub fn write_int(out: &mut Vec<u8>, number: i64) {
    let mut buffer = [0u8; 24];
    let mut at = buffer.len();
    let negative = number < 0;
    let mut magnitude = number.unsigned_abs();
    if magnitude == 0 {
        at -= 1;
        buffer[at] = b'0';
    }
    while magnitude > 0 {
        at -= 1;
        buffer[at] = b'0' + (magnitude % 10) as u8;
        magnitude /= 10;
    }
    if negative {
        at -= 1;
        buffer[at] = b'-';
    }
    out.extend_from_slice(&buffer[at..]);
}

pub fn write_string(out: &mut Vec<u8>, text: &str) {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    out.push(b'"');
    let bytes = text.as_bytes();
    let mut run = 0;
    for (index, &byte) in bytes.iter().enumerate() {
        let escape: Option<&[u8]> = match byte {
            b'"' => Some(b"\\\""),
            b'\\' => Some(b"\\\\"),
            b'\n' => Some(b"\\n"),
            b'\r' => Some(b"\\r"),
            b'\t' => Some(b"\\t"),
            0x08 => Some(b"\\b"),
            0x0c => Some(b"\\f"),
            _ => None,
        };
        if let Some(sequence) = escape {
            out.extend_from_slice(&bytes[run..index]);
            out.extend_from_slice(sequence);
            run = index + 1;
        } else if byte < 0x20 {
            out.extend_from_slice(&bytes[run..index]);
            out.extend_from_slice(b"\\u00");
            out.push(HEX[(byte >> 4) as usize]);
            out.push(HEX[(byte & 15) as usize]);
            run = index + 1;
        }
    }
    out.extend_from_slice(&bytes[run..]);
    out.push(b'"');
}

struct Buffer {
    data: [u8; 64],
    len: usize,
}

impl Write for Buffer {
    fn write_str(&mut self, text: &str) -> core::fmt::Result {
        let bytes = text.as_bytes();
        if self.len + bytes.len() > self.data.len() {
            return Err(core::fmt::Error);
        }
        self.data[self.len..self.len + bytes.len()].copy_from_slice(bytes);
        self.len += bytes.len();
        Ok(())
    }
}

/// Python の `repr(float)`（float_repr_style が short のとき）と同じ文字列を書く。
pub fn write_float(out: &mut Vec<u8>, number: f64, allow_nan: bool) -> bool {
    if number != number {
        if !allow_nan {
            return false;
        }
        out.extend_from_slice(b"NaN");
        return true;
    }
    if number == f64::INFINITY || number == f64::NEG_INFINITY {
        if !allow_nan {
            return false;
        }
        out.extend_from_slice(if number > 0.0 { b"Infinity" } else { b"-Infinity" });
        return true;
    }
    let negative = number.is_sign_negative();
    if number == 0.0 {
        out.extend_from_slice(if negative { b"-0.0" } else { b"0.0" });
        return true;
    }
    // 最短で元に戻る桁（core の書式 {:e}：d[.ddd]e±N）。core の最短の桁は、桁数は最短だが、同じ桁数の候補が
    // 2 つ以上あるとき、元の値に一番近い物（Python の repr が選ぶ物）を選ばないことがある（17 桁のときに見つけた）。
    // そこで、その桁数で正しく丸めた値（{:.N$e}。元の値に一番近い）が元の値に戻るならそれを使う。
    let magnitude = if negative { -number } else { number };
    let mut buffer = Buffer { data: [0u8; 64], len: 0 };
    if write!(buffer, "{:e}", magnitude).is_err() {
        return false;
    }
    let shortest_digits = buffer.data[..buffer.len].iter().take_while(|&&b| b != b'e').filter(|&&b| b != b'.').count();
    if shortest_digits >= 2 {
        let mut nearest = Buffer { data: [0u8; 64], len: 0 };
        if write!(nearest, "{:.*e}", shortest_digits - 1, magnitude).is_ok() {
            let same = &nearest.data[..nearest.len] == &buffer.data[..buffer.len];
            if !same {
                let round_trips = core::str::from_utf8(&nearest.data[..nearest.len])
                    .ok()
                    .and_then(|text| text.parse::<f64>().ok())
                    .map(|value| value.to_bits() == magnitude.to_bits())
                    .unwrap_or(false);
                if round_trips {
                    buffer = nearest;
                }
            }
        }
    }
    let text = &buffer.data[..buffer.len];
    let e_at = match text.iter().position(|&b| b == b'e') {
        Some(at) => at,
        None => return false,
    };
    let mut digits = [0u8; 32];
    let mut count = 0;
    for &b in &text[..e_at] {
        if b != b'.' {
            if count >= digits.len() {
                return false;
            }
            digits[count] = b;
            count += 1;
        }
    }
    let exponent_text = &text[e_at + 1..];
    let (exp_negative, exp_digits) = if exponent_text.first() == Some(&b'-') {
        (true, &exponent_text[1..])
    } else {
        (false, exponent_text)
    };
    let mut exponent: i32 = 0;
    for &b in exp_digits {
        exponent = exponent * 10 + (b - b'0') as i32;
    }
    if exp_negative {
        exponent = -exponent;
    }
    let digits = &digits[..count];
    // decpt：値 = 0.d1d2… × 10^decpt
    let decpt = exponent + 1;
    if negative {
        out.push(b'-');
    }
    if decpt <= -4 || decpt > 16 {
        out.push(digits[0]);
        if digits.len() > 1 {
            out.push(b'.');
            out.extend_from_slice(&digits[1..]);
        }
        out.push(b'e');
        let shown = decpt - 1;
        out.push(if shown < 0 { b'-' } else { b'+' });
        let magnitude = shown.unsigned_abs();
        if magnitude < 10 {
            out.push(b'0');
        }
        write_int(out, magnitude as i64);
    } else if decpt <= 0 {
        out.extend_from_slice(b"0.");
        for _ in 0..(-decpt) {
            out.push(b'0');
        }
        out.extend_from_slice(digits);
    } else if decpt as usize >= digits.len() {
        out.extend_from_slice(digits);
        for _ in 0..(decpt as usize - digits.len()) {
            out.push(b'0');
        }
        out.extend_from_slice(b".0");
    } else {
        out.extend_from_slice(&digits[..decpt as usize]);
        out.push(b'.');
        out.extend_from_slice(&digits[decpt as usize..]);
    }
    true
}

// ---- 比べ（Python の ==） ----

/// 数として比べる値（真偽値は 0・1）。数でなければ None。
fn numeric(value: &Value<'_>) -> Option<(Option<i64>, f64)> {
    match value {
        Value::Bool(flag) => Some((Some(*flag as i64), *flag as i64 as f64)),
        Value::Int(number) => Some((Some(*number), *number as f64)),
        Value::Float(number) => Some((None, *number)),
        _ => None,
    }
}

/// Python の `a == b`。扱えない比べ（2^53 を超える整数と小数）は None。
pub fn py_equal(a: &Value<'_>, b: &Value<'_>) -> Option<bool> {
    if let (Some(x), Some(y)) = (numeric(a), numeric(b)) {
        return match (x, y) {
            ((Some(p), _), (Some(q), _)) => Some(p == q),
            ((None, p), (None, q)) => Some(p == q),
            ((Some(p), _), (None, q)) | ((None, q), (Some(p), _)) => {
                if p.unsigned_abs() > (1u64 << 53) {
                    None
                } else {
                    Some(p as f64 == q)
                }
            }
        };
    }
    match (a, b) {
        (Value::Null, Value::Null) => Some(true),
        (Value::Str(x), Value::Str(y)) => Some(x.as_str() == y.as_str()),
        (Value::Array(x), Value::Array(y)) => {
            if x.len() != y.len() {
                return Some(false);
            }
            for (p, q) in x.iter().zip(y.iter()) {
                if !py_equal(p, q)? {
                    return Some(false);
                }
            }
            Some(true)
        }
        (Value::Object(x), Value::Object(y)) => {
            if x.len() != y.len() {
                return Some(false);
            }
            for (index, (key, item)) in x.iter().enumerate() {
                // 多くは同じ順。違えば探す
                let other = match y.get(index) {
                    Some((name, other)) if name.as_str() == key.as_str() => other,
                    _ => match y.iter().find(|(name, _)| name.as_str() == key.as_str()) {
                        Some((_, other)) => other,
                        None => return Some(false),
                    },
                };
                if !py_equal(item, other)? {
                    return Some(false);
                }
            }
            Some(true)
        }
        _ => Some(false),
    }
}

/// 鍵の並びも、数の型（整数・小数・真偽値）と小数のビットも同じか（書き出すと同じバイト列になるか）。
pub fn same_text(a: &Value<'_>, b: &Value<'_>) -> bool {
    match (a, b) {
        (Value::Null, Value::Null) => true,
        (Value::Bool(x), Value::Bool(y)) => x == y,
        (Value::Int(x), Value::Int(y)) => x == y,
        (Value::Float(x), Value::Float(y)) => x.to_bits() == y.to_bits() || (x != x && y != y),
        (Value::Str(x), Value::Str(y)) => x.as_str() == y.as_str(),
        (Value::Array(x), Value::Array(y)) => x.len() == y.len() && x.iter().zip(y.iter()).all(|(p, q)| same_text(p, q)),
        (Value::Object(x), Value::Object(y)) => {
            x.len() == y.len()
                && x.iter().zip(y.iter()).all(|((k1, v1), (k2, v2))| k1.as_str() == k2.as_str() && same_text(v1, v2))
        }
        _ => false,
    }
}

// ---- 試験用：読んでから書き直す ----

/// 試験用：JSON を読み、`json.dumps(json.loads(data), ensure_ascii=False, separators=(",", ":"))` と同じバイト列を書く。
/// 戻り値：書いた長さ（≥ 0）、-1 扱わない入力、-3 出力が足りない（needed に要る大きさ）。
///
/// # Safety
/// data は len バイト、out は cap バイトの領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_json_roundtrip(data: *const u8, len: usize, out: *mut u8, cap: usize, needed: *mut usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    let input = core::slice::from_raw_parts(data, len);
    let value = match parse(input) {
        Some(value) => value,
        None => return -1,
    };
    let mut text = Vec::with_capacity(len + 16);
    if !write_compact(&mut text, &value, true) {
        return -1;
    }
    crate::glb::copy_out(&text, out, cap, needed)
}

/// 試験用：小数 1 つを Python の repr と同じ文字列にする。戻り値は長さ（out は 32 バイト以上）。
///
/// # Safety
/// out は 32 バイトの書ける領域を指すこと。
#[no_mangle]
pub unsafe extern "C" fn lo4_float_repr(number: f64, out: *mut u8) -> i32 {
    let mut text = Vec::with_capacity(32);
    if !write_float(&mut text, number, true) || text.len() > 32 {
        return -1;
    }
    core::ptr::copy_nonoverlapping(text.as_ptr(), out, text.len());
    text.len() as i32
}
