// 报告 125（印度 ISMA 榨季累计产糖）无头渲染 + 交互校验
const puppeteer = require('puppeteer-core');
const path = require('path');
const fs = require('fs');
const FILE = path.resolve('reports/125_印度ISMA榨季累计产糖_2015_2027.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const IDS = ['chartSugar', 'chartMills'];

(async () => {
  const errors = [];
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1360, height: 1000 });
  const echartsLocal = path.resolve('scripts/_echarts.min.js');
  await page.setRequestInterception(true);
  page.on('request', req => {
    if (req.url().includes('echarts')) {
      req.respond({ status: 200, contentType: 'text/javascript', body: fs.readFileSync(echartsLocal) });
    } else { req.continue(); }
  });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()); });

  await page.goto('file:///' + FILE.replace(/\\/g, '/'), { waitUntil: 'networkidle2', timeout: 120000 });
  await new Promise(r => setTimeout(r, 5000));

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
    const s = g('chartSugar').series;
    return {
      kpi: document.querySelectorAll('.kpi').length,
      chips: document.querySelectorAll('.chip').length,
      chipsOn: document.querySelectorAll('.chip.on').length,
      tableRows: document.querySelectorAll('table tbody tr').length,
      curRow: !!document.querySelector('table tbody tr.cur'),
      seriesA: s.length,
      seriesB: g('chartMills').series.length,
      curPts: (s.find(x => x.name.indexOf('26/27') === 0) || { data: [] }).data.filter(v => v != null).length,
      hasBasisTag: document.querySelectorAll('.chip .bd').length,
      xAxis: g('chartSugar').xAxis[0].data.join(',')
    };
  });

  await page.click('[data-preset="all"]');
  await new Promise(r => setTimeout(r, 700));
  const afterAll = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return { seriesA: g('chartSugar').series.length, chipsOn: document.querySelectorAll('.chip.on').length };
  });

  await page.click('[data-preset="net"]');
  await new Promise(r => setTimeout(r, 700));
  const afterNet = await page.evaluate(() => {
    const g = id => echarts.getInstanceByDom(document.getElementById(id)).getOption();
    return { seriesA: g('chartSugar').series.length, chipsOn: document.querySelectorAll('.chip.on').length };
  });

  await page.click('[data-preset="none"]');
  await new Promise(r => setTimeout(r, 600));
  const afterNone = await page.evaluate(() => {
    const o = echarts.getInstanceByDom(document.getElementById('chartSugar')).getOption();
    return { seriesA: o.series ? o.series.length : 0 };
  });

  await browser.close();

  const fails = [];
  res.forEach(r => { if (!r.present || !r.painted) fails.push('chart ' + r.id + ' 未绘制'); });
  if (base.kpi !== 6) fails.push('kpi=' + base.kpi);
  if (base.chips !== 12) fails.push('chips=' + base.chips);
  if (base.tableRows !== 12) fails.push('rows=' + base.tableRows);
  if (!base.curRow) fails.push('缺当前季高亮行');
  if (base.seriesA !== 6 || base.seriesB !== 6) fails.push('默认序列数 ' + base.seriesA + '/' + base.seriesB);
  if (base.curPts !== 1) fails.push('26/27 实测点数=' + base.curPts);
  if (base.hasBasisTag !== 12) fails.push('口径角标=' + base.hasBasisTag);
  if (base.xAxis !== '11月,12月,1月,2月,3月,4月,5月,6月,7月,8月,9月') fails.push('横轴=' + base.xAxis);
  if (afterAll.seriesA !== 12) fails.push('all 预设=' + afterAll.seriesA);
  if (afterNet.seriesA !== 5) fails.push('net 预设=' + afterNet.seriesA);
  if (afterNone.seriesA !== 0) fails.push('none 预设=' + afterNone.seriesA);
  if (errors.length) fails.push('JS 报错 ' + errors.length + ' 条');

  console.log(JSON.stringify({ res, base, afterAll, afterNet, afterNone, errors, fails }, null, 1));
  console.log(fails.length ? '\n❌ FAIL: ' + fails.join(' | ') : '\n✅ PASS 全部校验');
})();