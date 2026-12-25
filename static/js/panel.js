(() => {
  const sidebar = document.querySelector('#panel-sidebar');
  const toggle = document.querySelector('[data-panel-menu-toggle]');
  const closeButton = document.querySelector('[data-panel-menu-close]');
  if (!sidebar || !toggle || !closeButton) return;

  const mobile = window.matchMedia('(max-width: 760px)');
  const setOpen = (open, returnFocus = false) => {
    const isOpen = Boolean(open && mobile.matches);
    sidebar.classList.toggle('is-open', isOpen);
    closeButton.classList.toggle('is-visible', isOpen);
    document.body.classList.toggle('panel-menu-open', isOpen);
    sidebar.inert = mobile.matches && !isOpen;
    sidebar.setAttribute('aria-hidden', String(mobile.matches && !isOpen));
    toggle.setAttribute('aria-expanded', String(isOpen));
    toggle.setAttribute('aria-label', isOpen ? 'Fermer le menu de navigation' : 'Ouvrir le menu de navigation');
    toggle.innerHTML = `<i data-lucide="${isOpen ? 'x' : 'menu'}" aria-hidden="true"></i>`;
    window.lucide?.createIcons({ attrs: { 'stroke-width': 1.75 } });
    if (isOpen) sidebar.querySelector('a')?.focus();
    else if (returnFocus) toggle.focus();
  };

  const syncViewport = () => setOpen(false);
  toggle.addEventListener('click', () => setOpen(toggle.getAttribute('aria-expanded') !== 'true'));
  closeButton.addEventListener('click', () => setOpen(false, true));
  sidebar.addEventListener('click', (event) => {
    if (event.target.closest('a') && mobile.matches) setOpen(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') setOpen(false, true);
    if (event.key === 'Tab' && toggle.getAttribute('aria-expanded') === 'true') {
      const links = Array.from(sidebar.querySelectorAll('a[href]'));
      const first = links[0];
      const last = links[links.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }
  });
  mobile.addEventListener('change', syncViewport);
  setOpen(false);
})();
