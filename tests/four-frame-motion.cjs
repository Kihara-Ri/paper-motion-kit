const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {drag, signature, still, watchZoom} = require("./camera-motion.cjs");

// Compare the visible lens through the actual slits with a separately positioned
// copy of the printer's bitmap, without using the preview's rendering functions.
async function checkLens(canvas, distance) {
  const {error, red, samples} = await canvas.evaluate(async (el,d) => {
    const p = JSON.parse(document.querySelector("#build-data").textContent);
    const box = el.getBoundingClientRect(), [x,y,w,h] = p.focusMm;
    const inset = (p.face.height-p.trimMm[1])/2;
    const margin = Math.max(11, Math.min(44, box.width*.037));
    const s = Math.min((box.width-2*margin)/w, (box.height-14)/h);
    const offsetX = box.width/2-(x+w/2)*s, offsetY = box.height/2-(y+h/2)*s;
    const ref = document.createElement("canvas");
    ref.width = el.width; ref.height = el.height;
    const c = ref.getContext("2d"), actual = el.getContext("2d");
    if (!el.testInk) {
      el.testInk = new Image(); el.testInk.src = p.image; await el.testInk.decode();
    }
    const dpr = Math.min(devicePixelRatio,3);
    c.scale(dpr,dpr);
    c.translate(offsetX+d*s,offsetY); c.scale(s,s);
    c.drawImage(el.testInk,0,0,p.width*p.pixelMm,p.height*p.pixelMm);
    const [cx,cy,rx,ry] = p.lensMm;
    let error = 0, samples = 0, red = true;
    for (const [left,,width] of p.face.holes) {
      const wx = left+width/2;
      for (let wy=cy-ry+2; wy<cy+ry-2; wy+=2) {
        if (Math.hypot((wx-d-cx)/rx,(wy-cy)/ry)>.92) continue;
        const px = Math.floor((offsetX+wx*s)*el.width/box.width);
        const py = Math.floor((offsetY+wy*s)*el.height/box.height);
        const ink = c.getImageData(px,py,1,1).data;
        const seen = actual.getImageData(px,py,1,1).data;
        for (let i=0;i<3;i++) error += Math.abs(ink[i]-seen[i]);
        const rib = actual.getImageData(Math.round(px+2*p.slitMm*s*el.width/box.width),py,1,1).data;
        red &&= rib[0]>190 && rib[1]<32 && rib[2]<32;
        samples++;
      }
    }
    return {samples, red, error:error/(3*samples)};
  },distance);
  assert.ok(samples>90 && red && error<6, JSON.stringify({samples,red,error,distance}));
}

async function web(browser, url, width, motion) {
  const touch = width<500;
  const page = await browser.newPage({viewport:{width,height:870}, hasTouch:touch,
    deviceScaleFactor:2, reducedMotion:motion});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  try {
    await page.goto(url);
    const slider = page.locator("#pull:enabled"), view = page.locator("#view"), label = page.locator("#phase");
    await slider.waitFor(); await still(page);
    assert.equal(await page.locator("#focus").getAttribute("aria-pressed"),"true");
    assert.equal(Number(await slider.getAttribute("max")).toFixed(2),"3.03");
    assert.equal(await page.locator(".actions button:visible").count(),0);
    const frames = new Map(), positions = [0,.51,1.01,1.52,2.02,2.51,3.03];
    const names = ["闭合","闭合 → 微开","微开","微开 → 半开","半开","半开 → 露花","露花"];
    for (const [i,d] of positions.entries()) {
      await slider.fill(String(d));
      assert.equal(await label.textContent(),names[i]);
      await checkLens(view,d);
      frames.set(d,await signature(view));
    }
    assert.equal(new Set(frames.values()).size,positions.length);
    for (const d of positions.toReversed()) {
      await slider.fill(String(d));
      assert.equal(await signature(view),frames.get(d));
    }
    const rect = await view.boundingBox();
    const magnification = Math.min(440,rect.width*.43)/3.03;
    await drag(page,{x:rect.x+rect.width*.38,y:rect.y+rect.height*.5},magnification,
      [.51,1.01,2.02,3.06,1.01,.65],touch,3.03, async d => {
        try {
          await page.waitForFunction(mm=>Math.abs(Number(document.querySelector("#pull").value)-mm)<.035,
            d,{timeout:2000});
        } catch {
          assert.fail("fine drag at "+d+" mm reads "+(await slider.inputValue())+" on "+width+" px");
        }
    });
    const parked = await slider.inputValue(), picture = await signature(view);
    await page.waitForTimeout(225);
    assert.equal(await signature(view),picture); assert.equal(await slider.inputValue(),parked);
    await slider.press("End"); assert.equal(await label.textContent(),"露花");
    await slider.press("ArrowLeft"); assert.equal(await slider.inputValue(),"3.02");
    await watchZoom(page,page.locator("#wide"),motion);
    assert.equal(await slider.inputValue(),"3.02"); assert.equal(await slider.getAttribute("max"),"180");
    for (const [d,name] of [[4.04,"闭合"],[5.05,"微开"],[6.06,"半开"],[7.07,"露花"],[110,"镜头已出套"],[180,"整张取出"]]) {
      await slider.fill(String(d)); assert.ok((await label.textContent()).includes(name));
    }
    await slider.fill("5.05"); await watchZoom(page,page.locator("#focus"),motion);
    assert.equal(await slider.inputValue(),"5.05");
    assert.equal(Number(await slider.getAttribute("min")).toFixed(2),"4.04");
    await slider.press("End"); assert.equal(await label.textContent(),"露花");
    const value = await slider.inputValue();
    await page.setViewportSize({width:320,height:730});
    assert.equal(await slider.inputValue(),value);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth));
    await page.setViewportSize({width,height:870});
    assert.deepEqual(errors,[]);
  } finally { await page.close(); }
}

async function inline(browser,width,motion,wrapper) {
  const page=await browser.newPage({viewport:{width,height:720},hasTouch:width<400,reducedMotion:motion});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  try {
    if (wrapper) await page.goto(pathToFileURL(path.resolve(wrapper)).href);
    else {
      await page.setContent('<iframe style="border:0;width:100%;height:500px" sandbox="allow-scripts"></iframe>');
      const fragment=fs.readFileSync("visualizations/four-frame-shutter.html","utf8");
      await page.locator("iframe").evaluate((frame,html)=>{frame.srcdoc=html;},fragment);
    }
    const root=page.frameLocator("iframe").locator("#four-frame-shutter"), svg=root.locator(".card-view");
    const slider=root.getByRole("slider"), phase=root.locator("[data-phase]");
    const paper=svg.locator("[data-insert]"), face=svg.locator(":scope > path").last();
    const mask=await face.getAttribute("d"), start=await svg.getAttribute("viewBox");
    for (const [d,label] of [[0,"闭合"],[1.01,"微开"],[1.52,"微开 → 半开"],[2.02,"半开"],[3.03,"露花"],[0,"闭合"]]) {
      await slider.fill(String(d)); assert.equal(await phase.textContent(),label);
      assert.equal(await paper.getAttribute("transform"),"translate("+d+" 1.5)");
      assert.equal(await face.getAttribute("d"),mask); assert.equal(await svg.getAttribute("viewBox"),start);
      assert.equal(await svg.locator("image").count(),1);
    }
    const stage=await svg.boundingBox(), sx=stage.x+stage.width*.38, sy=stage.y+stage.height*.52;
    const dx=Math.min(440,stage.width*.43)*.5;
    if (width<400) {
      const session=await page.context().newCDPSession(page);
      for (const [type,points] of [["touchStart",[{x:sx,y:sy}]],["touchMove",[{x:sx+dx,y:sy}]],["touchEnd",[]]])
        await session.send("Input.dispatchTouchEvent",{type,touchPoints:points});
      await session.detach();
    } else {
      await page.mouse.move(sx,sy); await page.mouse.down(); await page.mouse.move(sx+dx,sy,{steps:7}); await page.mouse.up();
    }
    assert.ok(Math.abs(Number(await slider.inputValue())-1.515)<.04);
    await root.getByRole("button",{name:"整卡抽拉"}).click();
    await slider.fill("4.04"); assert.equal(await phase.textContent(),"闭合");
    await slider.press("End"); assert.match(await phase.textContent(),/整张取出/);
    await page.waitForTimeout(360);
    assert.notEqual(await svg.getAttribute("viewBox"),start);
    await root.getByRole("button",{name:"镜头近看"}).click();
    assert.equal(await slider.inputValue(),"180");
    assert.ok(await root.evaluate(el=>el.ownerDocument.documentElement.scrollWidth<=el.ownerDocument.defaultView.innerWidth));
    assert.deepEqual(errors,[]);
  } finally {await page.close();}
}

(async()=>{
  const target=process.argv[2]||"build/camera-shutter/preview.html";
  const url=/^https?:/.test(target)?target:pathToFileURL(path.resolve(target)).href;
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const motion of ["no-preference","reduce"]) {
      for (const width of [1120,390]) { await web(browser,url,width,motion); console.log("web",width,motion); }
      for (const width of [736,320]) { await inline(browser,width,motion,process.argv[3]); console.log("inline",width,motion); }
    }
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
