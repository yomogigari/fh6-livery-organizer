// バイナルグループのページの言葉（日本語・英語）。3D の Viewer のページの i18n.js と同じ使い方。
import ja from './locales/ja.js';
import en from './locales/en.js';

const dictionaries = {ja, en};
const requested = new URLSearchParams(window.location.search).get('lang');
let language = requested && dictionaries[requested]
  ? requested
  : ((navigator.language || '').toLowerCase().startsWith('ja') ? 'ja' : 'en');

export function getLanguage() {
  return language;
}

export function setLanguage(value) {
  if (!dictionaries[value]) return;
  language = value;
  const url = new URL(window.location.href);
  url.searchParams.set('lang', value);
  window.history.replaceState(null, '', url.toString());
}

export function hasText(key) {
  return (dictionaries[language] || dictionaries.ja)[key] !== undefined || dictionaries.en[key] !== undefined;
}

export function t(key, values = {}) {
  const dictionary = dictionaries[language] || dictionaries.ja;
  let value = dictionary[key] ?? dictionaries.en[key] ?? key;
  for (const [name, replacement] of Object.entries(values)) {
    value = value.replaceAll(`{${name}}`, String(replacement));
  }
  return value;
}

export function applyTranslations(root = document) {
  document.documentElement.lang = language;
  root.querySelectorAll('[data-i18n]').forEach(element => { element.textContent = t(element.dataset.i18n); });
  root.querySelectorAll('[data-i18n-title]').forEach(element => { element.title = t(element.dataset.i18nTitle); });
  root.querySelectorAll('[data-i18n-placeholder]').forEach(element => { element.placeholder = t(element.dataset.i18nPlaceholder); });
  root.querySelectorAll('[data-i18n-aria-label]').forEach(element => {
    element.setAttribute('aria-label', t(element.dataset.i18nAriaLabel));
  });
  document.title = t('app.title');
}
