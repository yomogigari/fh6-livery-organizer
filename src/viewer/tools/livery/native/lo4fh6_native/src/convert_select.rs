//! 車体の変換の「Mesh ごとの役割・隠す面・材質と覆い・記録（extras）」（2026-11-23、車体の変換の残りの A）。
//!
//! Carbin の置き場所（ModelRef）1 つ分の、選んだ Mesh の全部について、independent_chassis の
//! source_stock_glb.build_research_stock_geometry_glb の Mesh ごとの判定（製品の道：静止の部品・変形の入力なし・
//! Shader の照合なし）と同じ順で、次を求める。
//! - 影だけの Mesh（source_surface_stage.original_shadow_only）
//! - 材質の解決（source_material_stage.resolve_mesh_material。材質の表は Python が読んで渡す）
//! - 隠す理由（source_static_preview_selection.source_static_hidden_surface_reason）
//! - 材質の結び付けのハッシュ（original_material_binding_hash）・部品の種類の名前（original_part_type_from_carbin）
//! - 役割と貼れる面（source_static_role.static_mesh_role・static_livery_sides）
//! - 地面より下に置かれた部品を隠す判定・数え上げ（Counter）・記録（extras の辞書と同じ鍵と並び）
//!
//! 入力は Python（native_convert_select.py）が詰めた 1 つのバイト列（little endian。文字列は u32 の長さ＋UTF-8）。
//! 出力は JSON の文字列 `{"counts":{…},"skipped":[…],"meshes":[extras か null,…]}`（Python は json.loads するだけ）。
//! 判定に使う文字列（置き場所のパス・Mesh の名前・材質の名前・親の材質・結び付けの名前）は ASCII に限る
//! （casefold が小文字化と同じになる範囲）。それ以外・材質が解決できない・影でないのに法線が無い、など Python が例外を
//! 出す入力では -1 を返し、Python が今までの処理で同じ例外を出す。

use std::string::String;
use std::vec::Vec;

use crate::json::{write_int, write_string};

// 原本の Carbin（V1）の部品の種類（source_static_preview_selection._ORIGINAL_PART_TYPES と同じ並び）
const PART_TYPES: [&str; 46] = [
    "Engine", "Drivetrain", "CarBody", "Motor", "Brakes", "SpringDamper",
    "AntiSwayFront", "AntiSwayRear", "TireCompound", "RearWing", "RimSizeFront",
    "RimSizeRear", "Camshaft", "Valves", "Displacement", "PistonsCompression",
    "FuelSystem", "Ignition", "Exhaust", "Intake", "Flywheel", "Manifold",
    "RestrictorPlate", "OilCooling", "SingleTurbo", "TwinTurbo", "QuadTurbo",
    "SuperchargerCSC", "SuperchargerDSC", "Intercooler", "Clutch",
    "Transmission", "Driveline", "Differential", "FrontBumper", "RearBumper",
    "Hood", "SideSkirts", "TireWidthFront", "TireWidthRear",
    "WeightReduction", "ChassisStiffness", "Ballast", "MotorParts",
    "WheelStyle", "Aspiration",
];

// 材質の結び付けのハッシュ（source_static_role と同じ値）
const WINDOW_BINDING: u64 = 0x9582FD1BA2FFF9A4;
const PANEL_BINDINGS: [u64; 11] = [
    0x4FF3746D9B055F1D, 0xE00E033E6A20B977, 0xE00E023E6A20B7C4,
    0xE00E053E6A20BCDD, 0xE00E043E6A20BB2A, 0xE00DFF3E6A20B2AB,
    0xE00DFE3E6A20B0F8, 0xE00E013E6A20B611, 0xE00E003E6A20B45E,
    0xE00DFB3E6A20ABDF, 0xE00DFA3E6A20AA2C,
];
const CARPAINT_BINDINGS: [u64; 27] = [
    0xF7DBE8A7C839A675, 0x48E5B27611922B17, 0x496F92FA5A6AAA57,
    0xE3AEF60D5E234B88, 0xE3AEF90D5E2350A1, 0xBF98CB3AA93337A4,
    0xBF98CE3AA9333CBD, 0xBF98CD3AA9333B0A, 0xBF98C83AA933328B,
    0xBF98C73AA93330D8, 0xBF98CA3AA93335F1, 0xBF98C93AA933343E,
    0xBF98C43AA9332BBF, 0xBF98C33AA9332A0C, 0x471A5FA481625396,
    0x6AC1E9D87FE5D953, 0x4FD95FB5F29A1C11, 0x78D434B9676BAFE1,
    0x1E5FF0F50C741122, 0x115F3B8D0531FAE2, 0x23E6ED8FEF16F8E0,
    0xCD48110253EE319A, 0x06506BFF10D8BBBA, 0x9A883D636B6F3798,
    0xBCEA13C28AA26965, 0x6E3810972EA4DBF4, 0xB0C163FF8ADE48FD,
];
const BODY_PAINT_MATERIALBIN_SUFFIX: &str = "/carpaint_default/carpaint.materialbin";
const EXTERIOR_PAINT_PART_TYPES: [&str; 6] = ["CarBody", "Hood", "FrontBumper", "RearBumper", "SideSkirts", "RearWing"];
const FRONT: i64 = 1;
const BACK: i64 = 2;
const TOP: i64 = 4;
const LEFT: i64 = 8;
const RIGHT: i64 = 16;
const SPOILER: i64 = 32;
const GFRONT: i64 = 64;
const GBACK: i64 = 128;
const GTOP: i64 = 256;
const GLEFT: i64 = 512;
const GRIGHT: i64 = 1024;
const ALL_BODY: i64 = 31;
const ALL_GLASS: i64 = 0x7C0;
// 原本で地面より 2 m 以上下に置かれた部品は見えない（source_stock_glb.STATIC_PARKED_BELOW_GROUND_Y）
const STATIC_PARKED_BELOW_GROUND_Y: f64 = -2.0;

const FLAG_LOOSE: u32 = 1;
const FLAG_ATTACHMENT_BOUND: u32 = 2;
const FLAG_ATTACHMENT_NONIDENTITY: u32 = 4;
const FLAG_NONROOT: u32 = 8;
const FLAG_WINDOW_HINT: u32 = 16;
/// ホイール・ブレーキの識別（source_wheel_or_brake_identity）がある置き場所（記録に原本の部品の種類と Mesh の位置が入る）
const FLAG_WHEEL_BINDING: u32 = 32;

// ---- 入力の読み ----

struct Reader<'a> {
    data: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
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
    fn u64(&mut self) -> Option<u64> {
        let b = self.take(8)?;
        let mut bytes = [0u8; 8];
        bytes.copy_from_slice(b);
        Some(u64::from_le_bytes(bytes))
    }
    fn i64(&mut self) -> Option<i64> {
        Some(self.u64()? as i64)
    }
    fn f64(&mut self) -> Option<f64> {
        Some(f64::from_bits(self.u64()?))
    }
    /// u32 の長さ＋UTF-8 の文字列
    fn text(&mut self) -> Option<&'a str> {
        let n = self.u32()? as usize;
        core::str::from_utf8(self.take(n)?).ok()
    }
}

pub(crate) struct Material<'a> {
    id: i64,
    name: &'a str,
    sha256: &'a str,
    payload_bytes: u64,
    parent_materialbin: &'a str,
}

pub(crate) struct MeshIn<'a> {
    pub(crate) offset: u32,
    pub(crate) bone: i32,
    /// 骨の名前（その ModelBin の骨格の、bone の番号の骨。番号が外なら空。2026-12-07）
    pub(crate) bone_name: &'a str,
    pub(crate) lod: u32,
    pub(crate) bucket: u32,
    pub(crate) order: u32,
    pub(crate) skin: u32,
    pub(crate) morph: u32,
    pub(crate) groups: Vec<[i16; 4]>,
    pub(crate) name: &'a str,
    pub(crate) missing_normal: bool,
    pub(crate) uv_mask: u8,
    pub(crate) vertex_count: u32,
    pub(crate) source_triangles: u32,
    pub(crate) index_count: u32,
    pub(crate) max_y: f64,
}

pub(crate) struct Instance<'a> {
    flags: u32,
    draw_groups: i64,
    pub(crate) part_type_raw: i32,
    option_ids: Vec<i64>,
    source_entry: &'a str,
    pub(crate) filename: &'a str,
    identity: &'a str,
    mask_sha256: &'a str,
    /// 結び付けの表（正規化した名前 → 値。最初の名前を採る。_original_binding_table と同じ）
    bindings: Vec<(String, u64)>,
    /// 上書きの名前全体と値（並びのまま。名前全体の一致を先に引く。2026-12-10）
    exact: Vec<(&'a str, u64)>,
    materials: Vec<Material<'a>>,
    pub(crate) meshes: Vec<MeshIn<'a>>,
}

pub(crate) fn parse(data: &[u8]) -> Option<Instance<'_>> {
    let mut r = Reader { data, pos: 0 };
    if r.take(4)? != b"LSEL" || r.u32()? != 2 {
        return None;
    }
    let flags = r.u32()?;
    let draw_groups = r.i64()?;
    let part_type_raw = r.i32()?;
    let option_count = r.u32()?;
    if option_count > 100_000 {
        return None;
    }
    let mut option_ids = Vec::with_capacity(option_count as usize);
    for _ in 0..option_count {
        option_ids.push(r.i64()?);
    }
    let source_entry = r.text()?;
    let filename = r.text()?;
    let identity = r.text()?;
    let mask_sha256 = r.text()?;
    if !source_entry.is_ascii() {
        return None;
    }
    let binding_count = r.u32()?;
    if binding_count > 100_000 {
        return None;
    }
    let mut bindings: Vec<(String, u64)> = Vec::new();
    let mut exact: Vec<(&str, u64)> = Vec::new();
    for _ in 0..binding_count {
        let name = r.text()?;
        let value = r.u64()?;
        if !name.is_ascii() {
            return None;
        }
        exact.push((name, value));
        let token = binding_token(name);
        if !token.is_empty() && !bindings.iter().any(|(key, _)| *key == token) {
            bindings.push((token, value));
        }
    }
    let material_count = r.u32()?;
    if material_count > 1_000_000 {
        return None;
    }
    let mut materials = Vec::with_capacity(material_count as usize);
    for _ in 0..material_count {
        let id = r.i64()?;
        let name = r.text()?;
        let sha256 = r.text()?;
        let payload_bytes = r.u64()?;
        let parent_materialbin = r.text()?;
        if !name.is_ascii() || !parent_materialbin.is_ascii() {
            return None;
        }
        materials.push(Material { id, name, sha256, payload_bytes, parent_materialbin });
    }
    let mesh_count = r.u32()?;
    if mesh_count > 1_000_000 {
        return None;
    }
    let mut meshes = Vec::with_capacity(mesh_count as usize);
    for _ in 0..mesh_count {
        let offset = r.u32()?;
        let bone = r.i32()?;
        let lod = r.u32()?;
        let bucket = r.u32()?;
        let order = r.u32()?;
        let skin = r.u32()?;
        let morph = r.u32()?;
        let group_count = r.u32()?;
        if group_count > 1024 {
            return None;
        }
        let mut groups = Vec::with_capacity(group_count as usize);
        for _ in 0..group_count {
            groups.push([r.i16()?, r.i16()?, r.i16()?, r.i16()?]);
        }
        let name = r.text()?;
        let bone_name = r.text()?;
        if !name.is_ascii() || !bone_name.is_ascii() {
            return None;
        }
        let missing_normal = r.u8()? != 0;
        let uv_mask = r.u8()?;
        r.u16()?;
        let vertex_count = r.u32()?;
        let source_triangles = r.u32()?;
        let index_count = r.u32()?;
        let max_y = r.f64()?;
        meshes.push(MeshIn { offset, bone, bone_name, lod, bucket, order, skin, morph, groups, name, missing_normal, uv_mask,
                             vertex_count, source_triangles, index_count, max_y });
    }
    if r.pos != data.len() {
        return None;
    }
    Some(Instance { flags, draw_groups, part_type_raw, option_ids, source_entry, filename, identity, mask_sha256,
                    bindings, exact, materials, meshes })
}

// ---- 判定（Python の関数と同じ名前の順） ----

/// Python の str.strip() が外す ASCII の空白
fn is_py_space(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c' | '\x1c' | '\x1d' | '\x1e' | '\x1f')
}

/// source_static_preview_selection._binding_token と同じ
fn binding_token(raw: &str) -> String {
    let replaced = raw.replace('\\', "/");
    let mut normalized: &str = replaced.rsplit('/').next().unwrap_or("");
    normalized = normalized.split('|').next().unwrap_or("");
    if normalized.to_ascii_lowercase().ends_with(".materialbin") {
        normalized = &normalized[..normalized.len() - 12];
    }
    normalized.trim_matches(is_py_space).to_ascii_lowercase()
}

/// original_material_binding_hash と同じ（表は作ってある）。名前全体の一致（英字の大文字・小文字は区別しない）を先に引く
/// （2026-12-10。carpaint|doorlf_a→Body と CarPaint|mirrorbasel_a→Mirror を語でまとめない）。
fn binding_hash(material_name: &str, exact: &[(&str, u64)], bindings: &[(String, u64)]) -> u64 {
    if !material_name.is_empty() {
        if let Some((_, value)) = exact.iter().find(|(name, _)| name.eq_ignore_ascii_case(material_name)) {
            return *value;
        }
    }
    let candidate = binding_token(material_name);
    if candidate.is_empty() {
        return 0;
    }
    if let Some((_, value)) = bindings.iter().find(|(key, _)| *key == candidate) {
        return *value;
    }
    for (name, value) in bindings {
        if name.len() >= 6 && candidate.len() >= 6 && (name.contains(candidate.as_str()) || candidate.contains(name.as_str())) {
            return *value;
        }
    }
    0
}

/// original_part_type_from_carbin と同じ（範囲の外は None → Python が例外を出す）
pub(crate) fn part_type_name(raw: i32) -> Option<&'static str> {
    if !(0..=44).contains(&raw) {
        return None;
    }
    let current = raw as usize + if raw >= 42 { 1 } else { 0 };
    Some(PART_TYPES[current])
}

/// PurePosixPath(path).stem と同じ（最後の名前から、最後の '.' 以降を外す。先頭だけ・末尾の '.' は外さない）
pub(crate) fn posix_stem(path: &str) -> &str {
    let trimmed = path.trim_end_matches('/');
    let name = match trimmed.rfind('/') {
        Some(i) => &trimmed[i + 1..],
        None => trimmed,
    };
    match name.rfind('.') {
        Some(i) if i > 0 && i < name.len() - 1 => &name[..i],
        _ => name,
    }
}

/// source_static_role._mesh_label と同じ
fn mesh_label(raw: &str) -> String {
    raw.split('|').next().unwrap_or("").to_ascii_lowercase()
}

/// source_static_role._window_side と同じ
fn window_side(label: &str) -> i64 {
    let n = mesh_label(label);
    if n.contains("int") {
        return 0;
    }
    if n.starts_with("glassrf") || n.starts_with("glassrr") || n.starts_with("glassrm") {
        return GRIGHT;
    }
    if n.starts_with("glasslf") || n.starts_with("glasslr") || n.starts_with("glasslm") {
        return GLEFT;
    }
    if n.starts_with("glassf_") || n.starts_with("glassflivery") || n.contains("windshield") || n.contains("windsheild") {
        return GFRONT;
    }
    if n.starts_with("glassr_") || n.starts_with("glassrlivery") || n.contains("backglass") || n.contains("rearglass") {
        return GBACK;
    }
    if n.starts_with("glasstop_") || n.starts_with("glassroof_") {
        return GTOP;
    }
    0
}

/// source_static_role._panel と同じ
fn panel(label: &str) -> Option<&'static str> {
    let name = label.to_ascii_lowercase();
    if !name.contains("mirror") && (name.contains("spoiler") || name.contains("wing")) {
        return Some("spoiler");
    }
    if name.starts_with("trunk") {
        return Some("trunk");
    }
    None
}

/// source_static_role.static_mesh_role と同じ
fn static_mesh_role(source_entry: &str, mesh_name: &str, material_name: &str, material_binding_hash: u64, has_uv3: bool,
                    window_hint: bool, parent_materialbin: &str, part_type: &str) -> &'static str {
    let identity = format!("{} {} {}", source_entry, mesh_name, material_name).to_ascii_lowercase();
    let mesh = mesh_label(mesh_name);
    let material = material_name.to_ascii_lowercase();
    let rejected = ["screw", "frame", "label", "bulb", "light"].iter().any(|v| material.contains(v));
    let is_window = !rejected && ["window", "windshield", "windsheild", "blackglass"].iter().any(|v| material.contains(v));
    if mesh.starts_with("glass") && mesh.contains("int") {
        return "hidden";
    }
    if window_side(&mesh) != 0 && !rejected && (material_binding_hash == WINDOW_BINDING || window_hint || is_window
        || identity.contains("/windows/") || identity.contains("\\windows\\")) {
        return "glass";
    }
    let is_body_paint = !(material.contains("caliper") || material.contains("texture"))
        && (material.starts_with("carpaint") || material.starts_with("car_paint") || material.starts_with("paint_")
            || material.ends_with("_paint") || material.contains("_paint_"));
    let paint_by_parent = has_uv3 && CARPAINT_BINDINGS.contains(&material_binding_hash)
        && EXTERIOR_PAINT_PART_TYPES.contains(&part_type) && !identity.contains("/interior/")
        && parent_materialbin.replace('\\', "/").to_ascii_lowercase().ends_with(BODY_PAINT_MATERIALBIN_SUFFIX);
    if is_body_paint || paint_by_parent || PANEL_BINDINGS.contains(&material_binding_hash)
        || (has_uv3 && identity.contains("livery") && CARPAINT_BINDINGS.contains(&material_binding_hash)) {
        return "paint";
    }
    if identity.contains("shadow") {
        return "hidden";
    }
    if ["blackglass", "gls_clear", "undercarriage", "tire"].iter().any(|v| identity.contains(v)) {
        return "dark";
    }
    "trim"
}

/// source_static_role.static_livery_sides と同じ（貼れる面、world projection の面）
fn static_livery_sides(role: &str, mesh_name: &str, part_type: &str, has_uv3: bool) -> (i64, i64) {
    if role == "glass" {
        return (ALL_GLASS, window_side(mesh_name));
    }
    if role != "paint" {
        return (0, 0);
    }
    match panel(mesh_name) {
        Some("spoiler") => return (SPOILER, SPOILER),
        Some("trunk") => return (if has_uv3 { ALL_BODY } else { BACK | TOP }, BACK | TOP),
        _ => {}
    }
    let by_part = match part_type {
        "FrontBumper" => FRONT | LEFT | RIGHT,
        "RearBumper" => BACK | LEFT | RIGHT,
        "Hood" => TOP,
        "SideSkirts" => LEFT | RIGHT,
        "RearWing" => SPOILER,
        _ => ALL_BODY,
    };
    (ALL_BODY, by_part)
}

/// source_static_preview_selection.source_static_hidden_surface_reason と同じ
fn hidden_surface_reason(mesh_name: &str, material_name: &str, source_entry: &str) -> Option<&'static str> {
    let mesh = mesh_label(mesh_name);
    let mat = material_name.to_ascii_lowercase();
    let path = source_entry.replace('\\', "/").to_ascii_lowercase();
    if mesh.starts_with("glass") && mesh.contains("int") {
        return Some("interior_window_shell");
    }
    if path.contains("/wheels/") && mesh.starts_with("blur") && mat.starts_with("blur_") {
        return Some("stationary_wheel_blur_proxy");
    }
    None
}

/// source_material_stage.resolve_mesh_material と同じ。外の None は Python が例外を出す入力、中の None は影の材質なし。
fn resolve_material<'a>(mesh: &MeshIn<'_>, materials: &'a [Material<'a>]) -> Option<Option<&'a Material<'a>>> {
    let first = mesh.groups.first()?;
    let material_id = first[1];
    if mesh.groups.iter().any(|group| group[1] != material_id) {
        return None;
    }
    if material_id < 0 {
        if mesh.name == "Shadow" && mesh.bucket & 8 != 0 && mesh.bucket & 16 == 0 {
            return Some(None);
        }
        return None;
    }
    materials.iter().find(|m| m.id == material_id as i64).map(Some)
}

// ---- 数え上げと JSON の書き ----

/// Counter と同じ（同じ鍵を足す。値が 0 でも鍵は残る）
pub(crate) struct Counts(pub(crate) Vec<(String, i64)>);

impl Counts {
    pub(crate) fn add(&mut self, key: &str, delta: i64) {
        if let Some(entry) = self.0.iter_mut().find(|(k, _)| k == key) {
            entry.1 += delta;
        } else {
            self.0.push((String::from(key), delta));
        }
    }
}

fn key(out: &mut Vec<u8>, name: &str, first: bool) {
    if !first {
        out.push(b',');
    }
    write_string(out, name);
    out.push(b':');
}

fn put_str(out: &mut Vec<u8>, name: &str, value: &str, first: bool) {
    key(out, name, first);
    write_string(out, value);
}

pub(crate) fn put_int(out: &mut Vec<u8>, name: &str, value: i64, first: bool) {
    key(out, name, first);
    write_int(out, value);
}

fn put_bool(out: &mut Vec<u8>, name: &str, value: bool, first: bool) {
    key(out, name, first);
    out.extend_from_slice(if value { b"true" } else { b"false" });
}

fn put_null(out: &mut Vec<u8>, name: &str, first: bool) {
    key(out, name, first);
    out.extend_from_slice(b"null");
}

fn hex16(value: u64) -> String {
    format!("{:016X}", value)
}

/// 置き場所 1 つ分の結果（convert_stock.rs が、JSON にまとめずにそのまま使う。2026-11-28）。
pub(crate) struct Parts {
    pub(crate) counts: Counts,
    /// 除いた Mesh の記録（JSON の辞書を "," でつないだ物）と、その数
    pub(crate) skipped: Vec<u8>,
    pub(crate) skipped_count: usize,
    /// Mesh ごとの記録（extras の JSON）を続けて書いた物と、Mesh ごとの範囲（除いた Mesh は None）
    pub(crate) text: Vec<u8>,
    pub(crate) spans: Vec<Option<(usize, usize)>>,
}

/// 置き場所 1 つ分を処理して JSON を書く。Python が例外を出す入力なら None。
fn process(inst: &Instance<'_>) -> Option<Vec<u8>> {
    let parts = process_parts(inst)?;
    let mut out = Vec::with_capacity(parts.text.len() + parts.skipped.len() + 1024);
    out.extend_from_slice(b"{\"counts\":{");
    for (i, (name, value)) in parts.counts.0.iter().enumerate() {
        put_int(&mut out, name, *value, i == 0);
    }
    out.extend_from_slice(b"},\"skipped\":[");
    out.extend_from_slice(&parts.skipped);
    out.extend_from_slice(b"],\"meshes\":[");
    for (index, span) in parts.spans.iter().enumerate() {
        if index > 0 {
            out.push(b',');
        }
        match span {
            Some((start, end)) => out.extend_from_slice(&parts.text[*start..*end]),
            None => out.extend_from_slice(b"null"),
        }
    }
    out.extend_from_slice(b"]}");
    Some(out)
}

/// 置き場所 1 つ分を処理する。Python が例外を出す入力なら None。
pub(crate) fn process_parts(inst: &Instance<'_>) -> Option<Parts> {
    let loose = inst.flags & FLAG_LOOSE != 0;
    let attachment_bound = inst.flags & FLAG_ATTACHMENT_BOUND != 0;
    let attachment_nonidentity = inst.flags & FLAG_ATTACHMENT_NONIDENTITY != 0;
    let nonroot = inst.flags & FLAG_NONROOT != 0;
    let window_hint = inst.flags & FLAG_WINDOW_HINT != 0;
    let wheel_binding = inst.flags & FLAG_WHEEL_BINDING != 0;
    let part_name = part_type_name(inst.part_type_raw)?;
    let basename = posix_stem(inst.filename);
    let identity = if loose { format!("legacy:{}", inst.filename) } else { String::from(inst.identity) };
    let mut counts = Counts(Vec::with_capacity(24));
    let mut skipped: Vec<u8> = Vec::new();
    let mut skipped_count = 0usize;
    let mut meshes: Vec<u8> = Vec::with_capacity(inst.meshes.len() * 2048);
    let mut spans: Vec<Option<(usize, usize)>> = Vec::with_capacity(inst.meshes.len());
    for mesh in inst.meshes.iter() {
        // 影だけの Mesh（original_shadow_only）。影でないのに法線が無ければ Python が例外を出す
        let shadow_only = if mesh.missing_normal {
            let material_id = mesh.groups.first().map(|group| group[1]);
            if !(mesh.name == "Shadow" && material_id == Some(-1) && mesh.bucket & 8 != 0 && mesh.bucket & 16 == 0) {
                return None;
            }
            counts.add("lo4_static_hidden_shadow_meshes", 1);
            true
        } else {
            false
        };
        // 材質（影でなければ必ず解決できること）
        let material: Option<&Material> = if shadow_only { None } else {
            match resolve_material(mesh, &inst.materials)? {
                Some(found) => Some(found),
                None => return None,
            }
        };
        if let Some(found) = material {
            if found.payload_bytes == 0 {
                counts.add("original_visible_matI_empty_payload_meshes", 1);
            }
        }
        let skin_declared = (mesh.skin > 0) as i64;
        let morph_declared = (mesh.morph > 0) as i64;
        if shadow_only {
            counts.add("lo4_static_hidden_shadow_skin_source_unapplied", skin_declared);
            counts.add("lo4_static_hidden_shadow_morph_source_unapplied", morph_declared);
        }
        counts.add("lo4_static_skin_declared_payload_not_decoded", skin_declared);
        counts.add("lo4_static_morph_declared_payload_not_decoded", morph_declared);
        let has_uv3 = mesh.uv_mask & 8 != 0;
        let hidden_reason = if shadow_only { None } else {
            hidden_surface_reason(mesh.name, material.map(|m| m.name).unwrap_or(""), inst.source_entry)
        };
        if let Some(reason) = hidden_reason {
            counts.add(&format!("lo4_static_hidden_{}_meshes", reason), 1);
        }
        let mut role: &str = if shadow_only || hidden_reason.is_some() { "hidden" } else { "trim" };
        if role != "hidden" {
            if let Some(found) = material {
                if found.name.to_ascii_lowercase().starts_with("carpaint") {
                    role = "paint";
                }
            }
        }
        counts.add("original_paint_matI_uv3_meshes", (role == "paint") as i64);
        // 静止プレビューの役割と貼れる面
        let native_material_name = material.map(|m| m.name).unwrap_or("Unknown");
        let binding = material.map(|m| binding_hash(m.name, &inst.exact, &inst.bindings)).unwrap_or(0);
        let static_role = static_mesh_role(inst.source_entry, mesh.name, native_material_name, binding, has_uv3, window_hint,
                                           material.map(|m| m.parent_materialbin).unwrap_or(""), part_name);
        role = if shadow_only || hidden_reason.is_some() { "hidden" } else { static_role };
        let (allowed_sides, projection_sides) = static_livery_sides(role, mesh.name, part_name, has_uv3);
        counts.add("unverified_native_shader_visible_meshes", (role != "paint" && role != "hidden") as i64);
        // 三角形の数（整理の前と後）。有効な三角形が無い Mesh は記録して除く
        let source_triangles = mesh.source_triangles as i64;
        let triangles = (mesh.index_count / 3) as i64;
        counts.add("lo4_static_source_triangles", source_triangles);
        counts.add("lo4_static_triangles_degenerate_or_duplicate_removed", source_triangles - triangles);
        if triangles == 0 {
            counts.add("lo4_static_wholly_invalid_meshes_skipped", 1);
            counts.add("lo4_static_expected_source_meshes", -1);
            if !skipped.is_empty() {
                skipped.push(b',');
            }
            skipped.push(b'{');
            put_str(&mut skipped, "modelbin_entry", inst.source_entry, true);
            put_int(&mut skipped, "mesh_offset", mesh.offset as i64, false);
            put_str(&mut skipped, "mesh_name", mesh.name, false);
            put_int(&mut skipped, "source_triangle_count", source_triangles, false);
            put_str(&mut skipped, "reason", "ALL_TRIANGLES_DEGENERATE_AFTER_LO4FH6_CLEAN", false);
            skipped.push(b'}');
            skipped_count += 1;
            spans.push(None);
            continue;
        }
        let mut hidden_text = hidden_reason.unwrap_or("");
        if (role == "trim" || role == "dark" || role == "glass") && mesh.vertex_count != 0
            && mesh.max_y < STATIC_PARKED_BELOW_GROUND_Y {
            role = "hidden";
            hidden_text = "parked_below_ground";
            counts.add("lo4_static_hidden_parked_below_ground_meshes", 1);
        }
        counts.add(&format!("lo4_static_classified_{}_meshes", role), 1);
        // 記録（source_stock_glb の extras と同じ鍵と並び）
        let span_start = meshes.len();
        let o = &mut meshes;
        o.push(b'{');
        put_str(o, "lo4fh6_role", role, true);
        put_str(o, "lo4fh6_source_entry", inst.filename, false);
        put_str(o, "lo4fh6_instance_identity", &identity, false);
        put_str(o, "lo4fh6_source_mesh_name", mesh.name, false);
        put_str(o, "lo4fh6_original_modelbin_basename", basename, false);
        put_str(o, "lo4fh6_material_name", native_material_name, false);
        put_str(o, "lo4fh6_material_binding_hash", &hex16(binding), false);
        put_bool(o, "lo4fh6_stock_part", true, false);
        put_str(o, "lo4fh6_part_type", part_name, false);
        if wheel_binding {
            put_int(o, "lo4fh6_original_part_type_raw", inst.part_type_raw as i64, false);
            put_int(o, "lo4fh6_original_source_mesh_offset", mesh.offset as i64, false);
        }
        key(o, "lo4fh6_part_option_ids", false);
        o.extend_from_slice(b"[]");
        key(o, "lo4fh6_original_carbin_selected_option_ids", false);
        o.push(b'[');
        for (i, option) in inst.option_ids.iter().enumerate() {
            if i > 0 {
                o.push(b',');
            }
            write_int(o, *option);
        }
        o.push(b']');
        put_int(o, "lo4fh6_draw_groups", inst.draw_groups, false);
        put_int(o, "lo4fh6_allowed_sides", allowed_sides, false);
        put_int(o, "lo4fh6_projection_sides", projection_sides, false);
        put_str(o, "lo4fh6_original_material_sha256", material.map(|m| m.sha256).unwrap_or(""), false);
        put_bool(o, "lo4fh6_original_material_payload_unavailable", material.map(|m| m.payload_bytes == 0).unwrap_or(false),
                 false);
        put_bool(o, "lo4fh6_source_shadow_only_hidden", shadow_only, false);
        put_str(o, "lo4fh6_source_static_hidden_reason", hidden_text, false);
        put_int(o, "lo4fh6_original_hidden_shadow_skin_elements", if shadow_only { mesh.skin as i64 } else { 0 }, false);
        put_int(o, "lo4fh6_original_hidden_shadow_morph_targets", if shadow_only { mesh.morph as i64 } else { 0 }, false);
        put_bool(o, "lo4fh6_source_static_instance_verified", true, false);
        put_bool(o, "lo4fh6_original_loose_modelbin_verified", loose, false);
        put_bool(o, "lo4fh6_source_static_modelbin_attachment_bound", attachment_bound, false);
        put_bool(o, "lo4fh6_source_static_modelbin_attachment_nonidentity", attachment_bound && attachment_nonidentity, false);
        put_int(o, "lo4fh6_original_matI_id", material.map(|m| m.id).unwrap_or(-1), false);
        put_str(o, "lo4fh6_original_mask_xml_sha256", inst.mask_sha256, false);
        put_int(o, "lo4fh6_original_bucket_bits", mesh.bucket as i64, false);
        put_int(o, "lo4fh6_original_bucket_order", mesh.order as i64, false);
        put_int(o, "lo4fh6_original_rigid_bone_id", mesh.bone as i64, false);
        put_str(o, "lo4fh6_original_rigid_bone_name", mesh.bone_name, false);
        put_int(o, "lo4fh6_original_mesh_lod", mesh.lod as i64, false);
        put_bool(o, "lo4fh6_original_skin_declared", mesh.skin != 0, false);
        put_bool(o, "lo4fh6_original_morph_declared", mesh.morph != 0, false);
        put_bool(o, "lo4fh6_static_deformation_payload_not_decoded", true, false);
        put_bool(o, "lo4fh6_skin_source_verified", false, false);
        put_str(o, "lo4fh6_original_skin_sha256", "", false);
        put_bool(o, "lo4fh6_skin_runtime_transform_applied", false, false);
        put_bool(o, "lo4fh6_morph_source_verified", false, false);
        put_str(o, "lo4fh6_original_morph_sha256", "", false);
        put_bool(o, "lo4fh6_morph_runtime_transform_applied", false, false);
        put_bool(o, "lo4fh6_nonroot_attachment_unverified", nonroot, false);
        put_bool(o, "lo4fh6_original_material_shader_gpu_unverified", true, false);
        put_null(o, "lo4fh6_original_shader_source_evidence", false);
        put_bool(o, "lo4fh6_shader_role_trial_unapproved", false, false);
        put_bool(o, "lo4fh6_original_glass_livery_pixel_verified", false, false);
        put_bool(o, "lo4fh6_original_wheel_fitment_unverified", true, false);
        put_bool(o, "lo4fh6_not_game_runtime_appearance", true, false);
        o.push(b'}');
        spans.push(Some((span_start, meshes.len())));
        counts.add("source_stock_visible_meshes", 1);
        counts.add("source_stock_visible_vertices", mesh.vertex_count as i64);
        counts.add("source_stock_visible_triangles", triangles);
        counts.add("original_skin_data_unapplied_meshes", skin_declared);
        counts.add("original_morph_data_unapplied_meshes", morph_declared);
        counts.add("original_nonroot_attachment_unverified_meshes", nonroot as i64);
    }
    Some(Parts { counts, skipped, skipped_count, text: meshes, spans })
}

/// 置き場所 1 つ分の Mesh の役割・隠す面・材質と覆い・記録を求め、JSON の文字列を out に写す。
/// 戻り値は copy_out と同じ（-3 は容量の不足、needed に要る大きさ）。-1 は Python が今までの処理で行う入力。
///
/// # Safety
/// data は len バイト、out は cap バイトの領域。needed は null でもよい。
#[no_mangle]
pub unsafe extern "C" fn lo4_convert_select(data: *const u8, len: usize, out: *mut u8, cap: usize,
                                            needed: *mut usize) -> i64 {
    if data.is_null() {
        return -1;
    }
    let data = core::slice::from_raw_parts(data, len);
    let instance = match parse(data) {
        Some(instance) => instance,
        None => return -1,
    };
    match process(&instance) {
        Some(text) => crate::glb::copy_out(&text, out, cap, needed),
        None => -1,
    }
}
