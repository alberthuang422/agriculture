#!/usr/bin/env node
// 外盘合约体检：核对 config 里写死的交割月是否仍是当前主力（持仓量最大）
// 用法：node scripts/agri_heatmap/check_contracts.mjs
//
// 为什么需要它：外盘合约写死了交割月，换月后若不更新，就会拿旧合约报价，
// 表现为「某个品种成交量为 0 / 持仓量异常小 / 价格与市场明显不符」。

import { execFile } from 'node:child_process';
import { SYMBOLS } from './config.mjs';

const PROXIES = (process.env.TV_PROXY || 'http://127.0.0.1:7890,http://127.0.0.1:7891,http://127.0.0.1:10809')
  .split(',').map(s => s.trim()).filter(Boolean);

function tvScan(body) {
  const args = ['-s', '--max-time', '25', '-X', 'POST',
    'https://scanner.tradingview.com/futures/scan',
    '-H', 'Content-Type: application/json',
    '-H', 'User-Agent: Mozilla/5.0 Chrome/120.0',
    '-H', 'Referer: https://www.tradingview.com/',
    '--data-binary', JSON.stringify(body)];

  const attempt = (proxy) => new Promise((resolve, reject) => {
    const a = proxy ? ['-x', proxy, ...args] : args;
    execFile('curl', a, { timeout: 30000, maxBuffer: 8 << 20 }, (err, stdout) => {
      if (err) return reject(err);
      if (!stdout || !stdout.trim().startsWith('{')) return reject(new Error('empty'));
      try { resolve(JSON.parse(stdout)); } catch (e) { reject(e); }
    });
  });

  return (async () => {
    for (const p of [...PROXIES, null]) {
      try { const r = await attempt(p); if (r && r.data) return r; } catch (e) { /* next */ }
    }
    throw new Error('TradingView 不可达，检查 TV_PROXY');
  })();
}

const tvSymbols = SYMBOLS.filter(s => s.src === 'tv');
const names = tvSymbols.map(s => s.code.split(':')[1].replace(/!/g, '\\!'));

// 1) 取配置里的合约当前状态
const cur = await tvScan({
  filter: [{ left: 'name', operation: 'match', right: '^(' + names.join('|') + ')$' }],
  options: { lang: 'en' }, markets: ['futures'],
  columns: ['name', 'close', 'change', 'change_abs', 'volume', 'open_interest', 'description'],
  range: [0, 120],
});
const curMap = {};
for (const r of cur.data || []) curMap[r.s] = r.d;

// 2) 按「交易所 + 品种前缀」逐个查该品种的所有月份，取 OI 最大者
//    ⚠ 不能一次性按 OI 取前 N 个全市场合约：稻谷/燕麦/橙汁/育肥牛 持仓仅几千张，
//    排不进前 950，会显示「—」而实际上是「没检查」，曾因此漏检。
const best = {};
const byKey = {};
for (const s of tvSymbols) {
  const [ex, nm] = s.code.split(':', 2);
  const pfx = /^([A-Z]+)[A-Z][0-9]{4}$/.exec(nm)?.[1];
  if (pfx) (byKey[ex + ':' + pfx] ||= []).push(s.code);
}

for (const key of Object.keys(byKey)) {
  const [ex, pfx] = key.split(':');
  let r;
  try {
    r = await tvScan({
      filter: [
        { left: 'name', operation: 'match', right: `^${pfx}[A-Z][0-9]{4}$` },
        { left: 'open_interest', operation: 'greater', right: 0 },
      ],
      options: { lang: 'en' }, markets: ['futures'],
      columns: ['name', 'close', 'change', 'change_abs', 'volume', 'open_interest'],
      sort: { sortBy: 'open_interest', sortOrder: 'desc' },
      range: [0, 40],
    });
  } catch { continue; }
  for (const row of r.data || []) {
    if (!row.s.startsWith(ex + ':')) continue;   // 只认同交易所，防跨所同名
    const oi = row.d[5] || 0;
    if (!best[key] || oi > (best[key].oi || 0)) {
      best[key] = { sym: row.s, oi, close: row.d[1], chg: row.d[2], vol: row.d[4] };
    }
  }
}

console.log('外盘合约体检  ' + new Date().toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }));
console.log('='.repeat(104));
console.log(pad('品种', 12) + pad('配置合约', 20) + pad('价格', 10) + pad('涨跌', 9)
  + pad('主力合约', 20) + pad('价格', 10) + pad('涨跌', 9) + '结论');
console.log('-'.repeat(104));

let issues = 0;
for (const s of tvSymbols) {
  const [ex, nm] = s.code.split(':', 2);
  const pfx = /^([A-Z]+)[A-Z][0-9]{4}$/.exec(nm)?.[1];
  const c = curMap[s.code];
  const b = best[ex + ':' + pfx];
  const pct = v => (v === null || v === undefined) ? '—' : (v > 0 ? '+' : '') + v.toFixed(2) + '%';

  let verdict = 'OK';
  if (!c) {
    verdict = '⚠ 配置合约取不到价';
    issues++;
  } else if (!b) {
    verdict = '⚠ 查不到该品种其他月份，未体检';
    issues++;
  } else if (b.sym !== s.code) {
    const ratio = (b.oi || 0) / Math.max(c[5] || 1, 1);
    if (ratio > 1.6) {
      verdict = '⚠ 主力已换月 → ' + b.sym;
      issues++;
    } else {
      verdict = 'OK（' + b.sym + ' 稍多）';
    }
  }

  console.log(pad(s.name + '(' + s.id + ')', 12) + pad(s.code, 20)
    + pad(c ? String(c[1]) : '—', 10) + pad(c ? pct(c[2]) : '—', 9)
    + pad(b ? b.sym : '—', 20) + pad(b ? String(b.close) : '—', 10) + pad(b ? pct(b.chg) : '—', 9)
    + verdict);
}
console.log('-'.repeat(104));
console.log(issues ? '需处理 ' + issues + ' 项，请更新 config.mjs 中对应的 code 字段' : '全部合约均为主力，无需处理');

function pad(s, n) {
  s = String(s);
  // 中文按 2 个显示宽度计
  let w = 0;
  for (const ch of s) w += /[\u4e00-\u9fa5]/.test(ch) ? 2 : 1;
  return s + ' '.repeat(Math.max(n - w, 0));
}
