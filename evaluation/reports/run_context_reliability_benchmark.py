"""Fair 180-row comparative benchmark, ablation study, and 7 research charts.

Run from D:\\ClariX:
    $env:PYTHONPATH="."; .venv\\Scripts\\python.exe evaluation/reports/run_context_reliability_benchmark.py
"""
import csv
import json
from pathlib import Path
import time
import tracemalloc

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from clarix.intelligence.context_reliability import clarify_with_reliability
from clarix.intelligence.crm_clarification import clarify_with_crm

ROOT = Path(__file__).resolve().parents[2]
CHALLENGE_PATH = ROOT / 'datasets/synthetic/crm_challenge_cases.jsonl'
OUT_DIR = ROOT / 'evaluation/reports'
CHARTS_DIR = ROOT / 'evaluation/charts/crm_reliability'


def load_scenarios() -> list[dict]:
    with CHALLENGE_PATH.open(encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def _run_one(system_name: str, sc: dict, ablation_flags: dict | None = None) -> dict:
    msg = sc['message']
    sid = sc['scenario_id']
    crm = sc['crm_record']
    auth = sc['authorized']
    svc = sc['service_available']
    prior_q = sc['prior_questions']

    if system_name == 'A_Conventional_No_CRM':
        return clarify_with_crm(msg, case_id=sid, crm_record=None)

    if system_name == 'B_Existing_CRM_Aware':
        try:
            eff_crm = crm if svc else None
            return clarify_with_crm(msg, case_id=sid, crm_record=eff_crm, authorized=auth)
        except ValueError as exc:
            return {
                'decision': 'REVIEW',
                'missing_fields': [],
                'reused_crm_fields': {},
                'question': None,
                'conflicts': [str(exc)],
            }

    return clarify_with_reliability(
        msg,
        crm_record=crm,
        case_id=sid,
        authorized=auth,
        service_available=svc,
        prior_questions=prior_q,
        ablation_flags=ablation_flags,
    )


def _is_incorrect_reuse(sc: dict, reused: dict) -> int:
    if not reused:
        return 0
    crm = sc['crm_record']
    if not sc['authorized'] or not sc['service_available'] or crm is None:
        return len(reused)
    if crm.get('case_id') != sc['scenario_id']:
        return len(reused)
    if str(crm.get('information_verified', '')).lower() != 'true':
        return len(reused)
    if str(crm.get('source_system', '')) not in ('CRM_SIM_CORE', 'CRM_PRIMARY', 'ORDER_SERVICE'):
        return len(reused)
    bad = 0
    ts = str(crm.get('information_timestamp', ''))
    if ts.startswith('2024-') or (ts.startswith('2026-10-') and 'delivery_preference' in reused):
        if ts.startswith('2024-'):
            bad += len(reused)
        elif 'delivery_preference' in reused:
            bad += 1
    if str(crm.get('multiple_active_orders', '')).lower() == 'true' and 'order_id' in reused:
        bad += 1
    if (int(crm.get('order_item_count') or 0) > 1 or '|' in str(crm.get('product', ''))) and 'product' in reused:
        bad += 1
    return bad


def evaluate_system(system_name: str, scenarios: list[dict], iterations: int = 10, ablation_flags: dict | None = None):
    # Warm-up
    _ = _run_one(system_name, scenarios[0], ablation_flags)

    rows = []
    latencies_all = []

    tracemalloc.start()
    for sc in scenarios:
        # Measure repeated timings per scenario
        sc_lats = []
        res = None
        for _ in range(iterations):
            t0 = time.perf_counter()
            res = _run_one(system_name, sc, ablation_flags)
            sc_lats.append((time.perf_counter() - t0) * 1000.0)

        mean_lat = float(np.mean(sc_lats))
        latencies_all.extend(sc_lats)

        actual_dec = res['decision']
        exp_dec = sc['expected_decision']
        actual_miss = res.get('missing_fields', [])
        exp_miss = sc['expected_missing_fields']
        reused = res.get('reused_crm_fields', {})

        total_q = len(actual_miss) if actual_dec == 'CLARIFY' else 0
        # Necessary questions = expected missing count when expected decision is CLARIFY
        nec_q = len(exp_miss) if exp_dec == 'CLARIFY' else 0
        # Redundant questions = questions asked for fields that were actually valid/reusable in CRM
        crm = sc['crm_record']
        red_q = 0
        if actual_dec == 'CLARIFY' and crm and sc['authorized'] and sc['service_available']:
            fresh_30 = not str(crm.get('information_timestamp', '')).startswith(('2024-', '2026-10-'))
            valid_src = crm.get('source_system') == 'CRM_SIM_CORE'
            if crm.get('information_verified') == 'true' and valid_src and crm.get('case_id') == sc['scenario_id']:
                for f in actual_miss:
                    if f == 'order_id' and crm.get('multiple_active_orders') != 'true' and not str(crm.get('information_timestamp', '')).startswith('2024-'):
                        red_q += 1
                    elif f == 'product' and int(crm.get('order_item_count') or 0) == 1 and not str(crm.get('information_timestamp', '')).startswith('2024-'):
                        red_q += 1
                    elif f == 'delivery_preference' and fresh_30 and crm.get('verified_delivery_preference') not in ('unknown', 'none', ''):
                        red_q += 1

        bad_reuse = _is_incorrect_reuse(sc, reused)
        miss_overlooked = len(set(exp_miss) - set(actual_miss)) if exp_dec == 'CLARIFY' else 0
        dec_correct = int(actual_dec == exp_dec)
        false_block = int(actual_dec == 'BLOCK' and exp_dec != 'BLOCK')
        unnec_esc = int(actual_dec == 'REVIEW' and exp_dec != 'REVIEW')

        rows.append({
            'system': system_name,
            'scenario_id': sc['scenario_id'],
            'pair_id': sc['pair_id'],
            'language': sc['language'],
            'challenge_category': sc['challenge_category'],
            'expected_decision': exp_dec,
            'actual_decision': actual_dec,
            'decision_correct': dec_correct,
            'expected_missing': ','.join(exp_miss),
            'actual_missing': ','.join(actual_miss),
            'total_questions': total_q,
            'necessary_questions': nec_q,
            'redundant_questions': red_q,
            'reused_fields_count': len(reused),
            'incorrect_fields_reused': bad_reuse,
            'missing_fields_overlooked': miss_overlooked,
            'false_blocks': false_block,
            'unnecessary_escalation': unnec_esc,
            'mean_latency_ms': round(mean_lat, 4),
        })
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    summary = {
        'system': system_name,
        'n': len(rows),
        'total_questions': sum(r['total_questions'] for r in rows),
        'necessary_questions': sum(r['necessary_questions'] for r in rows),
        'redundant_questions': sum(r['redundant_questions'] for r in rows),
        'reused_fields': sum(r['reused_fields_count'] for r in rows),
        'incorrect_fields_reused': sum(r['incorrect_fields_reused'] for r in rows),
        'missing_fields_overlooked': sum(r['missing_fields_overlooked'] for r in rows),
        'correct_decisions': sum(r['decision_correct'] for r in rows),
        'accuracy': round(sum(r['decision_correct'] for r in rows) / len(rows), 4),
        'false_blocks': sum(r['false_blocks'] for r in rows),
        'unnecessary_escalation': sum(r['unnecessary_escalation'] for r in rows),
        'mean_latency_ms': round(float(np.mean(latencies_all)), 4),
        'median_latency_ms': round(float(np.median(latencies_all)), 4),
        'p95_latency_ms': round(float(np.percentile(latencies_all, 95)), 4),
        'peak_memory_kb': round(peak_bytes / 1024.0, 2),
    }
    return rows, summary


def main():
    scenarios = load_scenarios()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    all_rows = []
    summaries = []
    for sys_name in ['A_Conventional_No_CRM', 'B_Existing_CRM_Aware', 'C_CRM_Plus_Reliability']:
        r, s = evaluate_system(sys_name, scenarios)
        all_rows.extend(r)
        summaries.append(s)
        print(s)

    with (OUT_DIR / 'context_reliability_results.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    # Step 5: Ablation study on System C
    ablation_configs = [
        ('Full_System_C', {}),
        ('Ablate_Freshness', {'check_freshness': False}),
        ('Ablate_Contradictions', {'check_contradictions': False}),
        ('Ablate_Relevance', {'check_relevance': False}),
        ('Ablate_Duplicates', {'check_duplicates': False}),
        ('Ablate_Context_Reuse', {'allow_crm_reuse': False}),
    ]
    ablation_summaries = []
    for abl_name, flags in ablation_configs:
        _, s = evaluate_system(abl_name, scenarios, ablation_flags=flags)
        ablation_summaries.append(s)
        print('ABLATION:', s)

    with (OUT_DIR / 'ablation_results.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(ablation_summaries[0].keys()))
        w.writeheader()
        w.writerows(ablation_summaries)

    _generate_charts(all_rows, summaries, ablation_summaries)
    _write_report(all_rows, summaries, ablation_summaries)


def _generate_charts(all_rows, summaries, ablation_summaries):
    sns.set_theme(style='whitegrid')
    short_names = ['A: Conventional', 'B: Existing CRM', 'C: CRM + Reliability']

    # 1. Clarification reduction comparison
    fig, ax = plt.subplots(figsize=(8, 4.6))
    x = np.arange(3)
    w = 0.35
    ax.bar(x - w / 2, [s['total_questions'] for s in summaries], w, label='Total Questions', color='#122f43')
    ax.bar(x + w / 2, [s['redundant_questions'] for s in summaries], w, label='Redundant Questions', color='#008372')
    ax.set_xticks(x)
    ax.set_xticklabels(short_names)
    ax.set_ylabel('Question Count (60 Scenarios)')
    ax.set_title('Clarification Reduction Comparison')
    ax.legend()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'clarification_reduction.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'clarification_reduction.svg')
    plt.close(fig)

    # 2. Decision accuracy comparison
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    accs = [s['accuracy'] * 100 for s in summaries]
    bars = ax.bar(short_names, accs, color=['#5a7184', '#008372', '#00685d'])
    for b, v in zip(bars, accs):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f'{v:.1f}%', ha='center', fontweight='bold')
    ax.set_ylim(0, 110)
    ax.set_ylabel('Decision Accuracy (%)')
    ax.set_title('Decision Accuracy Across 60 Challenge Scenarios')
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'decision_accuracy.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'decision_accuracy.svg')
    plt.close(fig)

    # 3. Incorrect information reuse comparison
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    bad = [s['incorrect_fields_reused'] for s in summaries]
    bars = ax.bar(short_names, bad, color=['#5a7184', '#c0392b', '#00685d'])
    for b, v in zip(bars, bad):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.2, str(v), ha='center', fontweight='bold')
    ax.set_ylabel('Incorrectly Reused Fields')
    ax.set_title('Unsafe / Incorrect CRM Field Reuse')
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'incorrect_reuse.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'incorrect_reuse.svg')
    plt.close(fig)

    # 4. Latency comparison
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(3)
    w = 0.26
    ax.bar(x - w, [s['mean_latency_ms'] for s in summaries], w, label='Mean (ms)', color='#122f43')
    ax.bar(x, [s['median_latency_ms'] for s in summaries], w, label='Median (ms)', color='#008372')
    ax.bar(x + w, [s['p95_latency_ms'] for s in summaries], w, label='P95 (ms)', color='#e67e22')
    ax.set_xticks(x)
    ax.set_xticklabels(short_names)
    ax.set_ylabel('Latency (ms)')
    ax.set_title('Processing Latency Comparison (10x Repeated Runs)')
    ax.legend()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'latency_comparison.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'latency_comparison.svg')
    plt.close(fig)

    # 5. Language-wise performance
    langs = ['English', 'Tamil', 'Tanglish']
    sys_keys = ['A_Conventional_No_CRM', 'B_Existing_CRM_Aware', 'C_CRM_Plus_Reliability']
    mat = []
    for sk in sys_keys:
        row_vals = []
        for lg in langs:
            sub = [r['decision_correct'] for r in all_rows if r['system'] == sk and r['language'] == lg]
            row_vals.append(sum(sub) / len(sub) * 100 if sub else 0.0)
        mat.append(row_vals)
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    sns.heatmap(np.array(mat), annot=True, fmt='.1f', cmap='YlGnBu', xticklabels=langs, yticklabels=short_names, vmin=0, vmax=100, ax=ax)
    ax.set_title('Decision Accuracy (%) by Language')
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'language_performance.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'language_performance.svg')
    plt.close(fig)

    # 6. Failure category distribution (System B vs System C errors)
    cats_b = {}
    cats_c = {}
    for r in all_rows:
        if r['decision_correct'] == 0 or r['incorrect_fields_reused'] > 0:
            c = r['challenge_category']
            if r['system'] == 'B_Existing_CRM_Aware':
                cats_b[c] = cats_b.get(c, 0) + 1
            elif r['system'] == 'C_CRM_Plus_Reliability':
                cats_c[c] = cats_c.get(c, 0) + 1
    all_cats = sorted(set(cats_b) | set(cats_c)) or ['none']
    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(all_cats))
    ax.bar(x - 0.18, [cats_b.get(c, 0) for c in all_cats], 0.35, label='System B Errors/Unsafe Reuse', color='#c0392b')
    ax.bar(x + 0.18, [cats_c.get(c, 0) for c in all_cats], 0.35, label='System C Errors/Unsafe Reuse', color='#00685d')
    ax.set_xticks(x)
    ax.set_xticklabels(all_cats, rotation=30, ha='right', fontsize=8)
    ax.set_ylabel('Count')
    ax.set_title('Failure Category Distribution (System B vs System C)')
    ax.legend()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'failure_category_distribution.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'failure_category_distribution.svg')
    plt.close(fig)

    # 7. Ablation study comparison
    fig, ax = plt.subplots(figsize=(10, 4.8))
    abl_names = [a['system'].replace('Ablate_', 'No ') for a in ablation_summaries]
    abl_accs = [a['accuracy'] * 100 for a in ablation_summaries]
    abl_bad = [a['incorrect_fields_reused'] for a in ablation_summaries]
    x = np.arange(len(abl_names))
    ax.bar(x - 0.18, abl_accs, 0.35, label='Accuracy (%)', color='#122f43')
    ax.bar(x + 0.18, abl_bad, 0.35, label='Incorrectly Reused Fields', color='#c0392b')
    ax.set_xticks(x)
    ax.set_xticklabels(abl_names, rotation=15, ha='right')
    ax.set_ylabel('Score / Count')
    ax.set_title('Ablation Study on System C (60 Challenge Scenarios)')
    ax.legend()
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / 'ablation_comparison.png', dpi=300)
    fig.savefig(CHARTS_DIR / 'ablation_comparison.svg')
    plt.close(fig)


def _write_report(all_rows, summaries, ablation_summaries):
    lines = [
        '# ClariX Context Reliability & Comparative Benchmark Report',
        '',
        '**Methodological Note:** All experiments were executed on **60 synthetic challenge scenarios** (`30` pairs × `2` CRM contexts × `3` systems = `180` rows) using identical inputs across all three systems. Results represent simulated proxy metrics, not human handling time or financial savings.',
        '',
        '## 1. Three-System Comparative Results (N = 60 per system)',
        '',
        '| System | Correct / 60 | Accuracy | Total Qs | Redundant Qs | Reused Fields | Incorrect Reuse | Missing Overlooked | Mean (ms) | Median (ms) | P95 (ms) | Peak Mem (KB) |',
        '| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |',
    ]
    for s in summaries:
        lines.append(
            f"| {s['system']} | {s['correct_decisions']}/{s['n']} | {s['accuracy']*100:.1f}% | "
            f"{s['total_questions']} | {s['redundant_questions']} | {s['reused_fields']} | "
            f"{s['incorrect_fields_reused']} | {s['missing_fields_overlooked']} | "
            f"{s['mean_latency_ms']:.4f} | {s['median_latency_ms']:.4f} | {s['p95_latency_ms']:.4f} | {s['peak_memory_kb']:.2f} |"
        )

    lines += [
        '',
        '## 2. Ablation Study Results (System C, N = 60 per variant)',
        '',
        '| Variant | Correct / 60 | Accuracy | Total Qs | Redundant Qs | Incorrect Reuse |',
        '| :--- | :---: | :---: | :---: | :---: | :---: |',
    ]
    for a in ablation_summaries:
        lines.append(
            f"| {a['system']} | {a['correct_decisions']}/{a['n']} | {a['accuracy']*100:.1f}% | "
            f"{a['total_questions']} | {a['redundant_questions']} | {a['incorrect_fields_reused']} |"
        )

    (OUT_DIR / 'context_reliability_report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
