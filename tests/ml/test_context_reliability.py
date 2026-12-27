"""Boundary and failure tests for field-level CRM context reliability."""
from datetime import datetime, timezone

from clarix.intelligence.context_reliability import (
    CLARIFY,
    REUSE,
    REVIEW,
    UNAVAILABLE,
    assess_field_reliability,
    clarify_with_reliability,
    verify_context_reliability,
)


def _rec(**overrides):
    base = {
        'case_id': 'C100',
        'order_id': '5001',
        'product': 'laptop',
        'order_item_count': '1',
        'verified_delivery_preference': 'office',
        'information_verified': 'true',
        'information_timestamp': '2026-12-20T10:00:00Z',
        'payment_status': 'paid',
        'refund_eligibility': 'eligible',
        'replacement_eligibility': 'eligible',
        'source_system': 'CRM_SIM_CORE',
        'multiple_active_orders': 'false',
    }
    base.update(overrides)
    return base


def test_per_field_freshness_delivery_stale_while_order_fresh():
    # 45 days old: delivery_preference (30d limit) -> CLARIFY, order_id (365d limit) -> REUSE
    rec = _rec(information_timestamp='2026-11-10T10:00:00Z')
    ref = datetime(2026, 12, 27, tzinfo=timezone.utc)
    r_del = assess_field_reliability('delivery_preference', rec, {}, 'replacement', 'C100', reference_time=ref)
    r_ord = assess_field_reliability('order_id', rec, {}, 'replacement', 'C100', reference_time=ref)
    assert r_del['status'] == CLARIFY
    assert r_del['reason_code'] == 'STALE_CRM_FIELD'
    assert r_ord['status'] == REUSE


def test_unauthorized_access_returns_unavailable():
    res = verify_context_reliability(_rec(), {}, 'refund', ['order_id', 'product', 'confirmation'], 'C100', authorized=False)
    assert res['overall_status'] == UNAVAILABLE
    assert res['reusable_fields'] == {}


def test_service_unavailable_returns_unavailable():
    res = verify_context_reliability(_rec(), {}, 'refund', ['order_id', 'product', 'confirmation'], 'C100', service_available=False)
    assert res['overall_status'] == UNAVAILABLE


def test_identity_mismatch_triggers_review():
    res = assess_field_reliability('order_id', _rec(case_id='OTHER'), {}, 'refund', 'C100')
    assert res['status'] == REVIEW
    assert res['reason_code'] == 'CUSTOMER_IDENTITY_MISMATCH'


def test_untrusted_source_system_rejected():
    res = assess_field_reliability('order_id', _rec(source_system='CRM_SIM_LEGACY'), {}, 'refund', 'C100')
    assert res['status'] == CLARIFY
    assert res['reason_code'] == 'UNTRUSTED_SOURCE_SYSTEM'


def test_multiple_active_orders_triggers_clarify():
    res = assess_field_reliability('order_id', _rec(multiple_active_orders='true'), {}, 'refund', 'C100')
    assert res['status'] == CLARIFY
    assert res['reason_code'] == 'MULTIPLE_ACTIVE_ORDERS'


def test_payment_pending_triggers_review():
    res = verify_context_reliability(_rec(payment_status='pending'), {}, 'refund', ['order_id', 'product', 'confirmation'], 'C100')
    assert res['overall_status'] == REVIEW
    assert any('payment status' in r.lower() for r in res['review_reasons'])


def test_delivery_preference_irrelevant_for_refund():
    res = assess_field_reliability('delivery_preference', _rec(), {}, 'refund', 'C100')
    assert res['status'] == UNAVAILABLE
    assert res['reason_code'] == 'NOT_RELEVANT_TO_ACTION'


def test_repeated_question_escalates_to_review():
    res = clarify_with_reliability(
        'I want a replacement.',
        crm_record=_rec(),
        case_id='C100',
        prior_questions=['Please confirm that you want us to proceed with this request.'],
    )
    assert res['decision'] == 'REVIEW'
    assert res['duplicate_question_blocked'] is True


def test_partial_refund_requires_amount():
    res = clarify_with_reliability('Please issue a partial refund for order 5001 laptop.', crm_record=_rec(), case_id='C100')
    assert res['decision'] == 'CLARIFY'
    assert 'amount' in res['missing_fields']


def test_unavailable_crm_requests_required_fields_instead_of_ready():
    result = clarify_with_reliability(
        'I want a replacement.', crm_record=None, case_id='C100', service_available=False
    )
    assert result['decision'] == 'CLARIFY'
    assert {'order_id', 'product', 'delivery_preference', 'confirmation'}.issubset(
        set(result['missing_fields'])
    )


def test_unauthorized_crm_requests_required_fields_instead_of_ready():
    result = clarify_with_reliability(
        'I want a replacement.', crm_record=_rec(), case_id='C100', authorized=False
    )
    assert result['decision'] == 'CLARIFY'
    assert {'order_id', 'product', 'delivery_preference', 'confirmation'}.issubset(
        set(result['missing_fields'])
    )
