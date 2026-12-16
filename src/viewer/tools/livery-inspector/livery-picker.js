// 設定画面でペイントを縮小画像から選ぶ（2026-12-04）。viewer_gui が設定画面の HTML に埋め込む（languageInput・source・status・
// fitWindow は設定画面の物）。一覧と縮小画像は窓（pywebview）の API から読み、縮小画像は見えた物だけを読む。
// 一覧の元は、置き場所の名前で選ぶ（ゲームの保存・控え・利用者が足した場所。2026-12-13）。足した場所では、ペイントの
// フォルダーと ZIP を区別せずに並べ、ZIP には縮小画像の右下に小さな印だけを付ける。
// バイナルグループ（ZIP と LayerGroup_* のフォルダー）も並べ、縮小画像の左上に小さな印を付ける。選ぶと「バイナルグループを
// 車に貼って見る」の画面で開く。種類（すべて・ペイント・バイナルグループ）で絞り込める（2026-12-13）。
(() => {
  const TEXT = {
    ja: {heading: 'ペイントを選ぶ', search: '題名・作成者・車で探す', sort_new: '取得の新しい順', sort_fh6: 'FH6 の順',
      sort_title: '題名順', sort_car: '車の名前順', other: 'ほかから開く...', close: '閉じる',
      loading: 'ペイントの一覧を読んでいます…', none: 'ペイントが見つかりませんでした。', count: '{n} 件', untitled: '（題名なし）',
      failed: 'ペイントの一覧を読めませんでした', from_saved: 'ゲームの保存', from_kept: '控え', addPlace: '場所を足す...',
      keptNone: '控えはまだありません。Organizer のレポートでペイントを選び、「選択→控えを残す」で残せます。',
      menu: 'この場所の操作', explorer: 'エクスプローラーで開く', removePlace: 'この場所を一覧から外す',
      placeMissing: 'この場所が見つかりません。「…」から一覧から外せます。',
      placeNone: 'この場所にはペイントがありません（直下と、1 つ下のフォルダーまで探します）。',
      skipped: '（ほかに{list}）', skip_other: 'ペイントの無い物 {n} 件', groupMark: 'バイナルグループ',
      kind_all: 'すべて', kind_paint: 'ペイント', kind_group: 'バイナルグループ',
      managePlaces: '場所の管理...', manageHeading: '一覧の元にする場所',
      manageNote: '足した場所を一覧から外しても、フォルダーの中身は消しません。並べた順に「一覧の元」の選択に出ます。',
      manageNone: 'まだ足した場所はありません。「場所を足す...」でフォルダーを選んでください。', moveUp: '上へ', moveDown: '下へ',
      removeAsk: '「{name}」を一覧から外しますか？フォルダーの中身は消しません。', removeYes: '外す', removeNo: 'やめる', removeRow: '一覧から外す',
      placeGoneMark: '（見つかりません）', backToList: '一覧へ戻る',
      skip_broken: '読めない物 {n} 件', zipMark: 'ZIP', quick: '題名・作成者・車で探す（{place}から）',
      quickMore: 'ほか {n} 件（語を足して絞ってください）'},
    en: {heading: 'Choose a paint', search: 'Search title, creator or car', sort_new: 'Newest first', sort_fh6: 'FH6 order',
      sort_title: 'By title', sort_car: 'By car', other: 'Open other...', close: 'Close',
      loading: 'Loading paints…', none: 'No paints were found.', count: '{n} paints', untitled: '(untitled)',
      failed: 'Could not load the paint list', from_saved: 'Game saves', from_kept: 'Saved copies', addPlace: 'Add a location...',
      keptNone: 'There are no saved copies yet. In the Organizer report, select paints and use "Selected → Save copies".',
      menu: 'Location actions', explorer: 'Open in File Explorer', removePlace: 'Remove this location from the list',
      placeMissing: 'This location was not found. You can remove it from the list with "…".',
      placeNone: 'There are no paints in this location (it is searched one folder deep).',
      skipped: '(also {list})', skip_other: '{n} without a paint', groupMark: 'Vinyl group',
      kind_all: 'All', kind_paint: 'Paints', kind_group: 'Vinyl groups',
      managePlaces: 'Manage locations...', manageHeading: 'Locations to list from',
      manageNote: 'Removing a location from the list does not delete anything in the folder. Locations appear in this order in the list source.',
      manageNone: 'No locations have been added yet. Use "Add a location..." to choose a folder.', moveUp: 'Up', moveDown: 'Down',
      removeAsk: 'Remove "{name}" from the list? Nothing in the folder is deleted.', removeYes: 'Remove', removeNo: 'Cancel', removeRow: 'Remove from list',
      placeGoneMark: '(not found)', backToList: 'Back to the list',
      skip_broken: '{n} unreadable', zipMark: 'ZIP', quick: 'Search title, creator or car (in {place})',
      quickMore: '{n} more (type more words to narrow down)'},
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
  let kind = 'all';  // all・paint・group（ペイントとバイナルグループの絞り込み）
  let words = '';
  const isGroup = item => item.kind === 'group';
  const kindMatches = item => kind === 'all' || (kind === 'group') === isGroup(item);
  let from = 'saved';  // saved（ゲームの保存）・kept（控え）・place:<番号>（利用者が足した場所）
  let placeName = '';  // 足した場所のフォルダー名（ゲームの保存・控えは今の言語の名前を使う）
  const fromLabel = () => from === 'kept' ? t('from_kept') : from.startsWith('place:') && placeName ? placeName : t('from_saved');

  // 一覧の元の中身を読む（縮小画像の一覧と、欄のその場の検索で同じ物を使う）
  const listFrom = value => value.startsWith('place:') ? pywebview.api.list_place(Number(value.slice(6)))
    : pywebview.api.list_liveries(value === 'kept');
  const itemPath = (result, item) => item.path || result.root + '\\' + item.id;
  // 題名・作成者・車（と フォルダー名）に、空白で分けた語をすべて含む物。大文字小文字・全角半角を問わない
  const fold = value => String(value || '').normalize('NFKC').toLowerCase();
  const matches = (item, wanted) => {
    const text = fold([item.title, item.creator, item.car, item.id].join(' '));
    return wanted.every(word => text.includes(word));
  };
  const wordsOf = value => fold(value).split(/\s+/).filter(Boolean);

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

  // バイナルグループ：「バイナルグループを車に貼って見る」の画面（バイナルグループの道具）で開く。ペイントの欄は変えない
  async function openGroup(value) {
    close();
    status(tr('vinylGroupsOpening'));
    try {
      const result = await pywebview.api.open_vinyl_group_item(value);
      log((result && result.output) || '');
      status(result?.ok ? tr('vinylGroupsDone') : failureText(result || {}, 'vinylGroupsFailed'), !result?.ok);
    } catch (error) { log(String(error)); status(tr('vinylGroupsFailed'), true); }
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

  function reopen() {
    close();
    void open();
  }

  // 「ほかから開く...」：ZIP、またはペイントのフォルダーの中のファイルを選ぶ
  async function pickOther() {
    try {
      const result = await pywebview.api.choose_livery_other();
      if (result?.path) choose(result.path);
      else if (result?.reason) status(failureText(result, 'selectFailed'), true);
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
    const kinds = make('select', 'lo4-select');
    for (const name of ['all', 'paint', 'group']) kinds.append(new Option(t('kind_' + name), name, false, name === kind));
    const button = (key, action, className = 'lo4-button') => {
      const node = make('button', className, t(key));
      node.type = 'button';
      node.addEventListener('click', action);
      return node;
    };
    const count = make('span', 'small', '');
    const others = make('span', 'small livery-picker-skipped', '');

    // 一覧の元：ゲームの保存・控え・足した場所（フォルダー名）・場所を足す...
    let places = [];
    try { places = (await pywebview.api.picker_places())?.places || []; } catch { /* 足した場所が読めなくても、ほかは使える */ }
    if (overlay !== mine) return;
    const placeIndex = from.startsWith('place:') ? Number(from.slice(6)) : -1;
    if (placeIndex >= 0 && !places.some(item => item.index === placeIndex)) from = 'saved';
    const place = make('select', 'lo4-select');
    place.append(new Option(t('from_saved'), 'saved', false, from === 'saved'), new Option(t('from_kept'), 'kept', false, from === 'kept'));
    for (const item of places) {
      const option = new Option(item.name, 'place:' + item.index, false, from === 'place:' + item.index);
      option.title = item.path;
      place.append(option);
    }
    place.append(new Option(t('addPlace'), 'add'));
    place.addEventListener('change', async () => {
      if (place.value !== 'add') { from = place.value; reopen(); return; }
      place.value = from;
      try {
        const added = await pywebview.api.add_place();
        if (added?.path && overlay === mine) { from = 'place:' + added.index; reopen(); }
      } catch (error) { log(String(error)); status(tr('selectFailed'), true); }
    });

    // 場所の操作（…）：エクスプローラーで開く（控え・足した場所）、この場所を一覧から外す（足した場所だけ）
    const actions = [];
    if (from === 'kept') actions.push(['explorer', () => pywebview.api.open_kept_folder()]);
    if (from.startsWith('place:')) {
      const index = Number(from.slice(6));
      actions.push(['explorer', () => pywebview.api.open_place_folder(index)]);
    }
    // 足す・外す・並べ替えは「場所の管理...」にまとめた（2026-12-13）。… のメニューからも開ける
    actions.push(['managePlaces', () => manage()]);
    const tools = make('span', 'livery-picker-menu');
    if (actions.length) {
      const toggle = Object.assign(make('button', 'lo4-button', '…'), {type: 'button', title: t('menu')});
      toggle.setAttribute('aria-label', t('menu'));
      toggle.setAttribute('aria-haspopup', 'menu');
      const menu = make('div', 'livery-picker-menu-list');
      menu.hidden = true;
      menu.setAttribute('role', 'menu');
      for (const [key, action] of actions) {
        const item = button(key, () => { menu.hidden = true; void Promise.resolve(action()).catch(error => log(String(error))); }, '');
        item.setAttribute('role', 'menuitem');
        menu.append(item);
      }
      toggle.addEventListener('click', () => { menu.hidden = !menu.hidden; });
      overlay.addEventListener('click', event => { if (!tools.contains(event.target)) menu.hidden = true; });
      tools.append(toggle, menu);
    }
    const manageButton = button('managePlaces', () => manage());
    head.append(make('b', '', t('heading')), count, others, place, manageButton, tools, search, kinds, order, button('other', pickOther), button('close', close));
    const grid = make('div', 'livery-picker-grid');

    // 場所の管理（2026-12-13）：足した場所の一覧で、足す・外す（確かめてから。フォルダーの中身は消さない）・並べ替え
    async function manage(confirming = -1) {
      if (overlay !== mine) return;
      let list = [];
      try { list = (await pywebview.api.picker_places())?.places || []; } catch (error) { log(String(error)); }
      if (overlay !== mine) return;
      const panel = make('div', 'livery-picker-places');
      panel.append(make('b', '', t('manageHeading')), make('p', 'small', t('manageNote')));
      if (!list.length) panel.append(make('p', 'small', t('manageNone')));
      const rows = make('ol', 'livery-picker-place-list');
      for (const [position, item] of list.entries()) {
        const row = make('li', 'livery-picker-place-row');
        const label = make('span', 'livery-picker-place-name');
        label.append(make('b', '', item.name), make('span', 'small', item.path + (item.exists === false ? ' ' + t('placeGoneMark') : '')));
        row.append(label);
        if (confirming === item.index) {
          row.append(make('span', 'small livery-picker-place-ask', t('removeAsk').replace('{name}', item.name)),
            button('removeYes', async () => {
              await pywebview.api.remove_place(item.index);
              if (from.startsWith('place:')) from = 'saved';  // 番号が詰まるので、足した場所を見ていたらゲームの保存へ
              void manage();
            }, 'lo4-button lo4-button-danger'),
            button('removeNo', () => manage()));
        } else {
          const up = button('moveUp', async () => { await pywebview.api.move_place(item.index, -1); void manage(); });
          const down = button('moveDown', async () => { await pywebview.api.move_place(item.index, 1); void manage(); });
          up.disabled = position === 0;
          down.disabled = position === list.length - 1;
          const remove = button('removeRow', () => manage(item.index));
          row.append(up, down, remove);
        }
        rows.append(row);
      }
      panel.append(rows);
      const foot = make('div', 'livery-picker-place-foot');
      foot.append(button('addPlace', async () => {
        try { await pywebview.api.add_place(); } catch (error) { log(String(error)); }
        void manage();
      }), button('backToList', () => reopen()));
      panel.append(foot);
      grid.replaceChildren(panel);
    }
    grid.append(make('p', 'small', t('loading')));
    overlay.append(head, grid);
    document.body.append(overlay);
    search.focus();

    let result = null;
    try {
      result = await listFrom(from);
    } catch { /* 下の知らせを出す */ }
    if (overlay !== mine) return;
    if (result?.root) place.title = result.root;  // パスは元の選択の title に出す
    placeName = from.startsWith('place:') ? place.selectedOptions[0]?.textContent || '' : '';
    quick.forget();
    if (!result?.ok) {
      grid.replaceChildren(make('p', 'small', t(result?.missing ? 'placeMissing' : result?.empty ? 'none' : 'failed')));
      return;
    }
    const parts = Object.entries(result.skipped || {}).filter(([, n]) => n > 0).map(([kind, n]) => t('skip_' + kind).replace('{n}', n));
    others.textContent = parts.length ? t('skipped').replace('{list}', parts.join('・')) : '';
    if (from !== 'saved' && !result.liveries.length) {
      grid.replaceChildren(make('p', 'small', t(from === 'kept' ? 'keptNone' : 'placeNone')));
      return;
    }
    const thumb = from.startsWith('place:') ? 'place_thumb' : 'livery_thumb';
    const seen = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        seen.unobserve(entry.target);
        pywebview.api[thumb](entry.target.dataset.id).then(url => { if (url) entry.target.src = url; }).catch(() => {});
      }
    }, {root: grid, rootMargin: '300px'});
    const draw = () => {
      const wanted = wordsOf(words);
      const found = result.liveries.filter(item => kindMatches(item) && matches(item, wanted)).sort(SORTS[sort]);
      count.textContent = t('count').replace('{n}', found.length);
      seen.disconnect();
      grid.replaceChildren(...found.map(item => {
        const card = make('button', 'livery-picker-card');
        card.type = 'button';
        card.title = item.id;
        const path = itemPath(result, item);
        if (source.value === path || source.value.endsWith('\\' + item.id)) card.classList.add('selected');
        const image = Object.assign(make('img'), {alt: ''});
        image.dataset.id = item.id;
        seen.observe(image);
        const frame = make('span', 'livery-picker-thumb');
        frame.append(image);
        if (item.zip) frame.append(make('span', 'livery-picker-mark', t('zipMark')));
        if (isGroup(item)) frame.append(make('span', 'livery-picker-mark group', t('groupMark')));
        // 日付は言語の形（date-format.mjs を設定画面に一緒に埋め込む。2026-12-09）
        const date = item.date ? formatDisplayDateText(item.date, languageInput.value === 'en' ? 'en' : 'ja') : '';
        card.append(frame, make('b', '', item.title || t('untitled')), make('span', 'small', item.car),
          make('span', 'small', [item.creator, date].filter(Boolean).join(' ・ ')));
        card.addEventListener('click', () => (isGroup(item) ? openGroup(path) : choose(path)));
        return card;
      }));
      grid.scrollTop = 0;
    };
    search.addEventListener('input', () => { words = search.value; draw(); });
    order.addEventListener('change', () => { sort = order.value; draw(); });
    kinds.addEventListener('change', () => { kind = kinds.value; draw(); });
    draw();
  }

  // 「ペイント」の欄のその場の検索（2026-12-13）。「ペイント無しで車を見る」の車名の欄と同じ操作で、打つと今の一覧の元
  // （「選ぶ...」の一覧で選んでいる元）のペイントを絞り込み、押すかEnterで選ぶ。一覧は欄を初めて使うときに読む。
  const quick = (() => {
    const LIMIT = 60;
    const input = document.getElementById('paint-search');
    const box = document.getElementById('paint-results');
    if (!input || !box) return {forget() {}, relabel() {}};
    let data = null;  // {from, result}
    let loading = '';
    const hide = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); };
    const relabel = () => { input.placeholder = t('quick').replace('{place}', fromLabel()); };
    const render = () => {
      const wanted = wordsOf(input.value);
      if (!data || !wanted.length) { hide(); return; }
      const result = data.result;
      const found = result.ok ? result.liveries.filter(item => kindMatches(item) && matches(item, wanted)).sort(SORTS[sort]) : [];
      const rows = found.slice(0, LIMIT).map(item => {
        const row = make('button');
        row.type = 'button';
        row.setAttribute('role', 'option');
        const path = itemPath(result, item);
        row.classList.toggle('selected', source.value === path);
        row.append(make('b', '', item.title || t('untitled')),
          make('span', '', [isGroup(item) ? t('groupMark') : item.car, item.creator].filter(Boolean).join(' ・ ')
            + (item.zip ? ' （' + t('zipMark') + '）' : '')));
        row.addEventListener('click', () => { input.value = ''; hide(); if (isGroup(item)) void openGroup(path); else choose(path); });
        return row;
      });
      if (!result.ok) rows.push(make('p', '', t(result.missing ? 'placeMissing' : result.empty ? 'none' : 'failed')));
      else if (!found.length) rows.push(make('p', '', t('none')));
      else if (found.length > LIMIT) rows.push(make('p', '', t('quickMore').replace('{n}', String(found.length - LIMIT))));
      box.replaceChildren(...rows);
      box.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    };
    const load = async () => {
      if ((data && data.from === from) || loading === from) return;
      const wanted = from;
      loading = wanted;
      let result = null;
      try { result = await listFrom(wanted); } catch { /* 下で「読めませんでした」を出す */ }
      if (loading !== wanted) return;
      loading = '';
      data = {from: wanted, result: result || {ok: false}};
      render();
    };
    input.addEventListener('focus', () => { void load(); });
    input.addEventListener('input', () => { void load(); render(); });
    input.addEventListener('keydown', event => {
      if (event.key === 'Escape') hide();
      if (event.key === 'Enter') { const first = box.querySelector('button'); if (first && !box.hidden) first.click(); }
    });
    languageInput.addEventListener('change', () => setTimeout(() => { relabel(); if (!box.hidden) render(); }, 0));
    relabel();
    // 一覧の元を替えた・一覧を開き直したときは、次に打ったときに読み直す
    return {forget() { data = null; loading = ''; relabel(); }, relabel};
  })();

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
