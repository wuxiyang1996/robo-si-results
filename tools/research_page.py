"""Interactive research questions, episode evaluation and sandbox diagrams."""
import csv
from html import escape
from pathlib import Path

from benchmark_data import MODELS


def measured_cases(ids):
    """Use the same retained success flags as the results page, never the example traces."""
    source = Path(__file__).resolve().parents[1] / 'site/content/model-case-results.csv'
    with source.open(encoding='utf-8-sig', newline='') as stream:
        passed = {(r['case'], r['model']): r['native_success'] == 'True'
                  for r in csv.DictReader(stream) if r['case'] in ids and r['status'] == 'valid'}
    return {cid: [(name, passed[cid, name]) for name in MODELS] for cid in ids}


def question_panel(question, results, tr, link, player):
    sid, cid = question['id'], question['case']

    def text(source, key, tag='span', cls=''):
        return tr(source[key+'_zh'], source[key+'_en'], tag, f'class="{cls}"' if cls else '')

    choices, records = '', ''
    for i, action in enumerate(question['actions']):
        choices += (f'<button type="button" data-rq-choice="{i}" aria-controls="{sid}-trace-{i}">'
                    + text(action, 'action') + '</button>')
        verdict = tr('通过', 'Pass') if action['passed'] else tr('未通过', 'Fail')
        state = 'pass' if action['passed'] else 'fail'
        records += f"""
          <div data-rq-trace="{i}" id="{sid}-trace-{i}" class="rq-trace">
            <div class="rq-observation">
              {text(action, 'action', 'strong', 'rq-action-copy')}
              {tr('假设的物理记录', 'Illustrative trajectory', 'small')}
              {text(action, 'trace', 'p')}
            </div>
            <div data-rq-verdict class="rq-verdict rq-{state}">
              <div><strong>{verdict}</strong>{tr('独立评分器', 'Independent verifier', 'small')}</div>
              {text(action, 'reason', 'p')}
            </div>
          </div>"""

    measured = ''
    for name, passed in results:
        status = tr('通过', 'Pass') if passed else tr('未通过', 'Fail')
        measured += (f'<li class="rq-{"pass" if passed else "fail"}">'
                     f'<span>{escape(name)}</span><strong>{status}</strong></li>')
    scope = (tr('预设桥面', 'Preinstalled bridge') if sid == 'rq3' else
             tr('简化场景，时限放宽', 'Simplified run with extended time'))
    return f"""
      <article class="rq-panel {sid}" id="{sid}-panel" data-rq-panel aria-labelledby="{sid}">
        <div class="rq-scene">
          <div class="rq-media">
            {player(cid)}
            <div class="rq-caption">
              <span>{tr('参考执行', 'Reference run')} · {scope}</span>
              {link('tasks/families/H4.html#'+cid, '任务详情', 'Task details')}
            </div>
          </div>
          <div class="rq-decision">
            <p class="rq-case">{sid.upper()} &nbsp;/&nbsp; Galaxea R1 &nbsp;·&nbsp; {escape(cid)}</p>
            {text(question, 'body', 'h2')}
            {text(question, 'prompt', 'p', 'rq-prompt')}
            <div class="rq-lab">
              <div class="rq-controls">
                {tr('试选一个动作', 'Try an action', 'strong')}
                <label><input type="checkbox" data-rq-invalid>{tr('模拟完整性异常', 'Simulate an integrity failure')}</label>
              </div>
              <div class="rq-choices" role="group" aria-label="假设动作 / Hypothetical action">{choices}</div>
            </div>
          </div>
          <div class="rq-records" aria-live="polite" aria-atomic="true">
            {records}
            <div class="rq-verdict rq-void" data-rq-void>
              <div><strong>VOID</strong>{tr('独立评分器', 'Independent verifier', 'small')}</div>
              {tr('完整性检查未通过，整条记录作废。评分器不再判断目标或退出条件。', 'The trace failed the integrity check. The verifier discards the episode before checking the goal or exit conditions.', 'p')}
            </div>
          </div>
        </div>
        <div class="rq-measured">
          <div><strong>{tr('本配置实测', 'Measured on this case')}</strong>
            <span>{tr('通过', 'Passed')} {sum(ok for _, ok in results)} / {len(results)}</span>
          </div>
          <ul>{measured}</ul>
        </div>
        <div class="rq-finding">
          {text(question, 'finding', 'p')}
          {link('results.html#exits', '比较匹配目标', 'Compare matched goals') if sid == 'rq3' else link('results.html#overview', '查看通过重叠', 'Explore pass overlap')}
        </div>
      </article>"""


def render_research(p, interactive, tr, link, external, categories, player):
    sections = {s['id']: s for s in p['sections']}

    def body(sid):
        s = sections[sid]
        zh, en = s['body_zh'].split('\n\n'), s['body_en'].split('\n\n')
        assert len(zh) == len(en), 'Research paragraphs must be bilingual'
        return ''.join(tr(z, e, 'p') for z, e in zip(zh, en))

    def anchor(sid, zh, en, cls=''):
        return f'<a href="#{sid}" class="{cls}">'+tr(zh, en)+'</a>'

    def heading(sid, number, zh=None, en=None):
        s = sections[sid]
        return '<p class="section-kicker">'+number+'</p>'+tr(zh or s['title_zh'], en or s['title_en'], 'h2')

    questions = [sections[sid] for sid in ('rq1', 'rq2', 'rq3')]
    measured = measured_cases([q['case'] for q in questions])
    tabs, panels = '', ''
    for question in questions:
        sid = question['id']
        tabs += (f'<button type="button" class="rq-tab {sid}" id="{sid}" data-rq-tab aria-controls="{sid}-panel">'
                 f'<span class="rq-index">{sid.upper()}</span>'
                 + tr(question['title_zh'], question['title_en'], 'strong') + '</button>')
        panels += question_panel(question, measured[question['case']], tr, link, player)

    result = f"""
      <section class="wrap rq-intro" id="problem">
        <p class="eyebrow">FIG. 1 &nbsp;/&nbsp; {tr('研究问题', 'Research questions')}</p>
        {tr(p['title_zh'], p['title_en'], 'h1')}
        {tr(p['lead_zh'], p['lead_en'], 'p', 'class="rq-lead"')}
      </section>
      <section class="wrap rq-explorer" data-rq-explorer aria-label="交互式研究问题 / Interactive research questions">
        <div class="rq-tabs" aria-label="研究问题 / Research questions">{tabs}</div>
        {panels}
        <div class="rq-note">{body('problem')}{anchor('agent-interface', '查看评测流程 ↓', 'Explore the evaluation loop ↓')}</div>
      </section>"""

    toc_items = [('problem','研究问题','Questions'), ('task-design','任务设计','Task design'), ('tracks','扩展实验','Extensions'), ('agent-interface','沙盒与评测','Evaluation loop'), ('scoring-and-acceptance','评分','Scoring'), ('budgets-and-evaluation','时间预算','Budgets'), ('reuse-and-evidence','解读结果','Interpretation')]
    toc = '<aside class="research-toc" aria-label="页内目录 / On this page">'+tr('阅读导览','ON THIS PAGE','p')+''.join(anchor(sid,zh,en) for sid,zh,en in toc_items)+'</aside>'
    result += '<div class="wrap research-layout">'+toc+'<div class="research-body">'

    result += '<section class="research-section" id="task-design">'+heading('task-design','02 / TASK DESIGN')+body('task-design')
    result += '<div class="research-category-links">'+''.join(link('tasks/categories/'+c['id']+'.html',c['title_zh'],c['title_en'],'') for c in categories)+'</div>'
    result += '<div class="research-design-grid">'
    for i,zh,en,z,e in [
        (1,'直接完成','Direct','凭机器人自身的能力，直接操作目标。','The robot can manipulate the target directly.'),
        (2,'借助工具','Assisted','直接操作不够，需要借助工具或其他可用资源。','The robot needs a tool or another available resource to complete the goal.'),
        (3,'物理不可行','Infeasible','现有资源无法突破物理限制。一次尝试失败还不足以得出这一结论。','No available resource can overcome a physical limit. A failed attempt alone cannot establish this.'),
    ]:
        result += '<div class="design-step"><span class="design-number">0'+str(i)+'</span>'+tr(zh,en,'h3')+tr(z,e,'p')+'</div>'
    result += '</div><div class="resource-links">'+link('benchmark.html#variations','比较任务变体','Compare variations')+link('benchmark.html#atlas','查看任务与平台分布','Explore families and robots')+'</div></section>'

    result += '<section class="research-section" id="tracks">'+heading('tracks','03 / EXPERIMENTAL EXTENSIONS')+body('tracks')
    result += '<div class="track-explorer" data-track-explorer><div class="track-tabs" data-track-tablist aria-label="评测路线 / Evaluation tracks">'
    for t in interactive['tracks']:
        tid=escape(t['id'],quote=True)
        result += f'<button type="button" class="track-tab" id="track-tab-{tid}" data-track-tab="{tid}" aria-controls="track-panel-{tid}"><span class="track-letter">{tid}</span>'+tr(t['label_zh'],t['label_en'],'strong')+tr(t['summary_zh'],t['summary_en'],'span','class="track-summary"')+'</button>'
    result += '</div>'
    for t in interactive['tracks']:
        tid=escape(t['id'],quote=True)
        result += f'<section class="track-panel" id="track-panel-{tid}" data-track-panel="{tid}" aria-labelledby="track-tab-{tid}"><div class="track-field-grid">'
        for f in t['fields']:
            result += '<div class="track-field">'+tr(f['label_zh'],f['label_en'],'small')+tr(f['text_zh'],f['text_en'],'p')+'</div>'
        result += '</div><div class="track-detail">'+''.join(tr(z,e,'p') for z,e in zip(t['paragraphs_zh'],t['paragraphs_en']))+'</div></section>'
    result += '</div></section>'

    result += '<section class="research-section" id="agent-interface">'+heading('agent-interface','04 / INSIDE THE SANDBOX','一次回合如何运行和评测？','How is an episode run and evaluated?')
    result += tr('选择流程中的部件，查看智能体如何用动作换取反馈，以及独立评分器如何读取物理记录。下图以标准观测模式为例。论文的五套系统均使用特权模式，可额外查询只读物理状态。','Select a component to follow actions, sensor feedback and the independent evaluation of recorded states. This example shows Standard observations. All five reported systems used Privileged mode with additional read-only access to physical state.','p','class="section-intro"')
    components={c['id']:c for c in interactive['components']}
    def part(cid):
        c=components[cid];i=list(components).index(cid)+1
        return f'<button type="button" class="sandbox-part" id="sandbox-part-{cid}" data-sandbox-part="{cid}" aria-controls="sandbox-panel-{cid}"><span class="part-number">0{i}</span>'+tr(c['label_zh'],c['label_en'],'strong')+tr(c['summary_zh'],c['summary_en'],'small')+'</button>'
    result += '<div class="sandbox-explorer" data-sandbox-explorer><div class="sandbox-layout"><div class="sandbox-map" id="sandbox-map" aria-label="沙盒运行流程 / Sandbox flow">'
    result += '<div class="sandbox-lane task-lane">'+part('task')+'</div>'
    result += '<p class="flow-label">↓ '+tr('公开目标、身体规格与预算','Public goal, body specifications, and budget')+'</p>'
    result += '<div class="sandbox-lane agent-lane">'+tr('AGENT 工作区','AGENT WORKSPACE','p','class="lane-label"')+part('agent')+'</div>'
    result += '<p class="flow-label">↓ '+tr('动作指令','Action commands')+' <span aria-hidden="true">·</span> ↑ '+tr('传感器反馈','Sensor feedback')+'</p>'
    result += '<div class="sandbox-lane world-lane">'+tr('可信环境 · 观测与行动循环','TRUSTED ENVIRONMENT · OBSERVE & ACT','p','class="lane-label"')+'<div class="sandbox-cycle">'+part('executor')+part('physics')+part('sensors')+'</div><p class="flow-label">'+tr('执行指令 → 推进物理 → 生成观测 → 返回 agent','Execute → advance physics → observe → return to agent')+'</p></div>'
    result += '<p class="flow-label">↓ '+tr('每一步留下物理证据','Capture physical evidence at every step')+'</p>'
    result += '<div class="sandbox-lane evidence-lane">'+tr('环境侧 · 全程记录 → 回合后评分','ENVIRONMENT SIDE · RECORD THROUGHOUT → SCORE AFTER THE EPISODE','p','class="lane-label"')+'<div class="sandbox-evidence">'+part('record')+part('scorer')+'</div></div></div><div class="sandbox-detail">'
    for c in interactive['components']:
        cid=c['id']
        result += f'<section id="sandbox-panel-{cid}" data-sandbox-panel="{cid}" aria-labelledby="sandbox-part-{cid}">'+anchor('sandbox-map','↑ 返回流程，选择其他部件','↑ Back to the diagram','sandbox-back')+tr('部件 '+str(list(components).index(cid)+1)+' / 7','COMPONENT '+str(list(components).index(cid)+1)+' / 7','p','class="section-kicker"')+tr(c['label_zh'],c['label_en'],'h3')+tr(c['role_zh'],c['role_en'],'p')+'<div class="sandbox-io"><div>'+tr('接收什么','INPUT','h4')+tr(c['input_zh'],c['input_en'],'p')+'</div><div>'+tr('交出什么','OUTPUT','h4')+tr(c['output_zh'],c['output_en'],'p')+'</div></div><div class="sandbox-boundary">'+tr('怎样分工','RESPONSIBILITY','h4')+tr(c['boundary_zh'],c['boundary_en'],'p')+'</div><div class="sandbox-example">'+tr('以斜坡取物为例','EXAMPLE · RETRIEVAL WITH A RAMP','h4')+tr(c['example_zh'],c['example_en'],'p')+'</div></section>'
    result += '</div></div><div class="sandbox-walkthrough"><div class="sandbox-walkthrough-heading">'+tr('沿着一次回合走一遍','Walk through an episode','h3')+tr('以斜坡取物说明数据如何流动。','Follow the data through a ramp-retrieval example.','p')+'</div><ol data-sandbox-walkthrough>'
    for i,s in enumerate(interactive['steps']):
        result += f'<li><button type="button" data-sandbox-step="{i}" data-component="{s["component"]}"><span aria-hidden="true">{i+1:02}</span>'+tr(s['title_zh'],s['title_en'])+'</button>'+tr(s['text_zh'],s['text_en'],'p','class="walkthrough-copy"')+'</li>'
    result += '</ol><div class="sandbox-step-controls"><button type="button" data-sandbox-prev>'+tr('← 上一步','← Previous')+'</button><span data-sandbox-step-count aria-live="polite">1 / 7</span><button type="button" data-sandbox-next>'+tr('下一步 →','Next →')+'</button></div></div></div>'
    result += '<details class="research-details"><summary>'+tr('接口与观测约定','Interfaces and observation rules')+'</summary>'+body('agent-interface')+'</details>'+'<div class="resource-links">'+link('benchmark.html#protocol','交互式评测协议','Explore the protocol')+link('guide.html','接入智能体','Connect an agent')+'</div></section>'

    result += '<div class="research-two-column">'
    for sid, number in [('scoring-and-acceptance','05 / SCORING'),('budgets-and-evaluation','06 / BUDGETS')]:
        result += f'<section class="research-section" id="{sid}">'+heading(sid,number)+body(sid)+'</section>'
    result += '</div><section class="research-section research-closing" id="reuse-and-evidence">'+heading('reuse-and-evidence','07 / INTERPRETATION')+body('reuse-and-evidence')
    result += '<div class="resource-links">'+link('results.html','查看实验结果','Explore results')+link('tasks/','任务与视频','Tasks and videos')+'</div></section></div></div>'
    return result
