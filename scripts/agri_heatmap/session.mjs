// 交易时段判定：判断某品种「现在是交易中 / 已收盘」
//
// 设计目标（用户 2026-12-15 需求）：
//   1. 每个方框左下角标注「是否收盘」；
//   2. 国内期货**不需要夜盘数据** —— 夜盘时段一律视为「已收盘」，
//      价格与涨跌都冻结在**当日日盘收盘价**（不是夜盘价，也不是昨收）。
//   3. 按各品种真实交易时段判断，不能整体粗略按 15:00 一刀切
//      （午休 11:30-13:30 也算已收盘）。
//
// ⚠ 时间基准：服务器可能不在北京时间，所有判断**一律换算成北京时间（UTC+8）再比**，
//   不依赖系统时区。北京时间无夏令时，直接 +8h 即可。
// ⚠ 节假日：这里只处理「工作日 + 时段」，不含法定节假日与临时休市。
//   节假日会误判为「交易中」——但此时行情源本身不更新，价格不动，危害有限。
//   若需精确，需引入交易日历（以后可加）

// ---------- 北京时间 ----------
const BJ_OFFSET_MIN = 8 * 60;
function bjParts(d = new Date()) {
  const t = new Date(d.getTime() + (BJ_OFFSET_MIN + d.getTimezoneOffset()) * 60000);
  return {
    y: t.getFullYear(), mo: t.getMonth() + 1, d: t.getDate(),
    hh: t.getHours(), mm: t.getMinutes(),
    dow: t.getDay(),                    // 0=周日 6=周六
    min: t.getHours() * 60 + t.getMinutes(),
  };
}
const isWeekend = (p) => p.dow === 0 || p.dow === 6;

// ---------- 国内：日盘时段（仅日盘，夜盘一律不算交易中）----------
// 郑商所/大商所/上期所 日盘基本一致：09:00-10:15、10:30-11:30、13:30-15:00
// 国债等金融期货不同，但本表只有商品，无需区分。
// 少数品种（如鸡蛋/生猪/粳米）无夜盘但日盘相同，故日盘时段可共用。
const CN_DAY = [
  [9 * 60, 10 * 60 + 15],
  [10 * 60 + 30, 11 * 60 + 30],
  [13 * 60 + 30, 15 * 60],
];

// 个别国内品种日盘结束更早/更晚（按需扩展；当前全部为标准时段）
const CN_DAY_OVERRIDE = {
  // 例：'XX': [[9*60, 11*60+30], [13*60+30, 15*60]],
};

function inRanges(min, ranges) {
  return ranges.some(([a, b]) => min >= a && min < b);
}

/** 国内品种是否在日盘交易中（夜盘不算） */
export function cnDayOpen(p = bjParts()) {
  if (isWeekend(p)) return false;
  return inRanges(p.min, CN_DAY);
}

/** 下一个日盘开盘的说明文本 */
function nextCnDayText(p) {
  if (isWeekend(p)) return '下一交易日 09:00';
  if (p.min < 9 * 60) return '09:00 开盘';
  if (p.min >= 15 * 60) return '下一交易日 09:00';
  return '13:30 复盘';           // 午休
}

// ---------- 外盘：CBOT / CME / ICE ----------
// 用美中时间（Central）判断。美中有夏令时：3月第二个周日 - 11月第一个周日。
// 这里用「美东规则近似」计算 CDT/CST 偏移，再转成分钟窗口比较。
//   日盘（pit/floor 电子盘实质连续）：谷物 08:30-14:20 CT，畜产 08:30-13:05 CT，
//   软商品（ICE）08:00/09:00 开、13:30/14:00 收，整体按 08:30-13:20 CT 近似，
//   其余时段（含隔夜电子盘）视为「非主力时段」。
// ⚠ 这里的判定用于**界面标记**，不改变价格来源：外盘价格始终是 TV 的最新成交价。

function usCentralOffsetHours(date) {
  // 返回该时刻美中相对 UTC 的偏移（小时，负数）。CDT=-5，CST=-6
  const y = date.getUTCFullYear();
  // 3月第二个周日 02:00 本地 → 07:00/08:00 UTC
  const march = new Date(Date.UTC(y, 2, 1));
  const firstSunMar = 1 + ((7 - march.getUTCDay()) % 7);
  const dstStart = Date.UTC(y, 2, firstSunMar + 7, 8);      // 第二个周日 08:00 UTC
  // 11月第一个周日 02:00 本地 → 07:00/06:00 UTC
  const nov = new Date(Date.UTC(y, 10, 1));
  const firstSunNov = 1 + ((7 - nov.getUTCDay()) % 7);
  const dstEnd = Date.UTC(y, 10, firstSunNov, 7);
  const t = date.getTime();
  return (t >= dstStart && t < dstEnd) ? -5 : -6;
}

function ctParts(d = new Date()) {
  const off = usCentralOffsetHours(d);
  const t = new Date(d.getTime() + off * 3600000);
  return { dow: t.getUTCDay(), min: t.getUTCHours() * 60 + t.getUTCMinutes() };
}

// 各交易所主力时段（美中时间，分钟）
const CT_SESSIONS = {
  CBOT: [[8 * 60 + 30, 14 * 60 + 20]],
  CME: [[8 * 60 + 30, 13 * 60 + 5]],
  ICE: [[8 * 60, 13 * 60 + 30]],
};

/** 外盘是否在该交易所主力时段内 */
export function usOpen(ex, d = new Date()) {
  const p = ctParts(d);
  if (p.dow === 0 || p.dow === 6) return false;   // 周末
  const key = ex === 'ICE EU' ? 'ICE' : ex;
  const r = CT_SESSIONS[key];
  if (!r) return false;
  return inRanges(p.min, r);
}

// ---------- 统一入口 ----------
/**
 * @param {{src:'sina'|'tv', ex:string}} sym 品种配置
 * @param {Date} now
 * @returns {{closed:boolean, reason:string, label:string}}
 *   closed=true 表示「已收盘」，label 是给界面显示的短文本
 */
export function sessionState(sym, now = new Date()) {
  if (sym.src === 'sina') {
    const p = bjParts(now);
    const open = cnDayOpen(p);
    if (open) return { closed: false, reason: 'day', label: '盘中' };
    // 收盘：区分「午休」与「收盘」，其余归为收盘
    if (!isWeekend(p) && p.min >= 11 * 60 + 30 && p.min < 13 * 60 + 30) {
      return { closed: true, reason: 'lunch', label: '午休' };
    }
    return { closed: true, reason: 'closed', label: '已收盘' };
  }
  // 外盘
  const open = usOpen(sym.ex, now);
  return open
    ? { closed: false, reason: 'day', label: '盘中' }
    : { closed: true, reason: 'closed', label: '已收盘' };
}

export const _internal = { bjParts, ctParts, nextCnDayText, CN_DAY, CT_SESSIONS };
