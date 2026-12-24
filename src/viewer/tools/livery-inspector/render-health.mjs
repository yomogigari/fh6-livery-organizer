// 描画の調子の見張り（2026-12-13）。
// 起動時の WebGL の描き手の名前から、GPU でなく CPU で描いている（ブラウザーのソフトウェア描画に落ちた）かを見分け、
// 表示中の FPS を数秒ごとに測る。品質は勝手に変えない。低い FPS が続いたとき・CPU 描画と分かったときに、
// 画面へ控えめな知らせを出すかどうかだけを決める（出す・閉じるのは viewer.js）。

// CPU 描画（ソフトウェア描画）の描き手の名前に含まれる語。小文字で比べる。
const SOFTWARE_RENDERER_PATTERNS = [
  'swiftshader',
  'microsoft basic render',
  'basic render driver',
  'llvmpipe',
  'softpipe',
  'software rasterizer',
  'software adapter',
  'mesa offscreen',
  'warp',
];

/** 描き手の名前（UNMASKED_RENDERER / VENDOR）が CPU 描画なら、その語を返す。GPU なら空の文字列。 */
export function softwareRendererMatch(renderer = '', vendor = '') {
  const text = `${renderer || ''} ${vendor || ''}`.toLowerCase();
  for (const pattern of SOFTWARE_RENDERER_PATTERNS) {
    if (pattern === 'warp') {
      // 「WARP」は単語で出る（Microsoft の WARP）。ほかの語の一部（例：warpdrive）には当てない
      if (/\bwarp\b/.test(text)) return pattern;
    } else if (text.includes(pattern)) {
      return pattern;
    }
  }
  return '';
}

// 続けて描いているとみなす 2 枚の間の長さ（ミリ秒）。これより空いたら、止まっていた間として数えない
// （Viewer は操作や自動回転のときだけ描くので、止まっている間を低い FPS と取り違えない）。
export const CONTINUOUS_GAP_MS = 1000;
// 1 回の測りの長さ（ミリ秒）と、測りに使う最小の続けて描いた時間・枚数
export const SAMPLE_INTERVAL_MS = 5000;
export const MIN_ACTIVE_MS = 2000;
export const MIN_ACTIVE_FRAMES = 4;
// 低い FPS とみなす値と、知らせを出すまでに続けて低かった測りの数（5 秒 × 3 ＝ 約 15 秒）
export const LOW_FPS_THRESHOLD = 15;
export const LOW_FPS_SAMPLES_FOR_NOTICE = 3;

/** FPS の見張り。frame(now) を描くたびに呼び、sample(now) が測りの結果（無ければ null）を返す。 */
export function createFpsMonitor({
  gapMs = CONTINUOUS_GAP_MS,
  intervalMs = SAMPLE_INTERVAL_MS,
  minActiveMs = MIN_ACTIVE_MS,
  minActiveFrames = MIN_ACTIVE_FRAMES,
  lowFps = LOW_FPS_THRESHOLD,
  lowSamplesForNotice = LOW_FPS_SAMPLES_FOR_NOTICE,
} = {}) {
  let lastFrame = 0;
  let windowStart = 0;
  let activeMs = 0;
  let activeFrames = 0;
  let lowStreak = 0;
  let noticeDue = false;
  return {
    frame(now) {
      if (!windowStart) windowStart = now;
      if (lastFrame) {
        const gap = now - lastFrame;
        if (gap > 0 && gap <= gapMs) {
          activeMs += gap;
          activeFrames += 1;
        }
      }
      lastFrame = now;
    },
    /** 次の 1 枚との間を、続けて描いた間に数えない（止まった後に少し待ってから 1 枚だけ描くときに呼ぶ）。 */
    breakContinuity() {
      lastFrame = 0;
    },
    /** 測りの長さが経っていれば、結果を返して次の測りを始める。続けて描いた時間が短ければ FPS は null。 */
    sample(now) {
      if (!windowStart || now - windowStart < intervalMs) return null;
      const enough = activeMs >= minActiveMs && activeFrames >= minActiveFrames;
      const fps = enough ? activeFrames * 1000 / activeMs : null;
      const result = {
        fps: fps === null ? null : Math.round(fps * 10) / 10,
        activeMs: Math.round(activeMs),
        frames: activeFrames,
        low: fps !== null && fps < lowFps,
      };
      if (fps !== null) {
        lowStreak = result.low ? lowStreak + 1 : 0;
        if (lowStreak >= lowSamplesForNotice) noticeDue = true;
      }
      result.lowStreak = lowStreak;
      windowStart = now;
      activeMs = 0;
      activeFrames = 0;
      return result;
    },
    /** 低い FPS が続き、知らせを出す時か。1 回 true を返したら、以後は false（同じ起動中に何度も出さない）。 */
    takeNoticeDue() {
      if (!noticeDue) return false;
      noticeDue = false;
      lowStreak = Number.NEGATIVE_INFINITY;  // 二度と届かない
      return true;
    },
  };
}

/** 画質の段を 1 つ下げた名前（選択欄の値：ultra→high→standard→minimum）。一番下なら空の文字列。 */
export function lowerImageQualityTier(tier) {
  const order = ['minimum', 'standard', 'high', 'ultra'];
  const index = order.indexOf(tier);
  return index > 0 ? order[index - 1] : '';
}
