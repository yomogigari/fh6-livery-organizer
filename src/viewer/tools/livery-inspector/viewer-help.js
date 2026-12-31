// 画面の中の短いヘルプ（2026-12-02）。3D の画面・設定画面・バイナルグループの画面で同じ物を使う。
// 「？」のボタンか ? のキーで開き、「閉じる」・Esc・外側を押すと閉じる。重ねて出し、下の画面は変えない。
// 文は 3D の画面の locales（ja.js・en.js）の help.* に書く（3 つの画面で 1 か所）。
// 設定画面は、このファイルを Python が中に埋め込む（最後の export の行だけを外す）。そのため、ほかのファイルを import しない。

// 節と、その中の項目（locales の鍵）。並びは画面ごとに HELP_ORDERS で変える（その画面に関わる節を先にする）。
const HELP_SECTIONS = {
  view: ['help.view.drag', 'help.view.reset', 'help.view.driver', 'help.view.rotate', 'help.view.resize', 'help.view.lights', 'help.view.neighbor', 'help.view.slideshow', 'help.view.quit'],
  save: ['help.save.current', 'help.save.six', 'help.save.caption'],
  menus: ['help.menus.body_parts', 'help.menus.wheel_size', 'help.menus.body_kit_names', 'help.menus.open_parts', 'help.menus.flip', 'help.menus.display',
    'help.menus.lighting', 'help.menus.light_color', 'help.menus.hdr', 'help.menus.garage', 'help.menus.car_reflection', 'help.menus.floor_mirror', 'help.menus.plain_paint', 'help.menus.demo', 'help.menus.close'],
  settings: ['help.settings.open', 'help.settings.open_from_list', 'help.settings.places', 'help.settings.search_all', 'help.settings.creator_pages', 'help.settings.plain', 'help.settings.integration', 'help.settings.cache',
    'help.settings.kept', 'help.settings.gamedb', 'help.settings.vinyl'],
  vinyl_list: ['help.vinyl_list.order', 'help.vinyl_list.layout', 'help.vinyl_list.position',
    'help.vinyl_list.move'],
  vinyl_picture: ['help.vinyl_picture.zoom', 'help.vinyl_picture.layers', 'help.vinyl_picture.compare',
    'help.vinyl_picture.mask', 'help.vinyl_picture.png'],
  vinyl_info: ['help.vinyl_info.breakdown', 'help.vinyl_info.similar', 'help.vinyl_info.usage', 'help.vinyl_info.oncar', 'help.vinyl_info.resize'],
  trouble: ['help.trouble.readme', 'help.trouble.slow', 'help.trouble.log', 'help.trouble.copy', 'help.trouble.report'],
};

const HELP_ORDERS = {
  viewer: ['view', 'save', 'menus', 'settings', 'vinyl_list', 'vinyl_picture', 'vinyl_info', 'trouble'],
  settings: ['settings', 'view', 'save', 'menus', 'vinyl_list', 'vinyl_picture', 'vinyl_info', 'trouble'],
  vinyl: ['vinyl_list', 'vinyl_picture', 'vinyl_info', 'settings', 'view', 'save', 'menus', 'trouble'],
};

// 文字を打つ欄にいるときは、? のキーでヘルプを開かない（探す欄などに ? を打てるように）
function helpTypingTarget(target) {
  if (!target || !(target instanceof Element)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  if (tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (tag !== 'INPUT') return false;
  const type = (target.getAttribute('type') || 'text').toLowerCase();
  return !['checkbox', 'radio', 'button', 'submit', 'reset', 'range', 'color', 'file'].includes(type);
}

/**
 * ヘルプのボタンに、重ねて出すヘルプを付ける。
 * @param {object} options
 * @param {HTMLElement} options.button 開くボタン
 * @param {'viewer'|'settings'|'vinyl'} options.screen 画面（節の並びが決まる）
 * @param {(key: string) => string} options.text 鍵から今の言語の文を返す
 * @returns {{open: Function, close: Function, isOpen: Function}}
 */
function installViewerHelp({button, screen, text}) {
  const order = HELP_ORDERS[screen] || HELP_ORDERS.viewer;
  let backdrop = null;
  let returnFocus = null;

  function build() {
    backdrop = document.createElement('div');
    backdrop.className = 'lo4-help-backdrop';
    backdrop.hidden = true;
    backdrop.dataset.lo4Help = screen;
    const panel = document.createElement('section');
    panel.className = 'lo4-help-panel';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-labelledby', 'lo4-help-title');
    panel.tabIndex = -1;
    backdrop.appendChild(panel);
    // 外側（暗くした所）を押すと閉じる。中を押しても閉じない
    backdrop.addEventListener('click', event => { if (event.target === backdrop) close(); });
    document.body.appendChild(backdrop);
  }

  // 開くたびに今の言語で組み立てる（開いている間は言語を変えられない）
  function render() {
    const panel = backdrop.querySelector('.lo4-help-panel');
    panel.replaceChildren();
    const head = document.createElement('header');
    head.className = 'lo4-help-head';
    const title = document.createElement('h2');
    title.id = 'lo4-help-title';
    title.textContent = text('help.title');
    const closeButton = document.createElement('button');
    closeButton.type = 'button';
    closeButton.className = 'lo4-help-close';
    closeButton.textContent = text('help.close');
    closeButton.addEventListener('click', () => close());
    head.append(title, closeButton);
    const body = document.createElement('div');
    body.className = 'lo4-help-body';
    order.forEach((name, index) => {
      const section = document.createElement('section');
      section.className = 'lo4-help-section';
      section.dataset.helpSection = name;
      const heading = document.createElement('h3');
      // 番号は (1)(2) の形
      heading.textContent = '(' + (index + 1) + ') ' + text('help.section.' + name);
      const list = document.createElement('ul');
      for (const key of HELP_SECTIONS[name]) {
        const item = document.createElement('li');
        item.textContent = text(key);
        list.appendChild(item);
      }
      section.append(heading, list);
      body.appendChild(section);
    });
    const foot = document.createElement('p');
    foot.className = 'lo4-help-foot';
    foot.textContent = text('help.foot');
    panel.append(head, body, foot);
  }

  function open() {
    if (!backdrop) build();
    render();
    returnFocus = document.activeElement;
    backdrop.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    backdrop.querySelector('.lo4-help-close')?.focus();
  }

  function close() {
    if (!backdrop || backdrop.hidden) return;
    backdrop.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    const target = returnFocus && document.contains(returnFocus) ? returnFocus : button;
    returnFocus = null;
    try { target.focus(); } catch (_error) { /* 戻せなくても閉じるのは済んでいる */ }
  }

  function isOpen() {
    return Boolean(backdrop && !backdrop.hidden);
  }

  function refreshButton() {
    button.title = text('help.button_title');
    button.setAttribute('aria-label', text('help.button_title'));
  }

  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  refreshButton();
  button.addEventListener('click', () => { if (isOpen()) close(); else open(); });
  // ボタンの題（マウスを置いたときの文）を言語の切り替えに合わせる
  button.addEventListener('pointerenter', refreshButton);
  button.addEventListener('focus', refreshButton);
  // Esc で閉じる。? で開く・閉じる（文字を打つ欄にいるときと、Ctrl・Alt・Win を押しているときは除く）。
  // 開いている間の Esc は、ほかの画面の Esc（メニューを閉じるなど）に渡さない。
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && isOpen()) {
      event.preventDefault();
      event.stopImmediatePropagation();
      close();
      return;
    }
    if (event.key === '?' && !event.ctrlKey && !event.altKey && !event.metaKey && !event.repeat
        && !helpTypingTarget(event.target)) {
      event.preventDefault();
      if (isOpen()) close(); else open();
    }
  }, true);
  return {open, close, isOpen};
}

export {installViewerHelp, HELP_SECTIONS, HELP_ORDERS};
