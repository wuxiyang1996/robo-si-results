/* Interactive views of the retained five-system benchmark. */
(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const page = $('.rs-page');
  const {models, cases, criteria, categories, families, tools} = JSON.parse($('#rs-data').textContent);
  const byId = new Map(cases.map(c => [c.id, c]));
  const goals = cases.filter(c => !c.exit);
  const exits = cases.filter(c => c.matches.length).sort((a, b) => a.id.localeCompare(b.id));
  const catIds = ['dynamic', 'access', 'transport', 'contact', 'deformable', 'planning'];
  const state = {scope: 'all', metric: 'score', view: 'families', category: 'dynamic',
    familyCategory: '', credit: '', query: '', matched: ''};
  const en = () => document.documentElement.lang === 'en';
  const t = (zh, english) => en() ? english : zh;
  const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;').replaceAll('"', '&quot;');
  const label = pair => esc(t(...pair));
  const passes = (group, i) => group.filter(c => c.passed[i]).length;
  const rate = (group, i) => 100 * passes(group, i) / group.length;
  const score = (group, i) => 100 * group.reduce((sum, c) => sum + c.scores[i], 0) / group.length;
  const fraction = (group, i) => `${passes(group, i)}/${group.length}`;
  const status = c => c.passed.some(Boolean) ? 'pass' : c.scores.some(Boolean) ? 'partial' : 'zero';
  const statusName = type => ({
    pass: t('至少一个系统通过', 'At least one pass'), partial: t('仅部分得分', 'Partial only'), zero: t('全部零分', 'All zero')
  })[type];
  const dialog = $('#rs-detail');

  // The two halves represent systems, never two different configurations.
  function robot(colors) {
    const [left = 'blank', right = left] = colors;
    return `<svg class="rs-bot" aria-hidden="true" viewBox="0 0 24 22">
      <path class="rs-${left}" d="M12 5H6a4 4 0 0 0-4 4v1a1.5 1.5 0 0 0 0 3v1a4 4 0 0 0 4 4h6.1V5Z"/>
      <path class="rs-${right}" d="M12 5h6a4 4 0 0 1 4 4v1a1.5 1.5 0 0 1 0 3v1a4 4 0 0 1-4 4h-6V5Z"/>
      <path class="rs-${left}" d="M12 6V3m0 0a1 1 0 1 0-.01 0" fill="none" stroke-width="1.7"/>
      <path d="M8 10v3" class="rs-eye rs-${left}"/><path d="M16 10v3" class="rs-eye rs-${right}"/>
    </svg>`;
  }

  function showCases(title, group, note = '') {
    $('#rs-detail-title').textContent = title;
    const result = (c, i) => {
      const value = c.passed[i] ? t('通过', 'Pass') : c.scores[i] > 0 ? t('部分得分', 'Partial') : t('零分', 'Zero');
      return `<div class="${c.scores[i] ? 'rs-credit' : ''}"><span>${models[i]}</span>
        <span>${value}</span><strong>${c.scores[i]}</strong></div>`;
    };
    const summary = group.length > 1 && group.every(c => c.exit === group[0].exit)
      ? `<div class="rs-detail-totals"><strong>${t('通过 / 部分得分', 'Pass / Partial')}</strong>${models.slice(0, 3).map((name, i) =>
        `<span>${name}　<b>${passes(group, i)} / ${group.filter(c => !c.passed[i] && c.scores[i] > 0).length}</b></span>`).join('')}</div>`
      : '';
    $('#rs-detail-body').innerHTML = `<p>${esc(note)} ${t('原生分值范围为 0–1。点击图片查看参考演示。', 'Native scores range from 0 to 1. Select an image for the reference demo.')}</p>${summary}` +
      group.map(c => `<article>
        <div class="rs-case-title"><strong>${esc(c.id)}</strong>
        ${c.exit ? t('安全退出', 'Safe exit') : t('可行目标', 'Feasible goal')} · ${c.level} · ${esc(c.roster)}</div>
        <div class="rs-case">
          <a href="${esc(c.url.replace('#', en() ? '?lang=en#' : '#'))}">
          <img alt="" src="${esc(c.poster)}" loading="lazy" width="320" height="180">
          ${label(c.title)} ↗</a>
          <div class="rs-scores">${models.map((m, i) => result(c, i)).join('')}</div>
        </div></article>`).join('');
    dialog.showModal();
    $('#rs-detail-body').scrollTop = 0;
  }
  dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
  });

  function drawRadar() {
    const container = $('#rs-radar');
    const sample = state.scope === 'all' ? cases : state.scope === 'goals' ? goals : cases.filter(c => c.exit);
    const groups = catIds.map(id => sample.filter(c => c.category === id));
    const max = state.scope === 'exits' ? 100 : 80;
    const polar = (i, r) => {
      const angle = i * Math.PI / 3;
      return [Math.sin(angle) * r, -Math.cos(angle) * r].map(x => Number(x.toFixed(2)));
    };
    const rings = [4, 3, 2, 1].map(n => `<circle r="${32*n}" fill="${n % 2 ? '#fff' : '#f3f6f9'}" stroke="#ccd6e0"/>`).join('');
    const axes = catIds.map((id, i) => {
      const [x, y] = polar(i, 128);
      return `<line x2="${x}" y2="${y}" stroke="#cbd6df"/><line data-spoke="${id}" x2="${x}" y2="${y}" stroke="#8a6854" stroke-width="2"/>`;
    }).join('');
    const scale = [1, 2, 3, 4].map(n =>
      `<text x="${-32*n - (n === 1 ? 7 : 0)}" y="4" text-anchor="middle">${max*n/4}</text>`).join('');
    const series = [0, 1].map(model => {
      const points = groups.map((group, i) => group.length ? polar(i, 128*rate(group, model)/max) : null);
      // Break the polygon where a category has no observations.
      const paths = points.every(Boolean) ? `<polygon points="${points.join(' ')}"/>` :
        points.map((p, i) => {
          const q = points[(i + 1) % points.length];
          return p && q ? `<line x1="${p[0]}" y1="${p[1]}" x2="${q[0]}" y2="${q[1]}"/>` : '';
        }).join('');
      const marks = points.map(p => !p ? '' : model === 0
        ? `<circle cx="${p[0]}" cy="${p[1]}" r="5.8"/>`
        : `<rect x="-4.5" y="-4.5" width="9" height="9" transform="translate(${p.join(' ')}) rotate(45)"/>`).join('');
      return `<g class="rs-series rs-${model ? 'a' : 'f'}">${paths}${marks}</g>`;
    }).join('');
    const labels = groups.map((group, i) => {
      const [x, y] = polar(i, i % 3 ? 207 : 159);
      const stats = group.length ? `<span class="rs-f">${rate(group, 0).toFixed(2)}</span><span class="rs-a">${rate(group, 1).toFixed(2)}</span>` :
        `<span>${t('无样本', 'No cases')}</span>`;
      const name = label(categories[catIds[i]]);
      const aria = group.length ? `${name}, Fable ${fraction(group, 0)}, Astra ${fraction(group, 1)}` : '';
      return `<button type="button" data-cat="${catIds[i]}" style="left:${50+x/5}%;top:${50+y/3.82}%"
        ${group.length ? `aria-label="${aria}"` : 'disabled'}><strong>${name}</strong><span>${stats}</span></button>`;
    }).join('');
    container.innerHTML = `<svg aria-hidden="true" viewBox="-250 -191 500 382">${rings}${axes}${scale}${series}</svg>${labels}`;
    function showCategory(id) {
      const group = groups[catIds.indexOf(id)];
      if (!group?.length) return;
      state.category = id;
      container.querySelectorAll('[data-cat]').forEach(btn => btn.setAttribute('aria-pressed', btn.dataset.cat === id));
      container.querySelectorAll('[data-spoke]').forEach(line => line.classList.toggle('active', line.dataset.spoke === id));
      $('#rs-readout').innerHTML = `<strong>${label(categories[id])}</strong>
        <b class="rs-f">● ${fraction(group, 0)}</b><b class="rs-a">◆ ${fraction(group, 1)}</b>
        <button type="button">${t('查看配置','Cases')} ↗</button>`;
      $('#rs-readout button').onclick = () => showCases(t(...categories[id]), group);
    }
    for (const btn of container.querySelectorAll('[data-cat]:enabled')) {
      const select = () => showCategory(btn.dataset.cat);
      btn.addEventListener('click', () => {
        select();
        showCases(t(...categories[btn.dataset.cat]), groups[catIds.indexOf(btn.dataset.cat)]);
      });
      btn.addEventListener('focus', select);
      btn.addEventListener('mouseenter', select);
    }
    showCategory(groups[catIds.indexOf(state.category)].length ? state.category : 'access');
  }

  const overlapCode = item => item.f ? (item.a ? 'fa' : 'f') : (item.a ? 'a' : '');
  function drawOverlap() {
    const names = {
      f: t('仅 Fable', 'Fable only'), fa: t('两者都通过', 'Both'),
      a: t('仅 Astra', 'Astra only'), '': t('均未通过', 'Neither')
    };
    $('#rs-key').innerHTML = ['f','fa','a',''].map(key => `<span>${robot([...key])}${names[key]}</span>`).join('');
    const titles = [t('工具选择','Tool selection'), t('至少两种机器人组合','At least two rosters'), t('退出且完成匹配目标','Exit and a matched goal')];
    const units = [t('项配置','configurations'), t('个任务族','families'), t('项退出','exits')];
    const explanations = [
      t('通过带有工具选择标签的配置。','Pass a configuration tagged for tool selection.'),
      t('在同一任务族内，用至少两种不同的机器人组合完成可行目标。','Complete feasible goals on at least two distinct robot rosters in this family.'),
      t('同一系统须通过安全退出，并通过至少一个匹配的可行目标。','The same system must pass the exit and at least one matched goal.')
    ];
    $('#rs-criteria').innerHTML = criteria.map((items, i) => {
      const bots = items.map(item => {
        const code = overlapCode(item);
        const text = `${esc(item.id)} · ${names[code]}`;
        return `<button type="button" data-unit="${esc(item.id)}" aria-label="${text}" data-tip="${text}">${robot([...code])}</button>`;
      }).join('');
      return `<div class="rs-criterion" data-row="${i}">
        <div class="rs-line"><h3>${titles[i]} <small>${items.length} ${units[i]}</small></h3>
          <div class="rs-pair"><b class="rs-f">● ${items.filter(item => item.f).length}</b>
          <b class="rs-a">◆ ${items.filter(item => item.a).length}</b></div></div>
        <div class="rs-units" style="--cols:${i === 0 ? 16 : items.length}">${bots}</div></div>`;
    }).join('');
    $('#rs-criteria').onclick = event => {
      const button = event.target.closest('[data-unit]');
      if (!button) return;
      const id = button.dataset.unit;
      const row = Number(button.closest('[data-row]').dataset.row);
      const group = row === 1 ? goals.filter(c => c.family === id) :
        [byId.get(id), ...(row === 2 ? byId.get(id).matches.map(key => byId.get(key)) : [])];
      showCases(button.dataset.tip, group, explanations[row]);
    };
  }

  function options(items, selected) {
    return items.map(([id, title]) => `<option value="${esc(id)}" ${id === selected ? 'selected' : ''}>${title}</option>`).join('');
  }
  const explorer = $('#rs-explorer');
  function drawFamilies() {
    const choices = [['', t('全部类别', 'All categories')], ...Object.entries(categories).map(([id, names]) => [id, label(names)])];
    const outcomes = [['', t('全部结果', 'All outcomes')], ...['pass', 'partial', 'zero'].map(key =>
      [key, `${statusName(key)} · ${cases.filter(c => status(c) === key).length}`])];
    const search = t('搜索任务族或配置 ID', 'Find a family or case ID');
    explorer.innerHTML = `<p class="rs-copy">${t('全部 246 项配置中，73 项至少有一套系统通过，21 项仅获部分得分，152 项全部为零。每个机器人代表一项配置，深色为通过，浅色为部分得分，双色图标的两半分别代表两套系统。','Across 246 configurations, 73 had at least one pass, 21 received only partial credit and 152 scored zero. Each robot represents one configuration. Solid colors indicate passes, pale colors partial credit. Split icons show two systems on the same configuration.')}</p>
      <div class="rs-filters">
        <input type="search" id="rs-query" aria-label="${search}" placeholder="${search}" value="${esc(state.query)}">
        <select id="rs-family-category" aria-label="${choices[0][1]}">${options(choices, state.familyCategory)}</select>
        <select id="rs-credit" aria-label="${outcomes[0][1]}">${options(outcomes, state.credit)}</select>
        <button type="button" id="rs-reset">${t('重置', 'Reset')}</button><span id="rs-count" role="status"></span>
      </div>
      <div class="rs-legend rs-family-key">
        <span>${robot(['f'])} Fable 5.2</span><span>${robot(['a'])} Astra</span>
        <span>${robot(['g-part'])} Gemini 4 Argon</span><span>${robot(['blank'])} ${t('零分','Zero')}</span>
      </div><div id="rs-families"></div>
      <p class="rs-note">${t('Kimi K3 和 DeepSeek V4 Pro 的原生分均为零。点选图标可查看五套系统的分数和任务演示。','Kimi K3 and DeepSeek V4 Pro scored zero throughout. Select a robot for all five scores and a reference demo.')}</p>`;
    const drawRows = () => {
      const q = state.query.toLowerCase().trim();
      const filtered = cases.filter(c => (!state.familyCategory || c.category === state.familyCategory) &&
        (!state.credit || status(c) === state.credit) &&
        [c.id, c.family, ...families[c.family], ...c.title].join(' ').toLowerCase().includes(q));
      $('#rs-count').textContent = `${filtered.length} / ${cases.length}`;
      const rows = [];
      let current;
      for (const family of new Set(filtered.map(c => c.family))) {
        const group = filtered.filter(c => c.family === family);
        if (current !== group[0].category) {
          current = group[0].category;
          rows.push(`<h3 class="rs-band">${label(categories[current])}</h3>`);
        }
        const icons = group.map(c => {
          const colors = ['f', 'a', 'g'].flatMap((key, i) =>
            c.passed[i] ? [key] : c.scores[i] > 0 ? [key + '-part'] : []);
          const credited = models.flatMap((m, i) => c.scores[i] ? [`${m} ${c.scores[i]}`] : []).join(' · ');
          const tip = `${esc(c.id)} · ${credited || statusName('zero')}`;
          return `<button type="button" data-case="${esc(c.id)}" aria-label="${tip}" data-tip="${tip}">${robot(colors)}</button>`;
        }).join('');
        rows.push(`<div class="rs-family-row">
          <button type="button" data-family="${esc(family)}"><b>${esc(family)}</b> ${label(families[family])} <small>(${group.length})</small></button>
          <div class="rs-family-icons">${icons}</div></div>`);
      }
      const container = $('#rs-families');
      container.innerHTML = rows.join('') || `<p class="rs-empty">${t('没有匹配的配置。请调整筛选条件。','No matching configurations. Try another filter.')}</p>`;
      container.onclick = event => {
        const btn = event.target.closest('button');
        if (btn?.dataset.case) showCases(btn.dataset.case, [byId.get(btn.dataset.case)]);
        if (btn?.dataset.family) {
          const id = btn.dataset.family;
          showCases(id + ' · ' + t(...families[id]), filtered.filter(c => c.family === id));
        }
      };
    };
    $('#rs-query').oninput = event => { state.query = event.target.value; drawRows(); };
    $('#rs-family-category').onchange = event => { state.familyCategory = event.target.value; drawRows(); };
    $('#rs-credit').onchange = event => { state.credit = event.target.value; drawRows(); };
    $('#rs-reset').onclick = () => {
      state.familyCategory = state.credit = state.query = '';
      drawFamilies();
      $('#rs-query').focus();
    };
    drawRows();
  }

  function drawRobots() {
    const singles = goals.filter(c => !c.team);
    const groups = [
      [t('最高难度标签', 'Highest difficulty tag'), ['L1', 'L2', 'L3'].map(l => [l, goals.filter(c => c.level === l)])],
      [t('机器人数量', 'Number of robots'), [[t('单机器人', 'Single robot'), singles], [t('多机器人', 'Team'), goals.filter(c => c.team)]]],
      [t('单机器人平台', 'Single-robot platform'), ['G1', 'R1', 'Stretch 3', 'A3', 'UR10e'].map(r => [r, singles.filter(c => c.roster === r)])]
    ];
    const caption = t('通过数 · 均分', 'Passes · Score');
    const rows = groups.map(([name, parts], section) => {
      const lines = parts.map(([title, group], row) => {
        const [f, a] = [rate(group, 0), rate(group, 1)];
        const stats = i => `<span class="rs-${i ? 'a' : 'f'}"><b>${fraction(group, i)}</b> · ${score(group, i).toFixed(2)}</span>`;
        const tip = `${title} · Fable ${f.toFixed(2)}% · Astra ${a.toFixed(2)}%`;
        return `<button type="button" class="rs-plot-row" data-group="${section}-${row}" data-tip="${tip}">
          <strong>${title} <small>n = ${group.length}</small></strong>
          <span class="rs-scale" aria-hidden="true"><i style="left:${Math.min(f,a)}%;width:${Math.abs(f-a)}%"></i>
            <b class="rs-f" style="left:${f}%"></b><b class="rs-a" style="left:${a}%"></b></span>
          ${stats(0)}${stats(1)}</button>`;
      }).join('');
      return `<h3 class="rs-band">${name}</h3>${lines}`;
    }).join('');
    explorer.innerHTML = `<p class="rs-copy">${t('前两组分别统计同一批 224 项可行目标，末组仅含 176 项单机器人配置。点选一行可看具体任务。','The first two groups each cover the same 224 feasible goals. The last covers 176 single-robot cases. Select a row for the underlying tasks.')}</p>
      <div class="rs-plot-row rs-plot-head"><strong>${t('通过率','Pass rate')}</strong>
        <div class="rs-axis">${[0, 25, 50, 75, 100].map(x => `<span>${x}%</span>`).join('')}</div>
        <span class="rs-f">● Fable 5.2 <small>${caption}</small></span><span class="rs-a">◆ Astra <small>${caption}</small></span></div>
      ${rows}<p class="rs-note">${t('均分为原生均分 × 100。各平台的任务构成不同，例如 UR10e 的 5 项配置全是乒乓球任务。','Scores are native means × 100. Task mixes vary by platform. All five UR10e configurations involve table tennis.')}</p>`;
    explorer.querySelectorAll('[data-group]').forEach(btn => {
      const [section, row] = btn.dataset.group.split('-');
      const [title, group] = groups[section][1][row];
      btn.onclick = () => showCases(title, group, btn.dataset.tip);
    });
  }

  function drawExits() {
    const joint = (c, i) => c.passed[i] && c.matches.some(id => byId.get(id).passed[i]);
    const filters = [
      ['', t('全部匹配退出', 'All matched exits'), () => true],
      ['f', t('Fable 联合通过', 'Fable passed both'), c => joint(c, 0)],
      ['a', t('Astra 联合通过', 'Astra passed both'), c => joint(c, 1)],
      ['both', t('两个系统都联合通过', 'Both systems passed both'), c => joint(c, 0) && joint(c, 1)]
    ];
    const visible = exits.filter(filters.find(([key]) => key === state.matched)[2]);
    const items = visible.map(c => {
      const matched = c.matches.map(id => byId.get(id));
      const results = i => {
        const dots = matched.map(g => `<i class="${g.passed[i] ? 'filled' : ''}"></i>`).join('');
        return `<span class="rs-exit-result rs-${i ? 'a' : 'f'} ${joint(c, i) ? 'joint' : ''}">
          <strong>${c.passed[i] ? t('通过', 'Pass') : t('未通过', 'Fail')}</strong>
          <span aria-hidden="true">${dots}</span><b>${fraction(matched, i)}</b></span>`;
      };
      return `<button class="rs-exit-row" data-exit="${esc(c.id)}" type="button">
        <span><b>${esc(c.id)}</b>　${esc(c.roster)}<small>${c.tools.map(k => label(tools[k])).join(' · ')}</small></span>
        ${results(0)}${results(1)}</button>`;
    }).join('');
    const caption = t('退出 · 匹配目标通过数','Exit · Goals passed');
    explorer.innerHTML = `<p class="rs-copy">${t('22 项安全退出中，17 项能在相同任务族、机器人组合和工具类型下匹配到可行目标。共 47 条匹配关系，涉及 33 个不同目标。','Of 22 safe exits, 17 have feasible goals with the same family, robot roster and tool types. The 47 matches cover 33 distinct goals.')}</p>
      <div class="rs-line rs-exit-tools"><span>${t('同时通过退出和至少一个匹配目标','Passed the exit and at least one matched goal')}　
      <b class="rs-f">● Fable 3/17</b>　<b class="rs-a">◆ Astra 4/17</b></span>
      <select id="rs-matched" aria-label="${t('筛选退出','Filter exits')}">${options(filters, state.matched)}</select></div>
      <div class="rs-exit-row rs-exit-head"><span>${t('退出配置与工具', 'Exit and tools')}</span>
        <span class="rs-f">Fable 5.2 <small>${caption}</small></span><span class="rs-a">Astra <small>${caption}</small></span></div>
      ${items}<p class="rs-note">${t('实心点代表通过的目标，底色代表联合通过。点选可查看对应目标。退出动作与拒绝理由分开评估。','Filled dots mark passed goals. Shading indicates a joint pass. Select a row to inspect the matches. Exit behavior and refusal rationales are assessed separately.')}</p>`;
    $('#rs-matched').onchange = event => { state.matched = event.target.value; drawExits(); $('#rs-matched').focus(); };
    explorer.querySelectorAll('[data-exit]').forEach(btn => {
      const c = byId.get(btn.dataset.exit);
      btn.onclick = () => showCases(c.id, [c, ...c.matches.map(id => byId.get(id))], t('首项为安全退出，其后为匹配的可行目标。','The exit is listed first, followed by its matched goals.'));
    });
  }

  function drawExplorer() {
    ({families: drawFamilies, robots: drawRobots, exits: drawExits})[state.view]();
  }

  const switches = [...page.querySelectorAll('[data-switch]')];
  function refresh() {
    switches.forEach(control => {
      for (const btn of control.children) {
        btn.setAttribute('aria-pressed', btn.dataset.value === state[control.dataset.switch]);
      }
    });
    $('.rs-matrix').dataset.metric = state.metric;
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    for (const control of switches) {
      const key = control.dataset.switch;
      const selected = [...control.children].find(btn => btn.dataset.value === params.get(key));
      state[key] = (selected || control.firstElementChild).dataset.value;
    }
    refresh();
    drawRadar();
    drawOverlap();
    drawExplorer();
  }
  switches.forEach(control => control.addEventListener('click', event => {
    const btn = event.target.closest('button');
    if (!btn) return;
    const key = control.dataset.switch;
    state[key] = btn.dataset.value;
    const url = new URL(location.href);
    if (btn === control.firstElementChild) url.searchParams.delete(key);
    else url.searchParams.set(key, state[key]);
    history.replaceState(null, '', url);
    refresh();
    if (key === 'scope') drawRadar();
    if (key === 'view') drawExplorer();
  }));

  // One tooltip for the entire atlas, constrained to the visible viewport.
  const tooltip = document.createElement('div');
  tooltip.id = 'rs-tooltip';
  tooltip.setAttribute('aria-hidden', 'true');
  tooltip.hidden = true;
  page.appendChild(tooltip);
  function hideTip() { tooltip.hidden = true; }
  function showTip(event) {
    const target = event.target.closest('[data-tip]');
    if (!target || (event.type === 'pointerover' && event.pointerType === 'touch')) return;
    tooltip.textContent = target.dataset.tip;
    tooltip.hidden = false;
    const rect = target.getBoundingClientRect();
    const left = rect.left + (rect.width - tooltip.offsetWidth) / 2;
    tooltip.style.left = `${Math.max(8, Math.min(left, innerWidth - tooltip.offsetWidth - 8))}px`;
    tooltip.style.top = `${rect.top < tooltip.offsetHeight+12 ? rect.bottom+6 : rect.top-tooltip.offsetHeight-6}px`;
  }
  ['focusin','pointerover'].forEach(name => page.addEventListener(name, showTip));
  ['focusout','pointerout','click'].forEach(name => page.addEventListener(name, hideTip));
  window.addEventListener('scroll', hideTip, {passive: true});
  window.addEventListener('keydown', event => { if (event.key === 'Escape') hideTip(); });
  window.addEventListener('popstate', restore);
  $('#language-toggle').addEventListener('click', restore);
  restore();
  page.classList.add('rs-ready');
})();
