import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
const errs=[]; p.on('pageerror',e=>errs.push(e.message));
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded',timeout:40000});
await new Promise(r=>setTimeout(r,8000));

const a = await p.evaluate(()=>({
  tabAll: document.getElementById('c-all').textContent,
  tabAbroad: document.getElementById('c-abroad').textContent,
  stats: document.getElementById('stats').innerText.replace(/\n/g,' | '),
  nodes: document.querySelectorAll('.node').length,
  title: document.getElementById('list-title').textContent,
}));
console.log('TAB=内外盘 ', a);

// 切到仅外盘
await p.click('#tabs button[data-scope="abroad"]');
await new Promise(r=>setTimeout(r,900));
const c = await p.evaluate(()=>({
  stats: document.getElementById('stats').innerText.replace(/\n/g,' | '),
  nodes: document.querySelectorAll('.node').length,
  ids: [...document.querySelectorAll('.node')].map(n=>n.dataset.id).join(','),
  title: document.getElementById('list-title').textContent,
  listRows: document.querySelectorAll('.row').length,
  onTab: [...document.querySelectorAll('#tabs button')].find(b=>b.classList.contains('on')).dataset.scope,
}));
console.log('TAB=仅外盘 ', c);
console.log('errors:', errs.length?errs:'none');
await p.screenshot({path:'_tmp_px/tab_abroad.png'});

// 切回
await p.click('#tabs button[data-scope="all"]');
await new Promise(r=>setTimeout(r,900));
const d = await p.evaluate(()=>({nodes:document.querySelectorAll('.node').length, onTab:[...document.querySelectorAll('#tabs button')].find(b=>b.classList.contains('on')).dataset.scope}));
console.log('切回内外盘', d);
await p.screenshot({path:'_tmp_px/tab_all.png'});
await b.close();
