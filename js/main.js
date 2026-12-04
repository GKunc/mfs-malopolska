(() => {
  const root = document.documentElement;

  const year = document.getElementById('year');
  if (year) year.textContent = new Date().getFullYear();

  // Light/dark switch. The choice is remembered; until then the page follows the system setting.
  // The saved choice is applied by the inline script in <head>, so the page never flashes.
  const systemDark = window.matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => (root.dataset.theme || (systemDark.matches ? 'dark' : 'light')) === 'dark';
  const themeButtons = document.querySelectorAll('.theme-toggle');
  const syncTheme = () => themeButtons.forEach((b) => {
    b.setAttribute('aria-pressed', String(isDark()));
    b.setAttribute('aria-label', isDark() ? 'Tryb jasny' : 'Tryb ciemny');
  });
  themeButtons.forEach((b) => b.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    try { localStorage.setItem('theme', root.dataset.theme); } catch { /* private mode: still switches */ }
    syncTheme();
  }));
  systemDark.addEventListener('change', syncTheme);
  syncTheme();

  // Mobile menu: the button opens and closes the nav; a link, Escape or a click outside closes it.
  const header = document.querySelector('.site-header');
  const menuButton = header && header.querySelector('.menu-toggle');
  if (header && menuButton) {
    const setMenu = (open) => {
      header.classList.toggle('menu-open', open);
      menuButton.setAttribute('aria-expanded', String(open));
    };
    menuButton.addEventListener('click', () => setMenu(!header.classList.contains('menu-open')));
    header.querySelectorAll('nav a').forEach((a) => a.addEventListener('click', () => setMenu(false)));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && header.classList.contains('menu-open')) { setMenu(false); menuButton.focus(); }
    });
    document.addEventListener('click', (e) => { if (!header.contains(e.target)) setMenu(false); });
  }

  // Lanes: moving content needs a way to stop it (WCAG 2.2.2).
  const lanesButton = document.querySelector('.lanes-toggle');
  if (lanesButton) {
    lanesButton.addEventListener('click', () => {
      const paused = root.classList.toggle('lanes-paused');
      lanesButton.setAttribute('aria-pressed', String(paused));
      lanesButton.textContent = paused ? 'Wznów animację' : 'Zatrzymaj animację';
    });
  }

  // Copy the invoice details in one click.
  document.querySelectorAll('[data-copy]').forEach((button) => {
    const source = document.getElementById(button.dataset.copy);
    const status = button.parentElement.querySelector('.copy-status');
    if (!source) return;
    button.addEventListener('click', async () => {
      const text = source.innerText.trim();
      try {
        await navigator.clipboard.writeText(text);
        if (status) status.textContent = 'Skopiowano dane do faktury.';
      } catch {
        if (status) status.textContent = 'Nie udało się skopiować. Zaznacz dane powyżej i skopiuj je ręcznie.';
      }
    });
  });

  // Member search: matches discipline, association name or town, ignoring Polish diacritics.
  const input = document.getElementById('members-q');
  const list = document.getElementById('members-list');
  const status = document.getElementById('members-status');
  const empty = document.querySelector('.members-empty');
  if (input && list && status) {
    const fold = (s) => s.toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[̀-ͯ]/g, '');
    // Variants group members (.member inside .member-group); the first theme lists them directly.
    const nodes = list.querySelectorAll('.member').length ? list.querySelectorAll('.member') : list.children;
    // A grouped list keeps the town in the group heading, so it is searched too.
    const items = [...nodes].map((li) => {
      const heading = li.closest('.member-group')?.querySelector('h3');
      return { li, text: fold(`${li.textContent} ${heading ? heading.textContent : ''}`) };
    });
    const groups = list.querySelectorAll('.member-group');
    const total = items.length;
    const update = () => {
      const q = fold(input.value.trim());
      let shown = 0;
      items.forEach(({ li, text }) => {
        const match = !q || text.includes(q);
        li.hidden = !match;
        if (match) shown += 1;
      });
      groups.forEach((g) => { g.hidden = !g.querySelector('.member:not([hidden])'); });
      status.textContent = q ? `Wyniki: ${shown} z ${total}` : '';
      if (empty) {
        empty.hidden = shown > 0;
        empty.textContent = shown ? '' : `Brak członków pasujących do „${input.value.trim()}”. Wpisz nazwę dyscypliny, np. judo, albo miejscowości, np. Zakopane.`;
      }
    };
    input.addEventListener('input', update);
  }
})();
