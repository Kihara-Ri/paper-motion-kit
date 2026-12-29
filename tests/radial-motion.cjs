const assert = require("node:assert/strict");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {colours, drag, signature, still, watchZoom} = require("./camera-motion.cjs");
const {closedFace} = require("./preview-motion.cjs");

async function exposedInkError(canvas) {
  return canvas.evaluate(async el => {
    const p = JSON.parse(document.querySelector("#build-data").textContent);
    const img = new Image();
    img.src = p.image;
    await img.decode();
    const box = el.getBoundingClientRect(), [x,y,w,h] = p.focusMm;
    const margin = Math.max(11, Math.min(44, box.width*.037));
    const scale = Math.min((box.width-2*margin)/w, (box.height-14)/h);
    const reference = document.createElement("canvas");
    reference.width = el.width; reference.height = el.height;
    const c = reference.getContext("2d");
    c.scale(Math.min(devicePixelRatio,3), Math.min(devicePixelRatio,3));
    c.translate(box.width/2-(x+w/2)*scale, box.height/2-(y+h/2)*scale);
    c.scale(scale,scale);
    c.drawImage(img,0,0,p.width*p.pixelMm,p.height*p.pixelMm);
    const side = Math.floor(el.height*.45);
    const region = [Math.floor((el.width-side)/2), Math.floor((el.height-side)/2), side,side];
    const actual = el.getContext("2d").getImageData(...region).data;
    const ink = c.getImageData(...region).data;
    let total = 0;
    for (let i=0; i<ink.length; i++) total += Math.abs(ink[i]-actual[i]);
    return total/ink.length;
  });
}

async function check(browser, url, width, motion) {
  const touch = width < 500;
  const page = await browser.newPage({viewport:{width,height:800}, deviceScaleFactor:2,
    hasTouch:touch, reducedMotion:motion});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  try {
    await page.goto(url);
    await page.locator("#pull:enabled").waitFor();
    await page.evaluate(() => document.fonts.ready);
    const view = page.locator("#view"), slider = page.getByRole("slider");
    const distance = () => slider.evaluate(el => Number(el.value));
    const focus = page.getByRole("button",{name:"镜头近看"});
    const wide = page.getByRole("button",{name:"整卡抽拉"}), phase = page.locator("#phase");
    const release = 180;
    assert.equal(await wide.getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator(".actions button:visible").count(),0);
    assert.equal(await page.getByRole("link",{name:"内卡原尺寸打印稿"}).getAttribute("href"),"print-kit.pdf");
    assert.equal(Number(await slider.getAttribute("max")), release);
    assert.equal(await slider.getAttribute("step"), "0.01");
    const positions = [0, .25, .5, 1, 1.5, 1.75, 2];
    const images = new Map();
    const face = await closedFace(view);
    // Sample only the big camera glass in the whole-card view, through clear slits.
    const lensPoints = [92.27, 96.31, 100.35, 104.39, 108.43].flatMap(x =>
      [50, 54, 58, 62, 66].map(y => [x,y]));
    const lensSamples = new Map();
    for (const d of positions) {
      await slider.fill(String(d));
      images.set(d, await signature(view));
      if ([0,1,2].includes(d)) lensSamples.set(d, await colours(view,face,lensPoints));
    }
    assert.equal(new Set(images.values()).size, positions.length);
    assert.notDeepEqual(lensSamples.get(0),lensSamples.get(1));
    assert.notDeepEqual(lensSamples.get(1),lensSamples.get(2));
    const brightness = samples => samples.reduce((sum,[r,g,b]) => sum+(r+g+b)/3,0)/samples.length;
    assert.ok(brightness(lensSamples.get(2)) > brightness(lensSamples.get(0))+15);
    assert.match(await slider.getAttribute("aria-valuetext"), /2.00.*鸢尾花/);
    await slider.fill("3");
    assert.match(await phase.innerText(), /两种印纹/);
    await slider.fill("4.04");
    assert.match(await phase.innerText(), /快门印纹/);
    const movedPoints = lensPoints.map(([x,y]) => [x+4.04,y]);
    const reclosedLight = brightness(await colours(view,face,movedPoints));
    assert.ok(reclosedLight < brightness(lensSamples.get(2))-12);
    for (const d of positions.slice().reverse()) {
      await slider.fill(String(d));
      assert.equal(await signature(view), images.get(d));
    }
    const box = await view.boundingBox();
    const paperScale = face.width/180;
    const sheetGrip = {x:box.x + face.left + 136.71*paperScale, y:box.y + face.top + face.height/2};
    const ribs = [[17.53,30],[78.13,55],[122.57,70]];
    const fixed = await colours(view,face,ribs);
    assert.ok(fixed.every(([r,g,b,a]) => r > 180 && g < 55 && b < 55 && a === 255));
    await drag(page, sheetGrip, paperScale, [2,35,65,110,release+3,90,-3], touch, release, async d => {
      assert.deepEqual(await colours(view,face,ribs),fixed);
      assert.deepEqual(await view.boundingBox(),box);
      if (d === 65) assert.match(await phase.innerText(), /竖栅右边缘/);
      if (d === 110) assert.match(await phase.innerText(), /镜头已出套/);
      if (d === release) {
        assert.match(await page.locator("#status").innerText(), /已取出/);
        const [empty,margin,body] = await colours(view, face, [[55.91,52],[release+8,6],[release+55,56.5]]);
        assert.ok(Math.abs(empty[0]-235) < 12 && Math.abs(empty[1]-232) < 12);
        assert.ok(margin[0] > 240 && margin[1] > 230 && margin[3] === 255);
        assert.ok(Math.max(...body.slice(0,3)) < 118 && body[3] === 255);
      }
    });
    assert.equal(await signature(view), images.get(0));
    await slider.press("ArrowRight"); assert.equal(await distance(),1);
    await slider.press("End");
    await focus.click();
    await still(page);
    assert.equal(await distance(),release);
    for (const d of [180,160,139,110,151,180]) {
      await slider.fill(String(d));
      assert.ok(await exposedInkError(view) < 1, "Exposed lens must match the printed bitmap at "+d+" mm");
    }
    assert.equal(await slider.getAttribute("max"),"180");
    const closeImages = new Map();
    for (const d of positions) {
      await slider.fill(String(d));
      closeImages.set(d, await signature(view));
    }
    assert.equal(new Set(closeImages.values()).size, positions.length);
    await slider.press("Home");
    const focusBox = await view.boundingBox();
    const scale = Math.min(440, focusBox.width*.43)/2;
    const grip = {x:focusBox.x+focusBox.width*.5, y:focusBox.y+focusBox.height*.5};
    await drag(page, grip, scale, [.25,.5,1,1.5,2,1,.5], touch, release, async expected => {
      await page.waitForFunction(d => Math.abs(+document.querySelector("#pull").value-d) <= .025,
        expected, {timeout:3000});
      assert.deepEqual(await view.boundingBox(), focusBox);
    });
    assert.ok(Math.abs(await distance()-.5) <= .025);
    await slider.fill("1");
    await slider.focus();
    await page.keyboard.press("ArrowRight"); assert.equal(await distance(), 1.01);
    await page.keyboard.press("ArrowLeft"); assert.equal(await distance(), 1);
    await watchZoom(page,wide,motion);
    assert.equal(await signature(view),images.get(1));
    assert.equal(Number(await slider.getAttribute("max")),release);
    await watchZoom(page,focus,motion);
    assert.equal(await distance(),1); assert.equal(await slider.getAttribute("max"),"180");
    assert.equal(await signature(view),closeImages.get(1));

    const resting = await signature(view);
    await page.waitForTimeout(300);
    assert.equal(await signature(view),resting);
    for (const [button, d] of [[focus,1],[wide,90]]) {
      await button.click(); await still(page);
      await slider.fill(String(d));
      for (const w of [width-24,320,width]) {
        await page.setViewportSize({width:w,height:800});
        await page.waitForFunction(() => {
          const c = document.querySelector("#view");
          return c.width === Math.round(c.getBoundingClientRect().width * devicePixelRatio);
        });
        assert.equal(await distance(),d);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const labels = await page.locator(".range-notes span:visible").evaluateAll(nodes =>
          nodes.map(n => { const r = n.getBoundingClientRect(); return [r.left,r.right]; }));
        assert.ok(labels.slice(1).every(([left],i) => left >= labels[i][1]+3));
      }
    }
    assert.deepEqual(errors, []);
  } finally { await page.close(); }
}

(async () => {
  const target = process.argv[2] || "build/camera-shutter/wide-slit-radial/preview.html";
  const url = /^https?:/.test(target) ? target : pathToFileURL(path.resolve(target)).href;
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const width of [1120,390]) for (const motion of ["no-preference","reduce"]) {
      await check(browser,url,width,motion);
      console.log("Passed",width,motion);
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
