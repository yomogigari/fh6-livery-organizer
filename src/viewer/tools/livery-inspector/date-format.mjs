/**
 * 人に見せる日付・日時の形（2026-12-09）。3D の画面・バイナルグループの画面・設定画面で、この 1 か所を使う。
 * - 日本語（ja）：日付 YYYY/MM/DD、日時 YYYY/MM/DD HH:MM
 * - 英語（ja 以外）：日付 DD/MM/YYYY、日時 DD/MM/YYYY HH:MM
 * 秒・タイムゾーン（JST など）は、元にある所・呼び出しで頼まれた所だけ付ける。
 * ログ・JSON・ファイル名の日時と、Organizer から届く値（アップロード日の DD/MM/YYYY）は変えない。表示のときにここで書き直す。
 * 設定画面は import できないので、viewer_gui が最後の export の行だけを外して埋め込む（同じ中身を使う）。
 */

/** 日付の並び。日本語は 'ymd'、ほかは 'dmy'。 */
function dateOrder(language) {
  return language === 'ja' ? 'ymd' : 'dmy';
}

function joinDisplayDate(year, month, day, language) {
  const pad = (value, width) => String(value).padStart(width, '0');
  return dateOrder(language) === 'dmy'
    ? `${pad(day, 2)}/${pad(month, 2)}/${pad(year, 4)}`
    : `${pad(year, 4)}/${pad(month, 2)}/${pad(day, 2)}`;
}

// Date の年・月・日・時・分・秒。timeZone（例 'Asia/Tokyo'）が無ければ、この PC の時刻
function dateParts(date, timeZone) {
  if (!timeZone) {
    return {year: date.getFullYear(), month: date.getMonth() + 1, day: date.getDate(),
      hour: date.getHours(), minute: date.getMinutes(), second: date.getSeconds()};
  }
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(date);
  const byType = Object.fromEntries(parts.map(part => [part.type, Number(part.value)]));
  return {year: byType.year, month: byType.month, day: byType.day,
    hour: byType.hour, minute: byType.minute, second: byType.second};
}

/** 日付（Date）を言語の形にします。読めない Date は空の文字。options.timeZone で時間帯を決められます。 */
function formatDisplayDate(date, language, options = {}) {
  if (!(date instanceof Date) || !Number.isFinite(date.valueOf())) return '';
  const part = dateParts(date, options.timeZone);
  return joinDisplayDate(part.year, part.month, part.day, language);
}

/** 日時（Date）を言語の形にします。options = {seconds, zone（後ろに付ける文字。例 'JST'）, timeZone（例 'Asia/Tokyo'）}。 */
function formatDisplayDateTime(date, language, options = {}) {
  if (!(date instanceof Date) || !Number.isFinite(date.valueOf())) return '';
  const part = dateParts(date, options.timeZone);
  const pad = value => String(value).padStart(2, '0');
  let text = `${joinDisplayDate(part.year, part.month, part.day, language)} ${pad(part.hour)}:${pad(part.minute)}`;
  if (options.seconds) text += `:${pad(part.second)}`;
  return options.zone ? `${text} ${options.zone}` : text;
}

const DATE_TIME_TAIL = String.raw`(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:\s*([A-Z]{2,5}))?)?$`;
const YEAR_FIRST = new RegExp(String.raw`^(\d{4})[-/](\d{2})[-/](\d{2})` + DATE_TIME_TAIL);
const DAY_FIRST = new RegExp(String.raw`^(\d{2})/(\d{2})/(\d{4})` + DATE_TIME_TAIL);

/**
 * 日付・日時の文字（2026-11-01、01/11/2026（FH6 と Organizer の形）、2026-12-08 23:38 JST など）を言語の形に書き直します。
 * 元にある秒・タイムゾーンは残します。読めない文字は、そのまま返します。
 */
function formatDisplayDateText(value, language) {
  const raw = String(value ?? '');
  const text = raw.trim();
  let year, month, day;
  let match = YEAR_FIRST.exec(text);
  if (match) {
    [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])];
  } else if ((match = DAY_FIRST.exec(text))) {
    [day, month, year] = [Number(match[1]), Number(match[2]), Number(match[3])];
  } else {
    return raw;
  }
  const check = new Date(Date.UTC(year, month - 1, day));
  if (check.getUTCFullYear() !== year || check.getUTCMonth() !== month - 1 || check.getUTCDate() !== day) return raw;
  let result = joinDisplayDate(year, month, day, language);
  if (match[4] !== undefined) {
    if (Number(match[4]) > 23 || Number(match[5]) > 59 || (match[6] !== undefined && Number(match[6]) > 59)) return raw;
    result += ` ${match[4]}:${match[5]}` + (match[6] !== undefined ? `:${match[6]}` : '');
    if (match[7]) result += ` ${match[7]}`;
  }
  return result;
}

export {dateOrder, formatDisplayDate, formatDisplayDateTime, formatDisplayDateText};
