# ClariX Pilot Dataset — Data Dictionary

**Workbook:** `datasets/annotated/ClariX_Pilot_180.xlsx` (Sheet: `Pilot`)<br>
**Total Columns:** 29 (`A`–`AC`)<br>

---

## 1. Model Input Features vs. Target Labels (Leakage Prevention)

| Role | Columns | Rule |
| :--- | :--- | :--- |
| **Allowed Customer-Classifier Inputs** | `Earlier turns`, `Latest message`, `Language` | Only text/metadata visible from the customer conversation before agent evaluation. |
| **Target Labels (Customer Intent)** | `Speech act`, `Requested action`, `Rejected action` | Ground-truth labels predicted by the intent classifier. |
| **Verification / Policy Targets** | `Expected response`, `Next question`, `missing_fields`, `clarification_required`, `risk_level`, `failure_category` | Ground-truth outputs for verification/routing evaluation—**never** pass as classifier inputs. |
| **Metadata / Audit Only (Exclude from ML Inputs)** | `Case ID`, `Challenge`, `Agent proposal`, `Evidence`, `Family ID`, `Writer ID`, `Review status`, `product`, `order_id`, `quantity`, `amount`, `delivery_preference`, `requested_variant`, `negation_present`, `intent_changed`, `confirmation_status`, `annotation_notes` | `Agent proposal`, manually extracted entities, and `annotation_notes` must **never** be fed into the customer-message classifier (prevents target leakage). |

---

## 2. Complete Column Reference

| Col | Name | Required | Allowed Values / Format | Description |
| :--- | :--- | :---: | :--- | :--- |
| `A` | `Case ID` | Yes | `C001`–`C180` | Unique case identifier (prefilled). |
| `B` | `Challenge` | Yes | `Direct request`, `Explicit rejection`, `Change of mind`, `Missing detail`, `Policy or status`, `Ambiguous or conflict` | Scenario category (prefilled). |
| `C` | `Language` | Yes | `English`, `Tamil`, `Tanglish` | Primary language of the case (prefilled). |
| `D` | `Earlier turns` | Yes | Prior dialogue or `none` | Context turns before the final customer message. |
| `E` | `Latest message` | Yes | Free text (UTF-8, Tamil preserved) | Final customer turn being evaluated. |
| `F` | `Speech act` | Yes | `request`, `enquiry`, `correction`, `unclear` | Communicative intent of `Latest message`. |
| `G` | `Requested action` | Yes | `refund`, `replacement`, `none`, `unclear` | Active action requested by customer. |
| `H` | `Rejected action` | Yes | `refund`, `replacement`, `none`, `unclear`, `both` | Action(s) explicitly declined by customer. |
| `I` | `Agent proposal` | Yes | Free text | Separate hypothetical CRM proposal to test against receipt. |
| `J` | `Expected response` | Yes | `MATCH`, `BLOCK`, `CLARIFY`, `REVIEW`, `ENQUIRY` | Expected verification decision. |
| `K` | `Evidence` | Yes | Exact substring of `D` or `E` | Verbatim phrase supporting the action/rejection label. |
| `L` | `Next question` | Yes | Single question or `none` | Prioritized clarification question if `CLARIFY`. |
| `M` | `Family ID` | Yes | `F001`–`F180` | Groups translations/paraphrases for leak-free CV splits. |
| `N` | `Writer ID` | Yes | `AI_GENERATED` or anonymous human ID | Provenance of dialogue authoring. |
| `O` | `Review status` | Yes | `Unwritten`, `Draft`, `Reviewed`, `Disputed`, `Resolved` | Annotation lifecycle state. |
| `P` | `product` | Yes | Product name or `unknown` | Explicitly mentioned product; never guessed. |
| `Q` | `order_id` | Yes | Digits or `unknown` | Explicitly mentioned order ID; never guessed. |
| `R` | `quantity` | Opt | Integer or `unknown` | Explicitly stated quantity; never fabricated. |
| `S` | `amount` | Opt | Currency value or `unknown` | Explicitly stated amount; never fabricated. |
| `T` | `delivery_preference` | Yes | `office`, `home`, `none`, `unknown` | Required for `replacement`; `none` for `refund`. |
| `U` | `requested_variant` | Yes | Variant/size or `none` / `unknown` | Required when a size/color/variant change is requested. |
| `V` | `missing_fields` | Yes | Comma-separated field names or `none` | Required fields absent from the conversation. |
| `W` | `negation_present` | Yes | `yes`, `no` | Whether negation appears in the customer turn. |
| `X` | `intent_changed` | Yes | `yes`, `no` | Whether customer reversed a prior instruction. |
| `Y` | `clarification_required` | Yes | `yes`, `no` | `yes` when `Expected response == CLARIFY`. |
| `Z` | `confirmation_status` | Yes | `confirmed`, `unconfirmed`, `partial`, `invalidated` | Confirmation state of the active receipt. |
| `AA` | `risk_level` | Yes | `low`, `medium`, `high` | Operational/financial mismatch risk. |
| `AB` | `failure_category` | Yes | Snake-case category or `none` | Primary reason for `CLARIFY`, `BLOCK`, or `REVIEW`. |
| `AC` | `annotation_notes` | Opt | Free text | Human-readable rationale for auditability. |
