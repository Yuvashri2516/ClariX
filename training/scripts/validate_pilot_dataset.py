"""Enhanced semantic & schema validation for ClariX_Pilot_180.xlsx.

Run from D:\\ClariX:
    .venv\\Scripts\\python.exe training/scripts/validate_pilot_dataset.py --path datasets/annotated/ClariX_Pilot_180_annotated_C001_C006.xlsx

Note: Automated validation catches structural and rule-expressible semantic
inconsistencies, but cannot establish complete linguistic or pragmatic correctness;
human review is still required.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

import openpyxl

VALID_SPEECH_ACTS = {'request', 'enquiry', 'correction', 'unclear'}
VALID_REQUESTED_ACTIONS = {'refund', 'replacement', 'none', 'unclear'}
VALID_REJECTED_ACTIONS = {'refund', 'replacement', 'none', 'unclear', 'both'}
VALID_RESPONSES = {'MATCH', 'BLOCK', 'CLARIFY', 'REVIEW', 'ENQUIRY'}
VALID_LANGUAGES = {'English', 'Tamil', 'Tanglish'}
VALID_REVIEW_STATUSES = {'Unwritten', 'Draft', 'Reviewed', 'Disputed', 'Resolved'}
VALID_YES_NO = {'yes', 'no'}
VALID_CONFIRMATION = {'confirmed', 'unconfirmed', 'partial', 'invalidated'}
VALID_RISK = {'low', 'medium', 'high'}
TAMIL_CHAR_RE = re.compile(r'[\u0B80-\u0BFF]')
NEG_CUES_RE = re.compile(r'\b(?:no|not|never|don\'?t|do not|venam|vendam|vendaam)\b|வேண்டாம்|வேணாம்', re.IGNORECASE)


def validate_workbook(workbook_path: Path) -> dict:
    """Validate Pilot sheet schema and semantic consistency."""
    wb = openpyxl.load_workbook(workbook_path, data_only=True)
    if 'Pilot' not in wb.sheetnames:
        raise ValueError("Missing 'Pilot' worksheet.")
    ws = wb['Pilot']

    headers = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
    col_idx = {h: i + 1 for i, h in enumerate(headers) if h}

    errors: list[str] = []
    warnings: list[str] = []
    seen_case_ids: set[str] = set()
    seen_messages: dict[str, str] = {}
    family_challenges: dict[str, set[str]] = defaultdict(set)

    total_records = 0
    annotated_records = 0
    pending_records = 0
    lang_counts: Counter = Counter()
    intent_counts: Counter = Counter()
    decision_counts: Counter = Counter()

    def get(row_num: int, name: str):
        idx = col_idx.get(name)
        return ws.cell(row=row_num, column=idx).value if idx else None

    for row_idx in range(2, ws.max_row + 1):
        case_id = get(row_idx, 'Case ID')
        if case_id is None:
            continue

        total_records += 1
        case_str = str(case_id).strip()
        challenge = get(row_idx, 'Challenge')
        language = get(row_idx, 'Language')
        earlier_turns = get(row_idx, 'Earlier turns')
        latest_msg = get(row_idx, 'Latest message')
        speech_act = get(row_idx, 'Speech act')
        req_action = get(row_idx, 'Requested action')
        rej_action = get(row_idx, 'Rejected action')
        agent_proposal = get(row_idx, 'Agent proposal')
        expected_resp = get(row_idx, 'Expected response')
        evidence = get(row_idx, 'Evidence')
        next_question = get(row_idx, 'Next question')
        family_id = get(row_idx, 'Family ID')
        writer_id = get(row_idx, 'Writer ID')
        review_status = get(row_idx, 'Review status')

        if case_str in seen_case_ids:
            errors.append(f'Row {row_idx} ({case_str}): Duplicate Case ID.')
        seen_case_ids.add(case_str)

        if language not in VALID_LANGUAGES:
            errors.append(f'Row {row_idx} ({case_str}): Invalid language label {language!r}.')

        if review_status not in VALID_REVIEW_STATUSES:
            errors.append(f'Row {row_idx} ({case_str}): Invalid review status {review_status!r}.')

        if review_status == 'Unwritten':
            pending_records += 1
            continue

        annotated_records += 1
        lang_counts[language] += 1
        if req_action:
            intent_counts[req_action] += 1
        if expected_resp:
            decision_counts[expected_resp] += 1

        # Mandatory core fields
        for col_name, col_val in [
            ('Challenge', challenge),
            ('Earlier turns', earlier_turns),
            ('Latest message', latest_msg),
            ('Speech act', speech_act),
            ('Requested action', req_action),
            ('Rejected action', rej_action),
            ('Agent proposal', agent_proposal),
            ('Expected response', expected_resp),
            ('Evidence', evidence),
            ('Next question', next_question),
            ('Family ID', family_id),
            ('Writer ID', writer_id),
        ]:
            if col_val is None or str(col_val).strip() == '':
                errors.append(f'Row {row_idx} ({case_str}): Missing mandatory field {col_name}.')

        # Domain checks
        if speech_act not in VALID_SPEECH_ACTS:
            errors.append(f'Row {row_idx} ({case_str}): Invalid Speech act {speech_act!r}.')
        if req_action not in VALID_REQUESTED_ACTIONS:
            errors.append(f'Row {row_idx} ({case_str}): Invalid Requested action {req_action!r}.')
        if rej_action not in VALID_REJECTED_ACTIONS:
            errors.append(f'Row {row_idx} ({case_str}): Invalid Rejected action {rej_action!r}.')
        if expected_resp not in VALID_RESPONSES:
            errors.append(f'Row {row_idx} ({case_str}): Invalid Expected response {expected_resp!r}.')

        # Provenance & review status checks
        if str(writer_id or '').strip() == 'AI_GENERATED' and review_status in ('Reviewed', 'Resolved'):
            warnings.append(
                f'Row {row_idx} ({case_str}): AI_GENERATED record marked as {review_status}; confirm independent human review.'
            )

        # Extended schema fields
        product = get(row_idx, 'product')
        order_id = get(row_idx, 'order_id')
        delivery_pref = get(row_idx, 'delivery_preference')
        req_variant = get(row_idx, 'requested_variant')
        missing_fields = get(row_idx, 'missing_fields')
        neg_present = get(row_idx, 'negation_present')
        intent_changed = get(row_idx, 'intent_changed')
        clar_req = get(row_idx, 'clarification_required')
        conf_status = get(row_idx, 'confirmation_status')
        risk_level = get(row_idx, 'risk_level')

        if neg_present not in VALID_YES_NO:
            errors.append(f'Row {row_idx} ({case_str}): Invalid negation_present {neg_present!r}.')
        if intent_changed not in VALID_YES_NO:
            errors.append(f'Row {row_idx} ({case_str}): Invalid intent_changed {intent_changed!r}.')
        if clar_req not in VALID_YES_NO:
            errors.append(f'Row {row_idx} ({case_str}): Invalid clarification_required {clar_req!r}.')
        if conf_status not in VALID_CONFIRMATION:
            errors.append(f'Row {row_idx} ({case_str}): Invalid confirmation_status {conf_status!r}.')
        if risk_level not in VALID_RISK:
            errors.append(f'Row {row_idx} ({case_str}): Invalid risk_level {risk_level!r}.')

        # Semantic check 1: Conflicting requested & rejected actions
        if req_action in ('refund', 'replacement') and (req_action == rej_action or rej_action == 'both'):
            errors.append(
                f'Row {row_idx} ({case_str}): Explicit rejection ({rej_action}) conflicts with requested action ({req_action}).'
            )

        # Semantic check 2: MATCH consistency
        conv_text = f"{earlier_turns or ''}\n{latest_msg or ''}"
        prop_lower = str(agent_proposal or '').casefold()
        if expected_resp == 'MATCH':
            if req_action not in ('refund', 'replacement'):
                errors.append(f'Row {row_idx} ({case_str}): MATCH requires a clear requested action.')
            if conf_status != 'confirmed':
                errors.append(f'Row {row_idx} ({case_str}): MATCH without required confirmation (status={conf_status!r}).')
            if str(missing_fields or 'none').strip().lower() != 'none':
                errors.append(f'Row {row_idx} ({case_str}): MATCH with missing mandatory fields ({missing_fields}).')
            if str(product or 'unknown').strip().lower() in ('unknown', ''):
                errors.append(f'Row {row_idx} ({case_str}): Unsupported order/item scope assumption (product=unknown) for MATCH.')
            if str(order_id or 'unknown').strip().lower() in ('unknown', ''):
                errors.append(f'Row {row_idx} ({case_str}): MATCH missing order_id.')
            if req_action == 'replacement' and str(delivery_pref or 'unknown').strip().lower() in ('unknown', 'none', ''):
                errors.append(f'Row {row_idx} ({case_str}): Replacement MATCH missing delivery_preference.')
            if req_action == 'refund' and 'refund' not in prop_lower:
                errors.append(f'Row {row_idx} ({case_str}): MATCH proposal does not mention refund.')
            if req_action == 'replacement' and 'replac' not in prop_lower:
                errors.append(f'Row {row_idx} ({case_str}): MATCH proposal does not mention replacement.')
            if re.search(r'\bsize\b', conv_text, re.IGNORECASE) and req_action == 'replacement':
                if str(req_variant or 'unknown').strip().lower() in ('unknown', 'none', ''):
                    errors.append(
                        f'Row {row_idx} ({case_str}): Size change requested without replacement variant; cannot be MATCH.'
                    )

        # Semantic check 3: BLOCK consistency
        if expected_resp == 'BLOCK':
            has_contradiction = (
                (rej_action == 'refund' and 'refund' in prop_lower)
                or (rej_action == 'replacement' and 'replac' in prop_lower)
                or (req_action == 'refund' and 'replac' in prop_lower)
                or (req_action == 'replacement' and 'refund' in prop_lower)
            )
            if not has_contradiction:
                errors.append(f'Row {row_idx} ({case_str}): BLOCK without a supported contradiction in Agent proposal.')

        # Semantic check 4: CLARIFY consistency
        if expected_resp == 'CLARIFY':
            if not next_question or str(next_question).strip().lower() == 'none':
                errors.append(f'Row {row_idx} ({case_str}): CLARIFY without a clarification question.')
            if clar_req != 'yes':
                errors.append(f'Row {row_idx} ({case_str}): CLARIFY must set clarification_required=yes.')

        # Semantic check 5: Evidence substring & negation alignment
        ev_str = str(evidence or '').strip()
        if not ev_str or ev_str.lower() == 'none':
            errors.append(f'Row {row_idx} ({case_str}): Missing supporting evidence.')
        elif ev_str not in conv_text:
            errors.append(f'Row {row_idx} ({case_str}): Evidence {ev_str!r} not found verbatim in conversation.')

        if neg_present == 'yes' and not NEG_CUES_RE.search(ev_str):
            warnings.append(
                f'Row {row_idx} ({case_str}): negation_present=yes, but Evidence lacks explicit negation keyword; verify.'
            )
        if rej_action in ('refund', 'replacement') and neg_present != 'yes':
            errors.append(f'Row {row_idx} ({case_str}): Rejected action present but negation_present != yes.')

        # Duplicate customer messages & family consistency
        msg_norm = str(latest_msg or '').strip().casefold()
        if msg_norm in seen_messages:
            errors.append(f'Row {row_idx} ({case_str}): Duplicate Latest message also seen in {seen_messages[msg_norm]}.')
        else:
            seen_messages[msg_norm] = case_str

        if family_id:
            family_challenges[str(family_id)].add(str(challenge))

        if language == 'Tamil' and not TAMIL_CHAR_RE.search(str(latest_msg or '')):
            errors.append(f'Row {row_idx} ({case_str}): Tamil row lacks Tamil Unicode characters.')

    for fam, chals in family_challenges.items():
        if len(chals) > 1:
            warnings.append(f'Family {fam} spans multiple challenge categories ({sorted(chals)}); verify grouping.')

    return {
        'total_records': total_records,
        'annotated_records': annotated_records,
        'pending_records': pending_records,
        'language_distribution': dict(lang_counts),
        'intent_distribution': dict(intent_counts),
        'decision_distribution': dict(decision_counts),
        'errors': errors,
        'warnings': warnings,
    }


def main():
    parser = argparse.ArgumentParser(description='Validate ClariX_Pilot_180.xlsx')
    parser.add_argument(
        '--path',
        default='datasets/annotated/ClariX_Pilot_180.xlsx',
        help='Path to the pilot workbook',
    )
    args = parser.parse_args()
    res = validate_workbook(Path(args.path))

    print(f"Total records:     {res['total_records']}")
    print(f"Annotated records: {res['annotated_records']}")
    print(f"Pending records:   {res['pending_records']}")
    print(f"Languages:         {res['language_distribution']}")
    print(f"Intents:           {res['intent_distribution']}")
    print(f"Decisions:         {res['decision_distribution']}")
    print(f"Validation errors: {len(res['errors'])}")
    for err in res['errors']:
        print('  [ERROR]', err)
    print(f"Human-review warnings: {len(res['warnings'])}")
    for w in res['warnings']:
        print('  [WARN]', w)

    sys.exit(1 if res['errors'] else 0)


if __name__ == '__main__':
    main()
