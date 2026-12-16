"""Build the five-system RoboScopeBench figures from the site's retained results."""
import csv
from collections import Counter, defaultdict
from statistics import mean


MODELS = ['Fable 5.2', 'Astra', 'Gemini 4 Argon', 'Kimi K3', 'DeepSeek V4 Pro']


def _rows(path):
    with path.open(encoding='utf-8-sig', newline='') as source:
        yield from csv.DictReader(source)


def _cases(site):
    content = site.SOURCE / 'content'
    results = {}
    for row in _rows(content / 'model-case-results.csv'):
        if row['model'] not in MODELS:
            continue
        key = row['case'], row['model']
        if key in results or row['status'] != 'valid' or row['family'] != site.RECORDS[row['case']]['family']:
            raise ValueError(f'Expected one valid benchmark result for {key}')
        score = float(row['native_score'])
        # In this snapshot all passes have full credit. Keep the actual native flag.
        if not 0 <= score <= 1 or row['native_success'] != str(score == 1):
            raise ValueError(f'Inconsistent native score or success flag for {key}')
        results[key] = score, row['native_success'] == 'True'

    # The atlas roster preserves repeated platforms (e.g. two G1s). CSV row
    # order follows source/family-order.csv in the curated Figure A.1 package.
    rows = list(_rows(content / 'benchmark-rosters.csv'))
    ids = {r['case'] for r in rows}
    if len(rows) != len(ids) or ids != site.RECORDS.keys() or len(results) != len(ids) * len(MODELS):
        raise ValueError('Benchmark rosters, task gallery and five-system results must cover the same IDs')

    cases = []
    for row in rows:
        cid = row['case']
        family = site.RECORDS[cid]['family']
        facets = site.FACETS['records'][cid]
        tags = facets['task']
        scores, passed = zip(*(results[cid, model] for model in MODELS))
        cases.append({
            'id': cid, 'family': family, 'category': site.BY_CATEGORY[family]['id'],
            'roster': row['roster'], 'team': 'collaboration' in tags,
            'level': max(facets['difficulty']).upper(), 'exit': 'safe-exit' in tags,
            'toolSelection': 'tool-selection' in tags, 'tools': facets['tools'],
            'scores': list(scores), 'passed': list(passed), 'matches': [],
        })
    return cases


def _match_key(case):
    return case['family'], case['roster'], frozenset(case['tools']) - {'none'}


def _criteria(cases):
    """Populate matched IDs and compute the three independent overlap rows."""
    by_family = defaultdict(list)
    by_key = defaultdict(list)
    tools, rosters, exits = [], [], []
    for goal in cases:
        if goal['exit']:
            continue
        by_family[goal['family']].append(goal)
        by_key[_match_key(goal)].append(goal)
        if goal['toolSelection']:
            tools.append({'id': goal['id'], 'f': goal['passed'][0], 'a': goal['passed'][1]})

    for family, goals in by_family.items():
        if len({g['roster'] for g in goals}) >= 2:
            covered = [len({g['roster'] for g in goals if g['passed'][i]}) >= 2 for i in (0, 1)]
            rosters.append({'id': family, 'f': covered[0], 'a': covered[1]})

    for case in cases:
        if not case['exit']:
            continue
        goals = by_key.get(_match_key(case))
        if goals:
            case['matches'] = sorted(g['id'] for g in goals)
            joint = [case['passed'][i] and any(g['passed'][i] for g in goals) for i in (0, 1)]
            exits.append({'id': case['id'], 'f': joint[0], 'a': joint[1]})

    # Both, Fable only, Astra only, neither, with IDs breaking ties.
    return [sorted(group, key=lambda x: (not x['f'], not x['a'], x['id']))
            for group in (tools, rosters, exits)]


def _check(label, actual, expected):
    if actual != expected:
        raise ValueError(f'RoboScopeBench {label} differs from the paper: {actual} != {expected}')


def _check_paper(cases, criteria):
    # Table 1 and the category plot: sample size, Fable/Astra passes, and
    # mean native score × 100 for Fable, Astra and Gemini. Other scores are zero.
    groups = defaultdict(list)
    for case in cases:
        groups['all'].append(case)
        groups['exits' if case['exit'] else 'goals'].append(case)
        groups[case['category']].append(case)
    expected = {
        'all':        (246, 63, 27, 27.41, 11.44, 0.05),
        'goals':      (224, 51, 15, 24.74,  7.21, 0.06),
        'exits':      (22,  12, 12, 54.55, 54.55, 0.00),
        'access':     (54,  15, 14, 30.96, 25.93, 0.02),
        'transport':  (63,  13,  4, 23.93,  7.74, 0.05),
        'contact':    (53,  12,  4, 22.64,  7.55, 0.00),
        'deformable': (31,   7,  2, 22.58,  6.45, 0.00),
        'planning':   (30,   5,  1, 16.67,  3.33, 0.00),
        'dynamic':    (15,  11,  2, 77.53, 15.13, 0.60),
    }
    for name, target in expected.items():
        group = groups[name]
        passes = [sum(c['passed'][i] for c in group) for i in (0, 1)]
        scores = [round(100 * mean(c['scores'][i] for c in group), 2) for i in range(3)]
        _check(name, (len(group), *passes, *scores), target)

    _check('families', len({c['family'] for c in cases}), 29)
    _check('exits passed by both', sum(all(c['passed'][:2]) for c in groups['exits']), 8)
    _check('passes', [sum(col) for col in zip(*(c['passed'] for c in cases))], [63, 27, 0, 0, 0])
    partial = [sum(0 < v < 1 for v in col) for col in zip(*(c['scores'] for c in cases))]
    _check('partial credit', partial, [18, 6, 3, 0, 0])
    _check('any pass', sum(any(c['passed']) for c in cases), 73)
    _check('zero credit', sum(not any(c['scores']) for c in cases), 152)
    goals = groups['goals']
    _check('difficulty', Counter(g['level'] for g in goals), {'L1': 12, 'L2': 154, 'L3': 58})
    singles = Counter(g['roster'] for g in goals if not g['team'])
    _check('single robots', singles, {'G1': 112, 'R1': 26, 'Stretch 3': 25, 'A3': 8, 'UR10e': 5})
    matches = [gid for c in cases for gid in c['matches']]
    _check('matched goals', (len(matches), len(set(matches))), (47, 33))
    for group, target in zip(criteria, [(3, 9, 1, 35), (2, 6, 0, 6), (1, 2, 3, 11)]):
        counts = Counter((x['f'], x['a']) for x in group)
        _check('overlap', tuple(counts[f, a] for f in (True, False) for a in (True, False)), target)


def benchmark_data(site):
    cases = _cases(site)
    criteria = _criteria(cases)
    _check_paper(cases, criteria)
    return {'models': MODELS, 'cases': cases, 'criteria': criteria}
