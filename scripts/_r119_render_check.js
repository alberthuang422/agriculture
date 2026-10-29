// 报告 119 无头渲染 + 图表初始化校验
const puppeteer = require('puppeteer-core');
const path = require('path');
const FILE = path.resolve('reports/119_白糖商业持仓结构分析_1986_2026.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
(async () => {
  const errors = [];
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1200 });
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()); });
  const url = 'file:///' + FILE.replace(/\\/g, '/');
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await new Promise(r => setTimeout(r, 2200));

  const base = await page.evaluate(() => {
    const canv = [...document.querySelectorAll('.chart canvas')];
    const sizes = canv.map(c => c.width + 'x' + c.height);
    const t1rows = document.querySelectorAll('#t1 tbody tr').length;
    const t2rows = document.querySelectorAll('#t2 tbody tr').length;
    const t3rows = document.querySelectorAll('#t3 tbody tr').length;
    const t4rows = document.querySelectorAll('#t4 tbody tr').length;
    return {
      echarts: typeof echarts,
      canvas: canv.length, sizes,
      kpi: document.querySelectorAll('.kpi').length,
      t1: t1rows, t2: t2rows, t3: t3rows, t4: t4rows,
      t1first: t1rows ? document.querySelector('#t1 tbody tr').innerText.replace(/\s+/g, ' ').trim() : '',
      t1last: t1rows ? [...document.querySelectorAll('#t1 tbody tr')].pop().innerText.replace(/\s+/g, ' ').trim() : '',
      t3last: t3rows ? [...document.querySelectorAll('#t3 tbody tr')].pop().innerText.replace(/\s+/g, ' ').trim() : '',
      docW: document.documentElement.scrollWidth,
      bodyH: document.body.scrollHeight
    };
  });

  // 交互：点击“2026”缩放按钮
  await page.click('#zbtn .btn[data-z="93"]');
  await new Promise(r => setTimeout(r, 500));
  const zoom = await page.evaluate(() => {
    const on = document.querySelector('#zbtn .btn.on');
    return { onLabel: on ? on.textContent : null };
  });

  // 缩放到 2026 后截图
  await page.screenshot({ path: 'reports/_r119_shot_zoom.png', fullPage: false });

  await browser.close();
  console.log(JSON.stringify({ base, zoom, errors }, null, 1));
  const fails = [];
  if (base.echarts !== 'object') fails.push('echarts not loaded: ' + base.echarts);
  if (base.canvas !== 5) fails.push('canvas=' + base.canvas);
  if (base.sizes.some(s => s.startsWith('0x') || s.endsWith('x0'))) fails.push('zero-size canvas: ' + base.sizes.join(','));
  if (base.kpi !== 6) fails.push('kpi=' + base.kpi);
  if (base.t1 !== 12) fails.push('t1 rows=' + base.t1);
  if (base.t2 !== 9) fails.push('t2 rows=' + base.t2);
  if (base.t3 !== 9) fails.push('t3 rows=' + base.t3);
  if (base.t4 !== 8) fails.push('t4 rows=' + base.t4);
  if (base.docW > 1440) fails.push('page overflow docW=' + base.docW);
  if (zoom.onLabel !== '2026') fails.push('zoom btn failed: ' + zoom.onLabel);
  fails.push(...errors);
  console.log(fails.length === 0 ? 'RENDER OK' : 'RENDER ISSUES: ' + fails.join(' | '));
})();
