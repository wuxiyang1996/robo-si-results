"""Published four-model comparison, kept separate from Astra's protocol."""
import csv
import io
import json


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
    site.write('data/model-summary.json',json.dumps(models,ensure_ascii=False,indent=2)+'\n')
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=list(models[0]));writer.writeheader();writer.writerows(models)
    site.write('data/model-summary.csv','\ufeff'+output.getvalue())
    rows=[]
    for m in models:
        native_mean='—' if m['native_mean'] is None else f"{m['native_mean']:.6f}"
        stage_mean='—' if m['stage_mean_100'] is None else f"{m['stage_mean_100']:.4f}"
        cells=[e(m['model']),m['completed_tasks'],f"{m['valid_results']} / {m['attempted']}",
               native_mean+f"<small>n = {m['native_scored_cases']}</small>",stage_mean+f"<small>n = {m['stage_scored_cases']}</small>"]
        rows.append('<tr>'+''.join('<td>'+str(c)+'</td>' for c in cells)+'</tr>')
    html='<div class="section-head"><div><p class="eyebrow">PER-MODEL TOTALS</p>'
    html+=tr('每个模型的完成数与均分','Completed tasks and mean scores by model','h2')+'</div></div>'
    html+=tr('每个模型使用自身全部有效结果计算均分，不限于共同 159 项。完成数指原生 verifier 确认成功的任务数；有效成绩数同时包含成功和未成功。',
             'Means use all available valid results for each model, without restricting to the shared 159. Completed tasks are native-verifier successes; valid results include both successes and unsuccessful trials.','p')
    html+=table([('模型','Model'),('成功完成数','Completed tasks'),('有效成绩 / 已尝试','Valid results / attempted'),
                 ('原生均分（0–1）','Native mean (0–1)'),('阶段均分（0–100）','Stage mean (0–100)')],rows,'Per-model completion and means')
    html+=tr('n 为均分实际使用的任务数。缺失或无效分数不填零。四模型发布的阶段分乘以 100 展示，Astra 保留原始 0–100 阶段分；评测流程与任务集合仍有差异。',
             'n is the number of scored cases included in each mean. Missing or invalid scores are excluded. Four-model stage rewards are multiplied by 100; Astra retains its original 0–100 scores. Evaluation protocols and case sets still differ.','p')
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
    rows = []
    for rank, model in enumerate(data['models'], 1):
        cells = [rank, e(model['model']), f"{model['native_valid_cases']} / 221", model['missing_native'],
                 model['success'], f"{model['native_mean']:.6f}",
                 f"{model['stage_mean']:.6f}<small>n = {model['stage_scored_cases']}</small>",
                 f"<strong>{model['shared_stage_mean']:.6f}</strong><small>n = 159</small>"]
        rows.append('<tr>'+''.join('<td>'+str(c)+'</td>' for c in cells)+'</tr>')
    html = render_model_totals(site,table,data)
    html += '<details class="lb-families"><summary>'+tr('补充：共同 159 项比较','Additional comparison on the shared 159 cases')+'</summary>'
    html += '<div class="section-head"><div><p class="eyebrow">FOUR-MODEL RELEASE · 2026-11-29</p>'
    html += tr('四模型共同任务比较', 'Four-model shared-task comparison', 'h2')+'</div></div>'
    html += tr('四个模型均尝试 221 项。按同一组 159 项的回溯阶段奖励排序（0–1）；缺失分数不填零。',
               'Each model attempted 221 cases. Ranked by retrospective stage reward on the same 159 cases (0–1); missing scores are not zero-filled.', 'p')
    html += table([('排名','Rank'),('模型','Model'),('有效原生评分','Valid native scores'),('无有效评分','Missing scores'),
                   ('成功','Successes'),('原生均分','Native mean'),('可用阶段均分','Available stage mean'),
                   ('共同 159 项阶段均分','Shared 159 stage mean')], rows, 'Four-model results')+'</details>'
    html += '<div class="lb-note">'
    html += tr('四模型均无原生 verifier 确认的成功。Gemini 在 M2-1（0.029）和 TT-R-A-G（0.090）获得部分原生分。各模型可用阶段分的任务集合不同，共同 159 项才使用相同任务与评分规则。',
               'No model has a native-verifier success. Gemini earned partial native credit on M2-1 (0.029) and TT-R-A-G (0.090). Available stage means use different case sets; the shared 159 use matching cases and rubrics.', 'p')
    html += tr('均使用 privileged 状态。Opus 和 Gemini 还使用相机；DeepSeek 使用文本／状态且关闭 thinking；Kimi 使用文本／状态和 low reasoning。Astra 为 Codex 策略开发后的独立评测，含多次重试与不同设置。',
               'All use privileged state. Opus and Gemini also use cameras; DeepSeek uses text/state with thinking disabled; Kimi uses text/state with low reasoning. Astra uses independent evaluation after Codex policy development, across retries and settings.', 'p')
    html += tr('已核对 8 个文件校验和、1,477 次尝试的动作数组和 776 项有效原生记录，并重新计算发布均分。回溯阶段评分采用发布值，本次未重放其评分规则。',
               'Checked 8 file hashes, action arrays for 1,477 attempts and 776 valid native records, and recomputed published means. Retrospective stage scores are release values; their rubrics were not replayed in this audit.', 'p')+'</div>'
    html += '<div class="hero-actions">'+link('data/four-model-rewards.csv','下载 884 行成绩 CSV','Download 884 reward rows','button')
    html += link('data/four-model-rewards.json','下载评分与证据索引','Download rewards & evidence index','')
    html += f'<a href="{e(data["source"])}">'+tr('Hugging Face 原始发布','Original Hugging Face release')+'</a></div>'
    labels = {'scored':('已评分','Scored'), 'no_valid_trial':('无有效试次','No valid trial'),
              'incompatible_objective':('阶段目标不兼容','Incompatible stage objective')}
    for model in data['models']:
        detail = []
        for r in sorted((r for r in data['tasks'] if r['model']==model['model']), key=lambda r:r['case']):
            cells = [e(r['case']), '—' if r['native_score'] is None else f"{r['native_score']:.6f}",
                     '—' if r['stage_score'] is None else f"{r['stage_score']:.6f}", tr(*labels[r['stage_status']]),
                     tr('是','Yes') if r['shared'] else '—']
            detail.append('<tr>'+''.join('<td>'+str(c)+'</td>' for c in cells)+'</tr>')
        html += '<details class="lb-families"><summary>'+e(model['model'])+' · 221 '+tr('项明细','case details')+'</summary>'
        html += table([('任务','Case'),('原生分','Native'),('阶段分 / 1','Stage / 1'),('阶段状态','Stage status'),('共同集合','Shared set')],detail,model['model'])+'</details>'
    html += '<details class="lb-families"><summary>'+tr('未纳入此发布的 25 项','25 cases outside this release')+'</summary><p>'+e(', '.join(data['outside_release_cases']))+'</p></details>'
    return html
