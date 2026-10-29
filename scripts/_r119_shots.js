const puppeteer = require('puppeteer-core');
const path = require('path');
const FILE = path.resolve('reports/119_白糖商业持仓结构分析_1986_2026.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1000, deviceScaleFactor: 1 });
  const errs=[];
  page.on('pageerror', e => errs.push('PAGEERROR: '+e.message));
  page.on('console', m => { if(m.type()==='error') errs.push('CONSOLE: '+m.text()); });
  await page.goto('file:///'+FILE.replace(/\\/g,'/'), {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,2500));
  for (const id of ['c1','c2','c3','c4','c5']) {
    const el = await page.$('#'+id);
    await el.screenshot({ path: 'reports/_r119_'+id+'.png' });
  }
  await page.screenshot({ path: 'reports/_r119_tables.png', clip: await page.evaluate(()=>{
    const t=document.getElementById('t1').closest('.card').getBoundingClientRect();
    return {x:0,y:t.top+window.scrollY,width:1400,height:520};
  }), captureBeyondViewport:true });
  console.log('errors:', JSON.stringify(errs));
  await browser.close();
})();
