/* Easter egg: click a lantern -> a tiny firework and the traditional Japanese fireworks cheers
   "Tamaya!" / "Kagiya!" (the names of two Edo-period fireworks makers). */
(() => {
  const CHEERS = ['たまや〜!', 'かぎや〜!'];
  const COLORS = ['#ff4b4b', '#ffcf3f', '#4fe07a', '#4fc3ff', '#ffffff', '#f2c14e'];
  let n = 0;
  document.querySelectorAll('.lantern').forEach(btn => btn.addEventListener('click', () => {
    const r = btn.getBoundingClientRect();
    const burst = document.createElement('div');
    burst.className = 'burst';
    burst.style.left = r.left + r.width / 2 + scrollX + 'px';
    burst.style.top = r.top + r.height / 2 + scrollY + 'px';
    for (let i = 0; i < 18; i++) {
      const a = i / 18 * Math.PI * 2, d = 50 + Math.random() * 40, s = document.createElement('i');
      s.style.cssText = `--dx:${Math.cos(a) * d}px;--dy:${Math.sin(a) * d}px;--c:${COLORS[i % COLORS.length]}`;
      burst.appendChild(s);
    }
    const cheer = document.createElement('b');
    cheer.textContent = CHEERS[n++ % 2];
    cheer.style.top = r.height / 2 + 6 + 'px';
    burst.appendChild(cheer);
    document.body.appendChild(burst);
    setTimeout(() => burst.remove(), 1500);
  }));
})();
