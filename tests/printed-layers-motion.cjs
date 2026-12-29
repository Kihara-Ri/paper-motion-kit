// The conversation shows the same printed sheet moving behind a fixed cut face.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

async function check(browser, width, motion, wrapper) {
  const touch = width <= 390;
  const page = await browser.newPage({viewport:{width, height:760}, hasTouch:touch,
    colorScheme:touch ? "dark" : "light", reducedMotion:motion});
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  try {
    if (wrapper) await page.goto(pathToFileURL(path.resolve(wrapper)).href);
    else {
      await page.setContent('<style>*{box-sizing:border-box}body{margin:0}iframe{width:100%;height:500px;border:0}</style><iframe sandbox="allow-scripts"></iframe>');
      const fragment = fs.readFileSync(path.resolve("visualizations/paper-shutter-layers.html"),"utf8");
      await page.locator("iframe").evaluate((frame,html) => { frame.srcdoc = html; }, fragment);
    }
    const frame = page.frameLocator("iframe");
    const root = frame.locator("#paper-shutter-layers"), svg = root.locator(".card-view");
    const card = root.locator("[data-insert]"), mask = svg.locator(":scope > path").last();
    const slider = root.getByRole("slider"), zoom = root.getByRole("button",{name:"镜头近看"});
    await slider.waitFor();
    const fixedShape = await mask.getAttribute("d"), originalInk = await card.locator("image").getAttribute("href");
    assert.equal(await svg.locator("image").count(),1);
    const at = async d => {
      assert.equal(await card.getAttribute("transform"),"translate("+d+" 1.5)");
      assert.equal(await mask.getAttribute("d"),fixedShape);
      assert.equal(await mask.getAttribute("transform"),null);
      assert.equal(await card.locator("image").getAttribute("href"),originalInk);
    };
    for (const d of [0,1,2,4.04,89,110,180,110,4.04,0]) {
      await slider.fill(String(d));
      await at(d);
    }
    // Hit the printed sheet through an actual slit. Dragging an opaque rib leaves it still.
    const geometry = await svg.evaluate(el => {
      const rect=el.getBoundingClientRect(), m=el.getScreenCTM();
      return {sx:m.a, slitX:m.e+136.71*m.a-rect.left, ribX:m.e+138.73*m.a-rect.left,
              y:m.f+50*m.d-rect.top};
    });
    const box = await svg.boundingBox();
    const touchSession = touch ? await page.context().newCDPSession(page) : null;
    async function pull(x, mm) {
      x += box.x;
      const y = box.y+geometry.y, end = x+geometry.sx*mm;
      if (touchSession) {
        await touchSession.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x,y}]});
        await touchSession.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:end,y}]});
        await touchSession.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
      } else {
        await page.mouse.move(x,y); await page.mouse.down();
        await page.mouse.move(end,y,{steps:5}); await page.mouse.up();
      }
    }
    await pull(geometry.ribX,8);
    await at(0);
    await pull(geometry.slitX,25);
    const parked = Number(await slider.inputValue());
    assert.ok(Math.abs(parked-25)<1,"slit drag "+parked);
    await page.waitForTimeout(220); await at(parked);
    if (touchSession) await touchSession.detach();

    const initial = await svg.getAttribute("viewBox");
    async function observeZoom() {
      await svg.evaluate(el => {
        window.pslViews = [];
        window.pslObserver = new MutationObserver(() => window.pslViews.push(el.getAttribute("viewBox")));
        window.pslObserver.observe(el,{attributes:true,attributeFilter:["viewBox"]});
      });
      await zoom.click();
      await page.waitForTimeout(390);
      return svg.evaluate(() => { window.pslObserver.disconnect(); return new Set(window.pslViews).size; });
    }
    assert.equal(await observeZoom()>1,motion !== "reduce");
    assert.notEqual(await svg.getAttribute("viewBox"),initial); await at(parked);
    assert.equal(await observeZoom()>1,motion !== "reduce");
    assert.equal(await svg.getAttribute("viewBox"),initial); await at(parked);

    await root.evaluate(el => el.ownerDocument.defaultView.dispatchEvent(new CustomEvent("openai:set_globals",
      {detail:{globals:{widgetState:{modelContent:{mode:"single",pull:89}}}}})));
    await at(160.2);
    assert.ok(await root.evaluate(el => el.ownerDocument.documentElement.scrollWidth<=el.ownerDocument.defaultView.innerWidth));
    assert.deepEqual(errors,[]);
  } finally { await page.close(); }
}
(async () => {
  const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    for (const width of [736,320]) for (const motion of ["no-preference","reduce"]) {
      await check(browser,width,motion,process.argv[2]); console.log("Passed",width,motion);
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
