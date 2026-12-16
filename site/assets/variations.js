/* Only recorded configurations are selectable. No action or score interpolation. */
(() => {
  'use strict';
  const root = document.documentElement;
  const groups = [...document.querySelectorAll('[data-vf-controls]')];
  if (!groups.length) return;

  function translateStills() {
    document.querySelectorAll('[data-vf-alt-zh]').forEach(img => {
      img.alt = root.lang === 'en' ? img.dataset.vfAltEn : img.dataset.vfAltZh;
    });
  }
  translateStills();
  new MutationObserver(translateStills).observe(root, {attributes: true, attributeFilter: ['lang']});

  for (const group of groups) {
    const key = group.dataset.vfControls;
    const selector = 'data-vf-' + key;
    const panes = [...document.querySelectorAll('[' + selector + ']')];
    const controls = [...group.querySelectorAll('button')];
    function select(next, write = false) {
      for (const button of controls) {
        const active = button === next;
        button.setAttribute('aria-pressed', String(active));
        button.tabIndex = active ? 0 : -1;
      }
      for (const panel of panes) {
        panel.hidden = !panel.getAttribute(selector).split(' ').includes(next.dataset.vfValue);
        if (panel.hidden) {
          panel.querySelectorAll('[data-vf-zoom]').forEach(b => b.setAttribute('aria-pressed', 'false'));
        }
      }
      if (write) {
        const url = new URL(location.href);
        if (next === controls[0]) url.searchParams.delete('vf-' + key);
        else url.searchParams.set('vf-' + key, next.dataset.vfValue);
        history.replaceState(history.state, '', url);
      }
    }

    function restore() {
      const value = new URLSearchParams(location.search).get('vf-' + key);
      select(controls.find(button => button.dataset.vfValue === value) || controls[0]);
    }
    controls.forEach(button => button.addEventListener('click', () => select(button, true)));
    group.addEventListener('keydown', event => {
      const i = controls.indexOf(event.target);
      if (i < 0) return;
      const keys = {
        ArrowLeft: i - 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowDown: i + 1,
        Home: 0, End: controls.length - 1
      };
      if (!Object.hasOwn(keys, event.key)) return;
      event.preventDefault();
      const next = controls[(keys[event.key] + controls.length) % controls.length];
      select(next, true);
      next.focus({preventScroll: true});
    });
    restore();
    window.addEventListener('popstate', restore);
  }

  document.querySelectorAll('[data-vf-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      button.setAttribute('aria-pressed', String(button.getAttribute('aria-pressed') !== 'true'));
    });
  });

  document.querySelectorAll('[data-vf-play]').forEach(button => {
    const dialog = document.getElementById(button.dataset.vfPlay);
    const video = dialog.querySelector('video');
    button.addEventListener('click', () => {
      dialog.showModal();
      dialog.querySelector('[data-play-video]').click();
    });
    dialog.addEventListener('click', event => {
      if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener('close', () => video.pause());
  });
  document.querySelectorAll('.vf-section').forEach(section => section.classList.add('vf-ready'));
})();
