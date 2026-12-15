import puppeteer from 'puppeteer-core';
const b=await puppeteer.launch({executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',headless:'new',args:['--no-proxy-server','--disable-gpu'],defaultViewport:{width:1680,height:940}});
const p=await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded'});
await new Promise(r=>setTimeout(r,8000));

async function audit(label){
  const r = await p.evaluate(()=>{
    const nodes=[...document.querySelectorAll('.node')];
    const info=nodes.map(g=>{
      const rect=g.querySelector('rect');
      const R={x:+rect.getAttribute('x'),y:+rect.getAttribute('y'),w:+rect.getAttribute('width'),h:+rect.getAttribute('height')};
      const bad=[...g.querySelectorAll('text')].filter(t=>{
        const bb=t.getBBox();
        return bb.x<R.x-0.5||bb.x+bb.width>R.x+R.w+0.5||bb.y<R.y-0.5||bb.y+bb.height>R.y+R.h+0.5;
      }).map(t=>t.textContent);
      return {id:g.dataset.id,...R,bad};
    });
    let ov=0;
    for(let i=0;i<info.length;i++)for(let j=i+1;j<info.length;j++){
      const a=info[i],c=info[j];
      const ox=Math.min(a.x+a.w,c.x+c.w)-Math.max(a.x,c.x), oy=Math.min(a.y+a.h,c.y+c.h)-Math.max(a.y,c.y);
      if(ox>1.5&&oy>1.5) ov++;
    }
    // 组件覆盖完整性：面积和 vs 画布
    const svg=document.querySelector('svg').getBoundingClientRect();
    const area=info.reduce((s,n)=>s+n.w*n.h,0);
    return {count:info.length, overlaps:ov,
      overflow:info.filter(n=>n.bad.length).map(n=>({id:n.id,w:+n.w.toFixed(0),h:+n.h.toFixed(0),bad:n.bad})),
      minW:+Math.min(...info.map(n=>n.w)).toFixed(1), minH:+Math.min(...info.map(n=>n.h)).toFixed(1),
      fillPct:+(area/(svg.width*svg.height)*100).toFixed(1),
      groups:[...document.querySelectorAll('.grp-label')].map(t=>t.textContent)};
  });
  console.log(label, JSON.stringify(r,null,1));
}
await audit('内外盘:');
await p.click('#tabs button[data-scope="abroad"]');
await new Promise(r=>setTimeout(r,900));
await audit('仅外盘:');
await b.close();
