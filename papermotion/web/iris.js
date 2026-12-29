// Draw in lens coordinates, using the same pivot, blade stock and overlap as the camera model.
function createIrisPainter(geometry, texture) {
  const outline = new Path2D();
  for (const [i,[x,y]] of geometry.bladePath.entries()) {
    if (i === 0) outline.moveTo(x,y);
    else outline.lineTo(x,y);
  }
  outline.closePath();
  const [px,py] = geometry.pivot;
  function paintLeaf(ctx, transform) {
    ctx.save();
    ctx.transform(transform.a, transform.b, transform.c, transform.d, transform.e, transform.f);
    ctx.drawImage(texture, ...geometry.bladeBox);
    ctx.restore();
  }
  return function paint(ctx, angle) {
    const tilt = angle*180/Math.PI;
    const poses = Array.from({length:geometry.count}, (_,i) =>
      new DOMMatrix().rotate(i*360/geometry.count).translate(px,py).rotate(tilt).translate(-px,-py));
    for (const pose of poses) paintLeaf(ctx,pose);
    // The first blade overlaps the last at the seam of the iris.
    const seam = new Path2D();
    seam.addPath(outline,poses[poses.length-1]);
    ctx.save();
    ctx.clip(seam);
    paintLeaf(ctx,poses[0]);
    ctx.restore();
  };
}
