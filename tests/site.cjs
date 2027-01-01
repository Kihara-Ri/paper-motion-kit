// The published page: no server, Python runs in the browser. Usage:
//   python site/build.py build/site && CHROME=/path/to/chrome node tests/site.cjs [url]
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),http=require('node:http'),path=require('node:path');
(async()=>{
const root=path.resolve('build/site'),kinds={html:'text/html',js:'text/javascript',mjs:'text/javascript',css:'text/css',json:'application/json',wasm:'application/wasm',png:'image/png',webp:'image/webp'};
const files=http.createServer((q,r)=>{              // a plain file host under a sub-path, like GitHub Pages
  const u=decodeURIComponent(q.url.split('?')[0]),f=path.join(root,u.replace(/^\/kit\//,'')||'index.html');
  if(q.method!=='GET'||!u.startsWith('/kit/')||!f.startsWith(root)||!fs.existsSync(f)){r.writeHead(404);return r.end()}
  r.writeHead(200,{'Content-Type':kinds[f.split('.').pop()]||'application/octet-stream'});fs.createReadStream(f).pipe(r);
});
await new Promise(r=>files.listen(0,'127.0.0.1',r));
const url=process.argv[2]||`http://127.0.0.1:${files.address().port}/kit/`,home=new URL(url).origin;
const browser=await chromium.launch({executablePath:process.env.CHROME});
try{
  const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
  page.on('request',r=>{if(!/^(data|blob):/.test(r.url())&&(r.method()!=='GET'||!r.url().startsWith(home)))errors.push('left the site: '+r.method()+' '+r.url())});
  const ready=()=>page.waitForFunction(()=>['已生成','未更新'].includes(document.getElementById('ready').textContent),null,{timeout:90000});
  const checked=()=>page.waitForFunction(()=>!document.getElementById('assessment').hidden,null,{timeout:90000});
  const t=Date.now();
  await page.goto(url);await page.waitForFunction(()=>state?.frames);console.log('first picture',Date.now()-t,'ms');
  await ready();assert.equal(await page.textContent('#ready'),'已生成');console.log('ready to print',Date.now()-t,'ms');
  await checked();console.log('checked',Date.now()-t,'ms');
  assert.equal(await page.locator('#shelf button').count(),6);assert.ok(await page.isVisible('#shelf .add'));   // examples only
  const pull=async(sel,name)=>{const w=page.waitForEvent('download',{timeout:60000});await page.click(sel);const d=await w;assert.match(d.suggestedFilename(),name);return fs.readFileSync(await d.path())};
  const jpg=await pull('#download',/^13-山手线-KG\.jpg$/);assert.equal(jpg.readUInt16BE(0),0xFFD8);
  await page.click('#sizes [data-size=hagaki]');
  assert.ok(await page.isVisible('#lawsonPreset'));
  await page.click('#lawsonPreset');
  assert.match(await page.textContent('#scaleReadout'), /93.8712%.*1.88343/);
  const hagaki=await pull('#download',/^13-山手线-hagaki\.jpg$/);
  assert.equal(hagaki.readUInt16BE(0),0xFFD8);
  await page.fill('#ruler','84');assert.ok(await page.isDisabled('#download'));
  await page.click('#lawsonPreset');
  const cal=await pull('#calibrate',/^校准片-hagaki\.zip$/);assert.equal(cal.subarray(0,2).toString(),'PK');
  await page.click('#sizes [data-size=KG]');assert.equal(await page.inputValue('#ruler'),'100');
  await page.click('#sizes [data-size=hagaki]');assert.ok(Math.abs(Number(await page.inputValue('#ruler'))-93.87124536811292)<1e-8);
  await page.click('#sizes [data-size=KG]');
  await page.click('#paperCatalog summary');
  await page.selectOption('#paperCategory','photo');await page.selectOption('#paperRegion','na');
  assert.equal(await page.locator('#paperSizeSelect option[value="4x6"]').count(),1);
  assert.equal(await page.locator('#paperSizeSelect option[value="hagaki"]').count(),0);
  await page.selectOption('#paperSizeSelect','4x6');
  assert.match(await page.textContent('#paperSelectedSpecs'),/152.4 × 101.6 mm.*1800 × 1200 px/);
  const us=await pull('#download',/^13-山手线-4x6\.jpg$/);
  assert.equal(us.readUInt16BE(0),0xFFD8);
  const dims=await page.evaluate(async bytes=>{
    const bmp=await createImageBitmap(new Blob([new Uint8Array(bytes)],{type:'image/jpeg'}));
    const dims=[bmp.width,bmp.height];bmp.close();return dims;
  },Array.from(us));
  assert.deepEqual(dims,[1800,1200]);
  await page.selectOption('#paperCategory','paper');await page.selectOption('#paperRegion','iso');
  await page.selectOption('#paperSizeSelect','ISO-B5');assert.match(await page.textContent('#paperSelectedSpecs'),/250 × 176 mm/);
  await page.selectOption('#paperRegion','jp');await page.selectOption('#paperSizeSelect','JIS-B5');assert.match(await page.textContent('#paperSelectedSpecs'),/257 × 182 mm/);
  await page.selectOption('#paperRegion','iso');await page.selectOption('#paperSizeSelect','A7');
  assert.match(await page.textContent('#rulerLabel'),/50 mm/);assert.equal(await page.inputValue('#ruler'),'50');
  await page.fill('#ruler','47');assert.match(await page.textContent('#scaleReadout'),/94.0000%/);
  assert.equal((await pull('#calibrate',/^校准片-A7\.zip$/)).subarray(0,2).toString(),'PK');
  await page.click('#sizes [data-size=KG]');assert.equal(await page.inputValue('#ruler'),'100');
  await page.click('#paperCatalog summary');
  const pdf=await pull('#pdf',/^山手线 A4\.pdf$/);assert.equal(pdf.subarray(0,5).toString(),'%PDF-');
  const zip=await pull('#bundle',/\.zip$/);assert.equal(zip.subarray(0,2).toString(),'PK');
  if(process.env.OUT){fs.writeFileSync(process.env.OUT+'/site.pdf',pdf);fs.writeFileSync(process.env.OUT+'/site.zip',zip)}

  // own pictures, then every kind of film
  const shots=[0,1,2].map(i=>path.resolve(`papermotion/studio/sumo${i}.png`));
  await page.setInputFiles('#files',shots);await page.waitForFunction(()=>document.getElementById('title').textContent==='我的动画');await ready();
  assert.equal(await page.textContent('#ready'),'已生成');
  const modes=['slide','rotate','view','nested','slide-rotate','rotate-slide','view-slide','slide-view','rotate-view','view-rotate'];
  const got=await page.evaluate(async modes=>{
    const cards=[0,1,2].map(i=>`cards/13-${i}.png`),out={};
    for(const mode of modes){
      const settings={...defaultsFor(),mode},two=mode==='nested'||mode.includes('-');
      const r=await (await request('/render',{settings,frames:two?[...cards,...cards]:cards})).json();
      out[mode]=Object.keys(r.layers).length;
    }
    return out;
    function defaultsFor(){return Object.fromEntries(Object.entries(defaults).map(([k,v])=>[k,k.toLowerCase().includes('formula')?v:+v]))}
  },modes);
  assert.deepEqual(got,Object.fromEntries(modes.map((m,i)=>[m,i<3?2:3])));
  await assert.rejects(page.evaluate(()=>request('/render',{settings:{mode:'slide',pitch:-1},frames:[]})),/./);
  await page.click('[data-film=custom]');await ready();assert.equal(await page.textContent('#ready'),'已生成');
  await page.reload();await ready();assert.ok(await page.isHidden('#alert'));
  await page.setViewportSize({width:375,height:812});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.click('#paperCatalog summary');
  await page.selectOption('#paperCategory','photo');await page.selectOption('#paperRegion','oceania');
  await page.selectOption('#paperSizeSelect','5x7');
  assert.match(await page.textContent('#paperSelectedSpecs'),/177.8 × 127 mm/);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);console.log('site ok');
}finally{await browser.close();files.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
