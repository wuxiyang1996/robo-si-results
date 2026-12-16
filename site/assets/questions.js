(() => {
  const explorer = document.querySelector('[data-rq-explorer]');
  if (!explorer) return;

  // Each question keeps its own hypothetical trace, separate from measured results.
  const tabs = Array.from(explorer.querySelectorAll('[data-rq-tab]'));
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
  if (!tabs.length || panels.some(panel => !panel)) return;
  explorer.querySelector('.rq-tabs').setAttribute('role', 'tablist');

  panels.forEach(panel => {
    panel.setAttribute('role', 'tabpanel');
    panel.tabIndex = 0;
    const choices = Array.from(panel.querySelectorAll('[data-rq-choice]'));
    const traces = Array.from(panel.querySelectorAll('[data-rq-trace]'));
    const invalid = panel.querySelector('[data-rq-invalid]');
    const voidVerdict = panel.querySelector('[data-rq-void]');
    let selected = 0;

    function showTrace() {
      choices.forEach((button, i) => button.setAttribute('aria-pressed', String(i === selected)));
      traces.forEach((trace, i) => {
        trace.hidden = i !== selected;
        trace.querySelector('[data-rq-verdict]').hidden = invalid.checked;
      });
      voidVerdict.hidden = !invalid.checked;
    }

    choices.forEach((button, i) => button.addEventListener('click', () => {
      selected = i;
      showTrace();
    }));
    invalid.addEventListener('change', showTrace);
    showTrace();
  });

  function activate(index, syncLocation = false) {
    tabs.forEach((tab, i) => {
      const active = i === index;
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
      if (!active && !panels[i].hidden) {
        panels[i].querySelectorAll('video').forEach(video => video.pause());
      }
      panels[i].hidden = !active;
    });
    if (syncLocation) {
      const url = new URL(location.href);
      url.hash = tabs[index].id;
      history.replaceState(history.state, '', url);
    }
  }

  tabs.forEach((tab, i) => {
    tab.setAttribute('role', 'tab');
    tab.addEventListener('click', () => activate(i, true));
    tab.addEventListener('keydown', event => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      const next = {
        ArrowLeft: (i + tabs.length - 1) % tabs.length,
        ArrowRight: (i + 1) % tabs.length,
        Home: 0,
        End: tabs.length - 1,
      }[event.key];
      if (!Number.isInteger(next)) return;
      event.preventDefault();
      activate(next, true);
      tabs[next].focus();
    });
  });

  function readHash() {
    const target = document.getElementById(location.hash.slice(1));
    if (!target) return;
    const question = target.closest('[data-rq-tab], [data-rq-panel]');
    if (question) {
      const index = Math.max(tabs.indexOf(question), panels.indexOf(question));
      if (index === -1) return;
      activate(index);
      if (target.matches('[data-rq-trace]')) {
        question.querySelector('[aria-controls="' + target.id + '"]')?.click();
      }
    } else if (target.matches('[data-track-panel], [data-track-tab]')) {
      const tab = document.getElementById(target.getAttribute('aria-labelledby')) || target;
      tab.click();
    } else if (target.matches('[data-sandbox-panel], [data-sandbox-part]')) {
      const part = document.getElementById(target.getAttribute('aria-labelledby')) || target;
      part.click();
    } else {
      return;
    }
    // A linked panel may have been hidden when the browser first resolved the fragment.
    if (target.matches('[data-rq-panel], [data-rq-trace], [data-track-panel], [data-sandbox-panel]')) {
      target.scrollIntoView({block: 'start', behavior: 'instant'});
    }
  }

  explorer.classList.add('rq-enhanced');
  activate(0);
  readHash();
  window.addEventListener('hashchange', readHash);
})();
