import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({
  executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',
  headless:'new', args:['--no-proxy-server','--disable-gpu'], defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
const errs=[];
p.on('pageerror',e=>errs.push(e.message));
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded',timeout:40000});
await new Promise(r=>setTimeout(r,9000));
await p.screenshot({path:'_tmp_px/heatmap.png'});
console.log('errors:',errs.length?errs:'none');
console.log('stats:',await p.$eval('#stats',e=>e.innerText.replace(/\n/g,' | ')));
console.log('nodes:',await p.$$eval('.node',n=>n.length));
console.log('missing check:', await p.evaluate(()=>{
  const ids=[...document.querySelectorAll('.node')].map(n=>n.dataset.id);
  return ids.join(',');
}));
await b.close();
