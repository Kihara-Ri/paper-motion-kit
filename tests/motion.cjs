// Transitions, with motion allowed. Usage: CHROME=/path/to/chrome node tests/motion.cjs [url]
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME});
try{
for(const viewport of [{width:1440,height:900},{width:375,height:812}]){
  const page=await browser.newPage({viewport});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{                       // note where every sliding card starts and ends
    const animate=Element.prototype.animate;window.moves=[];
    Element.prototype.animate=function(frames,o){
      const x=f=>f.transform==='none'?0:parseFloat(/translateX\((.*?)px/.exec(f.transform)?.[1]);
      if(this.matches('.ghost,#stage')&&/translateX/.test(frames[0].transform+frames[1].transform))
        window.moves.push([this.className==='ghost'?'old':'new',Math.sign(x(frames[0])),Math.sign(x(frames[1]))]);
      return animate.call(this,frames,o);
    };
  });
  const settle=()=>page.waitForFunction(()=>document.getElementById('ready').textContent==='已生成'&&!wipe&&!arriving&&!playing&&
    !document.querySelector('.ghost')&&!document.getElementById('stage').getAnimations().length,null,{timeout:60000});
  const moves=()=>page.evaluate(()=>window.moves.splice(0));
  const pixels=()=>page.locator('#stage').evaluate(el=>el.toDataURL());
  const pick=no=>page.evaluate(no=>document.querySelector(`#shelf [data-no="${no}"]`).click(),no);
  await page.goto(process.argv[2]||'http://127.0.0.1:4175/');await page.waitForTimeout(400);await settle();
  await moves();

  await pick('16');await settle();assert.deepEqual(await moves(),[['old',0,-1],['new',1,0]]);       // later card
  await pick('14');await settle();assert.deepEqual(await moves(),[['old',0,1],['new',-1,0]]);       // earlier card
  await pick('14');await settle();assert.deepEqual(await moves(),[]);
  await page.evaluate(()=>{for(const no of ['15','18','20','03'])document.querySelector(`#shelf [data-no="${no}"]`).click()});
  await settle();assert.equal(await page.textContent('#title'),await page.textContent('#shelf [data-no="03"]'));
  assert.equal(await page.locator('#stage').evaluate(el=>getComputedStyle(el).visibility),'visible');

  // the film: a mixed picture on the way, exactly the still picture at the end
  const still={};
  for(const v of ['clean','half','full','ink','mask'])still[v]=await page.evaluate(v=>{const old=view;view=v;draw();const p=canvas.toDataURL();view=old;draw();return p},v);
  for(const v of ['half','full','mask','clean','full','ink','half','clean']){
    const mid=await page.evaluate(v=>new Promise(done=>{look(v);const wait=()=>!wipe?done(null):wipe.k>.2&&wipe.k<.9?done(canvas.toDataURL()):requestAnimationFrame(wait);wait()}),v);
    await settle();assert.equal(await pixels(),still[v],v);
    if(mid)assert.notEqual(mid,still[v],v);
  }
  await page.evaluate(()=>{look('full');look('half');look('clean');look('full')});await settle();assert.equal(await pixels(),still.full);

  // pulling to a stop passes through the positions between
  const path=await page.evaluate(()=>new Promise(done=>{const seen=[];document.querySelectorAll('.stop')[2].click();
    const t=performance.now(),f=()=>{seen.push(phase());performance.now()-t<900?requestAnimationFrame(f):done(seen)};f()}));
  assert.ok(Math.abs(path.at(-1)-2/3)<.001);assert.ok(path.some(v=>v>.05&&v<.6)||path.length<6);

  // pages, including going back before the first move has finished
  await page.click('nav [data-tab=check]');await page.waitForSelector('#check:not([hidden])');
  await page.evaluate(()=>{for(const t of ['make','check','make'])document.querySelector(`nav [data-tab=${t}]`).click()});
  await page.waitForFunction(()=>!document.querySelector('#make').hidden&&document.querySelector('#check').hidden);
  await page.waitForTimeout(700);

  // changing film while a card is on its way, and a broken formula, both leave a visible card
  await pick('22');await page.evaluate(()=>document.querySelector('[data-film=custom]').click());await settle();
  await page.evaluate(()=>{const f=document.getElementById('formula');f.value='1/0';f.oninput()});await pick('05');
  await page.waitForSelector('#alert:not([hidden])');
  assert.equal(await page.locator('#stage').evaluate(el=>getComputedStyle(el).visibility),'visible');
  await page.evaluate(()=>document.getElementById('reset').click());await settle();
  await page.evaluate(()=>document.querySelector('#second [data-kind=view]').click());await settle();
  await page.evaluate(()=>document.querySelector('#groups [data-group="1"]').click());await page.waitForFunction(()=>track()===1&&+document.getElementById('group').value===.5);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);await page.close();
}
console.log('motion ok');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
