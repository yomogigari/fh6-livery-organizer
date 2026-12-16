/**
 * 開く部品（ドア・ボンネット・トランク・リトラクタブルのライト・屋根など）の開け閉め（2026-12-07、ページの段）。
 *
 * - 記録は準備の段の `open_parts`（tools/livery/open_parts.py）。動きは原本の動きの記録（carclips の clipd）から
 *   展開した、骨ごとの回転の曲線（curve_glb）と蝶番（pivot_glb）。ゲームと同じ曲線・同じ時間（だいたい 1 秒）で動かす。
 * - どのメッシュが動くか：GLB のメッシュの `lo4fh6_original_rigid_bone_name` で `bone_part` を引く。その骨が部品の
 *   `bones[]` にあればその値、部品の `bone_follow`（主な骨でない動く骨の子孫 → その動く骨。記録の版 6）にあれば
 *   その動く骨の値、どちらも無ければ（主な骨の子孫：ミラー・ガラス・内張りなど）主な骨の値で動かす。
 *   1397 Agera のトランクの外側のふた・ガラス・紋章・テールランプは、主な骨 boneTrunk でなく、塊が一緒に回す
 *   trunkSlaveBase の子孫（boneTrunkSpindle・boneTrunkFollow）に載る（2026-12-08）。
 * - 開けている間は隠す物：骨の掛ける順を確かめていない骨（`confirmed: false`。支柱・ダンパー・ワイパーなど）。
 *   支柱・ダンパーのうち、塊の値で骨が相手の骨（もう一端の付け先）を指し続ける物は、記録の版 8 から確かめた物
 *   （`confirmed_by: aim`）になり、ほかの骨と同じく曲線どおりに動かす（ゲームでは開けると支柱が伸びて見える。2026-12-09）。
 *   4 節リンクの腕・ヒンジ・ウイングの腕などで、両端の付け先（ほかの骨・部品の面・膝）から解けて、開け途中のどの標本でも
 *   遠い端が付け先から 1 cm 以内の骨は、記録の版 13 から確かめた物（`confirmed_by: linkage`）になる。解いた動きは準備の段が
 *   曲線（curve_glb・curve_move_glb）に書くので、ページはほかの骨と同じく曲線どおりに動かす（2026-12-10）。
 * - 2 つの部品の動きが重なる骨（記録の版 8 の `bone_stack`。3616 のトランクのふたに載るウイング）は、内側の部品の動き
 *   （ウイング自身）を先に、外側の部品の動き（トランクのふた）を後に掛ける（2026-12-09）。トランクを開けるとウイングも
 *   ふたと一緒に動き、ウイングを上げるとウイングだけが動き、全部開けるでは両方が重なる。
 * - 位置だけが動く部品（`motion: translation`）は、記録の曲線どおり動かす。外す・しまう動き（2 m より遠く、数 m〜166 m）は
 *   開ききったら隠す。スライドドアなど近くで動く物は開いた位置で見せる。
 * - 座標は Viewer の GLB の座標（前が +Z、車の左が +X、上が +Y、m）。行列は three.js の Matrix4.elements と同じ
 *   列の順（column-major）の 16 個の数。three.js に頼らない（試験で直接呼べるようにするため）。
 */

export const OPEN_PARTS_FORMAT = 'lo4fh6.open-parts.v1';
// シェーダーへ渡す「開いた姿勢 → 閉じた姿勢」の行列の数。0・1 は単位のまま使わない（頂点の属性が無いメッシュや、
// 属性を結ぶ前の 1 枚でも閉じた姿勢と同じに描くため）。動く骨は 2 から順に割り当てる。
export const OPEN_PART_SLOT_COUNT = 32;
export const OPEN_PART_FIRST_SLOT = 2;
// 動きの時間（秒）。記録に無い・おかしいときは 1 秒（ゲームの記録はどれも 31 標本・30 fps＝1 秒）
const DEFAULT_DURATION = 1.0;
const MIN_DURATION = 0.2;
const MAX_DURATION = 3.0;
// 位置だけ動く部品のうち、開ききったら隠す物の動く距離（m）。記録の版 3 より前（hidden_when_open が無い）の記録だけで使う。
// 版 3 からは記録の hidden_when_open（fade_hide と、位置だけで 2 m より遠くへ動く物）で決める
export const OPEN_PART_AWAY_METERS = 2.0;
// 暗転の時間の表（記録に無いとき。ゲームの FadeA：[秒, 黒の濃さ]、2 秒で開いた姿勢へ置き換える）
// 暗転の時間の倍率。ゲームの記録（全体で 4 秒）のままでは部品の見えない時間が長いので、黒の濃さの変わり方の形は
// そのままに時間だけを半分（全体で 2 秒）にする（2026-12-08 の本物の窓での確かめ）。記録の値は変えず、ここで縮める
export const FADE_TIME_SCALE = 0.5;
const DEFAULT_FADE_TIMING = Object.freeze({
  keys: [[0, 0], [1.75, 1], [2.25, 1], [4, 0]].map(([time, black]) => [time * FADE_TIME_SCALE, black]),
  jumpSeconds: 2.0 * FADE_TIME_SCALE});
const OPEN_ACTIONS = ['plain', 'fade', 'none'];

function normalizeFadeTiming(value) {
  const keys = Array.isArray(value?.keys)
    ? value.keys.map(key => finiteArray(key, 2)).filter(Boolean).sort((a, b) => a[0] - b[0]) : [];
  const jump = Number(value?.jump_seconds);
  if (keys.length < 2 || !Number.isFinite(jump)) return DEFAULT_FADE_TIMING;
  return {keys: keys.map(([time, black]) => [Math.max(0, time) * FADE_TIME_SCALE, Math.min(1, Math.max(0, black))]),
    jumpSeconds: Math.max(0, jump) * FADE_TIME_SCALE};
}

function finiteArray(value, length) {
  return Array.isArray(value) && value.length === length && value.every(item => Number.isFinite(Number(item)))
    ? value.map(Number) : null;
}

function normalizeQuaternion(q) {
  const length = Math.hypot(q[0], q[1], q[2], q[3]);
  return length > 1e-9 ? q.map(value => value / length) : [0, 0, 0, 1];
}

function normalizeBone(row) {
  const name = typeof row?.bone === 'string' ? row.bone : '';
  const pivot = finiteArray(row?.pivot_glb, 3);
  const quaternion = finiteArray(row?.open_quaternion_glb, 4);
  if (!name || !pivot || !quaternion) return null;
  const move = finiteArray(row?.open_move_glb, 3) || [0, 0, 0];
  const curve = Array.isArray(row?.curve_glb) ? row.curve_glb.map(item => finiteArray(item, 4)) : [];
  const curveMove = Array.isArray(row?.curve_move_glb) ? row.curve_move_glb.map(item => finiteArray(item, 3)) : [];
  return {
    name,
    main: row.main === true,
    confirmed: row.confirmed === true,
    // 確かめ方（parallel_axis・mirror_pair・aim など。記録の版 6〜8）。説明と数えるためだけに使う
    confirmedBy: typeof row.confirmed_by === 'string' ? row.confirmed_by : null,
    pivot,
    quaternion: normalizeQuaternion(quaternion),
    move,
    curve: curve.length >= 2 && curve.every(Boolean) ? curve.map(normalizeQuaternion) : null,
    curveMove: curveMove.length >= 2 && curveMove.every(Boolean) ? curveMove : null,
  };
}

/**
 * 契約の open_parts を、ページで使う形にする。
 * status：missing（記録が届いていない＝以前のサーバー）・unavailable（作れなかった。reason に理由）・
 * none（開く部品が無い車）・ready（parts に 1 つ以上）。
 */
export function normalizeOpenParts(data) {
  const empty = () => ({parts: [], bonePart: new Map(), boneStack: new Map()});
  if (!data || typeof data !== 'object') return {status: 'missing', reason: '', ...empty()};
  if (data.format !== OPEN_PARTS_FORMAT) {
    return {status: 'unavailable', reason: `format:${String(data.format || '')}`, ...empty()};
  }
  // 準備中の印（記録は受け口が後から作り、api/open-parts?record=<名前> で受け取る。2026-12-12）
  if (data.pending === true && typeof data.record === 'string' && data.record) {
    return {status: 'pending', reason: '', record: data.record, ...empty()};
  }
  if (data.available !== true) {
    return {status: 'unavailable', reason: String(data.reason || ''), ...empty()};
  }
  const parts = [];
  const seen = new Set();
  for (const row of Array.isArray(data.parts) ? data.parts : []) {
    const key = typeof row?.key === 'string' ? row.key : '';
    if (!key || seen.has(key)) continue;
    const bones = new Map();
    for (const boneRow of Array.isArray(row.bones) ? row.bones : []) {
      const bone = normalizeBone(boneRow);
      if (bone && !bones.has(bone.name)) bones.set(bone.name, bone);
    }
    const mainName = typeof row.main_bone === 'string' ? row.main_bone : '';
    const main = bones.get(mainName) || [...bones.values()].find(bone => bone.main) || null;
    if (!main) continue;
    const duration = Number(row.duration_seconds);
    const recordedMove = Number(row.move_meters);
    // 子孫の骨 → 値を使う動く骨（記録の版 6。部品の bones[] にある骨だけ）
    const follow = new Map();
    if (row.bone_follow && typeof row.bone_follow === 'object') {
      for (const [bone, mover] of Object.entries(row.bone_follow)) {
        if (typeof bone === 'string' && bone && bones.has(mover)) follow.set(bone, mover);
      }
    }
    seen.add(key);
    parts.push({
      key,
      event: typeof row.event === 'string' ? row.event : null,
      clipNumber: Number.isInteger(row.clip_number) ? row.clip_number : null,
      motion: row.motion === 'translation' ? 'translation' : 'rotation',
      doorStyle: typeof row.door_style === 'string' ? row.door_style : null,
      moveMeters: Number.isFinite(recordedMove) ? recordedMove : Math.hypot(...main.move),
      // ゲームのガレージでの開け方（記録の版 3。2026-12-08）。項目の無い古い記録は、今までどおり全部を曲線で動かす
      use: row.use !== false,
      openAction: OPEN_ACTIONS.includes(row.open_action) ? row.open_action : 'plain',
      explode: typeof row.explode === 'boolean' ? row.explode : row.use !== false,
      // ゲームの「全部閉める」で閉じるか（記録の版 12）。項目の無い古い記録は今までどおり全部を閉じる
      implode: typeof row.implode === 'boolean' ? row.implode : row.use !== false,
      hiddenWhenOpen: typeof row.hidden_when_open === 'boolean' ? row.hidden_when_open
        : row.motion === 'translation' && (Number.isFinite(recordedMove) ? recordedMove : 0) > OPEN_PART_AWAY_METERS,
      fadeHide: row.fade_hide === true,
      fadeTiming: normalizeFadeTiming(row.fade_timing),
      // 開ける前に閉じている必要がある部品のイベント（記録の版 10。点の前の条件）
      requiresClosed: Array.isArray(row.requires_closed)
        ? row.requires_closed.filter(name => typeof name === 'string' && name) : [],
      // 要る部品を開けると閉じる部品のイベント（記録の版 10。要る部品の塊と同じ骨を動かす物だけ）
      closedByOpen: Array.isArray(row.closed_by_open)
        ? row.closed_by_open.filter(name => typeof name === 'string' && name) : [],
      // 開いている間はこの部品を閉めることもできない部品のイベント（記録の版 17。動く範囲が重なる物）
      blockedBothWays: Array.isArray(row.blocked_both_ways)
        ? row.blocked_both_ways.filter(name => typeof name === 'string' && name) : [],
      // 鏡写しの写し（記録の版 17）：元の骨に載るメッシュを X の鏡に写した写しを、写しの骨の値で動かす
      mirrorCopies: Array.isArray(row.mirror_copies)
        ? row.mirror_copies.filter(copy => typeof copy?.source === 'string' && typeof copy?.bone === 'string'
          && bones.has(copy.bone)).map(copy => ({source: copy.source, bone: copy.bone})) : [],
      duration: Number.isFinite(duration) && duration > 0
        ? Math.min(MAX_DURATION, Math.max(MIN_DURATION, duration)) : DEFAULT_DURATION,
      bones,
      follow,
      main,
    });
  }
  const known = new Set(parts.map(part => part.key));
  const bonePart = new Map();
  if (data.bone_part && typeof data.bone_part === 'object') {
    for (const [bone, key] of Object.entries(data.bone_part)) {
      if (typeof key === 'string' && known.has(key)) bonePart.set(bone, key);
    }
  }
  // 2 つ以上の部品の動きが重なる骨（記録の版 8）：骨 → [{key, bone}]（内側から外側の順）。部品と値の骨が全部分かる物だけ
  const byKey = new Map(parts.map(part => [part.key, part]));
  const boneStack = new Map();
  if (data.bone_stack && typeof data.bone_stack === 'object') {
    for (const [bone, rows] of Object.entries(data.bone_stack)) {
      if (!Array.isArray(rows) || rows.length < 2) continue;
      const layers = rows.map(row => (Array.isArray(row) && byKey.get(row[0])?.bones.has(row[1])
        ? {key: row[0], bone: row[1]} : null));
      if (layers.every(Boolean) && new Set(layers.map(layer => layer.key)).size === layers.length) {
        boneStack.set(bone, layers);
      }
    }
  }
  return {status: parts.length ? 'ready' : 'none', reason: '', parts, bonePart, boneStack};
}

/**
 * 骨の名前から、メッシュを動かす部品と骨の値を引く。動かない骨（車体・root など）は null。
 * hiddenWhenOpen：開けている間（閉じきっていない間）は隠す（掛ける順を確かめていない骨）。
 * hiddenWhenFullyOpen：開ききったら隠す（記録の hidden_when_open。2026-12-08）。暗転の間に外す部品（fade_hide：2616 の
 *   エンジンの覆い・4354 のトランク・2487 の屋根）と、位置だけで 2 m より遠くへ動く部品（Isetta のトランク等）。
 * layers：重ねる動き（内側から外側の順の {part, bone, hiddenWhenOpen, hiddenWhenFullyOpen}）。重ならない骨は 1 つ
 *   （part・bone と同じ）。part・bone は bone_part の部品（今までの値）。
 */
export function openPartBinding(openParts, boneName) {
  if (!openParts || openParts.status !== 'ready' || typeof boneName !== 'string' || !boneName) return null;
  const key = openParts.bonePart.get(boneName);
  if (!key) return null;
  const part = openParts.parts.find(item => item.key === key);
  if (!part) return null;
  const own = part.bones.get(boneName) || part.bones.get(part.follow?.get(boneName));
  const bone = own || part.main;
  const primary = {part, bone, hiddenWhenOpen: bone.confirmed !== true, hiddenWhenFullyOpen: part.hiddenWhenOpen === true};
  const stack = openParts.boneStack?.get(boneName);
  const layers = stack && stack.some(layer => layer.key === key)
    ? stack.map(layer => {
      const layerPart = openParts.parts.find(item => item.key === layer.key);
      const layerBone = layerPart.bones.get(layer.bone);
      return {part: layerPart, bone: layerBone, hiddenWhenOpen: layerBone.confirmed !== true,
        hiddenWhenFullyOpen: layerPart.hiddenWhenOpen === true};
    })
    : [primary];
  return {...primary, layers};
}

/**
 * 重ねる動きの行列（列の順の 16 個）。progressOf(部品の key) で部品ごとの進みを引き、内側の部品の動きから順に掛ける
 * （M ＝ 外側 · … · 内側）。進みが 0 の層と、確かめていない骨の層（その間は隠す）は掛けない。全部掛けなければ null。
 */
export function openPartLayersMatrix(layers, progressOf) {
  let matrix = null;
  for (const layer of layers || []) {
    const progress = Number(progressOf(layer.part.key)) || 0;
    if (progress <= 0 || layer.hiddenWhenOpen) continue;
    const next = bonePoseMatrix(layer.bone, progress);
    matrix = matrix ? multiplyMatrices(next, matrix) : next;
  }
  return matrix;
}

function multiplyMatrices(a, b) {
  const out = new Array(16).fill(0);
  for (let column = 0; column < 4; column += 1) {
    for (let row = 0; row < 4; row += 1) {
      let sum = 0;
      for (let k = 0; k < 4; k += 1) sum += a[k * 4 + row] * b[column * 4 + k];
      out[column * 4 + row] = sum;
    }
  }
  return out;
}

function slerp(a, b, t) {
  let [bx, by, bz, bw] = b;
  let cos = a[0] * bx + a[1] * by + a[2] * bz + a[3] * bw;
  if (cos < 0) { cos = -cos; bx = -bx; by = -by; bz = -bz; bw = -bw; }
  let wa, wb;
  if (cos > 0.9995) {
    wa = 1 - t; wb = t;
  } else {
    const angle = Math.acos(Math.min(1, cos));
    const sin = Math.sin(angle);
    wa = Math.sin((1 - t) * angle) / sin;
    wb = Math.sin(t * angle) / sin;
  }
  return normalizeQuaternion([a[0] * wa + bx * wb, a[1] * wa + by * wb, a[2] * wa + bz * wb, a[3] * wa + bw * wb]);
}

/** 進み（0＝閉じた・1＝開いた。時間に比例）での、骨の回転（x, y, z, w）と位置の動き。曲線は記録の標本を補う。 */
export function bonePoseAt(bone, progress) {
  const p = Math.min(1, Math.max(0, Number(progress) || 0));
  let quaternion, move;
  if (bone.curve) {
    const at = p * (bone.curve.length - 1);
    const index = Math.min(bone.curve.length - 2, Math.floor(at));
    quaternion = slerp(bone.curve[index], bone.curve[index + 1], at - index);
  } else {
    quaternion = slerp([0, 0, 0, 1], bone.quaternion, p);
  }
  if (bone.curveMove) {
    const at = p * (bone.curveMove.length - 1);
    const index = Math.min(bone.curveMove.length - 2, Math.floor(at));
    const t = at - index;
    move = bone.curveMove[index].map((value, axis) => value + (bone.curveMove[index + 1][axis] - value) * t);
  } else {
    move = bone.move.map(value => value * p);
  }
  return {quaternion, move};
}

/** v' = q·(v − pivot) + pivot + move の行列（列の順の 16 個）。 */
export function bonePoseMatrix(bone, progress) {
  const {quaternion: [x, y, z, w], move} = bonePoseAt(bone, progress);
  const xx = x * x, yy = y * y, zz = z * z, xy = x * y, xz = x * z, yz = y * z, wx = w * x, wy = w * y, wz = w * z;
  const r = [
    1 - 2 * (yy + zz), 2 * (xy + wz), 2 * (xz - wy),
    2 * (xy - wz), 1 - 2 * (xx + zz), 2 * (yz + wx),
    2 * (xz + wy), 2 * (yz - wx), 1 - 2 * (xx + yy),
  ];
  const [px, py, pz] = bone.pivot;
  const rpx = r[0] * px + r[3] * py + r[6] * pz;
  const rpy = r[1] * px + r[4] * py + r[7] * pz;
  const rpz = r[2] * px + r[5] * py + r[8] * pz;
  return [
    r[0], r[1], r[2], 0,
    r[3], r[4], r[5], 0,
    r[6], r[7], r[8], 0,
    px + move[0] - rpx, py + move[1] - rpy, pz + move[2] - rpz, 1,
  ];
}

/** 進みを、目標へ向けて時間 dt（秒）だけ動かす（1 回の開け・閉めが duration 秒）。 */
export function stepOpenProgress(current, target, dtSeconds, duration) {
  const step = Math.max(0, Number(dtSeconds) || 0) / (duration > 0 ? duration : DEFAULT_DURATION);
  if (target > current) return Math.min(target, current + step);
  if (target < current) return Math.max(target, current - step);
  return current;
}

const PART_LABELS = Object.freeze({
  hood: 'open_parts.part.hood',
  trunk: 'open_parts.part.trunk',
  wing: 'open_parts.part.wing',
  roof: 'open_parts.part.roof',
  storage: 'open_parts.part.storage',
  storageR: 'open_parts.part.storage_right',
  // 1314 McLaren F1（storageM：左右の荷室を一緒に開ける）・MCL_F1GT_97（storageL）。全車種の開け閉めの部品の名前を
  // 2026-12-13 に調べ、名前の無い物はこの 2 つだけだった
  storageL: 'open_parts.part.storage_left',
  storageM: 'open_parts.part.storage_both',
  headlightL: 'open_parts.part.headlight_left',
  headlightR: 'open_parts.part.headlight_right',
  active_aero: 'open_parts.part.active_aero',
  vent: 'open_parts.part.vent',
  doorLR: 'open_parts.part.door_left_rear',
  doorRR: 'open_parts.part.door_right_rear',
});

/** 部品の名前の言葉の鍵と値（{key, params}）。前のドアは、後ろのドアがある車だけ「前」を付ける。 */
export function openPartLabel(part, parts) {
  const event = part.event || '';
  if (event === 'doorLF' || event === 'doorRF') {
    const rear = parts.some(other => other.event === 'doorLR' || other.event === 'doorRR');
    const side = event === 'doorLF' ? 'left' : 'right';
    return {key: `open_parts.part.door_${side}${rear ? '_front' : ''}`, params: {}};
  }
  if (PART_LABELS[event]) return {key: PART_LABELS[event], params: {}};
  if (event) return {key: 'open_parts.part.other', params: {name: event}};
  return {key: 'open_parts.part.clip', params: {number: part.clipNumber ?? part.key}};
}

/** 部品ごとのボタンを出す部品：ゲームのガレージに、その部品だけを開ける点がある物（use かつ open_action が none でない）。 */
export function openPartHasButton(part) {
  return part.use === true && part.openAction !== 'none';
}

/** 「全部開ける」で開ける部品：ゲームの全部開ける操作で一緒に開く物（use かつ explode）。曲線どおりに開ける。 */
export function openPartInOpenAll(part) {
  return part.use === true && part.explode === true;
}

function sameEvent(a, b) {
  return typeof a === 'string' && typeof b === 'string' && a.toLowerCase() === b.toLowerCase();
}

/**
 * 部品の排他（記録の版 10。ゲームの操作の点の前の条件）。
 * - openPartBlockers：この部品を開けるのに閉じている必要がある部品のうち、今開いている（isOpen が真の）物。1 つでもあれば
 *   ゲームではこの部品を開けられない（2175 RC F：トランクが開いている間は可動の空力部品を開けられない）。
 * - openPartsClosedBy：この部品を開けると閉じる部品（記録の closed_by_open。この部品の塊が、その部品の塊と同じ骨を
 *   動かす物だけ）。ゲームではトランクを開けると RC F の可動の空力部品が閉じる。918 Spyder の屋根は右のドアが閉じて
 *   いないと外せないが、右のドアを開けても外した屋根は戻らない（どちらも利用者の確かめ）。
 */
export function openPartBlockers(part, parts, isOpen) {
  return (part?.requiresClosed || []).flatMap(name => parts.filter(other => other !== part && sameEvent(other.event, name)))
    .filter(other => isOpen(other.key));
}

/**
 * 閉めるのを止める部品（記録の版 17 の blocked_both_ways）：この部品と動く範囲が重なり、閉じている必要がある部品のうち、
 * 今開いている物。1 つでもあればこの部品を閉められない（3823 MX-5 RF・3087 650S Spider の屋根は、トランクが開いている
 * 間は開けることも閉めることもできない）。
 */
export function openPartCloseBlockers(part, parts, isOpen) {
  return (part?.blockedBothWays || []).flatMap(name => parts.filter(other => other !== part && sameEvent(other.event, name)))
    .filter(other => isOpen(other.key));
}

export function openPartsClosedBy(part, parts) {
  if (!part?.event) return [];
  return parts.filter(other => other !== part && (other.closedByOpen || []).some(name => sameEvent(name, part.event)));
}

/**
 * 全部開けるで開ける部品：openPartInOpenAll の部品のうち、同じ操作で開く部品が閉じている必要がある物は外す
 * （ゲームの「すべて開く」では、RC F の可動の空力部品はトランクと一緒に開かず閉じる）。
 */
export function openPartsForOpenAll(parts) {
  const opening = parts.filter(openPartInOpenAll);
  return opening.filter(part => !openPartBlockers(part, opening, key => opening.some(other => other.key === key)).length);
}

/**
 * 「全部閉める」で閉じる部品：ゲームの全部閉める（CarEvents:Implode）で閉じる物（use かつ implode。記録の版 12）。
 * 暗転して外した 918 Spyder の屋根などは閉じない（その部品のボタンでだけ閉じる）。記録の版 14 から、implode は「全部開ける」で
 * 開く部品（explode）と同じ範囲（2792 GT40 Mk II の暗転のボンネットは全部閉めるでも変わらない）。
 */
export function openPartInCloseAll(part) {
  return part.use === true && part.implode === true;
}

/** 暗転の時刻 t（秒）の黒の濃さ（0〜1）。表の間は直線で結ぶ。 */
export function fadeBlackAt(timing, t) {
  const keys = timing?.keys?.length ? timing.keys : DEFAULT_FADE_TIMING.keys;
  if (t <= keys[0][0]) return keys[0][1];
  for (let index = 1; index < keys.length; index += 1) {
    const [time, black] = keys[index];
    if (t <= time) {
      const [previousTime, previousBlack] = keys[index - 1];
      const span = time - previousTime;
      return span > 0 ? previousBlack + (black - previousBlack) * (t - previousTime) / span : black;
    }
  }
  return keys[keys.length - 1][1];
}

/** 暗転の長さ（秒）：表の最後の時刻。 */
export function fadeDuration(timing) {
  const keys = timing?.keys?.length ? timing.keys : DEFAULT_FADE_TIMING.keys;
  return keys[keys.length - 1][0];
}
