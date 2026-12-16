"""Render the bilingual paper figures with a static score table and public CSV."""
import csv
import io
import json
import shutil
from statistics import mean

from benchmark_data import benchmark_data
from four_model_results_page import BRANDS


CATEGORIES = {
    'access': ('取物与通路', 'Access'),
    'transport': ('搬运', 'Transport'),
    'contact': ('精细操作', 'Contact'),
    'deformable': ('柔性物体', 'Deformable'),
    'planning': ('多步规划', 'Planning'),
    'dynamic': ('动态响应', 'Dynamic'),
}
FIGURES = {
    'roboscope-main-table': ('五套系统的原生均分', 'Native scores for five systems'),
    'roboscope-evidence': ('六类任务与通过重叠', 'Pass rates and overlap'),
    'figure8': ('任务族明细', 'Outcomes by family'),
    'roboscope-goals': ('难度与机器人', 'Difficulty and robots'),
    'roboscope-exits': ('退出与匹配目标', 'Exits and matched goals'),
    'figure6': ('可行性判断与退出案例', 'Feasibility and exit judgments'),
    'figure7': ('工具使用、恢复与拒绝案例', 'Tool use, recovery and refusal'),
}


def export_data(site, data):
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(['case', 'family', 'category', 'objective', 'roster', 'highest_difficulty',
                     'tool_selection', 'tools', 'matched_goals', *data['models'],
                     *(name + '_pass' for name in data['models'])])
    for case in data['cases']:
        writer.writerow([case['id'], case['family'], case['category'], 'exit' if case['exit'] else 'goal',
                         case['roster'], case['level'], int(case['toolSelection']), '|'.join(case['tools']),
                         '|'.join(case['matches']), *case['scores'], *map(int, case['passed'])])
    target = site.OUT / 'data/roboscope-results.csv'
    target.write_bytes(out.getvalue().encode('utf-8-sig'))
    (site.OUT / 'figures').mkdir(exist_ok=True)
    for key in FIGURES:
        path = site.SOURCE / f'figures/{key}.pdf'
        shutil.copyfile(path, site.OUT / 'figures' / path.name)


def main_table(site, data):
    tr = site.tr
    cases = data['cases']
    groups = [('全部', 'All', cases),
              ('可行目标', 'Goals', [c for c in cases if not c['exit']]),
              ('安全退出', 'Exits', [c for c in cases if c['exit']])]
    for key, labels in CATEGORIES.items():
        groups.append((*labels, [c for c in cases if c['category'] == key]))
    head = ''.join(f'<th scope="col">{tr(zh, en)}<small>n = {len(group)}</small></th>'
                   for zh, en, group in groups)
    scores = [[mean(c['scores'][i] for c in group) * 100 for i in range(5)] for _, _, group in groups]
    rates = [[mean(c['passed'][i] for c in group) * 100 for i in range(5)] for _, _, group in groups]

    def number(col, i):
        def value(kind, values, unit):
            v = values[i] if i is not None else mean(values)
            intensity = (v / max(values) if max(values) else 0) if i is not None else 0
            text = f'{v:.2f}{unit}'
            if intensity == 1:
                text = f'<b>{text}</b>'
            return f'<span class="rs-{kind}" style="--heat:{intensity:.3f}">{text}</span>'
        return value('score', scores[col], '') + value('rate', rates[col], '%')

    rows = []
    for i, model in enumerate(data['models']):
        logo = site.asset('assets/logo-' + BRANDS[model][1] + '.svg')
        cells = ''.join(f'<td>{number(j, i)}</td>' for j in range(len(groups)))
        rows.append(f'<tr><th scope="row"><img alt="" width="18" height="18" src="{logo}">{model}</th>{cells}</tr>')
    avg = ''.join(f'<td>{number(j, None)}</td>' for j in range(len(groups)))
    return f'''<div class="rs-table-scroll" role="region" tabindex="0" aria-label="系统对比 / System comparison">
        <table class="rs-matrix" data-metric="score"><thead><tr><th scope="col">{tr('系统','System')}</th>{head}</tr></thead>
        <tbody>{''.join(rows)}</tbody><tfoot><tr><th scope="row">{tr('系统平均','Mean')}</th>{avg}</tr></tfoot></table></div>'''


def render_benchmark(site):
    tr = site.tr
    data = benchmark_data(site)
    export_data(site, data)
    data['categories'] = CATEGORIES
    data['families'] = {k: [f['title_zh'], f['title_en']] for k, f in site.FAMILIES.items() if site.COUNTS[k]}
    data['tools'] = {k: [v['label_zh'], v['label_en']] for k, v in site.FACETS['dimensions']['tools']['values'].items()}
    for case in data['cases']:
        rid = case['id']
        task = site.TASKS[rid]
        case['title'] = [task['title_zh'], task['title_en']]
        case['url'] = site.local(site.family_url(case['family']) + '#' + rid)
        case['poster'] = site.local(site.PLAYBACK[rid]['poster_path'])
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')

    def switch(name, options):
        return '<div class="rs-switch" data-switch="' + name + '">' + ''.join(
            f'<button type="button" data-value="{key}" aria-pressed="{str(i == 0).lower()}">{tr(zh, en)}</button>'
            for i, (key, zh, en) in enumerate(options)) + '</div>'

    def pdf(key):
        return (f'<a href="{site.local("figures/" + key + ".pdf")}" target="_blank" rel="noopener">'
                f'{tr(*FIGURES[key])}<small>PDF ↗</small></a>')

    assets = f'''<link rel="stylesheet" href="{site.asset("assets/results.css")}">
        <script defer src="{site.asset("assets/results.js")}"></script>'''
    title = ('RoboScopeBench 实验结果', 'RoboScopeBench results')
    header = f'''<header class="rs-intro">
        <div><p class="eyebrow">{tr('5 套系统　/　29 个任务族　/　246 项配置','5 systems　/　29 families　/　246 configurations')}</p>
        {tr(*title,'h1')}</div>
        <div class="rs-downloads"><a href="#figures">{tr('论文图表','Paper figures')} ↓</a>
        <a download href="{site.local('data/roboscope-results.csv')}"><svg aria-hidden="true" viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M10 2v10m-4-4 4 4 4-4M3 12v5h14v-5"/></svg>{tr('下载 CSV','Download CSV')}</a></div>
        </header>
        {tr('Fable 5.2 通过了 63 项配置，Astra 通过了 27 项。两者各通过 12 项安全退出，其中 8 项重合。36 项的差距全部来自可行目标。',
            'Fable 5.2 passed 63 configurations and Astra passed 27. Each passed 12 safe exits, with eight in common. Feasible goals accounted for the entire 36-pass gap.',
            'p','class="rs-lead"')}'''
    overview = f'''<section id="overview" class="rs-overview rs-interactive">
        <div class="rs-radar-panel">
            <div class="rs-line">{tr('六类任务通过率 (%)','Pass rate by category (%)','h2')}
            {switch('scope',[('all','全部','All'),('goals','可行目标','Goals'),('exits','安全退出','Exits')])}</div>
            <div class="rs-legend"><b class="rs-f">●　Fable 5.2</b><b class="rs-a">◆　Astra</b></div>
            <div id="rs-radar"></div><div id="rs-readout" aria-live="polite"></div>
        </div>
        <div class="rs-overlap-panel">
            {tr('两套系统的通过重叠','Where did passes overlap?','h2')}
            <div id="rs-key" class="rs-legend"></div><div id="rs-criteria"></div>
            {tr('点击类别或机器人查看明细。三行分别统计配置、任务族和退出，不能相加。','Select a category or robot for details. The rows count configurations, families and exits separately.','p','class="rs-hint"')}
        </div></section>'''
    matrix = f'''<section class="rs-block" id="scores">
        <div class="rs-line">{tr('五套系统的表现','System comparison','h2')}
        {switch('metric',[('score','原生均分 × 100','Mean score × 100'),('rate','通过率','Pass rate')])}</div>
        {tr('均分包含部分得分，通过率只统计通过的配置。每列颜色越深，数值越高。','Means include partial credit. Pass rates count only native passes. Darker cells mark higher values within each column.','p','class="rs-copy"')}
        {main_table(site,data)}
        <p class="rs-note">{tr('每套系统的每个配置只计一次。各系统的观测信息、预算和重试规则有差异。Opus 5.5 只覆盖部分配置，详见','Each system contributes one outcome per configuration. Observations, budgets and retry rules varied. For partial results from Opus 5.5, see the ')}{site.link('leaderboard.html','六系统排行榜','six-system leaderboard','')}{tr('。','.')}</p></section>'''
    explore = f'''<section class="rs-block rs-interactive" id="explore">
        <div class="rs-line">{tr('逐项查看结果','Explore the configurations','h2')}
        {switch('view',[('families','任务族','Families'),('robots','难度与机器人','Difficulty & robots'),('exits','匹配退出','Matched exits')])}</div>
        <div id="rs-explorer"></div></section>'''
    sources = f'''<section class="rs-block" id="figures">
        {tr('论文原图','Paper figures','h2')}
        <div class="rs-files">{''.join(map(pdf, list(FIGURES)[:5]))}</div>
        {tr('补充案例','Case studies','h3')}
        {tr('安全退出和拒绝理由分开评估。可行性图的局部审查采用 12 月 6 日的快照，恢复案例来自独立的开发运行。','Physical exits and refusal rationales were evaluated separately. The feasibility audit uses a December 6 snapshot. The recovery example comes from a separate development run.','p','class="rs-copy"')}
        <div class="rs-files">{pdf('figure6')}{pdf('figure7')}</div></section>'''
    dialog = f'''<dialog id="rs-detail" aria-labelledby="rs-detail-title"><header><h2 id="rs-detail-title"></h2>
        <form method="dialog"><button autofocus aria-label="关闭 / Close">×</button></form></header>
        <div id="rs-detail-body"></div></dialog>'''
    body = f'''{assets}<div class="rs-page wrap">{header}{overview}{matrix}{explore}{sources}{dialog}
        <script type="application/json" id="rs-data">{payload}</script></div>'''
    site.page('results.html', *title, 'RoboScopeBench 五套系统在 246 项机器人配置上的得分、通过率与交互图表。', body, active='results')
