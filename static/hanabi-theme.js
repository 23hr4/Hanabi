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
      button.disabled = select.disabled;
      if (select.disabled) close(false);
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
      // open upward when the menu would run past the bottom of the window and there is more room above
      wrap.classList.remove('drop-up');
      const box = button.getBoundingClientRect(), need = menu.offsetHeight + 12;
      if (box.bottom + need > innerHeight && box.top > innerHeight - box.bottom) wrap.classList.add('drop-up');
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
    select.addEventListener('change', sync);
    new MutationObserver(sync).observe(select, { attributes: true, attributeFilter: ['disabled'] });
    select.form?.addEventListener('reset', () => requestAnimationFrame(sync));
    sync();
  }

  const run = () => document.querySelectorAll('select').forEach(enhance);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();

/* Hanabi calendar for every <input type="date"> and <input type="datetime-local"> on the site.
   The input becomes a hidden field (same name and value format, so forms and server validation are unchanged)
   and a button opens a month calendar with month/year jumps; date-time fields also get a time row.
   Rules: birth dates (autocomplete="bday") can't be in the future; other fields can't be in the past.
   Linked pairs keep their order: date_from/date_to (data-after/data-before) and Starts -> Ends in the same form. */
(() => {
  const pad = n => String(n).padStart(2, '0');
  const keyOf = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  const parse = v => (v ? new Date(v.slice(0, 10) + 'T12:00:00') : null);
  const timeOf = v => (v && v.length > 10 ? v.slice(11, 16) : '');
  const MONTHS = Array.from({ length: 12 }, (_, i) => new Date(2000, i, 1).toLocaleDateString('en-GB', { month: 'long' }));
  let dialog, cur, shown, picked, time;

  function label(input) {
    const v = input.value;
    if (!v) return input.dataset.hnEmpty;
    const d = parse(v).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
    return input.dataset.hnKind === 'datetime' ? d + ', ' + timeOf(v) : d;
  }
  function linked(input, dir) {
    const id = input.dataset[dir];
    return id ? document.getElementById(id) : null;
  }
  function limits() {
    const today = keyOf(new Date());
    let min = null, max = null;
    if (cur.input.dataset.hnPast === 'only') max = today; else min = today;
    const after = linked(cur.input, 'after'), before = linked(cur.input, 'before');
    if (after && after.value && (!min || after.value.slice(0, 10) > min)) min = after.value.slice(0, 10);
    if (before && before.value && (!max || before.value.slice(0, 10) < max)) max = before.value.slice(0, 10);
    return { min, max, from: after ? after.value.slice(0, 10) : '', to: before ? before.value.slice(0, 10) : '' };
  }

  function build() {
    dialog = document.createElement('dialog');
    dialog.className = 'hn-calendar';
    const years = '<select class="hn-cal-year" aria-label="Year"></select>';
    const months = '<select class="hn-cal-month" aria-label="Month">' + MONTHS.map((m, i) => '<option value="' + i + '">' + m + '</option>').join('') + '</select>';
    const hours = Array.from({ length: 24 }, (_, h) => '<option>' + pad(h) + '</option>').join('');
    const mins = Array.from({ length: 12 }, (_, m) => '<option>' + pad(m * 5) + '</option>').join('');
    dialog.innerHTML = '<h2 class="hn-cal-title"></h2>'
      + '<div class="hn-cal-nav"><button type="button" data-step="-1" aria-label="Previous month">‹</button><span>' + months + years + '</span><button type="button" data-step="1" aria-label="Next month">›</button></div>'
      + '<div class="hn-cal-grid hn-cal-week" aria-hidden="true"><span>Mo</span><span>Tu</span><span>We</span><span>Th</span><span>Fr</span><span>Sa</span><span>Su</span></div>'
      + '<div class="hn-cal-grid hn-cal-days" role="group" aria-label="Dates"></div>'
      + '<div class="hn-cal-time"><span>Time</span><select class="hn-cal-h" aria-label="Hour">' + hours + '</select><b>:</b><select class="hn-cal-m" aria-label="Minutes">' + mins + '</select></div>'
      + '<div class="hn-cal-foot"><button type="button" class="btn ghost sm" data-clear>Clear</button><button type="button" class="btn sm" data-done>Done</button></div>';
    document.body.append(dialog);
    const $ = s => dialog.querySelector(s);
    dialog.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => { shown.setMonth(shown.getMonth() + +b.dataset.step); render(); }));
    $('.hn-cal-month').addEventListener('change', e => { shown.setMonth(+e.target.value); render(); });
    $('.hn-cal-year').addEventListener('change', e => { shown.setFullYear(+e.target.value); render(); });
    $('.hn-cal-h').addEventListener('change', e => { time = e.target.value + ':' + time.slice(3); });
    $('.hn-cal-m').addEventListener('change', e => { time = time.slice(0, 3) + e.target.value; });
    $('[data-clear]').addEventListener('click', () => { picked = ''; apply(); });
    $('[data-done]').addEventListener('click', apply);
    dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });   // backdrop
    dialog.addEventListener('close', () => cur && cur.button.focus());
    const days = $('.hn-cal-days');
    days.addEventListener('click', e => {
      const d = e.target.dataset.date;
      if (!d || e.target.disabled) return;
      picked = d;
      if (cur.input.dataset.hnKind === 'date') apply(); else render(d);   // date-time: pick a day, then the time
    });
    days.addEventListener('keydown', e => {
      const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
      if (!step || !e.target.dataset.date) return;
      e.preventDefault();
      const d = parse(e.target.dataset.date); d.setDate(d.getDate() + step);
      shown = new Date(d.getFullYear(), d.getMonth(), 1, 12);
      render(keyOf(d));
    });
  }
  function render(focusKey) {
    const { min, max, from, to } = limits();
    const $ = s => dialog.querySelector(s);
    $('.hn-cal-month').value = shown.getMonth();
    const yearSel = $('.hn-cal-year'), y = shown.getFullYear();
    const yMin = min ? +min.slice(0, 4) : Math.min(y, new Date().getFullYear() - 100);
    const yMax = max ? +max.slice(0, 4) : Math.max(y, new Date().getFullYear() + 5);
    yearSel.innerHTML = '';
    for (let yy = yMax; yy >= yMin; yy--) yearSel.add(new Option(yy, yy));
    yearSel.value = y;
    const days = $('.hn-cal-days');
    days.replaceChildren();
    for (let i = 0; i < (shown.getDay() + 6) % 7; i++) days.append(document.createElement('span'));
    const count = new Date(y, shown.getMonth() + 1, 0).getDate();
    let focusable = null;
    for (let day = 1; day <= count; day++) {
      const d = new Date(y, shown.getMonth(), day, 12), k = keyOf(d);
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.date = k; b.textContent = day; b.tabIndex = -1;
      b.setAttribute('aria-label', d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }));
      b.setAttribute('aria-pressed', String(k === picked));
      b.disabled = (min && k < min) || (max && k > max);
      if (from && k > from && k < (to || picked || from)) b.classList.add('in-range');
      if (to && k < to && k > (from || picked || to)) b.classList.add('in-range');
      if (k === keyOf(new Date())) b.classList.add('today');
      days.append(b);
      const want = focusKey || picked;
      if (!b.disabled && (k === want || !focusable)) focusable = (k === want) ? b : (focusable || b);
    }
    if (focusable) { focusable.tabIndex = 0; focusable.focus(); }
    const isDT = cur.input.dataset.hnKind === 'datetime';
    $('.hn-cal-time').hidden = !isDT;
    $('[data-done]').hidden = !isDT;
    if (isDT) {
      $('.hn-cal-h').value = time.slice(0, 2);
      const m = $('.hn-cal-m'), mm = time.slice(3);
      if (![...m.options].some(o => o.value === mm)) m.add(new Option(mm, mm));   // keep odd minutes from the database
      m.value = mm;
    }
  }
  function apply() {
    const input = cur.input;
    if (input.dataset.hnKind === 'datetime') input.value = picked ? picked + 'T' + time : '';
    else input.value = picked;
    cur.label.textContent = label(input);
    cur.button.classList.toggle('is-empty', !input.value);
    input.closest('.field')?.classList.remove('bad');
    input.dispatchEvent(new Event('change', { bubbles: true }));
    dialog.close();
  }

  function enhance(input) {
    if (input.dataset.hnKind) return;
    const kind = input.type === 'datetime-local' ? 'datetime' : 'date';
    input.dataset.hnKind = kind;
    if (input.autocomplete === 'bday' || input.getAttribute('autocomplete') === 'bday') input.dataset.hnPast = 'only';
    // Ends follows Starts in the same form
    if (/^(ends_at|est_end_at)$/.test(input.name) && !input.dataset.after) {
      const start = input.form && input.form.querySelector('[name="starts_at"]');
      if (start && start.id) { input.dataset.after = start.id; }
    }
    const required = input.required;
    input.dataset.hnEmpty = required ? (kind === 'datetime' ? 'Choose date and time' : 'Choose a date') : 'Any date';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'hn-date' + (input.value ? '' : ' is-empty');
    button.setAttribute('aria-haspopup', 'dialog');
    button.innerHTML = '<span></span><i aria-hidden="true"></i>';
    const text = button.firstChild;
    text.textContent = label(input);
    const fieldLabel = input.id && document.querySelector('label[for="' + input.id + '"]');
    if (fieldLabel) { fieldLabel.id ||= input.id + '-label'; text.id = input.id + '-value'; button.setAttribute('aria-labelledby', fieldLabel.id + ' ' + text.id); fieldLabel.htmlFor = ''; fieldLabel.addEventListener('click', () => button.focus()); }
    input.type = 'hidden';
    input.after(button);
    button.addEventListener('click', () => {
      if (!dialog) build();
      cur = { input, button, label: text };
      dialog.querySelector('.hn-cal-title').textContent = fieldLabel ? fieldLabel.textContent.trim() : 'Choose a date';
      picked = input.value.slice(0, 10);
      const after = linked(input, 'after');
      time = timeOf(input.value) || timeOf(after && after.value) || '19:00';
      const { min, max } = limits();
      const start = parse(picked) || parse(after && after.value) || (input.dataset.hnPast === 'only' ? new Date(new Date().getFullYear() - 25, 0, 1, 12) : parse(min)) || new Date();
      const clamp = max && keyOf(start) > max ? parse(max) : start;
      shown = new Date(clamp.getFullYear(), clamp.getMonth(), 1, 12);
      dialog.showModal();
      render();
    });
    // a required date that is still empty: stop the submit and point at it (hidden inputs skip "required")
    if (required && input.form) input.form.addEventListener('submit', e => {
      if (input.value) return;
      e.preventDefault();
      input.closest('.field')?.classList.add('bad');
      button.focus();
    });
  }
  const run = () => document.querySelectorAll('input[type="date"], input[type="datetime-local"]').forEach(enhance);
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

// Match the calendar's dialog surface for actions that already require confirmation.
(() => {
  const dialog = document.createElement('dialog');
  dialog.className = 'hn-confirm';
  dialog.setAttribute('aria-labelledby', 'hn-confirm-title');
  dialog.setAttribute('aria-describedby', 'hn-confirm-message');
  dialog.innerHTML = '<h2 id="hn-confirm-title">Confirm action</h2><p id="hn-confirm-message"></p>'
    + '<form method="dialog" class="open-form-actions"><button class="btn ghost sm" value="cancel" autofocus>Go back</button>'
    + '<button class="btn sm" value="confirm">Confirm</button></form>';
  document.body.append(dialog);

  let pending;
  let confirmedForm;

  document.addEventListener('submit', event => {
    const form = event.target, submitter = event.submitter;
    const message = submitter?.dataset.confirm || form.dataset.confirm;
    if (!message || form === confirmedForm || event.defaultPrevented) return;
    if (!dialog.showModal || !form.requestSubmit) {
      if (!window.confirm(message)) event.preventDefault();
      return;
    }
    event.preventDefault();
    if (pending) return;
    pending = { form, submitter };
    dialog.returnValue = 'cancel';
    dialog.querySelector('p').textContent = message;
    dialog.showModal();
  });

  dialog.addEventListener('close', () => {
    const request = pending;
    pending = null;
    if (!request || dialog.returnValue !== 'confirm' || !request.form.isConnected) return;
    const { form, submitter } = request;
    confirmedForm = form;
    try {
      if (submitter) form.requestSubmit(submitter);
      else form.requestSubmit();
    } finally {
      confirmedForm = null;
    }
  });
})();
