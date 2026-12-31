// 作成者のリンク（X・Bluesky・そのほかのページ）のアイコン。ペイントを選ぶ画面と、バイナルグループの一覧が使う。
// 登録は Organizer の「作成者のリンク」で行い、creator_sns.py が読む。data は {links: {作成者名: {service, handle}}, groups: [同じ人の名前]}
const CREATOR_SNS_ICONS = {
  x: 'M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z',
  bluesky: 'M12 10.8c-1.087-2.114-4.046-6.053-6.798-7.995C2.566.944 1.561 1.266.902 1.565.139 1.908 0 3.08 0 3.768c0 .69.378 5.65.624 6.479.815 2.736 3.713 3.66 6.383 3.364-3.912.58-7.387 2.005-2.83 7.078 5.013 5.19 6.87-1.113 7.823-4.308.953 3.195 2.05 9.271 7.733 4.308 4.267-4.308 1.172-6.498-2.74-7.078 2.67.297 5.568-.628 6.383-3.364.246-.828.624-5.79.624-6.478 0-.69-.139-1.861-.902-2.206-.659-.298-1.664-.62-4.3 1.24C16.046 4.748 13.087 8.687 12 10.8Z',
  link: 'M11 6.5H6.5a5.5 5.5 0 0 0 0 11H11V15H6.5a3 3 0 0 1 0-6H11zM13 6.5h4.5a5.5 5.5 0 0 1 0 11H13V15h4.5a3 3 0 0 0 0-6H13zM7.5 10.8h9v2.4h-9z',
};

function creatorSnsLink(data, name) {
  const names = [name, ...(data?.groups?.find(group => group.includes(name)) || [])];
  const found = names.find(other => Object.hasOwn(data?.links || {}, other));
  return found === undefined ? null : data.links[found];
}

// 登録が無ければ null。ボタンの中（一覧のカード）に入れるときは tag を 'span' にする（ボタンの中にボタンは置けない）
function creatorSnsNode(data, name, open, tag = 'button') {
  const link = name ? creatorSnsLink(data, name) : null;
  if (!link || !Object.hasOwn(CREATOR_SNS_ICONS, link.service)) return null;
  const node = document.createElement(tag);
  if (tag === 'button') node.type = 'button';
  else node.tabIndex = 0;
  node.className = 'creator-sns ' + link.service;
  node.setAttribute('role', 'link');
  node.title = [{x: 'X', bluesky: 'Bluesky'}[link.service], link.handle].filter(Boolean).join('  ');
  node.setAttribute('aria-label', node.title);
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', CREATOR_SNS_ICONS[link.service]);
  svg.append(path);
  node.append(svg);
  const act = event => { event.preventDefault(); event.stopPropagation(); open(name, link); };
  node.addEventListener('click', act);
  if (tag !== 'button') node.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') act(event); });
  return node;
}

export {creatorSnsNode};
