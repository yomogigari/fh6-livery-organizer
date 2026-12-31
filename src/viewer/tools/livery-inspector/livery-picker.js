// 設定画面でペイントを縮小画像から選ぶ（2026-12-04）。viewer_gui が設定画面の HTML に埋め込む（languageInput・source・status・
// fitWindow は設定画面の物）。一覧と縮小画像は窓（pywebview）の API から読み、縮小画像は見えた物だけを読む。
// 一覧の元は、置き場所の名前で選ぶ（ゲームの保存・控え・利用者が足した場所。2026-12-13）。足した場所では、ペイントの
// フォルダーと ZIP を区別せずに並べ、ZIP には縮小画像の右下に小さな印だけを付ける。
// バイナルグループ（ZIP と LayerGroup_* のフォルダー）も並べ、縮小画像の左上に小さな印を付ける。選ぶと「バイナルグループを
// 車に貼って見る」の画面で開く。種類（すべて・ペイント・バイナルグループ）で絞り込める（2026-12-13）。
// 各縮小画像の「開く」は、一覧を閉じずに Viewer で開く（2026-12-26）。「登録した場所すべてから探す」をオンにすると、
// 一覧と欄のその場の検索が、ゲームの保存・控え・足した場所すべてを対象にする（全ディスクは探さない）。
(() => {
  const TEXT = {
    ja: {heading: 'ペイントを選ぶ', search: 'タイトル・作成者・車で探す', sort_new: '取得の新しい順', sort_fh6: 'FH6 の順',
      sort_title: 'タイトル順', sort_car: '車の名前順', other: 'ほかから開く...', close: '閉じる',
      loading: 'ペイントの一覧を読み込んでいます…', none: 'ペイントが見つかりませんでした。', count: '{n} 件', untitled: '（タイトルなし）',
      failed: 'ペイントの一覧を読み込めませんでした', from_saved: 'ゲームの保存データ', from_kept: '保存したコピー', addPlace: '場所を追加...',
      keptNone: '保存したコピーはまだありません。Organizer のレポートでペイントを選び、「選択→コピーを保存」で保存できます。',
      menu: 'この場所の操作', explorer: 'エクスプローラーで開く', removePlace: 'この場所を一覧から外す',
      placeMissing: 'この場所が見つかりません。「…」から一覧から外せます。',
      placeNone: 'この場所にはペイントがありません（直下と、1 つ下のフォルダーまで探します）。',
      skipped: '（ほかに{list}）', skip_other: 'ペイントの無いもの {n} 件', groupMark: 'バイナルグループ',
      kind_all: 'すべて', kind_paint: 'ペイント', kind_group: 'バイナルグループ',
      managePlaces: '場所の管理...', manageHeading: '一覧の元にする場所',
      manageNote: '追加した場所を一覧から外しても、フォルダーの中身は削除しません。並べた順に「一覧の元」の選択肢に表示されます。',
      manageNone: 'まだ追加した場所はありません。「場所を追加...」でフォルダーを選んでください。', moveUp: '上へ', moveDown: '下へ',
      removeAsk: '「{name}」を一覧から外しますか？フォルダーの中身は削除しません。', removeYes: '外す', removeNo: 'やめる', removeRow: '一覧から外す',
      placeGoneMark: '（見つかりません）', backToList: '一覧へ戻る',
      skip_broken: '読み取れないもの {n} 件', zipMark: 'ZIP', quick: 'タイトル・作成者・車で探す（{place}から）',
      quickMore: 'ほか {n} 件（検索語を追加して絞り込んでください）',
      openItem: '開く', openItemLabel: '「{title}」を開く', lastOpened: '最後に開いた', opening: '「{title}」を Viewer で開いています',
      openingGroup: '「{title}」をバイナルグループの画面で開いています', searchAll: '登録した場所すべてから探す',
      searchAllTitle: '「ゲームの保存データ」「保存したコピー」と、追加した場所すべてから探します（パソコン全体は探しません）', allPlaces: '登録した場所すべて',
      reading: '（読み込み中：{place}）', goneList: '見つからない場所：{list}', failedList: '読めない場所：{list}', placeOf: '場所：{place}'},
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
      quickMore: '{n} more (type more words to narrow down)',
      openItem: 'Open', openItemLabel: 'Open "{title}"', lastOpened: 'Last opened', opening: 'Opening "{title}" in the Viewer',
      openingGroup: 'Opening "{title}" in the vinyl group window', searchAll: 'Search all locations',
      searchAllTitle: 'Searches Game saves, Saved copies and every location you added (not the whole PC)', allPlaces: 'all locations',
      reading: '(loading: {place})', goneList: 'Locations not found: {list}', failedList: 'Locations that could not be read: {list}', placeOf: 'Location: {place}'},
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
    fh6: (a, b) => (a.placeRank || 0) - (b.placeRank || 0) || a.id.localeCompare(b.id),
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
  const fromLabel = () => all ? t('allPlaces')
    : from === 'kept' ? t('from_kept') : from.startsWith('place:') && placeName ? placeName : t('from_saved');
  let all = typeof INITIAL === 'object' && INITIAL?.search_all === true;  // 登録した場所すべてから探す（設定に覚える）
  let lastOpened = '';  // 最後に開いた物の場所（一覧の印）
  let lastOpenedAt = 0;  // Viewer からの知らせのうち、もう印に使った物の時刻
  const LAST_OPENED_POLL_MS = 1000;
  let chosenOrder = null;  // {path, order}：一覧・検索で選んだときの並び（「3Dプレビューを開く」で Viewer へ渡す）

  // 一覧の元の中身を読む（縮小画像の一覧と、欄のその場の検索で同じ物を使う）
  const listFrom = value => value.startsWith('place:') ? pywebview.api.list_place(Number(value.slice(6)))
    : pywebview.api.list_liveries(value === 'kept');
  const itemPath = (result, item) => item.path || result.root + '\\' + item.id;
  // 今の絞り込みと並び。一覧と検索で同じ順にする（Viewer の「前のペイント」「次のペイント」もこの順）
  const pick = (items, text) => {
    const wanted = wordsOf(text);
    return items.filter(item => kindMatches(item) && matches(item, wanted)).sort(SORTS[sort]);
  };
  // Viewer へ渡す並び。バイナルグループは別の画面で開くので入れない
  const orderOf = (found, pathOf) => found.filter(item => !isGroup(item)).map(pathOf);

  // 登録した場所すべて（ゲームの保存・控え・足した場所）の中身（2026-12-26）。1 か所ずつ裏で読み、読めた場所から知らせる。
  // 一覧と欄の検索で同じ物を使う。読み直すときは、読み終わるまで前の中身を出したままにする。
  const everywhere = (() => {
    let entries = [];  // {key, name（足した場所のフォルダー名）, result}
    let run = 0;  // 読み直すたびに増やし、前の読み取りの続きを捨てる
    let started = false;
    let reading = null;
    const listeners = new Set();
    const nameOf = entry => entry.key === 'saved' ? t('from_saved') : entry.key === 'kept' ? t('from_kept') : entry.name;
    const tell = () => { for (const listener of listeners) listener(); };
    const load = async () => {
      const mine = ++run;
      started = true;
      let places = [];
      try { places = (await pywebview.api.picker_places())?.places || []; } catch { /* ゲームの保存・控えだけで探す */ }
      if (mine !== run) return;
      const before = new Map(entries.map(entry => [entry.place, entry.result]));
      entries = [{key: 'saved', place: 'saved'}, {key: 'kept', place: 'kept'},
        ...places.map(place => ({key: 'place:' + place.index, place: place.path, name: place.name}))]
        .map(entry => ({...entry, result: before.get(entry.place) || null}));
      for (const entry of entries) {
        reading = entry;
        tell();
        let result = null;
        try { result = await listFrom(entry.key); } catch { /* 下で「読めない場所」にする */ }
        if (mine !== run) return;
        entry.result = result || {ok: false};
      }
      reading = null;
      tell();
    };
    return {
      load,
      start() { if (!started) void load(); },
      forget() { run += 1; started = false; entries = []; reading = null; },
      listen(listener) { listeners.add(listener); return () => listeners.delete(listener); },
      items: () => entries.flatMap((entry, rank) => (entry.result?.ok ? entry.result.liveries : [])
        .map(item => ({...item, path: itemPath(entry.result, item), placeRank: rank, placeName: nameOf(entry)}))),
      reading: () => reading ? nameOf(reading) : '',
      skipped: () => {
        const total = {};
        for (const entry of entries) for (const [name, n] of Object.entries(entry.result?.skipped || {})) total[name] = (total[name] || 0) + n;
        return total;
      },
      // 見つからない場所・読めない場所の知らせ。ゲームの保存が無いだけ（empty）のときも、読めない場所に入れる
      problems: () => {
        const names = test => entries.filter(entry => entry.result && !entry.result.ok && test(entry.result)).map(nameOf).join('・');
        return [['goneList', names(result => result.missing || result.gone)], ['failedList', names(result => !result.missing && !result.gone)]]
          .filter(([, list]) => list).map(([key, list]) => t(key).replace('{list}', list));
      },
    };
  })();

  // 「登録した場所すべてから探す」のチェック（設定画面の欄の下と、一覧の上の 2 か所。同じ設定）
  async function setSearchAll(on) {
    all = on;
    const box = document.getElementById('paint-search-all');
    if (box) box.checked = on;
    quick.refresh();
    try { await pywebview.api.set_search_all(on); } catch (error) { log(String(error)); }
  }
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
      loadSns();
      void addSns(box, info.creator);
    } else if (info.reason) status(failureText(info, 'selectFailed'), true);
    requestAnimationFrame(fitWindow);
  }

  // バイナルグループ：「バイナルグループを車に貼って見る」の画面（バイナルグループの道具）で開く。ペイントの欄は変えない。
  // report は知らせの出し方（一覧を閉じずに開くときは、一覧の中に出す）
  async function openGroup(value, report = null) {
    if (!report) close();
    const tell = report || status;
    if (!report) status(tr('vinylGroupsOpening'));
    try {
      const result = await pywebview.api.open_vinyl_group_item(value);
      log((result && result.output) || '');
      if (!report || !result?.ok) tell(result?.ok ? tr('vinylGroupsDone') : failureText(result || {}, 'vinylGroupsFailed'), !result?.ok);
    } catch (error) { log(String(error)); tell(tr('vinylGroupsFailed'), true); }
  }

  // 「開く」：一覧を閉じず、ペイントの欄も変えずに開く。Viewer が開いていれば、同じウィンドウの中で切り替わる。
  // 続けて押したときは、最後に押した物を開く（押した順は Python の ViewerOpener が守る）
  let openCount = 0;
  async function openItem(item, path, order, report) {
    const count = openCount += 1;
    const tell = (text, error) => { if (count === openCount) report(text, error); };
    const title = item.title || t('untitled');
    if (isGroup(item)) {
      tell(t('openingGroup').replace('{title}', title));
      await openGroup(path, tell);
      return;
    }
    tell(t('opening').replace('{title}', title));
    try {
      const result = await pywebview.api.open_preview(path, game.value, output.value, order);
      log(result?.output || '');
      if (!result?.ok) tell(failureText(result, 'openFailed'), true);
    } catch (error) { log(String(error)); tell(tr('openFailed'), true); }
  }

  function choose(value, order = null) {
    chosenOrder = order ? {path: value, order} : null;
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

  // 作成者のリンク（creator-sns.mjs を設定画面に一緒に埋め込む）。開くのは Python の側で、ここからは名前だけを渡す
  let snsLinks = Promise.resolve(null);
  const loadSns = () => { snsLinks = Promise.resolve().then(() => pywebview.api.creator_sns()).catch(() => null); };
  async function addSns(parent, name, tag = 'button') {
    const node = creatorSnsNode(await snsLinks, name, () => { void pywebview.api.open_creator_sns(name); }, tag);
    if (node) parent.append(node);
  }

  async function open() {
    if (overlay) return;
    loadSns();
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
    place.disabled = all;  // 登録した場所すべてを並べている間は、一覧の元は選べない
    place.append(new Option(t('addPlace'), 'add'));
    place.addEventListener('change', async () => {
      if (place.value !== 'add') { from = place.value; reopen(); return; }
      place.value = from;
      try {
        const added = await pywebview.api.add_place();
        if (added?.path && overlay === mine) { everywhere.forget(); from = 'place:' + added.index; reopen(); }
      } catch (error) { log(String(error)); status(tr('selectFailed'), true); }
    });

    // 場所の操作（…）：エクスプローラーで開く（控え・足した場所）、この場所を一覧から外す（足した場所だけ）
    const actions = [];
    if (!all && from === 'kept') actions.push(['explorer', () => pywebview.api.open_kept_folder()]);
    if (!all && from.startsWith('place:')) {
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
    const allLabel = Object.assign(make('label', 'livery-picker-all'), {title: t('searchAllTitle')});
    const allBox = Object.assign(make('input'), {type: 'checkbox', checked: all});
    allLabel.append(allBox, make('span', '', t('searchAll')));
    allBox.addEventListener('change', () => { void setSearchAll(allBox.checked); reopen(); });
    head.append(make('b', '', t('heading')), count, others, place, manageButton, tools, search, allLabel, kinds, order, button('other', pickOther), button('close', close));
    // 「開く」を押したときの知らせ（一覧を閉じないので、一覧の中に出す）
    const note = make('div', 'livery-picker-note', '');
    note.setAttribute('role', 'status');
    const report = (text, error = false) => { note.textContent = text; note.classList.toggle('error', error); };
    const grid = make('div', 'livery-picker-grid');

    // 場所の管理（2026-12-13）：足した場所の一覧で、足す・外す（確かめてから。フォルダーの中身は消さない）・並べ替え
    async function manage(confirming = -1) {
      if (overlay !== mine) return;
      managing = true;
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
              everywhere.forget();
              if (from.startsWith('place:')) from = 'saved';  // 番号が詰まるので、足した場所を見ていたらゲームの保存へ
              void manage();
            }, 'lo4-button lo4-button-danger'),
            button('removeNo', () => manage()));
        } else {
          const up = button('moveUp', async () => { await pywebview.api.move_place(item.index, -1); everywhere.forget(); void manage(); });
          const down = button('moveDown', async () => { await pywebview.api.move_place(item.index, 1); everywhere.forget(); void manage(); });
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
        everywhere.forget();
        void manage();
      }), button('backToList', () => reopen()));
      panel.append(foot);
      grid.replaceChildren(panel);
    }
    grid.append(make('p', 'small', t('loading')));
    overlay.append(head, note, grid);
    document.body.append(overlay);
    search.focus();

    let managing = false;  // 場所の管理を出している間は、裏で読めた場所が増えても一覧で上書きしない
    const skippedText = (skipped, problems = []) => {
      const parts = Object.entries(skipped || {}).filter(([, n]) => n > 0).map(([name, n]) => t('skip_' + name).replace('{n}', n));
      return [parts.length ? t('skipped').replace('{list}', parts.join('・')) : '', ...problems].filter(Boolean).join(' ');
    };
    const seen = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        seen.unobserve(entry.target);
        pywebview.api.item_thumb(entry.target.dataset.path).then(url => { if (url) entry.target.src = url; }).catch(() => {});
      }
    }, {root: grid, rootMargin: '300px'});
    // 札（場所 → 要素）は使い回す。絞り込み・並べ替え・裏で場所が増えたときに、読んだ縮小画像を読み直さない
    const cards = new Map();
    let items = [];
    let shownOrder = [];
    const markOpened = () => {
      for (const [path, card] of cards) card.classList.toggle('opened', path === lastOpened);
    };
    // Viewer の「前のペイント」「次のペイント」で替わった物へ印を移す。一覧を出している間だけ見に行き、新しい知らせの
    // ときだけ印の付け先を替える（札は作り直さないので、絞り込み・並び・スクロールの位置は変わらない）
    const followViewer = async () => {
      try {
        const told = await pywebview.api.last_opened();
        if (told?.path && told.at > lastOpenedAt) {
          lastOpenedAt = told.at;
          if (lastOpened !== told.path && overlay === mine) report('');  // 前に押した物の「開いています」を残さない
          lastOpened = told.path;
          if (overlay === mine) markOpened();
        }
      } catch { /* 読めなければ、次のときに合わせる */ }
      if (overlay === mine) setTimeout(followViewer, LAST_OPENED_POLL_MS);
    };
    void followViewer();
    const makeCard = item => {
      const path = item.path;
      const card = make('div', 'livery-picker-card');
      card.title = item.placeName ? item.placeName + '\n' + item.id : item.id;
      // 札の本体：ペイントは欄に選んで一覧を閉じる、バイナルグループは画面を開く
      const body = make('button', 'livery-picker-body');
      body.type = 'button';
      const image = Object.assign(make('img'), {alt: ''});
      image.dataset.path = path;
      seen.observe(image);
      const frame = make('span', 'livery-picker-thumb');
      frame.append(image);
      if (item.zip) frame.append(make('span', 'livery-picker-mark', t('zipMark')));
      if (isGroup(item)) frame.append(make('span', 'livery-picker-mark group', t('groupMark')));
      frame.append(make('span', 'livery-picker-mark last', t('lastOpened')));
      // 日付は言語の形（date-format.mjs を設定画面に一緒に埋め込む。2026-12-09）
      const date = item.date ? formatDisplayDateText(item.date, languageInput.value === 'en' ? 'en' : 'ja') : '';
      body.append(frame, make('b', '', item.title || t('untitled')), make('span', 'small', item.car),
        make('span', 'small', [item.creator?.trim(), date].filter(Boolean).join(' ・ ')));
      if (item.placeName) body.append(make('span', 'small livery-picker-place', t('placeOf').replace('{place}', item.placeName)));
      body.addEventListener('click', () => (isGroup(item) ? openGroup(path) : choose(path, shownOrder)));
      const opener = make('button', 'lo4-button livery-picker-open', t('openItem'));
      opener.type = 'button';
      opener.setAttribute('aria-label', t('openItemLabel').replace('{title}', item.title || t('untitled')));
      opener.addEventListener('click', () => {
        lastOpened = path;
        markOpened();
        void openItem(item, path, shownOrder, report);
      });
      card.append(body, opener);
      void addSns(card, item.creator);
      card.classList.toggle('selected', source.value === path || !item.placeRank && source.value.endsWith('\\' + item.id));
      card.classList.toggle('opened', path === lastOpened);
      return card;
    };
    // keep：裏で場所が増えたときは、見ている位置を動かさない
    const draw = (keep = false) => {
      if (managing) return;
      const found = pick(items, words);
      shownOrder = orderOf(found, item => item.path);
      const reading = all ? everywhere.reading() : '';
      count.textContent = t('count').replace('{n}', found.length) + (reading ? t('reading').replace('{place}', reading) : '');
      const top = grid.scrollTop;
      grid.replaceChildren(...found.map(item => {
        if (!cards.has(item.path)) cards.set(item.path, makeCard(item));
        return cards.get(item.path);
      }));
      if (!found.length) grid.replaceChildren(make('p', 'small', t(reading ? 'loading' : 'none')));
      grid.scrollTop = keep ? top : 0;
    };
    search.addEventListener('input', () => { words = search.value; draw(); });
    order.addEventListener('change', () => { sort = order.value; draw(); });
    kinds.addEventListener('change', () => { kind = kinds.value; draw(); });

    if (all) {
      const show = () => {
        if (overlay !== mine) { stop(); return; }
        items = everywhere.items();
        if (!managing) others.textContent = skippedText(everywhere.skipped(), everywhere.problems());
        draw(true);
      };
      const stop = everywhere.listen(show);
      quick.forget();
      show();
      await everywhere.load();
      return;
    }
    let result = null;
    try {
      result = await listFrom(from);
    } catch { /* 下の知らせを出す */ }
    if (overlay !== mine) return;
    if (result?.root) place.title = result.root;  // パスは元の選択の title に出す
    placeName = from.startsWith('place:') ? place.selectedOptions[0]?.textContent || '' : '';
    quick.forget();
    if (managing) return;
    if (!result?.ok) {
      grid.replaceChildren(make('p', 'small', t(result?.missing ? 'placeMissing' : result?.empty ? 'none' : 'failed')));
      return;
    }
    others.textContent = skippedText(result.skipped);
    if (from !== 'saved' && !result.liveries.length) {
      grid.replaceChildren(make('p', 'small', t(from === 'kept' ? 'keptNone' : 'placeNone')));
      return;
    }
    items = result.liveries.map(item => ({...item, path: itemPath(result, item)}));
    draw();
  }

  // 「ペイント」の欄のその場の検索（2026-12-13）。「ペイント無しで車を見る」の車名の欄と同じ操作で、打つと今の一覧の元
  // （「選ぶ...」の一覧で選んでいる元）のペイントを絞り込み、押すかEnterで選ぶ。一覧は欄を初めて使うときに読む。
  const quick = (() => {
    const LIMIT = 60;
    const input = document.getElementById('paint-search');
    const box = document.getElementById('paint-results');
    if (!input || !box) return {forget() {}, relabel() {}, refresh() {}};
    let data = null;  // {from, result}
    let loading = '';
    const hide = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); };
    const relabel = () => { input.placeholder = t('quick').replace('{place}', fromLabel()); };
    const render = () => {
      const wanted = wordsOf(input.value);
      if ((!all && !data) || !wanted.length) { hide(); return; }
      const result = all ? {ok: true, liveries: everywhere.items()} : data.result;
      const reading = all ? everywhere.reading() : '';
      const found = result.ok ? pick(result.liveries, input.value) : [];
      const order = orderOf(found, item => itemPath(result, item));
      const rows = found.slice(0, LIMIT).map(item => {
        const row = make('button');
        row.type = 'button';
        row.setAttribute('role', 'option');
        const path = itemPath(result, item);
        row.classList.toggle('selected', source.value === path);
        row.append(make('b', '', item.title || t('untitled')));
        // 印は「バイナルグループ」「ZIP」とも同じ形（縮小画像の一覧の印と同じ色。2026-12-26）
        if (isGroup(item)) row.append(make('span', 'paint-mark group', t('groupMark')));
        if (item.zip) row.append(make('span', 'paint-mark', t('zipMark')));
        row.append(make('span', '', [item.car, item.creator?.trim(), item.placeName && t('placeOf').replace('{place}', item.placeName)]
          .filter(Boolean).join(' ・ ')));
        void addSns(row, item.creator, 'span');
        row.addEventListener('click', () => { input.value = ''; hide(); if (isGroup(item)) void openGroup(path); else choose(path, order); });
        return row;
      });
      if (!result.ok) rows.push(make('p', '', t(result.missing ? 'placeMissing' : result.empty ? 'none' : 'failed')));
      else if (!found.length && !reading) rows.push(make('p', '', t('none')));
      else if (found.length > LIMIT) rows.push(make('p', '', t('quickMore').replace('{n}', String(found.length - LIMIT))));
      if (reading) rows.push(make('p', '', t('reading').replace('{place}', reading)));
      if (all) for (const problem of everywhere.problems()) rows.push(make('p', '', problem));
      box.replaceChildren(...rows);
      box.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    };
    const load = async () => {
      if (all) { everywhere.start(); return; }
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
    // 登録した場所すべてから探すときは、読めた場所が増えるたびに候補を足す
    everywhere.listen(() => { if (all && input.value) render(); });
    const allBox = document.getElementById('paint-search-all');
    if (allBox) {
      allBox.checked = all;
      allBox.addEventListener('change', () => { void setSearchAll(allBox.checked); });
    }
    // 一覧の元を替えた・一覧を開き直したときは、次に打ったときに読み直す
    return {forget() { data = null; loading = ''; relabel(); }, relabel,
      // 「登録した場所すべてから探す」を切り替えたときは、打ってある語で探し直す
      refresh() { relabel(); if (input.value) { void load(); render(); } }};
  })();

  window.chooseLivery = open;
  // 「3Dプレビューを開く」：欄の値が一覧・検索で選んだ物のままなら、そのときの並びを Viewer へ渡す
  window.chosenLiveryOrder = value => {
    if (!chosenOrder || chosenOrder.path !== value) return null;
    lastOpened = value;
    return chosenOrder.order;
  };
  installLiveryDrop({report: status, open: async (name, files) => {
    const result = await pywebview.api.drop_livery(name, files);
    if (result?.ok) choose(result.path);
    return result;
  }});
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && overlay) { event.stopPropagation(); close(); } }, true);
  source.addEventListener('change', () => { void showSelection(); });
  window.addEventListener('pywebviewready', () => { void showSelection(); });
})();
