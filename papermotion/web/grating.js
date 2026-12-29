// Labels and ruler limits only. Ink and cut geometry are independent of this scale.
function createGratingScale(spec) {
  const {labels, slitMm, lens, gridEnd, sleeveWidth} = spec;
  const pitch = labels.length*slitMm;
  const openingTravel = pitch-slitMm;
  const whole = {min: 0, max: sleeveWidth, fine: false};

  function boundsAt(distance) {
    const start = Math.floor((distance+.000001)/pitch)*pitch;
    let end = start+openingTravel;
    if (distance > end+.000001) end = start+pitch;
    if (end+lens[0]+lens[2] > gridEnd) return whole;
    return {min: start, max: end, fine: true};
  }

  function caption(distance) {
    if (distance >= sleeveWidth) return "整张取出 · 交织印图";
    if (distance+lens[0]-lens[2] >= sleeveWidth) return "镜头已出套 · 交织印图";
    if (distance+lens[0]-lens[2] >= gridEnd) return "镜头已离开竖栅";
    if (distance+lens[0]+lens[2] > gridEnd) return "镜头经过竖栅右边缘";
    const phase = distance/slitMm;
    const nearest = Math.round(phase);
    if (Math.abs(phase-nearest)*slitMm < .005)
      return labels[nearest % labels.length];
    const last = Math.floor(phase) % labels.length;
    return labels[last] + " → " + labels[(last+1) % labels.length];
  }

  function setTicks(element, bounds) {
    const {min, max, fine} = bounds;
    const ticks = [];
    if (fine) {
      for (let i = Math.round(min/slitMm); i <= Math.round(max/slitMm); i++)
        ticks.push([i*slitMm, labels[i % labels.length]]);
    } else ticks.push([min, "收拢"], [max, "取出"]);
    element.replaceChildren(...ticks.map(([mm, label]) => {
      const mark = document.createElement("span"), value = document.createElement("small");
      mark.style.left = ((mm-min)/(max-min)*100)+"%";
      mark.append(label, value);
      value.textContent = mm.toFixed(2);
      return mark;
    }));
  }
  return {whole, openingTravel, boundsAt, caption, setTicks};
}
