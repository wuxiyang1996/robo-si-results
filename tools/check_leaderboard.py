"""Validate published result semantics, CSV exports and evidence closure."""
import csv
import json
import math
import re
import hashlib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Rows(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.rows = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr' and 'data-lb-row' in attrs:
            self.rows.append(attrs)


def main():
    source = json.loads((ROOT/'site/content/leaderboard.json').read_text(encoding='utf-8'))
    public = json.loads((ROOT/'dist/data/leaderboard.json').read_text(encoding='utf-8'))
    assert source == public
    tasks = public['tasks']
    summary = public['summary']
    counts = Counter(t['status'] for t in tasks)
    assert counts == summary['case_status_counts']
    assert len(tasks) == len({t['case'] for t in tasks}) == summary['benchmark']['cases'] == 246
    assert len({t['family'] for t in tasks}) == 29
    valid=sum(t['valid'] for t in tasks)
    successes=sum(t['success'] is True for t in tasks)
    assert valid == summary['valid']
    assert successes == summary['success']
    assert sum(t['success'] is False for t in tasks) == summary['unsuccessful']
    assert 246-valid == summary['pending']
    assert summary['verified_success_fraction_all_tasks']==successes/246
    assert summary['aggregate_246_success_rate']==(successes/246 if valid==246 else None)
    assert summary['official_efe_run'] is False
    stages=[t['stage_score'] for t in tasks if t['stage_score'] is not None]
    assert len(stages)==summary['stage_score_count']
    assert all(0<=score<=100 for score in stages)
    assert sum(stages)==summary['stage_score_sum']
    assert summary['stage_score_mean_valid']==(sum(stages)/len(stages) if stages else None)
    assert summary['stage_score_mean_all_tasks']==(sum(stages)/246 if len(stages)==246 else None)
    assert sum(t['standard_ready'] + t['privileged_ready'] for t in tasks) == 492
    with (ROOT/'dist/data/leaderboard-tasks.csv').open(encoding='utf-8-sig', newline='') as handle:
        exported = list(csv.DictReader(handle))
    assert len(exported) == 246
    by_case = {row['case']: row for row in exported}
    evidence_files = set()
    for task in tasks:
        row = by_case[task['case']]
        assert row['status'] == task['status']
        assert row['family'] == task['family']
        if not task['valid']:
            assert task['success'] is None and task['native_score'] is None and task['evidence'] is None
            assert row['native_score'] == '' and row['success'] == '' and row['stage_score']==''
        else:
            proof = task['evidence']
            assert proof['success'] is task['success']
            assert proof['runtime_verified'] and proof['submission_unchanged']
            assert public['source_checksums'][proof['result_source']] == proof['result_sha256']
            assert public['source_checksums'][proof['native_verdict_source']] == proof['native_verdict_sha256']
            assert proof['stage_score']==task['stage_score']
            path = ROOT/'dist/data/leaderboard-evidence'/(task['case']+'.json')
            assert json.loads(path.read_text()) == proof
            evidence_files.add(path.name)
    assert {p.name for p in (ROOT/'dist/data/leaderboard-evidence').iterdir()} == evidence_files
    html = (ROOT/'dist/leaderboard.html').read_text(encoding='utf-8')
    rows = Rows(html).rows
    assert len(rows) == 246
    assert {r['data-case'] for r in rows} == set(by_case)
    assert Counter(r['data-status'] for r in rows) == counts
    assert all(r['data-family'] == by_case[r['data-case']]['family'] for r in rows)
    assert '/robo-si-results/leaderboard.html' in (ROOT/'dist/index.html').read_text(encoding='utf-8')
    assert '/robo-si-results/leaderboard.html' in (ROOT/'dist/sitemap.xml').read_text()
    four = json.loads((ROOT/'dist/data/four-model-rewards.json').read_text(encoding='utf-8'))
    assert four == json.loads((ROOT/'site/content/four-model-rewards.json').read_text(encoding='utf-8'))
    with (ROOT/'dist/data/four-model-rewards.csv').open(encoding='utf-8-sig', newline='') as handle:
        four_csv = list(csv.DictReader(handle))
    assert len(four_csv) == len(four['tasks']) == 884
    assert len({(t['model'], t['case']) for t in four['tasks']}) == 884
    common_sets = []
    for model in four['models']:
        name = model['model']
        group = [t for t in four['tasks'] if t['model'] == name]
        assert len(group) == 221 and name in html
        native = [t['native_score'] for t in group if t['native_score'] is not None]
        stage = [t['stage_score'] for t in group if t['stage_score'] is not None]
        shared = [t['stage_score'] for t in group if t['shared']]
        assert len(native) == model['native_valid_cases']
        assert len(stage) == model['stage_scored_cases'] and len(shared) == 159
        assert math.isclose(sum(native)/len(native), model['native_mean'], abs_tol=1e-12)
        assert math.isclose(sum(stage)/len(stage), model['stage_mean'], abs_tol=1e-12)
        assert math.isclose(sum(shared)/len(shared), model['shared_stage_mean'], abs_tol=1e-12)
        common_sets.append({t['case'] for t in group if t['shared']})
    assert all(s == common_sets[0] for s in common_sets)
    for task, row in zip(four['tasks'], four_csv):
        assert (task['model'],task['case']) == (row['model'],row['case'])
        for field in ['native_score','stage_score']:
            assert (row[field] == '') if task[field] is None else float(row[field]) == task[field]
        assert task['success'] is (False if task['native_score'] is not None else None)
    assert four['models'] == sorted(four['models'],key=lambda m:-m['shared_stage_mean'])
    totals=json.loads((ROOT/'dist/data/model-summary.json').read_text(encoding='utf-8'))
    assert len(totals)==5 and {m['model'] for m in totals}=={'Astra'}|{m['model'] for m in four['models']}
    for m in totals:
        source_tasks=tasks if m['model']=='Astra' else [t for t in four['tasks'] if t['model']==m['model']]
        native=[t['native_score'] for t in source_tasks if t['native_score'] is not None]
        stage=[t['stage_score'] for t in source_tasks if t['stage_score'] is not None]
        scale=1 if m['model']=='Astra' else 100
        assert m['completed_tasks']==sum(t['success'] is True for t in source_tasks)
        assert m['attempted']==len(source_tasks) and m['valid_results']==len(native)
        assert m['native_scored_cases']==len(native) and m['stage_scored_cases']==len(stage)
        assert math.isclose(m['native_mean'],sum(native)/len(native),abs_tol=1e-12)
        assert math.isclose(m['stage_mean_100'],scale*sum(stage)/len(stage),abs_tol=1e-12)
        assert math.isclose(m['mean_reward'],m['stage_mean_100']/100,abs_tol=1e-12)
    assert totals==sorted(totals,key=lambda m:(-m['mean_reward'],-m['completed_tasks'],m['model']))
    ranking=re.search(r'<div id="model-ranking">(.*?)</table>',html,re.S).group(1)
    assert ranking.count('<th scope="col">')==4
    assert ranking.count('data-model-row')==5
    assert all(term not in ranking for term in ['native_mean','Valid results','Native mean','有效成绩','已尝试','n ='])
    displayed=re.findall(r'data-model="([^"]+)" data-reward="([^"]+)" data-solved="([^"]+)"',ranking)
    assert [(name,float(reward),int(solved)) for name,reward,solved in displayed]==[(m['model'],m['mean_reward'],m['completed_tasks']) for m in totals]
    bars=re.findall(r'data-bar-max="([^"]+)" style="width:([\d.]+)%;background:(#[0-9a-f]+)"',ranking)
    assert len(bars)==5 and len({c for _,_,c in bars})==5
    for model,(maximum,width,_) in zip(totals,bars):
        assert float(maximum)>=model['mean_reward'] and float(maximum)>0
        assert math.isclose(float(width),100*model['mean_reward']/float(maximum),abs_tol=1e-6)
    assets=json.loads((ROOT/'site/content/leaderboard-brand-assets.json').read_text())['assets']
    assert len(assets)==5
    for item in assets:
        assert item['file'] in ranking
        assert hashlib.sha256((ROOT/'dist/assets'/item['file']).read_bytes()).hexdigest()==item['sha256']
    with (ROOT/'dist/data/model-summary.csv').open(encoding='utf-8-sig',newline='') as handle:
        reader=csv.DictReader(handle)
        assert reader.fieldnames==['model','completed_tasks','mean_reward']
        summary_rows=list(reader)
    assert [(r['model'],int(r['completed_tasks']),float(r['mean_reward'])) for r in summary_rows]==[(m['model'],m['completed_tasks'],m['mean_reward']) for m in totals]
    print(json.dumps({'passed': True, 'tasks': 246, 'valid_scores': valid, 'successes': successes,
                      'unscored_preserved_as_null': 246-valid, 'stage_scores':len(stages),'evidence_digests': len(evidence_files)}))


if __name__ == '__main__':
    main()
