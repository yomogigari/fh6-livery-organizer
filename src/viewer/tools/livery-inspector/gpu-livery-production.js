import {parseRasterDecalPack} from './gpu-raster-logo.js';
import {
  GpuLiveryOffscreenRenderer,
  buildGpuLiveryDrawPlan,
  parseLiveryGeometryPack,
  parseLiveryVectorStream,
} from './gpu-livery-renderer.js';
import {GpuOnlyDirectAtlas} from './gpu-only-direct-atlas.js';
import {GpuPaintUnavailableError, requireGpuPaintRuntime, assertGpuAtlasComplete} from './gpu-paint-runtime-gate.js';

const RUNTIME_FORMAT = 'lo4fh6_gpu_livery_production_runtime_v1';
// 区画の描き方を作る別の糸の数の上限（2026-11-28）。区画は 10 前後で、重いのは数個なので、これ以上は効かない。
const PLAN_WORKER_LIMIT = 4;

async function fetchJson(path) {
  const response = await fetch(path, {cache: 'no-store'});
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
}

async function fetchBytes(path) {
  const response = await fetch(path, {cache: 'no-store'});
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return response.arrayBuffer();
}

function createCanvas(width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.trunc(width));
  canvas.height = Math.max(1, Math.trunc(height));
  return canvas;
}

function sectionPixels(section, paintSize) {
  const region = Array.from(section?.paint_region || []).map(Number);
  if (region.length !== 4 || region.some(value => !Number.isFinite(value))) {
    throw new Error(`GPU livery paint region is invalid for ${section?.section || '?'}`);
  }
  const left = Math.round(region[0] * paintSize[0]);
  const top = Math.round(region[1] * paintSize[1]);
  const right = Math.round(region[2] * paintSize[0]);
  const bottom = Math.round(region[3] * paintSize[1]);
  if (right <= left || bottom <= top) throw new Error('GPU livery paint region has no area');
  return {left, top, width: right - left, height: bottom - top};
}

// r427：描画計画から任意の概略空間統計を作る。
// 画素座標・原本の色・画像・作者ID・Liveryメタデータを外へ出さない。
// 4×4区画は面相対であり、通常モードの合成処理は変更しない。
export function buildSourceCoverageDiagnostic(plan, runtimeManifest, sectionName, meta = {}) {
  const profile = runtimeManifest?.canonical_section_profiles?.[sectionName] || {};
  const categoryCounts = {
    paint_solid: 0,
    paint_vertex_alpha: 0,
    mask_solid: 0,
    mask_vertex_alpha: 0,
  };
  let fullyInside = 0;
  let partiallyClipped = 0;
  let fullyOutside = 0;
  for (const placement of plan?.placements || []) {
    const key = `${placement.mode === 'mask' ? 'mask' : 'paint'}_${placement.hasVertexAlpha ? 'vertex_alpha' : 'solid'}`;
    if (Object.prototype.hasOwnProperty.call(categoryCounts, key)) categoryCounts[key] += 1;
    const bounds = Array.from(placement?.clipBounds || []).map(Number);
    if (bounds.length !== 4 || bounds.some(value => !Number.isFinite(value))) continue;
    const [minX, minY, maxX, maxY] = bounds;
    if (maxX < -1 || minX > 1 || maxY < -1 || minY > 1) fullyOutside += 1;
    else if (minX >= -1 && maxX <= 1 && minY >= -1 && maxY <= 1) fullyInside += 1;
    else partiallyClipped += 1;
  }
  const expectedStream = Number(profile.stream_record_count ?? runtimeManifest?.section_counts?.[sectionName] ?? 0);
  return {
    canonical_shape_count: Number(profile.canonical_shape_count || 0),
    valid_affine_shape_count: Number(profile.valid_affine_shape_count || 0),
    manifest_stream_record_count: expectedStream,
    dropped_before_stream_count: Number(profile.dropped_before_stream_count || 0),
    canonical_paint_shape_count: Number(profile.paint_shape_count || 0),
    canonical_mask_shape_count: Number(profile.mask_shape_count || 0),
    canonical_raster_shape_count: Number(profile.raster_shape_count || 0),
    canonical_opaque_color_shape_count: Number(profile.opaque_color_shape_count || 0),
    canonical_semitransparent_color_shape_count: Number(profile.semitransparent_color_shape_count || 0),
    canonical_transparent_color_shape_count: Number(profile.transparent_color_shape_count || 0),
    draw_plan_source_record_count: Number(plan?.sourceRecordCount || 0),
    draw_plan_vector_record_count: Number(plan?.vectorRecordCount || 0),
    record_count_delta: Number(plan?.sourceRecordCount || 0) - expectedStream,
    placement_count: Number(plan?.placements?.length || 0),
    triangle_count: Number(plan?.triangleCount || 0),
    raster_record_count: Number(plan?.rasterRecordCount || 0),
    missing_geometry_count: Number(plan?.missingGeometryCount || 0),
    paint_solid_placement_count: categoryCounts.paint_solid,
    paint_vertex_alpha_placement_count: categoryCounts.paint_vertex_alpha,
    mask_solid_placement_count: categoryCounts.mask_solid,
    mask_vertex_alpha_placement_count: categoryCounts.mask_vertex_alpha,
    fully_inside_viewport_placement_count: fullyInside,
    partially_clipped_viewport_placement_count: partiallyClipped,
    fully_outside_viewport_placement_count: fullyOutside,
    source_size: Array.from(meta?.source_size || []).map(Number),
    tile_size: Array.from(meta?.tile_size || []).map(Number),
    world_bounds: Array.from(meta?.world_bounds || []).map(Number),
  };
}

function sectionReport(sectionName, width, height, sourceCoverage = null) {
  const report = {
    section: sectionName,
    tile_width: width,
    tile_height: height,
    tile_pixels: Math.max(1, width * height),
    accepted: true,
    acceptance_mode: 'webgl2-gpu-only-fbo',
  };
  if (sourceCoverage) report.source_coverage_diagnostic = sourceCoverage;
  return report;
}

export function resolveSectionIndex(runtimeManifest, sectionName) {
  const contractValue = runtimeManifest?.contract_section_index?.[sectionName];
  const legacyValue = runtimeManifest?.section_index?.[sectionName];
  const value = contractValue ?? legacyValue;
  const sectionIndex = Number(value);
  if (!Number.isInteger(sectionIndex) || sectionIndex < 0) {
    throw new Error(`GPU livery section index is unavailable for ${sectionName || '?'}`);
  }
  return sectionIndex;
}

export function resolveProductionRenderSize(sourceSize, adapter = {}) {
  const supersample = Math.max(1, Math.trunc(Number(adapter.section_composite_supersample || 1)));
  return {
    supersample,
    width: Math.max(1, Math.trunc(Number(sourceSize?.[0] || 0))) * supersample,
    height: Math.max(1, Math.trunc(Number(sourceSize?.[1] || 0))) * supersample,
  };
}

// 原本canonical → GPUストリーム → WebGL2描画計画で、図形を1件も欠落させない。
// 診断JSONで差分を報告するだけではなく、製品描画を開始する前に停止する。
export function requireGpuSourceSectionComplete(plan, runtimeManifest, sectionName) {
  const profile = runtimeManifest?.canonical_section_profiles?.[sectionName];
  if (!profile || !Array.isArray(plan?.placements)) {
    throw new GpuPaintUnavailableError('原本GPU図形完全性: 製品11面の署名済み計数がありません: ' + sectionName);
  }
  const counts = [
    profile.canonical_shape_count,
    profile.valid_affine_shape_count,
    profile.stream_record_count,
    profile.dropped_before_stream_count,
    plan.sourceRecordCount,
    plan.vectorRecordCount,
    plan.rasterRecordCount,
    plan.placements.length,
  ];
  if (!counts.every(n => Number.isSafeInteger(n) && n >= 0)) {
    throw new GpuPaintUnavailableError('原本GPU図形完全性: 面の件数が不正です: ' + sectionName);
  }
  const [canonical, validAffine, stream, dropped, source, vector, raster, placements] = counts;
  if (canonical !== validAffine || dropped !== 0 || stream !== canonical
      || source !== canonical || vector + raster !== canonical
      || placements !== canonical
      || plan.missingGeometryCount !== 0 || plan.missingRasterCount !== 0) {
    throw new GpuPaintUnavailableError('原本GPU図形完全性: 欠落を検出しました: ' + sectionName);
  }
  return {sourceRecordCount: canonical, gpuPlacementCount: placements};
}

// 区画 1 つの描き方を作る引数（buildGpuLiveryDrawPlan の options。rasterDecals は呼んだ側が足す）と描く大きさ。
function sectionPlanJob(section, runtimeManifest) {
  const meta = section?.gpu_paint_adapter || {};
  if (meta.format !== 'lo4fh6_gpu_paint_adapter_section_v1') {
    throw new GpuPaintUnavailableError('GPU section metadata missing: ' + String(section?.section || '?'));
  }
  const sourceSize = Array.from(meta.source_size || []).map(Number);
  const tileSize = Array.from(meta.tile_size || []).map(Number);
  const worldBounds = Array.from(meta.world_bounds || []).map(Number);
  for (const [label, size] of [['source', sourceSize], ['tile', tileSize]]) {
    if (size.length !== 2 || size.some(value => !Number.isSafeInteger(value) || value < 1)) {
      throw new GpuPaintUnavailableError('GPU livery ' + label + ' size invalid');
    }
  }
  const sectionIndex = resolveSectionIndex(runtimeManifest, section.section);
  const adapter = runtimeManifest.adapter || {};
  const renderSize = resolveProductionRenderSize(sourceSize, adapter);
  return {meta, renderSize, options: {
    sectionIndex,
    worldBounds,
    solidRasterMode: String(adapter.solid_raster_mode || 'pillow-grid-centers'),
    solidMaskRasterMode: String(adapter.solid_mask_raster_mode || 'pillow-grid-centers'),
    solidMaskPlacementAlphaMode: String(adapter.solid_mask_placement_alpha_mode || 'binary'),
    viewportSize: [renderSize.width, renderSize.height],
  }};
}

// 区画の描き方を作る別の糸は、作り終えたら捨てずに次のペイントで使い回す（2026-11-28 の 3 回目）。以前は毎回
// 新しく立て、糸ごとに台本（gpu-livery-plan-worker.js と、それが読む 2 つ）を読み直していた。入れ替えでは、その読み込みが
// 部品の画像の束の後ろで待ち、描き方がそろうまで 0.3〜0.5 秒かかっていた。糸は 1 回の頼みごとに入力を読み直すので
// （gpu-livery-plan-worker.js の onmessage）、前のペイントの状態は残らない。失敗した糸は使い回さずに捨てる。
const idlePlanWorkers = [];

function planWorkerCount(jobCount) {
  return Math.max(1, Math.min(jobCount, PLAN_WORKER_LIMIT,
    Math.max(1, (Number(globalThis.navigator?.hardwareConcurrency) || 2) - 1)));
}

function dropIdlePlanWorker(worker) {
  const index = idlePlanWorkers.indexOf(worker);
  if (index >= 0) idlePlanWorkers.splice(index, 1);
  worker.terminate();
}

function keepIdlePlanWorker(worker) {
  worker.onmessage = null;
  // 待っている間に読み込みに失敗した糸は捨てる（使うときに新しく立てる）
  worker.onerror = event => { event?.preventDefault?.(); dropIdlePlanWorker(worker); };
  if (idlePlanWorkers.length < PLAN_WORKER_LIMIT) idlePlanWorkers.push(worker);
  else worker.terminate();
}

function takePlanWorker() {
  return idlePlanWorkers.pop() || new Worker(new URL('./gpu-livery-plan-worker.js', import.meta.url), {type: 'module'});
}

// 区画の描き方の糸を、使う前に立てておく（台本の読み込みを済ませておく）。ページが暇なときに呼ぶ。立てた数を返す。
export function prewarmPlanWorkers() {
  if (typeof Worker !== 'function') return 0;
  try {
    const count = planWorkerCount(PLAN_WORKER_LIMIT);
    while (idlePlanWorkers.length < count) {
      keepIdlePlanWorker(new Worker(new URL('./gpu-livery-plan-worker.js', import.meta.url), {type: 'module'}));
    }
  } catch (_error) {
    // 立てられなければ、使うときに今までどおり立てる
  }
  return idlePlanWorkers.length;
}

// 区画ごとの描き方を別の糸（gpu-livery-plan-worker.js）で作る。plan(i) は i 番目の区画の描き方を返す。別の糸を
// 使えないとき・別の糸が失敗したときは、ページの糸で同じ関数で作る（結果は同じ）。
function startSectionPlans(vectorBuffer, geometryBuffer, jobs, useWorker) {
  let local = null;
  const localPlan = index => {
    if (!local) local = {vectorStream: parseLiveryVectorStream(vectorBuffer), geometryPack: parseLiveryGeometryPack(geometryBuffer)};
    return buildGpuLiveryDrawPlan(local.vectorStream, local.geometryPack, {...jobs[index].options,
      rasterDecals: jobs[index].rasterDecals});
  };
  // 別の糸は何本か立て、区画を分けて作る（2026-11-28 の 2 回目）。割り振りは各糸が同じ見積もりから自分で決める
  // （gpu-livery-plan-worker.js。ページの糸に次の区画を頼まない）。区画の順番と結果は 1 本のときと同じ。
  const workers = [];
  const waiting = new Map();
  const arrived = new Map();
  const stats = {workers: 0, workerMs: 0, maxSectionMs: 0};
  let failed = !useWorker;
  let finished = 0;
  const closeWorkers = () => {
    for (const worker of workers) worker.terminate();
    workers.length = 0;
  };
  // 全部の区画を受け取った：糸は次のペイントのために残す
  const releaseWorkers = () => {
    for (const worker of workers) keepIdlePlanWorker(worker);
    workers.length = 0;
  };
  const failAll = () => {
    failed = true;
    closeWorkers();
    for (const [index, resolve] of waiting) resolve(null);
    waiting.clear();
  };
  if (useWorker) {
    try {
      const count = planWorkerCount(jobs.length);
      const options = jobs.map(job => ({options: job.options}));
      for (let slot = 0; slot < count; slot += 1) {
        const worker = takePlanWorker();
        worker.onmessage = event => {
          const {index, plan, error, ms} = event.data || {};
          // 入力を読めなかった：全部ページの糸で作る（同じ関数なので、同じ失敗ならページの糸でも同じく失敗する）
          if (index === -1) { failAll(); return; }
          // 失敗した区画は、ページの糸で作る
          const value = error !== undefined ? null : plan;
          if (Number.isFinite(ms)) {
            stats.workerMs += ms;
            stats.maxSectionMs = Math.max(stats.maxSectionMs, ms);
          }
          if (waiting.has(index)) {
            waiting.get(index)(value);
            waiting.delete(index);
          } else {
            arrived.set(index, value);
          }
          finished += 1;
          if (finished >= jobs.length) releaseWorkers();
        };
        worker.onerror = event => { event?.preventDefault?.(); failAll(); };
        // 別の糸へは写しを渡す（ページの糸は、別の糸が失敗したときに同じデータで作り直す）
        worker.postMessage({jobs: options, workerIndex: slot, workerCount: count,
          vectorBuffer: vectorBuffer.slice(0), geometryBuffer: geometryBuffer.slice(0)});
        workers.push(worker);
      }
      stats.workers = count;
    } catch (_error) {
      failAll();
    }
  }
  return {
    async plan(index) {
      if (!failed || arrived.has(index)) {
        const received = arrived.has(index) ? arrived.get(index)
          : await new Promise(resolve => { if (failed) resolve(null); else waiting.set(index, resolve); });
        arrived.delete(index);
        if (received) return received;
      }
      return localPlan(index);
    },
    dispose() { failAll(); },
    stats,
  };
}

function renderGpuTile(renderer, vectorStream, geometryPack, rasterDecals, section, runtimeManifest, directAtlas, box) {
  const job = sectionPlanJob(section, runtimeManifest);
  const planStart = performance.now();
  const plan = buildGpuLiveryDrawPlan(vectorStream, geometryPack, {...job.options, rasterDecals});
  return renderGpuTilePlan(renderer, plan, job, performance.now() - planStart, section, runtimeManifest, directAtlas, box);
}

function renderGpuTilePlan(renderer, plan, job, planBuildMs, section, runtimeManifest, directAtlas, box) {
  if (!directAtlas) throw new GpuPaintUnavailableError('direct GPU atlas missing');
  const {meta, renderSize} = job;
  if (!plan.strictReady) {
    throw new GpuPaintUnavailableError(`section ${section.section} incomplete: missing=${plan.missingGeometryCount} raster=${plan.rasterRecordCount}`);
  }
  requireGpuSourceSectionComplete(plan, runtimeManifest, String(section.section || ''));
  const sourceCoverage = buildSourceCoverageDiagnostic(plan, runtimeManifest, String(section.section || ''), meta);
  const webglStart = performance.now();
  const target = renderer.render(plan, renderSize.width, renderSize.height, {captureOwners: false});
  const webglRenderMs = performance.now() - webglStart;
  const composeStart = performance.now();
  try {
    directAtlas.compose(target, meta, box, Number(meta.padding_pixels || 0));
    return {sourceCoverage, profile: {
      planBuildMs, webglRenderMs, composeMs: performance.now() - composeStart,
      readbackResolveMs: 0, readPixelsMs: 0, pixelConvertMs: 0, canvasResolveMs: 0,
    }};
  } finally {
    if (target.ownerTarget) renderer.disposeTarget(target.ownerTarget);
    renderer.disposeTarget(target);
  }
}

// 描画の側の文脈で作ったペイントの画像の GL のエラーを、GPU が作る命令を片付けた後に確かめる（2026-11-28 の 3 回目）。
// 以前は作り終えた直後に gl.getError を呼び、命令が片付くまでページの糸が止まっていた（入れ替えで 30〜50 ms）。
// fence が片付いたかは、ページの糸を止めずに（clientWaitSync の待ち時間 0）少しずつ見る。ページの糸が暇で、ペイントの
// 画像を待っているだけのとき（段に分けた表示の第 0 段など）に長く待たないよう、見るのは FENCE_WAIT_LIMIT_MS まで。
// 過ぎたら以前と同じくその場で確かめる。確かめる中身（作り始めから確かめる時までに GL のエラーが無いこと）は以前と
// 同じか、それより広い。
// 上限は 250 ms（2026-11-30。以前は 16 ms。2 回目に開く車では GPU が片付くまで 100 ms 前後かかり、16 ms を過ぎた後の
// getError で、ページの糸が GLB の解析・部品の画像の変換をせずに止まっていた。見る間隔は setTimeout の 0 なので、
// ページの糸が暇なときに遅れるのは数 ms まで）。
const FENCE_WAIT_LIMIT_MS = 250;
async function confirmSharedAtlas(gl, fence) {
  try {
    const started = performance.now();
    for (;;) {
      if (typeof gl.isContextLost === 'function' && gl.isContextLost()) {
        throw new GpuPaintUnavailableError('WebGL2 context lost during paint');
      }
      if (gl.clientWaitSync(fence, 0, 0) !== gl.TIMEOUT_EXPIRED) break;
      if (performance.now() - started >= FENCE_WAIT_LIMIT_MS) break;
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  } finally {
    gl.deleteSync(fence);
  }
  const error = gl.getError();
  if (error !== gl.NO_ERROR) {
    throw new GpuPaintUnavailableError(`GPU raster or atlas failure: GPU-only atlas resolve failed: GL error ${error}`);
  }
}

export async function buildProductionGpuPaintAtlas(renderContract, options = {}) {
  // 実行素材の取得前にGPU専用契約を検査し、CPUペイントAtlasへの代替を拒否する。
  if (renderContract?.cpu_shadow_policy !== 'gpu-only'
      || renderContract?.paint_rasterizer !== 'webgl2-only'
      || renderContract?.files?.paint) {
    throw new GpuPaintUnavailableError('only signed WebGL2 livery paint contracts are accepted');
  }
  const paintSize = Array.from(renderContract.paint_size || []).map(Number);
  if (paintSize.length !== 2 || paintSize.some(n => !Number.isSafeInteger(n) || n < 1)) {
    throw new GpuPaintUnavailableError('paint dimensions invalid');
  }
  const sections = renderContract.sections;
  if (!Array.isArray(sections) || sections.length < 1 || new Set(sections.map(s => s.section)).size !== sections.length) {
    throw new GpuPaintUnavailableError('paint section contract empty or duplicated');
  }
  // options.sharedGl：描画の側の文脈（three.js の WebGL）で作る（2026-11-28）。別の文脈のキャンバスで作ると、
  // three.js へ写すとき GPU の側で長く待つ（6144×2766 で約 0.2 秒）。作る前と後で options.resetSharedState() を呼び、
  // three.js が覚えている GL の状態を初めの値に戻す。結果は atlasTexture（SRGB8_ALPHA8 の WebGLTexture）で返す。
  const sharedGl = options?.sharedGl || null;
  const resetSharedState = typeof options?.resetSharedState === 'function' ? options.resetSharedState : () => {};
  const glCanvas = sharedGl ? {width: paintSize[0], height: paintSize[1]} : createCanvas(paintSize[0], paintSize[1]);
  const gl = sharedGl || glCanvas.getContext('webgl2', {
    alpha: true, antialias: false, depth: false, stencil: false,
    premultipliedAlpha: true, preserveDrawingBuffer: true,
  });
  requireGpuPaintRuntime(renderContract, gl);
  let manifest, vectorBuffer, geometryBuffer;
  try {
    [manifest, vectorBuffer, geometryBuffer] = await Promise.all([
      fetchJson('./api/gpu-livery-runtime/manifest'),
      fetchBytes('./api/gpu-livery-runtime/vector-stream'),
      fetchBytes('./api/gpu-livery-runtime/geometry-pack'),
    ]);
  } catch (error) {
    throw new GpuPaintUnavailableError('runtime input failed: ' + String(error?.message || error));
  }
  if (manifest?.format !== RUNTIME_FORMAT) throw new GpuPaintUnavailableError('GPU runtime format invalid');
  const rasterCount = Number(manifest?.raster_decals?.count || 0);
  // 原本Decals.zipから確定IDだけを抽出したセッション限定packを通常GPUへ接続。
  // 研究URLフラグで描画可否を切替えず、出典・件数不足は原本画像欠損として明示停止。
  if (!Number.isSafeInteger(rasterCount) || rasterCount < 0
      || (rasterCount > 0 && (manifest.raster_decals?.source_verified !== true
          || !/^[0-9a-f]{64}$/.test(manifest.raster_decals?.source_archive_sha256 || '')
          || manifest.raster_decals?.research_only === true))) {
    throw new GpuPaintUnavailableError('Raster Logo原本の署名済みGPU入力契約が不足しています');
  }
  const rasterDecals = rasterCount
    ? parseRasterDecalPack(await fetchBytes('./api/gpu-livery-runtime/raster-decal-pack'))
    : {entries: new Map()};
  if (rasterDecals.entries.size !== rasterCount) {
    throw new GpuPaintUnavailableError('FH6原本Raster Logo入力が不足しています');
  }
  // 区画ごとの描き方は、画像のステッカーが無ければ別の糸で作り始める（options.planWorker。2026-11-28）。描き方の
  // 引数の確かめ（区画の記録の形）は、今までどおり区画を描く順に、描く前に行う。
  let jobs = null;
  try {
    jobs = sections.map(section => ({...sectionPlanJob(section, manifest), rasterDecals}));
  } catch (_error) {
    jobs = null;  // 記録の形が違う区画がある：描く順に確かめて、同じ所で同じエラーにする
  }
  const plans = jobs
    ? startSectionPlans(vectorBuffer, geometryBuffer, jobs, options?.planWorker === true && rasterCount === 0
      && typeof Worker === 'function')
    : null;
  const vectorStream = plans ? null : parseLiveryVectorStream(vectorBuffer);
  const geometryPack = plans ? null : parseLiveryGeometryPack(geometryBuffer);
  // 描き方は全部そろうまで待ってから、区画を続けて描く（描く途中でページの描画を挟まない。three.js と同じ文脈では、
  // 途中に挟むと GL のエラーが残ることがあった）。待つ間、ページの糸は GLB の解析などを進める。
  let planned = null;
  let planWaitMs = 0;
  let planStats = null;
  if (plans) {
    const planStart = performance.now();
    try {
      planned = await Promise.all(jobs.map((_job, index) => plans.plan(index)));
    } catch (error) {
      throw new GpuPaintUnavailableError('GPU raster or atlas failure: ' + String(error?.message || error));
    } finally {
      plans.dispose();
    }
    planWaitMs = performance.now() - planStart;
    planStats = plans.stats;
  }
  let renderer = null, directAtlas = null, fence = null, result = null;
  const reports = [];
  const profile = {tileRenderMs:0, composeMs:0, planBuildMs:0, webglRenderMs:0};
  if (sharedGl) resetSharedState();
  try {
    renderer = new GpuLiveryOffscreenRenderer(gl);
    directAtlas = new GpuOnlyDirectAtlas(gl, glCanvas, ...paintSize, {
      experimentalBoxResolve: options?.gpuBoxResolve === true,
      // PRIVATE比較だけ：任意件数の消去矩形を32件単位のGPU passへ展開。
      experimentalChunkedClearRects: options?.gpuChunkedClearRects === true,
    });
    if (sharedGl) directAtlas.prepareFinishToTexture();
    for (let sectionIndex = 0; sectionIndex < sections.length; sectionIndex += 1) {
      const section = sections[sectionIndex];
      if (typeof gl.isContextLost === 'function' && gl.isContextLost()) {
        throw new GpuPaintUnavailableError('WebGL2 context lost during paint');
      }
      const box = sectionPixels(section, paintSize);
      let rendered;
      let started;
      if (planned) {
        started = performance.now();
        rendered = renderGpuTilePlan(renderer, planned[sectionIndex], jobs[sectionIndex],
          sectionIndex === 0 ? planWaitMs : 0, section, manifest, directAtlas, box);
        planned[sectionIndex] = null;
      } else {
        started = performance.now();
        rendered = renderGpuTile(renderer, vectorStream, geometryPack, rasterDecals, section, manifest, directAtlas, box);
      }
      profile.tileRenderMs += performance.now() - started;
      for (const field of ['planBuildMs','webglRenderMs','composeMs']) profile[field] += rendered.profile[field];
      const name = String(section.section || '');
      const coverage = name === 'Left' || name === 'Right' ? rendered.sourceCoverage : null;
      const report = sectionReport(name, box.width, box.height, coverage);
      reports.push(report);
    }
    assertGpuAtlasComplete(directAtlas, sections.length);
    const atlasTexture = sharedGl
      ? directAtlas.finishToTexture(sections.length, Number(options?.anisotropy) || 1, {deferErrorCheck: true})
      : (directAtlas.finish(sections.length), null);
    if (sharedGl) {
      fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      gl.flush();
    }
    // ゲームに無いステッカーは、準備の段階で透明にして省いてある（目録の raster_decals.omitted）。画面で知らせる。
    const rasterOmissions = Array.isArray(manifest.raster_decals?.omitted)
      ? manifest.raster_decals.omitted.filter(item => Number.isSafeInteger(Number(item?.raster_id)))
      : [];
    result = {usedGpu:true, reason:'gpu-atlas-strict-gpu-only', sections:reports,
      acceptedSections:reports.map(r => r.section), rejectedSections:[],
      gpuSectionCount:reports.length, atlasCanvas:sharedGl ? null : glCanvas, atlasTexture,
      atlasSize:[paintSize[0], paintSize[1]], profile, planStats,
      rasterOmissions, rasterOmittedLayerCount: Number(manifest.raster_decals?.omitted_layer_count || 0)};
  } catch (error) {
    if (fence) gl.deleteSync(fence);
    if (error instanceof GpuPaintUnavailableError) throw error;
    throw new GpuPaintUnavailableError('GPU raster or atlas failure: ' + String(error?.message || error));
  } finally {
    if (renderer) renderer.dispose();
    if (directAtlas) directAtlas.dispose();
    if (sharedGl) {
      // 作るときに切った DITHER（GL の初めの値は有効）を戻してから、three.js の覚えを初めの値にする
      gl.enable(gl.DITHER);
      resetSharedState();
    }
  }
  if (fence) {
    try {
      await confirmSharedAtlas(gl, fence);
    } catch (error) {
      gl.deleteTexture(result.atlasTexture);
      throw error;
    }
  }
  return result;
}
