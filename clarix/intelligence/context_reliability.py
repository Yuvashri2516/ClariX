"""Field-level CRM context reliability verification engine for ClariX.

Design rules:
1. Return one of: REUSE, CLARIFY, REVIEW, UNAVAILABLE per field and overall.
2. Enforce configurable per-field freshness policies (different expiration windows).
3. Never allow a numerical score to override identity, authorization, or contradictions.
4. Never treat stored CRM context as authorization for a financial transaction.
"""
from datetime import datetime, timezone

REUSE = 'REUSE'
CLARIFY = 'CLARIFY'
REVIEW = 'REVIEW'
UNAVAILABLE = 'UNAVAILABLE'

DEFAULT_FRESHNESS_POLICIES: dict[str, int] = {
    'order_id': 365,
    'product': 365,
    'delivery_preference': 30,
    'payment_status': 7,
    'refund_eligibility': 7,
    'replacement_eligibility': 7,
}

TRUSTED_SOURCES = {'CRM_SIM_CORE', 'CRM_PRIMARY', 'ORDER_SERVICE'}

TRANSACTION_RELEVANCE = {
    'refund': {'order_id', 'product', 'payment_status', 'refund_eligibility', 'amount', 'quantity'},
    'replacement': {'order_id', 'product', 'delivery_preference', 'replacement_eligibility', 'requested_variant', 'quantity'},
}


def assess_field_reliability(
    field_name: str,
    crm_record: dict | None,
    customer_fields: dict,
    requested_action: str | None = None,
    case_id: str | None = None,
    authorized: bool = True,
    service_available: bool = True,
    reference_time: datetime | None = None,
    freshness_policies: dict[str, int] | None = None,
    source_timestamps: dict[str, str] | None = None,
) -> dict:
    """Assess reliability of a single CRM field with structured reason codes."""
    policies = {**DEFAULT_FRESHNESS_POLICIES, **(freshness_policies or {})}
    ref = reference_time or datetime(2026, 12, 27, tzinfo=timezone.utc)

    # 1. Service availability & Authorization (hard gates)
    if not service_available:
        return {
            'field': field_name,
            'status': UNAVAILABLE,
            'reason_code': 'CRM_SERVICE_UNAVAILABLE',
            'reason': 'CRM context service is unavailable.',
            'evidence': 'service_available=False',
            'value': None,
        }
    if not authorized:
        return {
            'field': field_name,
            'status': UNAVAILABLE,
            'reason_code': 'UNAUTHORIZED_ACCESS',
            'reason': 'Caller is not authorized to access CRM context.',
            'evidence': 'authorized=False',
            'value': None,
        }
    if crm_record is None:
        return {
            'field': field_name,
            'status': UNAVAILABLE,
            'reason_code': 'CRM_RECORD_MISSING',
            'reason': 'No CRM record found for this case.',
            'evidence': 'crm_record=None',
            'value': None,
        }

    # 2. Customer identity check (hard gate)
    rec_case = crm_record.get('case_id')
    if case_id and rec_case and rec_case != case_id:
        return {
            'field': field_name,
            'status': REVIEW,
            'reason_code': 'CUSTOMER_IDENTITY_MISMATCH',
            'reason': f'CRM case_id ({rec_case}) does not match active case ({case_id}).',
            'evidence': f'expected={case_id}, got={rec_case}',
            'value': None,
        }

    # 3. Mandatory confirmation is NEVER sourced from CRM
    if field_name == 'confirmation':
        if customer_fields.get('confirmation') == 'confirmed':
            return {
                'field': field_name,
                'status': REUSE,
                'reason_code': 'CUSTOMER_EXPLICIT_CONFIRMATION',
                'reason': 'Customer explicitly confirmed in the current conversation.',
                'evidence': 'customer_fields.confirmation=confirmed',
                'value': 'confirmed',
            }
        return {
            'field': field_name,
            'status': CLARIFY,
            'reason_code': 'MANDATORY_CONFIRMATION_REQUIRED',
            'reason': 'Customer confirmation is mandatory and cannot be inferred from CRM.',
            'evidence': 'confirmation=missing',
            'value': None,
        }

    # 4. Transaction relevance check
    if requested_action in TRANSACTION_RELEVANCE and field_name not in TRANSACTION_RELEVANCE[requested_action]:
        return {
            'field': field_name,
            'status': UNAVAILABLE,
            'reason_code': 'NOT_RELEVANT_TO_ACTION',
            'reason': f'{field_name} is not required for {requested_action}.',
            'evidence': f'action={requested_action}',
            'value': None,
        }

    # Map CRM column name
    crm_col = 'verified_delivery_preference' if field_name == 'delivery_preference' else field_name
    raw_val = crm_record.get(crm_col)

    # 5. Multiple possible records check (multi-order or multi-item)
    if field_name == 'order_id' and str(crm_record.get('multiple_active_orders', '')).lower() == 'true':
        if 'order_id' not in customer_fields:
            return {
                'field': field_name,
                'status': CLARIFY,
                'reason_code': 'MULTIPLE_ACTIVE_ORDERS',
                'reason': 'Customer has multiple active orders; cannot safely pick one.',
                'evidence': 'multiple_active_orders=true',
                'value': None,
            }

    if field_name == 'product':
        item_count = int(crm_record.get('order_item_count') or 0)
        if item_count > 1 or '|' in str(raw_val or ''):
            if 'product' not in customer_fields:
                return {
                    'field': field_name,
                    'status': CLARIFY,
                    'reason_code': 'MULTIPLE_PRODUCTS_IN_ORDER',
                    'reason': 'Order contains multiple products; customer must specify which item.',
                    'evidence': f'order_item_count={item_count}, product={raw_val}',
                    'value': None,
                }

    # 6. Contradiction with customer-provided update (customer never silently overridden)
    if field_name in customer_fields:
        cust_val = str(customer_fields[field_name])
        if raw_val and str(raw_val).lower() not in ('unknown', 'none', '') and cust_val != str(raw_val):
            return {
                'field': field_name,
                'status': REVIEW if field_name in ('order_id', 'product') else CLARIFY,
                'reason_code': 'CONTRADICTS_CUSTOMER_STATEMENT',
                'reason': f'Customer stated {field_name}={cust_val}, conflicting with CRM ({raw_val}).',
                'evidence': f'customer={cust_val}, crm={raw_val}',
                'value': cust_val,
            }
        return {
            'field': field_name,
            'status': REUSE,
            'reason_code': 'VERIFIED_BY_CUSTOMER',
            'reason': f'Customer explicitly provided {field_name}.',
            'evidence': f'customer={cust_val}',
            'value': cust_val,
        }

    # 7. Missing value in CRM
    if not raw_val or str(raw_val).lower() in ('unknown', 'none', ''):
        return {
            'field': field_name,
            'status': CLARIFY,
            'reason_code': 'MISSING_IN_CRM',
            'reason': f'{field_name} is missing or unknown in CRM.',
            'evidence': f'{crm_col}={raw_val}',
            'value': None,
        }

    # 8. Source & verification status check
    src = str(crm_record.get('source_system') or 'CRM_SIM_CORE')
    if src not in TRUSTED_SOURCES:
        return {
            'field': field_name,
            'status': CLARIFY,
            'reason_code': 'UNTRUSTED_SOURCE_SYSTEM',
            'reason': f'Source system {src} is not in trusted CRM sources.',
            'evidence': f'source_system={src}',
            'value': None,
        }

    if str(crm_record.get('information_verified', '')).lower() != 'true':
        return {
            'field': field_name,
            'status': CLARIFY,
            'reason_code': 'UNVERIFIED_CRM_FIELD',
            'reason': f'CRM record is not verified for {field_name}.',
            'evidence': 'information_verified=false',
            'value': None,
        }

    # 9. Field-specific freshness check
    ts_str = (source_timestamps or {}).get(field_name) or crm_record.get('information_timestamp', '')
    if ts_str:
        ts = datetime.fromisoformat(str(ts_str).replace('Z', '+00:00'))
        age_days = (ref - ts).days
        max_days = policies.get(field_name, 30)
        if age_days > max_days:
            return {
                'field': field_name,
                'status': CLARIFY,
                'reason_code': 'STALE_CRM_FIELD',
                'reason': f'{field_name} is {age_days} days old (limit: {max_days} days).',
                'evidence': f'timestamp={ts_str}, age_days={age_days}, max_days={max_days}',
                'value': None,
            }

    return {
        'field': field_name,
        'status': REUSE,
        'reason_code': 'VERIFIED_FRESH_CRM_FIELD',
        'reason': f'{field_name} is verified, fresh, and from a trusted source.',
        'evidence': f'{crm_col}={raw_val}, source={src}',
        'value': str(raw_val),
    }


def verify_context_reliability(
    crm_record: dict | None,
    customer_fields: dict,
    requested_action: str | None = None,
    required_fields: list[str] | None = None,
    case_id: str | None = None,
    authorized: bool = True,
    service_available: bool = True,
    reference_time: datetime | None = None,
    freshness_policies: dict[str, int] | None = None,
    source_timestamps: dict[str, str] | None = None,
) -> dict:
    """Verify all required fields plus transaction eligibility & payment conflicts."""
    fields_to_check = required_fields or ['order_id', 'product', 'confirmation']
    assessments = {}
    reusable_fields = {}
    clarify_fields = []
    review_reasons = []

    for fname in fields_to_check:
        if fname == 'action':
            continue
        res = assess_field_reliability(
            field_name=fname,
            crm_record=crm_record,
            customer_fields=customer_fields,
            requested_action=requested_action,
            case_id=case_id,
            authorized=authorized,
            service_available=service_available,
            reference_time=reference_time,
            freshness_policies=freshness_policies,
            source_timestamps=source_timestamps,
        )
        assessments[fname] = res
        if res['status'] == REUSE:
            reusable_fields[fname] = res['value']
        elif res['status'] == CLARIFY:
            clarify_fields.append(fname)
        elif res['status'] == REVIEW:
            review_reasons.append(res['reason'])

    # Check payment & eligibility status when CRM is available and authorized
    if crm_record and authorized and service_available:
        pay = str(crm_record.get('payment_status') or '').lower()
        if pay in ('pending', 'failed', 'disputed'):
            review_reasons.append(f'Conflicting or incomplete payment status: {pay}')
        if requested_action == 'refund' and str(crm_record.get('refund_eligibility') or '').lower() in ('already_refunded', 'ineligible'):
            review_reasons.append(f"Refund eligibility: {crm_record.get('refund_eligibility')}")
        if requested_action == 'replacement' and str(crm_record.get('replacement_eligibility') or '').lower() == 'ineligible':
            review_reasons.append('Replacement eligibility: ineligible')

    if not service_available or not authorized:
        overall = UNAVAILABLE
    elif review_reasons:
        overall = REVIEW
    elif clarify_fields:
        overall = CLARIFY
    else:
        overall = REUSE

    return {
        'overall_status': overall,
        'reusable_fields': reusable_fields,
        'clarify_fields': clarify_fields,
        'review_reasons': review_reasons,
        'field_assessments': assessments,
    }


def clarify_with_reliability(
    message: str,
    crm_record: dict | None = None,
    case_id: str | None = None,
    authorized: bool = True,
    service_available: bool = True,
    reference_time: datetime | None = None,
    freshness_policies: dict[str, int] | None = None,
    source_timestamps: dict[str, str] | None = None,
    prior_questions: list[str] | None = None,
    ablation_flags: dict[str, bool] | None = None,
) -> dict:
    """System C: CRM-aware clarification backed by field-level reliability verification.

    Supports isolated ablation_flags for simulation experiments:
      - check_freshness (default True)
      - check_contradictions (default True)
      - check_relevance (default True)
      - check_duplicates (default True)
      - allow_crm_reuse (default True)
    """
    import time
    from .crm_clarification import (
        QUESTION_TEMPLATES,
        extract_customer_fields,
        get_required_fields,
    )

    t0 = time.perf_counter()
    flags = {
        'check_freshness': True,
        'check_contradictions': True,
        'check_relevance': True,
        'check_duplicates': True,
        'allow_crm_reuse': True,
        **(ablation_flags or {}),
    }

    cust = extract_customer_fields(message)
    lang = cust['language']
    templates = QUESTION_TEMPLATES.get(lang, QUESTION_TEMPLATES['en'])

    if cust['escalate']:
        return {
            'decision': 'REVIEW',
            'requested_action': None,
            'rejected_actions': [],
            'missing_fields': [],
            'reused_crm_fields': {},
            'question': None,
            'requires_human_review': True,
            'duplicate_question_blocked': False,
            'reliability': None,
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    if cust['is_enquiry']:
        return {
            'decision': 'ENQUIRY',
            'requested_action': None,
            'rejected_actions': cust['rejected'],
            'missing_fields': [],
            'reused_crm_fields': {},
            'question': templates['enquiry'],
            'requires_human_review': False,
            'duplicate_question_blocked': False,
            'reliability': None,
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    if cust['unsupported']:
        return {
            'decision': 'UNSUPPORTED',
            'requested_action': None,
            'rejected_actions': [],
            'missing_fields': [],
            'reused_crm_fields': {},
            'question': None,
            'requires_human_review': False,
            'duplicate_question_blocked': False,
            'reliability': None,
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    cust_fields = dict(cust['fields'])
    action = cust_fields.get('action')
    required = get_required_fields(action, variant_needed=cust['variant_needed'])

    # Handle partial refund / missing quantity cues
    lower_msg = message.casefold()
    if 'partial' in lower_msg and 'amount' not in required:
        required.insert(-1, 'amount')
    if ('quantity' in lower_msg or 'pieces' in lower_msg) and 'quantity' not in required:
        required.insert(-1, 'quantity')

    eff_crm = crm_record if flags['allow_crm_reuse'] else None
    eff_policies = freshness_policies if flags['check_freshness'] else {k: 999999 for k in DEFAULT_FRESHNESS_POLICIES}
    eff_action = action if flags['check_relevance'] else None

    rel = verify_context_reliability(
        crm_record=eff_crm,
        customer_fields=cust_fields,
        requested_action=eff_action,
        required_fields=required,
        case_id=case_id,
        authorized=authorized,
        service_available=service_available,
        reference_time=reference_time,
        freshness_policies=eff_policies,
        source_timestamps=source_timestamps,
    )

    review_reasons = list(rel['review_reasons'])
    if not flags['check_contradictions']:
        review_reasons = [
            r for r in review_reasons
            if 'conflict' not in r.lower() and 'eligibility' not in r.lower() and 'payment' not in r.lower()
        ]

    reused_crm = {
        k: v for k, v in rel['reusable_fields'].items()
        if k not in cust_fields and k != 'confirmation'
    }
    # An unavailable CRM cannot satisfy a required field. Ask for required
    # details rather than treating an empty reusable-field set as complete.
    missing = list(rel['clarify_fields'])
    if rel['overall_status'] == UNAVAILABLE:
        for field_name in required:
            if field_name not in cust_fields and field_name not in missing:
                missing.append(field_name)
    if action is None and 'action' not in missing:
        missing.insert(0, 'action')

    if review_reasons:
        decision = 'REVIEW'
        question = None
        requires_review = True
    elif cust['ambiguous_action']:
        decision = 'CLARIFY'
        question = templates['action']
        requires_review = False
    elif missing:
        decision = 'CLARIFY'
        target = missing[0]
        question = templates.get(target, f'Please provide {target}.')
        requires_review = False
    else:
        decision = 'READY_FOR_CONFIRMATION_CHECK'
        question = None
        requires_review = False

    dup_blocked = False
    if flags['check_duplicates'] and question and prior_questions and question in prior_questions:
        dup_blocked = True
        decision = 'REVIEW'
        question = None
        requires_review = True

    return {
        'decision': decision,
        'requested_action': action,
        'rejected_actions': cust['rejected'],
        'missing_fields': missing,
        'reused_crm_fields': reused_crm,
        'question': question,
        'requires_human_review': requires_review,
        'duplicate_question_blocked': dup_blocked,
        'reliability': rel,
        'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
    }
