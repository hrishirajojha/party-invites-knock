() => {
  window.__t = { stages: [], t0: null };
  const door = document.querySelector('[data-testid="guest-door"]');
  const leaf = document.querySelector('[data-testid="guest-door-leaf"]');
  const front = document.querySelector('[data-testid="guest-door-front"]');
  const fr = () => { const r = front ? front.getBoundingClientRect() : null; return r ? [r.x, r.y, r.width, r.height].map((v) => Math.round(v * 10) / 10).join(",") : null; };
  window.__t.front0 = fr();
  window.__t.frontT0 = front ? getComputedStyle(front).transform : null;
  window.__t.frontSamples = [];
  window.__t.leafSamples = [];
  new MutationObserver(() => {
    window.__t.stages.push([door.dataset.stage, Math.round(performance.now() - window.__t.t0)]);
  }).observe(door, { attributes: true, attributeFilter: ["data-stage"] });
  const sample = () => {
    if (window.__t.t0 !== null) {
      const dt = Math.round(performance.now() - window.__t.t0);
      if (front && front.isConnected) window.__t.frontSamples.push([dt, fr(), getComputedStyle(front).transform]);
      if (leaf && leaf.isConnected) window.__t.leafSamples.push([dt, getComputedStyle(leaf).transform]);
      if (!window.__t.gone && !door.isConnected) window.__t.gone = dt;
      const inv = document.querySelector('[data-testid="guest-invite"]');
      if (!window.__t.inviteAt && inv && !door.contains(inv)) window.__t.inviteAt = dt;
    }
    if (performance.now() - (window.__t.t0 || performance.now()) < 2600) requestAnimationFrame(sample);
  };
  requestAnimationFrame(sample);
  const b = document.querySelector('[data-testid="guest-doorbell"]').getBoundingClientRect();
  const g = document.querySelector('[data-testid="guest-doorbell-glow"]').getBoundingClientRect();
  window.__t.bellC = [b.x + b.width / 2, b.y + b.height / 2];
  window.__t.glowC = [g.x + g.width / 2, g.y + g.height / 2];
  window.__t.leafOrigin = getComputedStyle(leaf).transformOrigin;
  window.__t.leafW = leaf.getBoundingClientRect().width;
  window.__t.hasEdge = !!leaf.querySelector('.leaf-edge');
  window.__t.leafImg = leaf.querySelector('img')?.getAttribute('src');
  window.__t.frontImg = front?.getAttribute('src');
  window.__t.wallImg = document.querySelector('.door-wall')?.getAttribute('src');
  return "ok";
}
