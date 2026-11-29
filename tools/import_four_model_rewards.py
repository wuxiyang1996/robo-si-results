"""Verify the immutable HF release and import only public reward evidence."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://huggingface.co/datasets/IntelligenceLab/robo-si/tree/main/releases/four-model-rewards-20261129'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('release', type=Path)
    args = parser.parse_args()
    folder = args.release
    hashes = {}
    for line in (folder / 'SHA256SUMS').read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == sha, name
        hashes[name] = sha
    def rows(name):
        return list(csv.DictReader((folder / name).open(encoding='utf-8-sig', newline='')))
    rewards = rows('per-case-rewards.csv')
    attempts = rows('trajectories/attempts.csv')
    means = rows('mean-rewards.csv')
    assert len(rewards) == len({(r['model'], r['case']) for r in rewards}) == 884
    archives = {p.name: zipfile.ZipFile(p) for p in (folder / 'trajectories').glob('*.zip')}
    canonical = {}
    nonempty = 0
    for r in attempts:
        z = archives[r['archive']]
        with np.load(io.BytesIO(z.read(r['trajectory_member'])), allow_pickle=False) as trajectory:
            actions = trajectory['actions']
            assert actions.shape == (int(r['recorded_steps']), int(r['action_channels'])), r
            assert math.isclose(float(trajectory['control_dt'].item()), float(r['control_dt_s'])), r
            nonempty += actions.shape[0] > 0
        if r['canonical'] != 'True':
            continue
        key = r['model'], r['case']
        assert key not in canonical, key
        validation = json.loads(z.read(r['member_prefix'] + 'validation.json'))
        verdict = json.loads(z.read(r['member_prefix'] + 'native-verdict.json'))
        evaluation = json.loads(z.read(r['member_prefix'] + 'evaluation-summary.json'))
        assert validation['passed'] and not validation['failed_checks'], key
        assert r['passed'] == 'True' and not verdict['void'], key
        assert evaluation['task_success'] is False, key
        assert verdict.get('success', verdict.get('task_success')) is False, key
        canonical[key] = (r, verdict)
    assert len(attempts) == 1477 and len(canonical) == 776 and nonempty == 1312
    summaries = []
    task_rows = []
    case_sets = []
    shared_sets = []
    for published in means:
        model = published['model']
        group = [r for r in rewards if r['model'] == model]
        case_sets.append({r['case'] for r in group})
        shared_sets.append({r['case'] for r in group if r['in_shared_stage_comparison'] == 'True'})
        native, stage, shared = [], [], []
        for r in group:
            key = model, r['case']
            ns = float(r['native_score']) if r['native_score'] else None
            ss = float(r['stage_score']) if r['stage_score'] else None
            evidence = None
            if ns is not None:
                attempt, verdict = canonical[key]
                assert math.isclose(ns, verdict['score'], abs_tol=1e-12), key
                native.append(ns)
                evidence = {k: attempt[k] for k in ['archive', 'member_prefix', 'trajectory_member', 'attempt']}
                evidence['native_verdict_sha256'] = hashlib.sha256(archives[attempt['archive']].read(attempt['member_prefix'] + 'native-verdict.json')).hexdigest()
            else:
                assert key not in canonical and ss is None, key
            if ss is not None:
                assert 0 <= ss <= 1 and r['stage_status'] == 'scored', key
                stage.append(ss)
                if r['in_shared_stage_comparison'] == 'True': shared.append(ss)
            task_rows.append({'model': model, 'case': r['case'], 'native_score': ns, 'stage_score': ss,
                              'stage_status': r['stage_status'], 'shared': r['in_shared_stage_comparison'] == 'True',
                              'success': False if ns is not None else None, 'evidence': evidence})
        calculated = {'native_valid_cases': len(native), 'native_mean': sum(native) / len(native),
                      'stage_scored_cases': len(stage), 'stage_mean': sum(stage) / len(stage),
                      'shared_stage_cases': len(shared), 'shared_stage_mean': sum(shared) / len(shared)}
        for key, value in calculated.items():
            assert math.isclose(value, float(published[key]), rel_tol=1e-12, abs_tol=1e-12), (model, key)
        summaries.append(dict(model=model, attempted=len(group), success=0, missing_native=len(group)-len(native),
                              stage_status_counts=dict(collections.Counter(r['stage_status'] for r in group)), **calculated))
    assert all(s == case_sets[0] and len(s) == 221 for s in case_sets)
    assert all(s == shared_sets[0] and len(s) == 159 for s in shared_sets)
    catalog = json.loads((ROOT / 'site/content/leaderboard.json').read_text(encoding='utf-8'))
    all_cases = {r['case'] for r in catalog['tasks']}
    assert case_sets[0] <= all_cases
    output = {'schema': 'robo-si-four-model-rewards/1', 'release': '2026-11-29', 'source': SOURCE,
              'checksums': hashes, 'models': sorted(summaries, key=lambda r: -r['shared_stage_mean']),
              'tasks': task_rows, 'outside_release_cases': sorted(all_cases - case_sets[0]),
              'audit': {'checksum_files': len(hashes), 'attempts': len(attempts), 'canonical_trials': len(canonical),
                        'nonempty_action_arrays': nonempty, 'empty_action_arrays': len(attempts)-nonempty,
                        'reward_rows': len(rewards), 'means_recomputed': True, 'native_verdicts_checked': True,
                        'stage_rubrics_independently_replayed': False}}
    text = json.dumps(output, ensure_ascii=False, indent=2) + '\n'
    (ROOT / 'site/content/four-model-rewards.json').write_text(text, encoding='utf-8', newline='\n')
    (folder / 'audit.json').write_text(text, encoding='utf-8', newline='\n')
    print(json.dumps({'models': output['models'], 'audit': output['audit'], 'outside_release_cases': output['outside_release_cases']}, indent=2))


if __name__ == '__main__':
    main()
