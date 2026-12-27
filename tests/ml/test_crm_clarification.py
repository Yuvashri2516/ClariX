"""Automated tests for CRM-aware minimum necessary clarification."""
import pytest

from clarix.intelligence.crm_clarification import clarify_with_crm, load_crm_contexts


@pytest.fixture(scope='module')
def crm_store():
    return load_crm_contexts()


def test_complete_crm_context_with_confirmation(crm_store):
    res = clarify_with_crm(
        'Yes, please proceed with the replacement.',
        case_id='CASE001',
        crm_store=crm_store,
    )
    assert res['decision'] == 'READY_FOR_CONFIRMATION_CHECK'
    assert res['missing_fields'] == []
    assert res['reused_crm_fields'] == {
        'order_id': '2051',
        'product': 'headphones',
        'delivery_preference': 'office',
    }


def test_missing_crm_context_falls_back_to_clarify():
    res = clarify_with_crm('I want a replacement.', case_id='UNKNOWN_CASE', crm_record=None)
    assert res['decision'] == 'CLARIFY'
    assert 'order_id' in res['missing_fields']
    assert res['reused_crm_fields'] == {}


def test_verified_information_reuse_prevents_redundant_questions(crm_store):
    res = clarify_with_crm('I want a replacement.', case_id='CASE001', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert res['missing_fields'] == ['confirmation']
    assert res['field_sources']['order_id'] == 'crm_verified'
    assert res['field_sources']['product'] == 'crm_verified'


def test_unverified_crm_information_rejected(crm_store):
    # CASE005 has information_verified=false
    res = clarify_with_crm('Yes, please refund it.', case_id='CASE005', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert res['reused_crm_fields'] == {}
    assert 'order_id' in res['missing_fields']
    assert 'product' in res['missing_fields']


def test_outdated_crm_records_not_reused(crm_store):
    # CASE012 has information_timestamp=2025-01-10 (> 90 days old)
    res = clarify_with_crm('I want a replacement.', case_id='CASE012', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert res['reused_crm_fields'] == {}
    assert set(res['outdated_fields']) >= {'order_id', 'product', 'delivery_preference'}


def test_customer_preference_overrides_without_silent_overwrite(crm_store):
    # CASE001 has office in CRM; customer explicitly says home
    res = clarify_with_crm('Yes, replace to my home.', case_id='CASE001', crm_store=crm_store)
    assert res['customer_fields']['delivery_preference'] == 'home'
    assert res['field_sources']['delivery_preference'] == 'conflict'
    assert any('delivery_preference' in c for c in res['conflicts'])


def test_conflicting_product_triggers_review(crm_store):
    # CASE001 is headphones, customer says laptop
    res = clarify_with_crm('Refund my laptop.', case_id='CASE001', crm_store=crm_store)
    assert res['decision'] == 'REVIEW'
    assert res['requires_human_review'] is True


def test_multiple_item_order_requires_product_clarification(crm_store):
    # CASE006 has laptop|mouse (order_item_count=2)
    res = clarify_with_crm('I want a refund.', case_id='CASE006', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert 'product' in res['missing_fields']
    assert 'product' not in res['reused_crm_fields']


def test_missing_size_information_triggers_variant_clarification(crm_store):
    # CASE003 is dress; customer mentions size issue without target size
    res = clarify_with_crm('Size sari illa, replacement venum.', case_id='CASE003', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert 'requested_variant' in res['missing_fields']
    assert 'size' in res['question'].lower()


def test_refund_scope_ambiguity_on_multi_item_order(crm_store):
    # CASE008 has shirt|jeans
    res = clarify_with_crm('Yes, refund my order 8102.', case_id='CASE008', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert 'product' in res['missing_fields']


def test_explicit_negation_captured(crm_store):
    res = clarify_with_crm('Replacement venam, refund venum.', case_id='CASE001', crm_store=crm_store)
    assert res['requested_action'] == 'refund'
    assert res['rejected_actions'] == ['replacement']


def test_unsupported_request_not_forced(crm_store):
    res = clarify_with_crm('Thanks, have a great day!', case_id='CASE001', crm_store=crm_store)
    assert res['decision'] == 'UNSUPPORTED'
    assert res['requested_action'] is None


def test_cross_customer_context_isolation_raises(crm_store):
    with pytest.raises(ValueError, match='Cross-customer context leakage'):
        clarify_with_crm('I want a refund.', case_id='CASE001', crm_record=crm_store['CASE002'])


def test_mandatory_customer_confirmation_never_auto_authorized(crm_store):
    res = clarify_with_crm('Refund order 2051 headphones.', case_id='CASE001', crm_store=crm_store)
    assert res['decision'] == 'CLARIFY'
    assert res['missing_fields'] == ['confirmation']
    assert res['confirmation_required'] is True
    assert 'never authorize' in res['authorization_note'].lower()


def test_unauthorized_crm_access_blocks_reuse(crm_store):
    res = clarify_with_crm('I want a replacement.', case_id='CASE001', crm_store=crm_store, authorized=False)
    assert res['decision'] == 'CLARIFY'
    assert res['reused_crm_fields'] == {}
    assert 'order_id' in res['missing_fields']
