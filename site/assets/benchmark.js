(() => {
  'use strict';
  const all = selector => [...document.querySelectorAll(selector)];
  function remember(key, value) {
    const url = new URL(location.href);
    url.searchParams.set(key, value);
    history.replaceState(null, '', url);
  }
  const panels = [
    ['atlasFilter', 'familyGroup', '3', '[data-atlas-filter]', '[data-atlas-family]', 'kind'],
    ['platform', 'platform', 'g1', '[data-platform]', '[data-platform-info]', 'platformInfo'],
    ['matchId', 'exit', 'M1C-I02-A', '[data-match-id]', '[data-pair]', 'pair'],
  ];
  const restore = panels.map(([attr, query, fallback, trigger, target, data]) => {
    const options = all(trigger);
    const items = all(target);
    function select(value) {
      if (!options.some(b => b.dataset[attr] === value)) value = fallback;
      options.forEach(b => b.setAttribute('aria-pressed', String(b.dataset[attr] === value)));
      items.forEach(item => item.hidden = value !== 'all' && item.dataset[data] !== value);
    }
    options.forEach(button => button.addEventListener('click', () => {
      select(button.dataset[attr]);
      remember(query, button.dataset[attr]);
    }));
    return () => select(new URLSearchParams(location.search).get(query));
  });
  restore.forEach(fn => fn());
  addEventListener('popstate', () => restore.forEach(fn => fn()));
  all('[data-goal-select]').forEach(select => {
    const items = select.closest('[data-pair]').querySelectorAll('[data-counterpart]');
    const show = () => items.forEach(item => item.hidden = select.value !== item.dataset.counterpart);
    select.addEventListener('change', show);
    show();
  });
  const links = all('.bm-nav a');
  const sections = links.map(a => document.querySelector(a.hash));
  function update() {
    const line = document.querySelector('.bm-nav').getBoundingClientRect().bottom + 75;
    let pos = 0;
    sections.forEach((section, i) => {if (section.getBoundingClientRect().top < line) pos = i});
    links.forEach((link, i) => {
      if (i === pos) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  addEventListener('scroll', update, {passive:true});
  addEventListener('resize', update);
  update();
})();
