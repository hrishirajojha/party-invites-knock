(args) => {
  const [disp, caps] = args;
  const dlg = document.querySelector('[role=dialog]');
  if (!dlg) return {err: 'no dialog'};
  const titles = [...dlg.querySelectorAll('.inv-title')];
  const metas = [...dlg.querySelectorAll('.inv-meta')];
  const layer = dlg.querySelector('.inv-layer');
  const frame = layer ? layer.parentElement.getBoundingClientRect() : null;
  const cs = (e) => getComputedStyle(e);
  const out = {
    titleText: titles.map(t => t.textContent).join(' '),
    titleFam: titles[0] ? cs(titles[0]).fontFamily : null,
    titleTT: titles[0] ? cs(titles[0]).textTransform : null,
    titleSize: titles[0] ? parseFloat(cs(titles[0]).fontSize) : 0,
    metaSizes: metas.map(m => parseFloat(cs(m).fontSize)),
    metaFam: metas[0] ? cs(metas[0]).fontFamily : null,
    metaText: metas.map(m => m.textContent),
    frame: frame && [frame.left, frame.top, frame.right, frame.bottom].map(Math.round),
    overflow: [],
  };
  for (const el of [...titles, ...metas]) {
    const r = document.createRange(); r.selectNodeContents(el);
    const b = r.getBoundingClientRect();
    if (frame && (b.left < frame.left - 1 || b.right > frame.right + 1 || b.top < frame.top - 1 || b.bottom > frame.bottom + 1))
      out.overflow.push({t: el.textContent.slice(0, 20), b: [b.left, b.top, b.right, b.bottom].map(Math.round)});
  }
  return out;
}
