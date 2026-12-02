// 層（図形とグループ）の一覧。グループの入れ子を木で見せ、チェックで表示の入・切をする。
// 図形は描く順に番号が付いていて、グループは続いた番号の範囲を持つ。一覧は手前（後に描く物）を上に並べる。
import {t} from './i18n.js';

const CHUNK = 300;

// 目録の木（{g, flags, mask, shapes, t, c:[子…]}。子は木か図形の番号）に、図形の番号の範囲を付ける。
export function indexTree(tree) {
  let next = 0;
  const visit = (node, depth) => {
    const item = {group: node.g, flags: node.flags, mask: Boolean(node.mask), transform: node.t, depth,
      start: next, end: next, children: []};
    for (const child of node.c) {
      if (typeof child === 'number') {
        item.children.push(child);
        next = Math.max(next, child + 1);
      } else {
        item.children.push(visit(child, depth + 1));
      }
    }
    item.end = next;
    return item;
  };
  return visit(tree, 0);
}

export function kindLabel(word, kinds) {
  const kind = kinds ? kinds[String(word)] : null;
  if (!kind) return t('kind.unknown', {word: '0x' + word.toString(16).padStart(4, '0')});
  const [family, index] = kind;
  const numbered = /^(Upper_Letters|Lower_Letters|Community_Vinyls)_(\d+)$/.exec(family);
  const name = numbered ? t('kind.' + numbered[1], {set: numbered[2]}) : t('kind.' + family);
  return `${name} ${index}`;
}

export class LayerTree {
  // options: {container, manifest, hidden:Set, onChange(), onHover(range|null), onSelect(range|null)}
  constructor(options) {
    this.container = options.container;
    this.manifest = options.manifest;
    this.hidden = options.hidden;
    this.onChange = options.onChange;
    this.onHover = options.onHover;
    this.onSelect = options.onSelect;
    this.root = indexTree(options.manifest.tree);
    this.groupViews = [];
    this.selectedRow = null;
    this.container.replaceChildren(this._groupElement(this.root, true));
  }

  hiddenCountIn(start, end) {
    if (this.hidden.size === 0) return 0;
    let count = 0;
    if (end - start < this.hidden.size) {
      for (let index = start; index < end; index += 1) if (this.hidden.has(index)) count += 1;
    } else {
      for (const index of this.hidden) if (index >= start && index < end) count += 1;
    }
    return count;
  }

  setRange(start, end, visible) {
    for (let index = start; index < end; index += 1) {
      if (visible) this.hidden.delete(index);
      else this.hidden.add(index);
    }
    this.refresh();
    this.onChange();
  }

  // チェックの状態を、隠した図形の集まりに合わせ直す（作ってある行だけ）。
  refresh() {
    for (const view of this.groupViews) {
      const total = view.item.end - view.item.start;
      const hidden = this.hiddenCountIn(view.item.start, view.item.end);
      view.checkbox.checked = total > 0 && hidden < total;
      view.checkbox.indeterminate = hidden > 0 && hidden < total;
      for (const [index, checkbox] of view.leafChecks) checkbox.checked = !this.hidden.has(index);
    }
  }

  _hover(row, range) {
    row.addEventListener('mouseenter', () => this.onHover(range));
    row.addEventListener('mouseleave', () => this.onHover(null));
    row.addEventListener('click', event => {
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLButtonElement) return;
      if (this.selectedRow) this.selectedRow.classList.remove('selected');
      if (this.selectedRow === row) {
        this.selectedRow = null;
        this.onSelect(null);
        return;
      }
      this.selectedRow = row;
      row.classList.add('selected');
      this.onSelect(range);
    });
  }

  _groupElement(item, open) {
    const wrapper = document.createElement('div');
    const row = document.createElement('div');
    row.className = 'vg-node';
    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'vg-node-toggle';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = true;
    const label = document.createElement('span');
    label.className = 'vg-node-label';
    label.textContent = item.depth === 0 ? t('layers.root') : t('layers.group', {number: item.group});
    const sub = document.createElement('span');
    sub.className = 'vg-node-sub';
    sub.textContent = t('layers.group_shapes', {count: item.end - item.start});
    row.append(toggle, checkbox, label, sub);
    if (item.mask) {
      const badge = document.createElement('span');
      badge.className = 'vg-badge mask';
      badge.textContent = t('layers.mask_group');
      row.append(badge);
    }
    const children = document.createElement('div');
    children.className = 'vg-children';
    children.hidden = true;
    wrapper.append(row, children);
    const view = {item, checkbox, leafChecks: new Map(), built: 0};
    this.groupViews.push(view);
    checkbox.addEventListener('change', () => this.setRange(item.start, item.end, checkbox.checked));
    const setOpen = value => {
      children.hidden = !value;
      toggle.textContent = value ? '▼' : '▶';
      toggle.title = t(value ? 'layers.collapse' : 'layers.expand');
      toggle.setAttribute('aria-expanded', String(value));
      if (value && view.built === 0) this._buildChildren(view, children);
    };
    toggle.addEventListener('click', () => setOpen(children.hidden));
    this._hover(row, {start: item.start, end: item.end});
    setOpen(open);
    return wrapper;
  }

  // 子を、手前（後に描く物）から順に、決まった数ずつ作る。
  _buildChildren(view, container) {
    const ordered = view.item.children.slice().reverse();
    const build = () => {
      const more = container.querySelector(':scope > .vg-more');
      if (more) more.remove();
      const stop = Math.min(ordered.length, view.built + CHUNK);
      const fragment = document.createDocumentFragment();
      for (let position = view.built; position < stop; position += 1) {
        const child = ordered[position];
        fragment.append(typeof child === 'number' ? this._leafElement(view, child) : this._groupElement(child, false));
      }
      view.built = stop;
      container.append(fragment);
      if (stop < ordered.length) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'lo4-button vg-more';
        button.textContent = t('layers.more', {count: ordered.length - stop});
        button.addEventListener('click', build);
        container.append(button);
      }
      this.refresh();
    };
    build();
  }

  _leafElement(view, index) {
    const [word, red, green, blue, alpha, maskSource, rasterId] = this.manifest.layers[index];
    const row = document.createElement('div');
    row.className = 'vg-node';
    const pad = document.createElement('span');
    pad.className = 'vg-node-pad';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = !this.hidden.has(index);
    checkbox.addEventListener('change', () => this.setRange(index, index + 1, checkbox.checked));
    view.leafChecks.set(index, checkbox);
    const swatch = document.createElement('span');
    swatch.className = 'vg-swatch';
    const fill = document.createElement('i');
    fill.style.background = `rgba(${red}, ${green}, ${blue}, ${alpha / 255})`;
    swatch.append(fill);
    const label = document.createElement('span');
    label.className = 'vg-node-label';
    label.textContent = t('layers.shape', {number: index + 1});
    const sub = document.createElement('span');
    sub.className = 'vg-node-sub';
    sub.textContent = rasterId ? t('layers.logo', {id: rasterId}) : kindLabel(word, this.manifest.kinds);
    row.append(pad, checkbox, swatch, label, sub);
    if (alpha < 255) {
      const badge = document.createElement('span');
      badge.className = 'vg-badge';
      badge.textContent = t('layers.alpha', {percent: Math.round(alpha / 255 * 100)});
      row.append(badge);
    }
    if (maskSource) {
      const badge = document.createElement('span');
      badge.className = 'vg-badge mask';
      badge.textContent = t('layers.mask');
      row.append(badge);
    }
    this._hover(row, {start: index, end: index + 1});
    return row;
  }
}
