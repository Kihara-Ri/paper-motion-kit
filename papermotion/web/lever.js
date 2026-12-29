(() => {
  "use strict";
  const root = document.getElementById("lever-camera");
  const el = selector => root.querySelector(selector);
  const g = JSON.parse(el("[data-model]").textContent);
  const svg = el(".lc-scene"), slider = el("#lc-pull"), card = el("[data-card]");
  const shuttle = el("[data-shuttle]"), crank = el("[data-crank]"), track = el("[data-track]");
  const tooth = el("[data-spring]"), shortPin = el("[data-short-pin]");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const boxes = {camera:[-10,-8,216,116], lens:[65,25,69,67],
    whole:[-11,-12,g.withdrawn+218,124], inside:[55,14,145,83]};
  const [axisX,axisY] = g.pivot;
  let distance = 0, mode = "camera", box = boxes.camera.slice(), drag = null, zoom = 0;

  function slotHeight(x) {
    const curve = g.track;
    let lo = 0, hi = curve.length-1;
    while (hi-lo>1) {
      const mid = (lo+hi)>>1;
      if (curve[mid][0] <= x) lo=mid; else hi=mid;
    }
    const [ax,ay] = curve[lo], [bx,by] = curve[hi];
    const t = Math.max(0,Math.min(1,(x-ax)/(bx-ax)));
    return ay+(by-ay)*t;
  }

  // Solve pin-in-slot contact on the actual cutter trace, in card coordinates.
  function leverAngle(d) {
    if (d<=0) return -g.limit;
    if (d>=g.travel) return g.limit;
    let lo = -g.limit, hi = g.limit;
    for (let i=0;i<30;i++) {
      const a = (lo+hi)/2;
      const x = axisX+g.longArm*Math.cos(a)-d, y = axisY+g.longArm*Math.sin(a);
      if (y<slotHeight(x)) lo=a; else hi=a;
    }
    return (lo+hi)/2;
  }
  function place(value) {
    if (!Number.isFinite(value)) return;
    distance = Math.max(0,Math.min(g.withdrawn,Math.round(value*10)/10));
    const a = leverAngle(distance);
    const x = axisX+g.shortArm*Math.sin(a), y = axisY-g.shortArm*Math.cos(a);
    const slide = x-g.outputHome;
    card.setAttribute("transform","translate("+distance+" 0)");
    track.setAttribute("transform","translate("+distance+" 0)");
    crank.setAttribute("transform","rotate("+(a*180/Math.PI)+")");
    shuttle.setAttribute("transform","translate("+slide+" 0)");
    shortPin.setAttribute("cx",x); shortPin.setAttribute("cy",y);
    const nearestNotch = Math.min(slide,g.stroke-slide);
    const lift = g.springTipY-g.shuttleTop-g.notchDepth*Math.max(0,1-nearestNotch/g.notchHalf);
    tooth.setAttribute("d",g.spring.map(([sx,sy],i) => {
      const flex = Math.max(0,Math.min(1,(sx-80)/17))**2;
      return (i ? "L":"M")+sx+" "+(sy-lift*flex);
    }).join(" ")+"Z");
    const q = Math.max(0,Math.min(g.labels.length-1,slide/g.slit));
    const nearest = Math.round(q);
    const phase = distance>=g.withdrawn ? "露花 · 卡已取出"
      : Math.abs(q-nearest)<.001 ? g.labels[nearest]
      : g.labels[Math.floor(q)]+" → "+g.labels[Math.ceil(q)];
    slider.value = distance;
    slider.style.setProperty("--lc-spent",distance/g.withdrawn*100+"%");
    el("[data-distance]").value = distance+" mm";
    el("[data-shift]").value = slide.toFixed(2)+" mm";
    el("[data-phase]").textContent = phase;
    slider.setAttribute("aria-valuetext",distance+" 毫米，"+phase+"，印片 "+slide.toFixed(2)+" 毫米");
  }
  function viewBox(values) {
    box = values;
    svg.setAttribute("viewBox",values.join(" "));
  }
  function setMode(next, animate) {
    if (!Object.hasOwn(boxes,next)) return;
    mode = next; root.dataset.mode = next;
    for (const btn of root.querySelectorAll("[data-view]"))
      btn.setAttribute("aria-pressed",String(btn.dataset.view===next));
    cancelAnimationFrame(zoom); zoom=0;
    const from = box.slice(), target = boxes[next];
    if (!animate || reduced.matches) { viewBox(target.slice()); return; }
    const start = performance.now();
    function draw(now) {
      const t = Math.min(1,(now-start)/300), mix = t*t*(3-2*t);
      viewBox(from.map((v,i)=>v+(target[i]-v)*mix));
      if (t<1) zoom=requestAnimationFrame(draw); else zoom=0;
    }
    zoom=requestAnimationFrame(draw);
  }
  function save() {
    el("[data-announcement]").textContent=slider.getAttribute("aria-valuetext");
    window.openai?.setWidgetState?.({modelContent:{mechanism:"lever-sleeve",pullMm:distance},
      privateContent:{view:mode}})?.catch(()=>{});
  }
  function restore(state) {
    if (state?.modelContent?.mechanism!=="lever-sleeve") return;
    const view=state.privateContent?.view;
    if (view!==mode) setMode(view,false);
    place(state.modelContent.pullMm);
  }
  slider.addEventListener("input",()=>place(Number(slider.value)));
  slider.addEventListener("change",save);
  for (const btn of root.querySelectorAll("[data-view]"))
    btn.addEventListener("click",()=>{setMode(btn.dataset.view,true);save();});
  svg.addEventListener("pointerdown",e=>{
    if (!e.isPrimary || e.button!==0) return;
    const matrix = svg.getScreenCTM();
    drag={id:e.pointerId,x:(e.clientX-matrix.e)/matrix.a,d:distance};
    svg.setPointerCapture(e.pointerId); svg.setAttribute("data-grab","");
  });
  function follow(e) {
    if (drag?.id!==e.pointerId) return;
    const matrix = svg.getScreenCTM();
    place(drag.d+(e.clientX-matrix.e)/matrix.a-drag.x);
  }
  svg.addEventListener("pointermove",follow);
  svg.addEventListener("pointerup",follow);
  svg.addEventListener("lostpointercapture",()=>{drag=null;svg.removeAttribute("data-grab");save();});
  reduced.addEventListener("change",()=>{if(reduced.matches) setMode(mode,false);});
  window.addEventListener("openai:set_globals",e=>{
    if (e.detail?.globals && "widgetState" in e.detail.globals) restore(e.detail.globals.widgetState);
  });
  place(0); restore(window.openai?.widgetState);
})();
