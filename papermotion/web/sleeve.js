(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const p = JSON.parse($("build-data").textContent);
  const face = p.face;
  const [w, h] = p.trimMm;
  const inset = (face.height - h) / 2;
  const outline = new Path2D(face.outline);
  const grille = new Path2D(outline);
  for (const hole of face.holes) grille.rect(...hole);

  const canvas = $("view"), ctx = canvas.getContext("2d");
  const bench = document.querySelector(".bench");
  const slider = $("pull"), travel = $("travel"), flip = $("flip"), frameButton = $("frame");
  const stock = p.existingSleeve;
  const panels = p.edgePanels;
  const stroke = p.strokeMm;
  const scale = p.phaseScale ? createGratingScale(p.phaseScale) : null;
  let focusAnchor = 0, focusRange = scale?.boundsAt(0);
  const closeLimit = stroke ? p.releaseMm : panels ? panels[panels.length-1].pull[1] : p.maxPullMm;
  const focusButton = $("focus");
  focusButton.hidden = !p.focusMm;
  if (stroke) {
    document.body.classList.add("short-stroke");
    $("detail").hidden = true;
    focusButton.textContent = "镜头近看";
    canvas.setAttribute("aria-label","固定的红色栅格封套和带大镜头的相机内卡，向右拖可整张取出");
    const endLabel = $("range-end");
    endLabel.parentNode.firstElementChild.textContent = "0 mm";
  } else if (stock && !panels) $("wide").parentNode.append($("wide"));
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const nearAtStart = stock && !panels && !stroke;
  const pose = { d: 0, zoom: scale ? 2 : nearAtStart ? 1 : 0, turn: 0 };
  let mode = scale ? "focus" : nearAtStart ? "detail" : "wide", goal = null, motion = null, drag = null;
  let frameTarget = 0;
  document.body.classList.toggle("existing-sleeve",Boolean(stock));
  flip.hidden = Boolean(stock || scale && !p.back);
  frameButton.hidden = !stock || Boolean(stroke);
  let paper, front, back, plate, assembly, previousTile;
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(n, hi));
  const lerp = (a, b, t) => a + (b - a) * t;
  const turning = () => pose.turn > 0 && pose.turn < 1;
  const limit = () => scale && mode === "focus" ? focusRange.max : mode === "wide" ? p.releaseMm : closeLimit;
  const modeZoom = () => mode === "wide" ? 0 : mode === "detail" ? 1 : 2;
  const labels = Array.isArray(p.frameLabels) ? p.frameLabels : [];
  const hit = document.createElement("canvas").getContext("2d");
  function setRuler() {
    const range = mode === "focus" ? focusRange : scale.whole;
    slider.min = range.min;
    slider.max = range.max;
    scale.setTicks($("phase-ticks"), range);
    document.querySelector("label[for=pull]").textContent = range.fine ? "镜头微调 · 抽出距离" : "整卡抽出距离";
  }
  if (scale) {
    document.body.classList.add("four-frame");
    $("phase-ticks").hidden = false;
    setRuler();
  }
  let nearBox = stock ? [0,-inset,face.width,face.height] : p.windowMm;
  if (panels) {
    const top = Math.min(...panels.map(item => item.box[1]));
    const bottom = Math.max(...panels.map(item => item.box[1]+item.box[3]));
    const panelWidth = Math.max(...panels.map(item => item.box[2]));
    nearBox = [face.width-panelWidth*.75, top-4, panelWidth*2.6, bottom-top+12];
  }
  const grain = Math.max(1, Math.min(p.stripPx,
    Math.floor(p.slitMm * Math.sqrt(16e6 / (face.width * face.height))))) / p.slitMm;

  function surface() {
    const tile = document.createElement("canvas");
    tile.width = Math.ceil(face.width * grain);
    tile.height = Math.ceil(face.height * grain);
    return tile;
  }

  function load(src) {
    if (!src) return Promise.resolve(null);
    const image = new Image();
    image.src = src;
    return image.decode().then(() => image);
  }

  function printArt(c, image, x, y) {
    c.save();
    c.beginPath(); c.rect(x, y, w, h); c.clip();
    if (image) c.drawImage(image, x, y, p.width * p.pixelMm, p.height * p.pixelMm);
    c.restore();
  }

  function drawFace(c) {
    c.save();
    c.clip(grille, "evenodd");
    c.fillStyle = face.color;
    c.fillRect(0, 0, face.width, face.height);
    printArt(c, front, 0, inset);
    const light = c.createLinearGradient(0, 0, face.width, face.height);
    light.addColorStop(0, "rgba(255,244,225,.05)");
    light.addColorStop(.6, "rgba(255,255,255,0)");
    light.addColorStop(1, "rgba(53,12,20,.06)");
    c.fillStyle = light;
    c.fillRect(0, 0, face.width, face.height);
    c.restore();
  }

  function preparePlate() {
    plate = surface();
    const c = plate.getContext("2d");
    c.scale(grain, grain);
    drawFace(c);
    assembly = surface();
  }

  function faceTile() {
    const d = Math.min(pose.d, face.width);
    const reverse = pose.turn > .5 && d < face.width;
    if (previousTile && previousTile.d === d && previousTile.reverse === reverse) return assembly;
    const c = assembly.getContext("2d");
    c.save();
    c.clearRect(0, 0, assembly.width, assembly.height);
    c.scale(grain, grain);
    c.clip(outline);
    // The folded pocket has a solid paper back. Uncovered slits reveal this stock.
    c.fillStyle = "#ebe8db";
    c.fillRect(0, 0, face.width, face.height);
    if (d < face.width) {
      c.fillStyle = "#fff";
      c.fillRect(d, inset, w, h);
      printArt(c, reverse ? back : paper, d, inset);
    }
    c.drawImage(plate, 0, 0, plate.width / grain, plate.height / grain);
    c.restore();
    previousTile = { d, reverse };
    return assembly;
  }

  function camera() {
    const { width, height } = canvas.getBoundingClientRect();
    const margin = clamp(width * .037, 11, 44);
    const world = p.releaseMm + w;
    const wide = Math.min((width - 2*margin) / world, (height - 24) / face.height);
    // For a bought sleeve show the complete outer rim in the short-stroke view.
    const [wx, wy, ww, wh] = nearBox;
    const close = Math.min((width - 2*margin) / (ww + 8), (height - 12) / (wh + 8));
    const sleeveZoom = Math.min(pose.zoom, 1);
    const trackX = scale && focusRange.fine ? focusAnchor : stroke ? pose.d : 0;
    let s = lerp(wide, close, sleeveZoom);
    let x = lerp((width - wide*world)/2, width/2 - close*(trackX + wx + ww/2), sleeveZoom);
    let y = lerp((height - wide*face.height)/2, height/2 - close*(wy + inset + wh/2), sleeveZoom);
    if (pose.zoom > 1 && p.focusMm) {
      const [fx, fy, fw, fh] = p.focusMm;
      const detail = Math.min((width-2*margin)/fw, (height-14)/fh);
      const t = pose.zoom - 1;
      s = lerp(close, detail, t);
      x = lerp(x, width/2 - detail*(trackX+fx+fw/2), t);
      y = lerp(y, height/2 - detail*(inset+fy+fh/2), t);
    }
    return { width, height, s, x, y };
  }

  function guides(c, v) {
    const alpha = Math.max(0, 1 - pose.zoom) * clamp(1 - pose.d/(p.releaseMm*.72), 0, 1);
    if (alpha < .01) return;
    const left = v.x + p.releaseMm*v.s, right = left + w*v.s;
    const top = v.y + inset*v.s, bottom = top + h*v.s;
    const length = clamp(5*v.s, 5, 14);
    c.save();
    c.globalAlpha = alpha;
    c.strokeStyle = "#a7b6a3"; c.lineWidth = 1;
    c.beginPath();
    for (const [x,sx] of [[left,1],[right,-1]]) {
      for (const [y,sy] of [[top,1],[bottom,-1]]) {
        c.moveTo(x+sx*length,y); c.lineTo(x,y); c.lineTo(x,y+sy*length);
      }
    }
    c.stroke();
    const cx = (left+right)/2, cy = (top+bottom)/2;
    const arm = clamp(9*v.s, 13, 27);
    c.font = "500 " + (v.width < 550 ? 11 : 13) + "px system-ui, sans-serif";
    const cueLeft = cx - Math.max(arm, c.measureText("向右抽出").width/2);
    const sheetRight = v.x + (pose.d+w)*v.s;
    c.globalAlpha *= clamp((cueLeft-sheetRight)/(8*v.s),0,1);
    c.strokeStyle = "#68816c"; c.lineWidth = 1.3;
    c.beginPath(); c.moveTo(cx-arm,cy-8); c.lineTo(cx+arm,cy-8);
    c.moveTo(cx+arm-5,cy-13); c.lineTo(cx+arm,cy-8); c.lineTo(cx+arm-5,cy-3); c.stroke();
    c.fillStyle = "#526a57"; c.textAlign = "center";
    c.fillText("向右抽出",cx,cy+15);
    c.restore();
  }

  function renderCard(c, v, dpr) {
    c.save();
    c.translate(v.x, v.y); c.scale(v.s, v.s);
    c.save();
    c.shadowColor = "rgba(32,45,32,.24)";
    c.shadowBlur = Math.max(4, 2.2*v.s)*dpr;
    c.shadowOffsetY = Math.max(2, 1.3*v.s)*dpr;
    c.fillStyle = "#ebe8db"; c.fill(outline);
    c.restore();
    // The loose sheet turns about its vertical centre after clearing the sleeve.
    const angle = Math.PI*pose.turn;
    const lift = Math.sin(angle);
    c.save();
    c.translate(pose.d + w/2, inset + h/2 - 2.8*lift);
    c.scale(Math.max(Math.abs(Math.cos(angle)), .28/w), 1);
    c.save();
    c.shadowColor = "rgba(47,47,33,.21)";
    c.shadowBlur = (1.1 + 2*lift)*v.s*dpr;
    c.shadowOffsetY = (.7 + 2*lift)*v.s*dpr;
    c.fillStyle = "#fff"; c.fillRect(-w/2, -h/2, w, h);
    c.restore();
    printArt(c, pose.turn > .5 ? back : paper, -w/2, -h/2);
    if (lift > .001) {
      c.fillStyle = "rgba(64,53,34," + .14*lift + ")";
      c.fillRect(-w/2,-h/2,w,h);
    }
    c.strokeStyle = "#beb8aa"; c.lineWidth = .18; c.strokeRect(-w/2,-h/2,w,h);
    c.restore();
    if (scale) {
      // Sample the moving ink only once. At high magnification a second raster
      // pass can mix neighbouring strips in the middle of a one-millimetre slit.
      drawFace(c);
    } else {
      const tile = faceTile();
      c.drawImage(tile, 0, 0, tile.width/grain, tile.height/grain);
    }
    c.lineWidth = .16; c.strokeStyle = "rgba(75,30,36,.48)"; c.stroke(outline);
    c.restore();
  }

  function textAt(id, message) {
    const el = $(id);
    if (el.textContent !== message) el.textContent = message;
  }

  function edgeCaption(d) {
    const full = panels.filter(panel => d >= panel.pull[1]).length;
    if (full === panels.length) return full + " 幅全部露出 · " + panels[full-1].label;
    const next = panels[full];
    if (d > next.pull[0]) return "套口正在露出 · " + next.label;
    return full ? "已露出 " + full + " 幅 · " + panels[full-1].label : "上沿图带在套内";
  }

  function shutterCaption(d) {
    const [cx,,rx] = p.lensMm;
    if (d >= face.width) return "整张取出 · 内卡印图";
    if (d + cx - rx >= face.width) return "镜头已出套 · 内卡印图";
    const gridEnd = p.windowMm[0] + p.windowMm[2];
    if (d + cx - rx >= gridEnd) return "镜头已离开竖栅 · 部分仍在套口";
    if (d + cx + rx > gridEnd) return "镜头经过竖栅右边缘";
    const pitch = p.frameCount*p.slitMm;
    const phase = d % pitch;
    const slitTravel = Math.min(phase, pitch-phase);
    if (slitTravel < .005) return "栅缝对准快门印纹";
    if (slitTravel >= stroke-.005) return "栅缝对准鸢尾花纹";
    return "栅缝露出两种印纹";
  }

  function render() {
    if (!paper) return;
    bench.setAttribute("aria-busy", String(Boolean(motion)));
    const v = camera();
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    const pixelsW = Math.round(v.width*dpr), pixelsH = Math.round(v.height*dpr);
    if (canvas.width !== pixelsW || canvas.height !== pixelsH) {
      canvas.width = pixelsW; canvas.height = pixelsH;
    }
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,v.width,v.height);
    guides(ctx,v);
    renderCard(ctx,v,dpr);

    const d = pose.d, clear = d >= face.width;
    const status = turning() ? "正在翻面" : clear ? "内页已取出" : d <= .001 ? "内页已收拢" : "内页已拉出";
    textAt("status", status);
    const phase = d / p.slitMm;
    const index = Math.round(phase) % p.frameCount;
    let caption;
    if (turning()) caption = "内页翻面中";
    else if (pose.turn === 1) caption = "内页背面";
    else if (scale) caption = scale.caption(d);
    else if (stroke) caption = shutterCaption(d);
    else if (panels) caption = edgeCaption(d);
    else if (clear) caption = "内页正面 · 交织图";
    else if (d > p.maxPullMm) caption = "抽出途中 · 交织图逐渐露出";
    else if (Math.abs(phase - Math.round(phase)) > .006) caption = "栅格内 · 两帧过渡";
    else caption = "栅格内 · " + (labels[index] || "第 " + (index+1) + " 帧");
    textAt("phase",caption);
    const amount = d.toFixed(2);
    if ($("distance").firstChild.nodeValue !== amount+" ") $("distance").firstChild.nodeValue = amount+" ";
    slider.max = Math.max(limit(),d);
    slider.value = d;
    slider.style.setProperty("--spent", (100*(d-Number(slider.min))/(Number(slider.max)-Number(slider.min)))+"%");
    slider.setAttribute("aria-valuetext",amount + " 毫米，" + caption);
    slider.disabled = turning();
    const home = goal === "out" || (goal !== "home" && clear);
    travel.dataset.home = String(home);
    travel.lastElementChild.textContent = home ? "推回纸套" : panels ? "慢慢抽出" : stock ? "抽出整张" : "抽出内页";
    flip.disabled = !clear || goal === "home";
    flip.lastElementChild.textContent = (goal === "back" || (goal !== "front" && pose.turn >= .5)) ? "翻回正面" : "翻看背面";
    if (stock && !stroke) {
      const showFlip = clear && Boolean(back);
      flip.hidden = !showFlip;
      frameButton.hidden = showFlip;
      frameButton.disabled = (!panels && d > p.maxPullMm) || turning();
      if (panels) {
        frameButton.lastElementChild.textContent = d < closeLimit ? "看下一幅" : "从头看";
      } else {
        const next = nextFrame();
        frameButton.lastElementChild.textContent = labels[next]?.startsWith("快门")
          ? (next === 0 ? "看闭合帧" : "看打开帧") : "切换一帧";
      }
    }
    $("wide").setAttribute("aria-pressed",String(mode === "wide"));
    $("detail").setAttribute("aria-pressed",String(mode === "detail"));
    focusButton.setAttribute("aria-pressed",String(mode === "focus"));
    let endLabel = mode === "wide" ? "完全取出" : closeLimit+" mm";
    if (stroke) endLabel = p.releaseMm+" mm · 完全取出";
    textAt("range-end",endLabel);
  }

  function cancel() {
    if (motion) cancelAnimationFrame(motion.frame);
    motion = null; goal = null;
  }

  function play(intent, steps) {
    cancel();
    goal = intent;
    const job = {frame: 0, steps: steps.slice()};
    motion = job;
    function next() {
      const step = job.steps.shift();
      if (!step) { motion = null; goal = null; render(); return; }
      const start = { ...pose };
      const keys = Object.keys(step.to);
      if (reduced.matches || (!step.hold && keys.every(k => start[k] === step.to[k]))) {
        Object.assign(pose,step.to); next(); return;
      }
      const time = performance.now();
      function tick(now) {
        const t = clamp((now-time)/step.ms,0,1);
        const u = t*t*(3-2*t);
        for (const k of keys) pose[k] = lerp(start[k],step.to[k],u);
        if (t === 1) { Object.assign(pose,step.to); render(); next(); }
        else { if (!step.hold) render(); job.frame = requestAnimationFrame(tick); }
      }
      job.frame = requestAnimationFrame(tick);
    }
    // Keep the last command available if the system preference changes mid-motion.
    job.finish = () => {
      cancelAnimationFrame(job.frame);
      for (const step of steps) Object.assign(pose,step.to);
      motion = null; goal = null; render();
    };
    next(); render();
  }

  function frontFirst() {
    if (pose.turn === 0) return [];
    const safe = pose.d < face.width ? [{to:{d:p.releaseMm,zoom:0},ms:590}] : [];
    return [...safe,{to:{turn:0},ms:380}];
  }

  function selectMode(value) {
    if (mode === value && !motion) return;
    mode = value;
    if (scale) {
      if (value === "focus") {
        focusAnchor = pose.d;
        focusRange = scale.boundsAt(pose.d);
      }
      setRuler();
    }
    if (stroke) {
      play("view",[{to:{zoom:modeZoom()},ms:470}]);
    } else if (value === "wide") {
      const settle = turning() ? [{to:{turn:Math.round(pose.turn)},ms:210}] : [];
      play("view",[...settle,{to:{zoom:0},ms:360}]);
    } else {
      const target = panels ? Math.min(pose.d, closeLimit)
        : pose.d > p.maxPullMm || pose.turn !== 0 ? 0 : pose.d;
      play("view",[...frontFirst(),{to:{d:target,zoom:modeZoom()},ms:540}]);
    }
  }

  function travelClick() {
    const home = travel.dataset.home === "true";
    mode = "wide";
    if (home) {
      play("home",[...frontFirst(),{to:{d:0,zoom:0},ms:760}]);
    } else {
      const steps = [];
      if (turning()) steps.push({to:{turn:Math.round(pose.turn)},ms:220});
      // Give the short first frame change time to read before the card comes out.
      const firstOpening = p.slitMm;
      if (!panels && pose.turn === 0 && pose.d < firstOpening) {
        steps.push({to:{d:firstOpening},ms:360}, {to:{},ms:420,hold:true});
      }
      if (panels) steps.push({to:{zoom:0},ms:360});
      let duration = 980;
      if (panels) duration = Math.max(550, 5200*(1-pose.d/p.releaseMm));
      steps.push({to:{d:p.releaseMm,zoom:0},ms:duration});
      play("out",steps);
    }
  }

  function nextFrame() {
    const base = goal === "frame" ? frameTarget : Math.round(pose.d/p.slitMm);
    return (base + 1) % p.frameCount;
  }
  frameButton.addEventListener("click",() => {
    if (panels) {
      const start = goal === "panel" ? frameTarget : pose.d;
      const next = panels.find(panel => panel.pull[1] > start+.005);
      frameTarget = next ? next.pull[1] : 0;
      mode = "detail";
      play("panel",[...frontFirst(),{to:{d:frameTarget,zoom:1},ms:650}]);
      return;
    }
    frameTarget = nextFrame();
    play("frame",[{to:{d:frameTarget*p.slitMm,zoom:modeZoom()},ms:470}]);
  });

  function manual(d) {
    cancel();
    const min = scale && mode === "focus" ? focusRange.min : 0;
    pose.d = clamp(d,min,limit());
    render();
  }

  function settleView() {
    const zoom = modeZoom();
    if (pose.zoom !== zoom) play("view",[{to:{zoom},ms:220}]);
  }

  function canGrab(e) {
    if (!paper || turning()) return false;
    const box = canvas.getBoundingClientRect(), v = camera();
    const x = (e.clientX-box.left-v.x)/v.s, y = (e.clientY-box.top-v.y)/v.s;
    const slop = Math.min(10, 12/v.s);
    if (x < pose.d-slop || x > pose.d+w+slop || y < inset-slop || y > inset+h+slop) return false;
    if (scale && mode === "focus") return true;
    if (!stroke || x >= face.width) return true;
    if (scale && !hit.isPointInPath(outline,x,y)) return true;
    const reach = e.pointerType === "touch" ? Math.min(slop, p.slitMm) : 0;
    return face.holes.some(([hx,hy,hw,hh]) =>
      x+reach >= hx && x-reach <= hx+hw && y+reach >= hy && y-reach <= hy+hh);
  }

  canvas.addEventListener("pointerdown", e => {
    if (!e.isPrimary || e.button !== 0 || !canGrab(e)) return;
    // A grab during a return takes ownership at the currently visible position.
    if (mode !== "wide" && pose.d > closeLimit) mode = "wide";
    cancel();
    const view = camera();
    // The close-up gives one optical half-period a comfortable drag distance.
    const fine = stroke && mode === "focus" && (!scale || focusRange.fine);
    const dragScale = fine ? Math.min(440, view.width*.43)/stroke : view.s;
    drag = {id:e.pointerId, startX:e.clientX, d:pose.d, scale:dragScale};
    canvas.dataset.dragging = "true";
    canvas.setPointerCapture(e.pointerId);
    render();
  });
  function follow(e) {
    if (drag && drag.id === e.pointerId) manual(drag.d+(e.clientX-drag.startX)/drag.scale);
    else if (e.pointerType === "mouse") canvas.dataset.hit = String(canGrab(e));
  }
  canvas.addEventListener("pointermove",follow);
  canvas.addEventListener("pointerup",follow);
  canvas.addEventListener("lostpointercapture",() => {
    drag = null; canvas.dataset.dragging = "false";
    settleView();
  });
  function setFromSlider(d) {
    if (mode !== "wide" && pose.d > closeLimit) mode = "wide";
    manual(d);
    settleView();
  }
  slider.addEventListener("input",() => setFromSlider(Number(slider.value)));
  slider.addEventListener("keydown", e => {
    if (!["ArrowLeft","ArrowRight","ArrowDown","ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    const step = e.key === "ArrowRight" || e.key === "ArrowUp" ? 1 : -1;
    const increment = stroke && mode === "focus" ? .01 : panels || stroke ? 1 : p.slitMm;
    const phase = pose.d/increment;
    setFromSlider((step > 0 ? Math.floor(phase+1e-7)+1 : Math.ceil(phase-1e-7)-1)*increment);
  });
  if (!stroke) travel.addEventListener("click",travelClick);
  flip.addEventListener("click",() => {
    if (pose.d < face.width) return;
    const toBack = !(goal === "back" || (goal !== "front" && pose.turn >= .5));
    play(toBack ? "back" : "front",[{to:{turn:toBack ? 1 : 0},ms:430}]);
  });
  $("wide").addEventListener("click",() => selectMode("wide"));
  $("detail").addEventListener("click",() => selectMode("detail"));
  focusButton.addEventListener("click",() => selectMode("focus"));
  reduced.addEventListener("change",() => { if (reduced.matches) motion?.finish(); });
  new ResizeObserver(render).observe(canvas);
  window.addEventListener("resize",render);
  Promise.all([load(p.image),load(p.front),load(p.back)]).then(images => {
    [paper,front,back] = images;
    if (!scale) preparePlate();
    textAt("geometry",scale ? "固定竖栅 · 缝宽 " + p.slitMm + " mm" : stock ? "固定封套 · " + face.holes.length + " 条透光缝"
      : "纸套 " + face.width + " × " + face.height + " mm");
    $("wide").disabled = $("detail").disabled = focusButton.disabled = travel.disabled = false;
    render();
  }).catch(() => { textAt("status","图稿加载失败，请重新构建预览。"); });
})();
