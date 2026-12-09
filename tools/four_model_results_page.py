"""Published four-model comparison, kept separate from Astra's protocol."""
import csv
import io
import json
import math

BRANDS = {
    'Astra': ('OpenAI', 'openai', '#169b7b'),
    'Gemini 4 Argon': ('Google', 'gemini-color', '#4285f4'),
    'Opus 5.5': ('Anthropic', 'claude-color', '#bd5f16'),
    'Kimi K3': ('Moonshot AI', 'kimi-color', '#685bd7'),
    'DeepSeek V4 Pro': ('DeepSeek', 'deepseek-color', '#4d6bfe'),
}


def render_model_totals(site, table, data):
    tr, e, link = site.tr, site.e, site.link
    astra = json.loads((site.SOURCE/'content/leaderboard.json').read_text(encoding='utf-8'))
    native = [t['native_score'] for t in astra['tasks'] if t['valid'] and t['native_score'] is not None]
    s = astra['summary']
    models = [{'model':'Astra', 'attempted':s['covered'], 'valid_results':s['valid'], 'completed_tasks':s['success'],
               'native_mean':sum(native)/len(native) if native else None, 'native_scored_cases':len(native),
               'stage_mean_100':s['stage_score_mean_valid'], 'stage_scored_cases':s['stage_score_count']}]
    for m in data['models']:
        models.append({'model':m['model'], 'attempted':m['attempted'], 'valid_results':m['native_valid_cases'],
                       'completed_tasks':m['success'], 'native_mean':m['native_mean'],
                       'native_scored_cases':m['native_valid_cases'], 'stage_mean_100':100*m['stage_mean'],
                       'stage_scored_cases':m['stage_scored_cases']})
    for m in models:
        m['mean_reward']=m['stage_mean_100']/100 if m['stage_mean_100'] is not None else None
    models.sort(key=lambda m: (-(m['mean_reward'] if m['mean_reward'] is not None else -1),-m['completed_tasks'],m['model']))
    site.write('data/model-summary.json',json.dumps(models,ensure_ascii=False,indent=2)+'\n')
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=['model','completed_tasks','mean_reward'],extrasaction='ignore');writer.writeheader();writer.writerows(models)
    site.write('data/model-summary.csv','\ufeff'+output.getvalue())
    rows=[]
    bar_max=max(.1,math.ceil(max((m['mean_reward'] or 0) for m in models)*10)/10)
    for rank,m in enumerate(models,1):
        reward='—' if m['mean_reward'] is None else f"{m['mean_reward']:.4f}"
        vendor,logo,color=BRANDS[m['model']]
        logo_url=site.asset('assets/logo-'+logo+'.svg')
        name=f'<span class="lb-model-brand"><img src="{logo_url}" width="28" height="28" alt="" decoding="async"><span><span class="lb-model-name">{e(m["model"])}</span><span class="lb-model-vendor">{e(vendor)}</span></span></span>'
        width=100*(m['mean_reward'] or 0)/bar_max
        bar=f'<span class="lb-reward-track" aria-hidden="true"><span class="lb-reward-fill" data-bar-max="{bar_max:g}" style="width:{width:.6f}%;background:{color}"></span></span>'
        rows.append(f'<tr data-model-row data-model="{e(m["model"])}" data-reward="{m["mean_reward"] if m["mean_reward"] is not None else -1}" data-solved="{m["completed_tasks"]}">'
                    +f'<td data-rank>{rank}</td><th scope="row">{name}</th><td><span class="lb-mobile-label">'+tr('完成','Solved')+f'</span>{m["completed_tasks"]}</td><td><span class="lb-reward-cell">{bar}<strong>{reward}</strong></span></td></tr>')
    html='<div class="section-head"><div><p class="eyebrow">PER-MODEL TOTALS</p>'
    html+=tr('模型排行榜','Model leaderboard','h2')+'</div></div>'
    html+='<div class="lb-ranking-toolbar"><p class="lb-bar-caption">'+tr(f'分数条刻度 0–{bar_max:.2f}',f'Bar scale 0–{bar_max:.2f}')+'</p>'
    html+='<div class="lb-ranking-controls" role="group" aria-label="Rank by">'+tr('排序','Rank by')
    html+='<button type="button" data-rank-by="reward" aria-pressed="true">'+tr('阶段均分','Mean reward')+'</button>'
    html+='<button type="button" data-rank-by="solved" aria-pressed="false">'+tr('完成数','Solved')+'</button></div></div>'
    html+='<div id="model-ranking">'+table([('排名','Rank'),('模型','Model'),('完成数','Solved'),('阶段均分（0–1）','Mean reward (0–1)')],rows,'Model leaderboard')+'</div>'
    html+=tr('完成数为原生 verifier 确认的成功任务数。阶段均分采用各模型已有阶段成绩，统一为 0–1；缺失或无效成绩不计入均分。',
             'Solved counts native-verifier successes. Mean reward averages each model’s available stage scores on a 0–1 scale; missing or invalid scores are excluded.','p','class="lb-score-note"')
    html+=tr('各模型的评测流程与任务集合不同；此表汇总当前结果。','Evaluation protocols and task sets differ across models; this table summarizes the available results.','p','class="lb-score-note"')
    html+='<div class="hero-actions">'+link('data/model-summary.csv','下载模型汇总 CSV','Download model summary CSV','button')+'</div>'
    return html


def render_four_model_results(site, table):
    data = json.loads((site.SOURCE/'content/four-model-rewards.json').read_text(encoding='utf-8'))
    tr, e, link = site.tr, site.e, site.link
    site.write('data/four-model-rewards.json', json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    output = io.StringIO(newline='')
    fields = ['model', 'case', 'native_score', 'stage_score', 'stage_status', 'shared', 'success']
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
    writer.writeheader(); writer.writerows(data['tasks'])
    site.write('data/four-model-rewards.csv', '\ufeff'+output.getvalue())
    html = render_model_totals(site,table,data)
    html += '<details class="lb-evidence"><summary>'+tr('四模型明细与数据来源','Four-model details & sources')+'</summary>'
    html += '<div class="lb-note">'
    html += tr('均使用 privileged 状态。Opus 和 Gemini 还使用相机；DeepSeek 使用文本／状态且关闭 thinking；Kimi 使用文本／状态和 low reasoning。Astra 为 Codex 策略开发后的独立评测，含多次重试与不同设置。',
               'All use privileged state. Opus and Gemini also use cameras; DeepSeek uses text/state with thinking disabled; Kimi uses text/state with low reasoning. Astra uses independent evaluation after Codex policy development, across retries and settings.', 'p')
    html += tr('已核对发布文件的校验和、动作数组和原生评分记录，并重新计算均分。阶段评分采用发布值，本次未重放评分规则。',
               'Release checksums, action arrays and native records were checked, and means recomputed. Stage scores use release values; grading rubrics were not replayed in this audit.', 'p')+'</div>'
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
