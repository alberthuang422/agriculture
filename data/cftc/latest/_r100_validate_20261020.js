// 报告100 更新后验证 (2026-10-20)
// 用法: node _r100_validate_20261020.js
const fs = require('fs');
const path = 'C:/Users/Administrator/Desktop/农业/reports/100_CFTC/cftc持仓.html';
const html = fs.readFileSync(path, 'utf8');
let fail = 0;
function chk(name, ok, extra) {
  console.log((ok ? 'PASS' : 'FAIL') + ' ' + name + (extra ? ' | ' + extra : ''));
  if (!ok) fail++;
}

// 1. 提取内联 script 做语法检查
const m = html.match(/<script>([\s\S]*?)<\/script>/);
chk('inline script found', !!m);
if (m) fs.writeFileSync('C:/Users/Administrator/Desktop/农业/data/cftc/latest/_r100_inline_20261020.js', m[1]);

// 2. DATA 数组解析
const lines = html.split(/\r?\n/);
function getSeries(name) {
  const ln = lines.find(l => l.startsWith('var ' + name + ' ='));
  if (!ln) return null;
  return JSON.parse(ln.slice(ln.indexOf('=') + 1).replace(/;\s*$/, '')).series;
}
const EXP_N = { DATA_SUGAR: 774, DATA_COTTON: 929, DATA_ZW: 525, DATA_ZC: 525,
  DATA_ZS: 525, DATA_ZM: 525, DATA_KC: 1936, DATA_CC: 1936 };
const lastSb = { date: '2026-10-20', close: 20.52, nc_net: 228816, nc_l: 422027, nc_s: 193211, oi: 1210639 };
const lastCt = { date: '2026-10-20', close: 80.34, nc_net: 94521, nc_l: 126625, nc_s: 32104, oi: 401293 };
for (const [name, n] of Object.entries(EXP_N)) {
  const s = getSeries(name);
  if (!s) { chk(name + ' exists', false); continue; }
  chk(name + ' count=' + n, s.length === n, 'got ' + s.length);
  const last = s[s.length - 1];
  const exp = name === 'DATA_SUGAR' ? lastSb : name === 'DATA_COTTON' ? lastCt : null;
  if (exp) {
    chk(name + ' last entry', last.date === exp.date && last.close === exp.close &&
      last.nc_net === exp.nc_net && last.nc_l === exp.nc_l && last.nc_s === exp.nc_s &&
      last.oi === exp.oi, JSON.stringify(last));
  } else {
    chk(name + ' last date=2026-10-20 close=null', last.date === '2026-10-20' && last.close === null,
      JSON.stringify(last));
    chk(name + ' nc_net=nc_l-nc_s', last.nc_net === last.nc_l - last.nc_s);
  }
  // 日期单调递增且无重复
  let mono = true;
  for (let i = 1; i < s.length; i++) if (s[i].date <= s[i-1].date) { mono = false; break; }
  chk(name + ' dates strictly increasing', mono);
}

// 3. COT_SNAP 一致性
const snapSeg = html.slice(html.indexOf('var COT_SNAP = {'), html.indexOf('function renderCotTable'));
function parseBlock(key) {
  const i = snapSeg.indexOf(key + ':');
  const j = snapSeg.indexOf('\n', i);
  let ln = snapSeg.slice(i, j).trim();
  // 跨行块(sb/ct): 找到块尾
  if (ln.includes('date:') && !ln.endsWith('},') && !ln.endsWith('}')) {
    const k = snapSeg.indexOf('},', i);
    ln = snapSeg.slice(i, k + 1);
  }
  return ln;
}
// 简单解析: 用正则抓字段
function grab(re) { const mm = snapSeg.match(re); return mm; }
function valsOf(key, n) {
  const i = snapSeg.indexOf(key + ':');
  const seg = snapSeg.slice(i, i + 700);
  const vm = seg.match(/vals:\s*(\[[^\]]*\])/) || seg.match(/"vals":\[([^\]]*)\]/);
  const cm = seg.match(/chg:\s*(\[[^\]]*\])/) || seg.match(/"chg":\[([^\]]*)\]/);
  return { vals: vm && vm[1].match(/-?\d+/g).map(Number),
           chg: cm && cm[1].match(/-?\d+/g).map(Number) };
}
function oiOf(key) {
  const i = snapSeg.indexOf(key + ':');
  const seg = snapSeg.slice(i, i + 700);
  const om = seg.match(/oi:\s*(\d+),\s*chg_oi:\s*(-?\d+)/) || seg.match(/"oi":(\d+),"chg_oi":(-?\d+)/);
  return om ? { oi: +om[1], chg_oi: +om[2] } : null;
}
const KEYS = ['sb', 'ct', 'zw', 'zc', 'zs', 'zm', 'kc', 'cc'];
for (const k of KEYS) {
  const oi = oiOf(k), v = valsOf(k);
  chk(k + ' snap oi found', !!oi && !!v.vals, oi ? JSON.stringify(oi) : '');
  if (!oi || !v.vals) continue;
  const [ncl, ncs, nsp, cl, cs, tl, ts, nrl, nrs] = v.vals;
  const n = v.vals.length;
  if (n === 9) {
    chk(k + ' tot_l identity', tl === ncl + nsp + cl, tl + ' vs ' + (ncl+nsp+cl));
    chk(k + ' tot_s identity', ts === ncs + nsp + cs, ts + ' vs ' + (ncs+nsp+cs));
    chk(k + ' nonrpt_l identity', nrl === oi.oi - tl, nrl + ' vs ' + (oi.oi - tl));
    chk(k + ' nonrpt_s identity', nrs === oi.oi - ts, nrs + ' vs ' + (oi.oi - ts));
  }
  if (v.chg && v.chg.length && n === 9) {
    // ΔOI = Δtot_l + Δnonrpt_l (持仓侧恒等式)
    chk(k + ' chg_oi == chg[5]+chg[7]', oi.chg_oi === v.chg[5] + v.chg[7],
        oi.chg_oi + ' vs ' + (v.chg[5] + v.chg[7]));
  }
  chk(k + ' snap date 2026-10-20', /2026-10-20/.test(snapSeg.slice(snapSeg.indexOf(k + ':'), snapSeg.indexOf(k + ':') + 700)));
}

// 4. 陈旧字符串检查
chk('no stale meta 10-13', !html.includes('数据窗口 2009-01-06 ~ 2026-10-13'));
chk('no stale meta 524', !html.includes('524 个报告周'));
chk('no stale meta 1935', !html.includes('1935 个报告周'));
chk('no stale meta 773', !html.includes('773 个 CFTC 报告周'));
chk('no stale note 10-13', !html.includes('最新（2026-10-13）'));
chk('no stale note 2026-10-06 更新', !html.includes('CFTC 持仓更新至 2026-10-06'));
chk('no stale COT_SNAP 10-06', !snapSeg.includes('2026-10-06'));

console.log(fail === 0 ? '\nALL PASS' : '\n' + fail + ' FAILURES');
process.exit(fail === 0 ? 0 : 1);
