import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({
  executablePath:'C:/Users/Administrator/AppData/Local/Google/Chrome/Application/chrome.exe',
  headless:'new', args:['--no-proxy-server','--disable-gpu'], defaultViewport:{width:1680,height:940}});
const p = await b.newPage();
const errs=[]; p.on('pageerror',e=>errs.push(e.message));
await p.goto('http://127.0.0.1:8787/',{waitUntil:'domcontentloaded',timeout:40000});
await new Promise(r=>setTimeout(r,8000));

const r = await p.evaluate(()=>{
  const out=[];
  for (const g of document.querySelectorAll('.node')){
    const id=g.dataset.id;
    const rect=g.querySelector('rect');
    if(!rect) continue;
    const nb={x:+rect.getAttribute('x'),y:+rect.getAttribute('y'),w:+rect.getAttribute('width'),h:+rect.getAttribute('height')};
    // badge = 第二个 rect（胶囊底），或 text 以 ■/● 开头
    const rects=g.querySelectorAll('rect');
    const texts=[...g.querySelectorAll('text')];
    const badgeRect = rects.length>1 ? rects[1] : null;
    const badgeText = texts.find(t=>/^[■●‖⏸]/.test((t.textContent||'').trim())) || null;
    // 主文字（居中的那几行）是否与胶囊重叠
    let overlap=false, overlapDetail='';
    if (badgeRect){
      const bx=+badgeRect.getAttribute('x'), by=+badgeRect.getAttribute('y');
      const bw=+badgeRect.getAttribute('width'), bh=+badgeRect.getAttribute('height');
      for (const t of texts){
        if (t===badgeText) continue;
        // 排除 badge 自身的符号文字（用 ■ ● ‖ 开头的都属于标记，不算主文字）
        if (/^[■●‖⏸]/.test((t.textContent||'').trim())) continue;
        try{
          const box=t.getBBox();
          const ix = Math.min(box.x+box.width, bx+bw) - Math.max(box.x, bx);
          const iy = Math.min(box.y+box.height, by+bh) - Math.max(box.y, by);
          if (ix>0.5 && iy>0.5){ overlap=true; overlapDetail=t.textContent+' ix='+ix.toFixed(1)+' iy='+iy.toFixed(1); }
        }catch(e){}
      }
    }
    // 胶囊是否越出方框
    let outBox=false;
    if (badgeRect){
      const bx=+badgeRect.getAttribute('x'), by=+badgeRect.getAttribute('y');
      const bw=+badgeRect.getAttribute('width'), bh=+badgeRect.getAttribute('height');
      outBox = bx < nb.x-0.5 || by < nb.y-0.5 || bx+bw > nb.x+nb.w+0.5 || by+bh > nb.y+nb.h+0.5;
    }
    out.push({id, w:+nb.w.toFixed(1), h:+nb.h.toFixed(1),
      hasBadge:!!badgeRect, badgeTxt: badgeText?badgeText.textContent:'',
      overlap, overlapDetail, outBox});
  }
  return out;
});

const withBadge=r.filter(x=>x.hasBadge).length;
const onlySym=r.filter(x=>!x.hasBadge && x.badgeTxt).length;
const none=r.filter(x=>!x.hasBadge && !x.badgeTxt).length;
console.log('total', r.length, '| 完整胶囊', withBadge, '| 仅符号', onlySym, '| 无标记', none);
console.log('重叠:', r.filter(x=>x.overlap).map(x=>x.id+':'+x.overlapDetail));
console.log('越界:', r.filter(x=>x.outBox).map(x=>x.id));
console.log('无标记的块:', r.filter(x=>!x.hasBadge && !x.badgeTxt).map(x=>x.id+'('+x.w+'x'+x.h+')'));
console.log('errors:', errs.length?errs:'none');
await b.close();
