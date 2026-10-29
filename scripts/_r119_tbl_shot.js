const puppeteer = require('puppeteer-core');
const path = require('path');
const FILE = path.resolve('reports/119_白糖商业持仓结构分析_1986_2026.html');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: 'new',
    args: ['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1400, height: 1000 });
  await page.goto('file:///'+FILE.replace(/\\/g,'/'), {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,2000));
  for (const [id,name] of [['t1','tab1'],['t2','tab2'],['t3','tab3'],['t4','tab4']]) {
    const box = await page.evaluate((id)=>{
      const el=document.getElementById(id);
      const r=el.getBoundingClientRect();
      return {x:Math.max(0,r.left-14), y:r.top+window.scrollY-6, width:Math.min(1400,r.width+28), height:r.height+16};
    }, id);
    await page.screenshot({ path: 'reports/_r119_'+name+'.png', clip: box, captureBeyondViewport: true });
  }
  await browser.close();
  console.log('ok');
})();
