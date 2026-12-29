// An AI's plans arriving on an open page. Starts its own studio with an empty plan folder.
// Usage: CHROME=/path/to/chrome node tests/plans.cjs
const {chromium}=require('playwright'),assert=require('node:assert/strict'),{spawn}=require('node:child_process');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),readline=require('node:readline');
(async()=>{
const folder=fs.mkdtempSync(path.join(os.tmpdir(),'pmk-plans-')),port=4197,py='.venv/bin/python';
const env={...process.env,PAPER_MOTION_PLANS:folder,PAPER_MOTION_PORT:String(port),PAPER_MOTION_NO_BROWSER:'1'};
const studio=spawn(py,['-m','papermotion','studio','--port',port],{env,stdio:['ignore','pipe','ignore']});
const ai=spawn(py,['-m','papermotion','mcp'],{env,stdio:['pipe','pipe','inherit']});
await new Promise(r=>studio.stdout.once('data',r));
const lines=readline.createInterface({input:ai.stdout})[Symbol.asyncIterator]();
const use=async(name,args={})=>{
  ai.stdin.write(JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name,arguments:args}})+'\n');
  const {result}=JSON.parse((await lines.next()).value);assert.ok(!result.isError,result.content[0].text);return JSON.parse(result.content[0].text)};
const browser=await chromium.launch({executablePath:process.env.CHROME});
try{
  const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
  const titled=t=>page.waitForFunction(t=>document.getElementById('title').textContent===t&&document.getElementById('ready').textContent==='已生成'&&!arriving&&!wipe,t,{timeout:30000});
  const pressed=sel=>page.getAttribute(sel,'aria-pressed');
  await page.goto(`http://127.0.0.1:${port}/`);await titled('山手线');await page.waitForTimeout(1700);

  // a home-made film arrives with every setting, by itself
  const wave=await use('show_plan',{title:'弧线狐狸',note:'膜往下推。\n<b>不是标签</b>',cards:['16'],view:'full',
    settings:{mode:'slide',pitch:4,opening:.9,angle:90,count:4,formula:'16*(x-0.5)^2',width:120,height:90}});
  assert.match(wave.page,/自动|切换/);
  await titled('弧线狐狸');
  assert.deepEqual(await page.evaluate(()=>['pitch','opening','angle','count','formula','width','height'].map(id=>document.getElementById(id).value)),['4','0.9','90','4','16*(x-0.5)^2','120','90']);
  assert.equal(await pressed('[data-film=custom]'),'true');assert.equal(await pressed('[data-view=full]'),'true');
  assert.equal(await pressed('#shapes button:nth-child(4)'),'true');
  assert.equal(await page.textContent('#planNote'),'膜往下推。\n<b>不是标签</b>');
  assert.ok(page.url().endsWith('?plan='+wave.id));
  assert.equal(await page.locator('#shelf button').count(),29);

  // rotation keeps the formula it was given; two layers fill both groups
  await use('show_plan',{title:'直条转盘',cards:['20'],settings:{mode:'rotate',formula:'0',cycles:12}});await titled('直条转盘');
  assert.equal(await page.inputValue('#formula'),'0');
  await use('show_plan',{title:'换组',cards:['13','15'],settings:{mode:'rotate-view'}});await titled('换组');
  assert.ok(await page.isVisible('#secondBar'));assert.equal(await pressed('#second [data-kind=view]'),'true');
  // the owned film, including the whole-picture shift
  const own=await use('show_plan',{title:'现成的膜',cards:['14'],settings:{artShift:.295}});await titled('现成的膜');
  assert.equal(await pressed('[data-film=own]'),'true');assert.equal(await page.evaluate(()=>advisor.shift),.295);

  // the user tunes a plan; the AI reads it back, and a new plan waits instead of taking over
  await page.click(`#shelf [data-no="${wave.id}"]`);await titled('弧线狐狸');
  await page.fill('#pitch','5');await titled('弧线狐狸');await page.waitForTimeout(1800);
  let now=await use('on_screen');
  assert.deepEqual([now.open,now.title,now.settings.pitch,now.plan,now.changed_by_user],[true,'弧线狐狸',5,wave.id,true]);
  await use('show_plan',{title:'新来的',cards:['18']});await page.waitForSelector('#news:not([hidden])');
  assert.equal(await page.textContent('#title'),'弧线狐狸');assert.equal(await page.inputValue('#pitch'),'5');
  await page.click('#newsLater');assert.ok(await page.isHidden('#news'));
  await page.click('#planReset');await titled('弧线狐狸');assert.equal(await page.inputValue('#pitch'),'4');
  await page.fill('#pitch','6');await use('plans',{id:own.id,show:true});await page.click('#newsShow');await titled('现成的膜');

  // updating in place, the address after a reload, a fresh page, and putting one away
  const again=await use('show_plan',{title:'第二版',cards:['20'],replace:own.id});await titled('第二版');assert.equal(again.id,own.id);
  await page.reload();await titled('第二版');
  const wait=page.waitForEvent('download');await page.click('#download');assert.equal((await wait).suggestedFilename(),'第二版 A4.pdf');
  await page.click('#planRemove');await titled('山手线');
  await page.waitForFunction(id=>!document.querySelector(`#shelf [data-no="${id}"]`),own.id);
  assert.ok(page.url().endsWith('/'));assert.ok(await page.isHidden('#plan'));
  await page.setViewportSize({width:375,height:812});await page.click(`#shelf [data-no="${wave.id}"]`);await titled('弧线狐狸');
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);console.log('plans ok');
}finally{await browser.close();ai.stdin.end();studio.kill();fs.rmSync(folder,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exitCode=1});
