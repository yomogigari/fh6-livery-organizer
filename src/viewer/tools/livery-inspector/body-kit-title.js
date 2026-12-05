// ペイントの題名に書かれたボディキットを選ぶ（2026-12-03）。
// ペイントのデータはボディキットを持たないが、ワイドボディ用のペイントは題名に「(Rocket Bunny)」「RB」「WB」等と書かれる
// ことが多い。製造元の名前（ゲームの文字列）・その略・ワイドの言葉の順に見て、1 つに決まるときだけ選ぶ。
// ワイドの言葉だけでキットが 2 つ以上あるときは、車輪が標準より外へ広がるキットが 1 つだけなら、それを選ぶ（2026-12-04）。
// 「No widebody」「LB非対応」のように使わないと書いてある題名や、決められない題名は選ばない。

const SHORT_NAMES = Object.freeze({'rocket bunny': ['RB'], 'liberty walk': ['LB', 'LBWK']});
const EDGE = '[A-Za-z0-9]';
const WIDE = new RegExp(`(?<!${EDGE})(?:wb|wide[ -]?body)(?!${EDGE})|ワイドボディ`, 'i');
const REFUSED = new RegExp(`(?<!${EDGE})(?:no|not|without)[ -]+(?:for +)?(?:wb|lb|rb|wide|body ?kit)|非対応`, 'i');

const escaped = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// wheelSpread(キット) は、車輪が標準の車体より外へ出る量（m）。分からなければ 0
export function bodyKitForTitle(title, variants, wheelSpread = () => 0) {
  const text = String(title || '');
  if (!text || REFUSED.test(text)) return null;
  // 製造元が分かるキット（ゲームで買える車体）だけを対象にする
  const kits = (Array.isArray(variants) ? variants : []).filter(item => item?.variant_hint !== 'stock' && item?.manufacturer?.en);
  const matching = test => kits.filter(item => test(String(item.manufacturer.en)));
  const full = matching(maker => maker !== 'Forza Horizon 6'
    && new RegExp(`(?<!${EDGE})${escaped(maker).replace(/[ -]+/g, '[ _-]?')}(?!${EDGE})`, 'i').test(text));
  if (full.length) return full.length === 1 ? full[0] : null;
  const short = matching(maker => (SHORT_NAMES[maker.toLowerCase()] || [])
    .some(name => new RegExp(`(?<!${EDGE})${name}(?!${EDGE})`).test(text)));
  if (short.length) return short.length === 1 ? short[0] : null;
  if (!WIDE.test(text)) return null;
  if (kits.length === 1) return kits[0];
  const wide = (Array.isArray(variants) ? variants : []).filter(item => item?.variant_hint !== 'stock' && wheelSpread(item) > 0.01);
  return wide.length === 1 ? wide[0] : null;
}
