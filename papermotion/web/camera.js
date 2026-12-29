(() => {
  "use strict";
  const p = JSON.parse(document.querySelector("#build-data").textContent);
  const scene = document.querySelector("#scene");
  const body = document.querySelector("#body");
  const tongue = document.querySelector("#tongue");
  const handle = document.querySelector("#handle");
  const lens = document.querySelector("#lens");
  const slider = document.querySelector("#pull");
  const distance = document.querySelector("#distance");
  const status = document.querySelector("#status");
  const travel = document.querySelector("#travel");
  const actionText = travel.querySelector("span");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const [width, height] = p.size;
  const [cx, cy] = p.center;
  const fullWidth = p.tabEnd + p.travel + 1.5;
  const clamp = value => Math.max(0, Math.min(p.travel, value));
  const percent = (length, full) => (length/full*100) + "%";
  const diameter = p.radius * 2;
  const span = p.tabEnd-width + p.travel+2;
  scene.style.aspectRatio = fullWidth+"/"+height;
  body.style.width = percent(width,fullWidth);
  Object.assign(lens.style, {left:percent(cx-p.radius,width), top:percent(cy-p.radius,height),
    width:percent(diameter,width), height:percent(diameter,height)});
  Object.assign(tongue.style, {top:percent(p.tabY-p.tabHalf,height),
    width:percent(span,fullWidth),height:percent(p.tabHalf*2,height)});
  document.querySelector("#tip-art").style.width = percent(p.tabEnd-width,span);
  Object.assign(handle.style, {top:percent(p.tabY,height), width:percent(p.tabEnd-width,fullWidth),
    height:percent(p.tabHalf*2,height)});
  handle.setAttribute("aria-valuemax",p.travel);
  slider.max = p.travel;

  const ctx = lens.getContext("2d");
  const halfTurn = Math.asin(p.travel/(2*p.driveRadius));
  let pull = 0, flowerArt, paintIris, drag = null, animation = null, frame = 0;

  function load(src, img = new Image()) {
    return new Promise((resolve,reject) => {
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = src;
    });
  }

  function drawLens() {
    if (!paintIris || !lens.width) return;
    const scale = lens.width/diameter;
    ctx.setTransform(scale,0,0,scale,lens.width/2,lens.height/2);
    ctx.drawImage(flowerArt,-p.radius,-p.radius,diameter,diameter);
    // A straight pull moves the ring pin along a circular arc. The pin slot
    // absorbs its vertical displacement; the cam slots set the eight blade pivots.
    const ringAngle = Math.asin((pull-p.travel/2)/p.driveRadius) + halfTurn;
    const bladeAngle = p.angle * ringAngle/(2*halfTurn);
    paintIris(ctx,bladeAngle);
    ctx.fillStyle = "rgba(28,23,21,.22)";
    for (const rib of p.grid) ctx.fillRect(rib-p.gridWidth/2+.16,-p.radius,p.gridWidth+.12,diameter);
    ctx.fillStyle = "#302a27";
    for (const rib of p.grid) ctx.fillRect(rib-p.gridWidth/2,-p.radius,p.gridWidth,diameter);
    const rim = ctx.createRadialGradient(0,0,p.radius*.88,0,0,p.radius);
    rim.addColorStop(0,"transparent"); rim.addColorStop(1,"rgba(23,18,16,.40)");
    ctx.fillStyle = rim; ctx.fillRect(-p.radius,-p.radius,diameter,diameter);
  }

  function resize() {
    const px = Math.max(1,Math.round(lens.getBoundingClientRect().width * (devicePixelRatio || 1)));
    if (lens.width !== px || lens.height !== px) { lens.width = px; lens.height = px; }
    drawLens();
  }

  function render(value) {
    pull = clamp(value);
    const closed = pull === 0, open = pull === p.travel;
    const state = closed ? "快门已合拢" : open ? "快门已全开" : "快门部分打开";
    slider.value = String(pull);
    slider.style.setProperty("--pos",percent(pull,p.travel));
    const reading = pull.toFixed(1);
    distance.firstChild.nodeValue = reading+" ";
    for (const el of [slider,handle]) el.setAttribute("aria-valuetext",reading+" 毫米，"+state);
    handle.setAttribute("aria-valuenow",reading);
    if (status.textContent !== state) status.textContent = state;
    tongue.style.left = percent(p.tabEnd-span+pull,fullWidth);
    handle.style.left = percent((width+p.tabEnd)/2+pull,fullWidth);
    const returning = animation ? animation.end === p.travel : open;
    travel.classList.toggle("return",returning);
    const label = returning ? "合上快门" : "拉开快门";
    if (actionText.textContent !== label) actionText.textContent = label;
    drawLens();
  }

  function stopAnimation() {
    cancelAnimationFrame(frame);
    animation = null;
  }
  function animateTo(end) {
    stopAnimation();
    if (motion.matches || Math.abs(end-pull)<.001) { render(end); return; }
    animation = {start:pull,end,time:performance.now(),
      duration:Math.max(180,1050*Math.abs(end-pull)/p.travel)};
    render(pull);
    function tick(now) {
      const {start,end,time,duration} = animation;
      const t = Math.min(1,(now-time)/duration);
      if (t === 1) { animation = null; render(end); return; }
      render(start+(end-start)*t*t*(3-2*t));
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  }

  travel.addEventListener("click",() => {
    animateTo(animation ? p.travel-animation.end : pull >= p.travel-.001 ? 0 : p.travel);
  });
  motion.addEventListener("change",() => {
    if (motion.matches && animation) { const end = animation.end; stopAnimation(); render(end); }
  });
  slider.addEventListener("input",() => { stopAnimation(); render(Number(slider.value)); });
  handle.addEventListener("keydown",ev => {
    const targets = {ArrowRight:pull+.5,ArrowUp:pull+.5,ArrowLeft:pull-.5,ArrowDown:pull-.5,
                     PageUp:pull+5,PageDown:pull-5,Home:0,End:p.travel};
    if (!paintIris || !(ev.key in targets)) return;
    ev.preventDefault(); stopAnimation(); render(targets[ev.key]);
  });
  scene.addEventListener("pointerdown",ev => {
    if (!paintIris || drag || ev.button !== 0 || !(body.contains(ev.target) || ev.target===handle)) return;
    stopAnimation(); render(pull);
    drag = {id:ev.pointerId,x:ev.clientX,start:pull,scale:body.getBoundingClientRect().width/width};
    scene.setPointerCapture(ev.pointerId);
    scene.classList.add("dragging");
  });
  scene.addEventListener("pointermove",ev => {
    if (drag?.id === ev.pointerId) render(drag.start+(ev.clientX-drag.x)/drag.scale);
  });
  function release(ev) {
    if (drag?.id !== ev.pointerId) return;
    drag = null;
    scene.classList.remove("dragging");
    if (scene.hasPointerCapture(ev.pointerId)) scene.releasePointerCapture(ev.pointerId);
  }
  scene.addEventListener("pointerup",release);
  scene.addEventListener("pointercancel",release);
  scene.addEventListener("lostpointercapture",release);
  Promise.all([load(p.flower),load(p.blade),load(p.face,document.querySelector("#face")),
               load(p.tab,document.querySelector("#tip-art"))]).then(([flower,blade]) => {
    flowerArt = flower;
    paintIris = createIrisPainter(p,blade);
    scene.classList.add("ready");
    resize(); render(0);
    new ResizeObserver(resize).observe(lens);
    window.addEventListener("resize",resize);
    slider.disabled = false; travel.disabled = false;
  }).catch(() => {status.textContent = "图稿加载失败，请重新构建预览。";});
})();
