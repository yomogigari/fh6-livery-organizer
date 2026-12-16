// ペイント無しで開いた車の、地の塗装の色・仕上げを選ぶ欄（2026-12-08）。
// 目録の plain_paint（Python の plain_paint.plain_paint_info）があるときだけ欄を出す。選び直すと、Python の口
// open_plain_paint が新しい色・仕上げのペイント無しを作り、同じ窓で同じ車の次のペイントとして差し替える。
// 色は黒・赤・白と、その車の工場出荷色（"factory:<選択番号>"。ゲームに色の名前が無いので「工場出荷色 N」と見本の色）。
// 仕上げの名前はゲームの言葉（目録の finishes の ja・en）。「工場出荷色の仕上げ」（factory）は工場出荷色を選んだときだけ選べる。
// 2 色目（ボディ 2）・リム・ブレーキの色も選べる（2026-12-09。目録の parts・part_rows・part_colors。欄の名前はゲームの言葉）。
// 既定の auto は、2 色目はボディに合わせる（工場出荷色の仕上げなら工場出荷色どおり）、リム・ブレーキは工場出荷のまま。
// 最初から純正のペイントが付いている車は、工場出荷色の仕上げのとき「純正のペイント」の入・切も選べる（2026-12-13）。

export const FACTORY_FINISH = 'factory';
// 元のペイント（ペイント付きで開いた車の、切り替える前のペイント）。色・仕上げとも同じ鍵。
export const ORIGINAL = 'original';
// 2 色目・リム・ブレーキの既定（Python の plain_paint.AUTO）
export const AUTO = 'auto';
export const PART_KEYS = Object.freeze(['secondary', 'wheel', 'caliper']);

function isFactoryColor(key) {
  return /^factory:\d{1,3}$/.test(String(key || ''));
}

// 色の名前（黒・赤・白は Viewer の言葉、工場出荷色は「工場出荷色 N」。N は選択番号 + 1）
export function plainPaintColorLabel(row, t) {
  if (row?.key === ORIGINAL) return t('plain_paint.color.original');
  if (isFactoryColor(row?.key)) {
    const number = Number(String(row.key).slice('factory:'.length)) + 1;
    return t('plain_paint.color.factory', {n: number});
  }
  return t(`plain_paint.color.${row?.key}`);
}

// 2 色目・リム・ブレーキの色の名前。auto は、2 色目で仕上げが工場出荷色の仕上げでないときは「ボディに合わせる」、
// ほかは「工場出荷色どおり」
export function plainPaintPartLabel(part, key, finish, t) {
  if (key !== AUTO) return t(`plain_paint.color.${key}`);
  return t(part === 'secondary' && finish !== FACTORY_FINISH ? 'plain_paint.part.auto_body' : 'plain_paint.part.auto_factory');
}

// 目録の 2 色目・リム・ブレーキを、今の言語の名前で作る。無い・形が合わなければ空（欄を出さない）
export function plainPaintPartChoices(info, language, t) {
  const rows = Array.isArray(info?.part_rows) ? info.part_rows.filter(row => PART_KEYS.includes(row?.key)) : [];
  const colors = Array.isArray(info?.part_colors)
    ? info.part_colors.filter(row => row && typeof row.key === 'string' && row.key) : [];
  const values = info?.parts && typeof info.parts === 'object' ? info.parts : {};
  if (!rows.length || !colors.some(row => row.key === AUTO)) return [];
  return rows.map(row => ({
    key: row.key,
    label: String((language === 'en' ? row.en : row.ja) || row.en || row.ja || row.key),
    value: colors.some(color => color.key === values[row.key]) ? values[row.key] : AUTO,
    colors: colors.map(color => ({key: color.key, hex: typeof color.hex === 'string' ? color.hex : '',
      label: plainPaintPartLabel(row.key, color.key, info.finish, t)})),
  }));
}

// 色を替えたときの仕上げ：元のペイントは仕上げも元のペイント。元のペイント・黒・赤・白から工場出荷色を選んだら工場出荷色の
// 仕上げ（既定）、元のペイントからほかの色を選んだら光沢。工場出荷色でない色に「工場出荷色の仕上げ」は使えないので光沢にする
export function plainPaintFinishFor(color, finish, previousColor = '') {
  if (color === ORIGINAL) return ORIGINAL;
  if (isFactoryColor(color) && !isFactoryColor(previousColor)) return FACTORY_FINISH;
  if (finish === ORIGINAL) return isFactoryColor(color) ? FACTORY_FINISH : 'gloss';
  return !isFactoryColor(color) && finish === FACTORY_FINISH ? 'gloss' : finish;
}

// 目録の plain_paint から、選べる物を今の言語の名前で作る。形が合わなければ null（欄を出さない）。
export function plainPaintChoices(info, language, t) {
  if (!info || typeof info !== 'object') return null;
  const colors = Array.isArray(info.colors)
    ? info.colors.filter(row => row && typeof row.key === 'string' && row.key) : [];
  const finishes = Array.isArray(info.finishes)
    ? info.finishes.filter(row => row && typeof row.key === 'string' && row.key) : [];
  if (!colors.some(row => row.key === info.color) || !finishes.some(row => row.key === info.finish)) return null;
  const factory = isFactoryColor(info.color);
  const original = info.color === ORIGINAL;
  return {
    color: info.color,
    finish: info.finish,
    colors: colors.map(row => ({key: row.key, hex: typeof row.hex === 'string' ? row.hex : '',
      ...(typeof row.second_hex === 'string' ? {second_hex: row.second_hex} : {}),
      label: plainPaintColorLabel(row, t)})),
    // 元のペイントのときは仕上げも「元のペイント」だけ。ほかのときは「元のペイント」の仕上げを出さない
    finishes: finishes.filter(row => (original ? row.key === ORIGINAL
      : row.key !== ORIGINAL && (factory || row.key !== FACTORY_FINISH))).map(row => ({
      key: row.key,
      label: String((language === 'en' ? row.en : row.ja) || row.en || row.ja || row.key),
    })),
    parts: plainPaintPartChoices(info, language, t),
    stock: plainPaintStockChoice(info),
  };
}

// 純正のペイントの入・切（2026-12-13）。最初から純正のペイントが付いている車（目録の stock_livery_available）で、
// 工場出荷色の仕上げのときだけ選べる（ほかの仕上げではゲームでも純正のペイントは出ない）。null なら欄を出さない。
export const STOCK_ON = 'on';
export const STOCK_OFF = 'off';
export function plainPaintStockChoice(info) {
  if (info?.stock_livery_available !== true || info.finish !== FACTORY_FINISH) return null;
  return info.stock_livery === STOCK_OFF ? STOCK_OFF : STOCK_ON;
}

function fillSelect(select, rows, value) {
  select.replaceChildren(...rows.map(row => {
    const option = document.createElement('option');
    option.value = row.key;
    option.textContent = row.hex && isFactoryColor(row.key)
      ? `${row.label}  ${row.hex}${row.second_hex ? ` / ${row.second_hex}` : ''}` : row.label;
    if (row.hex) option.style.setProperty('--plain-swatch', row.hex);
    return option;
  }));
  select.value = value;
}

// 欄を組み立てる。update(目録) で目録が変わるたびに、apply() で言語を変えたときに呼ぶ。
// hidden が真の画面（並べる窓）では欄を出さない。
// partFields は 2 色目・リム・ブレーキの欄（鍵 → {field: 欄の入れ物, label: 名前の要素, select: 選ぶ要素}）。
// beforeChange は開き直しを頼む直前に呼ぶ（視点を読み直しの控えに残す。2026-12-09）。
export function installPlainPaintMenu({panel, colorSelect, finishSelect, swatch, note, t, getLanguage,
  onStatus = () => {}, hidden = false, partFields = {}, beforeChange = () => {}, stockField = null}) {
  let info = null;
  let busy = false;
  const api = () => {
    try {
      return typeof window.pywebview?.api?.open_plain_paint === 'function' ? window.pywebview.api : null;
    } catch (_error) {
      return null;
    }
  };
  const showSwatch = () => {
    if (!swatch) return;
    const row = (info?.colors || []).find(item => item.key === colorSelect.value);
    swatch.style.background = row?.hex || 'transparent';
    swatch.hidden = !row?.hex;
  };
  const apply = () => {
    const choices = hidden ? null : plainPaintChoices(info, getLanguage(), t);
    panel.classList.toggle('hidden', !choices);
    if (!choices) {
      panel.open = false;
      return;
    }
    fillSelect(colorSelect, choices.colors, choices.color);
    fillSelect(finishSelect, choices.finishes, choices.finish);
    showSwatch();
    // 窓（pywebview）でないページ（撮影の Edge 等）では選べない
    const available = Boolean(api());
    colorSelect.disabled = busy || !available;
    finishSelect.disabled = busy || !available || choices.color === ORIGINAL;
    for (const key of PART_KEYS) {
      const part = choices.parts.find(row => row.key === key);
      const field = partFields[key];
      if (!field?.select) continue;
      field.field?.classList.toggle('hidden', !part);
      if (!part) continue;
      if (field.label) field.label.textContent = part.label;
      fillSelect(field.select, part.colors, part.value);
      // 元のペイントのときは選べない（先に色を選ぶ）
      field.select.disabled = busy || !available || choices.color === ORIGINAL;
    }
    // 純正のペイントの入・切（2026-12-13）
    if (stockField?.checkbox) {
      stockField.field?.classList.toggle('hidden', choices.stock === null);
      stockField.checkbox.checked = choices.stock !== STOCK_OFF;
      stockField.checkbox.disabled = busy || !available || choices.stock === null;
    }
    note.textContent = !available ? t('plain_paint.unavailable')
      : t(choices.color === ORIGINAL ? 'plain_paint.note_original' : 'plain_paint.note');
  };
  const partValues = () => Object.fromEntries(PART_KEYS.map(key => [key,
    partFields[key]?.select?.value || info?.parts?.[key] || AUTO]));
  const change = async () => {
    const target = api();
    if (!target || !info || busy) return;
    const color = colorSelect.value;
    const finish = plainPaintFinishFor(color, finishSelect.value, info.color);
    // 元のペイントへ戻すときは 2 色目・リム・ブレーキも既定
    const parts = color === ORIGINAL ? Object.fromEntries(PART_KEYS.map(key => [key, AUTO])) : partValues();
    // 純正のペイントの入・切は、欄を出しているときのチェックの値。ほかは今の値のまま
    const currentStock = info.stock_livery === STOCK_OFF ? STOCK_OFF : STOCK_ON;
    const stock = stockField?.checkbox && plainPaintStockChoice(info) !== null
      ? (stockField.checkbox.checked ? STOCK_ON : STOCK_OFF) : currentStock;
    if (color === info.color && finish === info.finish && stock === currentStock
        && PART_KEYS.every(key => parts[key] === (info.parts?.[key] || AUTO))) return;
    busy = true;
    apply();
    colorSelect.value = color;
    showSwatch();
    onStatus(t('plain_paint.changing'));
    let result = null;
    try {
      beforeChange();
    } catch (_error) {
      // 控えが残せなくても開き直しは頼む
    }
    try {
      result = await target.open_plain_paint(color, finish, getLanguage(), {...parts, stock_livery: stock});
    } catch (_error) {
      result = null;
    }
    busy = false;
    if (!result?.ok) {
      // 開けなかったときは元の色・仕上げに戻す
      apply();
      note.textContent = t('plain_paint.failed');
      return;
    }
    // 差し替えが届くと目録が変わり、update で新しい色・仕上げになる。それまでは選んだ値のまま
    info = {...info, color, finish, parts, stock_livery: stock};
    apply();
  };
  colorSelect.addEventListener('change', () => { void change(); });
  finishSelect.addEventListener('change', () => { void change(); });
  for (const key of PART_KEYS) partFields[key]?.select?.addEventListener('change', () => { void change(); });
  stockField?.checkbox?.addEventListener('change', () => { void change(); });
  for (const name of ['pywebviewready']) {
    window.addEventListener(name, apply);
    document.addEventListener(name, apply);
  }
  return {
    update(manifest) {
      info = manifest?.plain_paint && typeof manifest.plain_paint === 'object' ? manifest.plain_paint : null;
      apply();
    },
    apply,
  };
}
