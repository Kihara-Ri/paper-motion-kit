const assert = require("node:assert/strict");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {closedFace} = require("./preview-motion.cjs");
const {colours, drag, signature, still} = require("./camera-motion.cjs");

async function check(browser, url, width, motion) {
  const touch = width < 500;
  const page = await browser.newPage({viewport:{width,height:850}, deviceScaleFactor:2,
    hasTouch:touch, reducedMotion:motion});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  try {
    await page.goto(url);
    await page.waitForSelector("#travel:enabled");
    await page.evaluate(() => document.fonts.ready);
    const canvas = page.locator("#view"), slider = page.locator("#pull"), phase = page.locator("#phase");
    const step = page.locator("#frame"), action = page.locator("#travel");
    const distance = () => slider.evaluate(el => +el.value);
    const panels = await page.locator("#build-data").evaluate(el => JSON.parse(el.textContent).edgePanels);
    const sleeve = await closedFace(canvas), box = await canvas.boundingBox();
    const home = await signature(canvas), red = ([r,g,b]) => r > 165 && g < 65 && b < 65;
    // Sample ink in the moving sheet's coordinates. At half emergence, only
    // the right half of the photograph is outside the opaque rim.
    for (const {pull:[begin,end],box:[x,y,w,h]} of panels) {
      for (const [d,expected] of [[0,[true,true]],[(begin+end)/2,[true,false]],
                                 [end+.1,[false,false]],[end+4.04,[false,false]],[183,[false,false]]]) {
        await slider.fill(String(d));
        const points = [.25,.75].map(f => [x+f*w+d, y+h/2+1.5]);
        const samples = await colours(canvas,sleeve,points);
        assert.deepEqual(samples.map(red),expected);
        assert.ok(samples.every(c => c[3] === 255));
      }
    }
    await slider.fill("0");
    const scale = sleeve.width/180;
    const grip = {x:box.x+sleeve.left+138*scale, y:box.y+sleeve.top+sleeve.height/2};
    await drag(page,grip,scale,[17,46,77,90,186,77,17,-2],touch,184.04,async () => {
      assert.deepEqual(await canvas.boundingBox(),box);
    });
    assert.equal(await signature(canvas),home);
    for (const panel of panels) {
      const before = await distance();
      await step.click();
      if (motion === "reduce") assert.equal(await distance(),panel.pull[1]);
      else await page.waitForFunction(([a,b]) => {
        const d = +document.querySelector("#pull").value;
        return a+.1 < d && d < b-.1;
      }, [before,panel.pull[1]]);
      await still(page);
      assert.equal(await distance(),panel.pull[1]);
      assert.ok((await phase.textContent()).includes(panel.label));
      assert.equal(+await slider.getAttribute("max"),86);
    }
    const last = await signature(canvas);
    await slider.focus(); await page.keyboard.press("ArrowLeft"); assert.equal(await distance(),85);
    await page.keyboard.press("End"); assert.equal(await signature(canvas),last);
    await step.click(); await still(page); assert.equal(await distance(),0);
    await page.locator("#wide").click(); await still(page);
    assert.equal(await signature(canvas),home);
    await action.click();
    if (motion === "no-preference") {
      await page.waitForFunction(() => +document.querySelector("#pull").value > 25);
      await action.click(); await still(page); assert.equal(await distance(),0);
      await action.click(); await page.emulateMedia({reducedMotion:"reduce"});
    }
    await still(page); assert.equal(await distance(),184.04);
    assert.match(await phase.textContent(),/全部露出/);
    await action.click(); await still(page);
    assert.equal(await signature(canvas),home);
    await page.setViewportSize({width:320,height:820});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
    assert.deepEqual(errors,[]);
  } finally { await page.close(); }
}

(async () => {
  const target = process.argv[2] || "build/camera-shutter/filmstrip/preview.html";
  const url = /^https?:/.test(target) ? target : pathToFileURL(path.resolve(target)).href;
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const width of [1120,390]) for (const motion of ["reduce","no-preference"]) {
      await check(browser,url,width,motion);
      console.log("Passed",width,motion);
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
