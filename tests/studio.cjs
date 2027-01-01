// Usage: CHROME=/path/to/chrome node tests/studio.cjs [url]   (the studio must be running)
// Needs an empty plan folder: PAPER_MOTION_PLANS=$(mktemp -d) .venv/bin/python -m papermotion studio --port 4196
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME});
const shot=name=>path.join(os.tmpdir(),name);
try{
const page=await browser.newPage({viewport:{width:1440,height:900}});
const errors=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/render'))errors.push(r.status()+' '+r.url())});
const ready=()=>page.waitForFunction(()=>document.getElementById('ready').textContent==='已生成');
const pixels=()=>page.locator('#stage').evaluate(el=>el.toDataURL());
const fits=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth);
const pressed=sel=>page.getAttribute(sel,'aria-pressed');
const click=async sel=>{await page.click(sel);await ready()};
const at=async(name,want)=>assert.ok((await page.textContent('#read')).startsWith(want),name+' '+await page.textContent('#read'));
const saved=async sel=>{const wait=page.waitForEvent('download');await page.click(sel);const file=await wait;
  assert.equal(await file.failure(),null);await page.waitForFunction(()=>!document.getElementById('download').disabled);
  return [file.suggestedFilename(),fs.readFileSync(await file.path())]};
  // importing is asynchronous: wait for the new job, not for the previous picture's "ready"
  const bring=async names=>{const before=await page.evaluate(()=>revision);
    await page.setInputFiles('#files',names.map(n=>`papermotion/studio/${n}.png`));
    await page.waitForFunction(r=>revision!==r,before);await ready()};
await page.emulateMedia({reducedMotion:'reduce'});
await page.goto(process.argv[2]||'http://127.0.0.1:4175/');
await ready();

// every card opens, redraws and recolours the table
const numbers=await page.locator('#shelf button').evaluateAll(list=>list.map(b=>b.dataset.no));
assert.equal(numbers.length,28);
const seen=new Set();
for(const no of numbers){
  await click(`#shelf [data-no="${no}"]`);
  assert.equal(await pressed(`#shelf [data-no="${no}"]`),'true');
  seen.add(await pixels());
  assert.equal(await page.isVisible('#tiltNote'),['07','09'].includes(no));
}
assert.equal(seen.size,28);
assert.equal(await page.locator('#shelf img').evaluateAll(list=>list.filter(i=>!i.naturalWidth).length),0);

// pulling: stops, arrow keys, dragging the card, playing
await click('#shelf [data-no="13"]');
await page.screenshot({path:shot('pmk-desktop.png')});
const first=await pixels();
await page.click('.stop >> nth=1');await at('stop','0.59');const next=await pixels();assert.notEqual(first,next);
await page.focus('#step');await page.keyboard.press('ArrowRight');await at('arrow','1.18');
await page.keyboard.press('ArrowRight');await at('wraps','0.00');assert.equal(await pixels(),first);
const box=await page.locator('#stage').boundingBox();
await page.mouse.move(box.x+200,box.y+200);await page.mouse.down();await page.mouse.move(box.x+273.3,box.y+200);await page.mouse.up();
await at('drag','0.59');
await page.click('#play');await page.waitForTimeout(500);assert.notEqual(await page.textContent('#read'),'0.59 mm');
await page.click('#play');const rest=await page.textContent('#read');await page.waitForTimeout(150);assert.equal(await page.textContent('#read'),rest);
const looks=new Set();
for(const v of ['clean','half','full','ink','mask']){await page.click(`[data-view=${v}]`);looks.add(await pixels())}
assert.equal(looks.size,5);
await page.click('#missDetails summary');await page.fill('#tilt','0.5');
assert.equal(await pressed('[data-view=mask]'),'true');
await page.click('[data-view=full]');const bent=await pixels();await page.fill('#tilt','0');assert.notEqual(bent,await pixels());

// edit the sequence
await page.click('[data-view=clean]');await page.click('.stop >> nth=0');const one=await pixels();
await page.click('#edit');await page.click('#edits div:nth-child(1) button:last-child');await ready();
await page.click('.stop >> nth=1');assert.equal(await pixels(),one);
await bring(['train0']);       // one picture replaces the one in view
assert.equal(await page.textContent('#title'),'我的动画');
await page.click('#edit');
await page.setInputFiles('#files',['train0','train1'].map(n=>`papermotion/studio/${n}.png`));
await page.waitForSelector('#alert:not([hidden])');assert.match(await page.textContent('#alert'),/正好要 3 张/);
await bring(['train2','train1','train0']);
assert.equal(await page.locator('#shelf button').count(),29);
await click('#shelf [data-no="14"]');await click('#shelf [data-no="mine"]');
assert.equal(await page.textContent('#title'),'我的动画');

// downloads for the film the user owns
await click('#shelf [data-no="13"]');
let [name,bytes]=await saved('#download');                 // one picture for one sheet
assert.equal(name,'13-山手线-KG.jpg');assert.equal(bytes.readUInt16BE(0),0xFFD8);
await click('#sizes [data-size=L]');[name,bytes]=await saved('#download');assert.equal(name,'13-山手线-L.jpg');
await click('#variants [data-variant=static]');[name,bytes]=await saved('#download');assert.equal(name,'13-山手线-L-静态.jpg');
await click('#variants [data-variant=raster]');await click('#sizes [data-size=KG]');
await click('#multi');await click('#shelf [data-no="14"]');[name,bytes]=await saved('#download');
assert.equal(name,'纸上动画-KG-2张.zip');assert.ok(bytes.includes(Buffer.from('14-两国站-KG.jpg')));
await click('#multi');
[name,bytes]=await saved('#pdf');assert.equal(name,'山手线 A4.pdf');assert.ok(bytes.subarray(0,5).equals(Buffer.from('%PDF-')));
[name,bytes]=await saved('#bundle');
for(const part of ['grid-check.pdf','studio-A4.pdf','studio-2L.pdf','studio.json'])assert.ok(bytes.includes(Buffer.from(part)),part);

// on a computer the page itself never moves; the settings panel still scrolls
for(const [width,height] of [[1864,951],[1440,900],[1280,720]]){
  await page.setViewportSize({width,height});await click('[data-film=custom]');
  await page.mouse.move(width-150,250);await page.mouse.wheel(0,3000);await page.waitForTimeout(200);
  await page.mouse.move(400,300);await page.mouse.wheel(0,600);await page.waitForTimeout(200);
  assert.deepEqual(await page.evaluate(()=>[scrollY,document.documentElement.scrollHeight-innerHeight,getComputedStyle(document.documentElement).overscrollBehaviorY]),[0,0,'none']);
  assert.ok(await page.evaluate(()=>document.querySelector('.settings').scrollTop+document.querySelector('aside').scrollTop)>300);
  assert.ok(await page.evaluate(()=>document.querySelector('#bundle').getBoundingClientRect().bottom<=innerHeight));
  await click('[data-film=own]');
}
await page.setViewportSize({width:1440,height:900});

// films made at home: every shape, bad input, more frames, large paper
await click('[data-film=custom]');
for(const b of await page.locator('#shapes button').all()){await b.click();await ready();assert.equal(await b.getAttribute('aria-pressed'),'true')}
await page.click('#formulaDetails summary');
await page.fill('#formula','1/0');await page.waitForSelector('#alert:not([hidden])');assert.ok(await page.isDisabled('#download'));
await page.fill('#formula','sin(2*pi*x)');await ready();assert.ok(await page.isHidden('#alert'));
await page.fill('#count','5');await ready();assert.equal(await page.locator('.stop').count(),5);
assert.equal(await page.inputValue('#opening'),'0.48');
await bring(['snow0','snow1','snow2','sumo0']);
assert.equal(await page.inputValue('#count'),'4');
await page.fill('#width','170');await ready();assert.ok(await page.isDisabled('[data-paper="2L"]'));assert.equal(await pressed('[data-paper=A4]'),'true');
await click('#reset');assert.equal(await page.inputValue('#width'),'145');
await page.fill('#pitch','2.7');await ready();await click('[data-film=own]');await click('[data-film=custom]');
assert.equal(await page.inputValue('#pitch'),'2.7');await click('#reset');       // custom values survive a visit to the other film

// ten ways to combine films
for(const viewport of [{width:1280,height:720},{width:375,height:812}]){
  await page.setViewportSize(viewport);
  for(const one of ['slide','rotate','view'])for(const two of ['','slide','rotate','view']){
    if(one!=='slide')await click('#second [data-kind=""]');
    await click(`#first [data-kind=${one}]`);
    if(one===two&&one!=='slide'){assert.ok(await page.isDisabled(`#second [data-kind=${two}]`));continue}
    await click(`#second [data-kind="${two}"]`);
    const kinds=[one,two];
    assert.equal(await page.isVisible('#perspective'),kinds.includes('view'));
    assert.equal(await page.isVisible('#cycleLabel'),kinds.includes('rotate'));
    assert.equal(await page.isVisible('[data-view=half]'),!kinds.includes('view')&&!kinds.includes('rotate'));
    assert.equal(await page.isVisible('#secondBar'),!!two);
    const a=await pixels();await page.click('.stop >> nth=1');const b=await pixels();assert.notEqual(a,b,one+two);
    if(two){await page.click('#groups [data-group="1"]');assert.notEqual(b,await pixels());assert.equal(await pressed('#groups [data-group="1"]'),'true')}
    assert.ok(await fits(),`${one} ${two} ${viewport.width}`);
  }
}
await click('#first [data-kind=rotate]');await click('#second [data-kind=view]');
await page.click('#groups [data-group="1"]');await click('#shelf [data-no="20"]');
assert.equal(await page.textContent('#title'),'我的动画和光圈藏花');                    // the shelf fills the group on screen
[name,bytes]=await saved('#bundle');assert.ok(bytes.includes(Buffer.from('mask2.png')));
await click('[data-film=own]');await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:shot('pmk-mobile.png'),fullPage:true});assert.ok(await fits());
assert.deepEqual(errors,[]);
console.log('studio ok');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
