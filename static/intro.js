/* Opening fireworks animation on the home page (from the hibrit prototype).
   Plays once per visit (sessionStorage); click or any key skips it. */
(() => {
const intro = document.getElementById('intro');
let seen = false; try { seen = sessionStorage.getItem('hanabi-intro'); } catch (e) {}
if (!intro || seen) { intro && intro.remove(); return; }

/* ================= FIREWORKS ENGINE ================= */
const COLORS = ['#ff4b4b', '#ffcf3f', '#4fe07a', '#4fc3ff', '#ffffff', '#ff7ad9', '#f2c14e'];
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const rnd = (a, b) => a + Math.random() * (b - a);
const pick = a => a[Math.random() * a.length | 0];

function Fireworks(canvas, fade = 0.16) {
  const ctx = canvas.getContext('2d');
  let W = 0, H = 0, parts = [], rockets = [], flashes = [], running = false, last = 0;
  const fit = () => { const r = canvas.getBoundingClientRect(); W = r.width; H = r.height;
    canvas.width = W * devicePixelRatio; canvas.height = H * devicePixelRatio; ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0); };
  fit(); addEventListener('resize', fit);

  function explode(x, y, type, col) {
    flashes.push({ x, y, life: 1, col });
    const col2 = pick(COLORS);
    if (type === 'ring') {
      const n = 56, sp = rnd(2.6, 3.4), tilt = rnd(.45, .8);
      for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2;
        parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp * tilt, life: 1, decay: rnd(.010, .014), g: .025, drag: .975, size: 1.8, col }); }
    } else if (type === 'willow') {
      for (let i = 0; i < 90; i++) { const a = rnd(0, 6.283), sp = rnd(.6, 3.2);
        parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 1, decay: rnd(.005, .008), g: .018, drag: .986, size: 1.5, col: '#f6c86a', flicker: true }); }
    } else { // peony / chrysanthemum with two colors
      const n = type === 'chrys' ? 120 : 90;
      for (let i = 0; i < n; i++) { const a = rnd(0, 6.283), sp = rnd(.8, 1) * (type === 'chrys' ? 4.2 : 3.6) * Math.sqrt(Math.random());
        parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 1, decay: rnd(.009, .015), g: .035, drag: .972, size: type === 'chrys' ? 1.4 : 2.1,
          col: i % 3 ? col : col2, flicker: type === 'chrys' }); }
    }
  }
  function launch(x = rnd(.15, .85) * W, ty = rnd(.12, .4) * H, type = pick(['peony', 'chrys', 'ring', 'willow', 'peony'])) {
    const vy = -Math.sqrt(2 * .06 * (H - ty));
    rockets.push({ x, y: H, vx: rnd(-.4, .4), vy, type, col: pick(COLORS) });
  }
  function frame(t) {
    const dt = Math.min(2.5, (t - last) / 16.67 || 1); last = t;
    ctx.globalCompositeOperation = 'destination-out';
    ctx.fillStyle = `rgba(0,0,0,${fade})`; ctx.fillRect(0, 0, W, H);
    ctx.globalCompositeOperation = 'lighter';
    for (const r of rockets) {
      r.x += r.vx * dt; r.y += r.vy * dt; r.vy += .06 * dt;
      parts.push({ x: r.x, y: r.y, vx: rnd(-.3, .3), vy: rnd(0, .6), life: .7, decay: .05, g: 0, drag: .9, size: 1.3, col: '#ffd99a' });
      if (r.vy >= -.4) { r.dead = true; explode(r.x, r.y, r.type, r.col); }
    }
    rockets = rockets.filter(r => !r.dead);
    for (const f of flashes) {
      const g = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, 90);
      g.addColorStop(0, `rgba(255,240,210,${.35 * f.life})`); g.addColorStop(1, 'rgba(255,240,210,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(f.x, f.y, 90, 0, 7); ctx.fill(); f.life -= .08 * dt;
    }
    flashes = flashes.filter(f => f.life > 0);
    for (const p of parts) {
      p.vx *= p.drag ** dt; p.vy = p.vy * p.drag ** dt + p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.life -= p.decay * dt;
      const a = Math.max(0, p.life) * (p.flicker && Math.random() < .3 ? .3 : 1);
      ctx.globalAlpha = a; ctx.fillStyle = p.col;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (.6 + p.life * .4), 0, 7); ctx.fill();
    }
    ctx.globalAlpha = 1;
    parts = parts.filter(p => p.life > 0);
    if (running) requestAnimationFrame(frame);
  }
  return {
    launch, explode,
    start() { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } },
    stop() { running = false; },
    clear() { parts = []; rockets = []; flashes = []; ctx.clearRect(0, 0, W, H); },
    size: () => ({ W, H }),
  };
}

/* ================= INTRO ================= */
const ifx = Fireworks(intro.querySelector('canvas'), .12);
let timers = [];
function endIntro() {
  timers.forEach(clearTimeout); timers = [];
  intro.classList.add('done');
  setTimeout(() => { ifx.stop(); ifx.clear(); }, 950);
  try { sessionStorage.setItem('hanabi-intro', '1'); } catch (e) {}
}
function playIntro() {
  intro.classList.remove('done', 'show-logo');
  if (reduce) { intro.classList.add('show-logo'); timers.push(setTimeout(endIntro, 1400)); return; }
  ifx.clear(); ifx.start();
  const { W, H } = ifx.size();
  const at = (ms, fn) => timers.push(setTimeout(fn, ms));
  at(0,    () => ifx.launch(W * .5, H * .32, 'chrys'));
  at(250,  () => ifx.launch(W * .22, H * .28, 'peony'));
  at(450,  () => ifx.launch(W * .78, H * .26, 'peony'));
  at(1200, () => intro.classList.add('show-logo'));
  at(1300, () => ifx.launch(W * .12, H * .2, 'willow'));
  at(1450, () => ifx.launch(W * .88, H * .22, 'ring'));
  at(1800, () => ifx.launch(W * .35, H * .16, 'ring'));
  at(2000, () => ifx.launch(W * .65, H * .18, 'chrys'));
  at(2500, () => ifx.launch(W * .5, H * .12, 'willow'));
  at(4300, endIntro);
}
intro.addEventListener('click', endIntro);
addEventListener('keydown', () => { if (!intro.classList.contains('done')) endIntro(); });
playIntro();
})();
