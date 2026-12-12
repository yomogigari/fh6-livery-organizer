/**
 * 運転席からの視点（2026-12-07）。運転者の目の位置を、内装の部品（ハンドル・運転席のシート）の位置から求める。
 *
 * - ゲームの原本（Carbin・ModelBin）と参考製品の写しには、運転者の視点（車内のカメラ）の位置の値が見当たらなかった
 *   （参考製品が持つのは描く組の印 Cockpit・DriverlessCockpit だけ）。そのため、原本の部品の置き場所から求める。
 * - 座標は Viewer の車の座標（前が +Z、車の左が +X、上が +Y、単位はメートル）。
 * - 箱は {min: [x, y, z], max: [x, y, z]} の形（three.js に頼らない。試験で直接呼べるようにするため）。
 * - 求められないとき（ハンドルが無い・大きさが合わない等）は、推測で補わずに理由を返す。画面は視点を出さずに理由を出す。
 */

// 運転席から見る向き（車の座標）。左は車の左（+X）
export const DRIVER_VIEW_DIRECTIONS = Object.freeze({
  front: Object.freeze([0, 0, 1]),
  back: Object.freeze([0, 0, -1]),
  left: Object.freeze([1, 0, 0]),
  right: Object.freeze([-1, 0, 0]),
});

// 運転席の視点の縦の視野角（度）。外から見る視点（36 度）より広くして、前の窓を広く写す
export const DRIVER_VIEW_FOV = 64;
// 「拡大」の倍率（視野角を狭めて寄る。目の位置は動かさない）
export const DRIVER_VIEW_ZOOM = 2;
// 近くの面（ハンドル・横の窓）が切れないよう、手前の切り捨ての距離を短くする（メートル）
export const DRIVER_VIEW_NEAR = 0.01;

// 目の位置の目安（メートル）。人の座った姿勢の大まかな値で、車種ごとの補正はしない
const EYE_BELOW_SEAT_TOP = 0.12; // シートの一番上（ヘッドレストの上）から目まで
const EYE_ABOVE_WHEEL_MIN = 0.22; // ハンドルの中心から目まで（少なくとも）
const EYE_ABOVE_WHEEL_FALLBACK = 0.28; // シートが無いとき、ハンドルの中心から目まで
const EYE_BEHIND_WHEEL = 0.6; // ハンドルの中心から目まで（後ろへ）
const EYE_BEHIND_WHEEL_MIN = 0.38;
const EYE_AHEAD_OF_SEAT_BACK = 0.28; // シートの一番後ろ（ヘッドレストの後ろ）から目まで（前へ）
const SIDE_EYE_LEAN = 0.12; // 横を見るとき、身を乗り出す分（前へ。バケットシートの張り出しで塞がらないように）
const EYE_BELOW_ROOF = 0.06; // 車の一番上から目まで（少なくとも）
const BACK_EYE_ABOVE_HEADREST = 0.05; // 真ん中の運転席で後ろを見るとき、シートの一番上から目まで
// ハンドルとみなす大きさ（直径の目安。0.2〜0.6 m の外は別の物か、まとめて 1 つになった物）
const WHEEL_SIZE_MIN = 0.18;
const WHEEL_SIZE_MAX = 0.62;
// 真ん中の運転席とみなす幅（ハンドルの中心が車の中心線から 8 cm 以内）
const CENTER_SEAT_HALF_WIDTH = 0.08;
// 運転席のシートとみなす、ハンドルからの横のずれ
const SEAT_MAX_SIDE_OFFSET = 0.32;

// 部品の見分け：原本の中の形の名前（lo4_source_mesh_name。例：steeringWheel_a_LODS0・seatL_a_LODS0）を優先し、
// 無いときは出典のファイル名（lo4_source_entry の最後。例：steeringWheel_a.modelbin）で見る。
// シートの形は seatBeltL_a.modelbin の中に入っていることがある（Car 3960）ので、ファイル名だけでは決めない
const STEERING_WHEEL = /^steeringwheel/i;
const SEAT = /^(seat[lr]?|seats|driverseat|seatdriver)(_|$)/i;
const NOT_SEAT = /belt|label|rear/i;
// 一番詳しい形（LODS0・LOD0）か、段の印の無い形だけを使う（遠景用の形・__SLOD は使わない）
const LOWER_DETAIL = /_lods?[1-9]|__slod/i;

function partLabel(sourceEntry, meshName) {
  const name = String(meshName || '').split('::').pop().trim();
  if (name) return name;
  return String(sourceEntry || '').split(/[\\/]/).pop().replace(/\.modelbin$/i, '');
}

/**
 * 部品の中の形の名前と出典から、運転席の視点に使う部品の種類を返す。
 * @returns {'steering_wheel'|'seat'|null}
 */
export function driverViewPartKind(sourceEntry, meshName = '') {
  const label = partLabel(sourceEntry, meshName);
  if (!label || LOWER_DETAIL.test(label)) return null;
  if (STEERING_WHEEL.test(label)) return 'steering_wheel';
  if (SEAT.test(label) && !NOT_SEAT.test(label)) return 'seat';
  return null;
}

function validBox(box) {
  return box && Array.isArray(box.min) && Array.isArray(box.max) && box.min.length === 3 && box.max.length === 3
    && [...box.min, ...box.max].every(Number.isFinite) && box.min.every((v, i) => v <= box.max[i]);
}

function unionBoxes(boxes) {
  const valid = boxes.filter(validBox);
  if (!valid.length) return null;
  return {
    min: [0, 1, 2].map(i => Math.min(...valid.map(box => box.min[i]))),
    max: [0, 1, 2].map(i => Math.max(...valid.map(box => box.max[i]))),
  };
}

const center = box => box.min.map((v, i) => (v + box.max[i]) * 0.5);
const size = box => box.min.map((v, i) => box.max[i] - v);
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const round3 = value => Math.round(value * 1000) / 1000;

/**
 * ハンドルを側（左・右・真ん中）ごとにまとめる。1 つの部品の箱が左右にまたがっていても（左右の両方を持つ車）、
 * 側ごとに分けてから大きさを確かめる。
 */
function steeringWheelBySide(boxes) {
  const sides = {left: [], right: [], center: []};
  for (const box of boxes.filter(validBox)) {
    const x = center(box)[0];
    if (x > CENTER_SEAT_HALF_WIDTH) sides.left.push(box);
    else if (x < -CENTER_SEAT_HALF_WIDTH) sides.right.push(box);
    else sides.center.push(box);
  }
  return Object.fromEntries(Object.entries(sides).map(([side, list]) => [side, unionBoxes(list)]));
}

/**
 * 運転者の目の位置を求める。
 * @param {{steeringWheels: object[], seats: object[], vehicle: object}} parts
 *   steeringWheels：ハンドルの部品の箱、seats：シートの部品の箱、vehicle：車体（塗装・ガラス）の箱
 * @returns {{available: boolean, reason?: string, eye?: number[], side?: string, basis?: string,
 *   steeringWheelCenter?: number[], seatBox?: object}}
 */
export function driverEyePosition({steeringWheels = [], seats = [], vehicle = null} = {}) {
  if (!validBox(vehicle)) return {available: false, reason: 'no_vehicle_bounds'};
  if (!steeringWheels.some(validBox)) return {available: false, reason: 'no_steering_wheel'};
  const bySide = steeringWheelBySide(steeringWheels);
  // 左右の両方にハンドルがある車は、どちらが運転席か決められない
  if (bySide.left && bySide.right) return {available: false, reason: 'two_steering_wheels'};
  const side = bySide.left ? 'left' : bySide.right ? 'right' : 'center';
  const wheel = bySide[side];
  const wheelSize = Math.max(...size(wheel));
  if (wheelSize < WHEEL_SIZE_MIN || wheelSize > WHEEL_SIZE_MAX) {
    return {available: false, reason: 'steering_wheel_size', steeringWheelSize: round3(wheelSize)};
  }
  const wheelCenter = center(wheel);
  const car = vehicle;
  const inside = wheelCenter.every((v, i) => v > car.min[i] && v < car.max[i]);
  if (!inside) return {available: false, reason: 'steering_wheel_outside'};
  // 運転席のシート：ハンドルの横の帯（ハンドルの中心 ±SEAT_MAX_SIDE_OFFSET）に掛かり、ハンドルより後ろにある物。
  // 左右のシートが 1 つの部品にまとまっていることがあるので、帯の外は切り取ってから使う
  const bandLow = wheelCenter[0] - SEAT_MAX_SIDE_OFFSET;
  const bandHigh = wheelCenter[0] + SEAT_MAX_SIDE_OFFSET;
  const driverSeats = seats.filter(validBox)
    .filter(box => box.max[0] > bandLow && box.min[0] < bandHigh)
    .map(box => ({min: [Math.max(box.min[0], bandLow), box.min[1], box.min[2]],
      max: [Math.min(box.max[0], bandHigh), box.max[1], box.max[2]]}))
    .filter(box => center(box)[2] < wheelCenter[2] && box.max[1] > wheelCenter[1]);
  const seat = unionBoxes(driverSeats);
  const roof = car.max[1] - EYE_BELOW_ROOF;
  let y;
  let z;
  let basis;
  if (seat) {
    basis = 'steering_wheel_and_seat';
    y = Math.max(seat.max[1] - EYE_BELOW_SEAT_TOP, wheelCenter[1] + EYE_ABOVE_WHEEL_MIN);
    z = clamp(wheelCenter[2] - EYE_BEHIND_WHEEL, seat.min[2] + EYE_AHEAD_OF_SEAT_BACK,
      wheelCenter[2] - EYE_BEHIND_WHEEL_MIN);
  } else {
    basis = 'steering_wheel';
    y = wheelCenter[1] + EYE_ABOVE_WHEEL_FALLBACK;
    z = wheelCenter[2] - EYE_BEHIND_WHEEL;
  }
  y = Math.min(y, roof);
  const eye = [wheelCenter[0], y, z];
  if (!eye.every((v, i) => v > car.min[i] && v < car.max[i])) return {available: false, reason: 'eye_outside'};
  // 後ろを見るときの目：運転席のままだと自分のシートのヘッドレストで塞がるので、車の中心線（左右のシートの間）へ寄せる。
  // 真ん中の運転席の車は、ヘッドレストの上から見る（屋根より下に収める）
  const backEye = side === 'center'
    ? [eye[0], Math.min(Math.max(eye[1], (seat ? seat.max[1] : eye[1]) + BACK_EYE_ABOVE_HEADREST), roof), eye[2]]
    : [(car.min[0] + car.max[0]) * 0.5, eye[1], eye[2]];
  // 横を見るときの目：少し前へ乗り出す（ハンドルに近づきすぎない所まで）
  const sideEye = [eye[0], eye[1], Math.min(eye[2] + SIDE_EYE_LEAN, wheelCenter[2] - EYE_BEHIND_WHEEL_MIN)];
  return {
    available: true,
    eye: eye.map(round3),
    // 向きごとの目の位置（前は eye と同じ）
    eyes: {front: eye.map(round3), back: backEye.map(round3), left: sideEye.map(round3), right: sideEye.map(round3)},
    side,
    basis,
    steeringWheelCenter: wheelCenter.map(round3),
    seatBox: seat ? {min: seat.min.map(round3), max: seat.max.map(round3)} : null,
  };
}

/** 拡大の入・切に合わせた縦の視野角（度）。拡大は視野角の正接を倍率で割る */
export function driverViewFov(zoomed) {
  if (!zoomed) return DRIVER_VIEW_FOV;
  const half = (DRIVER_VIEW_FOV * Math.PI) / 360;
  return (Math.atan(Math.tan(half) / DRIVER_VIEW_ZOOM) * 360) / Math.PI;
}
