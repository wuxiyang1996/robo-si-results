"""Render the complete Astra result inventory with explicit score denominators."""
import csv
import io
import json
from collections import Counter
from four_model_results_page import render_four_model_results

STATUS={
    'verified_success':('确认成功','Verified success'),
    'valid_unsuccessful':('有效评分 · 未成功','Valid score · unsuccessful'),
    'invalid_evaluation':('评测无效 · 待重评','Invalid evaluation · awaiting regrade'),
    'no_submission':('缺少提交 · 待补跑','No submission · awaiting retry'),
    'no_valid_evaluation':('无有效评分 · 待补跑','No valid score · awaiting retry'),
}


def export_astra_results(site):
    data=json.loads((site.SOURCE/'content/leaderboard.json').read_text(encoding='utf-8'))
    tasks,s=data['tasks'],data['summary']
    assert len(tasks)==len({t['case'] for t in tasks})==246
    assert {t['case'] for t in tasks}==set(site.RECORDS)
    assert dict(Counter(t['status'] for t in tasks))==s['case_status_counts']
    site.write('data/leaderboard.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    fields=['case','family','status','valid','success','native_score','stage_score','campaign','effort','regrade','snapshot','attempts','standard_ready','privileged_ready']
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(tasks)
    site.write('data/leaderboard-tasks.csv','\ufeff'+output.getvalue())
    for task in tasks:
        if task['evidence']:
            path = 'data/leaderboard-evidence/' + task['case'] + '.json'
            site.write(path, json.dumps(task['evidence'], ensure_ascii=False, indent=2) + '\n')
    return tasks


def render_leaderboard(site):
    """Historical renderer, kept for reproducing the earlier site offline."""
    tr,e,link=site.tr,site.e,site.link
    tasks = export_astra_results(site)

    def table(headers,rows,name):
        return f'<div class="lb-table-scroll" role="region" aria-label="{e(name)}" tabindex="0"><table class="lb-table"><thead><tr>'+''.join('<th scope="col">'+tr(*h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
    def td(value):return '<td>'+str(value)+'</td>'
    def number(value):return '—' if value is None else f'{value:g}'
    def section(content,attr=''):
        return '<section class="section lb-section" '+attr+'><div class="wrap">'+content+'</div></section>'

    hero='<section class="page-hero"><div class="wrap"><p class="eyebrow">RESULTS &amp; LEADERBOARD</p>'
    hero+=tr('Robo-SI 排行榜','Robo-SI leaderboard','h1')
    hero+=tr('六个模型在 29 个任务族、246 项配置上的原生评测结果。','Native evaluation results for six models across 29 task families and 246 configurations.','p','class="lead"')
    hero+='<div class="hero-actions">'+link('results.html','论文结果与交互图表（5 套系统）','Interactive paper results (5 systems)')+link('tasks/search.html','按能力等级查找任务','Browse tasks by capability level')+'</div>'
    hero+='</div></section>'

    counts=Counter(t['status'] for t in tasks)
    options='<option value="" data-zh="全部状态" data-en="All statuses">全部状态</option>'
    options+=''.join(f'<option value="{state}" data-zh="{e(zh)} ({counts[state]})" data-en="{e(en)} ({counts[state]})">{e(zh)} ({counts[state]})</option>' for state,(zh,en) in STATUS.items() if counts[state])
    family_options='<option value="" data-zh="全部任务族" data-en="All families">全部任务族</option>'+''.join('<option>'+e(f)+'</option>' for f in sorted({t['family'] for t in tasks}))
    filters='<div class="lb-filters"><div><label for="lb-search">'+tr('搜索任务','Search tasks')+'</label><input id="lb-search" type="search" data-placeholder-zh="任务 ID 或任务名称" data-placeholder-en="Task ID or title" placeholder="任务 ID 或任务名称"></div>'
    filters+='<div><label for="lb-family">'+tr('任务族','Family')+'</label><select id="lb-family">'+family_options+'</select></div><div><label for="lb-status">'+tr('结果状态','Result status')+'</label><select id="lb-status">'+options+'</select></div><button id="lb-clear" type="button">'+tr('清除筛选','Clear filters')+'</button></div>'
    rows=[]
    for task in tasks:
        rid=task['case'];copy=site.TASKS[rid]
        tone='success' if task['success'] else 'scored' if task['valid'] else 'missing'
        status=f'<span class="lb-status lb-{tone}">'+tr(*STATUS[task['status']])+'</span><small>'+e(task['effort'])
        if task['regrade']:status+=' · '+tr('冻结策略重评','Frozen-policy regrade')
        if task['snapshot']:status+=' · '+tr('策略快照','Policy snapshot')
        status+='</small>'
        proof='—'
        if task['evidence']:
            path='data/leaderboard-evidence/'+rid+'.json'
            proof=link(path,'评分与阶段证据','Scores & stage evidence','')
        search=e((rid+' '+copy['title_zh']+' '+copy['title_en']).lower())
        row=f'<tr data-lb-row data-case="{e(rid)}" data-family="{e(task["family"])}" data-status="{e(task["status"])}" data-search="{search}"><th scope="row">'
        row+=link(site.family_url(task['family'])+'#'+rid,rid,rid,'')+'<small>'+tr(copy['title_zh'],copy['title_en'])+'</small></th>'
        row+=td(task['family'])+td(status)+td(number(task['native_score']))+td('—' if task['stage_score'] is None else f'{task["stage_score"]/100:.4f}')
        family_page = site.family_url(task['family'])
        resources = (link(family_page+'#'+rid,'参考演示','Reference demo',''),
                     link(family_page+'#capabilities-'+rid,'难度与分级理由','Difficulty tags and rationale',''))
        rows.append(row+td(proof+''.join('<small>'+item+'</small>' for item in resources))+'</tr>')
    detail='<div class="section-head"><div>'+tr('Astra 逐项成绩与证据','Astra scores and evidence','h2')+'</div>'+link('data/leaderboard-tasks.csv','下载 Astra 逐项 CSV','Download Astra case results','')+'</div>'
    detail+=tr('阶段分按 0–1 显示，「—」表示缺少阶段记录。每项均链接评分证据与任务演示。','Stage scores are shown on a 0–1 scale. A dash marks a missing stage record. Each row links to scoring evidence and a task demonstration.','p')+filters
    detail+='<p id="lb-count" role="status" aria-live="polite" data-zh="显示 246 / 246 项任务" data-en="Showing 246 / 246 tasks">显示 246 / 246 项任务</p>'
    detail+=table([('任务','Task'),('任务族','Family'),('Astra 结果','Astra result'),('原生分（0–1）','Native score (0–1)'),('阶段分（0–1）','Stage score (0–1)'),('证据','Evidence')],rows,'Astra 逐项成绩 / Astra scores')
    detail+='<p id="lb-empty" hidden>'+tr('没有匹配结果，请调整筛选条件。','No matching tasks. Try different filters.')+'</p>'

    methodology=[
        ('12 月 7 日冻结表按配置归并历史批次，优先选择已验证通过、有效评分、完整提交及较新记录。本次快照逐项纳入同为 1,800 秒预算的有效复测，其余配置沿用冻结成绩。','The December 7 baseline selects one result per configuration, preferring verified passes, valid evaluations, complete submissions and then newer records. This snapshot incorporates valid retests at the same 1,800-second evaluation budget and carries forward the baseline elsewhere.'),
        ('这是包含重试、不同提供者和 high／xhigh 设置的探索性汇总，不是固定预算、单次运行的正式模型排名。新修复尝试单独记录，不覆盖原运行或重置其历史预算。','This is an exploratory aggregate across retries, providers and high / xhigh settings, not a fixed-budget, single-pass model ranking. New repair attempts are recorded separately without overwriting original runs or resetting their historical budgets.'),
        ('有效评分要求独立物理评测、原生 verifier 未判 void、冻结提交未改变。无效评测和缺少提交保持待补；阶段分只采纳原生评分器已有的 0–100 分，不从成败标签推算。','A valid score requires independent physical evaluation, a non-void native verdict and an unchanged frozen submission. Invalid evaluations and missing submissions remain pending. Stage scores come from the native 0–100 grader and are not inferred from success labels.'),
        ('246 项参考演示与 Standard／Privileged 共 492 项沙箱就绪检查均已收录，不作为 Astra 成绩。公开证据摘要保留原始结果与原生评分文件的 SHA-256；完整源记录保留在工作区。','All 246 reference demonstrations and 492 Standard / Privileged readiness checks are retained separately from Astra scores. Public evidence digests retain SHA-256 hashes of the original result and native verdict; complete source records remain in the workspace.')]
    method='<div class="lb-method"><p class="eyebrow">SOURCES &amp; COUNTING</p>'+tr('统计口径与完整性','Counting policy & completeness','h2')+'<ul>'+''.join(tr(zh,en,'li') for zh,en in methodology)+'</ul><div class="hero-actions">'
    method+=link('data/leaderboard.json','下载 Astra 评分 JSON','Download Astra results JSON','button')+link('data/video-gallery.json','参考记录清单','Reference manifest','')+'</div></div>'
    assets=f'<link rel="stylesheet" href="{site.asset("assets/leaderboard.css")}"><script defer src="{site.asset("assets/leaderboard.js")}"></script>'
    detail='<details class="lb-evidence" id="task-results"><summary>'+tr('Astra 明细与评分证据','Astra details & evaluation evidence')+'</summary>'+detail+'</details>'
    method='<details class="lb-evidence" id="methodology"><summary>'+tr('Astra 评分口径与原始数据','Astra methodology and original data')+'</summary>'+method+'</details>'
    site.page('leaderboard.html','Robo-SI 排行榜','Robo-SI leaderboard','六个模型在 246 项任务配置上的原生通过率、均分与逐项结果。',assets+'<div class="lb-page">'+hero+section(render_four_model_results(site,table),'id="four-model-results"')+section(detail)+section(method)+'</div>',active='leaderboard')
