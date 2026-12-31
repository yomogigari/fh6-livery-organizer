// バイナルグループを見るページ：一覧から選ぶ・平らな絵として描く・層の入切・縮小画像と並べる・PNG で保存。
import {applyTranslations, getLanguage, setLanguage, t, hasText} from './i18n.js';
import {FlatGroupPainter, FlatGroupScene, fitBounds, viewBounds} from './flat-renderer.js';
import {LayerTree} from './layer-tree.js';
import {GroupExtras} from './group-extras.js';
import {saveCaptureImage} from './shared/native-image-save.mjs';
import {formatDisplayDateText, formatDisplayDateTime} from './shared/date-format.mjs';
import {installViewerHelp} from './shared/viewer-help.js';
import {creatorSnsNode} from './shared/creator-sns.mjs';
import helpJa from './shared/locales/ja.js';
import helpEn from './shared/locales/en.js';

const API = new URL('./api/', window.location.href);
const MIN_ZOOM_RATIO = 0.05;   // 全体を表示したときの大きさに対する、いちばん小さい倍率
const MAX_ZOOM_RATIO = 400;
const SETTLE_MS = 140;         // 操作が止まってから、滑らかな絵に描き直すまで
const LAYOUTS = ['side', 'fh6'];   // side＝左に縦の一覧、fh6＝下に横の一覧（FH6 の「マイバイナルグループ」と同じ見た目）
const DEFAULT_VIEW_SETTINGS = {layout: 'side', sort: 'fh6'};
const VIEW_STORAGE_KEY = 'lo4fh6.vinylGroups.view';   // 窓でない（ブラウザーで開いた）ときの覚え先

const $ = id => document.getElementById(id);
const elements = {
  listCount: $('vg-list-count'), chooseFolder: $('vg-choose-folder'), reload: $('vg-reload'), language: $('vg-language'),
  search: $('vg-search'), sort: $('vg-sort'), list: $('vg-list'), listEmpty: $('vg-list-empty'),
  layout: $('vg-layout'), stripInfo: $('vg-strip-info'),
  fit: $('vg-fit'), zoomIn: $('vg-zoom-in'), zoomOut: $('vg-zoom-out'), zoomLabel: $('vg-zoom-label'),
  background: $('vg-background'), maskMode: $('vg-mask-mode'), compare: $('vg-compare'),
  saveSize: $('vg-save-size'), save: $('vg-save'),
  stage: $('vg-stage'), canvas: $('vg-canvas'), overlay: $('vg-overlay'), stageMessage: $('vg-stage-message'),
  thumbPane: $('vg-thumb-pane'), thumb: $('vg-thumb'), status: $('vg-status'),
  info: $('vg-info'), layers: $('vg-layers'), layerNote: $('vg-layer-note'),
  layersShow: $('vg-layers-show'), layersHide: $('vg-layers-hide'),
  filter: $('vg-filter'), extra: $('vg-extra'),
};

const state = {
  server: null,          // api/state の返事
  groups: [],            // api/groups の一覧
  listError: '',
  viewSettingsApplied: false,
  windowGrowth: 0,       // 窓に足した高さ（CSS の px）
  selectedId: '',
  manifest: null,        // 開いているバイナルグループの目録
  scene: null,
  creatorSns: null,      // 作成者のリンク（creator-sns.mjs）
  hidden: new Set(),     // 隠している図形の番号
  tree: null,
  view: null,            // {centerX, centerY, zoom}。zoom は図形の単位 1 つあたりの CSS の画素
  fitZoom: 1,
  highlight: null,       // 一覧でさしている層の範囲
  selection: null,       // 一覧で選んだ層の範囲
  loadSerial: 0,
  message: {key: 'view.choose', values: {}, error: false},
  status: {key: '', values: {}, error: false},
  renderCount: 0,
  lastRender: null,
};

let painter = null;
let painterError = '';
let settleTimer = 0;
let frameRequested = false;
let frameSharp = false;

// 情報の欄の追加（図形の内訳・似ているバイナルグループ・使っていそうなペイント）と、一覧の札・絞り込みの数
const extras = new GroupExtras({
  container: elements.extra,
  fetchJson: path => fetchJson(path),
  groups: () => state.groups,
  openGroup: id => { void openGroup(id); },
  thumbUrl: id => new URL('thumb/' + encodeURIComponent(id), API).toString(),
  onCountsChanged: () => renderList(),
  showStatus: (key, values, error) => showStatus(key, values, error),
});

// ---- 文 ----
function showMessage(key, values = {}, error = false) {
  state.message = {key, values, error};
  elements.stageMessage.hidden = !key;
  elements.stageMessage.textContent = key ? t(key, values) : '';
  elements.stageMessage.classList.toggle('error', Boolean(error));
}

function showStatus(key, values = {}, error = false) {
  state.status = {key, values, error};
  elements.status.textContent = key ? t(key, values) : t('view.hint');
  elements.status.classList.toggle('error', Boolean(error));
}

function failureKey(reason) {
  return hasText('error.' + reason) ? 'error.' + reason : 'error.internal';
}

async function fetchJson(path) {
  let response;
  try {
    response = await fetch(new URL(path, API), {cache: 'no-store'});
  } catch (error) {
    throw Object.assign(new Error('network'), {reason: 'network', detail: String(error?.message || error)});
  }
  let payload = null;
  try { payload = await response.json(); } catch { payload = null; }
  if (!response.ok || !payload || payload.ok === false) {
    throw Object.assign(new Error('request'), {reason: payload?.reason || 'network',
      detail: payload?.message || `HTTP ${response.status}`});
  }
  return payload;
}

async function fetchBytes(path) {
  const response = await fetch(new URL(path, API), {cache: 'no-store'});
  if (!response.ok) throw Object.assign(new Error('request'), {reason: 'network', detail: `HTTP ${response.status}`});
  return response.arrayBuffer();
}

// ---- 一覧 ----
function fh6Index(group) {
  return Number.isFinite(group?.fh6_index) ? group.fh6_index : Number.MAX_SAFE_INTEGER;
}

// FH6 の「マイバイナルグループ」の画面での位置。Organizer のペイントの位置と同じ形（#通し番号 / #列 U|D）
function fh6PositionText(group) {
  if (!Number.isFinite(group?.fh6_index)) return '';
  return t('list.fh6_position', {index: group.fh6_index, column: group.fh6_column, row: group.fh6_row});
}

// 取得した日時（保存のデータの C_group の更新時刻。この PC の時刻で、言語の日時の形。2026-12-09）
function savedText(group) {
  if (!Number.isFinite(group?.modified)) return '';
  return formatDisplayDateTime(new Date(group.modified * 1000), getLanguage());
}

// バイナルグループの日付（header の YYYY-MM-DD）を、言語の日付の形で出す。並べ替えは元の YYYY-MM-DD で行う
function dateText(value) {
  return value ? formatDisplayDateText(value, getLanguage()) : '';
}

function sortedFilteredGroups() {
  const needle = elements.search.value.trim().toLocaleLowerCase();
  const filter = elements.filter.value;
  const groups = state.groups.filter(group => (!needle
    || [group.title, group.creator, group.description].some(text => (text || '').toLocaleLowerCase().includes(needle)))
    && extras.matchesFilter(group.id, filter));
  const collator = new Intl.Collator(getLanguage(), {numeric: true, sensitivity: 'base'});
  // FH6 の画面の順（サーバーが ID の昇順で付けた通し番号）。ほかの並びで同じ値のときもこの順にする
  const byFh6 = (a, b) => fh6Index(a) - fh6Index(b) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  const byTitle = (a, b) => collator.compare(a.title || '', b.title || '') || byFh6(a, b);
  const shapes = group => (Number.isFinite(group.shape_count) ? group.shape_count : -1);
  // 取得の順：保存のデータの C_group の更新時刻（秒）。無い件は新しい順・古い順とも後ろ
  const saved = group => (Number.isFinite(group.modified) ? group.modified : null);
  const bySaved = direction => (a, b) => {
    const left = saved(a), right = saved(b);
    if (left === null || right === null) return (left === null) - (right === null) || byFh6(a, b);
    return direction * (left - right) || byFh6(a, b);
  };
  const order = {
    'date-desc': (a, b) => (b.date || '').localeCompare(a.date || '') || byTitle(a, b),
    'date-asc': (a, b) => (a.date || '9999').localeCompare(b.date || '9999') || byTitle(a, b),
    'saved-desc': bySaved(-1),
    'saved-asc': bySaved(1),
    'fh6': byFh6,
    'title': byTitle,
    'creator': (a, b) => collator.compare(a.creator || '', b.creator || '') || byFh6(a, b),
    'shapes-desc': (a, b) => shapes(b) - shapes(a) || byTitle(a, b),
    'shapes-asc': (a, b) => shapes(a) - shapes(b) || byTitle(a, b),
  }[elements.sort.value] || byTitle;
  return groups.sort(order);
}

// 作成者のリンク（X・Bluesky など）。登録があるときだけ、名前の横にアイコンを出す
function creatorLine(line, name, tag) {
  const text = document.createElement('span');
  text.className = 'vg-creator-name';
  text.textContent = name || t('info.none');
  const node = creatorSnsNode(state.creatorSns, name, (creator, link) => {
    if (window.pywebview?.api?.open_creator_sns) void window.pywebview.api.open_creator_sns(creator);
    else window.open(link.url, '_blank', 'noopener');
  }, tag);
  line.classList.add('vg-creator');
  line.append(text, ...(node ? [node] : []));
}

function renderList() {
  const groups = sortedFilteredGroups();
  const fragment = document.createDocumentFragment();
  for (const group of groups) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'vg-card';
    card.dataset.id = group.id;
    card.setAttribute('role', 'option');
    card.setAttribute('aria-selected', String(group.id === state.selectedId));
    const image = document.createElement('img');
    image.className = 'vg-card-thumb';
    image.alt = '';
    image.loading = 'lazy';
    image.decoding = 'async';
    if (group.has_thumbnail) image.src = new URL('thumb/' + encodeURIComponent(group.id), API).toString();
    const title = document.createElement('span');
    title.className = 'vg-card-title';
    title.textContent = group.title || t('list.untitled');
    title.title = title.textContent;
    const creator = document.createElement('span');
    creator.className = 'vg-card-meta';
    creatorLine(creator, group.creator, 'span');
    // 日付と図形の数は、幅が足りないときは切らずに次の行へ送る（4 桁の図形の数も全部出す）
    const meta = document.createElement('span');
    meta.className = 'vg-card-row';
    for (const text of [dateText(group.date), Number.isFinite(group.shape_count)
      ? t('list.shapes', {count: group.shape_count}) : t('list.shapes_unknown')]) {
      if (!text) continue;
      const item = document.createElement('span');
      item.className = 'vg-card-meta vg-card-item';
      item.textContent = text;
      meta.append(item);
    }
    const position = document.createElement('span');
    position.className = 'vg-card-meta vg-card-position';
    position.textContent = fh6PositionText(group);
    position.title = t('list.fh6_position_hint');
    card.title = group.title || t('list.untitled');
    card.append(image, title, creator, meta, position);
    // 似ている候補・使っていそうなペイントの数の札（無ければ出さない）
    const badges = extras.badges(group.id);
    if (badges.length) {
      const row = document.createElement('span');
      row.className = 'vg-card-badges';
      for (const badge of badges) {
        const item = document.createElement('span');
        item.className = 'vg-card-badge';
        item.dataset.kind = badge.kind;
        item.textContent = badge.text;
        item.title = badge.title;
        row.append(item);
      }
      card.append(row);
    }
    card.addEventListener('click', () => { void openGroup(group.id); });
    fragment.append(card);
  }
  elements.list.replaceChildren(fragment);
  const total = state.groups.length;
  elements.listCount.textContent = total === 0 ? '' : (groups.length === total
    ? t('top.count_all', {total}) : t('top.count', {shown: groups.length, total}));
  let empty = '';
  if (state.listError) empty = t('list.failed', {detail: state.listError});
  else if (state.server && !state.server.save_root_ready) {
    empty = t(window.pywebview?.api?.choose_save_root ? 'list.empty_no_folder' : 'list.empty_no_folder_plain');
  } else if (total === 0) empty = t('list.empty_none');
  else if (groups.length === 0) empty = t('list.empty_filter');
  elements.listEmpty.hidden = !empty;
  elements.listEmpty.textContent = empty;
  renderStripInfo();
}

function markSelectedCard() {
  for (const card of elements.list.querySelectorAll('.vg-card')) {
    card.setAttribute('aria-selected', String(card.dataset.id === state.selectedId));
  }
  renderStripInfo();
}

// 下に横の一覧のときの左の列：選んだ物の縮小画像と作成者の情報（ダウンロード数・いいね数は保存のデータに無い）
function renderStripInfo() {
  const group = state.groups.find(item => item.id === state.selectedId);
  elements.stripInfo.replaceChildren();
  if (!group) {
    const hint = document.createElement('p');
    hint.className = 'vg-strip-hint';
    hint.textContent = t('strip.choose');
    elements.stripInfo.append(hint);
    return;
  }
  if (group.has_thumbnail) {
    const thumb = document.createElement('img');
    thumb.className = 'vg-strip-thumb';
    thumb.alt = '';
    thumb.decoding = 'async';
    thumb.src = new URL('thumb/' + encodeURIComponent(group.id), API).toString();
    elements.stripInfo.append(thumb);
  }
  const creator = document.createElement('p');
  creator.className = 'vg-strip-creator';
  creatorLine(creator, group.creator, 'button');
  const title = document.createElement('p');
  title.className = 'vg-strip-group';
  title.textContent = group.title || t('list.untitled');
  const facts = document.createElement('dl');
  facts.className = 'vg-strip-facts';
  const add = (key, value) => {
    const term = document.createElement('dt');
    term.textContent = t(key);
    const detail = document.createElement('dd');
    detail.textContent = value === '' || value === null || value === undefined ? t('info.none') : String(value);
    facts.append(term, detail);
  };
  add('info.shapes', Number.isFinite(group.shape_count) ? group.shape_count : '');
  add('info.date', dateText(group.date));
  add('info.fh6_position', fh6PositionText(group));
  const note = document.createElement('p');
  note.className = 'vg-strip-note';
  note.textContent = t('strip.no_stats');
  elements.stripInfo.append(creator, title, facts, note);
}

// ---- 一覧の配置と並べ替えを覚える ----
function readStoredView() {
  try {
    const value = JSON.parse(window.localStorage.getItem(VIEW_STORAGE_KEY) || '{}');
    return value && typeof value === 'object' ? value : {};
  } catch {
    return {};
  }
}

function sortValues() {
  return [...elements.sort.options].map(option => option.value);
}

// 覚えた値（窓では共通の設定、ブラウザーではこのページの保存）を優先し、無ければ既定（FH6 の順・左に縦の一覧）
function applyViewSettings() {
  const server = state.server?.view_settings || {};
  const stored = readStoredView();
  const pick = (name, allowed) => [server[name], stored[name], DEFAULT_VIEW_SETTINGS[name]]
    .find(value => allowed.includes(value));
  elements.sort.value = pick('sort', sortValues());
  // 起動したときに、覚えた配置に合わせて窓の高さを足してある分（窓が開いた後に、横の一覧を測って直す）
  setWindowGrowth(state.server?.window_growth || 0);
  setLayout(pick('layout', LAYOUTS), {remember: false});
  if (document.body.dataset.layout === 'fh6') {
    if (window.pywebview?.api?.fit_strip_window) void syncWindowForLayout();
    else window.addEventListener('pywebviewready', () => {
      if (document.body.dataset.layout === 'fh6') void syncWindowForLayout();
    }, {once: true});
  }
  state.viewSettingsApplied = true;
}

function rememberViewSettings() {
  const value = {layout: document.body.dataset.layout, sort: elements.sort.value};
  try { window.localStorage.setItem(VIEW_STORAGE_KEY, JSON.stringify(value)); } catch { /* 覚えられなくても動きは同じ */ }
  const api = window.pywebview?.api;
  if (api?.save_view_settings) {
    Promise.resolve(api.save_view_settings(value)).catch(() => {});
  }
}

// 下に横の一覧の上の段は、左に縦の一覧のときと同じ高さ（窓の高さ − 上の帯 − 窓に足した高さ）にする。上の帯の高さを CSS に渡す
function updateTopHeight() {
  document.body.style.setProperty('--vg-top-h', `${document.querySelector('.vg-top').offsetHeight}px`);
}

// 窓に足した高さ（CSS の px）。足した分だけ上の段から引くので、絵の欄の大きさは足す前と同じになる
function setWindowGrowth(value) {
  state.windowGrowth = Math.max(0, Math.round(Number(value) || 0));
  document.body.style.setProperty('--vg-grown', `${state.windowGrowth}px`);
}

// 横の一覧（見出しの行から枠の 2 段の下まで）の高さ
function stripHeight() {
  const head = document.querySelector('.vg-list-head').getBoundingClientRect();
  const bottoms = [elements.list.getBoundingClientRect().bottom];
  if (!elements.listEmpty.hidden) bottoms.push(elements.listEmpty.getBoundingClientRect().bottom);
  return Math.ceil(Math.max(...bottoms) - head.top);
}

// 窓（pywebview）のとき、下に横の一覧なら窓の高さを横の一覧の分だけ足し、左に縦の一覧なら足した分を戻す。
// 最大化しているとき・画面に収まらない分は足さず、ページを縦に送る。ブラウザーで開いたときは何もしない
let windowSyncSerial = 0;
async function syncWindowForLayout() {
  const api = window.pywebview?.api;
  if (!api?.fit_strip_window) return;
  const serial = ++windowSyncSerial;
  const layout = document.body.dataset.layout;
  try {
    if (layout === 'fh6') {
      await new Promise(resolve => window.requestAnimationFrame(resolve));
      const result = await api.fit_strip_window(stripHeight());
      if (serial === windowSyncSerial && document.body.dataset.layout === 'fh6') setWindowGrowth(result?.growth);
    } else {
      await api.restore_strip_window();
      if (serial === windowSyncSerial) setWindowGrowth(0);
    }
  } catch {
    if (serial === windowSyncSerial) setWindowGrowth(0);
  }
}

function setLayout(value, {remember = true, syncWindow = remember} = {}) {
  const layout = LAYOUTS.includes(value) ? value : DEFAULT_VIEW_SETTINGS.layout;
  const changed = document.body.dataset.layout !== layout;
  document.body.dataset.layout = layout;
  elements.layout.value = layout;
  updateTopHeight();
  // 左に縦の一覧ではページを送らないので、送った位置を戻す
  if (layout === 'side') window.scrollTo(0, 0);
  if (remember) rememberViewSettings();
  if (syncWindow && changed) void syncWindowForLayout();
  // 一覧の並びが変わるので、選んだ物が見える所まで一覧を送る（ページ自体は送らない）
  window.requestAnimationFrame(() => {
    requestRender();
    const card = elements.list.querySelector('.vg-card[aria-selected="true"]');
    if (!card) return;
    const list = elements.list.getBoundingClientRect();
    const box = card.getBoundingClientRect();
    if (layout === 'fh6') elements.list.scrollLeft += box.left - list.left - (list.width - box.width) / 2;
    else elements.list.scrollTop += box.top - list.top - (list.height - box.height) / 2;
  });
}

// ---- 一覧のキーボード ----
// 左に縦の一覧：左右で 1 つ、上下で 1 行。下に横の一覧：FH6 と同じく左右で列、上下で段（上の段・下の段）
function moveInList(event) {
  const cards = [...elements.list.querySelectorAll('.vg-card')];
  const current = cards.indexOf(document.activeElement);
  if (current < 0 || event.altKey || event.ctrlKey || event.metaKey) return;
  const last = cards.length - 1;
  let target = current;
  if (document.body.dataset.layout === 'fh6') {
    const step = {ArrowLeft: -2, ArrowRight: 2}[event.key];
    if (step) {
      target = current + step;
      if (target > last) target = Math.floor(current / 2) < Math.floor(last / 2) ? last : current;
      if (target < 0) target = current;
    } else if (event.key === 'ArrowUp') target = current % 2 === 1 ? current - 1 : current;
    else if (event.key === 'ArrowDown') target = current % 2 === 0 && current < last ? current + 1 : current;
  } else {
    const columns = Math.max(1, getComputedStyle(elements.list).gridTemplateColumns.split(' ').filter(Boolean).length);
    const step = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns, ArrowDown: columns}[event.key];
    if (step) target = Math.min(last, Math.max(0, current + step));
  }
  if (event.key === 'Home') target = 0;
  if (event.key === 'End') target = last;
  if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return;
  event.preventDefault();
  if (target === current) return;
  const card = cards[target];
  card.focus({preventScroll: true});
  card.scrollIntoView({block: 'nearest', inline: 'nearest'});
  void openGroup(card.dataset.id);
}

// 下に横の一覧では、ホイールの縦の回しで横に送る
function scrollStrip(event) {
  if (document.body.dataset.layout !== 'fh6' || event.ctrlKey) return;
  if (Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
  if (elements.list.scrollWidth <= elements.list.clientWidth) return;
  event.preventDefault();
  elements.list.scrollLeft += event.deltaY;
}

async function loadList() {
  state.listError = '';
  try {
    state.server = await fetchJson('state');
    if (!state.viewSettingsApplied) applyViewSettings();
    const listed = await fetchJson('groups');
    state.creatorSns = listed.creator_sns || null;
    state.groups = listed.groups;
  } catch (error) {
    state.groups = [];
    state.listError = error.detail || String(error);
  }
  renderList();
  // 似ている候補と、使っていそうなペイントの照らし（サーバーが裏で作る。終わるまで数を問い合わせる）
  if (state.groups.length) void extras.refresh();
}

// ---- 絵 ----
function ensurePainter() {
  if (painter || painterError) return painter;
  try {
    painter = new FlatGroupPainter(elements.canvas);
  } catch (error) {
    painterError = String(error?.message || error);
  }
  return painter;
}

function stageSize() {
  const rect = elements.stage.getBoundingClientRect();
  return {width: Math.max(1, Math.floor(rect.width)), height: Math.max(1, Math.floor(rect.height))};
}

function resizeCanvases() {
  const {width, height} = stageSize();
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  const pixelWidth = Math.max(1, Math.round(width * ratio));
  const pixelHeight = Math.max(1, Math.round(height * ratio));
  let changed = false;
  for (const canvas of [elements.canvas, elements.overlay]) {
    if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
      canvas.width = pixelWidth;
      canvas.height = pixelHeight;
      changed = true;
    }
  }
  return {width, height, ratio, changed};
}

function visibleBounds() {
  if (!state.scene) return null;
  return state.scene.boundsOf(null, state.hidden) || state.scene.bounds;
}

function fitView() {
  const bounds = state.scene?.bounds;
  if (!bounds) return;
  const {width, height} = stageSize();
  const fitted = fitBounds(bounds, width, height);
  state.fitZoom = fitted.zoom;
  state.view = fitted;
}

function clampZoom(zoom) {
  return Math.min(state.fitZoom * MAX_ZOOM_RATIO, Math.max(state.fitZoom * MIN_ZOOM_RATIO, zoom));
}

function updateZoomLabel() {
  const percent = state.view ? Math.round(state.view.zoom / state.fitZoom * 100) : 100;
  elements.zoomLabel.textContent = percent + '%';
}

// 描く。sharp が偽なら等倍（操作の途中）、真なら 2 倍で描いて縮める（止まった後）。
function requestRender(sharp = true) {
  frameSharp = frameSharp || sharp;
  if (!sharp) {
    window.clearTimeout(settleTimer);
    settleTimer = window.setTimeout(() => requestRender(true), SETTLE_MS);
  }
  if (frameRequested) return;
  frameRequested = true;
  window.requestAnimationFrame(() => {
    frameRequested = false;
    const sharpNow = frameSharp;
    frameSharp = false;
    renderNow(sharpNow);
  });
}

function renderNow(sharp) {
  const size = resizeCanvases();
  drawOverlay(size);
  updateZoomLabel();
  if (!state.scene || !state.view) {
    if (painter) painter.clear();
    return;
  }
  if (!ensurePainter()) {
    showMessage('view.no_webgl', {}, true);
    return;
  }
  const bounds = viewBounds(state.view, size.width, size.height);
  try {
    const result = painter.draw(state.scene, bounds, {hidden: state.hidden, maskMode: elements.maskMode.value,
      supersample: sharp ? Number(state.manifest?.adapter?.supersample || 2) : 1});
    state.renderCount += 1;
    state.lastRender = {...result, sharp, bounds, width: elements.canvas.width, height: elements.canvas.height};
    if (state.message.key === 'view.loading' || state.message.key === 'view.empty' || state.message.key === 'error.render') {
      showMessage('');
    }
    if (state.hidden.size >= state.scene.shapeCount && state.scene.shapeCount > 0) showMessage('view.empty');
  } catch (error) {
    showMessage('error.render', {detail: String(error?.message || error)}, true);
  }
}

// 一覧でさしている・選んだ層の範囲を、枠で示す。
function drawOverlay(size) {
  const context = elements.overlay.getContext('2d');
  context.setTransform(1, 0, 0, 1, 0, 0);
  context.clearRect(0, 0, elements.overlay.width, elements.overlay.height);
  if (!state.scene || !state.view) return;
  const bounds = viewBounds(state.view, size.width, size.height);
  context.scale(size.ratio, size.ratio);
  const frame = (range, color, dash) => {
    if (!range) return;
    const indices = [];
    for (let index = range.start; index < range.end; index += 1) indices.push(index);
    const box = state.scene.boundsOf(indices);
    if (!box) return;
    const left = (box[0] - bounds[0]) * state.view.zoom;
    const right = (box[2] - bounds[0]) * state.view.zoom;
    const top = (bounds[3] - box[3]) * state.view.zoom;
    const bottom = (bounds[3] - box[1]) * state.view.zoom;
    context.setLineDash(dash);
    context.lineWidth = 3;
    context.strokeStyle = 'rgba(0, 0, 0, .65)';
    context.strokeRect(left - 1, top - 1, right - left + 2, bottom - top + 2);
    context.lineWidth = 1.5;
    context.strokeStyle = color;
    context.strokeRect(left - 1, top - 1, right - left + 2, bottom - top + 2);
  };
  frame(state.selection, '#8be4f3', []);
  frame(state.highlight, '#ffffff', [5, 4]);
}

function zoomAt(factor, clientX = null, clientY = null) {
  if (!state.view) return;
  const rect = elements.stage.getBoundingClientRect();
  const offsetX = (clientX === null ? rect.left + rect.width / 2 : clientX) - rect.left - rect.width / 2;
  const offsetY = (clientY === null ? rect.top + rect.height / 2 : clientY) - rect.top - rect.height / 2;
  const before = state.view.zoom;
  const after = clampZoom(before * factor);
  if (after === before) return;
  // さした点の下の図形が動かないように、中心をずらす（画面は下が正、図形の単位は上が正）
  state.view.centerX += offsetX / before - offsetX / after;
  state.view.centerY -= offsetY / before - offsetY / after;
  state.view.zoom = after;
  requestRender(false);
}

function installViewControls() {
  let drag = null;
  elements.stage.addEventListener('wheel', event => {
    if (!state.view) return;
    event.preventDefault();
    const step = event.deltaMode === 1 ? event.deltaY * 33 : event.deltaY;
    zoomAt(Math.exp(-step * 0.0015), event.clientX, event.clientY);
  }, {passive: false});
  elements.stage.addEventListener('pointerdown', event => {
    if (!state.view || event.button !== 0) return;
    drag = {id: event.pointerId, x: event.clientX, y: event.clientY};
    elements.stage.setPointerCapture(event.pointerId);
    elements.stage.classList.add('dragging');
  });
  elements.stage.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id || !state.view) return;
    state.view.centerX -= (event.clientX - drag.x) / state.view.zoom;
    state.view.centerY += (event.clientY - drag.y) / state.view.zoom;
    drag.x = event.clientX;
    drag.y = event.clientY;
    requestRender(false);
  });
  const endDrag = event => {
    if (!drag || event.pointerId !== drag.id) return;
    drag = null;
    elements.stage.classList.remove('dragging');
  };
  elements.stage.addEventListener('pointerup', endDrag);
  elements.stage.addEventListener('pointercancel', endDrag);
  elements.stage.addEventListener('dblclick', () => { fitView(); requestRender(); });
  elements.fit.addEventListener('click', () => { fitView(); requestRender(); });
  elements.zoomIn.addEventListener('click', () => zoomAt(1.25));
  elements.zoomOut.addEventListener('click', () => zoomAt(1 / 1.25));
  new ResizeObserver(() => {
    if (!state.view) return;
    // 窓の大きさが変わったら、全体を表示したときの倍率だけ求め直す（見ている位置と倍率はそのまま）
    const {width, height} = stageSize();
    if (state.scene?.bounds) state.fitZoom = fitBounds(state.scene.bounds, width, height).zoom;
    requestRender();
  }).observe(elements.stage);
}

// ---- 情報 ----
function renderInfo() {
  const manifest = state.manifest;
  elements.info.replaceChildren();
  if (!manifest) return;
  const add = (key, value) => {
    const term = document.createElement('dt');
    term.textContent = t(key);
    const detail = document.createElement('dd');
    detail.textContent = value === '' || value === null || value === undefined ? t('info.none') : String(value);
    elements.info.append(term, detail);
  };
  const header = manifest.header || {};
  const counts = manifest.counts;
  add('info.title', header.title || t('list.untitled'));
  add('info.creator', header.creator);
  add('info.date', dateText(header.date));
  const listed = state.groups.find(group => group.id === state.selectedId);
  add('info.saved', savedText(listed));
  add('info.fh6_position', fh6PositionText(listed));
  add('info.description', header.description);
  add('info.shapes', manifest.header_shape_count_matches ? counts.shapes
    : `${counts.shapes} ${t('info.header_mismatch', {count: header.shape_count})}`);
  add('info.groups', counts.nested_groups);
  add('info.depth', counts.max_depth);
  add('info.masks', counts.masks);
  add('info.mask_groups', counts.mask_groups);
  const omitted = (manifest.raster?.omitted || []).length;
  add('info.rasters', omitted ? t('info.rasters_omitted', {count: counts.rasters, omitted}) : counts.rasters);
  add('info.kinds', counts.shape_kinds);
  const bounds = state.scene?.bounds;
  add('info.size', bounds ? `${Math.round(bounds[2] - bounds[0])} × ${Math.round(bounds[3] - bounds[1])}` : '');
  add('info.hidden', state.hidden.size);
}

// ---- 開く ----
async function openGroup(id) {
  const serial = ++state.loadSerial;
  state.selectedId = id;
  markSelectedCard();
  state.manifest = null;
  state.scene = null;
  state.view = null;
  state.tree = null;
  state.highlight = null;
  state.selection = null;
  state.hidden = new Set();
  elements.layers.replaceChildren();
  elements.layerNote.textContent = '';
  renderInfo();
  extras.setGroup(id, null);
  showMessage('view.loading');
  showStatus('');
  requestRender();
  updateThumb();
  try {
    const base = 'group/' + encodeURIComponent(id);
    const manifest = await fetchJson(base);
    const [vectorBuffer, geometryBuffer, rasterBuffer] = await Promise.all([
      fetchBytes(base + '/vector-stream'),
      fetchBytes(base + '/geometry-pack'),
      manifest.raster?.ids?.length ? fetchBytes(base + '/raster-pack') : Promise.resolve(null),
    ]);
    if (serial !== state.loadSerial) return;
    if (!ensurePainter()) {
      showMessage('view.no_webgl', {}, true);
      return;
    }
    const scene = new FlatGroupScene({vectorBuffer, geometryBuffer, rasterBuffer,
      adapter: manifest.adapter, sectionIndex: manifest.stream_section_index});
    state.manifest = manifest;
    state.scene = scene;
    state.tree = new LayerTree({
      container: elements.layers, manifest, hidden: state.hidden,
      onChange: () => { renderInfo(); requestRender(); },
      onHover: range => { state.highlight = range; drawOverlay(resizeCanvases()); },
      onSelect: range => { state.selection = range; drawOverlay(resizeCanvases()); },
    });
    elements.layerNote.textContent = t('layers.note');
    fitView();
    renderInfo();
    extras.setGroup(id, manifest);
    requestRender();
  } catch (error) {
    if (serial !== state.loadSerial) return;
    showMessage(failureKey(error.reason || 'internal'), {detail: error.detail || String(error?.message || error)}, true);
  }
}

function updateThumb() {
  const group = state.groups.find(item => item.id === state.selectedId);
  const comparing = elements.compare.checked && Boolean(state.selectedId);
  elements.thumbPane.hidden = !comparing;
  if (!comparing) return;
  if (group?.has_thumbnail) {
    elements.thumb.hidden = false;
    elements.thumb.src = new URL('thumb/' + encodeURIComponent(group.id), API).toString();
  } else {
    elements.thumb.hidden = true;
    elements.thumb.removeAttribute('src');
    showStatus('view.thumb_missing');
  }
}

// ---- 保存 ----
function safeFileStem(text) {
  const cleaned = Array.from(text || '').filter(character => character >= ' ' && !'<>:"/\\|?*'.includes(character)).join('')
    .replace(/\s+/g, ' ').trim().replace(/[. ]+$/, '');
  return Array.from(cleaned).slice(0, 60).join('');
}

function downloadFallback(canvas, filename) {
  return new Promise((resolve, reject) => {
    canvas.toBlob(blob => {
      if (!blob) { reject(new Error('encode')); return; }
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 10000);
      resolve({name: filename, bytes: blob.size, width: canvas.width, height: canvas.height});
    }, 'image/png');
  });
}

// 今見えている層の全体を、長い辺が size の画像にする（背景は透明）。
function makeImage(size) {
  const bounds = visibleBounds();
  if (!state.scene || !bounds || state.hidden.size >= state.scene.shapeCount) return null;
  const margin = 0.02;
  const spanX = (bounds[2] - bounds[0]) * (1 + margin * 2);
  const spanY = (bounds[3] - bounds[1]) * (1 + margin * 2);
  const scale = size / Math.max(spanX, spanY);
  const width = Math.max(1, Math.round(spanX * scale));
  const height = Math.max(1, Math.round(spanY * scale));
  const centerX = (bounds[0] + bounds[2]) / 2;
  const centerY = (bounds[1] + bounds[3]) / 2;
  const world = [centerX - width / 2 / scale, centerY - height / 2 / scale,
    centerX + width / 2 / scale, centerY + height / 2 / scale];
  return painter.renderImage(state.scene, world, width, height,
    {hidden: state.hidden, maskMode: elements.maskMode.value, supersample: 2}).canvas;
}

async function saveImage() {
  if (!state.scene || !ensurePainter()) { showStatus('save.nothing', {}, true); return; }
  elements.save.disabled = true;
  showStatus('save.working');
  try {
    await new Promise(resolve => window.requestAnimationFrame(resolve));
    let canvas;
    try {
      canvas = makeImage(Number(elements.saveSize.value) || 2048);
    } catch (error) {
      if (error?.message === 'image-too-large') {
        showStatus('save.too_large', {max: error.maxTextureSize}, true);
        return;
      }
      throw error;
    }
    if (!canvas) { showStatus('save.nothing', {}, true); return; }
    const stem = safeFileStem(state.manifest?.header?.title) || state.selectedId;
    const filename = `VinylGroup_${stem}_${canvas.width}x${canvas.height}.png`;
    const result = await saveCaptureImage(canvas, filename, {format: 'png', downloadFallback, language: getLanguage()});
    if (result.cancelled) showStatus('save.cancelled');
    else if (result.requestedOnly) showStatus('save.requested', {name: filename, width: canvas.width, height: canvas.height});
    else showStatus('save.saved', {path: result.path, width: result.width, height: result.height, bytes: result.bytes});
  } catch (error) {
    showStatus('save.failed', {detail: String(error?.message || error)}, true);
  } finally {
    elements.save.disabled = false;
    requestRender();
  }
}

// ---- 言語 ----
function applyLanguage() {
  applyTranslations();
  elements.language.value = getLanguage();
  showMessage(state.message.key, state.message.values, state.message.error);
  showStatus(state.status.key, state.status.values, state.status.error);
  renderList();
  renderInfo();
  extras.render();
  if (state.manifest) {
    // 層の一覧は作り直す（隠している図形はそのまま）
    state.tree = new LayerTree({
      container: elements.layers, manifest: state.manifest, hidden: state.hidden,
      onChange: () => { renderInfo(); requestRender(); },
      onHover: range => { state.highlight = range; drawOverlay(resizeCanvases()); },
      onSelect: range => { state.selection = range; drawOverlay(resizeCanvases()); },
    });
    state.tree.refresh();
    state.selection = null;
    elements.layerNote.textContent = t('layers.note');
  }
}

// ---- 始め ----
function installControls() {
  elements.search.addEventListener('input', renderList);
  elements.filter.addEventListener('change', renderList);
  elements.sort.addEventListener('change', () => { renderList(); rememberViewSettings(); });
  elements.layout.addEventListener('change', () => setLayout(elements.layout.value));
  new ResizeObserver(updateTopHeight).observe(document.querySelector('.vg-top'));
  elements.list.addEventListener('keydown', moveInList);
  elements.list.addEventListener('wheel', scrollStrip, {passive: false});
  elements.reload.addEventListener('click', () => { void loadList(); });
  elements.language.addEventListener('change', () => { setLanguage(elements.language.value); applyLanguage(); });
  elements.background.addEventListener('change', () => {
    elements.stage.dataset.background = elements.background.value;
    elements.thumbPane.dataset.background = elements.background.value;
  });
  elements.maskMode.addEventListener('change', () => requestRender());
  elements.compare.addEventListener('change', () => {
    updateThumb();
    // 絵の欄の幅が変わるので、並べ直した後の大きさで全体を表示し直す
    window.requestAnimationFrame(() => { fitView(); requestRender(); });
  });
  elements.save.addEventListener('click', () => { void saveImage(); });
  elements.layersShow.addEventListener('click', () => {
    if (state.tree) state.tree.setRange(0, state.scene.shapeCount, true);
  });
  elements.layersHide.addEventListener('click', () => {
    if (state.tree) state.tree.setRange(0, state.scene.shapeCount, false);
  });
  elements.chooseFolder.addEventListener('click', async () => {
    try {
      const result = await window.pywebview.api.choose_save_root(getLanguage());
      if (result?.cancelled) return;
      if (!result?.ok) { showStatus('folder.failed', {detail: result?.detail || result?.reason || ''}, true); return; }
      showStatus('folder.changed');
      await loadList();
    } catch (error) {
      showStatus('folder.failed', {detail: String(error?.message || error)}, true);
    }
  });
  const showFolderButton = () => {
    elements.chooseFolder.hidden = !window.pywebview?.api?.choose_save_root;
    renderList();
  };
  window.addEventListener('pywebviewready', showFolderButton);
  showFolderButton();
  // 短いヘルプ（2026-12-02）。上の「？」（#vg-help）か ? のキーで重ねて出す。ボタンの題（title・aria-label）は部品が
  // 言語に合わせて付ける。文は 3D の画面の locales の help.*（3 つの画面で 1 か所）、言語はこのページの今の言語
  const helpTexts = {ja: helpJa, en: helpEn};
  installViewerHelp({
    button: $('vg-help'), screen: 'vinyl',
    text: key => (helpTexts[getLanguage()] || helpJa)[key] ?? helpEn[key] ?? key,
  });
}

async function start() {
  applyTranslations();
  elements.language.value = getLanguage();
  showMessage('view.choose');
  showStatus('');
  installControls();
  installViewControls();
  await loadList();
  if (state.server && !state.server.game_folder_ready) showMessage('view.game_folder_missing', {}, true);
  const wanted = new URLSearchParams(window.location.search).get('group') || state.server?.initial_group || '';
  if (wanted && state.groups.some(group => group.id === wanted)) await openGroup(wanted);
}

// ---- FH6 で移動（2026-12-02） ----
// 選んだ 1 件の「マイバイナルグループ」の位置へ、Navigator Bridge に移動を頼む。頼むのは窓（pywebview）の
// move_in_fh6 で、位置と件数は Python が今の保存のデータの一覧から決め直す。ブラウザーで開いたページからは頼まない。
const moveButton = $('vg-move-fh6');
let moveBusy = false;

function moveAvailable() {
  return Boolean(window.pywebview?.api?.move_in_fh6);
}

function refreshMoveButton() {
  const available = moveAvailable();
  moveButton.disabled = !available || moveBusy;
  moveButton.dataset.i18nTitle = available ? 'move.title' : 'move.unavailable';
  moveButton.title = t(moveButton.dataset.i18nTitle);
}

async function moveInFh6() {
  if (moveBusy || !moveAvailable()) return;
  if (!state.selectedId) { showStatus('move.no_selection', {}, true); return; }
  moveBusy = true;
  refreshMoveButton();
  try {
    const result = await window.pywebview.api.move_in_fh6(state.selectedId);
    if (result?.ok) {
      showStatus('move.requested', {position: result.position || ''});
    } else {
      const reason = 'move.reason.' + (result?.reason || 'launch-failed');
      showStatus('move.failed', {detail: hasText(reason) ? t(reason) : (result?.reason || '')}, true);
    }
  } catch (error) {
    showStatus('move.failed', {detail: String(error?.message || error)}, true);
  } finally {
    moveBusy = false;
    refreshMoveButton();
  }
}

// F キー：Organizer の「FH6 で移動」と同じ決まり（繰り返し・修飾キー付き・文字を打つ欄・選ぶ欄・ヘルプを開いている間は動かない）
function fh6MoveShortcutAllowed(event) {
  if (!event || event.repeat || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return false;
  if (String(event.key || '').toLowerCase() !== 'f') return false;
  const active = document.activeElement;
  if (active && (['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName) || active.isContentEditable)) return false;
  if ($('vg-help')?.getAttribute('aria-expanded') === 'true') return false;
  return moveAvailable() && Boolean(state.selectedId);
}

function installFh6Move() {
  moveButton.addEventListener('click', () => { void moveInFh6(); });
  document.addEventListener('keydown', event => {
    if (!fh6MoveShortcutAllowed(event)) return;
    event.preventDefault();
    void moveInFh6();
  });
  window.addEventListener('pywebviewready', refreshMoveButton);
  refreshMoveButton();
}

installFh6Move();

// 確かめ・撮影の道具が読む窓口（ページの動きは変えない）
window.lo4VinylGroupViewer = {
  state,
  extras,
  open: id => openGroup(id),
  setLayout: value => setLayout(value),
  stripHeight: () => stripHeight(),
  // 今の層の入・切と切り抜きの設定で、長い辺が size の PNG を作り、data URL で返す
  imageDataUrl: size => {
    const canvas = state.scene && ensurePainter() ? makeImage(size) : null;
    return canvas ? canvas.toDataURL('image/png') : '';
  },
  ready: start(),
};
