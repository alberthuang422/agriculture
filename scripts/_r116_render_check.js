// 报告 116（巴西中南部累计压榨 × 累计产糖）无头渲染 + 交互校验
const puppeteer = require('puppeteer-core');
const path = require('path');
const FILE = path.resolve('reports/116_巴西中南部累计压榨与产糖_2014_2026.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const IDS = ['chartCrush', 'chartSugar'];
(async () => {
  const errors = [];
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1360, height: 1000 });
  // CDN 兜底：沙箱内 jsdelivr 可能被代理拦截，把 echarts 请求重定向到本地副本
  const echartsLocal = path.resolve('scripts/_echarts.min.js');
  await page.setRequestInterception(true);
  page.on('request', req => {
    if (req.url().includes('echarts')) {
      req.respond({ status: 200, contentType: 'text/javascript', body: require('fs').readFileSync(echartsLocal) });
    } else { req.continue(); }
  });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()); });
  page.on('requestfailed', r => { if (r.url().includes('echarts')) errors.push('CDN-FAIL: ' + r.url()); });
  await page.goto('file:///' + FILE.replace(/\\/g, '/'), { waitUntil: 'networkidle2', timeout: 120000 });
  await new Promise(r => setTimeout(r, 6000));

  const res = await page.evaluate((ids) => ids.map(id => {
    const el = document.getElementById(id);
    if (!el) return { id, present: false };
    const cv = el.querySelectorAll('canvas');
    let painted = false;
    cv.forEach(c => {
      try {
        const ctx = c.getContext('2d');
        const d = ctx.getImageData(0, 0, c.width, c.height).data;
        for (let i = 3; i < d.length; i += 400) { if (d[i] > 0) { painted = true; break; } }
      } catch (e) {}
    });
    return { id, present: true, canvases: cv.length, painted };
  }), IDS);

  const base = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return {
      kpi: document.querySelectorAll('.kpi').length,
      chips: document.querySelectorAll('.chip').length,
      chipsOn: document.querySelectorAll('.chip.on').length,
      tableRows: document.querySelectorAll('table tbody tr').length,
      curRow: !!document.querySelector('table tbody tr.cur'),
      seriesCrush: g('chartCrush').series.length,
      seriesSugar: g('chartSugar').series.length,
      lastPoint: g('chartCrush').series.find(s => s.name === '26/27').data.filter(v => v != null).length
    };
  });

  // 交互：点「全部 13 季」
  await page.click('[data-preset="all"]');
  await new Promise(r => setTimeout(r, 700));
  const afterAll = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return { seriesCrush: g('chartCrush').series.length, seriesSugar: g('chartSugar').series.length,
             chipsOn: document.querySelectorAll('.chip.on').length };
  });

  // 交互：点「前六季」
  await page.click('[data-preset="early"]');
  await new Promise(r => setTimeout(r, 700));
  const afterEarly = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return { seriesCrush: g('chartCrush').series.length, chipsOn: document.querySelectorAll('.chip.on').length };
  });

  // 交互：点单个 chip 关掉一个
  await page.click('.chip[data-season="2015/2016"]');
  await new Promise(r => setTimeout(r, 600));
  const afterToggle = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return { seriesCrush: g('chartCrush').series.length, chipsOn: document.querySelectorAll('.chip.on').length };
  });

  // 清空 → 空态提示
  await page.click('[data-preset="none"]');
  await new Promise(r => setTimeout(r, 600));
  const afterNone = await page.evaluate(() => {
    const o = echarts.getInstanceByDom(document.getElementById('chartCrush')).getOption();
    return { seriesCrush: o.series ? o.series.length : 0, graphic: (o.graphic && o.graphic[0] && o.graphic[0].elements) ? o.graphic[0].elements.length : 0 };
  });

  await browser.close();
  console.log(JSON.stringify({ res, base, afterAll, afterEarly, afterToggle, afterNone, errors }, null, 1));
  const fails = [];
  res.forEach(r => { if (!r.present || !r.painted) fails.push('chart ' + r.id); });
  if (base.kpi !== 6) fails.push('kpi=' + base.kpi);
  if (base.chips !== 13) fails.push('chips=' + base.chips);
  if (base.tableRows !== 13) fails.push('rows=' + base.tableRows);
  if (base.seriesCrush !== 6 || base.seriesSugar !== 6) fails.push('default series != 6');
  if (base.lastPoint !== 7) fails.push('26/27 points=' + base.lastPoint);  // 4月–9月 + 10/15 半月点
  if (afterAll.seriesCrush !== 13) fails.push('all preset=' + afterAll.seriesCrush);
  if (afterEarly.seriesCrush !== 6) fails.push('early preset=' + afterEarly.seriesCrush);
  if (afterToggle.seriesCrush !== 5) fails.push('toggle=' + afterToggle.seriesCrush);
  if (afterNone.seriesCrush !== 0) fails.push('none preset=' + afterNone.seriesCrush);
  fails.push(...errors);
  console.log(fails.length === 0 ? 'RENDER OK' : 'RENDER ISSUES: ' + fails.join(' | '));
})();
