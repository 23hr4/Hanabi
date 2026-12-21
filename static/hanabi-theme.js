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
