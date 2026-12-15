// 夜盘/收盘取价决策断言
// 直接 import dailyk.mjs 的线上纯函数（resolveCn / nightTrading / pickSettled），
// 测的就是 server 跑的同一份代码。改动取价逻辑后必跑：
//   node scripts/agri_heatmap/_nightlogic_test.mjs
import { resolveCn, nightTrading, pickSettled } from './dailyk.mjs';

// 构造样本（12-15 = 周二）
const K_1214 = [
  { date: '2026-12-11', close: 5152, settle: 5166, prevSettle: 5158 },
  { date: '2026-12-14', close: 5208, settle: 5203, prevSettle: 5166 },
];
const K_1215 = K_1214.concat([
  { date: '2026-12-15', close: 5212, settle: 5205, prevSettle: 5203 },
]);
// 脏样本：夜盘被并进「今天」根（凌晨可能见到），date==ymd 且 hh<15 → 必须拒绝
const K_DIRTY = [
  { date: '2026-12-15', close: 5240, settle: 5238, prevSettle: 5203 },
];

const Q_AM  = { last: 5175, prev: 5203, date: '2026-12-15' };  // 午休值（=上午收盘）
const Q_DAY = { last: 5190, prev: 5203, date: '2026-12-15' };  // 日盘中
const Q_NG  = { last: 5230, prev: 5203, date: '2026-12-15' };  // 夜盘中（污染值）
const FB    = { date: '2026-12-15', close: 5208, prevSettle: 5203 };  // hqClose 快照

const cases = [
  { name: '日盘 10:00（日K只有昨日根）→ 实时',
    inp: { bars: K_1214, q: Q_DAY, ymd: '2026-12-15', hh: 10, dow: 2 },
    exp: { from: 'hq', price: 5190 } },
  { name: '午休 13:00 → hq（f[8]天然=上午收盘）',
    inp: { bars: K_1214, q: Q_AM, ymd: '2026-12-15', hh: 13, dow: 2 },
    exp: { from: 'hq', price: 5175 } },
  { name: '收盘后 15:30 当日K已生成 → 冻结 5212',
    inp: { bars: K_1215, q: Q_DAY, ymd: '2026-12-15', hh: 15, dow: 2 },
    exp: { from: 'kline', price: 5212 } },
  { name: '收盘后 15:30 当日K未生成 → hq（仍=日盘收盘）',
    inp: { bars: K_1214, q: Q_DAY, ymd: '2026-12-15', hh: 15, dow: 2 },
    exp: { from: 'hq', price: 5190 } },
  { name: '间隙 18:00 当日K未生成 → hq',
    inp: { bars: K_1214, q: Q_DAY, ymd: '2026-12-15', hh: 18, dow: 2 },
    exp: { from: 'hq', price: 5190 } },
  { name: '★夜盘 22:00 当日K已生成 → 冻结，绝不用夜盘价',
    inp: { bars: K_1215, q: Q_NG, ymd: '2026-12-15', hh: 22, dow: 2 },
    exp: { from: 'kline', price: 5212 } },
  { name: '★夜盘 22:00 当日K未生成但有快照 → 用快照',
    inp: { bars: K_1214, q: Q_NG, ymd: '2026-12-15', hh: 22, dow: 2, fallback: FB },
    exp: { from: 'hqclose', price: 5208 } },
  { name: '★夜盘 22:00 K与快照都没有 → blocked',
    inp: { bars: K_1214, q: Q_NG, ymd: '2026-12-15', hh: 22, dow: 2 },
    exp: { from: 'blocked' } },
  { name: '凌晨 01:00（12-16）有12-15终值根 → 冻结',
    inp: { bars: K_1215, q: Q_NG, ymd: '2026-12-16', hh: 1, dow: 3 },
    exp: { from: 'kline', price: 5212 } },
  { name: '凌晨 01:00 只有脏当日根 → 拒绝，退快照',
    inp: { bars: K_DIRTY, q: Q_NG, ymd: '2026-12-15', hh: 1, dow: 2, fallback: FB },
    exp: { from: 'hqclose', price: 5208 } },
  { name: '凌晨 01:00 脏根+无快照 → blocked',
    inp: { bars: K_DIRTY, q: Q_NG, ymd: '2026-12-15', hh: 1, dow: 2 },
    exp: { from: 'blocked' } },
  { name: '周六 12:00 → hq（停在周五收盘，非夜盘窗口）',
    inp: { bars: null, q: Q_DAY, ymd: '2026-12-12', hh: 12, dow: 6 },
    exp: { from: 'hq', price: 5190 } },
  { name: '周日 03:00（周六晚无夜盘）→ hq',
    inp: { bars: null, q: Q_DAY, ymd: '2026-12-13', hh: 3, dow: 0 },
    exp: { from: 'hq', price: 5190 } },
  { name: '周五晚 22:00 无夜盘 → 非污染区（bars 已含当日根，取之）',
    inp: { bars: K_1215, q: Q_NG, ymd: '2026-12-15', hh: 22, dow: 5 },
    exp: { from: 'kline', price: 5212 } },
];

let pass = 0, fail = 0;
function check(ok, name, extra) {
  ok ? pass++ : fail++;
  console.log((ok ? ' PASS ' : ' FAIL ') + name + (ok && extra ? '   → ' + extra : ''));
  if (!ok && extra) console.log('       ' + extra);
}

console.log('夜盘/收盘取价决策断言（直接测线上 resolveCn）\n' + '='.repeat(78));
for (const c of cases) {
  const r = resolveCn(c.inp);
  const got = (r.from === 'kline' || r.from === 'hqclose')
    ? { from: r.from, price: r.rec.close }
    : r.from === 'hq' ? { from: 'hq', price: r.q.last } : { from: r.from };
  const ok = got.from === c.exp.from
    && (c.exp.price === undefined || Math.abs(got.price - c.exp.price) < 1e-9);
  check(ok, c.name, JSON.stringify(got));
}

console.log('-'.repeat(78));
console.log('nightTrading 边界：');
const nt = [
  [[22, 0], true,  '周日晚（周一前夜，有夜盘）'],
  [[22, 2], true,  '周二晚'],
  [[22, 4], true,  '周四晚（周五前夜）'],
  [[22, 5], false, '周五晚（休市）'],
  [[22, 6], false, '周六晚（休市）'],
  [[1, 1],  true,  '周一凌晨（周日夜盘尾巴）'],
  [[1, 3],  true,  '周三凌晨'],
  [[3, 0],  false, '周日凌晨（周六晚无夜盘）'],
  [[10, 2], false, '周二上午'],
  [[19, 4], false, '周四19点（夜盘未开）'],
];
for (const [[hh, dow], exp, desc] of nt) {
  const got = nightTrading(hh, dow);
  check(got === exp, desc, 'nightTrading=' + got);
}

console.log('-'.repeat(78));
console.log('pickSettled 边界：');
const ps1 = pickSettled(K_1215, '2026-12-15', 13);
check(!!ps1 && ps1.date === '2026-12-14', '13点拒绝当日未终结根，回退昨日', 'date=' + (ps1 && ps1.date));
const ps2 = pickSettled(K_1215, '2026-12-15', 15);
check(!!ps2 && ps2.date === '2026-12-15', '15点接受当日终值根', 'date=' + (ps2 && ps2.date));
const ps3 = pickSettled(K_1214, '2026-12-15', 22);
check(!!ps3 && ps3.date === '2026-12-14', '无当日根时取最近终结根', 'date=' + (ps3 && ps3.date));
const ps4 = pickSettled([], '2026-12-15', 22);
check(ps4 === null, '空数组返回 null');

console.log('='.repeat(78));
console.log('通过 ' + pass + ' / ' + (pass + fail));
if (fail) process.exitCode = 1;
