import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({
  executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',
  headless:'new', args:['--no-proxy-server','--disable-gpu'], defaultViewport:{width:1680,height:940}});
const p = await b.newPage();
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded',timeout:40000});
await new Promise(r=>setTimeout(r,7000));

const d = await p.evaluate(()=>{
  const rows=[];
  for (const g of document.querySelectorAll('.node')){
    const rects=[...g.querySelectorAll('rect')];
    const texts=[...g.querySelectorAll('text')];
    if (rects.length<1) continue;
    const base=rects[0];
    const bx=+base.getAttribute('x'), by=+base.getAttribute('y');
    const bw=+base.getAttribute('width'), bh=+base.getAttribute('height');

    const isBadgeTxt = t=>/^[■●‖⏸]/.test((t.textContent||'').trim());
    const badgeRect = rects[1]||null;
    const mainTexts = texts.filter(t=>!isBadgeTxt(t));
    const badgeTex  = texts.filter(isBadgeTxt);

    // 主文字最低点
    let mainBottom = -Infinity;
    for (const t of mainTexts){
      try{ const bb=t.getBBox(); mainBottom=Math.max(mainBottom, bb.y+bb.height); }catch(e){}
    }
    // 胶囊顶部
    let capTop = null, capBottom=null;
    if (badgeRect){
      capTop = +badgeRect.getAttribute('y');
      capBottom = capTop + (+badgeRect.getAttribute('height'));
    } else if (badgeTex.length){
      try{ const bb=badgeTex[0].getBBox(); capTop=bb.y; capBottom=bb.y+bb.height; }catch(e){}
    }

    let gap = null;
    if (capTop!==null && mainBottom>-Infinity) gap = +(capTop - mainBottom).toFixed(2);

    // 主文字是否越出方框
    let mainOut=false;
    for (const t of mainTexts){
      try{ const bb=t.getBBox();
        if (bb.x < bx-1 || bb.y < by-1 || bb.x+bb.width > bx+bw+1 || bb.y+bb.height > by+bh+1) mainOut=true;
      }catch(e){}
    }
    rows.push({id:g.dataset.id, w:+bw.toFixed(0), h:+bh.toFixed(0), nMain:mainTexts.length,
      hasCap:!!capTop||capTop===0, gap, mainOut,
      capLabel: badgeTex.map(t=>t.textContent).join('')});
  }
  return rows;
});

console.log('块数', d.length);
const crowded = d.filter(x=>x.gap!==null && x.gap<1.5);
console.log('主文字与胶囊间距 <1.5px 的块:', crowded.length ? crowded.map(x=>`${x.id} gap=${x.gap}`):'无');
console.log('主文字越出方框:', d.filter(x=>x.mainOut).map(x=>x.id).join(',')||'无');
const noCap = d.filter(x=>!x.hasCap);
console.log('无状态标记的块:', noCap.length? noCap.map(x=>x.id):'无');
console.log('');
console.log('状态分布:', d.reduce((a,x)=>{const k=x.capLabel||'(无)'; a[k]=(a[k]||0)+1; return a;},{}));
console.log('间隙最小5个:', d.filter(x=>x.gap!==null).sort((a,b)=>a.gap-b.gap).slice(0,5).map(x=>`${x.id}:${x.gap}px`).join('  '));
await b.close();
