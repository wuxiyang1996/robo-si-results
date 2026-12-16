(() => {
  const all = selector => [...document.querySelectorAll(selector)];
  const steps = all('[data-step]');
  steps.forEach((button, index) => {
    button.addEventListener('click', () => {
      steps.forEach(step => step.setAttribute('aria-pressed', String(button === step)));
      all('[data-scene]').forEach(frame => frame.hidden = frame.dataset.scene !== button.dataset.step);
    });
    button.addEventListener('keydown', event => {
      const increment = {ArrowLeft: -1, ArrowRight: 1}[event.key];
      if (!increment) return;
      event.preventDefault();
      const next = steps[(index + steps.length + increment) % steps.length];
      next.focus();
      next.click();
    });
  });

  const gallery = document.querySelector('[data-family-gallery]');
  const entries = all('[data-wheel], [data-sector]');
  const filters = all('[data-family-filter]');
  const count = document.getElementById('wheel-count');
  const title = document.getElementById('wheel-title');
  const detail = document.getElementById('wheel-detail');
  const total = count.textContent;
  const caption = (node, zh, en) => {
    Object.assign(node.dataset, {zh, en});
    node.textContent = document.documentElement.lang === 'en' ? en : zh;
  };
  function current() {
    return filters.find(el => el.getAttribute('aria-pressed') === 'true').dataset.familyFilter;
  }
  function show(entry) {
    const data = entry?.dataset || {};
    const group = data.wheel || data.group || 'all';
    entries.forEach(el => {
      const name = el.dataset.wheel || el.dataset.group;
      el.classList.toggle('dimmed', group !== 'all' && group !== name && name !== 'all');
      el.classList.toggle('selected', current() === el.dataset.wheel);
    });
    count.textContent = data.count || total;
    if (data.count) {
      caption(title, data.nameZh, data.nameEn);
      const id = data.sector ? data.sector + ' · ' : '';
      caption(detail, id+'任务配置', id+(data.count === '1' ? 'configuration' : 'configurations'));
    } else {
      caption(title, '个任务配置', 'configurations');
      caption(detail, '6 类 · 29 个任务族', '6 categories · 29 families');
    }
  }
  const reset = () => show(entries.find(el => el.dataset.wheel === current()));
  function sync() {
    reset();
    all('[data-wheel-links]').forEach(links => links.hidden = links.dataset.wheelLinks !== current());
  }
  gallery.addEventListener('family-selection', sync);
  entries.forEach(el => {
    el.addEventListener('mouseenter', () => show(el));
    el.addEventListener('mouseleave', reset);
    el.addEventListener('focus', () => show(el));
    el.addEventListener('blur', reset);
    if (el.dataset.wheel) el.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      filters.find(item => item.dataset.familyFilter === el.dataset.wheel).click();
    });
  });
  sync();
})();
