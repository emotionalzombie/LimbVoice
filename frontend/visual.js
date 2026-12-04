const paths = [
  [[100,135],[355,135],[450,200],[800,200],[800,270],[100,270],[100,135]],
  [[185,178],[350,178],[490,240],[870,240],[870,320],[185,320],[185,178]],
];
function position(points, offset) {
  const segments = points.slice(1).map(([x,y], i) => Math.hypot(x-points[i][0],y-points[i][1]));
  let distance = offset % segments.reduce((a,b) => a+b);
  for (const [i,length] of segments.entries()) {
    if (distance <= length) {
      const [x,y] = points[i], [ex,ey] = points[i+1];
      return [x+(ex-x)*distance/length,y+(ey-y)*distance/length,Math.atan2(ey-y,ex-x)];
    }
    distance -= length;
  }
}
export function setupVisual(get, read) {
  const ctx = get('map').getContext('2d');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = motion.matches, frame, previous, elapsed = 0;
  const panel = get('visual-panel');
  function line(points, color, width) {
    ctx.beginPath();
    points.forEach(([x,y],i) => i ? ctx.lineTo(x,y) : ctx.moveTo(x,y));
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke();
  }
  function draw(now) {
    if (panel.hidden) return;
    if (!paused && previous) elapsed += Math.min(now - previous, 100) / 1000;
    previous = now;
    const {fleet,selected} = read();
    ctx.clearRect(0,0,960,370);
    const nodes = [[82, 'Диспетчер'], [451, 'Сервер']];
    line([[234,52],[451,52]], '#8b727d', 2);
    line([[440,47],[448,52],[440,57]], '#8b727d', 2);
    ctx.font = '600 18px Inter, system-ui';
    for (const [left, title] of nodes) {
      ctx.fillStyle = '#f3e5e9';
      ctx.fillRect(left, 31, 152, 42);
      ctx.strokeStyle = '#c9adb7';
      ctx.strokeRect(left, 31, 152, 42);
      ctx.fillStyle = '#33282d';
      ctx.textAlign = 'center';
      ctx.fillText(title, left + 76, 58);
    }
    ctx.textAlign = 'left';
    paths.forEach((path,i) => line(path, i ? '#a6a4a4' : '#cdaab7', 5));
    ctx.font = '600 16px ui-monospace, monospace';
    fleet.forEach((d,i) => {
      const [x,y,angle] = position(paths[i%2], i*231 + elapsed*32);
      if (selected.has(d.device_id)) {
        ctx.setLineDash([5,6]);
        line([[527,73],[x,y]], '#88526a', 2);
        ctx.setLineDash([]);
      }
      ctx.save();
      ctx.translate(x,y);
      ctx.rotate(angle);
      ctx.fillStyle = selected.has(d.device_id) ? '#383335' : '#737072';
      ctx.fillRect(-18,-6,36,12);
      ctx.restore();
      ctx.fillStyle = '#302b2d';
      ctx.fillText(d.bus_id,x-15,y-12);
    });
    if (!paused) frame = requestAnimationFrame(draw);
  }
  function update() {
    cancelAnimationFrame(frame);
    previous = 0;
    get('pause').textContent = paused ? 'Включить движение' : 'Пауза движения';
    const {fleet,selected} = read();
    get('chain').textContent = 'Диспетчер → сервер → ' + (fleet.filter(d => selected.has(d.device_id)).map(d => d.bus_id).join(', ') || 'выберите борта в реестре');
    draw(performance.now());
  }
  get('visual').onclick = () => {
    panel.hidden = !panel.hidden;
    get('visual').setAttribute('aria-expanded', String(!panel.hidden));
    update();
  };
  get('pause').onclick = () => { paused = !paused; update(); };
  motion.onchange = () => { paused = motion.matches; update(); };
  return update;
}
