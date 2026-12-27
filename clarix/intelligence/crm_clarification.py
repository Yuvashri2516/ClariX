"""CRM-aware minimum necessary clarification engine for ClariX.

Design principles:
1. Missing fields = Required fields - (Verified customer fields UNION verified recent CRM fields).
2. Never silently override an explicit customer instruction with an older CRM record.
3. Never treat stored CRM preferences as authorization for a financial transaction.
4. Keep clarification completely separate from transaction authorization.
"""
import csv
from datetime import datetime, timezone
from pathlib import Path
import re
import time
import unicodedata

DEFAULT_CRM_PATH = Path(__file__).resolve().parents[2] / 'datasets' / 'synthetic' / 'crm_context.csv'

ACTION_REQUIREMENTS = {
    'refund': ['action', 'order_id', 'product', 'confirmation'],
    'replacement': ['action', 'order_id', 'product', 'delivery_preference', 'confirmation'],
}

ACTION_PATTERNS = {
    'refund': re.compile(
        r'\brefund(?:s|ed|ing)?\b|money back|kaasu|panam|பண(?:ம்|த்தை)|ரீஃபண்ட்',
        re.IGNORECASE,
    ),
    'replacement': re.compile(
        r'\breplac(?:e|ement|ing)\b|another one|vera onnu|vera product|மாற்று|மாற்றி|வேறொன்று',
        re.IGNORECASE,
    ),
}

NEG_PATTERN = re.compile(
    r"\b(?:no|not|never|don['’]?t|do not|instead of|without|ve+n(?:d)?a+m|vendam|venaa|badhila|illa)\b|வேண்டாம்|வேணாம்|பதிலாக",
    re.IGNORECASE,
)

PRODUCTS = {
    'headphones': re.compile(r'\bheadphones?\b|ஹெட்போன்', re.IGNORECASE),
    'mobile_charger': re.compile(r'\b(?:mobile\s+)?charger\b|சார்ஜர்', re.IGNORECASE),
    'dress': re.compile(r'\bdress\b|உடை', re.IGNORECASE),
    'watch': re.compile(r'\bwatch\b|கடிகாரம்', re.IGNORECASE),
    'laptop': re.compile(r'\blaptop\b|மடிக்கணினி', re.IGNORECASE),
    'phone': re.compile(r'\bphone\b|தொலைபேசி', re.IGNORECASE),
    'shirt': re.compile(r'\bshirt\b|சட்டை', re.IGNORECASE),
    'jeans': re.compile(r'\bjeans\b', re.IGNORECASE),
    'mouse': re.compile(r'\bmouse\b', re.IGNORECASE),
    'case': re.compile(r'\bcase\b', re.IGNORECASE),
}

DESTINATIONS = {
    'office': re.compile(r'\boffice\b|அலுவலக', re.IGNORECASE),
    'home': re.compile(r'\bhome\b|வீட்ட|வீடு', re.IGNORECASE),
}

ORDER_PATTERN = re.compile(
    r'(?:\border(?:\s*(?:id|number|no))?|ஆர்டர்|#)\s*[:#-]?\s*([0-9]{1,9})\b',
    re.IGNORECASE,
)

VARIANT_MENTION_RE = re.compile(r'\b(?:size|variant|color|colour|fit)\b', re.IGNORECASE)
VARIANT_VALUE_RE = re.compile(r'\bsize\s+(?:XS|S|M|L|XL|XXL)\b|\b(?:XS|S|M|L|XL|XXL)\s+size\b|\b(?:8gb|16gb|128gb|black|silver|white|gold|usb-c|lightning)\b', re.IGNORECASE)
CONFIRM_RE = re.compile(r'\b(?:yes|confirm|confirmed|please proceed|aama|ok)\b|ஆம்', re.IGNORECASE)
ENQUIRY_RE = re.compile(r'\b(?:policy|status|how long|track|where is|processed|yet)\b|நிலை என்ன|என்ன ஆச்சு', re.IGNORECASE)
AMBIGUOUS_RE = re.compile(r'\b(?:either|or|whether|not sure)\b|அல்லது', re.IGNORECASE)
HUMAN_RE = re.compile(r'\b(?:human|agent|supervisor|manager|escalate)\b', re.IGNORECASE)
TAMIL_RE = re.compile(r'[\u0B80-\u0BFF]')
TANGLISH_RE = re.compile(r'\b(?:venam|vendam|vendaam|venum|aama|enna|endha|unga|anuppunga|pannunga|kaasu|illa)\b', re.IGNORECASE)

QUESTION_TEMPLATES = {
    'en': {
        'action': 'Would you prefer a refund or a replacement?',
        'order_id': 'Which order number is this for?',
        'product': 'Which product in your order is this request for?',
        'delivery_preference': 'Which delivery address should we use (home or office)?',
        'requested_variant': 'Which replacement size or variant would you like?',
        'confirmation': 'Please confirm that you want us to proceed with this request.',
        'enquiry': 'This appears to be an information enquiry. Would you like status details or to start a request?',
    },
    'ta': {
        'action': 'உங்களுக்கு பணம் திரும்ப வேண்டுமா அல்லது மாற்றுப் பொருள் வேண்டுமா?',
        'order_id': 'இது எந்த ஆர்டர் எண்ணிற்கானது?',
        'product': 'உங்கள் ஆர்டரில் எந்தப் பொருளுக்கு இந்த உதவி வேண்டும்?',
        'delivery_preference': 'எந்த டெலிவரி முகவரிக்கு அனுப்ப வேண்டும்?',
        'requested_variant': 'எந்த அளவு (size) அல்லது மாற்று வகை வேண்டும்?',
        'confirmation': 'இந்த கோரிக்கையைத் தொடரலாமா என்பதை உறுதிப்படுத்தவும்.',
        'enquiry': 'இது தகவல் விசாரணை போல் தெரிகிறது. ஆர்டர் நிலை வேண்டுமா?',
    },
    'tanglish': {
        'action': 'Ungalukku refund venuma illa replacement venuma?',
        'order_id': 'Idhu endha order number-kku?',
        'product': 'Unga order-la endha product-kku process pannanum?',
        'delivery_preference': 'Endha delivery address-kku anuppanum (home or office)?',
        'requested_variant': 'Ungalukku endha size venum?',
        'confirmation': 'Indha request-a proceed pannalama nu confirm pannunga.',
        'enquiry': 'Idhu status/policy enquiry maadhiri irukku. Refund or replacement start pannanuma?',
    },
}


def detect_language(text: str) -> str:
    if TAMIL_RE.search(text):
        return 'ta'
    if TANGLISH_RE.search(text):
        return 'tanglish'
    return 'en'


def get_required_fields(action: str | None, variant_needed: bool = False) -> list[str]:
    """Return required fields for a requested action from configurable schemas."""
    base = list(ACTION_REQUIREMENTS.get(action or '', ['action', 'order_id', 'product', 'confirmation']))
    if action == 'replacement' and variant_needed and 'requested_variant' not in base:
        idx = base.index('confirmation')
        base.insert(idx, 'requested_variant')
    return base


def extract_customer_fields(message: str) -> dict:
    """Extract customer-provided fields, rejections, and flags from the message."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError('Customer message must be a non-empty string.')

    norm = unicodedata.normalize('NFC', message).strip()
    lower = norm.casefold()
    lang = detect_language(norm)

    if HUMAN_RE.search(lower):
        return {'language': lang, 'escalate': True, 'reason': 'Customer requested human agent', 'fields': {}, 'rejected': []}

    is_enquiry = bool(ENQUIRY_RE.search(lower)) and not re.search(r'\b(?:please|venum|anuppunga|pannunga)\b|வேண்டும்', lower)

    hits: set[str] = set()
    rejected: set[str] = set()
    s_split = re.sub(r'(\bve+n(?:d)?a+m\b|\bvendam\b|வேண்டாம்|வேணாம்)\s+(?=refund|replacement|பணம்|மாற்று)', r'\1. ', lower)
    clauses = [c.strip() for c in re.split(r'[.!?,;\n]+|\b(?:but|aana)\b', s_split) if c.strip()]
    for clause in clauses:
        kinds = {k for k, p in ACTION_PATTERNS.items() if p.search(clause)}
        neg = bool(NEG_PATTERN.search(clause))
        if len(kinds) == 1:
            k = kinds.pop()
            (rejected if neg else hits).add(k)

    ambiguous_action = bool(AMBIGUOUS_RE.search(lower)) and len(hits) != 1
    if ambiguous_action or is_enquiry:
        hits.clear()

    fields: dict[str, str] = {}
    if len(hits) == 1:
        fields['action'] = next(iter(hits))

    orders = ORDER_PATTERN.findall(lower)
    if len(set(orders)) == 1:
        fields['order_id'] = orders[0]

    prods = [k for k, p in PRODUCTS.items() if p.search(lower)]
    if len(prods) == 1:
        fields['product'] = prods[0]

    dests = [k for k, p in DESTINATIONS.items() if p.search(lower)]
    if len(dests) == 1:
        fields['delivery_preference'] = dests[0]

    variant_needed = bool(VARIANT_MENTION_RE.search(lower))
    var_match = VARIANT_VALUE_RE.search(norm)
    if var_match:
        fields['requested_variant'] = var_match.group(0).strip()

    if CONFIRM_RE.search(lower) and fields.get('action'):
        fields['confirmation'] = 'confirmed'

    unsupported = (not fields and not rejected and not is_enquiry and not ambiguous_action)

    return {
        'language': lang,
        'escalate': False,
        'is_enquiry': is_enquiry,
        'ambiguous_action': ambiguous_action,
        'unsupported': unsupported,
        'variant_needed': variant_needed,
        'fields': fields,
        'rejected': sorted(rejected),
    }


def load_crm_contexts(csv_path: Path = DEFAULT_CRM_PATH) -> dict[str, dict]:
    """Load simulated CRM contexts keyed by case_id."""
    contexts: dict[str, dict] = {}
    with csv_path.open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            contexts[row['case_id']] = row
    return contexts


def retrieve_crm_context(
    case_id: str | None,
    crm_record: dict | None = None,
    crm_store: dict[str, dict] | None = None,
    authorized: bool = True,
) -> tuple[dict | None, str | None]:
    """Retrieve simulated CRM context with strict cross-case isolation and auth check."""
    if not authorized:
        return None, 'UNAUTHORIZED_CRM_ACCESS'
    rec = crm_record
    if rec is None and crm_store and case_id:
        rec = crm_store.get(case_id)
    if rec is None:
        return None, 'CRM_RECORD_NOT_FOUND'
    if case_id and rec.get('case_id') and rec['case_id'] != case_id:
        raise ValueError(f"Cross-customer context leakage blocked: {case_id} != {rec['case_id']}")
    return rec, None


def evaluate_crm_freshness_and_validity(
    crm_record: dict,
    reference_time: datetime | None = None,
    max_age_days: int = 90,
) -> dict:
    """Identify verified and sufficiently recent CRM fields."""
    ref = reference_time or datetime(2026, 12, 27, tzinfo=timezone.utc)
    verified_flag = str(crm_record.get('information_verified', '')).lower() == 'true'
    ts_raw = crm_record.get('information_timestamp', '')
    is_outdated = False
    if ts_raw:
        ts = datetime.fromisoformat(ts_raw.replace('Z', '+00:00'))
        if (ref - ts).days > max_age_days:
            is_outdated = True

    reusable: dict[str, str] = {}
    outdated_fields: list[str] = []
    unverified_fields: list[str] = []

    item_count = int(crm_record.get('order_item_count') or 0)
    raw_prod = str(crm_record.get('product') or 'unknown')
    multi_product = item_count > 1 or '|' in raw_prod

    candidates = {
        'order_id': crm_record.get('order_id'),
        'product': None if multi_product else raw_prod,
        'delivery_preference': crm_record.get('verified_delivery_preference'),
    }

    for field, val in candidates.items():
        if not val or str(val).lower() in ('unknown', 'none', ''):
            continue
        if is_outdated:
            outdated_fields.append(field)
        elif not verified_flag:
            unverified_fields.append(field)
        else:
            reusable[field] = str(val)

    return {
        'reusable': reusable,
        'outdated_fields': outdated_fields,
        'unverified_fields': unverified_fields,
        'multi_product': multi_product,
        'is_outdated': is_outdated,
        'verified_flag': verified_flag,
    }


def clarify_with_crm(
    message: str,
    case_id: str | None = None,
    crm_record: dict | None = None,
    crm_store: dict[str, dict] | None = None,
    authorized: bool = True,
    reference_time: datetime | None = None,
) -> dict:
    """Compute CRM-aware minimum necessary clarification in a single JSON-ready dict."""
    t0 = time.perf_counter()
    cust = extract_customer_fields(message)
    lang = cust['language']
    templates = QUESTION_TEMPLATES.get(lang, QUESTION_TEMPLATES['en'])

    if cust['escalate']:
        return {
            'decision': 'REVIEW',
            'requested_action': None,
            'rejected_actions': [],
            'required_fields': [],
            'customer_fields': {},
            'reused_crm_fields': {},
            'missing_fields': [],
            'conflicts': [cust['reason']],
            'outdated_fields': [],
            'question': None,
            'question_reason': 'Customer requested human escalation',
            'field_sources': {},
            'requires_human_review': True,
            'confirmation_required': False,
            'authorization_note': 'Clarification only; never authorizes financial execution.',
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    if cust['is_enquiry']:
        return {
            'decision': 'ENQUIRY',
            'requested_action': None,
            'rejected_actions': cust['rejected'],
            'required_fields': [],
            'customer_fields': cust['fields'],
            'reused_crm_fields': {},
            'missing_fields': [],
            'conflicts': [],
            'outdated_fields': [],
            'question': templates['enquiry'],
            'question_reason': 'Information enquiry separated from transactional requests',
            'field_sources': {},
            'requires_human_review': False,
            'confirmation_required': False,
            'authorization_note': 'Clarification only; never authorizes financial execution.',
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    if cust['unsupported']:
        return {
            'decision': 'UNSUPPORTED',
            'requested_action': None,
            'rejected_actions': [],
            'required_fields': [],
            'customer_fields': {},
            'reused_crm_fields': {},
            'missing_fields': [],
            'conflicts': [],
            'outdated_fields': [],
            'question': None,
            'question_reason': 'Message is outside supported refund/replacement workflows',
            'field_sources': {},
            'requires_human_review': False,
            'confirmation_required': False,
            'authorization_note': 'Clarification only; never authorizes financial execution.',
            'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
        }

    cust_fields = dict(cust['fields'])
    action = cust_fields.get('action')
    required = get_required_fields(action, variant_needed=cust['variant_needed'])

    rec, crm_err = retrieve_crm_context(case_id, crm_record, crm_store, authorized=authorized)
    conflicts: list[str] = []
    reused_crm: dict[str, str] = {}
    outdated_fields: list[str] = []
    field_sources: dict[str, str] = {k: 'customer' for k in cust_fields}

    if rec is not None:
        crm_eval = evaluate_crm_freshness_and_validity(rec, reference_time=reference_time)
        outdated_fields = crm_eval['outdated_fields']

        # Check explicit customer vs CRM conflicts without silently overriding customer
        for k in ('order_id', 'product', 'delivery_preference'):
            crm_val = crm_eval['reusable'].get(k)
            if k in cust_fields and crm_val and cust_fields[k] != crm_val:
                conflicts.append(f"Customer {k} ({cust_fields[k]}) conflicts with CRM ({crm_val})")
                field_sources[k] = 'conflict'
            elif k not in cust_fields and crm_val and k in required:
                reused_crm[k] = crm_val
                field_sources[k] = 'crm_verified'

        # Special check: multi-product order where customer did not specify product
        if crm_eval['multi_product'] and 'product' not in cust_fields:
            conflicts.append('Multiple items in order; customer must specify which product')
            field_sources['product'] = 'ambiguous_multi_item'

        # Policy eligibility checks
        if action == 'refund' and rec.get('refund_eligibility') in ('already_refunded', 'ineligible'):
            conflicts.append(f"Refund eligibility status: {rec.get('refund_eligibility')}")
        if action == 'replacement' and rec.get('replacement_eligibility') == 'ineligible':
            conflicts.append('Replacement is marked ineligible in CRM')

    # Missing fields = Required - (Verified customer UNION verified recent CRM)
    available = set(cust_fields.keys()) | set(reused_crm.keys())
    missing = [f for f in required if f not in available]
    for f in missing:
        field_sources.setdefault(f, 'outdated' if f in outdated_fields else 'missing')

    # Choose decision & single prioritized question
    hard_conflicts = [
        c for c in conflicts
        if 'eligibility' in c.lower()
        or 'ineligible' in c.lower()
        or 'already_refunded' in c.lower()
        or ('conflicts with CRM' in c and 'delivery_preference' not in c)
    ]
    if hard_conflicts:
        decision = 'REVIEW'
        question = None
        q_reason = '; '.join(hard_conflicts)
        requires_review = True
    elif cust['ambiguous_action']:
        decision = 'CLARIFY'
        question = templates['action']
        q_reason = 'Action choice is ambiguous between refund and replacement'
        requires_review = False
    elif missing:
        decision = 'CLARIFY'
        target = missing[0]
        question = templates.get(target, f'Please provide {target}.')
        q_reason = f'Missing required field: {target}'
        if target in outdated_fields:
            q_reason += ' (CRM record is outdated)'
        elif crm_err == 'UNAUTHORIZED_CRM_ACCESS':
            q_reason += ' (CRM access unauthorized)'
        requires_review = False
    else:
        decision = 'READY_FOR_CONFIRMATION_CHECK'
        question = None
        q_reason = 'All required fields verified and customer confirmation present'
        requires_review = False

    return {
        'decision': decision,
        'requested_action': action,
        'rejected_actions': cust['rejected'],
        'required_fields': required,
        'customer_fields': cust_fields,
        'reused_crm_fields': reused_crm,
        'missing_fields': missing,
        'conflicts': conflicts,
        'outdated_fields': outdated_fields,
        'question': question,
        'question_reason': q_reason,
        'field_sources': field_sources,
        'requires_human_review': requires_review,
        'confirmation_required': 'confirmation' in missing or cust_fields.get('confirmation') != 'confirmed',
        'authorization_note': 'Clarification only; stored preferences never authorize financial execution.',
        'processing_time_ms': round((time.perf_counter() - t0) * 1000.0, 4),
    }
