// 純正の模様の板どうしの重なりの順（2026-12-22）。
//
// 原本の板（シェーダー car_livery、描く組の旗 0x38 = 覆う割合の透明）は深さを書いて描かれ、ゲームでは深さの比べで
// 手前の板が残る。原本の板は、上に見せる板を下の板より法線の向きに約 1 mm 外へずらして作ってある（4354 XJ-S の
// ドア・車体の Livery・Livery3 は Livery2 の 1 mm 外。紫の模様の上に「SPLIT SECOND」が見える）。ページは板を深さを書かずに
// 描く順で重ねる（同じ面の三角形どうしのちらつきを避けるため）ので、ここで板どうしの外・内を形から求め、外の板を後に描く。
// 同じ面にある板（ずれが無い）は、形では決められないので、今までの決まり（fallbackOrder の小さい物を先に描く）のままにする。
// 場所によって外・内が入れ替わる板の組（2026-12-22。4147 の前のバンパーの帯・3606 のボンネット等、10 車種 16 組）は、
// 部品ごとの順では再現できないので、三角形ごとに相手の外か内かで板を分け（splitPlate）、分けた欠片どうしを同じ決まりで
// 並べる。ゲームは深さの比べで決めるが、ページで深さを比べると、1 mm のずれは 5〜8 m 先で深さの値の 2〜5 段しかなく、
// 角度によってちらつく（2026-12-15 に深さを書く形をやめた理由）。分けた欠片の順なら、深さの細かさに頼らない。

// 重なりとみる頂点の距離と、外・内とみるずれ。車の大きさ（板のすべての頂点の囲みの一番長い辺）に対する割合
// （5 m の車で 1 cm と 0.2 mm）。
const NEAR_RATIO = 0.002;
const SEPARATION_RATIO = 0.00004;
// 外・内を決める票の数の下限と、多い方が少ない方の何倍あれば決めるか
const MIN_VOTES = 3;
const MAJORITY = 3;
// 入れ替わる組とみる下限：少ない方の票が、両方の票の合計のこの割合以上（同じ面の組の少しのぶれと分ける）
const MIXED_SHARE = 0.25;

function boundsOf(item) {
  const p = item.positions;
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < p.length; i += 3) {
    for (let k = 0; k < 3; k += 1) {
      const v = p[i + k];
      if (v < min[k]) min[k] = v;
      if (v > max[k]) max[k] = v;
    }
  }
  return {min, max};
}

function boxesTouch(a, b, pad) {
  for (let k = 0; k < 3; k += 1) {
    if (a.max[k] + pad < b.min[k] || b.max[k] + pad < a.min[k]) return false;
  }
  return true;
}

// 頂点を格子に分ける（一辺 cell）。
function gridOf(item, cell) {
  const grid = new Map();
  const p = item.positions;
  for (let i = 0, v = 0; i < p.length; i += 3, v += 1) {
    const key = `${Math.floor(p[i] / cell)},${Math.floor(p[i + 1] / cell)},${Math.floor(p[i + 2] / cell)}`;
    let list = grid.get(key);
    if (!list) grid.set(key, list = []);
    list.push(v);
  }
  return grid;
}

// b の各頂点について、a の一番近い頂点（near 以内）から a の法線の向きにどれだけ外か。外・内の票と近い頂点の数を返す。
function votes(a, gridA, b, near, separation) {
  const pa = a.positions;
  const na = a.normals;
  const pb = b.positions;
  const near2 = near * near;
  let outer = 0;
  let inner = 0;
  let close = 0;
  for (let i = 0; i < pb.length; i += 3) {
    const x = pb[i], y = pb[i + 1], z = pb[i + 2];
    const cx = Math.floor(x / near), cy = Math.floor(y / near), cz = Math.floor(z / near);
    let best = -1;
    let bestD = near2;
    for (let dx = -1; dx <= 1; dx += 1) {
      for (let dy = -1; dy <= 1; dy += 1) {
        for (let dz = -1; dz <= 1; dz += 1) {
          const list = gridA.get(`${cx + dx},${cy + dy},${cz + dz}`);
          if (!list) continue;
          for (const v of list) {
            const ex = x - pa[v * 3], ey = y - pa[v * 3 + 1], ez = z - pa[v * 3 + 2];
            const d = ex * ex + ey * ey + ez * ez;
            if (d <= bestD) {
              bestD = d;
              best = v;
            }
          }
        }
      }
    }
    if (best < 0) continue;
    close += 1;
    const s = (x - pa[best * 3]) * na[best * 3] + (y - pa[best * 3 + 1]) * na[best * 3 + 1]
      + (z - pa[best * 3 + 2]) * na[best * 3 + 2];
    if (s > separation) outer += 1;
    else if (s < -separation) inner += 1;
  }
  return {outer, inner, close};
}

// 2 つの板の関係：'a-over'（a が外）・'b-over'・'tie'（同じ面・入れ替わる）・null（重ならない）
export function plateRelation(a, b, near, separation, grids = new Map()) {
  const gridOfItem = item => {
    if (!grids.has(item)) grids.set(item, gridOf(item, near));
    return grids.get(item);
  };
  const ab = votes(a, gridOfItem(a), b, near, separation);   // b が a の外なら outer
  const ba = votes(b, gridOfItem(b), a, near, separation);   // a が b の外なら outer
  if (ab.close + ba.close < MIN_VOTES) return null;
  const bOver = ab.outer + ba.inner;
  const aOver = ab.inner + ba.outer;
  if (bOver >= MIN_VOTES && bOver >= MAJORITY * Math.max(aOver, 1)) return {relation: 'b-over', aOver, bOver};
  if (aOver >= MIN_VOTES && aOver >= MAJORITY * Math.max(bOver, 1)) return {relation: 'a-over', aOver, bOver};
  const mixed = aOver >= MIN_VOTES && bOver >= MIN_VOTES && Math.min(aOver, bOver) >= MIXED_SHARE * (aOver + bOver);
  return {relation: 'tie', aOver, bOver, ...(mixed ? {mixed: true} : {})};
}

// item の各頂点が、相手の板の一番近い頂点（near 以内）から相手の法線の向きにどれだけ外か（near 以内に無ければ NaN）
function offsetsFrom(item, other, gridOther, near) {
  const p = item.positions;
  const po = other.positions;
  const no = other.normals;
  const near2 = near * near;
  const out = new Float64Array(p.length / 3).fill(Number.NaN);
  for (let i = 0, v = 0; i < p.length; i += 3, v += 1) {
    const x = p[i], y = p[i + 1], z = p[i + 2];
    const cx = Math.floor(x / near), cy = Math.floor(y / near), cz = Math.floor(z / near);
    let best = -1;
    let bestD = near2;
    for (let dx = -1; dx <= 1; dx += 1) {
      for (let dy = -1; dy <= 1; dy += 1) {
        for (let dz = -1; dz <= 1; dz += 1) {
          const list = gridOther.get(`${cx + dx},${cy + dy},${cz + dz}`);
          if (!list) continue;
          for (const w of list) {
            const ex = x - po[w * 3], ey = y - po[w * 3 + 1], ez = z - po[w * 3 + 2];
            const d = ex * ex + ey * ey + ez * ez;
            if (d <= bestD) {
              bestD = d;
              best = w;
            }
          }
        }
      }
    }
    if (best >= 0) {
      out[v] = (x - po[best * 3]) * no[best * 3] + (y - po[best * 3 + 1]) * no[best * 3 + 1]
        + (z - po[best * 3 + 2]) * no[best * 3 + 2];
    }
  }
  return out;
}

// 入れ替わる相手（others）ごとに、三角形が相手の外か内かで板を分ける。三角形の頂点のうち相手に近い物のずれの平均が
// separation を超えれば外、-separation を下回れば内。相手に近くない三角形は外の側に入れる（相手と重ならないので、どちらの
// 欠片でも見え方は変わらない）。返す値：[{key, indices, positions, normals}]（欠片が 1 つなら null）。
export function splitPlate(item, others, near, separation, grids = new Map()) {
  const indices = item.indices;
  if (!indices || indices.length < 6 || !others.length) return null;
  const gridOfItem = other => {
    if (!grids.has(other)) grids.set(other, gridOf(other, near));
    return grids.get(other);
  };
  const offsets = others.map(other => offsetsFrom(item, other, gridOfItem(other), near));
  const parts = new Map();
  for (let t = 0; t < indices.length; t += 3) {
    let signature = '';
    for (const offset of offsets) {
      let sum = 0;
      let count = 0;
      for (let k = 0; k < 3; k += 1) {
        const value = offset[indices[t + k]];
        if (Number.isFinite(value)) {
          sum += value;
          count += 1;
        }
      }
      signature += count && sum / count < -separation ? '-' : '+';
    }
    if (!parts.has(signature)) parts.set(signature, []);
    parts.get(signature).push(indices[t], indices[t + 1], indices[t + 2]);
  }
  if (parts.size < 2) return null;
  return [...parts].map(([signature, list]) => {
    const used = [...new Set(list)].sort((a, b) => a - b);
    const positions = new Float32Array(used.length * 3);
    const normals = new Float32Array(used.length * 3);
    used.forEach((vertex, i) => {
      for (let k = 0; k < 3; k += 1) {
        positions[i * 3 + k] = item.positions[vertex * 3 + k];
        normals[i * 3 + k] = item.normals[vertex * 3 + k];
      }
    });
    return {key: `${item.key}#${signature}`, indices: Uint32Array.from(list), positions, normals};
  });
}

// items：[{key, group, fallbackOrder, positions, normals}]（位置・法線は世界の座標、法線は単位の長さ）。
// group が同じ板どうしだけ比べる（ページは、描く順の幅（車体の板・窓の板）と板のファイルの組にする）。
// 返す値：{orders: Map(key → {index, count}：組の中の順番 0..count-1、先に描く物から), relations: [...],
// changed: 形で外・内を決めた板の組の数}。形で外・内が決まる板の組が 1 つも無い組の板は orders に入れない（今までの順のまま）。
// 板が indices（三角形の頂点の番号）を持てば、入れ替わる組の板を三角形ごとに分け（splitPlate）、分けた欠片
// （鍵は「板の鍵#外内の印」）に順を付ける。返す値の splits：Map(板の鍵 → [{key, indices}])。
export function orderStockPlates(items) {
  const usable = items.filter(item => item.positions?.length >= 3 && item.normals?.length === item.positions.length);
  const all = boundsOf({positions: concatPositions(usable)});
  const size = Math.max(all.max[0] - all.min[0], all.max[1] - all.min[1], all.max[2] - all.min[2]);
  const orders = new Map();
  const relations = [];
  if (!Number.isFinite(size) || size <= 0) return {orders, relations, changed: 0, splits: new Map()};
  const near = size * NEAR_RATIO;
  const separation = size * SEPARATION_RATIO;
  const groups = new Map();
  for (const item of usable) {
    if (!groups.has(item.group)) groups.set(item.group, []);
    groups.get(item.group).push(item);
  }
  let changed = 0;
  const splits = new Map();
  for (const [group, original] of [...groups]) {
    // 入れ替わる組の板を欠片に分ける（欠片は元の板の fallbackOrder・組を受け継ぐ。同じ板の欠片どうしは比べない）
    const originalBounds = original.map(boundsOf);
    const grids = new Map();
    const mixedWith = original.map(() => []);
    for (let i = 0; i < original.length; i += 1) {
      for (let j = i + 1; j < original.length; j += 1) {
        if (!original[i].indices && !original[j].indices) continue;
        if (!boxesTouch(originalBounds[i], originalBounds[j], near)) continue;
        const found = plateRelation(original[i], original[j], near, separation, grids);
        if (!found?.mixed) continue;
        mixedWith[i].push(original[j]);
        mixedWith[j].push(original[i]);
      }
    }
    const members = [];
    original.forEach((item, i) => {
      const parts = mixedWith[i].length ? splitPlate(item, mixedWith[i], near, separation, grids) : null;
      if (!parts) {
        members.push(item);
        return;
      }
      splits.set(item.key, parts.map(part => ({key: part.key, indices: part.indices})));
      for (const part of parts) {
        members.push({...part, group: item.group, fallbackOrder: item.fallbackOrder, parent: item.key});
      }
    });
    groups.set(group, members);
  }
  for (const members of groups.values()) {
    const bounds = members.map(boundsOf);
    const grids = new Map();
    // 辺 from → to：from を先に描く。形で決めた辺（強い順）を先に入れ、輪になる辺は入れない
    const geometric = [];
    const fallback = [];
    for (let i = 0; i < members.length; i += 1) {
      for (let j = i + 1; j < members.length; j += 1) {
        if (members[i].parent && members[i].parent === members[j].parent) continue;
        if (!boxesTouch(bounds[i], bounds[j], near)) continue;
        const found = plateRelation(members[i], members[j], near, separation, grids);
        if (!found) continue;
        const a = members[i], b = members[j];
        relations.push({a: a.key, b: b.key, ...found});
        const [first, second] = a.fallbackOrder <= b.fallbackOrder ? [i, j] : [j, i];
        if (found.relation === 'b-over') geometric.push({from: i, to: j, strength: found.bOver - found.aOver});
        else if (found.relation === 'a-over') geometric.push({from: j, to: i, strength: found.aOver - found.bOver});
        else fallback.push({from: first, to: second, strength: 0});
      }
    }
    // 形で決まる組が無ければ、今までの順のまま（orders に入れない）
    if (!geometric.length) continue;
    const next = members.map(() => new Set());
    const reaches = (from, to) => {
      const stack = [from];
      const seen = new Set();
      while (stack.length) {
        const node = stack.pop();
        if (node === to) return true;
        if (seen.has(node)) continue;
        seen.add(node);
        for (const n of next[node]) stack.push(n);
      }
      return false;
    };
    geometric.sort((a, b) => b.strength - a.strength);
    for (const edge of geometric.concat(fallback)) {
      if (reaches(edge.to, edge.from)) continue;
      next[edge.from].add(edge.to);
    }
    // 輪の無い順に並べる。決まらない所は今までの順（fallbackOrder の小さい物から）
    const incoming = members.map(() => 0);
    next.forEach(set => set.forEach(to => { incoming[to] += 1; }));
    const ready = members.map((_, i) => i).filter(i => incoming[i] === 0);
    let index = 0;
    while (ready.length) {
      ready.sort((a, b) => members[a].fallbackOrder - members[b].fallbackOrder || a - b);
      const node = ready.shift();
      orders.set(members[node].key, {index, count: members.length});
      index += 1;
      for (const to of next[node]) {
        incoming[to] -= 1;
        if (incoming[to] === 0) ready.push(to);
      }
    }
    changed += geometric.length;
  }
  return {orders, relations, changed, splits};
}

function concatPositions(items) {
  const total = items.reduce((sum, item) => sum + item.positions.length, 0);
  const out = new Float32Array(total);
  let offset = 0;
  for (const item of items) {
    out.set(item.positions, offset);
    offset += item.positions.length;
  }
  return out;
}
