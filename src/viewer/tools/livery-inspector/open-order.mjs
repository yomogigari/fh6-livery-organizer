// 前後のペイントへの切り替え（2026-12-26）。設定画面の一覧・検索から開いたとき、そのときの絞り込みと並びの順で前後へ移る。
// 目録の open_order（{position, total}。Python の _open_order）があるときだけ出す。ドラッグで開いたときなど、
// 並びの無い開き方では出さない。切り替えは Python の口 open_neighbor_paint が、同じ窓の次のペイントとして開く。
// 最後の次は最初へ、最初の前は最後へつながる。
// キーは ←（前）・→（次）。文字を打つ欄・選択の欄・目盛りを操作しているとき、ヘルプを開いているときは使わない。

// 目録の open_order を確かめて返す。形が合わない・1 件だけなら null（出さない）
export function openOrderState(manifest) {
  const position = manifest?.open_order?.position;
  const total = manifest?.open_order?.total;
  if (!Number.isInteger(position) || !Number.isInteger(total) || total < 2 || position < 1 || position > total) return null;
  return {position, total};
}

// キーを自分で使う欄（選択・目盛り・文字の欄）と、重ねて出したヘルプの中では、並びのキー（← → と S）を使わない
export function openOrderKeyAllowed(event) {
  if (event.defaultPrevented || event.repeat || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return false;
  return !event.target?.closest?.('input:not([type="checkbox"]), select, textarea, [contenteditable="true"], .lo4-help-backdrop');
}

// 押されたキーの向き。-1（前）・1（次）・0（使わない）
export function openOrderStepForKey(event) {
  if (!openOrderKeyAllowed(event)) return 0;
  return event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowRight' ? 1 : 0;
}

// 1 件動いた先の番号（1 から total。端の先は反対の端）
function moved(position, step, total) {
  return (position - 1 + step + total) % total + 1;
}

export function installOpenOrder({group, previousButton, nextButton, position, t, onStatus = () => {}, onMove = () => {}, hidden = false}) {
  let state = null;
  const api = () => {
    try {
      return typeof window.pywebview?.api?.open_neighbor_paint === 'function' ? window.pywebview.api : null;
    } catch (_error) {
      return null;
    }
  };

  function apply() {
    group?.classList.toggle('hidden', hidden || !state);
    if (!state || !group) return;
    position.textContent = t('open_order.position', state);
  }

  async function move(step) {
    const target = api();
    if (hidden || !state || !target) return;
    // 続けて押せるように、開き終わるのを待たずに番号を先に進める（実際に開いた番号は、返事と次の目録で合わせる）
    state = {...state, position: moved(state.position, step, state.total)};
    const asked = state;
    apply();
    onMove();
    onStatus(t('open_order.opening', state));
    let result = null;
    try { result = await target.open_neighbor_paint(step); } catch (_error) { /* 下で知らせる */ }
    if (result?.ok) {
      // 読めない物を飛ばしたときは、開く番号が先へ進む。続けて押した後なら、後の返事に任せる
      if (state === asked && result.position !== asked.position) {
        state = {position: result.position, total: result.total};
        apply();
      }
      if (result.skipped) onStatus(t('open_order.skipped', {n: result.skipped}));
      return;
    }
    if (state === asked) {
      state = {...asked, position: moved(asked.position, -step, asked.total)};
      apply();
    }
    onStatus(t(result?.reason === 'unreadable' ? 'open_order.unreadable' : 'open_order.failed'), true);
  }

  previousButton?.addEventListener('click', () => { void move(-1); });
  nextButton?.addEventListener('click', () => { void move(1); });
  document.addEventListener('keydown', event => {
    if (hidden || !state) return;
    const step = openOrderStepForKey(event);
    if (!step) return;
    event.preventDefault();
    void move(step);
  });

  return {
    update(manifest) {
      state = openOrderState(manifest);
      apply();
    },
    apply,
    available: () => !hidden && state !== null,
    // スライドショーが次の件を頼めた：番号と状態の文を合わせる
    opened(result) {
      state = {position: result.position, total: result.total};
      apply();
      onStatus(t(result.skipped ? 'open_order.skipped' : 'open_order.opening', {...state, n: result.skipped}));
    },
  };
}
