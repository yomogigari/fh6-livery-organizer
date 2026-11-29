// ペイントの画像の区画ごとの描き方（buildGpuLiveryDrawPlan）を、ページとは別の糸で作る（2026-11-28）。
// 作り方はページの糸で作るときと同じ関数・同じ入力で、結果の値も同じ。ページの糸は、その間に車体の GLB の解析や
// 材質の準備を進める（以前は区画の三角形の展開で、ページの糸が車 1 台 0.1〜0.3 秒ふさがっていた）。
// 受け取る物：{vectorBuffer, geometryBuffer, jobs: [{options}], workerIndex, workerCount}（options は
// buildGpuLiveryDrawPlan の引数と同じ。画像のステッカー（raster）の無いペイントだけ。rasterDecals は空）。
// 区画は何本かの糸で分けて作る（2026-11-28 の 2 回目）。どの糸も、区画ごとの重さの見積もり（区画に入る図形の三角形の
// 索引の数）から同じ割り振り（重い順に、見積もりの合計がいちばん小さい糸へ）を計算し、自分の分だけを作る（ページの糸に
// 次の区画を頼まない。ページの糸は GLB の解析でふさがっていることが多い）。workerCount が無ければ全部を作る。
// 区画ごとに {index, plan, ms} か {index, error} を返す。plan.packed は、描くときに 1 本の頂点の列で GPU へ送るための、
// 区画の全部の頂点を続けて詰めた物（packLiveryPlacementVertices と同じ。各 placement.vertices はその中の部分の
// 見え方）。詰められない大きさなら付けない（描く側が今までどおり 1 つずつ送る）。
import {buildGpuLiveryDrawPlan, packLiveryPlacementVertices, parseLiveryGeometryPack,
  parseLiveryVectorStream} from './gpu-livery-renderer.js';

function runJob(input, index) {
  const started = performance.now();
  try {
    const plan = buildGpuLiveryDrawPlan(input.vectorStream, input.geometryPack, {...input.jobs[index].options,
      rasterDecals: {entries: new Map()}});
    const packed = packLiveryPlacementVertices(plan.placements);
    const transfer = new Set();
    if (packed) {
      // 各区画の頂点を、詰めた列の中の見え方に置き換える（値は同じ。送るのは詰めた列 1 本だけ）
      for (const [placementIndex, placement] of plan.placements.entries()) {
        const range = packed.ranges[placementIndex];
        placement.vertices = packed.vertices.subarray(range.first * 6, (range.first + range.count) * 6);
      }
      plan.packed = packed;
      transfer.add(packed.vertices.buffer);
    } else {
      for (const placement of plan.placements) {
        if (placement?.vertices instanceof Float32Array) transfer.add(placement.vertices.buffer);
      }
    }
    self.postMessage({index, plan, ms: performance.now() - started}, [...transfer]);
  } catch (error) {
    self.postMessage({index, error: String(error?.message || error)});
  }
}

// どの糸でも同じになる割り振り。返すのは workerIndex の糸が作る区画の番号。
function assignedJobs(input, workerIndex, workerCount) {
  const all = input.jobs.map((_job, index) => index);
  if (!(workerCount > 1)) return all;
  const costs = new Map(all.map(index => [Number(input.jobs[index].options?.sectionIndex), 0]));
  for (const record of input.vectorStream.records) {
    if (!costs.has(record.section)) continue;
    const geometry = input.geometryPack.entries.get(record.shapeWord);
    costs.set(record.section, costs.get(record.section) + 1 + (geometry ? geometry.indices.length : 0));
  }
  const order = [...all].sort((a, b) => {
    const delta = costs.get(Number(input.jobs[b].options?.sectionIndex))
      - costs.get(Number(input.jobs[a].options?.sectionIndex));
    return delta || a - b;
  });
  const loads = new Array(workerCount).fill(0);
  const mine = [];
  for (const index of order) {
    let target = 0;
    for (let slot = 1; slot < workerCount; slot += 1) if (loads[slot] < loads[target]) target = slot;
    loads[target] += costs.get(Number(input.jobs[index].options?.sectionIndex)) + 1;
    if (target === workerIndex) mine.push(index);
  }
  return mine;
}

self.onmessage = event => {
  const {vectorBuffer, geometryBuffer, jobs, workerIndex, workerCount} = event.data || {};
  let input;
  try {
    input = {vectorStream: parseLiveryVectorStream(vectorBuffer), geometryPack: parseLiveryGeometryPack(geometryBuffer),
      jobs: jobs || []};
  } catch (error) {
    self.postMessage({index: -1, error: String(error?.message || error)});
    return;
  }
  for (const index of assignedJobs(input, Number(workerIndex) || 0, Number(workerCount) || 1)) runJob(input, index);
};
