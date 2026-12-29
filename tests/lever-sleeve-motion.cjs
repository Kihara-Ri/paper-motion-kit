// Both the workshop page and the sandboxed inline preview use the same paper stock.
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");
const {PNG} = require("playwright-core/lib/utilsBundle");

async function pose(root, distance, tolerance=.001) {
  const state = await root.evaluate(el => {
    const select = s => el.querySelector(s);
    const m = JSON.parse(select("[data-model]").textContent);
    const tx = s => select(s).transform.baseVal.getItem(0).matrix.e;
    const a = select("[data-crank]").transform.baseVal.getItem(0).angle*Math.PI/180;
    const d = +select("#lc-pull").value, shift=tx("[data-shuttle]");
    const x = m.pivot[0]+m.longArm*Math.cos(a)-d;
    const y = m.pivot[1]+m.longArm*Math.sin(a);
    const hi=m.track.findIndex(point=>point[0]>=x);
    let error=0;
    if (0<hi && d<180) {
      const [x0,y0]=m.track[hi-1], [x1,y1]=m.track[hi];
      error=y-y0-(y1-y0)*(x-x0)/(x1-x0);
    }
    return {d,card:tx("[data-card]"),shift,error,
      shortX:+select("[data-short-pin]").getAttribute("cx")-m.outputHome,
      phase:select("[data-phase]").textContent};
  });
  assert.ok(Math.abs(state.d-distance)<=tolerance,JSON.stringify({distance,state}));
  assert.ok(Math.abs(state.card-state.d)<.001 && Math.abs(state.error)<.0001);
  assert.ok(Math.abs(state.shift-Math.min(state.d,180)*3.03/180)<.000001);
  assert.ok(Math.abs(state.shift-state.shortX)<.000001);
  return state;
}

// Compare actual browser pixels with an independent rendering of the two prints.
async function inspectGlass(svg, displacement) {
  const shot = PNG.sync.read(await svg.screenshot());
  const samples=await svg.evaluate((node,{w,h,displacement})=>{
    const bounds=node.getBoundingClientRect(), matrix=node.getScreenCTM();
    const sx=w/bounds.width, sy=h/bounds.height, ox=matrix.e-bounds.x, oy=matrix.f-bounds.y;
    const element=name=>document.createElementNS("http://www.w3.org/2000/svg",name);
    const overlay=element("g"), clip=element("clipPath"), strips=element("g"), slide=element("g");
    overlay.id="calibration-print"; clip.id="reference-slits";
    // Render the reference with the same browser filter and subpixel placement as
    // the product photo. Only the interior of the lens is sampled below.
    overlay.append(clip,node.querySelector("[data-camera]").cloneNode());
    for(let n=16;n<26;n++){
      const slot=element("rect"); slot.setAttribute("x",14.5+n*4.04);
      slot.setAttribute("y",36);slot.setAttribute("width",1.01);slot.setAttribute("height",45);
      clip.append(slot);
    }
    strips.setAttribute("clip-path","url(#reference-slits)");
    slide.setAttribute("transform","translate("+displacement+")");
    slide.append(node.querySelector("[data-ink]").cloneNode());
    strips.append(slide); overlay.append(strips); node.append(overlay);
    const reference=[];
    for (const inSlit of [true,false]) {
      // Midway between frames the middle of a slit is exactly an ink edge.
      // Check the interiors of BOTH exposed stripes, away from raster filtering.
      const between=Math.abs(displacement/1.01-Math.round(displacement/1.01))>.1;
      const offsets=inSlit ? (between?[.25,.76]:[.505]) : [2.52];
      for(let slit=16;slit<26;slit++) for(const offsetMm of offsets) {
        const x=14.5+slit*4.04+offsetMm;
        for(let y=42;y<76;y+=2) {
          if(Math.hypot((x-99.35)/20.2,(y-58.7)/20.56)>.89) continue;
          const u=Math.floor((x*matrix.a+ox)*sx),v=Math.floor((y*matrix.d+oy)*sy);
          reference.push([u,v,inSlit]);
        }
      }
    }
    return reference;
  },{w:shot.width,h:shot.height,displacement});
  const expected=PNG.sync.read(await svg.screenshot());
  await svg.locator("#calibration-print").evaluate(node=>node.remove());
  for(const flag of [true,false]) {
    const points=samples.filter(p=>p[2]===flag);
    assert.ok(points.length>85);
    let error=0;
    for(const [x,y] of points) {
      const i=4*(y*shot.width+x);
      for(let k=0;k<3;k++) error+=Math.abs(expected.data[i+k]-shot.data[i+k]);
    }
    const mean=error/(3*points.length);
    assert.ok(mean<3,JSON.stringify({displacement,layer:flag?"ink":"cover",mean}));
  }
  return Buffer.from(samples.flatMap(([x,y])=>{
    const start=4*(y*shot.width+x);
    return Array.from(shot.data.subarray(start,start+3));
  }));
}

async function switchView(root,next,reduced) {
  const trace=await root.evaluate((el,name)=>new Promise(resolve=>{
    const svg=el.querySelector(".lc-scene"), widths=[svg.viewBox.baseVal.width];
    el.querySelector('[data-view="'+name+'"]').click();
    const start=performance.now();
    function sample(t) {
      widths.push(svg.viewBox.baseVal.width);
      if (t-start<350) requestAnimationFrame(sample); else resolve(widths);
    }
    sample(start);
  }),next);
  const from=trace[0],to=trace.at(-1);
  assert.ok(Math.abs(from-to)>2);
  const intermediate=trace.some(w=>w>Math.min(from,to)+.01 && w<Math.max(from,to)-.01);
  assert.equal(intermediate,!reduced);
  assert.equal(await root.locator('[data-view="'+next+'"]').getAttribute("aria-pressed"),"true");
}

async function pullByHand(page,root,touch) {
  const svg=root.locator(".lc-scene");
  await svg.scrollIntoViewIfNeeded();
  const rect=await svg.boundingBox();
  const grip=await svg.evaluate(node=>{
    const m=node.getScreenCTM(), r=node.getBoundingClientRect();
    return {x:190*m.a+m.e-r.x,y:51*m.d+m.f-r.y,scale:m.a};
  });
  const x=rect.x+grip.x,y=rect.y+grip.y;
  const cdp=touch ? await page.context().newCDPSession(page) : null;
  if(cdp) await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x,y}]});
  else {await page.mouse.move(x,y); await page.mouse.down();}
  for(const d of [36,60,105,120,180,188,171,120,21,0]) {
    const tx=x+d*grip.scale;
    if(cdp) await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:tx,y}]});
    else await page.mouse.move(tx,y,{steps:3});
    await root.locator("#lc-pull").evaluate((el,target)=>new Promise((resolve,reject)=>{
      const start=performance.now();
      function read() {
        if(Math.abs(+el.value-target)<=1.6) resolve();
        else if(performance.now()-start>1500) reject(new Error("drag "+el.value+" expected "+target));
        else requestAnimationFrame(read);
      }
      read();
    }),d);
    await pose(root,d,1.6);
  }
  if(cdp){await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});await cdp.detach();}
  else await page.mouse.up();
}

async function check(browser,url,width,reduced,inline) {
  const touch=width<500;
  const page=await browser.newPage({viewport:{width,height:850},deviceScaleFactor:2,
    hasTouch:touch,reducedMotion:reduced?"reduce":"no-preference"});
  const errors=[]; page.on("pageerror",e=>errors.push(e.message));
  try {
    await page.goto(url);
    const root=inline?page.frameLocator("iframe").locator("#lever-camera"):page.locator("#lever-camera");
    const svg=root.locator(".lc-scene"), slider=root.locator("#lc-pull");
    await slider.waitFor();
    await pose(root,0);
    await root.evaluate(el=>{
      window.registeredPrints=[...el.querySelectorAll("image")].map(image=>image.getAttribute("href"));
    });
    await switchView(root,"lens",reduced);
    const seen=new Map(),states=["闭合","微开","半开","露花","露花 · 卡已取出"];
    for(const d of [0,30,60,90,120,150,180,188,180,120,60,0]) {
      await slider.fill(String(d));
      const state=await pose(root,d);
      if(d%60===0 || d===188) assert.equal(state.phase,states[d===188?4:d/60]);
      const pixels=await inspectGlass(svg,Math.min(d,180)*3.03/180);
      if(seen.has(d)) assert.ok(seen.get(d).equals(pixels),"return did not reproduce view");
      seen.set(d,pixels);
    }
    assert.equal(new Set([0,60,120,180].map(d=>seen.get(d).toString("base64"))).size,4);
    assert.ok(seen.get(180).equals(seen.get(188)));
    await switchView(root,"inside",reduced);
    await slider.fill("96.4"); await pose(root,96.4);
    await page.waitForTimeout(210); await pose(root,96.4);
    await switchView(root,"whole",reduced); await pose(root,96.4);
    await slider.fill("0");
    await pullByHand(page,root,touch);
    await slider.focus(); await slider.press("End"); await pose(root,188);
    await slider.press("ArrowLeft"); await pose(root,187.9);
    await slider.press("Home"); await pose(root,0);
    await switchView(root,"camera",reduced);
    for(const viewport of [680,320,420,width]) {
      await page.setViewportSize({width:viewport,height:850});
      assert.ok(await root.evaluate(el=>el.ownerDocument.documentElement.scrollWidth<=el.ownerDocument.documentElement.clientWidth+1));
      await pose(root,0);
    }
    // Interrupt a zoom and reverse before it would have finished.
    const final=await root.evaluate(el=>new Promise(resolve=>{
      el.querySelector('[data-view="whole"]').click();
      setTimeout(()=>el.querySelector('[data-view="camera"]').click(),65);
      setTimeout(()=>resolve(el.querySelector("svg.lc-scene").viewBox.baseVal.width),460);
    }));
    assert.equal(final,216);
    assert.ok(await root.evaluate(el=>[...el.querySelectorAll("image")]
      .every((im,i)=>im.getAttribute("href")===window.registeredPrints[i])));
    assert.deepEqual(errors,[]);
    console.log((inline?"inline":"web")+" "+width+"px "+(reduced?"reduced":"normal")+" passed");
  } finally {await page.close();}
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
  try {
    const url=process.argv[2] || "http://127.0.0.1:4173/long-pull/";
    const urls=[[url,false]];
    if(process.argv[3]) urls.push([pathToFileURL(process.argv[3]).href,true]);
    for(const [location,inline] of urls)
      for (const width of [inline?736:1120,320])
        for (const reduced of [false,true]) await check(browser,location,width,reduced,inline);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
