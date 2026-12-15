import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded'});
await new Promise(r=>setTimeout(r,8000));
console.log(await p.evaluate(()=>[...document.querySelectorAll('.node')].map(g=>{
  const r=g.querySelector('rect').getAttribute.bind(g.querySelector('rect'));
  return g.dataset.id+' w='+(+r('width')).toFixed(0)+' h='+(+r('height')).toFixed(0)+' x='+(+r('x')).toFixed(0)+' y='+(+r('y')).toFixed(0);
}).join('\n')));
await b.close();
