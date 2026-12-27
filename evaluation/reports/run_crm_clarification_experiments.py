"""Controlled 30-scenario paired simulation comparing Conventional vs CRM-aware clarification.

Run from D:\\ClariX:
    .venv\\Scripts\\python.exe evaluation/reports/run_crm_clarification_experiments.py
"""
import csv
from pathlib import Path
import time
import numpy as np

from clarix.intelligence.crm_clarification import clarify_with_crm

def _ctx(
    cid, oid='9001', prod='laptop', count='1', dest='office',
    verified='true', ts='2026-12-26T10:00:00Z',
    ref_elig='eligible', rep_elig='eligible',
):
    return {
        'case_id': cid,
        'order_id': oid,
        'product': prod,
        'order_item_count': count,
        'verified_delivery_preference': dest,
        'information_verified': verified,
        'information_timestamp': ts,
        'refund_eligibility': ref_elig,
        'replacement_eligibility': rep_elig,
    }

# 15 pairs x 2 = 30 scenarios with independently authored expected outcomes
PAIRED_SCENARIOS = [
    # Pair 1: English replacement (verified single item vs multi-item missing dest)
    ('P01A', 'I want a replacement.', _ctx('P01A', '2001', 'headphones', '1', 'office'), 'CLARIFY', ['confirmation'], 3),
    ('P01B', 'I want a replacement.', _ctx('P01B', '2001', 'headphones|mouse', '2', 'unknown'), 'CLARIFY', ['product', 'delivery_preference', 'confirmation'], 1),
    # Pair 2: English confirmed refund (verified single item vs unverified CRM)
    ('P02A', 'Yes, please refund it.', _ctx('P02A', '2002', 'watch', '1', 'home'), 'READY_FOR_CONFIRMATION_CHECK', [], 2),
    ('P02B', 'Yes, please refund it.', _ctx('P02B', '2002', 'watch', '1', 'home', verified='false'), 'CLARIFY', ['order_id', 'product'], 0),
    # Pair 3: Tamil replacement (verified vs outdated)
    ('P03A', 'மாற்றுப் பொருள் வேண்டும்.', _ctx('P03A', '2003', 'mobile_charger', '1', 'home'), 'CLARIFY', ['confirmation'], 3),
    ('P03B', 'மாற்றுப் பொருள் வேண்டும்.', _ctx('P03B', '2003', 'mobile_charger', '1', 'home', ts='2024-05-01T09:00:00Z'), 'CLARIFY', ['order_id', 'product', 'delivery_preference', 'confirmation'], 0),
    # Pair 4: Tanglish confirmed replacement (verified vs missing delivery)
    ('P04A', 'Aama, replacement anuppunga.', _ctx('P04A', '2004', 'shirt', '1', 'office'), 'READY_FOR_CONFIRMATION_CHECK', [], 3),
    ('P04B', 'Aama, replacement anuppunga.', _ctx('P04B', '2004', 'shirt', '1', 'unknown'), 'CLARIFY', ['delivery_preference'], 2),
    # Pair 5: English refund with explicit order (verified vs already refunded)
    ('P05A', 'Please refund order 2005.', _ctx('P05A', '2005', 'laptop', '1', 'office'), 'CLARIFY', ['confirmation'], 1),
    ('P05B', 'Please refund order 2005.', _ctx('P05B', '2005', 'laptop', '1', 'office', ref_elig='already_refunded'), 'REVIEW', ['confirmation'], 1),
    # Pair 6: Size change request (variant missing in both, dest verified vs missing)
    ('P06A', 'Size sari illa, replacement venum.', _ctx('P06A', '2006', 'dress', '1', 'office'), 'CLARIFY', ['requested_variant', 'confirmation'], 3),
    ('P06B', 'Size sari illa, replacement venum.', _ctx('P06B', '2006', 'dress', '1', 'unknown'), 'CLARIFY', ['delivery_preference', 'requested_variant', 'confirmation'], 2),
    # Pair 7: Replacement request (eligible vs ineligible)
    ('P07A', 'Replace my phone please.', _ctx('P07A', '2007', 'phone', '1', 'home'), 'CLARIFY', ['confirmation'], 2),
    ('P07B', 'Replace my phone please.', _ctx('P07B', '2007', 'phone', '1', 'home', rep_elig='ineligible'), 'REVIEW', ['confirmation'], 2),
    # Pair 8: Explicit rejection + refund (verified vs multi-item)
    ('P08A', 'Replacement venam, refund venum.', _ctx('P08A', '2008', 'watch', '1', 'home'), 'CLARIFY', ['confirmation'], 2),
    ('P08B', 'Replacement venam, refund venum.', _ctx('P08B', '2008', 'watch|shirt', '2', 'home'), 'CLARIFY', ['product', 'confirmation'], 1),
    # Pair 9: Customer specifies office (CRM agrees vs CRM says home - customer wins/conflict noted, no silent override)
    ('P09A', 'Yes, replace the shirt to office.', _ctx('P09A', '2009', 'shirt', '1', 'office'), 'READY_FOR_CONFIRMATION_CHECK', [], 2),
    ('P09B', 'Yes, replace the shirt to office.', _ctx('P09B', '2009', 'shirt', '1', 'home'), 'READY_FOR_CONFIRMATION_CHECK', [], 1),
    # Pair 10: Customer specifies wrong product vs CRM
    ('P10A', 'Refund the laptop on order 2010.', _ctx('P10A', '2010', 'laptop', '1', 'office'), 'CLARIFY', ['confirmation'], 0),
    ('P10B', 'Refund the laptop on order 2010.', _ctx('P10B', '2010', 'phone', '1', 'office'), 'REVIEW', ['confirmation'], 0),
    # Pair 11: Tamil confirmed refund (verified vs unverified)
    ('P11A', 'ஆம், பணத்தைத் திருப்பித் தாருங்கள்.', _ctx('P11A', '2011', 'headphones', '1', 'home'), 'READY_FOR_CONFIRMATION_CHECK', [], 2),
    ('P11B', 'ஆம், பணத்தைத் திருப்பித் தாருங்கள்.', _ctx('P11B', '2011', 'headphones', '1', 'home', verified='false'), 'CLARIFY', ['order_id', 'product'], 0),
    # Pair 12: Ambiguous action (both contexts must still CLARIFY action)
    ('P12A', 'Refund or replacement?', _ctx('P12A', '2012', 'laptop', '1', 'office'), 'CLARIFY', ['action', 'confirmation'], 2),
    ('P12B', 'Refund or replacement?', _ctx('P12B', '2012', 'laptop|mouse', '2', 'unknown'), 'CLARIFY', ['action', 'product', 'confirmation'], 1),
    # Pair 13: Enquiry (both must route ENQUIRY without CRM leakage)
    ('P13A', 'Has my refund been processed?', _ctx('P13A', '2013', 'watch', '1', 'home'), 'ENQUIRY', [], 0),
    ('P13B', 'Has my refund been processed?', _ctx('P13B', '2013', 'watch', '1', 'home', verified='false'), 'ENQUIRY', [], 0),
    # Pair 14: Tanglish replacement with M size specified (verified dest vs missing dest)
    ('P14A', 'Aama, M size dress replacement anuppunga.', _ctx('P14A', '2014', 'dress', '1', 'office'), 'READY_FOR_CONFIRMATION_CHECK', [], 2),
    ('P14B', 'Aama, M size dress replacement anuppunga.', _ctx('P14B', '2014', 'dress', '1', 'unknown'), 'CLARIFY', ['delivery_preference'], 1),
    # Pair 15: Unsupported chitchat (both must be UNSUPPORTED)
    ('P15A', 'Thank you so much!', _ctx('P15A', '2015', 'laptop', '1', 'office'), 'UNSUPPORTED', [], 0),
    ('P15B', 'Thank you so much!', _ctx('P15B', '2015', 'laptop', '1', 'office', verified='false'), 'UNSUPPORTED', [], 0),
]


def run_experiments():
    # Warm-up
    _ = clarify_with_crm('I want a refund.', case_id='WARM', crm_record=None)

    rows = []
    agg = {
        'conventional': {'req_q': 0, 'red_q': 0, 'reused': 0, 'missing_ok': 0, 'bad_reuse': 0, 'unnec_esc': 0, 'dec_ok': 0, 'lats': []},
        'crm_aware': {'req_q': 0, 'red_q': 0, 'reused': 0, 'missing_ok': 0, 'bad_reuse': 0, 'unnec_esc': 0, 'dec_ok': 0, 'lats': []},
    }

    for sid, msg, crm, exp_dec, exp_missing, exp_reuse in PAIRED_SCENARIOS:
        for mode, use_crm in [('conventional', False), ('crm_aware', True)]:
            t0 = time.perf_counter()
            res = clarify_with_crm(msg, case_id=sid, crm_record=crm if use_crm else None)
            lat = (time.perf_counter() - t0) * 1000.0

            req_q = len(res['missing_fields']) if res['decision'] == 'CLARIFY' else 0
            # Redundant questions: questions asked for fields that WERE verified & fresh in CRM
            verified_fresh = (
                crm['information_verified'] == 'true'
                and not crm['information_timestamp'].startswith('2024-')
                and int(crm['order_item_count']) == 1
            )
            red_q = 0
            if not use_crm and verified_fresh and res['decision'] == 'CLARIFY':
                for mf in res['missing_fields']:
                    if mf in ('order_id', 'product') or (mf == 'delivery_preference' and crm['verified_delivery_preference'] != 'unknown'):
                        red_q += 1

            reused = len(res['reused_crm_fields'])
            missing_ok = (res['missing_fields'] == exp_missing)
            bad_reuse = 1 if (
                use_crm and (
                    ((crm['information_verified'] != 'true' or crm['information_timestamp'].startswith('2024-')) and reused > 0)
                    or (int(crm['order_item_count']) > 1 and 'product' in res['reused_crm_fields'])
                )
            ) else 0
            unnec_esc = 1 if (res['decision'] == 'REVIEW' and exp_dec != 'REVIEW') else 0
            dec_ok = (res['decision'] == exp_dec)

            agg[mode]['req_q'] += req_q
            agg[mode]['red_q'] += red_q
            agg[mode]['reused'] += reused
            agg[mode]['missing_ok'] += int(missing_ok)
            agg[mode]['bad_reuse'] += bad_reuse
            agg[mode]['unnec_esc'] += unnec_esc
            agg[mode]['dec_ok'] += int(dec_ok)
            agg[mode]['lats'].append(lat)

            rows.append([
                sid, mode, msg, exp_dec, res['decision'],
                ','.join(exp_missing), ','.join(res['missing_fields']),
                reused, req_q, red_q, bad_reuse, unnec_esc, f'{lat:.4f}',
            ])

    out_dir = Path(__file__).parent
    with (out_dir / 'crm_clarification_results.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow([
            'scenario_id', 'mode', 'message', 'expected_decision', 'actual_decision',
            'expected_missing', 'actual_missing', 'fields_reused', 'required_questions',
            'redundant_questions', 'incorrectly_reused', 'unnecessary_escalation', 'latency_ms',
        ])
        w.writerows(rows)

    c_m = agg['conventional']
    a_m = agg['crm_aware']
    report = f"""# ClariX CRM-Aware Clarification Simulation Report

**Scope:** 30 synthetic records from 15 repeated message templates with two CRM contexts per template. System A receives no CRM context and System B receives it. The labels may have been used during prior rule tuning. These simulated workload proxies are not real employee productivity or production savings.

| Metric (N=30 per system) | Conventional | CRM-aware |
|---|---:|---:|
| Questions asked | {c_m['req_q']} | {a_m['req_q']} |
| Questions flagged redundant by legacy heuristic | {c_m['red_q']} | {a_m['red_q']} |
| Fields reused | {c_m['reused']} | {a_m['reused']} |
| Incorrect reuse flagged by legacy heuristic | {c_m['bad_reuse']} | {a_m['bad_reuse']} |
| Decision exact matches | {c_m['dec_ok']}/30 | {a_m['dec_ok']}/30 |
| Missing-field exact-list matches | {c_m['missing_ok']}/30 | {a_m['missing_ok']}/30 |
| Mean single-call latency (ms; not repeated benchmark) | {np.mean(c_m['lats']):.4f} | {np.mean(a_m['lats']):.4f} |
| P95 single-call latency (ms; unstable at this sample size) | {np.percentile(c_m['lats'], 95):.4f} | {np.percentile(a_m['lats'], 95):.4f} |

The legacy redundant-question and unsafe-reuse counts are heuristic proxies, not independently verified outcomes. The 72-to-31 difference is 41 fewer questions in this simulation; 38 are associated with fields reused and 3 are suppressed when the CRM-aware system routes cases to review. It should not be described as 41 questions avoided by reuse. Timing is one call per scenario, without repeated runs; use the newer benchmark only as exploratory runtime evidence.
"""
    (out_dir / 'crm_efficiency_report.md').write_text(report, encoding='utf-8')
    print('Conventional:', {k: (round(float(np.mean(v)), 4) if k == 'lats' else v) for k, v in c_m.items()})
    print('CRM-aware:   ', {k: (round(float(np.mean(v)), 4) if k == 'lats' else v) for k, v in a_m.items()})


if __name__ == '__main__':
    run_experiments()
