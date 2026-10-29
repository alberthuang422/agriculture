const puppeteer = require('puppeteer-core');
const path = require('path');
const FILE = path.resolve('reports/119_白糖商业持仓结构分析_1986_2026.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1000 });
  const errs=[]; page.on('pageerror', e=>errs.push(e.message));
  await page.goto('file:///'+FILE.replace(/\\/g,'/'), {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,2200));
  const H = await page.evaluate(()=>document.body.scrollHeight);
  console.log('page height', H);
  let idx=0;
  for (let y=0; y<H; y+=1500) {
    await page.screenshot({ path: `reports/_r119_pg${++idx}.png`,
      clip:{x:0,y:y,width:1400,height:Math.min(1500,H-y)}, captureBeyondViewport:true });
  }
  console.log('chunks', idx, 'errors', JSON.stringify(errs));
  await browser.close();
})();
