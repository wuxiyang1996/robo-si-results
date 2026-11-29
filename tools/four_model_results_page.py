"""Published four-model comparison, kept separate from Astra's protocol."""
import csv
import io
import json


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
    html = '<div class="section-head"><div><p class="eyebrow">FOUR-MODEL RELEASE · 2026-11-29</p>'
    html += tr('四模型共同任务比较', 'Four-model shared-task comparison', 'h2')+'</div></div>'
    html += tr('四个模型均尝试 221 项。按同一组 159 项的回溯阶段奖励排序（0–1）；缺失分数不填零。',
               'Each model attempted 221 cases. Ranked by retrospective stage reward on the same 159 cases (0–1); missing scores are not zero-filled.', 'p')
    html += table([('排名','Rank'),('模型','Model'),('有效原生评分','Valid native scores'),('无有效评分','Missing scores'),
                   ('成功','Successes'),('原生均分','Native mean'),('可用阶段均分','Available stage mean'),
                   ('共同 159 项阶段均分','Shared 159 stage mean')], rows, 'Four-model results')
    html += '<div class="lb-note">'
    html += tr('四模型均无原生 verifier 确认的成功。Gemini 在 M2-1（0.029）和 TT-R-A-G（0.090）获得部分原生分。各模型可用阶段分的任务集合不同，共同 159 项才使用相同任务与评分规则。',
               'No model has a native-verifier success. Gemini earned partial native credit on M2-1 (0.029) and TT-R-A-G (0.090). Available stage means use different case sets; the shared 159 use matching cases and rubrics.', 'p')
    html += tr('均使用 privileged 状态。Opus 和 Gemini 还使用相机；DeepSeek 使用文本／状态且关闭 thinking；Kimi 使用文本／状态和 low reasoning。Astra 为 Codex 策略开发后的独立评测，含多次重试与不同设置，单独展示。',
               'All use privileged state. Opus and Gemini also use cameras; DeepSeek uses text/state with thinking disabled; Kimi uses text/state with low reasoning. Astra uses independent evaluation after Codex policy development, across retries and settings, and is reported separately.', 'p')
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
