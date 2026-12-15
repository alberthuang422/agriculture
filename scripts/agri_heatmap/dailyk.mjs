// 新浪日K：缓存 + 「最近一个已终结日盘」判定
//
// 本模块导出【纯函数】pickSettled / nightTrading / resolveCn / noteHqClose，
// _nightlogic_test.mjs 直接断言这些函数——测的就是线上跑的同一份代码，不是复刻。
//
// ⚠⚠ 为什么日K要缓存、且缓存是正确性组件而非性能优化：
//
// 风险场景：15:05 抓到 date==今天 的日K（终值）并采用 → 21:00 夜盘开始 →
//   若新浪把夜盘价就地改写进这根（date 不变、c 变成夜盘价）→ 每轮重拉都会
//   静默把夜盘价当成日盘收盘显示，且因 date 没变而检测不出来。
// 对策：一旦拿到 date==今天 的日K，当日不再重拉（终值冻结）。
//
// 缓存结构：store[code] = { bars: 最近若干根（升序，含 prevSettle）, fetchedAt }
//   · 跨自然日【不清空】—— 凌晨要显示的就是上一交易日终值，
//     清空会让服务重启后的凌晨整屏「待更新」
//   · 拉取窗口：工作日 14:00–23:59（当天那根约 15:00 后出现，60 秒节流轮询）
//     与凌晨 00:00–08:59（仅冷启动补拉一次，轮询无意义）
//
// 后备链（关键设计）：日K 当天那根偶尔延迟到 21:00 之后才生成。
//   若夜盘时既无当天K又不给价，用户（常在美股时段看图）会看到国内整屏「待更新」。
//   因此 15:00–21:00 休市间隙把 hq 的 f[8]（此刻=日盘收盘价，夜盘未开）
//   快照进 hqClose；夜盘时若日K缺席，用这份快照兜底——它仍是日盘终值，不含夜盘。

// ---------- 北京时间 ----------
export function bjDay(now = new Date()) {
  const t = new Date(now.getTime() + 8 * 3600000);
  return {
    ymd: t.toISOString().slice(0, 10),
    hh: t.getUTCHours(),
    mm: t.getUTCMinutes(),
    dow: t.getUTCDay(),          // 0=周日 6=周六
  };
}

// ---------- 夜盘窗口（hq 的 f[8] 会被夜盘价污染的时段） ----------
// 国内夜盘 21:00–02:30，**周日晚–周四晚**开，周五/周六晚休市：
//   · 晚间 21:00–23:59 有夜盘 = 周日(0)–周四(4) 晚
//   · 凌晨 00:00–09:00 hq 停在夜盘收盘残值 = 周一(1)–周五(5) 晨（前夜为周日~周四晚）
//   周六/周日凌晨 hq 停在周五日盘收盘，不属于污染区，日K/周末路径已覆盖
export function nightTrading(hh, dow) {
  if (hh >= 21) return dow <= 4;
  if (hh < 9) return dow >= 1 && dow <= 5;
  return false;
}

// ---------- 从日K里挑「最近一个已终结日盘」 ----------
// 拒绝规则：
//   · date >  今天 → 异常数据，跳过
//   · date == 今天 且 hh < 15 → 今日日盘未走完，不用
//     （实测 12-15 午休时最后一根仍是 12-14；即便出现当日临时根也不可信）
//   · 凌晨若出现 date==明天 的根（夜盘并入次日），上面 hh<15 规则已挡掉
//   · 缺 close 或 prevSettle → 无法算涨跌，跳过继续往前找
export function pickSettled(bars, ymd, hh) {
  if (!Array.isArray(bars)) return null;
  for (let i = bars.length - 1; i >= 0; i--) {
    const b = bars[i];
    if (!b || !b.date || b.date > ymd) continue;
    if (b.date === ymd && hh < 15) continue;
    if (!(b.close > 0) || !(b.prevSettle > 0)) continue;
    return b;
  }
  return null;
}

// ---------- hq 日盘终值快照（夜盘后备） ----------
const hqClose = {};              // code -> { date, close, prevSettle, oi, volume }

/** 在 15:00–21:00 休市间隙调用：此刻 hq 的 f[8] 就是日盘收盘价，抄录备用 */
export function noteHqClose(code, q, now = new Date()) {
  const { ymd, hh, dow } = bjDay(now);
  if (hh < 15 || hh >= 21) return;               // 只在日盘后、夜盘前的窗口快照
  if (dow === 0 || dow === 6) return;            // 周末无意义
  if (!q || !(q.last > 0) || !(q.prev > 0)) return;
  if (q.date !== ymd) return;                    // hq 日期必须=今天，防抄到陈旧值
  hqClose[code] = { date: ymd, close: q.last, prevSettle: q.prev, oi: q.oi || 0, volume: q.volume || 0 };
}

export function getHqClose(code, ymd) {
  const f = hqClose[code];
  return f && f.date === ymd ? f : null;
}

// ---------- 国内品种取价决策（纯函数） ----------
// 优先级：
//   1. 今天那根日K已生成（hh≥15 后的终值）        → kline
//   2. 凌晨 / 周末：用最近一根已终结日K            → kline
//   3. 夜盘窗口：优先今天日K(=1)，其次 hqClose 快照 → kline/hqclose；都没有 → blocked
//   4. 其余（日盘/午休/15:00–21:00 间隙）          → hq 实时价
//      午休 f[8]=上午收盘；间隙 f[8] 停在日盘收盘，天然不含夜盘
export function resolveCn({ bars, q, ymd, hh, dow, fallback }) {
  const rec = pickSettled(bars, ymd, hh);
  const night = nightTrading(hh, dow);
  const weekend = dow === 0 || dow === 6;

  if (rec && rec.date === ymd) return { from: 'kline', rec };
  if (rec && (hh < 9 || weekend)) return { from: 'kline', rec };
  if (night) {
    if (fallback) return { from: 'hqclose', rec: fallback };
    return { from: 'blocked', reason: '夜盘进行中，当日日K尚未生成且无休市间隙快照' };
  }
  if (q && q.last > 0 && q.prev > 0) return { from: 'hq', q };
  return { from: 'none', reason: 'hq 无数据' };
}

// ---------- 日K缓存与拉取 ----------
const store = {};                // code -> { bars, fetchedAt }
let lastAttempt = 0;
const RETRY_MS = 60000;

function haveToday(code, ymd) {
  const s = store[code];
  return !!(s && s.bars && s.bars.some(b => b.date === ymd));
}

/**
 * 返回日K缓存对象 { code -> { bars } }。内部自行判断该不该真发请求。
 * key 用原始 code（nf_SR0），与 SYMBOLS.code 一致。
 */
export async function getDailyK(codes) {
  const { ymd, hh, dow } = bjDay();
  const cold = codes.some(c => !store[c]);
  const inDayWindow = hh >= 14 && hh < 24 && dow >= 1 && dow <= 5;   // 等当天根出现
  const inPreDawn = hh < 9 && dow >= 1 && dow <= 5;                  // 凌晨只需冷启动补拉
  const stale = inDayWindow && codes.some(c => !haveToday(c, ymd));

  const shouldFetch = (cold && (inDayWindow || inPreDawn)) || (stale && Date.now() - lastAttempt > RETRY_MS);
  if (shouldFetch) {
    lastAttempt = Date.now();
    const fresh = await fetchSinaDailyK(codes);
    for (const [code, bars] of Object.entries(fresh)) {
      if (store[code] && haveToday(code, ymd)) continue;   // 【污染防线】当天终值拒绝覆盖
      store[code] = { bars, fetchedAt: Date.now() };
    }
  }
  return store;
}

// ---------------- 原始取数 ----------------
// 接口返回 JSONP，前面带 /*<script>location.href=...</script>*/ 垃圾，
// 需按首个 '[' 到末个 ']' 截取后再 JSON.parse。
// 字段（实测）：d=交易日 o/h/l=开高低 c=收盘价 s=结算价 v=成交量 p=持仓量
//   ⚠ s 是**该交易日自身**的结算价，不是前一日 —— 已验证 12-14 的 s=5203
//     恰好等于 12-15 hq 的 f[10]（昨结算）。所以当日涨跌基准取**前一根**的 s。
async function fetchSinaDailyK(codes) {
  const out = {};
  await Promise.all(codes.map(async (code) => {
    try {
      const url = 'https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20t=/'
        + 'InnerFuturesNewService.getDailyKLine?symbol=' + code.replace(/^nf_/, '');
      const r = await fetch(url, {
        headers: { Referer: 'https://finance.sina.com.cn', 'User-Agent': 'Mozilla/5.0' },
        signal: AbortSignal.timeout(12000),
      });
      if (!r.ok) return;
      const txt = await r.text();
      const i = txt.indexOf('[{');
      const j = txt.lastIndexOf(']');
      if (i < 0 || j < 0) return;
      const arr = JSON.parse(txt.slice(i, j + 1));
      if (!Array.isArray(arr) || !arr.length) return;
      const tail = arr.slice(-8).map((b, idx, a) => ({
        date: b.d,
        close: Number(b.c) || 0,
        settle: Number(b.s) || 0,
        prevSettle: idx > 0 ? (Number(a[idx - 1].s) || 0) : 0,
        oi: Number(b.p) || 0,
        volume: Number(b.v) || 0,
      }));
      // 同日期连续行去重（保留后写的），防 prevSettle 链断裂
      out[code] = tail.filter((b, i2) => i2 === 0 || b.date !== tail[i2 - 1].date);
    } catch { /* 单个失败不影响整体 */ }
  }));
  return out;
}

export const _internal = {
  reset: () => { for (const k of Object.keys(store)) delete store[k];
                 for (const k of Object.keys(hqClose)) delete hqClose[k];
                 lastAttempt = 0; },
  seed: (code, bars) => { store[code] = { bars, fetchedAt: Date.now() }; },
  peek: () => store,
};
