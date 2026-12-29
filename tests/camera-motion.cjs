// Test the assembled red sleeve through the same controls used to try the card.
const assert = require("node:assert/strict");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {closedFace} = require("./preview-motion.cjs");

async function signature(canvas) {
  return canvas.evaluate(el => {
    const small = document.createElement("canvas");
    small.width = 240;
    small.height = Math.round(240 * el.height / el.width);
    const c = small.getContext("2d");
    c.drawImage(el, 0, 0, small.width, small.height);
    return small.toDataURL();
  });
}

async function colours(canvas, face, points) {
  return canvas.evaluate((el, {face, points}) => {
    const box = el.getBoundingClientRect(), c = el.getContext("2d");
    const scale = face.width / 180;
    return points.map(([x, y]) => [...c.getImageData(
      Math.floor((face.left + x * scale) * el.width / box.width),
      Math.floor((face.top + y * scale) * el.height / box.height), 1, 1).data]);
  }, {face, points});
}

// Measure the on-screen span of the red paper across the middle of the canvas.
// Capturing every paint also checks a reduced-motion transition for stray frames.
async function watchZoom(page, button, motion) {
  await page.evaluate(() => {
    const el = document.querySelector("#view"), c = el.getContext("2d");
    window.zoomSpans = [];
    function measure() {
      const row = c.getImageData(0, Math.floor(el.height / 2), el.width, 1).data;
      let left = el.width, right = -1;
      for (let x = 0; x < el.width; x++) {
        const i = x * 4;
        if (row[i] > 150 && row[i+1] < 55 && row[i+2] < 55 && row[i+3] > 245) {
          left = Math.min(left, x);
          right = x;
        }
      }
      window.zoomSpans.push(right - left + 1);
      window.zoomRequest = requestAnimationFrame(measure);
    }
    measure();
  });
  await button.click();
  await still(page);
  const spans = await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => {
    cancelAnimationFrame(window.zoomRequest);
    resolve(window.zoomSpans);
  })));
  const lo = Math.min(spans[0], spans.at(-1)), hi = Math.max(spans[0], spans.at(-1));
  assert.ok(hi - lo > 12);
  assert.equal(spans.some(width => width > lo + 2 && width < hi - 2), motion !== "reduce");
}

function still(page) {
  return page.waitForFunction(() => document.querySelector(".bench").getAttribute("aria-busy") === "false");
}

async function drag(page, origin, scale, positions, touch, max, onPosition) {
  const session = touch ? await page.context().newCDPSession(page) : null;
  const {x, y} = origin;
  if (session) await session.send("Input.dispatchTouchEvent", {type:"touchStart", touchPoints:[{x,y}]});
  else {
    await page.mouse.move(x, y);
    await page.mouse.down();
  }
  for (const d of positions) {
    const targetX = x + d * scale;
    if (session) await session.send("Input.dispatchTouchEvent", {type:"touchMove", touchPoints:[{x:targetX,y}]});
    else await page.mouse.move(targetX, y, {steps:3});
    const target = Math.max(0, Math.min(max, d));
    await page.waitForFunction(mm => Math.abs(+document.querySelector("#pull").value - mm) < .65,
      target, {timeout:3500});
    await onPosition(target);
  }
  if (session) {
    await session.send("Input.dispatchTouchEvent", {type:"touchEnd", touchPoints:[]});
    await session.detach();
  } else await page.mouse.up();
}

async function check(browser, width, motion, url) {
  const touch = width < 600;
  const page = await browser.newPage({viewport:{width,height:850}, deviceScaleFactor:2,
    hasTouch:touch, reducedMotion:motion});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  try {
    await page.goto(url);
    await page.waitForSelector("#travel:enabled");
    await page.evaluate(() => document.fonts.ready);
    const canvas = page.locator("#view"), slider = page.locator("#pull"), frame = page.locator("#frame");
    const detail = page.locator("#detail"), focus = page.locator("#focus"), wide = page.locator("#wide");
    const travel = page.locator("#travel"), phase = page.locator("#phase");
    const distance = () => slider.evaluate(el => +el.value);
    const p = await page.locator("#build-data").evaluate(el => {
      const {maxPullMm, releaseMm, slitMm, face} = JSON.parse(el.textContent);
      return {maxPullMm, releaseMm, slitMm, face};
    });
    const closed = await signature(canvas), face = await closedFace(canvas), box = await canvas.boundingBox();
    const ribs = [[17.53,30], [78.13,55], [122.57,70]];
    const fixed = await colours(canvas, face, ribs);
    assert.ok(fixed.every(([r,g,b,a]) => r > 180 && g < 55 && b < 55 && a === 255));
    const lens = p.face.holes.map(([x,,w]) => x + w/2).filter(x => x > 87 && x < 111)
      .flatMap(x => [46,50,54,58,62,66,69].map(y => [x,y]));
    const light = async () => {
      const pixels = await colours(canvas, face, lens);
      return pixels.reduce((sum, [r,g,b]) => sum + (r+g+b)/3, 0)/pixels.length;
    };
    const closedLight = await light();
    assert.equal(await distance(), 0);
    assert.equal(+await slider.getAttribute("max"), 4.04);
    assert.equal(await detail.getAttribute("aria-pressed"), "true");
    assert.match(await phase.textContent(), /快门闭合/);
    assert.match(await page.locator("#geometry").textContent(), /38 条透光缝/);
    assert.equal(await page.locator("#flip").isVisible(), false);

    const grip = (f, x) => ({x:box.x + f.left + x*f.width/180, y:box.y + f.top + f.height/2});
    await drag(page, grip(face,164), face.width/180, [1,2.02,5,2.02,-1], touch, p.maxPullMm, async () => {
      assert.deepEqual(await colours(canvas, face, ribs), fixed);
      assert.deepEqual(await canvas.boundingBox(), box);
    });
    assert.equal(await signature(canvas), closed);
    await slider.fill("1.01");
    assert.match(await phase.textContent(), /两帧过渡/);
    const halfway = await signature(canvas);
    await slider.focus();
    await page.keyboard.press("ArrowRight");
    assert.equal(await distance(), 2.02);
    assert.match(await phase.textContent(), /快门打开.*鸢尾花/);
    const opened = await signature(canvas);
    assert.ok(new Set([closed, halfway, opened]).size === 3);
    assert.ok(await light() > closedLight + 23, "Open slits should reveal the brighter flower.");
    await page.keyboard.press("End");
    assert.equal(await distance(), 4.04);
    assert.match(await phase.textContent(), /快门闭合/);
    await page.keyboard.press("ArrowLeft");
    assert.equal(await signature(canvas), opened);
    await page.keyboard.press("Home");
    assert.equal(await signature(canvas), closed);

    await frame.click();
    if (motion === "reduce") assert.equal(await distance(), 2.02);
    else await page.waitForFunction(() => {
      const mm = +document.querySelector("#pull").value;
      return mm > .2 && mm < 1.85;
    });
    await still(page);
    assert.equal(await signature(canvas), opened);
    await frame.click(); await still(page);
    assert.equal(await signature(canvas), closed);
    await watchZoom(page, focus, motion);
    const enlarged = await signature(canvas);
    await frame.click(); await still(page);
    const enlargedOpen = await signature(canvas);
    assert.notEqual(enlargedOpen, enlarged);
    await frame.click(); await still(page);
    assert.equal(await signature(canvas), enlarged);
    await watchZoom(page, detail, motion);
    assert.equal(await signature(canvas), closed);
    if (motion === "no-preference") {
      await focus.click();
      await frame.click(); await still(page);
      assert.equal(await signature(canvas), enlargedOpen);
      await detail.click();
      await slider.focus(); await page.keyboard.press("ArrowLeft"); await still(page);
      assert.equal(await signature(canvas), closed);
    }

    await watchZoom(page, wide, motion);
    assert.equal(+await slider.getAttribute("max"), p.releaseMm);
    const full = await closedFace(canvas), wideHome = await signature(canvas);
    const fixedWide = await colours(canvas, full, ribs);
    await drag(page, grip(full,138), full.width/180, [2.02,65,110,p.releaseMm+2,65,-2],
      touch, p.releaseMm, async target => {
        assert.deepEqual(await colours(canvas, full, ribs), fixedWide);
        if (target === 110) {
          assert.equal(await frame.isDisabled(), true);
          const [empty, loose] = await colours(canvas, full, [[55.91,52],[214,52]]);
          assert.ok(Math.abs(empty[0]-235) < 12 && Math.abs(empty[1]-232) < 12);
          assert.equal(loose[3], 255);
        }
    });
    assert.equal(await signature(canvas), wideHome);
    await travel.click();
    if (motion === "reduce") assert.equal(await distance(), p.releaseMm);
    else await page.waitForFunction(() => +document.querySelector("#pull").value > 40
                                      && +document.querySelector("#pull").value < 170);
    await still(page);
    assert.equal(await distance(), p.releaseMm);
    assert.match(await phase.textContent(), /交织图/);
    assert.match(await page.locator("#status").textContent(), /已取出/);
    const [empty, blankEdge, blackBody] = await colours(canvas, full,
      [[55.91,52],[p.releaseMm+8,10],[p.releaseMm+56,63]]);
    assert.ok(Math.abs(empty[0]-235) < 12 && Math.abs(empty[1]-232) < 12);
    assert.ok(blankEdge[0] > 240 && blankEdge[1] > 230 && blankEdge[3] === 255);
    assert.ok(Math.max(...blackBody.slice(0,3)) < 118);
    await travel.click(); await still(page);
    assert.equal(await signature(canvas), wideHome);
    if (motion === "no-preference") {
      await travel.click();
      await page.waitForFunction(() => +document.querySelector("#pull").value > 16);
      await travel.click(); await still(page);
      assert.equal(await distance(), 0);
      await detail.click(); await still(page);
      await frame.click();
      await page.emulateMedia({reducedMotion:"reduce"});
      await still(page);
      assert.equal(await distance(), 2.02);
      await frame.click(); await still(page);
    }
    await detail.click(); await still(page);
    for (const resized of [width-32,320,width]) {
      await page.setViewportSize({width:resized,height:850});
      await page.waitForFunction(() => {
        const el = document.querySelector("#view"), box = el.getBoundingClientRect();
        return el.width === Math.round(box.width * devicePixelRatio) &&
               el.height === Math.round(box.height * devicePixelRatio);
      });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      const rect = await closedFace(canvas);
      assert.ok(Math.abs(rect.width / rect.height - 1.8) < .025, JSON.stringify({resized, rect}));
    }
    assert.deepEqual(await canvas.boundingBox(), box);
    assert.deepEqual(errors, []);
  } finally { await page.close(); }
}

module.exports = {colours, drag, signature, still, watchZoom};

async function main() {
  const target = process.argv[2] || "build/camera-shutter/two-frame/preview.html";
  const url = /^https?:/.test(target) ? target : pathToFileURL(path.resolve(target)).href;
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const width of [1152,390]) for (const pref of ["reduce","no-preference"]) {
      await check(browser, width, pref, url);
      console.log("Passed", width, pref);
    }
  } finally { await browser.close(); }
}
if (require.main === module) main().catch(error => { console.error(error); process.exitCode=1; });
