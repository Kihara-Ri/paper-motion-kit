// Usage: CHROME=/path/to/chrome node tests/advisor.cjs [url]   (the studio must be running)
const assert=require('node:assert/strict'),os=require('node:os'),path=require('node:path');
const {chromium}=require('playwright');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME});
  try{
    const p=await browser.newPage({viewport:{width:1280,height:860}});
    const errors=[];p.on('pageerror',e=>errors.push(e.message));
    await p.emulateMedia({reducedMotion:'reduce'});
    const ready=async()=>{
      await p.waitForFunction(()=>document.querySelector('#ready').textContent==='已生成'&&
        !document.querySelector('#assessment').hidden&&!document.querySelector('#recheck').disabled,null,{timeout:90000});
      console.log(await p.textContent('#verdict'),'/',await p.textContent('#recommend'));
    };
  // importing is asynchronous: wait for the new job, not for the previous picture's "ready"
  const bring=async names=>{const before=await p.evaluate(()=>revision);
    await p.setInputFiles('#files',names.map(n=>`papermotion/studio/${n}.png`));
    await p.waitForFunction(r=>revision!==r,before);await ready()};
    await p.goto(process.argv[2]||'http://127.0.0.1:4175/');await ready();
    await p.click('#qualityLink');
    assert.ok(await p.isVisible('#check'));assert.ok(await p.isHidden('#make'));
    await p.screenshot({path:path.join(os.tmpdir(),'advisor-desktop.png')});
    await bring(['whale0','whale1','whale2']);
    await p.click('nav [data-tab=check]');await p.click('#data summary');
    assert.equal(await p.locator('#choices tr').count(),5);assert.equal(await p.locator('figure').count(),3);
    await p.locator('#choices button').nth(1).click();
    assert.ok(await p.isVisible('#choiceLabel'));
    await p.click('#apply');await ready();
    assert.match(await p.textContent('#explain'),/挪了 -0\.295/);assert.ok(await p.isVisible('#check'));
    await p.click('#undo');await ready();
    assert.match(await p.textContent('#explain'),/挪了 0\.000/);assert.ok(await p.isHidden('#undo'));
    await p.click('#recheck');await ready();
    await bring(['whale0','whale0','whale1']);
    assert.equal(await p.locator('figcaption p.bad').count(),1);            // repeated frame is reported
    await p.setViewportSize({width:375,height:812});
    await p.click('[data-film=custom]');await ready();await p.click('nav [data-tab=check]');
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await p.locator('#choices button').nth(1).click();await p.click('#apply');await ready();
    assert.equal(await p.inputValue('#pitch'),'2.4');
    await p.click('#undo');await ready();assert.equal(await p.inputValue('#pitch'),'3');
    await p.click('nav [data-tab=make]');
    await p.click('#first [data-kind=rotate]');await p.click('#second [data-kind=view]');await ready();
    await p.click('nav [data-tab=check]');
    assert.equal(await p.locator('figure').count(),6);
    await p.locator('figcaption button').nth(4).click();
    assert.ok(await p.isVisible('#make'));
    assert.equal(await p.getAttribute('#groups [data-group="1"]','aria-pressed'),'true');
    assert.equal(await p.getAttribute('[data-view=full]','aria-pressed'),'true');
    assert.ok(await p.locator('.stop').nth(1).evaluate(b=>b.classList.contains('on')));
    assert.deepEqual(errors,[]);console.log('advisor ok');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
