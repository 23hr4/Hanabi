/* Turns every single-choice <select> on the site into the Hanabi firework dropdown. The native select stays in the
   form (visually hidden) so submission, "required" validation and change handlers keep working.
   Lists longer than six get a search box. */
(() => {
  const SUITS = ['blue', 'red', 'green', 'yellow', 'white'];
  const fold = text => text.toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  let uid = 0;

  function enhance(select) {
    if (select.multiple || select.size > 1 || select.closest('.is-enhanced')) return;
    let wrap = select.closest('.hn-select');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.className = 'hn-select';
      select.before(wrap);
      wrap.append(select);
    }
    wrap.classList.add('is-enhanced');
    const id = 'hn-dd-' + (++uid);
    const label = document.querySelector('label[for="' + select.id + '"]');
    const name = label ? label.textContent.trim() : (select.getAttribute('aria-label') || select.name.replace(/_/g, ' '));
    // An empty-value option is only a placeholder when a choice is required; otherwise it is a real choice ("All games").
    const placeholder = select.required ? [...select.options].find(o => o.value === '') : null;
    const real = [...select.options].filter(o => o !== placeholder);

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'hn-dd-button';
    button.setAttribute('aria-haspopup', 'listbox');
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-controls', id);
    button.innerHTML = '<span class="hn-dd-picked"><span class="hn-choice-mark" aria-hidden="true"></span><span></span></span><span class="hn-dd-chevron" aria-hidden="true"></span>';
    if (label) { label.id ||= id + '-label'; button.setAttribute('aria-labelledby', label.id + ' ' + id + '-value'); label.htmlFor = ''; label.addEventListener('click', () => button.focus()); }
    else button.setAttribute('aria-label', name);
    const picked = button.querySelector('.hn-dd-picked');
    picked.lastElementChild.id = id + '-value';

    const menu = document.createElement('div');
    menu.className = 'hn-dd-menu';
    menu.hidden = true;
    let search = null;
    if (real.length > 6) {
      const box = document.createElement('div');
      box.className = 'hn-dd-search';
      box.innerHTML = '<input type="search" autocomplete="off" spellcheck="false" aria-label="Search">';
      search = box.querySelector('input');
      search.placeholder = 'Search ' + real.filter(o => o.value !== '').length + ' ' + name.toLowerCase().replace(/s?$/, 's');
      search.setAttribute('aria-controls', id);
      menu.append(box);
    }
    const list = document.createElement('div');
    list.id = id;
    list.setAttribute('role', 'listbox');
    if (label) list.setAttribute('aria-labelledby', label.id); else list.setAttribute('aria-label', name);
    list.style.display = 'contents';
    const items = real.map((option, i) => {
      const item = document.createElement('div');
      item.className = 'hn-dd-option';
      item.id = id + '-o' + i;
      item.setAttribute('role', 'option');
      if (option.value !== '') item.dataset.suit = SUITS[i % SUITS.length];
      if (option.disabled) item.setAttribute('aria-disabled', 'true');
      item.innerHTML = '<span class="hn-choice-mark" aria-hidden="true"></span><span></span>';
      item.lastElementChild.textContent = option.textContent.trim();
      item.option = option;
      item.addEventListener('click', () => { choose(item); close(true); });
      item.addEventListener('mousemove', () => activate(item, false));
      list.append(item);
      return item;
    });
    const empty = document.createElement('p');
    empty.className = 'hn-dd-empty';
    empty.setAttribute('role', 'status');
    empty.hidden = true;
    menu.append(list, empty);
    select.after(button, menu);

    let active = null;
    const visible = () => items.filter(item => !item.hidden);
    function activate(item, scroll = true) {
      items.forEach(i => i.classList.toggle('is-active', i === item));
      active = item;
      (search || button).setAttribute('aria-activedescendant', item ? item.id : '');
      if (item && scroll) item.scrollIntoView({ block: 'nearest' });
    }
    function sync() {
      const current = items.find(item => item.option.selected);
      items.forEach(item => item.setAttribute('aria-selected', String(item === current)));
      picked.classList.toggle('is-placeholder', !current || current.option.value === '');
      picked.lastElementChild.textContent = current ? current.option.textContent.trim() : (placeholder ? placeholder.textContent.trim() : '');
      if (current && current.dataset.suit) wrap.dataset.suit = current.dataset.suit; else delete wrap.dataset.suit;
    }
    function choose(item) {
      if (!item || item.option.disabled) return;
      select.value = item.option.value;
      select.dispatchEvent(new Event('change', { bubbles: true }));
      sync();
    }
    function filter() {
      const query = search ? fold(search.value.trim()) : '';
      items.forEach(item => { item.hidden = query !== '' && !fold(item.option.textContent).includes(query); });
      empty.hidden = visible().length > 0;
      empty.textContent = 'Nothing matches “' + (search ? search.value.trim() : '') + '”';
      if (!visible().includes(active)) activate(visible()[0] || null);
    }
    function open() {
      if (!menu.hidden) return;
      menu.hidden = false;
      wrap.classList.add('is-open');
      button.setAttribute('aria-expanded', 'true');
      if (search) { search.value = ''; }
      filter();
      activate(items.find(item => item.option.selected) || visible()[0] || null);
      (search || button).focus();
    }
    function close(focusButton) {
      if (menu.hidden) return;
      menu.hidden = true;
      wrap.classList.remove('is-open');
      button.setAttribute('aria-expanded', 'false');
      if (focusButton) button.focus();
    }
    function move(step) {
      const shown = visible();
      if (!shown.length) return;
      const at = shown.indexOf(active);
      activate(shown[Math.max(0, Math.min(shown.length - 1, at + step))] || shown[0]);
    }
    function onKey(event) {
      const isOpen = !menu.hidden;
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        if (!isOpen) return open();
        move(event.key === 'ArrowDown' ? 1 : -1);
      } else if (event.key === 'Enter' || (event.key === ' ' && event.target === button)) {
        event.preventDefault();
        if (!isOpen) return open();
        choose(active || visible()[0]);
        close(true);
      } else if (event.key === 'Escape' && isOpen) {
        event.preventDefault();
        if (search && search.value) { search.value = ''; filter(); } else close(true);
      } else if (event.key === 'Tab' && isOpen) {
        close(false);
      }
    }
    button.addEventListener('click', () => (menu.hidden ? open() : close(true)));
    button.addEventListener('keydown', onKey);
    if (search) { search.addEventListener('keydown', onKey); search.addEventListener('input', filter); }
    document.addEventListener('pointerdown', event => { if (!wrap.contains(event.target)) close(false); });
    select.addEventListener('invalid', () => { button.focus(); });
    select.form?.addEventListener('reset', () => requestAnimationFrame(sync));
    sync();
  }

  const run = () => document.querySelectorAll('select').forEach(enhance);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();

/* Hanabi calendar for <input type="date" data-hn-date>: the input becomes a hidden field and a button opens a
   month calendar (theme kit "date picker"). Past days, and days outside a linked From/To pair, can't be picked. */
(() => {
  const fmt = { day: 'numeric', month: 'short', year: 'numeric' };
  const pad = n => String(n).padStart(2, '0');
  const keyOf = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  const parse = v => (v ? new Date(v + 'T12:00:00') : null);
  let dialog, current, shown;

  function build() {
    dialog = document.createElement('dialog');
    dialog.className = 'hn-calendar';
    dialog.innerHTML = '<h2 class="hn-cal-title"></h2>'
      + '<div class="hn-cal-nav"><button type="button" data-step="-1" aria-label="Previous month">‹</button><strong aria-live="polite"></strong><button type="button" data-step="1" aria-label="Next month">›</button></div>'
      + '<div class="hn-cal-grid hn-cal-week" aria-hidden="true"><span>Mo</span><span>Tu</span><span>We</span><span>Th</span><span>Fr</span><span>Sa</span><span>Su</span></div>'
      + '<div class="hn-cal-grid hn-cal-days" role="group" aria-label="Dates"></div>'
      + '<div class="hn-cal-foot"><button type="button" class="btn ghost sm" data-clear>Clear</button><button type="button" class="btn sm" data-close>Close</button></div>';
    document.body.append(dialog);
    dialog.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => { shown.setMonth(shown.getMonth() + +b.dataset.step); render(); }));
    dialog.querySelector('[data-clear]').addEventListener('click', () => { set(''); dialog.close(); });
    dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });   // click on the backdrop
    dialog.addEventListener('close', () => current && current.button.focus());
    const days = dialog.querySelector('.hn-cal-days');
    days.addEventListener('click', e => { const d = e.target.dataset.date; if (d && !e.target.disabled) { set(d); dialog.close(); } });
    days.addEventListener('keydown', e => {
      const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
      if (!step || !e.target.dataset.date) return;
      e.preventDefault();
      const d = parse(e.target.dataset.date); d.setDate(d.getDate() + step);
      shown = new Date(d.getFullYear(), d.getMonth(), 1, 12);
      render(keyOf(d));
    });
  }
  function limits() {
    const today = new Date(); today.setHours(12, 0, 0, 0);
    let min = keyOf(today), max = null;
    const after = current.input.dataset.after && document.getElementById(current.input.dataset.after);
    const before = current.input.dataset.before && document.getElementById(current.input.dataset.before);
    if (after && after.value > min) min = after.value;
    if (before && before.value) max = before.value;
    return { min, max, from: after ? after.value : current.input.value, to: before ? before.value : current.input.value };
  }
  function render(focusKey) {
    const { min, max, from, to } = limits();
    dialog.querySelector('.hn-cal-nav strong').textContent = shown.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
    const days = dialog.querySelector('.hn-cal-days');
    days.replaceChildren();
    for (let i = 0; i < (shown.getDay() + 6) % 7; i++) days.append(document.createElement('span'));
    const count = new Date(shown.getFullYear(), shown.getMonth() + 1, 0).getDate();
    const value = current.input.value;
    let focusable = null;
    for (let day = 1; day <= count; day++) {
      const d = new Date(shown.getFullYear(), shown.getMonth(), day, 12), k = keyOf(d);
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.date = k; b.textContent = day; b.tabIndex = -1;
      b.setAttribute('aria-label', d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }));
      b.setAttribute('aria-pressed', String(k === value));
      b.disabled = k < min || (max && k > max);
      if (from && to && k > from && k < to) b.classList.add('in-range');
      if (k === keyOf(new Date())) b.classList.add('today');
      days.append(b);
      if (!b.disabled && (k === (focusKey || value) || !focusable)) focusable = k === (focusKey || value) ? b : (focusable || b);
    }
    if (focusable) { focusable.tabIndex = 0; focusable.focus(); }
  }
  function set(value) {
    current.input.value = value;
    current.label.textContent = value ? parse(value).toLocaleDateString('en-GB', fmt) : 'Any date';
    current.button.classList.toggle('is-empty', !value);
    current.input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function enhance(input) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'hn-date' + (input.value ? '' : ' is-empty');
    button.setAttribute('aria-haspopup', 'dialog');
    button.innerHTML = '<span></span><i aria-hidden="true"></i>';
    const label = button.firstChild;
    label.textContent = input.value ? parse(input.value).toLocaleDateString('en-GB', fmt) : 'Any date';
    const fieldLabel = document.querySelector('label[for="' + input.id + '"]');
    if (fieldLabel) { fieldLabel.id ||= input.id + '-label'; label.id = input.id + '-value'; button.setAttribute('aria-labelledby', fieldLabel.id + ' ' + label.id); fieldLabel.htmlFor = ''; }
    input.type = 'hidden';
    input.after(button);
    button.addEventListener('click', () => {
      if (!dialog) build();
      current = { input, button, label };
      dialog.querySelector('.hn-cal-title').textContent = fieldLabel ? fieldLabel.textContent.trim() : 'Choose a date';
      const start = parse(input.value) || parse(limits().min);
      shown = new Date(start.getFullYear(), start.getMonth(), 1, 12);
      dialog.showModal();
      render();
    });
  }
  const run = () => document.querySelectorAll('input[type="date"][data-hn-date]').forEach(enhance);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();

/* Toasts: flash messages move to the top right, get a firework, and leave after a few seconds or when clicked.
   Hovering pauses the timer. */
(() => {
  function setup() {
    const box = document.querySelector('.toasts');
    if (!box) return;
    box.classList.add('is-live');
    box.querySelectorAll('.toast').forEach((toast, i) => {
      const life = toast.classList.contains('error') ? 8000 : 5000;   // errors stay a little longer
      toast.style.setProperty('--life', life + 'ms');
      toast.style.animationDelay = (i * 120) + 'ms';
      toast.insertAdjacentHTML('afterbegin', '<span class="toast-fw" aria-hidden="true"><i></i><i></i><i></i></span>');
      toast.insertAdjacentHTML('beforeend', '<span class="toast-close" aria-hidden="true"></span><span class="toast-timer" aria-hidden="true"></span>');
      toast.title = 'Click to dismiss';
      const gone = () => { toast.remove(); if (!box.querySelector('.toast')) box.remove(); };
      const leave = () => {
        if (toast.classList.contains('is-leaving')) return;
        toast.classList.add('is-leaving');
        setTimeout(gone, 360);                         // matches the .35s exit animation
      };
      toast.addEventListener('click', leave);
      // timer: counts down only while the pointer is away, like the progress line
      let left = life, started = Date.now(), timer = setTimeout(leave, left);
      toast.addEventListener('mouseenter', () => { clearTimeout(timer); left -= Date.now() - started; });
      toast.addEventListener('mouseleave', () => { started = Date.now(); timer = setTimeout(leave, Math.max(left, 800)); });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', setup); else setup();
})();
