// Both entry points must show the ink on the physical sheet at the measured pull.
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {PNG} = require("playwright-core/lib/utilsBundle");

async function pose(root, expected, tolerance=.011) {
  const state = await root.evaluate(el => {
    const q = selector => el.querySelector(selector);
    const m = q("[data-paper]").transform.baseVal.getItem(0).matrix;
    return {distance: +q("#sc-distance").value, x:m.e, y:m.f, text:q("[data-distance]").textContent,
      same: q("[data-ink]").getAttribute("href") === window.checkedStock &&
            q("[data-sleeve]").getAttribute("d") === window.checkedFace};
  });
  assert.ok(Math.abs(state.distance-expected) <= tolerance, JSON.stringify({expected,state}));
  assert.ok(Math.abs(state.x-state.distance) < .0001);
  assert.equal(state.y, 1.5);
  assert.ok(state.same);
  assert.equal(state.text, state.distance.toFixed(2)+" mm");
}

async function selectStock(root, key) {
  await root.locator("#sc-item").selectOption(key);
  await root.evaluate(async el => {
    const ink = el.querySelector("[data-ink]");
    window.checkedStock = ink.getAttribute("href");
    window.checkedFace = el.querySelector("[data-sleeve]").getAttribute("d");
    const image = new Image();
    image.src = window.checkedStock;
    await image.decode();
  });
}

// Independently lay out the fixed sleeve as a red rectangle with rectangular
// clear windows. Compare actual browser pixels in the holes, ribs and bare print.
async function comparePixels(svg, distance) {
  const actual = PNG.sync.read(await svg.screenshot());
  const points = await svg.evaluate((el, {distance,width,height}) => {
    const mk = (tag, attrs={}) => {
      const n = document.createElementNS("http://www.w3.org/2000/svg",tag);
      for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
      return n;
    };
    const g=mk("g",{id:"expected-stock"}), clip=mk("clipPath",{id:"expected-openings"});
    for (let i=0;i<38;i++) {
      const x=14.5+i*4.04;
      clip.append(mk("rect",{x,y:18.8,width:Math.min(2.02,166.1-x),height:66.5}));
    }
    clip.append(mk("rect",{x:180,y:0,width:179,height:100}));
    const cut = mk("g",{"clip-path":"url(#expected-openings)"});
    cut.append(mk("rect",{width:180,height:100,fill:"#fffaf0"}));
    const slide = mk("g",{transform:"translate("+distance+" 1.5)"});
    const trim = mk("g",{"clip-path":"url(#sc-trim)"});
    trim.append(el.querySelector("[data-ink]").cloneNode());
    slide.append(trim); cut.append(slide);
    g.append(clip,mk("rect",{width:180,height:100,fill:"#e90304"}),cut);
    el.append(g);
    const box=el.getBoundingClientRect(), m=el.getScreenCTM();
    // Playwright captures the enclosing integer pixel rectangle. Scaling that
    // screenshot back to the fractional DOM width shifts far-edge samples.
    const left=Math.floor(box.left+scrollX+.001)-scrollX;
    const top=Math.floor(box.top+scrollY+.001)-scrollY;
    const coords=[];
    for(let v=4;v<height-3;v+=7) for(let u=4;u<width-3;u+=6) {
      const x=(left+u+.5-m.e)/m.a;
      const y=(top+v+.5-m.f)/m.d;
      if (x <= 1 || x >= distance+178 || y < 2 || y > 98) continue;
      if (x >= 181) {coords.push([u,v,2]);continue;}
      if(x > 179 || y < 20 || y > 84 || x < 15 || x > 165) continue;
      const phase=(x-14.5)%4.04;
      if (Math.min(phase,Math.abs(phase-2.02),4.04-phase)*m.a < 1.55) continue;
      coords.push([u,v,Number(phase < 2.02)]);
    }
    return coords;
  }, {distance,width:actual.width,height:actual.height});
  const reference=PNG.sync.read(await svg.screenshot());
  await svg.locator("#expected-stock").evaluate(el=>el.remove());
  assert.ok(points.length>28,"too few visible samples at "+distance);
  const groups = [[],[],[]];
  for(const [x,y,group] of points) {
    const start=(y*actual.width+x)*4;
    for(let k=0;k<3;k++) {
      const observed=actual.data[start+k], expected=reference.data[start+k];
      groups[group].push(Math.abs(expected-observed));
      if(group === 0) assert.ok(Math.abs(observed-[233,3,4][k])<=2,
        JSON.stringify({distance,x,y,channel:k,observed,expected,part:"opaque rib"}));
    }
  }
  assert.ok(groups[0].length>9 && groups[1].length>9,"missing opaque/clear samples");
  for(const group of groups) if(group.length) {
    assert.ok(group.reduce((a,b)=>a+b)/group.length<1.6, "print/slit pixel mismatch at "+distance);
  }
}

async function switchView(root, view, reduced) {
  const trace = await root.evaluate((el,view)=>new Promise(resolve=>{
    const svg=el.querySelector(".sc-stage"), widths=[svg.viewBox.baseVal.width];
    el.querySelector('[data-view="'+view+'"]').click();
    const start=performance.now();
    function tick(now) {
      widths.push(svg.viewBox.baseVal.width);
      if(now-start<310) requestAnimationFrame(tick); else resolve(widths);
    }
    tick(start);
  }),view);
  const from=trace[0], to=trace.at(-1);
  assert.ok(Math.abs(from-to)>5);
  const hasMid=trace.some(x=>x>Math.min(from,to)+.01 && x<Math.max(from,to)-.01);
  assert.equal(hasMid,!reduced);
}

async function handPull(page, root, touch) {
  const svg=root.locator(".sc-stage");
  await svg.scrollIntoViewIfNeeded();
  const bbox=await svg.boundingBox();
  const rel=await svg.evaluate(el=>{
    const m=el.getScreenCTM(), box=el.getBoundingClientRect();
    return {x:148.83*m.a+m.e-box.x,y:50*m.d+m.f-box.y,scale:m.a};
  });
  const x=bbox.x+rel.x, y=bbox.y+rel.y;
  const cdp=touch ? await page.context().newCDPSession(page) : null;
  if(touch) await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x,y}]});
  else {await page.mouse.move(x,y); await page.mouse.down();}
  for(const d of [22,78,135,180,91,33,0]) {
    const tx=x+rel.scale*d;
    if(touch) await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:tx,y}]});
    else await page.mouse.move(tx,y,{steps:3});
    await root.evaluate((el,d)=>new Promise((resolve,reject)=>{
      const start=performance.now();
      function read() {
        if(Math.abs(+el.querySelector("#sc-distance").value-d)<1.7) resolve();
        else if(performance.now()-start>1500) reject(new Error("drag missed "+d));
        else requestAnimationFrame(read);
      }
      read();
    }),d);
    await pose(root,d,1.7);
  }
  if(touch) {await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});await cdp.detach();}
  else await page.mouse.up();
}

async function check(browser, url, inline, width, reduced) {
  const touch=width===320;
  const page=await browser.newPage({viewport:{width,height:870},hasTouch:touch,
    reducedMotion:reduced?"reduce":"no-preference"});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  try {
    await page.goto(url);
    const context=inline?page.frameLocator("iframe"):page;
    const root=context.locator("#stock-pull-sampler"), svg=root.locator(".sc-stage");
    const slider=root.locator("#sc-distance");
    const {layout,items}=await root.evaluate(el=>{
      const data=JSON.parse(el.querySelector("#sc-stock").textContent);
      return {layout:data.layout,items:data.items.map(({key,mode,cycle})=>({key,mode,cycle}))};
    });
    const scan=layout==="scanimation", fullDraw=layout!=="sampler";
    assert.equal(items.length,scan?3:7);
    if(fullDraw) assert.equal(await root.locator('[data-view="full"]').getAttribute("aria-pressed"),"true");
    for (const item of items) {
      await selectStock(root,item.key);
      await pose(root,0);
      if (!inline) {
        assert.equal(await page.locator("[data-current-pdf]").getAttribute("href"),"stock-"+item.key+".pdf");
        const url=await page.locator("[data-current-png]").evaluate(a=>a.href);
        assert.equal((await page.request.head(url)).status(),200);
      }
      const stop=item.mode==="edge"?173:Math.round(item.cycle*100)/100;
      const mid=fullDraw?90:item.mode==="edge"?98:Math.round(item.cycle*50)/100;
      const distances=fullDraw?[1,4.04,45,mid,135,158,180,158,mid,45,0]:
        item.mode==="edge"?[9,31,72,mid,142,stop,180,mid,0]:[mid,stop,mid,0];
      if(fullDraw) assert.equal(Number(await slider.getAttribute("max")),180);
      for(const d of distances) {await slider.fill(String(d));await pose(root,d);}
      if(scan) {
        const back=root.locator('[data-nudge="-1"]'), next=root.locator('[data-nudge="1"]');
        assert.ok(await back.isDisabled());
        for(const d of [1.01,2.02,3.03]) {await next.click();await pose(root,d);}
        await back.click();await pose(root,2.02);
        const note=root.locator("[data-note]"), startText=await note.textContent();
        const noteHeight=(await note.boundingBox()).height;
        await slider.fill("166.01");assert.match(await note.textContent(),/最后一条透光缝/);
        await slider.fill("179.65");await next.click();await pose(root,180);assert.ok(await next.isDisabled());
        assert.match(await note.textContent(),/整张内卡已取出/);
        assert.equal((await note.boundingBox()).height,noteHeight);
        await slider.fill("2.02");assert.equal(await note.textContent(),startText);
      }
      if(!touch && !reduced) {
        await page.waitForTimeout(275);
        await slider.fill(String(mid));
        await comparePixels(svg,mid);
        if(scan) {
          await switchView(root,"detail",false);
          for(const phase of [0,1.01,2.02,3.03,4.04,2.02,0]) {
            await slider.fill(String(phase));await comparePixels(svg,phase);
          }
          const still=await svg.screenshot();
          await page.waitForTimeout(160);
          assert.deepEqual(await svg.screenshot(),still);
          await switchView(root,"full",false);
        }
      }
    }
    await selectStock(root,"shutter");
    await page.waitForTimeout(275);
    const paused=fullDraw?112.3:1.23;
    await slider.fill(String(paused)); await page.waitForTimeout(200); await pose(root,paused);
    if(!touch && !reduced) await comparePixels(svg,paused);
    if(fullDraw) {
      await switchView(root,"detail",reduced); await pose(root,paused);
      assert.equal(Number(await slider.getAttribute("max")),180);
      if(!touch && !reduced) {
        await slider.fill("158"); await comparePixels(svg,158); await slider.fill(String(paused));
      }
    }
    await switchView(root,"full",reduced); await pose(root,paused);
    await slider.fill("0"); await handPull(page,root,touch);
    await slider.focus(); await slider.press("End"); await pose(root,180);
    if(!touch && !reduced) await comparePixels(svg,180);
    await slider.press("ArrowLeft"); await pose(root,179.99);
    await slider.press("Home"); await switchView(root,"detail",reduced);
    const box=await root.evaluate(el=>new Promise(resolve=>{
      const svg=el.querySelector(".sc-stage"), start=svg.getAttribute("viewBox");
      el.querySelector('[data-view="full"]').click();
      setTimeout(()=>el.querySelector('[data-view="detail"]').click(),60);
      setTimeout(()=>resolve([start,svg.getAttribute("viewBox")]),415);
    }));
    assert.equal(box[1],box[0]);
    const shapes=new Map();
    let previous;
    for (const size of [1120,990,980,970,960,740,739,680,480,360,320,360,680,970,980,1120,width]) {
      await page.setViewportSize({width:size,height:870});
      const layout=await root.evaluate(el=>{
        const doc=el.ownerDocument.documentElement, stage=el.querySelector(".sc-stage").getBoundingClientRect();
        return {fits:doc.scrollWidth<=doc.clientWidth+1, width:stage.width, height:stage.height};
      });
      assert.ok(layout.fits);
      if (!inline && previous) {
        for (const k of ["width","height"]) {
          assert.ok(Math.abs(layout[k]-previous[k])<=Math.abs(size-previous.size)+1,"stage jumped on resize");
        }
      }
      if (shapes.has(size)) assert.deepEqual(layout,shapes.get(size),"reverse resize");
      shapes.set(size,layout);
      previous={size,...layout};
    }
    if (inline) {
      // A saved short-cycle state must never shrink the new gallery's stroke.
      await root.evaluate(el=>window.dispatchEvent(new CustomEvent("openai:set_globals",{
        detail:{globals:{widgetState:{modelContent:{design:"blink",distanceMm:4.04},
          privateContent:{view:"detail",startMm:0}}}}})));
      if(fullDraw) {
        assert.equal(await root.locator("#sc-item").inputValue(),"shutter");
        assert.equal(await slider.inputValue(),"0");
        await root.evaluate((el,saved)=>window.dispatchEvent(new CustomEvent("openai:set_globals",{
          detail:{globals:{widgetState:{modelContent:saved,privateContent:{view:"detail"}}}}})),
          {layout,design:scan?"bicycle":"blink",distanceMm:89});
        assert.equal(Number(await slider.getAttribute("max")),180);
      }
      assert.equal(await root.locator("#sc-item").inputValue(),scan?"bicycle":"blink");
      assert.equal(await slider.inputValue(),fullDraw?"89":"4.04");
      assert.equal(await slider.getAttribute("min"),"0");
    }
    if(scan && !inline) {
      const direct=new URL(url);
      direct.search="?card=bicycle&view=detail";
      await page.goto(direct.href);
      assert.equal(await root.locator("#sc-item").inputValue(),"bicycle");
      assert.equal(await root.locator('[data-view="detail"]').getAttribute("aria-pressed"),"true");
      assert.equal(Number(await slider.getAttribute("max")),180);
    }
    assert.deepEqual(errors,[]);
    console.log((inline?"embedded":"page")+" "+width+"px "+(reduced?"reduced":"normal")+" passed");
  } finally {await page.close();}
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    const urls=[[process.argv[2] || "http://127.0.0.1:4173/print-studio/",false]];
    if(process.argv[3]) urls.push([pathToFileURL(process.argv[3]).href,true]);
    for(const [url,inline] of urls) for(const width of [inline?736:1120,320])
      for(const reduced of [false,true]) await check(browser,url,inline,width,reduced);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
