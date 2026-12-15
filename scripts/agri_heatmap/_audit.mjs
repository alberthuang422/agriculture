import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded',timeout:40000});
await new Promise(r=>setTimeout(r,9000));

const rep = await p.evaluate(()=>{
  const nodes=[...document.querySelectorAll('.node')];
  const info=nodes.map(g=>{
    const rect=g.querySelector('rect');
    const r={x:+rect.getAttribute('x'),y:+rect.getAttribute('y'),w:+rect.getAttribute('width'),h:+rect.getAttribute('height')};
    const texts=[...g.querySelectorAll('text')].map(t=>{
      const bb=t.getBBox();
      return {txt:t.textContent, bw:+bb.width.toFixed(1), bh:+bb.height.toFixed(1),
              ox:+(bb.x-(r.x+r.w/2)).toFixed(1), oy:+(bb.y-r.y).toFixed(1),
              fits: bb.x>=r.x-0.5 && bb.x+bb.width<=r.x+r.w+0.5 && bb.y>=r.y-0.5 && bb.y+bb.height<=r.y+r.h+0.5};
    });
    return {id:g.dataset.id, ...r, texts};
  });
  // overlap check
  let overlaps=0;
  for(let i=0;i<info.length;i++)for(let j=i+1;j<info.length;j++){
    const a=info[i],c=info[j];
    const ox=Math.min(a.x+a.w,c.x+c.w)-Math.max(a.x,c.x);
    const oy=Math.min(a.y+a.h,c.y+c.h)-Math.max(a.y,c.y);
    if(ox>1.5&&oy>1.5) overlaps++;
  }
  const overflow=info.filter(n=>n.texts.some(t=>!t.fits)).map(n=>({id:n.id,w:n.w,h:n.h,bad:n.texts.filter(t=>!t.fits).map(t=>t.txt)}));
  const tiny=info.filter(n=>n.w<30||n.h<14).map(n=>({id:n.id,w:+n.w.toFixed(1),h:+n.h.toFixed(1)}));
  const svg=document.querySelector('svg').getBoundingClientRect();
  return {count:info.length, overlaps, overflow, tiny, svgW:Math.round(svg.width), svgH:Math.round(svg.height),
          minW:Math.min(...info.map(n=>n.w)).toFixed(1), minH:Math.min(...info.map(n=>n.h)).toFixed(1),
          groups:[...document.querySelectorAll('.grp-label')].map(t=>t.textContent)};
});
console.log(JSON.stringify(rep,null,1));
await b.close();
