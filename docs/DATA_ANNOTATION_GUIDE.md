# ClariX Data Annotation & NLP Dataset Guide

**Module:** `ClariX` Multilingual Intent Verification<br>
**Author:** Yuvashri N (Team Astra)<br>

---

## 1. Core Concepts Explained Simply

- **What is data annotation?**<br>
  Data annotation is the process of labeling raw text (like customer chat messages) with structured answers (like `Speech act = request`, `Requested action = refund`, `Expected response = MATCH`) so machines can learn from examples and be evaluated fairly.
- **What is supervised learning?**<br>
  A machine learning approach where a model learns a mapping from input **features** $X$ (customer messages) to **target labels** $Y$ (like `refund` or `replacement`) using annotated examples.
- **What is ground truth?**<br>
  The verified, correct reference label for an example—checked by human reviewers—used to measure how accurate a model or rule system is.
- **What is a feature?**<br>
  A measurable input signal extracted from data. In text classification, features include word counts, TF-IDF scores, word bigrams (`"no refund"`), or character n-grams.
- **What is a target label?**<br>
  The output value the model tries to predict (for example, `Requested action` = `refund` vs `replacement`).
- **What is class imbalance?**<br>
  When one label appears much more often than another (for example, 90% `refund` and 10% `replacement`). A naive model can get 90% accuracy by always guessing `refund` while completely failing on `replacement`. That is why we track **Macro F1**, which weights all classes equally.
- **What is data leakage?**<br>
  When test data accidentally leaks into training—for example, putting an English sentence in the training set and its Tamil translation in the test set, or including the `Agent proposal` column when training a customer-only classifier.
- **Why are Family IDs necessary?**<br>
  Related translations (English, Tamil, Tanglish) and paraphrases share the same `Family ID` (`F001`, `F002`, etc.). During evaluation, all rows with the same `Family ID` must stay together in either train or test—never split across both—so the model cannot "cheat" by memorizing a scenario.
- **Why is human review important?**<br>
  AI-generated or single-annotator labels (`Review status = Draft`, `Writer ID = AI_GENERATED`) can contain subtle biases or unnatural phrasing. Independent human review (`Reviewed` / `Resolved`) ensures linguistic realism in Tamil/Tanglish and prevents label errors from entering benchmarks.
- **Why are negations difficult for NLP models?**<br>
  Negation words (`not`, `venam`, `வேண்டாம்`) flip the meaning of an action without changing the topic words. In English, negation often precedes the noun (`"do not want a replacement"`), whereas in Tamil and Tanglish it often follows the noun (`"பணம் திரும்ப வேண்டாம்"`, `"replacement vendam"`).
- **How does this dataset contribute to CRM workload reduction?**<br>
  By training and validating models on realistic multilingual rejections, clarifications, and confirmations, ClariX can catch contradictory agent proposals (`BLOCK`), avoid redundant clarification questions (`CLARIFY`), and reduce manual rework.

---

## 2. Ten Placement Interview Questions & Answers

1. **Q: What is the difference between training data, validation data, and test data?**<br>
   **A:** Training data fits model parameters; validation data tunes hyperparameters and thresholds; test data is held out until the end for an unbiased performance estimate.
2. **Q: Why must `Family ID` groups never be split across train and test sets?**<br>
   **A:** Splitting translations or paraphrases of the same scenario causes data leakage, inflating accuracy because the model recognizes the scenario rather than generalizing.
3. **Q: Why do we separate `Requested action` from `Rejected action`?**<br>
   **A:** A customer saying `"No replacement, I want a refund"` mentions both words. Separating requested from rejected actions lets the system `BLOCK` an agent who proposes `replacement`.
4. **Q: Why is `Writer ID = AI_GENERATED` kept separate from human-written test sets?**<br>
   **A:** Synthetic/AI-generated text follows predictable patterns and lacks natural real-world noise; testing on it overestimates real-world accuracy.
5. **Q: What makes Tamil and Tanglish annotation challenging?**<br>
   **A:** Tamil is agglutinative (suffixes attach to roots), and Tanglish has no standardized spelling (`venam`, `vendam`, `vendaam`), requiring careful Unicode preservation and variant coverage.
6. **Q: Why should `Evidence` be an exact substring of the conversation?**<br>
   **A:** Exact spans make labels auditable, explainable in the UI, and usable for span-extraction or NLI verification models.
7. **Q: What is the difference between `CLARIFY` and `REVIEW`?**<br>
   **A:** `CLARIFY` means required information is missing (e.g., delivery address) and can be asked directly; `REVIEW` means there is an unresolved conflict or policy risk needing a human agent.
8. **Q: Why must `Agent proposal` never be used as an input feature for the customer-intent classifier?**<br>
   **A:** That would be target/feature leakage—in production, the classifier must understand the customer's message independently before checking the agent's proposal.
9. **Q: How do you handle class imbalance when evaluating a classifier?**<br>
   **A:** Report per-class Precision, Recall, Confusion Matrix, and Macro F1 instead of relying solely on overall Accuracy.
10. **Q: What is inter-annotator agreement, and why does `Start here` mention a second reviewer?**<br>
    **A:** Having a second fluent annotator label a copy independently measures consistency (e.g., Cohen's kappa) and catches ambiguous guidelines before model training.
