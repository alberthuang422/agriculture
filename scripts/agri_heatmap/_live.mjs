import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded'});
await new Promise(r=>setTimeout(r,7000));
const a=await p.evaluate(()=>({clock:document.getElementById('clock').textContent, sb:document.querySelector('[data-id="SB"] title')?.textContent.split('\n')[1]}));
console.log('T0',a);
// 测试切换权重
await p.click('#seg button[data-w="even"]');
await new Promise(r=>setTimeout(r,600));
const ev=await p.evaluate(()=>({mode:[...document.querySelectorAll('#seg button')].find(b=>b.classList.contains('on')).dataset.w, nodes:document.querySelectorAll('.node').length, minW:Math.min(...[...document.querySelectorAll('.node rect')].map(r=>+r.getAttribute('width'))).toFixed(0)}));
console.log('even mode',ev);
await p.click('#seg button[data-w="oi"]');
await new Promise(r=>setTimeout(r,600));
// hover 联动
await p.hover('.row[data-id="M"]');
await new Promise(r=>setTimeout(r,400));
const dim=await p.evaluate(()=>document.querySelectorAll('.node.dim').length);
console.log('hover dim count (38-1=37):',dim);
await b.close();
