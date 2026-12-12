// 情報の欄の追加（2026-12-02）：図形の内訳と重さの目安・似ているバイナルグループ・使っていそうなペイント。
// 一覧の札（似ている候補・ペイントの数）と絞り込みに使う数もここで持つ。データはサーバーの api/similar・api/usage。
import {getLanguage, t} from './i18n.js';
import {formatDisplayDateText} from './shared/date-format.mjs';
import {OnCarPanel} from './on-car.js';

const USAGE_POLL_MS = 700;

function percent(value) {
  return Math.round((Number(value) || 0) * 1000) / 10;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// ゲームの図形の系統の名前を、層の一覧と同じ言葉にする（大文字・小文字・コミュニティは組の番号つき）
export function familyLabel(family) {
  if (family === 'logo') return t('extra.family.logo');
  if (family === 'unknown') return t('extra.family.unknown');
  const numbered = /^(Upper_Letters|Lower_Letters|Community_Vinyls)_(\d+)$/.exec(family);
  return numbered ? t('kind.' + numbered[1], {set: numbered[2]}) : t('kind.' + family);
}

export class GroupExtras {
  /**
   * @param {object} options
   * @param {HTMLElement} options.container 情報の欄の追加を入れる所
   * @param {(path: string) => Promise<any>} options.fetchJson サーバーの api を読む
   * @param {() => object[]} options.groups 今の一覧
   * @param {(id: string) => void} options.openGroup バイナルグループを開く
   * @param {(id: string) => string} options.thumbUrl 縮小画像の URL
   * @param {() => void} options.onCountsChanged 一覧の札・絞り込みを描き直す
   * @param {(key: string, values?: object, error?: boolean) => void} options.showStatus 下の帯の文
   */
  constructor(options) {
    Object.assign(this, options);
    this.similar = {pairs: {}, threshold: 0.7, ready: false};
    this.usage = {state: 'idle', done: 0, total: 0, counts: {}, threshold: 0.6};
    this.detail = null;         // 開いている件の使っていそうなペイント（api/usage/<id>）
    this.groupId = '';
    this.manifest = null;
    this.pollTimer = 0;
    this.detailSerial = 0;
    this.onCar = new OnCarPanel(options);
  }

  // ---- 一覧の数 ----
  similarCount(id) {
    return (this.similar.pairs[id] || []).length;
  }

  usageCount(id) {
    return this.usage.state === 'done' ? (this.usage.counts[id] || 0) : 0;
  }

  matchesFilter(id, filter) {
    if (filter === 'similar') return this.similarCount(id) > 0;
    if (filter === 'used') return this.usageCount(id) > 0;
    return true;
  }

  badges(id) {
    const badges = [];
    const similar = this.similarCount(id);
    if (similar) {
      badges.push({kind: 'similar', text: t('list.badge_similar', {count: similar}),
        title: t('list.badge_similar_hint', {count: similar, percent: percent(this.similar.threshold)})});
    }
    const used = this.usageCount(id);
    if (used) {
      badges.push({kind: 'used', text: t('list.badge_used', {count: used}),
        title: t('list.badge_used_hint', {count: used})});
    }
    return badges;
  }

  // ---- 読み込み（一覧を読んだ後に呼ぶ） ----
  async refresh() {
    this.similar.ready = false;
    try {
      const payload = await this.fetchJson('similar');
      this.similar = {pairs: payload.pairs || {}, threshold: payload.threshold ?? 0.7, ready: true};
    } catch {
      this.similar = {pairs: {}, threshold: 0.7, ready: true};
    }
    this.onCountsChanged();
    this.render();
    this.pollUsage();
  }

  pollUsage() {
    window.clearTimeout(this.pollTimer);
    const step = async () => {
      try {
        this.usage = await this.fetchJson('usage');
      } catch (error) {
        this.usage = {state: 'error', done: 0, total: 0, counts: {}, detail: error.detail || String(error)};
      }
      if (this.usage.state === 'running') {
        this.renderUsage();
        this.pollTimer = window.setTimeout(step, USAGE_POLL_MS);
        return;
      }
      this.onCountsChanged();
      await this.loadDetail();
    };
    void step();
  }

  async loadDetail() {
    const serial = ++this.detailSerial;
    const id = this.groupId;
    if (!id || this.usage.state !== 'done') {
      this.detail = null;
      this.renderUsage();
      return;
    }
    try {
      const detail = await this.fetchJson('usage/' + encodeURIComponent(id));
      if (serial !== this.detailSerial) return;
      this.detail = detail;
    } catch (error) {
      if (serial !== this.detailSerial) return;
      this.detail = {state: 'error', detail: error.detail || String(error)};
    }
    this.renderUsage();
  }

  // ---- 開いた件 ----
  setGroup(id, manifest) {
    const changed = id !== this.groupId;
    this.groupId = id || '';
    this.manifest = manifest || null;
    if (changed) {
      this.detail = null;
      void this.loadDetail();
    }
    this.render();
  }

  // ---- 描く ----
  render() {
    this.container.replaceChildren();
    if (!this.groupId) return;
    this.breakdownNode = this.section('breakdown', t('extra.breakdown'));
    this.onCar.mount(this.section('oncar', t('oncar.heading')), this.groupId);
    this.similarNode = this.section('similar', t('extra.similar'));
    this.usageNode = this.section('usage', t('extra.usage'));
    this.renderBreakdown();
    this.renderSimilar();
    this.renderUsage();
  }

  section(name, heading) {
    const details = element('details', 'vg-extra-section');
    details.dataset.section = name;
    details.open = true;
    const summary = element('summary', 'vg-extra-heading', heading);
    const body = element('div', 'vg-extra-body');
    details.append(summary, body);
    this.container.append(details);
    return body;
  }

  renderBreakdown() {
    const body = this.breakdownNode;
    if (!body) return;
    body.replaceChildren();
    const breakdown = this.manifest?.breakdown;
    if (!breakdown) {
      body.append(element('p', 'vg-extra-note', t('view.loading')));
      return;
    }
    const count = this.manifest.counts?.shapes ?? 0;
    const limit = element('div', 'vg-extra-limit');
    limit.title = t('extra.limit_hint', {limit: breakdown.limit});
    const label = element('span', 'vg-extra-label', t('extra.limit'));
    const value = element('span', 'vg-extra-value',
      t('extra.limit_value', {count, limit: breakdown.limit, percent: percent(breakdown.limit_ratio)}));
    const meter = element('span', 'vg-extra-meter');
    const fill = element('span', 'vg-extra-meter-fill');
    fill.style.width = `${Math.min(100, percent(breakdown.limit_ratio))}%`;
    fill.dataset.level = breakdown.limit_ratio >= 0.9 ? 'high' : breakdown.limit_ratio >= 0.7 ? 'mid' : 'low';
    meter.append(fill);
    limit.append(label, value, meter);
    body.append(limit, element('p', 'vg-extra-note', t('extra.limit_hint', {limit: breakdown.limit})));

    body.append(element('p', 'vg-extra-subheading', t('extra.families')));
    const families = element('dl', 'vg-extra-families');
    for (const [family, number, kinds] of breakdown.families || []) {
      families.append(element('dt', '', familyLabel(family)),
        element('dd', '', t('extra.family_count', {count: number, kinds})));
    }
    body.append(families);

    body.append(element('p', 'vg-extra-subheading', t('extra.palette')));
    const palette = element('div', 'vg-extra-palette');
    for (const [color, number] of breakdown.palette || []) {
      const swatch = element('span', 'vg-extra-swatch');
      swatch.style.setProperty('--vg-swatch', color);
      swatch.title = t('extra.palette_swatch', {color, count: number});
      swatch.dataset.color = color;
      const caption = element('span', 'vg-extra-swatch-count', String(number));
      swatch.append(caption);
      palette.append(swatch);
    }
    body.append(palette, element('p', 'vg-extra-note',
      t('extra.palette_note', {total: breakdown.palette_total, shown: (breakdown.palette || []).length})));
  }

  renderSimilar() {
    const body = this.similarNode;
    if (!body) return;
    body.replaceChildren();
    if (!this.similar.ready) {
      body.append(element('p', 'vg-extra-note', t('extra.similar_loading')));
      return;
    }
    const items = this.similar.pairs[this.groupId] || [];
    if (!items.length) {
      body.append(element('p', 'vg-extra-note', t('extra.similar_none', {percent: percent(this.similar.threshold)})));
      return;
    }
    const groups = new Map(this.groups().map(group => [group.id, group]));
    const list = element('div', 'vg-extra-list');
    for (const item of items) {
      const group = groups.get(item.id);
      const button = element('button', 'vg-extra-item vg-extra-similar');
      button.type = 'button';
      button.dataset.id = item.id;
      const thumb = element('img', 'vg-extra-thumb');
      thumb.alt = '';
      thumb.loading = 'lazy';
      if (group?.has_thumbnail) thumb.src = this.thumbUrl(item.id);
      const text = element('span', 'vg-extra-text');
      text.append(element('span', 'vg-extra-title', group?.title || t('list.untitled')),
        element('span', 'vg-extra-meta', [group?.creator, group?.date && formatDisplayDateText(group.date, getLanguage())]
          .filter(Boolean).join(' ・ ')));
      button.append(thumb, text, element('span', 'vg-extra-ratio', t('extra.similar_ratio', {percent: percent(item.ratio)})));
      button.addEventListener('click', () => this.openGroup(item.id));
      list.append(button);
    }
    body.append(list, element('p', 'vg-extra-note', t('extra.similar_note')));
  }

  renderUsage() {
    const body = this.usageNode;
    if (!body) return;
    body.replaceChildren();
    const usage = this.usage;
    if (usage.state === 'error') {
      body.append(element('p', 'vg-extra-note error', t('extra.usage_failed', {detail: usage.detail || ''})));
      return;
    }
    if (usage.state !== 'done' || !this.detail) {
      body.append(element('p', 'vg-extra-note', t('extra.usage_running', {done: usage.done || 0, total: usage.total || 0})));
      return;
    }
    const detail = this.detail;
    if (detail.state === 'error') {
      body.append(element('p', 'vg-extra-note error', t('extra.usage_failed', {detail: detail.detail || ''})));
      return;
    }
    if (!detail.checkable) {
      body.append(element('p', 'vg-extra-note', t('extra.usage_unchecked', {count: detail.shape_count ?? 0})));
      return;
    }
    const items = detail.items || [];
    if (!items.length) {
      body.append(element('p', 'vg-extra-note',
        t('extra.usage_none', {percent: percent(detail.threshold), total: detail.total || 0})));
      return;
    }
    this.onCar.suggestCar(Number(/^Livery_(\d+)_/.exec(items[0].id)?.[1]));
    const canOpen = Boolean(window.pywebview?.api?.open_livery_in_viewer);
    const list = element('div', 'vg-extra-list');
    for (const item of items) {
      const row = element('div', 'vg-extra-item vg-extra-usage');
      row.dataset.id = item.id;
      const text = element('span', 'vg-extra-text');
      const title = item.title || t('extra.usage_untitled');
      const surfaces = (item.surfaces || []).map(name => t('surface.' + name)).join('・');
      text.append(element('span', 'vg-extra-title', title),
        element('span', 'vg-extra-meta', [item.car, item.creator].filter(Boolean).join(' ・ ')),
        element('span', 'vg-extra-meta', [t('extra.usage_color', {percent: percent(item.color_ratio)}),
          t('extra.usage_surfaces', {surfaces})].join(' ・ ')));
      text.title = item.id;
      row.append(text, element('span', 'vg-extra-ratio', t('extra.usage_ratio', {percent: percent(item.ratio)})));
      if (canOpen) {
        const open = element('button', 'lo4-button vg-extra-open', t('extra.usage_open'));
        open.type = 'button';
        open.title = t('extra.usage_open_hint');
        open.addEventListener('click', () => { void this.openLivery(item, title); });
        row.append(open);
      }
      list.append(row);
    }
    body.append(list);
    if ((detail.total_items || 0) > items.length) {
      body.append(element('p', 'vg-extra-note', t('extra.usage_more', {count: detail.total_items - items.length})));
    }
    body.append(element('p', 'vg-extra-note', t('extra.usage_note')));
  }

  async openLivery(item, title) {
    try {
      const result = await window.pywebview.api.open_livery_in_viewer(item.id);
      if (result?.ok) this.showStatus('extra.usage_opening', {title});
      else if (result?.reason === 'output-root') this.showStatus('extra.usage_open_output_root', {}, true);
      else this.showStatus('extra.usage_open_failed', {detail: result?.detail || result?.reason || ''}, true);
    } catch (error) {
      this.showStatus('extra.usage_open_failed', {detail: String(error?.message || error)}, true);
    }
  }
}
