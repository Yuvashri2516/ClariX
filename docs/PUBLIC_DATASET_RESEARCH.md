# ClariX Public Dataset Research Report

**Project:** ClariX – Adaptive Multilingual Intent Verification<br>
**Author:** Yuvashri N (Team Astra)<br>

---

## 1. Taxonomy: Separating Dataset Types

- **Customer Support Datasets:** *Bitext Customer Support LLM Training Dataset* (multi-turn/instructional support utterances, order/refund/shipping workflows).
- **Intent Classification & OOS Datasets:** *Amazon MASSIVE* (multilingual NLU + slots), *BANKING77* (fine-grained single-domain intents), *CLINC150* (multi-domain intents + explicit out-of-scope `OOS` class).
- **Sentiment Analysis Datasets:** *Tamil-English Code-Mixed Sentiment Corpus* (social media polarity, **not** transactional intent).

---

## 2. Detailed Dataset Comparison

### 2.1 Bitext Customer Support LLM Chatbot Training Dataset *(Customer Support)*
- **Official Source URL:** `https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset`
- **Dataset Size:** ~26,872 query-response pairs (~1,000 examples per intent).
- **Languages:** English.
- **Intent Categories:** 27 intents across 10 categories (including refund, order cancellation, tracking, shipping, account recovery) + 30 entity/slot types.
- **Annotation Format:** Tabular CSV/Parquet (`flags`, `instruction`, `category`, `intent`, `response`).
- **License:** `CDLA-Sharing-1.0` (Community Data License Agreement – Sharing v1.0).
- **Commercial Reuse Considerations:** `CDLA-Sharing-1.0` permits commercial use and redistribution, but modifications/enhancements to the data itself must be shared under the same license; consult legal review before mixing with proprietary CRM logs.
- **Suitability for ClariX:** High for English customer-support phrasing, refund/cancellation/enquiry separation, and template bootstrapping.
- **Limitations:** English-only (no Tamil or Tanglish), synthetic/template-derived phrasing, single-turn without multi-turn state or explicit action-rejection pairs.
- **Data Leakage Risks:** Template-generated utterances share recurring slot-value skeletons; random splitting without grouping by intent/template causes inflated accuracy.

### 2.2 Amazon MASSIVE *(Multilingual Intent Classification & Slot Filling)*
- **Official Source URL:** `https://huggingface.co/datasets/AmazonScience/massive`
- **Dataset Size:** >1,000,000 total utterances (~19,521 per language across train/val/test).
- **Languages:** 52 languages, including **English (`en-US`)** and **Tamil (`ta-IN`)** (no Tanglish).
- **Intent Categories:** 60 intents across 18 domains (smart-home, alarm, calendar, music, transport, general), plus 55 slot types.
- **Annotation Format:** JSONL / Parquet (`id`, `locale`, `partition`, `scenario`, `intent`, `utt`, `annot_utt`).
- **License:** `CC-BY-4.0` (Creative Commons Attribution 4.0 International).
- **Commercial Reuse Considerations:** Permissive for commercial and research use with attribution to Amazon Science.
- **Suitability for ClariX:** Useful for evaluating Tamil (`ta-IN`) Unicode tokenization, out-of-domain enquiry filtering, and multilingual slot-filling baselines.
- **Limitations:** Virtual assistant domains (alarms/weather/music), **not** e-commerce CRM refund/replacement; lacks code-mixed Tanglish.
- **Data Leakage Risks:** Parallel translations across 52 locales share the same `id`; splitting across languages without aligning `id` partitions leaks scenario structure.

### 2.3 Tamil-English Code-Mixed Sentiment Corpus *(Sentiment Analysis)*
- **Official Source URL:** `https://aclanthology.org/2020.sltu-1.28/` (Chakravarthi et al., SLTU-CCURL 2020)
- **Dataset Size:** 15,744 YouTube comment posts.
- **Languages:** Code-mixed Tamil-English (Tanglish in Latin script + Tamil script + English).
- **Intent Categories:** Sentiment polarity classes (Positive, Negative, Neutral, Mixed feelings, Not-Tamil)—**not** transactional customer-support intents.
- **Annotation Format:** Tabular TSV/CSV (`text`, `category`).
- **License:** `CC-BY-4.0` (ACL Anthology standard license for 2016+ proceedings).
- **Commercial Reuse Considerations:** Permissive with attribution, though social-media comments may carry platform-origin considerations.
- **Suitability for ClariX:** Valuable for studying real-world Tanglish spelling variations, transliteration noise, and negation cues (`venam`, `illa`).
- **Limitations:** YouTube movie-trailer comments, not e-commerce CRM dialogues; sentiment labels do not map to `refund`/`replacement`/`BLOCK`/`CLARIFY`.
- **Data Leakage Risks:** Multiple comments from the same video/thread or near-duplicate spam comments can leak across random splits.

### 2.4 BANKING77 *(Single-Domain Fine-Grained Intent Classification)*
- **Official Source URL:** `https://huggingface.co/datasets/PolyAI/banking77`
- **Dataset Size:** 13,083 customer queries (10,003 train / 3,080 test).
- **Languages:** English.
- **Intent Categories:** 77 fine-grained online banking intents (e.g., `card_arrival`, `refund_not_showing_up`, `cancel_transfer`).
- **Annotation Format:** CSV/Parquet (`text`, `label`).
- **License:** `CC-BY-4.0`.
- **Commercial Reuse Considerations:** Permissive for commercial and research use with attribution.
- **Suitability for ClariX:** Strong benchmark for fine-grained intent disambiguation and distinguishing status enquiries from action requests.
- **Limitations:** Banking domain only, English-only, single-turn without multi-turn confirmation or CRM context.
- **Data Leakage Risks:** Near-duplicate paraphrases within the same intent; official train/test split should be preserved.

### 2.5 CLINC150 / CLINC-OOS *(Multi-Domain Intent & Out-of-Scope Detection)*
- **Official Source URL:** `https://huggingface.co/datasets/clinc/clinc_oos`
- **Dataset Size:** 22,500 in-scope + 1,200 out-of-scope (`OOS`) utterances in the full setup (15,000 train / 3,000 val / 4,500 test in-scope; 100/100/1,000 OOS).
- **Languages:** English.
- **Intent Categories:** 150 in-scope intents across 10 domains + 1 explicit `oos` (out-of-scope) class.
- **Annotation Format:** JSON / Parquet (`text`, `intent`).
- **License:** `CC-BY-3.0`.
- **Commercial Reuse Considerations:** Permissive with attribution (Larson et al., EMNLP 2019).
- **Suitability for ClariX:** Directly informs ClariX's `UNSUPPORTED` / `ENQUIRY` out-of-scope rejection design so unsupported queries are not forced into `refund` or `replacement`.
- **Limitations:** English-only virtual assistant tasks; lacks e-commerce CRM negation/rejection pairs.
- **Data Leakage Risks:** Mixing `oos` test examples into training threshold calibration causes optimistic OOS detection metrics.

---

## 3. Research Takeaway for ClariX
No single public dataset combines **Tamil + Tanglish + English**, **explicit action negation**, and **CRM-context verification**. Therefore, public datasets should be used strictly for **auxiliary English/OOS/Tanglish pre-study**, while ClariX's core evaluation relies on `ClariX_Pilot_180.xlsx` and controlled CRM scenarios.
