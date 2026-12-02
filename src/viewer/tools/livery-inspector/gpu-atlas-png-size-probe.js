import {measureAtlasPngReadback} from './gpu-atlas-png-readback-probe.js';
// r410：明示したときだけの、残さない、劣化の無い大きさの調べ。外へ出すのは数の結果だけ。
// ペイントのピクセルを、橋渡しや保存へ書き出すことは決して無い。PNG の Blob は JS に留める。
export async function measureLosslessAtlasPng(canvas, options = {}) {
  const clock = options.clock || (() => performance.now());
  const width = Number(canvas?.width);
  const height = Number(canvas?.height);
  // r412：quality=4 の描画の取り決めのアトラスは、1600 万ピクセルを超えることがある。
  // 診断のメモリーと大きさを制限する。描画のアトラスは決して変えない。
  const maxPixels = options.maxPixels ?? 64 * 1024 * 1024;
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) ||
      width < 1 || height < 1 || width > 8192 || height > 8192 ||
      width * height > maxPixels) {
    return {ok: false, width: 0, height: 0, pngBytes: 0, rawRgbaBytes: 0, encodeMs: 0, failureCode: 1};
  }
  if (typeof canvas?.toBlob !== 'function') {
    return {ok: false, width, height, pngBytes: 0, rawRgbaBytes: width * height * 4, encodeMs: 0, failureCode: 2};
  }
  const start = clock();
  let blob;
  try {
    blob = await new Promise((resolve, reject) => {
      try { canvas.toBlob(resolve, 'image/png'); } catch (error) { reject(error); }
    });
  } catch (_) {
    return {ok: false, width, height, pngBytes: 0, rawRgbaBytes: width * height * 4, encodeMs: Math.max(0, Math.round(clock() - start)), failureCode: 3};
  }
  // ブラウザーは、黙って別の形式に変えることがある。PNG でない Blob は断る。
  const ok = blob?.type === 'image/png' && Number.isSafeInteger(blob?.size) && blob.size > 0;
  const roundTrip = ok && options.measureReadback
    ? await measureAtlasPngReadback(canvas, blob, options.readbackOptions || {}) : null;
  return {
    ...(roundTrip ? {roundTrip} : {}),
    ok, width, height, pngBytes: ok ? blob.size : 0,
    rawRgbaBytes: width * height * 4, encodeMs: Math.max(0, Math.round(clock() - start)),
    ...(ok ? {} : {failureCode: 4}),
  };
}
