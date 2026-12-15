// 农产品热力图 · 取数与 HTTP 服务
// 启动：node scripts/agri_heatmap/server.mjs   （默认 http://127.0.0.1:8787）
//
// 数据源分工（均为服务端取数，浏览器只连本机）：
//   新浪 hq.sinajs.cn  —— 国内三所连续合约实时价（强制 Referer 校验，浏览器直连 403）
//   TradingView 扫描器 —— 外盘 CBOT/ICE/CME 的**真实交割月合约**价与持仓，约 10 分钟延迟
//
// ⚠ 外盘严禁使用 `1!` 连续合约：其价格经回填调整，涨跌幅与真实合约严重不符
//   （实测 11 号糖 +3.30% vs 真实 +1.08%；瘦肉猪 +2.98% vs 真实 -0.45%）。
//   详见 config.mjs 顶部警告。
//
// 涨跌基准：国内＝昨结算价；外盘＝昨收盘价（由 change_abs 精确反推，不用百分比倒算）。

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { GROUPS, SYMBOLS, SRC_LABEL } from './config.mjs';
import { sessionState } from './session.mjs';
import { getDailyK, resolveCn, noteHqClose, getHqClose, bjDay } from './dailyk.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 8787);
const TV_PROXIES = (process.env.TV_PROXY || 'http://127.0.0.1:7890,http://127.0.0.1:7891,http://127.0.0.1:10809')
  .split(',').map(s => s.trim()).filter(Boolean);

const dec = (buf) => new TextDecoder('gbk').decode(Buffer.from(buf));

// ---------------- 新浪：国内期货 ----------------
// 字段序（实测校准，勿改）：0名称 1时间 2开 3高 4低 5昨收 6买 7卖 8最新
//                          9结算 10昨结算 11买量 12卖量 13持仓量 14成交量 15交易所 16品种 17日期
// ⚠ 13＝持仓、14＝成交。校验锚点：AP0 f[13]=191523 与日线持仓完全一致。
async function fetchSina(codes) {
  const out = {};
  for (let i = 0; i < codes.length; i += 40) {
    const url = 'https://hq.sinajs.cn/list=' + codes.slice(i, i + 40).join(',');
    const r = await fetch(url, {
      headers: { Referer: 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0' },
      signal: AbortSignal.timeout(12000),
    });
    if (!r.ok) throw new Error('sina HTTP ' + r.status);
    const txt = dec(await r.arrayBuffer());
    for (const line of txt.split('\n')) {
      const m = line.match(/var hq_str_(\S+)="([^"]*)"/);
      if (!m || !m[2]) continue;
      const f = m[2].split(',');
      if (f.length < 18) continue;
      const last = Number(f[8]) || 0;
      if (!(last > 0)) continue;
      const prevSettle = Number(f[10]) || 0;
      const prevClose = Number(f[9]) || 0;
      out[m[1]] = {
        last,
        prev: prevSettle || prevClose,
        base: prevSettle ? '昨结算' : '昨收',
        open: Number(f[2]) || 0,
        high: Number(f[3]) || 0,
        low: Number(f[4]) || 0,
        oi: Number(f[13]) || 0,
        volume: Number(f[14]) || 0,
        date: f[17] || '',
        ts: f[1] || '',
      };
    }
  }
  return out;
}

// ---------------- TradingView：外盘真实交割月合约 ----------------
// 用完整符号（EXCHANGE:NAME）作 key —— 跨所存在同名代码，例如 ZS 在 LME 是锌、
// 在 CBOT 才是大豆；只按 name 匹配会张冠李戴。
async function fetchTV(symbols) {
  const out = {};
  if (!symbols.length) return out;
  const names = symbols.map(s => s.split(':')[1].replace(/!/g, '\\!'));
  const body = JSON.stringify({
    filter: [{ left: 'name', operation: 'match', right: '^(' + names.join('|') + ')$' }],
    options: { lang: 'en' },
    markets: ['futures'],
    columns: ['name', 'close', 'change', 'change_abs', 'volume', 'open_interest'],
    range: [0, 120],
  });
  const base = ['-s', '--max-time', '20', '-X', 'POST',
    'https://scanner.tradingview.com/futures/scan',
    '-H', 'Content-Type: application/json',
    '-H', 'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36',
    '-H', 'Origin: https://www.tradingview.com',
    '-H', 'Referer: https://www.tradingview.com/',
    '--data-binary', body];

  let lastErr = null;
  // 每个代理试 2 轮：本机代理偶发瞬时失败（curl 5/28），单轮全灭会把 17 个外盘整块打掉
  const attempts = [...TV_PROXIES, null];
  for (let round = 0; round < 2; round++) {
    for (const proxy of attempts) {
      try {
        const args = proxy ? ['-x', proxy, ...base] : base;
        const txt = await new Promise((resolve, reject) => {
          execFile('curl', args, { timeout: 25000, maxBuffer: 8 << 20 }, (err, stdout) => {
            if (err) return reject(new Error(err.message));
            if (!stdout || !stdout.trim().startsWith('{')) return reject(new Error('empty response'));
            resolve(stdout);
          });
        });
        const j = JSON.parse(txt);
        for (const row of j.data || []) {
          const [, close, changePct, changeAbs, vol, oi] = row.d || [];
          if (close === null || close === undefined) continue;
          out[row.s] = {
            close,
            changePct,
            changeAbs,
            volume: Number(vol) || 0,
            oi: Number(oi) || 0,
          };
        }
        if (Object.keys(out).length) return out;
        lastErr = new Error('no rows');
      } catch (e) {
        lastErr = e;
      }
    }
  }
  throw lastErr || new Error('unreachable');
}

// ---------------- 新浪日K ----------------
// 已抽到 dailyk.mjs（缓存、污染防线、hqClose 快照后备都在那边）

// ---------------- 组装快照 ----------------
let cache = { at: 0, payload: null };
const CACHE_MS = 4000;
// 外盘最近一次成功快照：TV 偶发全挂（代理瞬时故障）时用它兜底，
// 宁可显示带「缓存」标记的旧值，也不要让 17 个外盘整块从热力图消失。
let tvLast = null; // { at, data }

async function buildSnapshot() {
  const tvCodes = SYMBOLS.filter(s => s.src === 'tv').map(s => s.code);

  // 国内已收盘/夜盘/凌晨时段需要日K。日K 的拉取时机与节流在 dailyk.mjs 内部，
  // 这里符合条件就调用（它会跳过已冻结当天终值的品种）。
  // 日盘进行中（09:00-15:00 含午休）不需要日K，省掉一轮请求。
  const now = new Date();
  const cn = SYMBOLS.filter(s => s.src === 'sina');
  const { ymd: bjToday, hh: bjH, dow: bjDow } = bjDay(now);
  const needK = bjH >= 15 || bjH < 9 || bjDow === 0 || bjDow === 6;

  const errors = [];
  const [sinaR, tvR] = await Promise.allSettled([
    fetchSina(cn.map(s => s.code)),
    fetchTV(tvCodes),
  ]);
  const sina = sinaR.status === 'fulfilled' ? sinaR.value : {};
  let tv = tvR.status === 'fulfilled' ? tvR.value : {};
  // 外盘兜底：TV 拉取失败/为空时用最近一次成功快照，避免 17 个外盘整块消失。
  // 兜底数据打上 cachedAt 标记（前端标注「缓存」，不冒充实时）。
  let tvStale = 0;
  if (tvR.status === 'fulfilled' && Object.keys(tv).length) {
    tvLast = { at: Date.now(), data: tv };
  } else if (tvLast && Object.keys(tvLast.data).length) {
    tv = tvLast.data;
    tvStale = Date.now() - tvLast.at;
  }
  let kline = {};
  if (needK) {
    try { kline = await getDailyK(cn.map(s => s.code)); }
    catch (e) { errors.push('新浪日K：' + e.message); }
  }
  if (sinaR.status === 'rejected') errors.push('新浪：' + sinaR.reason.message);
  if (tvR.status === 'rejected') {
    if (tvStale) errors.push('TradingView 暂不可用，外盘显示 ' + Math.max(1, Math.round(tvStale / 60000)) + ' 分钟前缓存');
    else errors.push('TradingView：' + tvR.reason.message);
  }

  const rows = [];
  for (const s of SYMBOLS) {
    let price, prev, base, oi = 0, volume = 0, ts = '', quoteDate = '', mode = '', srcOk = '';
    const sess = sessionState(s, now);
    let nightBlocked = false;   // 夜盘且拿不到日盘终值：宁缺毋滥

    if (s.src === 'sina') {
      const q = sina[s.code];
      // ============ 国内「只用日盘数据」 ============
      // 完整决策在 dailyk.mjs 的 resolveCn（纯函数，有离线断言测试）：
      //   ① 日盘进行中(09:00-15:00 含午休) → hq 实时价（午休 f[8]=上午收盘，不含夜盘）
      //   ② 15:00-21:00 休市间隙 → 优先日K当天根；无则 hq（f[8] 仍停在日盘收盘），
      //      并顺手把这份 hq 值快照成 hqClose 备用
      //   ③ 夜盘(21:00-02:30)及凌晨 → 只用已终结日K；没有则用 ② 的快照；
      //      都没有 → nightBlocked，拒绝让夜盘价冒充日盘结果
      //   ④ 凌晨/周末 → 最近一根已终结日K（上一交易日终值）
      if (q) noteHqClose(s.code, q, now);
      const ent = kline[s.code];
      const dec = resolveCn({
        bars: ent ? ent.bars : null,
        q,
        ymd: bjToday, hh: bjH, dow: bjDow,
        fallback: getHqClose(s.code, bjToday),
      });
      if (dec.from === 'kline' || dec.from === 'hqclose') {
        const k = dec.rec;
        price = k.close;
        prev = k.prevSettle;
        base = '昨结算';
        oi = k.oi || (q ? q.oi : 0);
        volume = k.volume || (q ? q.volume : 0);
        ts = '日盘收盘';
        quoteDate = k.date;
        mode = 'closed';
        srcOk = 'sina';
      } else if (dec.from === 'blocked') {
        nightBlocked = true;
      } else if (dec.from === 'hq') {
        price = q.last; prev = q.prev; base = q.base;
        oi = q.oi; volume = q.volume; ts = q.ts; quoteDate = q.date;
        mode = sess.closed ? 'closed' : 'live';
        srcOk = 'sina';
      }
    } else {
      const t = tv[s.code];
      if (t && t.close > 0) {
        price = t.close;
        // 用 change_abs 反推昨收，比按百分比倒算精确（避免浮点与四舍五入叠加误差）
        if (t.changeAbs !== null && t.changeAbs !== undefined) {
          prev = price - t.changeAbs;
        } else if (t.changePct !== null && t.changePct !== undefined && t.changePct > -99) {
          prev = price / (1 + t.changePct / 100);
        } else {
          prev = price;
        }
        base = '昨收';
        oi = t.oi; volume = t.volume;
        mode = 'delay'; srcOk = 'tv';
        if (tvStale) mode = 'stale';
      }
    }

    if (nightBlocked || !(price > 0) || !(prev > 0)) {
      rows.push({
        id: s.id, name: s.name, ex: s.ex, grp: s.grp, unit: s.unit, dec: s.dec,
        contract: s.contract || '', src: s.src, ok: false, weight: s.fallback || 1000,
        closed: sess.closed, sessionLabel: sess.label, sessionReason: sess.reason,
        note: nightBlocked ? '夜盘中，日盘收盘价尚未更新' : '取价失败',
      });
      continue;
    }

    const chgPct = (price / prev - 1) * 100;
    const weight = oi || s.fallback || 1000;

    rows.push({
      id: s.id, name: s.name, ex: s.ex, grp: s.grp, unit: s.unit, dec: s.dec,
      contract: s.contract || '', src: s.src,
      price, prev, chgPct, chgAbs: price - prev,
      volume, oi, weight, base, mode, ts, quoteDate,
      srcLabel: SRC_LABEL[srcOk] + (mode === 'delay' ? ' · 延迟10分' : mode === 'stale' ? ' · 缓存' : ''),
      closed: sess.closed, sessionLabel: sess.label, sessionReason: sess.reason,
      ok: true,
    });
  }

  const ok = rows.filter(r => r.ok);
  const up = ok.filter(r => r.chgPct > 0).length;
  const down = ok.filter(r => r.chgPct < 0).length;

  return {
    at: Date.now(),
    serverTime: new Date().toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }),
    groups: GROUPS,
    rows,
    errors,
    stats: {
      total: ok.length, up, down, flat: ok.length - up - down,
      delay: ok.filter(r => r.mode === 'delay').length,
      stale: ok.filter(r => r.mode === 'stale').length,
      closed: ok.filter(r => r.closed).length,
      avg: ok.length ? ok.reduce((a, r) => a + r.chgPct, 0) / ok.length : 0,
    },
    notes: [
      '涨跌基准：国内＝昨结算价，外盘＝昨收盘价',
      '外盘均为当前持仓量最大的真实交割月合约，非连续合约',
      '国内仅取日盘：夜盘时段价格冻结在当日日盘收盘价，不使用夜盘数据',
      '方框左下角标记该品种当前是否收盘（按各交易所真实时段判断）',
    ],
  };
}

async function getSnapshot(force) {
  const now = Date.now();
  if (!force && cache.payload && now - cache.at < CACHE_MS) return cache.payload;
  const payload = await buildSnapshot();
  cache = { at: now, payload };
  return payload;
}

// ---------------- HTTP ----------------
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
};

const server = http.createServer(async (req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/api/quotes') {
    try {
      const data = await getSnapshot(u.searchParams.get('force') === '1');
      res.writeHead(200, { 'Content-Type': MIME['.json'], 'Cache-Control': 'no-store' });
      res.end(JSON.stringify(data));
    } catch (e) {
      res.writeHead(500, { 'Content-Type': MIME['.json'] });
      res.end(JSON.stringify({ error: String((e && e.message) || e) }));
    }
    return;
  }
  const rel = u.pathname === '/' ? '/index.html' : u.pathname;
  const root = path.join(__dirname, 'public');
  const file = path.join(root, rel);
  if (!file.startsWith(root)) { res.writeHead(403); return res.end(); }
  fs.readFile(file, (err, buf) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
    res.end(buf);
  });
});

server.listen(PORT, '127.0.0.1', () => {
  console.log('农产品热力图 → http://127.0.0.1:' + PORT);
});
