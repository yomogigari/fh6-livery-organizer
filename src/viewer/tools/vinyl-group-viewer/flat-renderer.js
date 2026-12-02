// バイナルグループを平らな絵として描く。
// 描き方はペイントの模様のアトラスと同じ部品（shared/gpu-livery-renderer.js）をそのまま使う：
// 図形の列と形の束から描き方（buildGpuLiveryDrawPlan）を作り、図形ごとに覆いを作って重ねる（GpuLiveryOffscreenRenderer）。
// ここで足すのは、見る範囲（拡大・移動）を決めること、層の入・切で図形を選ぶこと、画面や画像へ写すことだけ。
import {
  GpuLiveryOffscreenRenderer,
  buildGpuLiveryDrawPlan,
  parseLiveryGeometryPack,
  parseLiveryVectorStream,
} from './shared/gpu-livery-renderer.js';
import {parseRasterDecalPack} from './shared/gpu-raster-logo.js';

// 描き先の画素の数の上限（重ね描きの倍率を決める）
const MAX_SUPERSAMPLED_PIXELS = 24 * 1024 * 1024;

function unionBounds(target, bounds) {
  if (!bounds) return target;
  if (!target) return bounds.slice();
  target[0] = Math.min(target[0], bounds[0]);
  target[1] = Math.min(target[1], bounds[1]);
  target[2] = Math.max(target[2], bounds[2]);
  target[3] = Math.max(target[3], bounds[3]);
  return target;
}

// バイナルグループ 1 件の描画の入力（図形の列・形の束・ロゴの画像）と、図形ごとの範囲。
export class FlatGroupScene {
  constructor({vectorBuffer, geometryBuffer, rasterBuffer = null, adapter = {}, sectionIndex = 0}) {
    const stream = parseLiveryVectorStream(vectorBuffer);
    this.sectionIndex = sectionIndex;
    this.sectionCount = stream.sectionCount;
    this.records = stream.records.filter(record => record.section === sectionIndex);
    this.geometryPack = parseLiveryGeometryPack(geometryBuffer);
    this.rasterDecals = rasterBuffer ? parseRasterDecalPack(rasterBuffer) : null;
    this.adapter = adapter;
    // 図形ごとの範囲（図形の単位）。範囲を -1〜1 にして描き方を作ると、描く位置の範囲がそのまま図形の単位の範囲になる。
    const plan = buildGpuLiveryDrawPlan({sectionCount: this.sectionCount, records: this.records}, this.geometryPack, {
      sectionIndex, worldBounds: [-1, -1, 1, 1], solidRasterMode: 'continuous', rasterDecals: this.rasterDecals,
    });
    this.missingGeometryCount = plan.missingGeometryCount;
    this.missingRasterCount = plan.missingRasterCount;
    this.recordBounds = new Array(this.records.length).fill(null);
    const position = new Map(this.records.map((record, index) => [record.index, index]));
    for (const placement of plan.placements) {
      const bounds = placement.clipBounds;
      if (!bounds || bounds.some(value => !Number.isFinite(value))) continue;
      this.recordBounds[position.get(placement.recordIndex)] = Array.from(bounds);
    }
    this.bounds = this.boundsOf(null);
  }

  get shapeCount() {
    return this.records.length;
  }

  // 図形の番号（描く順）の集まりの範囲。hidden に入っている図形は除く。indices が null なら全部。
  boundsOf(indices, hidden = null) {
    let result = null;
    const visit = index => {
      if (hidden && hidden.has(index)) return;
      result = unionBounds(result, this.recordBounds[index]);
    };
    if (indices === null) for (let index = 0; index < this.records.length; index += 1) visit(index);
    else for (const index of indices) visit(index);
    return result;
  }

  // 描く図形を選ぶ。隠した層と、見る範囲に掛からない図形を除く。切り抜きを黒で描くときは、切り抜きの印を外して黒にする。
  selectRecords({hidden = null, maskMode = 'cut', worldBounds = null} = {}) {
    const selected = [];
    for (let index = 0; index < this.records.length; index += 1) {
      if (hidden && hidden.has(index)) continue;
      const bounds = this.recordBounds[index];
      if (!bounds) continue;
      if (worldBounds && (bounds[2] < worldBounds[0] || bounds[0] > worldBounds[2]
          || bounds[3] < worldBounds[1] || bounds[1] > worldBounds[3])) continue;
      const record = this.records[index];
      if (maskMode === 'black' && (record.flags & 0x01) !== 0) {
        selected.push({...record, flags: record.flags & ~0x01, color: [0, 0, 0, record.color[3]]});
      } else {
        selected.push(record);
      }
    }
    return selected;
  }
}

export function supersampleFor(width, height, wanted) {
  let factor = Math.max(1, Math.trunc(wanted));
  while (factor > 1 && width * factor * height * factor > MAX_SUPERSAMPLED_PIXELS) factor -= 1;
  return factor;
}

// 絵を描く係。画面の canvas（WebGL2）へ描くのと、保存用の画像を作るのに、同じ描画器を使う。
export class FlatGroupPainter {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = canvas.getContext('webgl2', {
      alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false,
      preserveDrawingBuffer: true,
    });
    if (!gl) throw new Error('webgl2-unavailable');
    this.gl = gl;
    this.renderer = new GpuLiveryOffscreenRenderer(gl);
    this.maxTextureSize = gl.getParameter(gl.MAX_TEXTURE_SIZE);
    this.lost = false;
    canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); this.lost = true; });
  }

  _renderTarget(scene, worldBounds, width, height, options) {
    const adapter = scene.adapter || {};
    const records = scene.selectRecords({hidden: options.hidden, maskMode: options.maskMode, worldBounds});
    const plan = buildGpuLiveryDrawPlan({sectionCount: scene.sectionCount, records}, scene.geometryPack, {
      sectionIndex: scene.sectionIndex,
      worldBounds,
      solidRasterMode: String(adapter.solid_raster_mode || 'pillow-grid-centers'),
      solidMaskRasterMode: String(adapter.solid_mask_raster_mode || 'pillow-grid-centers'),
      solidMaskPlacementAlphaMode: String(adapter.solid_mask_placement_alpha_mode || 'placement-alpha'),
      viewportSize: [width, height],
      rasterDecals: scene.rasterDecals,
    });
    const target = this.renderer.render(plan, width, height);
    return {target, placementCount: plan.placements.length};
  }

  clear() {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.disable(gl.SCISSOR_TEST);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
  }

  // 画面へ描く。worldBounds は canvas 全体に写る範囲（図形の単位）。supersample は重ね描きの倍率（縮めて滑らかにする）。
  draw(scene, worldBounds, {hidden = null, maskMode = 'cut', supersample = 2} = {}) {
    if (this.lost) throw new Error('webgl-context-lost');
    const gl = this.gl;
    const width = this.canvas.width;
    const height = this.canvas.height;
    const factor = supersampleFor(width, height, Math.min(supersample,
      Math.floor(this.maxTextureSize / Math.max(width, height)) || 1));
    const started = performance.now();
    const {target, placementCount} = this._renderTarget(scene, worldBounds, width * factor, height * factor,
      {hidden, maskMode});
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, target.framebuffer);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
    gl.disable(gl.SCISSOR_TEST);
    gl.blitFramebuffer(0, 0, target.width, target.height, 0, 0, width, height, gl.COLOR_BUFFER_BIT,
      factor === 1 ? gl.NEAREST : gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.renderer.disposeTarget(target);
    return {placementCount, supersample: factor, ms: performance.now() - started};
  }

  // 保存用の画像（背景は透明）。width×height の canvas を返す。2 倍で描いてから縮める。
  renderImage(scene, worldBounds, width, height, {hidden = null, maskMode = 'cut', supersample = 2} = {}) {
    if (this.lost) throw new Error('webgl-context-lost');
    if (Math.max(width, height) > this.maxTextureSize) {
      const error = new Error('image-too-large');
      error.maxTextureSize = this.maxTextureSize;
      throw error;
    }
    const factor = supersampleFor(width, height, Math.min(supersample,
      Math.floor(this.maxTextureSize / Math.max(width, height)) || 1));
    const {target, placementCount} = this._renderTarget(scene, worldBounds, width * factor, height * factor,
      {hidden, maskMode});
    const pixels = this.renderer.readStraightRgba(target);
    this.renderer.disposeTarget(target);
    const source = document.createElement('canvas');
    source.width = width * factor;
    source.height = height * factor;
    source.getContext('2d').putImageData(
      new ImageData(new Uint8ClampedArray(pixels.buffer, pixels.byteOffset, pixels.byteLength), source.width, source.height), 0, 0);
    if (factor === 1) return {canvas: source, placementCount};
    const output = document.createElement('canvas');
    output.width = width;
    output.height = height;
    const context = output.getContext('2d');
    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = 'high';
    context.drawImage(source, 0, 0, width, height);
    return {canvas: output, placementCount};
  }
}

// 範囲（図形の単位）を、縦横の比を保って width×height に収める。余白は範囲の割合。
export function fitBounds(bounds, width, height, margin = 0.04) {
  const spanX = Math.max(bounds[2] - bounds[0], 1e-6);
  const spanY = Math.max(bounds[3] - bounds[1], 1e-6);
  const zoom = Math.min(width / (spanX * (1 + margin * 2)), height / (spanY * (1 + margin * 2)));
  return {centerX: (bounds[0] + bounds[2]) / 2, centerY: (bounds[1] + bounds[3]) / 2, zoom};
}

// 見る位置（中心と、図形の単位 1 つあたりの画素）から、canvas 全体に写る範囲を出す。
export function viewBounds(view, width, height) {
  const halfX = width / 2 / view.zoom;
  const halfY = height / 2 / view.zoom;
  return [view.centerX - halfX, view.centerY - halfY, view.centerX + halfX, view.centerY + halfY];
}
