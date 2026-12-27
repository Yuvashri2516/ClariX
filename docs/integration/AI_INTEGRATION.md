# AI / NLP Integration Contract (Owner: Yuvashri N)

> Status: **MOCKED** (`MockAIAdapter`, `model-version = mock-fixture-v0.1.0`). Remote branch `origin/feature/ai-ml-yuvashri` is currently at the initial commit `e7b8d30` with no ML implementation published yet.

## Protocol Interface (`clarix/integrations/ai/base.py`)

```python
from typing import Protocol, runtime_checkable
from clarix.core.schemas import AIIntentResult, ClientMessage


@runtime_checkable
class AIExtractorProtocol(Protocol):
    model_version: str

    def extract_intent(self, message: ClientMessage) -> AIIntentResult: ...
```

## Language Tag Normalization (`clarix/integrations/ai/language.py`)

| Accepted Input Labels | Canonical ClariX Tag | Group |
| --- | --- | --- |
| `en`, `english`, `en-US`, `en-GB`, `en-IN` | `en` | `english` |
| `ta`, `tamil`, `ta-IN` | `ta` | `tamil` |
| `tanglish`, `ta-Latn`, `ta-Latn-en`, `ta-en` | `ta-Latn-en` | `tanglish` |

## Validation Guarantees (`clarix/integrations/ai/validator.py`)

Before any AI output enters a `ReceiptRecord`, the backend enforces:

1. Strict Pydantic `AIIntentResult` contract validation (`extra="forbid"`).
2. Finite `confidence` in `[0.0, 1.0]` (never fabricated).
3. Exact `company_id`, `case_id`, and `conversation_id` matching against authenticated server-side context.
4. Safe failure handling: if extraction is unavailable, malformed, or raises an exception, ClariX creates an **unconfirmed** receipt marked `source_model_version = "ai-unavailable"` with ambiguity flags so decision verification safely returns `CLARIFY` (`AI_EXTRACTION_UNAVAILABLE`) — **never** auto-approving.

## How to Plug In the Real Model

Pass your adapter implementing `AIExtractorProtocol` into `create_app(..., ai_adapter=RealAIAdapter())` or `ClariXClient(ai_adapter=RealAIAdapter())` and set `is_mock=False` on returned `AIIntentResult` objects.
