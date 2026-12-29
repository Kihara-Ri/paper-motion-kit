(() => {
  const root = document.getElementById("stock-pull-sampler");
  const find = selector => root.querySelector(selector);
  const model = JSON.parse(find("#sc-stock").textContent);
  const svg = find(".sc-stage");
  const select = find("#sc-item"), slider = find("#sc-distance");
  const ink = find("[data-ink]"), paper = find("[data-paper]");
  const distanceLabel = find("[data-distance]"), note = find("[data-note]");
  const ticks = [...root.querySelectorAll("[data-tick]")];
  const buttons = [...root.querySelectorAll("[data-view]")];
  const nudges = [...root.querySelectorAll("[data-nudge]")];
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const scan = model.layout === "scanimation";
  const fullDraw = model.layout !== "sampler";
  let item = model.items[0], mode = fullDraw ? "full" : "detail", distance = 0, first = 0, last = 0;
  let frame = 0, targetBox, drag;
  const hundredth = n => Math.round(n * 100) / 100;
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const mm = n => hundredth(n).toFixed(2) + " mm";

  function viewBox() {
    if (mode === "full") return [-5, -6, model.width + model.trim[0] + 10, model.height + 12];
    const [cx, cy, rx, ry] = item.focus;
    const w = 2*rx + 12, h = 2*ry + 10;
    if (scan) return [cx-w/2, cy+model.inset-h/2, w, h];
    if (fullDraw) return [cx-w*.20,cy-h/2,w,h];
    if (item.mode === "edge") return [cx - 9, cy - h/2 + 5, w, h];
    return [cx + first - w/2, cy + model.inset - h/2, w, h];
  }
  function moveView(animate) {
    cancelAnimationFrame(frame);
    targetBox = viewBox();
    const write = box => svg.setAttribute("viewBox", box.join(" "));
    const start = svg.getAttribute("viewBox").split(/\s+/).map(Number);
    if (!animate || reduced.matches || start.every((v,i) => Math.abs(v-targetBox[i]) < .00001)) {
      write(targetBox);
      return;
    }
    const began = performance.now();
    function tick(now) {
      const t = clamp((now-began)/260, 0, 1);
      const ease = t*t*(3-2*t);
      write(t === 1 ? targetBox : start.map((v,i) => v + (targetBox[i]-v)*ease));
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  }
  function stateName() {
    if (distance === model.width) return "内卡已完全抽出";
    if (scan) {
      if (distance >= model.lastSlotEdge) return "内卡已离开栅窗";
      if (distance+item.focus[0]-item.focus[2] >= model.lastSlotEdge) return "主体已移出栅窗";
      return "透过竖缝看" + item.title;
    }
    if (fullDraw) {
      const exposed = Math.max(0, distance + model.trim[0] - model.width);
      return exposed ? "已露出 " + mm(exposed) : "纸边仍在套内";
    }
    if (item.mode === "edge") {
      let visible = "花苞藏在套口内";
      for (let i=0; i<item.stages.length; i++) {
        const [start, end] = item.stages[i];
        if (distance >= end) visible = item.labels[i] + "已露出";
        else if (distance > start) visible = item.labels[i] + "正在露出";
      }
      return visible;
    }
    if (distance + item.focus[0] - item.focus[2] >= model.window[0] + model.window[2]) {
      return "图案已离开栅窗";
    }
    if (item.mode === "moire") return "透栅观察明暗带";
    const t = (distance/item.cycle) % 1;
    if (t < .013 || t > .987) return item.labels[0];
    if (Math.abs(t-.5) < .013) return item.labels[1];
    return (t < .5 ? item.labels : [...item.labels].reverse()).join(" → ");
  }
  function position(value) {
    distance = hundredth(clamp(value, first, last));
    paper.setAttribute("transform", "translate("+distance+" "+model.inset+")");
    slider.value = distance;
    const status = stateName(), label = mm(distance);
    distanceLabel.textContent = label;
    slider.setAttribute("aria-valuetext", label + "，" + status);
    let instruction = item.note;
    if (scan && distance >= model.lastSlotEdge) {
      instruction = distance < model.width ? "纸尾已经过最后一条透光缝，继续向右就能取出内卡。" :
        mode === "detail" ? "整张内卡已取出。点「整张抽出」查看套外的印纹。" : "整张内卡已取出，右边就是纸上实际印的图案。";
    }
    if (note.textContent !== instruction) note.textContent = instruction;
    for (const b of nudges) {
      b.disabled = Number(b.dataset.nudge) < 0 ? distance <= first : distance >= last;
    }
  }
  function downloads() {
    const page = root.closest("[data-studio]");
    if (!page) return;
    for (const kind of ["pdf", "png"]) {
      const link = page.querySelector("[data-current-"+kind+"]");
      if (link) {
        link.href = "stock-" + item.key + "." + kind;
        link.setAttribute("aria-label", "下载" + item.title + " " + kind.toUpperCase());
      }
    }
    const title = page.querySelector("[data-current-title]");
    if (title) title.textContent = item.title;
    const method = page.querySelector("[data-method]");
    if (method) method.textContent = item.method;
  }
  function configure(animate, savedStart) {
    select.value = item.key;
    if (ink.getAttribute("href") !== item.src) {
      ink.setAttribute("width", item.imageMm[0]);
      ink.setAttribute("height", item.imageMm[1]);
      ink.setAttribute("href", item.src);
    }
    const fine = !fullDraw && mode === "detail" && item.cycle > 0;
    first = fine ? hundredth(Math.floor((distance+.000001)/item.cycle)*item.cycle) : 0;
    if (fine && Number.isFinite(savedStart) && savedStart >= 0 && savedStart <= distance &&
        distance <= hundredth(savedStart+item.cycle) &&
        Math.abs(savedStart/item.cycle-Math.round(savedStart/item.cycle)) < .002) first = savedStart;
    last = fine ? Math.min(model.width, hundredth(first+item.cycle)) : model.width;
    slider.min = first;
    slider.max = last;
    const labels = fullDraw ? ["插到底","半程","抽出"] :
      fine && item.mode === "pair" ? [item.labels[0],item.labels[1],item.labels[0]] : [];
    for (const [i,tick] of ticks.entries()) {
      const value = hundredth(first+(last-first)*i/2);
      tick.textContent = (labels[i] && last-first >= item.cycle-.015 ? labels[i]+" " : "") + value + " mm";
    }
    for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.view === mode));
    find("#sc-art-title").textContent = item.title + "。固定竖栅下的一张印纸，可以拖动或用下方滑杆抽出。";
    position(distance);
    moveView(animate);
    downloads();
  }
  function commit() {
    find("[data-announce]").textContent = item.title + "，" + mm(distance) + "，" + stateName();
    window.openai?.setWidgetState?.({
      modelContent: { layout: model.layout, design: item.key, distanceMm: distance },
      privateContent: { view: mode, startMm: first }
    })?.catch(() => {});
  }
  function restore(snapshot, animate) {
    const saved = snapshot?.modelContent;
    if ((saved?.layout || "sampler") !== model.layout) return false;
    const selected = model.items.find(entry => entry.key === saved?.design);
    if (!selected || !Number.isFinite(saved.distanceMm)) return false;
    item = selected;
    mode = snapshot.privateContent?.view === "detail" ? "detail" :
      snapshot.privateContent?.view === "full" || fullDraw ? "full" : "detail";
    distance = clamp(saved.distanceMm, 0, model.width);
    configure(animate, snapshot.privateContent?.startMm);
    return true;
  }
  select.addEventListener("change", () => {
    item = model.items.find(entry => entry.key === select.value);
    distance = 0;
    configure(true);
    commit();
  });
  for (const button of buttons) button.addEventListener("click", () => {
    if (mode === button.dataset.view) return;
    mode = button.dataset.view;
    configure(true);
    commit();
  });
  slider.addEventListener("input", () => position(slider.valueAsNumber));
  slider.addEventListener("change", commit);
  for (const b of nudges) b.addEventListener("click", () => {
    position(distance + Number(b.dataset.nudge)*model.period/4);
    commit();
  });
  svg.addEventListener("pointerdown", e => {
    if (e.button !== 0 || drag) return;
    cancelAnimationFrame(frame);
    drag = { id:e.pointerId, x:e.clientX, distance, scale:svg.getScreenCTM().a };
    svg.setPointerCapture(e.pointerId);
    svg.setAttribute("data-dragging", "");
  });
  svg.addEventListener("pointermove", e => {
    if (drag?.id === e.pointerId) position(drag.distance+(e.clientX-drag.x)/drag.scale);
  });
  function finish(e) {
    if (drag?.id !== e.pointerId) return;
    drag = null;
    svg.removeAttribute("data-dragging");
    moveView(true);
    commit();
  }
  for (const event of ["pointerup","pointercancel","lostpointercapture"]) svg.addEventListener(event,finish);
  reduced.addEventListener("change", () => { if (reduced.matches) moveView(false); });
  window.addEventListener("openai:set_globals", e => {
    if (e.detail?.globals?.widgetState) restore(e.detail.globals.widgetState, true);
  });
  if (!restore(window.openai?.widgetState, false)) {
    if (scan && root.closest("[data-studio]")) {
      const params = new URLSearchParams(location.search);
      item = model.items.find(entry => entry.key === params.get("card")) || item;
      if (params.get("view") === "detail") mode = "detail";
    }
    configure(false);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded",downloads,{once:true});
})();
