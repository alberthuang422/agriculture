import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded'});
await new Promise(r=>setTimeout(r,8000));
const drawn=await p.evaluate(()=>[...document.querySelectorAll('.node')].map(n=>n.dataset.id));
console.log('drawn', drawn.length, drawn.join(','));
console.log('missing:', await p.evaluate(()=>{
  const s=window.STATE&&window.STATE.snap; return s? 'has-state':'no-state';
}));
const stats=await p.$eval('#stats',e=>e.innerText.replace(/\n/g,' | '));
console.log('stats:',stats);
console.log('listrows:', await p.$$eval('.row',n=>n.length));
await b.close();
