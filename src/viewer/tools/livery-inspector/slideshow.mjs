// スライドショー（2026-12-31）。並び（「前のペイント」「次のペイント」と同じ絞り込みと順）のペイントを、車を回しながら、
// 選んだ秒数ごとに自動で切り替える。
// - 秒数は、切り替えた車が全部そろって表示されてから数える。切り替え・画面の非表示・操作（ドラッグなど）・画像の保存の間は数えない。
// - 次の件を開くのは Python の API slideshow_next（最小化したウィンドウでは進めない）。開けない件を飛ばす・続けて開けなければ
//   止めるのも Python が決める（ページを読み直す切り替えでも続くよう、再生の状態は Python が持つ）。
// - 再生中は自動回転にし、止めたら元の入・切に戻す。Viewer の設定の自動回転は書き換えない。
import {openOrderKeyAllowed} from './open-order.mjs';

export const SLIDESHOW_SECONDS = [5, 10, 20, 30];
export const SLIDESHOW_DEFAULT_SECONDS = 10;
const TICK_MS = 250;
// 最後の操作（ドラッグを離す・ホイール・キー）から、切り替えてよくなるまでの時間
const IDLE_MS = 1500;
const RETRY_MS = 1000;
// 表示が止まってから次の件を頼むまでの時間（Python がページを読み直すなら、その間に読み直される）と、頼み直す回数
const FAILED_WAIT_MS = 3000;
const FAILED_RETRIES = 20;

/**
 * @param {object} options
 * @param {HTMLElement} options.group ボタンと間隔の組（並びが無い・Python の APIが無いときは隠す）
 * @param {HTMLButtonElement} options.button 開始・一時停止
 * @param {HTMLSelectElement} options.select 間隔（秒）
 * @param {() => boolean} options.hasOrder 並びがあるか（2 件以上）
 * @param {(result: object) => void} options.onOpened 次の件を頼めた（番号と状態の文を合わせる）
 * @param {{get: () => boolean, set: (on: boolean, starting: boolean) => void}} options.rotation 自動回転の入・切（保存しない）
 * @param {() => boolean} options.busy 切り替えを待つ処理中か（画像の保存など）
 * @param {(seconds: number) => void} options.onSeconds 選んだ間隔を保存する
 */
export function installSlideshow({group, button, select, t, onStatus = () => {}, hidden = false, hasOrder, onOpened,
  rotation, busy = () => false, onSeconds = () => {}}) {
  let playing = false;
  let rotateBefore = false;
  let shown = false;     // 今の件が全部そろって表示されている
  let elapsed = 0;
  let asking = false;
  let resumed = false;   // Python に再生の状態を聞き終えた
  let held = false;
  let lastInput = -Infinity;
  let lastTick = performance.now();

  const api = () => {
    try {
      return typeof window.pywebview?.api?.slideshow_next === 'function' ? window.pywebview.api : null;
    } catch (_error) {
      return null;
    }
  };
  const seconds = () => (SLIDESHOW_SECONDS.includes(Number(select?.value)) ? Number(select.value) : SLIDESHOW_DEFAULT_SECONDS);
  const available = () => !hidden && hasOrder() && api() !== null;

  function apply() {
    group?.classList.toggle('hidden', !available());
    if (!button) return;
    button.textContent = t(playing ? 'slideshow.pause' : 'slideshow.play');
    button.title = t(playing ? 'slideshow.pause_title' : 'slideshow.play_title');
    button.setAttribute('aria-pressed', String(playing));
  }

  function tell() {
    try {
      void Promise.resolve(api()?.set_slideshow(playing, rotation.get(), rotateBefore)).catch(() => false);
    } catch (_error) {
      // 届かなくても、このページの中では続く
    }
  }

  function start() {
    if (playing || !available()) return;
    rotateBefore = rotation.get();
    playing = true;
    elapsed = 0;
    rotation.set(true, true);
    tell();
    apply();
  }

  // told：Python がすでに止めている（知らせない）
  function stop(told = false) {
    if (!playing) return;
    playing = false;
    rotation.set(rotateBefore, false);
    if (!told) tell();
    apply();
  }

  async function advance() {
    const target = api();
    if (!target) return;
    asking = true;
    shown = false;
    let result = null;
    try { result = await target.slideshow_next(); } catch (_error) { /* 下で知らせる */ }
    asking = false;
    if (result?.ok) {
      elapsed = 0;
      onOpened(result);
      return;
    }
    shown = true;
    if (!playing) return;
    if (result?.reason === 'hidden' || result?.reason === 'busy') {
      elapsed = seconds() * 1000 - RETRY_MS;  // 少し後に頼み直す
      return;
    }
    stop(result?.reason === 'stopped');
    if (result?.reason !== 'stopped') onStatus(t('slideshow.stopped_unreadable'), true);
  }

  function tick() {
    const now = performance.now();
    const passed = Math.min(now - lastTick, TICK_MS * 2);
    lastTick = now;
    if (!playing || !shown || asking || document.hidden || held || busy()) return;
    elapsed += passed;
    if (elapsed >= seconds() * 1000 && now - lastInput >= IDLE_MS) void advance();
  }

  // 再読み込みしたページが、再生を続ける
  async function resume() {
    const target = api();
    if (hidden || resumed || !target) return;
    resumed = true;
    let state = null;
    try { state = await target.slideshow_state(); } catch (_error) { /* 止まっている物として扱う */ }
    if (state?.playing === true && !playing) {
      playing = true;
      elapsed = 0;
      rotateBefore = state.rotate_before === true;
      rotation.set(state.rotate !== false, false);
    }
    apply();
  }

  // 表示が止まった（エラー）。Python がページを読み直さなければ、次の件へ進めてもらう
  function failed(tries = FAILED_RETRIES) {
    shown = false;
    window.setTimeout(async () => {
      let result = null;
      try { result = await api()?.slideshow_page_failed(); } catch (_error) { /* 止まったままにする */ }
      if (result?.reason === 'busy' && tries > 0) failed(tries - 1);
      if (result?.reason === 'failures') {
        playing = false;
        apply();
        onStatus(t('slideshow.stopped_failures', {n: result.failures}), true);
      }
    }, FAILED_WAIT_MS);
  }

  if (!hidden) {
    button?.addEventListener('click', () => { if (playing) stop(); else start(); });
    select?.addEventListener('change', () => { elapsed = 0; onSeconds(seconds()); });
    document.addEventListener('keydown', event => {
      if (event.key !== 's' && event.key !== 'S') return;
      if (!openOrderKeyAllowed(event) || !available()) return;
      event.preventDefault();
      if (playing) stop(); else start();
    });
    for (const name of ['pointerdown', 'wheel', 'keydown']) {
      window.addEventListener(name, () => {
        lastInput = performance.now();
        if (name === 'pointerdown') held = true;
      }, {capture: true, passive: true});
    }
    for (const name of ['pointerup', 'pointercancel', 'blur']) {
      window.addEventListener(name, event => {
        // blur はボタンなどの部品のフォーカスが外れたときも届く。ウィンドウ自身の物だけを「離した」と扱う
        if (name === 'blur' && event.target !== window) return;
        if (held) lastInput = performance.now();
        held = false;
      }, {capture: true, passive: true});
    }
    window.addEventListener('pywebviewready', () => { apply(); void resume(); });
    window.setInterval(tick, TICK_MS);
    // ウィンドウを閉じて隠したとき（Python が呼ぶ）
    window.lo4fh6StopSlideshow = () => stop(true);
  }

  return {
    // manifest を受け取った。並びの無い開き方に替わったら止める
    update() {
      if (playing && !hasOrder()) stop();
      apply();
      void resume();
    },
    // 今の件が全部そろって表示された：ここから秒数を数える
    shown() {
      shown = true;
      elapsed = 0;
    },
    // 別の件へ切り替え始めた（「前」「次」・設定画面など）
    moved() {
      shown = false;
      elapsed = 0;
    },
    failed: () => failed(),
    // 再生中に「自動回転」を押した：その入・切を続け、止めた後もそのままにする
    rotationChosen(on) {
      if (!playing) return;
      rotateBefore = on === true;
      tell();
    },
    setSeconds(value) {
      if (select && SLIDESHOW_SECONDS.includes(value)) select.value = String(value);
    },
    isPlaying: () => playing,
    apply,
  };
}
