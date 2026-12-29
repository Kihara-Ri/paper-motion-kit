// Pass a built preview.html or the running local preview URL.
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

async function closedFace(canvas) {
  // Measure the rendered red stock, independently of the camera calculation.
  return canvas.evaluate(el => {
    const box = el.getBoundingClientRect();
    const pixels = el.getContext("2d").getImageData(0, 0, el.width, el.height).data;
    let left = el.width, right = 0, top = el.height, bottom = 0;
    for (let y = 0; y < el.height; y++) {
      for (let x = 0; x < el.width; x++) {
        const i = (y * el.width + x) * 4;
        if (pixels[i] < 120 || pixels[i + 1] > 85 || pixels[i + 2] > 100 || pixels[i + 3] < 245) continue;
        left = Math.min(x,left); right = Math.max(right,x);
        top = Math.min(top,y); bottom = Math.max(bottom,y);
      }
    }
    return {left:left*box.width/el.width, top:top*box.height/el.height,
            width:(right-left+1)*box.width/el.width, height:(bottom-top+1)*box.height/el.height};
  });
}

async function check(browser, width, preference, url) {
  const touch = width < 600;
  const page = await browser.newPage({viewport:{width,height:850}, reducedMotion:preference,
                                     deviceScaleFactor:2, hasTouch:touch});
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector("#travel:enabled"));
  await page.evaluate(() => document.fonts.ready);
  const canvas = page.locator("#view"), slider = page.locator("#pull");
  const p = await page.locator("#build-data").evaluate(el => JSON.parse(el.textContent));
  const still = () => page.waitForFunction(() => document.querySelector(".bench").getAttribute("aria-busy") === "false");
  const distance = () => slider.evaluate(el => Number(el.value));
  const reading = mm => page.waitForFunction(expected =>
    Math.abs(Number(document.querySelector("#pull").value)-expected) < .48, mm);
  const box = await canvas.boundingBox();
  const face = await closedFace(canvas);
  const scale = face.width/p.face.width;
  const css = (x,y) => [face.left+x*scale,face.top+y*scale];
  const sample = (x,y) => canvas.evaluate((el,[cx,cy]) => {
    const r = el.getBoundingClientRect();
    return [...el.getContext("2d").getImageData(Math.floor(cx*el.width/r.width),
      Math.floor(cy*el.height/r.height), 1, 1).data];
  },css(x,y));
  const snapshot = await canvas.screenshot();
  assert.equal(await distance(),0);
  assert.equal(Number(await slider.getAttribute("max")),p.releaseMm);
  assert.equal(await page.locator("#flip").isDisabled(),true);
  assert.match(await page.locator("#phase").textContent(),/生日快乐/);
  const [slitX,slitY,slitW] = p.face.holes[0];
  const rib = () => sample(slitX+slitW+1,slitY+6);
  const clearSlit = () => sample(slitX+slitW/2,slitY+6);
  const fixedRib = await rib();
  const whitePaper = await clearSlit();

  const [gripX,gripY] = css(p.face.width-3,p.face.height/2);
  const screenX = box.x+gripX, screenY = box.y+gripY;
  const session = touch ? await page.context().newCDPSession(page) : null;
  async function gesture(type,mm) {
    const x = screenX+mm*scale;
    if (session) {
      await session.send("Input.dispatchTouchEvent",{type:"touch"+type,
        touchPoints:type === "End" ? [] : [{x,y:screenY}]});
    } else if (type === "Start") {
      await page.mouse.move(x,screenY); await page.mouse.down();
    } else if (type === "Move") await page.mouse.move(x,screenY,{steps:3});
    else await page.mouse.up();
  }
  await gesture("Start",0);
  for (const mm of [1,2,p.maxPullMm,64,100,p.releaseMm+1,64,2,-1]) {
    await gesture("Move",mm);
    await reading(Math.min(p.releaseMm,Math.max(0,mm)));
    assert.deepEqual(await rib(),fixedRib);
    assert.deepEqual(await canvas.boundingBox(),box);
    if (mm === 100) {
      assert.notDeepEqual(await clearSlit(),whitePaper);
      assert.equal((await sample(p.face.width+20,15))[3],255);
    }
  }
  await gesture("End",0);
  assert.deepEqual(await canvas.screenshot(),snapshot);

  await page.locator("#detail").click();
  if (preference !== "reduce") {
    await page.waitForFunction(() => document.querySelector(".bench").getAttribute("aria-busy")==="true");
  }
  await still();
  assert.equal(Number(await slider.getAttribute("max")),p.maxPullMm);
  const near = await canvas.screenshot();
  assert.notDeepEqual(near,snapshot);
  await slider.focus();
  await page.keyboard.press("ArrowRight");
  assert.equal(await distance(),p.slitMm);
  assert.match(await page.locator("#phase").textContent(),/心想事成/);
  assert.notDeepEqual(await canvas.screenshot(),near);
  await page.keyboard.press("End");
  assert.equal(await distance(),p.maxPullMm);
  await page.keyboard.press("Home");
  assert.deepEqual(await canvas.screenshot(),near);
  await page.locator("#wide").click(); await still();
  assert.deepEqual(await canvas.screenshot(),snapshot);

  await page.locator("#travel").click();
  if (preference === "reduce") assert.equal(await distance(),p.releaseMm);
  else await page.waitForFunction(n => Number(document.getElementById("pull").value)===n,p.slitMm);
  await still();
  assert.equal(await distance(),p.releaseMm);
  const emptyStock = await clearSlit();
  assert.notDeepEqual(emptyStock,whitePaper);
  const loosePixel = () => sample(p.releaseMm+9,12);
  const frontInk = await loosePixel();
  await page.locator("#flip").click();
  if (preference === "no-preference") {
    // The loose sheet narrows through an edge-on intermediate. The mat shows
    // through its former left edge, while the sleeve stays on the table.
    await page.waitForFunction(([cx,cy]) => {
      const el=document.querySelector("#view"), r=el.getBoundingClientRect();
      return el.getContext("2d").getImageData(cx*el.width/r.width,cy*el.height/r.height,1,1).data[3]<100;
    },css(p.releaseMm+9,12));
  }
  await still();
  assert.match(await page.locator("#phase").textContent(),/内页背面/);
  assert.notDeepEqual(await loosePixel(),frontInk);
  assert.deepEqual(await clearSlit(),emptyStock);
  const back = await canvas.screenshot();
  await page.locator("#flip").click(); await still();
  assert.deepEqual(await loosePixel(),frontInk);
  await page.locator("#flip").click(); await still();
  assert.deepEqual(await canvas.screenshot(),back);
  await page.locator("#travel").click(); await still();
  assert.deepEqual(await canvas.screenshot(),snapshot);
  assert.equal(await distance(),0);

  if (preference === "no-preference") {
    await page.locator("#travel").click();
    await page.waitForFunction(() => +document.getElementById("pull").value>15);
    await page.locator("#travel").click(); await still();
    assert.equal(await distance(),0);
    await page.locator("#travel").click();
    await page.emulateMedia({reducedMotion:"reduce"});
    await still(); assert.equal(await distance(),p.releaseMm);
    await page.locator("#travel").click(); await still();
  }
  for (const resized of [width-30,Math.max(320,width-65),width]) {
    await page.setViewportSize({width:resized,height:850});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth),true);
  }
  assert.deepEqual(await canvas.boundingBox(),box);
  assert.deepEqual(errors,[]);
  await page.close();
}

module.exports = {closedFace};

async function main() {
  const target = process.argv[2] || "build/birthday-pull-card/preview.html";
  const url = /^https?:/.test(target) ? target : pathToFileURL(path.resolve(target)).href;
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const width of [1100,390]) {
      for (const motion of ["reduce","no-preference"]) {
        await check(browser,width,motion,url);
        console.log("Passed",width,motion);
      }
    }
  } finally { await browser.close(); }
}
if (require.main === module) main().catch(error => { console.error(error); process.exitCode=1; });
