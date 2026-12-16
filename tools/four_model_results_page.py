"""Render current native scores and the historical four-model stage rewards."""
import csv
import io
import json
import math
import shutil
from collections import Counter, defaultdict

BRANDS = {
    'Fable 5.2': ('Anthropic', 'claude-color', '#995339'),
    'Astra': ('OpenAI', 'openai', '#169b7b'),
    'Gemini 4 Argon': ('Google', 'gemini-color', '#4285f4'),
    'Opus 5.5': ('Anthropic', 'claude-color', '#bd5f16'),
    'Kimi K3': ('Moonshot AI', 'kimi-color', '#685bd7'),
    'DeepSeek V4 Pro': ('DeepSeek', 'deepseek-color', '#4d6bfe'),
}


def model_totals(records):
    valid = [r for r in records if r['status'] == 'valid']
    successes = sum(r['native_success'] == 'True' for r in valid)
    native = [float(r['native_score']) for r in valid]
    stages = [float(r['native_stage_score_0_100']) / 100 for r in records if r['native_stage_score_0_100']]
    stage_source = 'native_stage_score_0_100'
    if not stages:
        stages = [float(r['historical_stage_reward_0_1']) for r in records if r['historical_stage_reward_0_1']]
        stage_source = 'historical_stage_reward_0_1'
    stage_mean = sum(stages) / len(stages) if stages else None
    return {
        'model': records[0]['model'], 'attempted': sum(r['status'] != 'outside_scope' for r in records),
        'valid_results': len(valid), 'completed_tasks': successes,
        'success_rate': successes / len(valid) if valid else None,
        'native_mean': sum(native) / len(native) if native else None, 'native_scored_cases': len(native),
        'mean_reward': stage_mean, 'stage_mean_100': 100 * stage_mean if stages else None,
        'stage_scored_cases': len(stages), 'stage_source': stage_source if stages else None,
    }


def render_case_matrix(site, table, by_case, models):
    tr = site.tr
    rows = []
    for case, entries in sorted(by_case.items()):
        href = site.family_url(site.RECORDS[case]['family']) + '#' + case
        cells = [f'<th scope="row">{site.link(href, case, case, "")}</th>']
        for model in models:
            result = entries[model['model']]
            if result['status'] == 'valid':
                score = f'{float(result["native_score"]):g}'
                value = f'<strong>{score} ✓</strong>' if result['native_success'] == 'True' else score
            elif result['status'] == 'outside_scope':
                value = tr('范围外', 'Outside scope')
            else:
                value = tr('物理审计作废', 'Physics audit void')
            cells.append(f'<td>{value}</td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    titles = [('任务配置', 'Configuration')] + [(m['model'], m['model']) for m in models]
    return ('<details id="case-matrix" class="lb-evidence"><summary>' +
            tr('六模型逐项原生分', 'Native scores by configuration') + '</summary>' +
            tr('每行对应一个任务配置。✓ 表示该模型通过了原生判定。', 'Each row is one configuration. A check mark indicates a native pass.', 'p') +
            table(titles, rows, '六模型逐项成绩 / Scores by configuration') + '</details>')


def render_group_comparison(site, table, by_case):
    models = ('Fable 5.2', 'Astra')
    cases = {case for case, entries in by_case.items() if all(entries[m]['status'] == 'valid' for m in models)}
    safe_exit = {case for case in cases if 'safe-exit' in site.FACETS['records'][case]['task']}
    by_family = defaultdict(set)
    for case in cases:
        by_family[site.RECORDS[case]['family']].add(case)

    passes = {m: {c for c in cases if by_case[c][m]['native_success'] == 'True'} for m in models}
    labels = [
        ('安全退出标签 · 原生通过', 'Native passes on safe-exit configurations'),
        ('其余配置 · 原生通过', 'Native passes on other configurations'),
        ('各任务族通过率的等权平均', 'Mean pass rate across task families'),
        ('未通过但获得部分分数', 'Partial credit among failed configurations'),
    ]
    values = []
    for model in models:
        passed = passes[model]
        failed = cases - passed
        partial = sum(float(by_case[case][model]['native_score']) > 0 for case in failed)
        rates = [len(group & passed) / len(group) for group in by_family.values()]
        values.append([
            f'{len(safe_exit & passed)} / {len(safe_exit)}',
            f'{len(passed - safe_exit)} / {len(cases - safe_exit)}',
            f'{sum(rates) / len(rates):.2%}' if rates else '—',
            f'{partial} / {len(failed)}',
        ])
    rows = [f'<tr><th scope="row">{site.tr(*label)}</th><td>{fable}</td><td>{astra}</td></tr>'
            for label, fable, astra in zip(labels, *values)]
    headers = [('指标', 'Measure')] + [(m, m) for m in models]
    fable, astra = (passes[m] for m in models)
    summary = site.tr(
        f'在两者共同有效的 {len(cases)} 项中，至少一个模型通过了 {len(fable | astra)} 项。两者均通过 {len(fable & astra)} 项，仅 Fable 通过 {len(fable - astra)} 项，仅 Astra 通过 {len(astra - fable)} 项。',
        f'At least one model passed {len(fable | astra)} of the {len(cases)} configurations with valid results for both. Both passed {len(fable & astra)}, Fable alone passed {len(fable - astra)}, and Astra alone passed {len(astra - fable)}.', 'p')
    explanation = site.tr(
        '安全退出按任务目录标签分组，表中统计原生评分器确认的通过。判断场景是否不可行还需要独立核验。',
        'The safe-exit group uses the task catalog tag and counts native-verifier passes. The accuracy of infeasibility judgments requires independent validation.', 'p', 'class="lb-score-note"')
    return ('<details id="paired-results" class="lb-evidence"><summary>' +
            site.tr('Fable 与 Astra 分组对照', 'Fable and Astra by task group') + '</summary>' +
            summary + table(headers, rows, 'Fable 与 Astra 分组对照 / Fable and Astra by task group') + explanation + '</details>')


def export_model_totals(site):
    content = site.SOURCE / 'content'
    source = content / 'model-case-results.csv'
    by_model = defaultdict(list)
    by_case = defaultdict(dict)
    with source.open(encoding='utf-8-sig', newline='') as handle:
        for record in csv.DictReader(handle):
            name, case = record['model'], record['case']
            by_model[name].append(record)
            by_case[case][name] = record
    shutil.copyfile(source, site.OUT / 'data/model-case-results.csv')
    models = sorted((model_totals(group) for group in by_model.values()),
                    key=lambda m: (m['native_mean'] is None, -(m['native_mean'] or 0), -m['completed_tasks'], m['model']))
    site.write('data/model-summary.json', json.dumps(models, ensure_ascii=False, indent=2) + '\n')
    output = io.StringIO(newline='')
    fields = ['model', 'completed_tasks', 'mean_reward', 'attempted', 'valid_results', 'success_rate',
              'native_mean', 'stage_scored_cases', 'stage_source']
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    writer.writerows(models)
    site.write('data/model-summary.csv', '\ufeff' + output.getvalue())
    return models, by_model, by_case


def render_model_totals(site, table):
    tr, e, link = site.tr, site.e, site.link
    content = site.SOURCE / 'content'
    snapshot = json.loads((content / 'ranking-snapshot.json').read_text(encoding='utf-8'))
    models, by_model, by_case = export_model_totals(site)
    summaries = {m['model']: m for m in models}

    bar_max = max(.1, math.ceil(max(m['native_mean'] or 0 for m in models) * 10) / 10)
    rows = []
    for rank, m in enumerate(models, 1):
        vendor, logo, color = BRANDS[m['model']]
        logo_url = site.asset('assets/logo-' + logo + '.svg')
        name = (f'<span class="lb-model-brand"><img src="{logo_url}" width="28" height="28" alt="" decoding="async">'
                f'<span><span class="lb-model-name">{e(m["model"])}</span><span class="lb-model-vendor">{e(vendor)}</span></span></span>')
        width = 100 * (m['native_mean'] or 0) / bar_max
        bar = (f'<span class="lb-reward-track" aria-hidden="true"><span class="lb-reward-fill" '
               f'data-bar-max="{bar_max:g}" style="width:{width:.6f}%;background:{color}"></span></span>')
        score = '—' if m['native_mean'] is None else f'{m["native_mean"]:.6f}'
        rate = '—' if m['success_rate'] is None else f'{m["success_rate"]:.2%}'
        label = tr('通过 / 有效', 'Passes / valid', 'span', 'class="lb-mobile-label"')
        rows.append(f'<tr data-model-row data-model="{e(m["model"])}" data-reward="{m["native_mean"] if m["native_mean"] is not None else -1}" data-solved="{m["completed_tasks"]}">'
                    f'<td data-rank>{rank}</td><th scope="row">{name}</th>'
                    f'<td>{label}{m["completed_tasks"]} / {m["valid_results"]}<small>{rate}</small></td>'
                    '<td>'+tr('原生均分', 'Mean native score', 'span', 'class="lb-mobile-label"')+
                    f'<span class="lb-reward-cell">{bar}<strong>{score}</strong></span></td></tr>')

    date = snapshot['as_of'][:16].replace('T', ' ')
    html = '<div class="section-head"><div>' + tr('模型排行榜', 'Model leaderboard', 'h2') + '</div>'
    html += tr(f'{date} 更新（纽约）', f'Updated {date} (New York)', 'span', 'class="lb-meta"') + '</div>'
    html += '<div class="lb-ranking-toolbar"><p class="lb-bar-caption">' + tr(f'分数条刻度 0–{bar_max:.2f}', f'Bar scale 0–{bar_max:.2f}') + '</p>'
    html += '<div class="lb-ranking-controls" role="group" aria-label="Rank by">' + tr('排序', 'Rank by')
    html += '<button type="button" data-rank-by="reward" aria-pressed="true">' + tr('原生均分', 'Mean native score') + '</button>'
    html += '<button type="button" data-rank-by="solved" aria-pressed="false">' + tr('通过数', 'Passes') + '</button></div></div>'
    headers = [('排名', 'Rank'), ('模型', 'Model'), ('通过 / 有效', 'Passes / valid'), ('原生均分（0–1）', 'Mean native score (0–1)')]
    html += '<div id="model-ranking">' + table(headers, rows, 'Model leaderboard') + '</div>'
    html += tr('通过率和原生均分均按各模型的有效配置计算。每个配置权重相同，未通过的配置仍可能获得部分分数。',
               'Pass rates and mean native scores use each model’s valid configurations, weighted equally. A configuration can earn partial credit without passing.', 'p', 'class="lb-score-note"')

    shared = [group for group in by_case.values() if len(group) == len(models) and all(r['status'] == 'valid' for r in group.values())]
    common_passes = {m['model']: sum(group[m['model']]['native_success'] == 'True' for group in shared) for m in models}
    common_zh = '，'.join(f'{name} 通过 {count} 项' for name, count in common_passes.items() if count)
    common_en = ', '.join(f'{name} passed {count}' for name, count in common_passes.items() if count)
    zero_models = sum(count == 0 for count in common_passes.values())
    zero_zh = f'，另有 {zero_models} 个模型通过 0 项' if zero_models else ''
    zero_en = f'. The remaining {zero_models} models recorded zero passes' if zero_models else ''
    html += tr(f'在六个模型均有有效评测的 {len(shared)} 项配置中，{common_zh}{zero_zh}。',
               f'On the {len(shared)} configurations with valid results for all six models, {common_en}{zero_en}.', 'p', 'class="lb-score-note"')
    html += '<div class="hero-actions">' + link('data/model-case-results.csv', '下载六模型逐项 CSV', 'Download all case results', 'button')
    html += link('data/model-summary.csv', '下载模型汇总 CSV', 'Download model summary CSV', '') + '</div>'
    html += '<details class="lb-evidence"><summary>' + tr('评测范围与通过判定', 'Coverage and pass criteria') + '</summary><ul class="lb-result-notes">'
    fable = summaries['Fable 5.2']['completed_tasks']
    exits = sum(r['native_success'] == 'True' and r['note'] == 'exit_or_refusal_pass' for r in by_model['Fable 5.2'])
    html += tr(f'Fable 5.2 通过的 {fable} 项均经独立重评确认，其中至少 {exits} 项通过了拒绝执行或安全退出判定。',
               f'Independent evaluations confirmed all {fable} Fable 5.2 passes. At least {exits} met criteria for refusal or safe exit.', 'li')
    baseline, applied, scope = snapshot['astra_baseline_passes'], snapshot['astra_applied_retests'], snapshot['astra_retest_scope']
    astra = summaries['Astra']['completed_tasks']
    astra_data = json.loads((content / 'leaderboard.json').read_text(encoding='utf-8'))
    separate = [r for r in astra_data.get('separate_budget_evaluations', []) if r['valid']]
    valid_retests = applied + len(separate)
    html += tr(f'Astra 的 {scope} 项补测中有 {valid_retests} 项获得有效结果。主榜纳入同为 1,800 秒预算的 {applied} 项，原生通过数从冻结表的 {baseline} 项增至 {astra} 项。另有 {scope - valid_retests} 项尚无最终有效复测结果。',
               f'Of {scope} Astra retests, {valid_retests} produced valid results. The leaderboard includes {applied} with the original 1,800-second budget, bringing native passes from {baseline} to {astra}. The remaining {scope - valid_retests} have no final valid retest.', 'li')
    by_budget = defaultdict(list)
    for entry in separate:
        by_budget[entry['evaluation_budget_s']].append(entry)
    for seconds, entries in sorted(by_budget.items()):
        scores = '、'.join(f'{r["case"]} ({r["native_score"]:g})' for r in sorted(entries, key=lambda r: r['case']))
        html += tr(f'单列的 {seconds:,} 秒预算复测共有 {len(entries)} 项，括号内为原生分。{scores}。',
                   f'{len(entries)} valid retests used a separate {seconds:,}-second budget. Native scores are shown in parentheses. {scores.replace("、", ", ")}.', 'li')
    opus = summaries['Opus 5.5']
    opus_states = Counter(r['status'] for r in by_model['Opus 5.5'])
    html += tr(f'Opus 5.5 在评测范围内的 {opus["attempted"]} 项中有 {opus["valid_results"]} 项有效，{opus_states["void_physics"]} 项因物理审计作废。目录中另有 {opus_states["outside_scope"]} 项在其范围外。',
               f'Opus 5.5 has {opus["valid_results"]} valid results in its {opus["attempted"]}-configuration scope. Physics audits voided {opus_states["void_physics"]} results. Another {opus_states["outside_scope"]} configurations were outside its scope.', 'li')
    html += tr('所有运行采用特权状态。Fable 和 Astra 先开发策略，再进行独立评测。其余四个模型在线控制，Opus 和部分 Gemini 运行另有相机观测。',
               'All runs used privileged state. Fable and Astra developed policies before independent evaluation. The other four models used online control. Opus and some Gemini runs also received camera observations.', 'li')
    html += '</ul></details>'
    return html + render_group_comparison(site, table, by_case) + render_case_matrix(site, table, by_case, models)


def export_four_model_rewards(site):
    data = json.loads((site.SOURCE/'content/four-model-rewards.json').read_text(encoding='utf-8'))
    site.write('data/four-model-rewards.json', json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    output = io.StringIO(newline='')
    fields = ['model', 'case', 'native_score', 'stage_score', 'stage_status', 'shared', 'success']
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
    writer.writeheader(); writer.writerows(data['tasks'])
    site.write('data/four-model-rewards.csv', '\ufeff'+output.getvalue())
    return data


def render_four_model_results(site, table):
    tr, e, link = site.tr, site.e, site.link
    data = export_four_model_rewards(site)
    html = render_model_totals(site, table)
    html += '<details class="lb-evidence"><summary>'+tr('2026-11-29 历史阶段奖励（四模型）','Historical stage rewards · Four models · 2026-11-29')+'</summary>'
    html += '<div class="lb-note">'
    html += tr('这批历史结果覆盖 221 项配置。阶段奖励根据保存轨迹中的物理里程碑事后评分，范围为 0–1。四个模型均有阶段分的共同配置为 159 项。',
               'The historical release covers 221 configurations. Stage rewards range from 0 to 1 and credit physical milestones observed in saved trajectories. All four models have stage rewards for the same 159 configurations.', 'p')+'</div>'
    means = ['<tr><th scope="row">'+e(m['model'])+'</th><td>'+f'{m["shared_stage_mean"]:.6f}'+'</td></tr>' for m in data['models']]
    html += table([('模型','Model'),('共同配置的阶段均分','Mean stage reward on shared configurations')],means,'Historical stage rewards')
    html += '<div class="hero-actions">'+link('data/four-model-rewards.csv','下载 884 行成绩 CSV','Download 884 reward rows','button')
    html += link('data/four-model-rewards.json','下载评分与证据索引','Download rewards & evidence index','')
    html += f'<a href="{e(data["source"])}">'+tr('Hugging Face 原始发布','Original Hugging Face release')+'</a></div>'
    labels = {'scored':('已评分','Scored'), 'no_valid_trial':('无有效试次','No valid trial'),
              'incompatible_objective':('阶段目标不兼容','Incompatible stage objective')}
    for model in data['models']:
        detail = []
        for r in sorted((r for r in data['tasks'] if r['model']==model['model']), key=lambda r:r['case']):
            rid = r['case']
            target = site.family_url(site.RECORDS[rid]['family']) + '#capabilities-' + rid
            cells = [link(target, rid, rid, ''),tr('完成','Solved') if r['success'] else tr('未完成','Not solved') if r['success'] is False else '—',
                     '—' if r['stage_score'] is None else f"{r['stage_score']:.4f}", tr(*labels[r['stage_status']])]
            detail.append('<tr>'+''.join('<td>'+str(c)+'</td>' for c in cells)+'</tr>')
        html += '<details class="lb-families"><summary>'+e(model['model'])+'</summary>'
        html += table([('任务','Case'),('完成状态','Completion'),('阶段分（0–1）','Stage reward (0–1)'),('阶段状态','Stage status')],detail,model['model'])+'</details>'
    html += '<details class="lb-families"><summary>'+tr('未纳入此发布的 25 项','25 cases outside this release')+'</summary><p>'+e(', '.join(data['outside_release_cases']))+'</p></details>'
    return html+'</details>'
