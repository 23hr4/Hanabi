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
/* The intro logo flies to where the big "Hanabi" sits on the home page, then the intro fades away. */
function flyLogo() {
  const h = intro.querySelector('.mark h1'), target = document.querySelector('.hero .wordmark');
  if (!h || !target || !intro.classList.contains('show-logo') || reduce) return false;
  const box = el => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect(); };
  const a = box(h), b = box(target), hr = h.getBoundingClientRect();
  const k = parseFloat(getComputedStyle(target).fontSize) / parseFloat(getComputedStyle(h).fontSize);
  h.style.transformOrigin = `${a.left - hr.left}px ${a.top - hr.top}px`;
  h.style.transform = `translate(${b.left - a.left}px, ${b.top - a.top}px) scale(${k})`;
  intro.classList.add('flying');
  document.body.classList.add('logo-flying');
  return true;
}
function endIntro() {
  timers.forEach(clearTimeout); timers = [];
  if (typeof tunnel !== 'undefined') tunnel.stop();
  if (!intro.classList.contains('flying') && flyLogo()) {      // first the flight, then the fade
    timers.push(setTimeout(() => { document.body.classList.remove('logo-flying'); endIntro(); }, 1150));
    return;
  }
  intro.classList.add('done');
  setTimeout(() => { ifx.stop(); ifx.clear(); }, 950);
  try { sessionStorage.setItem('hanabi-intro', '1'); } catch (e) {}
}
/* ================= TORII TUNNEL (senbon torii, like Fushimi Inari) =================
   The camera flies through a row of red gates, then the sky opens and the fireworks start. */
function Tunnel(canvas) {
  const ctx = canvas.getContext('2d');
  let W = 0, H = 0, raf = 0, lift = 0, camH = 1.25;   // lift = looking up (horizon drops), camH = eye height (rises)
  const fit = () => { const r = canvas.getBoundingClientRect(); W = r.width; H = r.height;
    canvas.width = W * devicePixelRatio; canvas.height = H * devicePixelRatio; ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0); };
  fit(); addEventListener('resize', fit);
  const N = 22, GAP = 1.5, CAM_H = 1.25;                 // gates, distance between gates, eye height
  const SKY = [15, 24, 80], RED = [216, 64, 47], BLACK = [26, 22, 34];
  const mix = (a, b, t) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(',')})`;

  function gate(z, camZ, sway) {
    const dz = z - camZ; if (dz < .25) return;
    const F = H * .95, s = F / dz, cx = W / 2 + sway * s, hy = H * .56 + lift;
    const X = x => cx + x * s, Y = y => hy + (camH - y) * s;
    const fog = Math.min(1, dz / (N * GAP * .75)), red = mix(RED, SKY, fog), blk = mix(BLACK, SKY, fog);
    ctx.fillStyle = red;
    for (const side of [-1, 1]) {                              // pillars (hashira)
      ctx.fillRect(X(side * 1.3 - .12), Y(3.05), .24 * s, (3.05 - .3) * s);
      ctx.fillStyle = blk; ctx.fillRect(X(side * 1.3 - .15), Y(.3), .3 * s, .3 * s); ctx.fillStyle = red;   // black base (kamebara)
    }
    ctx.fillRect(X(-1.62), Y(2.62), 3.24 * s, .16 * s);        // lower beam (nuki)
    ctx.fillRect(X(-.08), Y(3.0), .16 * s, .38 * s);           // centre post (gakuzuka)
    ctx.beginPath();                                            // top beam (kasagi) with upturned ends
    ctx.moveTo(X(-2.0), Y(3.42)); ctx.quadraticCurveTo(X(0), Y(3.12), X(2.0), Y(3.42));
    ctx.lineTo(X(1.85), Y(3.08)); ctx.quadraticCurveTo(X(0), Y(2.9), X(-1.85), Y(3.08)); ctx.closePath(); ctx.fill();
    ctx.fillStyle = blk;                                        // black cap on the top beam
    ctx.beginPath(); ctx.moveTo(X(-2.05), Y(3.5)); ctx.quadraticCurveTo(X(0), Y(3.2), X(2.05), Y(3.5));
    ctx.lineTo(X(2.0), Y(3.42)); ctx.quadraticCurveTo(X(0), Y(3.12), X(-2.0), Y(3.42)); ctx.closePath(); ctx.fill();
  }

  /* A firefly flies just ahead of us through the gates; when we rise it flies up into the sky
     and becomes the first firework (fly.x / fly.y = its last position on screen). */
  const fly = { x: 0, y: 0, trail: [] };
  let showFly = true;
  function firefly(t, rise) {
    // slow, smooth drift (no jitter); it also drifts nearer and farther, so its size follows the distance
    const sec = t * 3;
    const dz = 3.2 + 1.2 * Math.sin(sec * .7 + .5) + rise * 4;                // farther away as it flies up
    const wx = Math.sin(sec * .55) * .3;
    const wy = camH - .35 + Math.sin(sec * .45 + 1) * .15 + rise * 8.5;           // climbs ahead of us when we rise
    const s = H * .95 / dz;
    fly.x = W / 2 + wx * s; fly.y = H * .56 + lift + (camH - wy) * s;
    fly.trail.push([fly.x, fly.y]); if (fly.trail.length > 10) fly.trail.shift();
    const pulse = .8 + .2 * Math.sin(sec * 3), glow = Math.max(8, s * .2), core = Math.max(1.4, s * .018);
    ctx.globalCompositeOperation = 'lighter';
    fly.trail.forEach(([x, y], i) => { ctx.globalAlpha = i / fly.trail.length * .25; ctx.fillStyle = '#d6ff7a';
      ctx.beginPath(); ctx.arc(x, y, core * (.4 + i * .05), 0, 7); ctx.fill(); });
    const g = ctx.createRadialGradient(fly.x, fly.y, 0, fly.x, fly.y, glow);
    g.addColorStop(0, `rgba(236,255,170,${pulse})`); g.addColorStop(.25, `rgba(190,255,110,${.45 * pulse})`); g.addColorStop(1, 'rgba(160,255,90,0)');
    ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(fly.x, fly.y, glow, 0, 7); ctx.fill();
    ctx.fillStyle = '#fbffe6'; ctx.beginPath(); ctx.arc(fly.x, fly.y, core, 0, 7); ctx.fill();
    ctx.globalCompositeOperation = 'source-over';
  }
  const STARS = Array.from({ length: 90 }, () => [Math.random(), Math.random(), Math.random() * 1.2 + .3]);
  function draw(camZ, t, rise) {
    lift = rise * H * .95; camH = CAM_H + rise * 7;   // tilt up and climb: near gates fall away fast, the horizon sinks
    const g = ctx.createLinearGradient(0, -lift * .4, 0, H + lift);   // night sky, the glow sinks as we rise
    g.addColorStop(0, '#060a26'); g.addColorStop(.56, '#142067'); g.addColorStop(1, '#070c2e');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#f3eee0';                                   // stars fade in up in the sky
    for (const [sx, sy, sr] of STARS) { ctx.globalAlpha = rise * .8 * sr / 1.5; ctx.fillRect(sx * W, sy * H * .8 - (1 - rise) * 40, sr, sr); }
    ctx.globalAlpha = 1;
    const hy = H * .56 + lift;                                  // stone path to the horizon
    ctx.fillStyle = '#0b113a'; ctx.beginPath(); ctx.moveTo(W * .5 - 6, hy); ctx.lineTo(W * .5 + 6, hy); ctx.lineTo(W * .9, H); ctx.lineTo(W * .1, H); ctx.fill();
    ctx.strokeStyle = 'rgba(170,177,216,.08)'; ctx.lineWidth = 1;   // paving lines moving towards us
    for (let i = 0; i < 14; i++) { const zz = ((i * 1.1 - camZ) % 15.4 + 15.4) % 15.4 + .4, y = hy + camH * H * .95 / zz;
      if (y < H) { const half = (W * .4) * (y - hy) / (H - hy); ctx.beginPath(); ctx.moveTo(W / 2 - half, y); ctx.lineTo(W / 2 + half, y); ctx.stroke(); } }
    for (let i = N - 1; i >= 0; i--) gate(2 + i * GAP, camZ, Math.sin((2 + i * GAP) * .18) * .25);   // far to near
    if (showFly) firefly(t, rise);
  }

  return {
    play(ms, done) {
      // Starts at a calm speed and keeps accelerating (about twice as fast at the end). When the camera
      // reaches the second-to-last gate it starts to rise, glides over the last gate and up into the sky.
      const t0 = performance.now(), zp = 2 + (N - 2) * GAP, zs = zp - .5, D = zp + 6;
      const travel = u => .76 * u + .24 * u * u * u;   // speed .76 at the start, 1.48 at the end
      const ease = x => x < .5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2;
      let fired = false;
      const step = now => {
        const t = Math.min(1, (now - t0) / ms), z = D * travel(t);
        const rise = ease(Math.min(1, Math.max(0, (z - zs) / (D - zs))));
        draw(z, t, rise);
        if (!fired && rise >= .75) { fired = true; showFly = false; done(fly); }   // the firefly bursts into the first firework
        if (t < 1) raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    },
    stop() { cancelAnimationFrame(raf); },
  };
}

const tunnelCanvas = document.createElement('canvas');
tunnelCanvas.className = 'tunnel';
intro.prepend(tunnelCanvas);
const tunnel = Tunnel(tunnelCanvas);

function playIntro() {
  intro.classList.remove('done', 'show-logo');
  if (reduce) { tunnelCanvas.remove(); intro.classList.add('show-logo'); timers.push(setTimeout(endIntro, 1400)); return; }
  tunnel.play(3000, fireworks);   // the last tunnel frame (open starry sky) stays as the backdrop for the fireworks
}
function fireworks(fly) {
  ifx.clear(); ifx.start();
  const { W, H } = ifx.size();
  const at = (ms, fn) => timers.push(setTimeout(fn, ms));
  at(0,    () => fly ? ifx.explode(fly.x, fly.y, 'chrys', '#d6ff7a') : ifx.launch(W * .5, H * .32, 'chrys'));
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
