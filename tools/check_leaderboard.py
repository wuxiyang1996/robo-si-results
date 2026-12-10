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
DIST_DATA = ROOT/'dist/data'
# In-scope configurations and valid native results for each campaign.
MODEL_COVERAGE = {
    'Fable 5.2': (246, 246),
    'Astra': (246, 246),
    'Gemini 4 Argon': (246, 246),
    'DeepSeek V4 Pro': (246, 246),
    'Kimi K3': (246, 246),
    'Opus 5.5': (221, 209),
}


class Rows(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.rows = []
        self.model_rows = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr' and 'data-lb-row' in attrs:
            self.rows.append(attrs)
        if tag == 'tr' and 'data-model-row' in attrs:
            self.model_rows.append(attrs)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def check_current_results(tasks, historical_tasks, html):
    filename = 'model-case-results.csv'
    matrix = read_csv(DIST_DATA/filename)
    assert matrix == read_csv(ROOT/'site/content'/filename), 'Public matrix differs from source'
    assert set(matrix[0]) == {
        'model', 'case', 'family', 'status', 'native_success', 'native_score', 'protocol', 'source',
        'native_stage_score_0_100', 'historical_stage_reward_0_1', 'historical_shared_159', 'audit', 'note',
    }
    catalog = {t['case']: t['family'] for t in tasks}
    expected_pairs = {(m, case) for m in MODEL_COVERAGE for case in catalog}
    assert len(matrix) == len(expected_pairs) == 1476
    assert {(r['model'], r['case']) for r in matrix} == expected_pairs
    assert Counter(r['status'] for r in matrix) == {'valid': 1439, 'void_physics': 12, 'outside_scope': 25}
    history = {(r['model'], r['case']): r for r in historical_tasks}
    astra_tasks = {t['case']: t for t in tasks}
    for row in matrix:
        key = (row['model'], row['case'])
        assert row['family'] == catalog[row['case']], key
        if row['status'] == 'valid':
            assert row['native_success'] in {'True', 'False'} and 0 <= float(row['native_score']) <= 1, key
        else:
            assert row['model'] == 'Opus 5.5' and row['native_success'] == row['native_score'] == '', key
        if row['native_stage_score_0_100']:
            assert 0 <= float(row['native_stage_score_0_100']) <= 100, key
        if row['model'] == 'Astra':
            task = astra_tasks[row['case']]
            assert task['valid'] and task['success'] == (row['native_success'] == 'True'), key
            assert task['native_score'] == float(row['native_score']), key
            stage = row['native_stage_score_0_100']
            assert task['stage_score'] == (float(stage) if stage else None), key
        old = history.get(key)
        stage = row['historical_stage_reward_0_1']
        assert (float(stage) if stage else None) == (old and old['stage_score']), key
        assert row['historical_shared_159'] == (str(old['shared']) if old else ''), key

    totals = json.loads((DIST_DATA/'model-summary.json').read_text(encoding='utf-8'))
    assert len(totals) == len(MODEL_COVERAGE) and {m['model'] for m in totals} == set(MODEL_COVERAGE)
    assert [m['native_mean'] for m in totals] == sorted((m['native_mean'] for m in totals), reverse=True)
    common = set(catalog)
    for model in totals:
        name = model['model']
        group = [r for r in matrix if r['model'] == name]
        valid = [r for r in group if r['status'] == 'valid']
        common &= {r['case'] for r in valid}
        solved = sum(r['native_success'] == 'True' for r in valid)
        in_scope = sum(r['status'] != 'outside_scope' for r in group)
        assert (in_scope, len(valid)) == MODEL_COVERAGE[name] == (model['attempted'], model['valid_results']), name
        assert model['completed_tasks'] == solved, name
        assert model['native_scored_cases'] == len(valid), name
        assert math.isclose(model['native_mean'], sum(float(r['native_score']) for r in valid) / len(valid), abs_tol=1e-12), name
        assert math.isclose(model['success_rate'], solved / len(valid), abs_tol=1e-12), name
        native_stage = name in {'Fable 5.2', 'Astra'}
        field = 'native_stage_score_0_100' if native_stage else 'historical_stage_reward_0_1'
        stages = [float(r[field]) for r in group if r[field] != '']
        stage_mean = sum(stages) / len(stages) / (100 if native_stage else 1)
        assert model['stage_scored_cases'] == len(stages), name
        assert math.isclose(model['stage_mean_100'], 100 * stage_mean, abs_tol=1e-12), name
        assert math.isclose(model['mean_reward'], stage_mean, abs_tol=1e-12), name
    assert len(common) == 209
    passes = Counter(r['model'] for r in matrix if r['native_success'] == 'True')
    assert set(passes) == {'Fable 5.2', 'Astra'} and passes['Fable 5.2'] == 63
    snapshot = json.loads((ROOT/'site/content/ranking-snapshot.json').read_text(encoding='utf-8'))
    recovered = [r for r in matrix if r['model'] == 'Astra' and r['source'].startswith('recovery_')]
    assert len(recovered) == snapshot['astra_applied_retests'] <= snapshot['astra_retest_scope']
    new_passes = {r['case'] for r in recovered if r['native_success'] == 'True'}
    assert new_passes == set(snapshot['astra_new_passes'])
    assert passes['Astra'] == snapshot['astra_baseline_passes'] + len(new_passes)
    common_passes = Counter(r['model'] for r in matrix if r['case'] in common and r['native_success'] == 'True')
    assert common_passes['Fable 5.2'] == 57
    for name, count in common_passes.items():
        assert f'{name} 通过 {count} 项' in html and f'{name} passed {count}' in html

    summary_rows = read_csv(DIST_DATA/'model-summary.csv')
    assert [r['model'] for r in summary_rows] == [m['model'] for m in totals]
    displayed = Rows(html).model_rows
    assert [row['data-model'] for row in displayed] == [m['model'] for m in totals]
    for model, row, display in zip(totals, summary_rows, displayed):
        assert int(display['data-solved']) == model['completed_tasks']
        assert math.isclose(float(display['data-reward']), model['native_mean'], abs_tol=1e-12)
        for field in ('completed_tasks', 'valid_results', 'native_mean', 'success_rate'):
            assert math.isclose(float(row[field]), model[field], abs_tol=1e-12), (model['model'], field)
    for name in ('model-summary.csv', filename):
        assert re.search(r'<a\b[^>]*href="[^"]*/data/' + re.escape(name) + r'"[^>]*>\s*<span data-zh="[^"]+" data-en="[^"]+"', html), name
    for metric in ('reward', 'solved'):
        assert re.search(r'<button\b[^>]*data-rank-by="' + metric + r'"[^>]*>\s*<span data-zh="[^"]+" data-en="[^"]+"', html), metric
    ranking = re.search(r'<div id="model-ranking">(.*?)</table>', html, re.S).group(1)
    assert re.search(r'data-zh="[^"]*原生[^"]*" data-en="[^"]*native[^"]*"', ranking, re.I)
    row_bodies = re.findall(r'<tr\b[^>]*data-model-row[^>]*>(.*?)</tr>', ranking, re.S)
    assert len(row_bodies) == len(totals)
    for model, body in zip(totals, row_bodies):
        assert f'{model["completed_tasks"]} / {model["valid_results"]}' in body
        assert f'{model["success_rate"]:.2%}' in body and f'{model["native_mean"]:.6f}' in body
    bars = re.findall(r'data-bar-max="([^"]+)" style="width:([\d.]+)%;background:(#[0-9a-f]+)"', ranking)
    assert len(bars) == len(totals)
    for model, (maximum, width, _) in zip(totals, bars):
        assert float(maximum) >= model['native_mean'] and float(maximum) > 0
        assert math.isclose(float(width), 100 * model['native_mean'] / float(maximum), abs_tol=1e-6)
    assets = json.loads((ROOT/'site/content/leaderboard-brand-assets.json').read_text())['assets']
    assert len(assets) == 5
    for item in assets:
        assert item['file'] in ranking
        assert hashlib.sha256((ROOT/'dist/assets'/item['file']).read_bytes()).hexdigest() == item['sha256']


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
            assert json.loads(path.read_text(encoding='utf-8')) == proof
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
    check_current_results(tasks, four['tasks'], html)
    print(json.dumps({'passed': True, 'tasks': 246, 'valid_scores': valid, 'successes': successes,
                      'unscored_preserved_as_null': 246-valid, 'stage_scores':len(stages),'evidence_digests': len(evidence_files)}))


if __name__ == '__main__':
    main()
