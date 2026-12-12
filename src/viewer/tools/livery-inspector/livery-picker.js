// 設定画面でペイントを縮小画像から選ぶ（2026-12-04）。viewer_gui が設定画面の HTML に埋め込む（languageInput・source・status・
// fitWindow は設定画面の物）。一覧と縮小画像は窓（pywebview）の API から読み、縮小画像は見えた物だけを読む。
(() => {
  const TEXT = {
    ja: {heading: 'ペイントを選ぶ', search: '題名・作成者・車で探す', sort_new: '取得の新しい順', sort_fh6: 'FH6 の順',
      sort_title: '題名順', sort_car: '車の名前順', zip: 'ZIP を選ぶ...', folder: 'フォルダーを選ぶ...', close: '閉じる',
      loading: 'ペイントの一覧を読んでいます…', none: 'ペイントが見つかりませんでした。', count: '{n} 件', untitled: '（題名なし）',
      failed: 'ペイントの一覧を読めませんでした', from_saved: '保存のデータ', from_kept: '控え', keptFolder: '控えのフォルダーを開く',
      keptNone: '控えはまだありません。Organizer のレポートでペイントを選び、「選択→控えを残す」で残せます。'},
    en: {heading: 'Choose a paint', search: 'Search title, creator or car', sort_new: 'Newest first', sort_fh6: 'FH6 order',
      sort_title: 'By title', sort_car: 'By car', zip: 'Choose ZIP...', folder: 'Choose folder...', close: 'Close',
      loading: 'Loading paints…', none: 'No paints were found.', count: '{n} paints', untitled: '(untitled)',
      failed: 'Could not load the paint list', from_saved: 'Save data', from_kept: 'Saved copies', keptFolder: 'Open copies folder',
      keptNone: 'There are no saved copies yet. In the Organizer report, select paints and use "Selected → Save copies".'},
  };
  const t = key => (TEXT[languageInput.value] || TEXT.ja)[key];
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const SORTS = {
    new: (a, b) => b.acquired.localeCompare(a.acquired),
    fh6: (a, b) => a.id.localeCompare(b.id),
    title: (a, b) => a.title.localeCompare(b.title) || a.id.localeCompare(b.id),
    car: (a, b) => a.car.localeCompare(b.car) || a.id.localeCompare(b.id),
  };
  let overlay = null;
  let sort = 'new';
  let words = '';
  let from = 'saved';  // saved（保存のデータ）・kept（控え）

  // 選んだペイントの縮小画像・題名・車を、欄の下に出す
  async function showSelection() {
    const box = document.getElementById('livery-info');
    const value = source.value;
    let info = {};
    try { info = await pywebview.api.livery_info(value); } catch { /* 出せなくても選べる */ }
    if (value !== source.value) return;
    box.replaceChildren();
    box.hidden = !info.ok;
    if (info.ok) {
      if (info.thumb) box.append(Object.assign(make('img'), {src: info.thumb, alt: ''}));
      const text = make('div');
      text.append(make('b', '', info.title || t('untitled')), make('div', 'small', [info.car, info.creator].filter(Boolean).join(' ・ ')));
      box.append(text);
    } else if (info.reason) status(failureText(info, 'selectFailed'), true);
    requestAnimationFrame(fitWindow);
  }

  function choose(value) {
    source.value = value;
    close();
    status(tr('ready'));
    void showSelection();
  }

  function close() {
    overlay?.remove();
    overlay = null;
  }

  async function pickWith(method) {
    try {
      const result = await pywebview.api[method]();
      if (result?.path) choose(result.path);
    } catch (error) { log(String(error)); status(tr('selectFailed'), true); }
  }

  async function open() {
    if (overlay) return;
    overlay = make('div', 'livery-picker');
    const mine = overlay;
    const head = make('div', 'livery-picker-head');
    const search = Object.assign(make('input', 'lo4-input'), {type: 'search', placeholder: t('search'), value: words});
    const order = make('select', 'lo4-select');
    for (const name of Object.keys(SORTS)) order.append(new Option(t('sort_' + name), name, false, name === sort));
    const place = make('select', 'lo4-select');
    for (const name of ['saved', 'kept']) place.append(new Option(t('from_' + name), name, false, name === from));
    place.addEventListener('change', () => { from = place.value; close(); void open(); });
    const button = (key, action) => {
      const node = make('button', 'lo4-button', t(key));
      node.type = 'button';
      node.addEventListener('click', action);
      return node;
    };
    const count = make('span', 'small', '');
    head.append(make('b', '', t('heading')), count, place, search, order,
      ...(from === 'kept' ? [button('keptFolder', () => { void pywebview.api.open_kept_folder(); })] : []), button('zip', () => pickWith('choose_livery_zip')),
      button('folder', () => pickWith('choose_livery_folder')), button('close', close));
    const grid = make('div', 'livery-picker-grid');
    grid.append(make('p', 'small', t('loading')));
    overlay.append(head, grid);
    document.body.append(overlay);
    search.focus();

    let result = null;
    try { result = await pywebview.api.list_liveries(from === 'kept'); } catch { /* 下の知らせを出す */ }
    if (overlay !== mine) return;
    if (!result?.ok) {
      grid.replaceChildren(make('p', 'small', t(result?.empty ? 'none' : 'failed')));
      return;
    }
    if (from === 'kept' && !result.liveries.length) {
      grid.replaceChildren(make('p', 'small', t('keptNone')));
      return;
    }
    const seen = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        seen.unobserve(entry.target);
        pywebview.api.livery_thumb(entry.target.dataset.id).then(url => { if (url) entry.target.src = url; }).catch(() => {});
      }
    }, {root: grid, rootMargin: '300px'});
    const draw = () => {
      const wanted = words.toLowerCase().split(/\s+/).filter(Boolean);
      const found = result.liveries.filter(item => {
        const text = [item.title, item.creator, item.car, item.id].join(' ').toLowerCase();
        return wanted.every(word => text.includes(word));
      }).sort(SORTS[sort]);
      count.textContent = t('count').replace('{n}', found.length);
      seen.disconnect();
      grid.replaceChildren(...found.map(item => {
        const card = make('button', 'livery-picker-card');
        card.type = 'button';
        card.title = item.id;
        if (source.value.endsWith(item.id)) card.classList.add('selected');
        const image = Object.assign(make('img'), {alt: ''});
        image.dataset.id = item.id;
        seen.observe(image);
        // 日付は言語の形（date-format.mjs を設定画面に一緒に埋め込む。2026-12-09）
        const date = item.date ? formatDisplayDateText(item.date, languageInput.value === 'en' ? 'en' : 'ja') : '';
        card.append(image, make('b', '', item.title || t('untitled')), make('span', 'small', item.car),
          make('span', 'small', [item.creator, date].filter(Boolean).join(' ・ ')));
        card.addEventListener('click', () => choose(result.root + '\\' + item.id));
        return card;
      }));
      grid.scrollTop = 0;
    };
    search.addEventListener('input', () => { words = search.value; draw(); });
    order.addEventListener('change', () => { sort = order.value; draw(); });
    draw();
  }

  window.chooseLivery = open;
  installLiveryDrop({report: status, open: async (name, files) => {
    const result = await pywebview.api.drop_livery(name, files);
    if (result?.ok) choose(result.path);
    return result;
  }});
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && overlay) { event.stopPropagation(); close(); } }, true);
  source.addEventListener('change', () => { void showSelection(); });
  window.addEventListener('pywebviewready', () => { void showSelection(); });
})();
