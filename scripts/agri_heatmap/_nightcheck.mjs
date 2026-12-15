// 夜盘冻结逻辑验证：直接调用内部取数，比较「用日K冻结」与「用 hq 实时」的差异
// 目的：确认 22:00 夜盘时，页面显示的是日盘收盘价而不是夜盘价
import { execFileSync } from 'node:child_process';

async function hq(codes) {
  const url = 'https://hq.sinajs.cn/list=' + codes.join(',');
  const r = await fetch(url, {
    headers: { Referer: 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0' },
    signal: AbortSignal.timeout(12000),
  });
  const txt = new TextDecoder('gbk').decode(await r.arrayBuffer());
  const out = {};
  for (const line of txt.split('\n')) {
    const m = line.match(/var hq_str_(\S+)="([^"]*)"/);
    if (!m || !m[2]) continue;
    const f = m[2].split(',');
    if (f.length < 18) continue;
    out[m[1]] = { last: +f[8], prevSettle: +f[10], ts: f[1], date: f[17] };
  }
  return out;
}

async function dailyK(sym) {
  const url = 'https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20t=/'
    + 'InnerFuturesNewService.getDailyKLine?symbol=' + sym.replace(/^nf_/, '');
  const r = await fetch(url, { headers: { Referer: 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0' } });
  const txt = await r.text();
  const i = txt.indexOf('[{'), j = txt.lastIndexOf(']');
  const arr = JSON.parse(txt.slice(i, j + 1));
  const L = arr[arr.length - 1], P = arr[arr.length - 2];
  return { date: L.d, close: +L.c, settle: +L.s, prevSettle: P ? +P.s : null };
}

const codes = ['nf_SR0', 'nf_M0', 'nf_AP0', 'nf_CF0', 'nf_C0'];
const h = await hq(codes);
console.log('品种      hq最新   hq昨结算   日K日期        日K收盘   日K结算  日K前结算  说明');
console.log('-'.repeat(100));
for (const c of codes) {
  const q = h[c];
  const k = await dailyK(c);
  const same = k.close === q.last;
  console.log(
    c.replace('nf_', '').padEnd(6),
    String(q.last).padStart(8),
    String(q.prevSettle).padStart(9),
    String(k.date).padStart(12),
    String(k.close).padStart(9),
    String(k.settle).padStart(9),
    String(k.prevSettle).padStart(9),
    same ? '  ← hq最新==日K收盘（日内尚未生成新K，二者同值）' : '  ← 不同（日K为上一交易日，说明今日K未生成）'
  );
}
