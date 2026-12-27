# Phase 3.5A learning guide

## Concepts in ClariX

**Error analysis** examines wrong outputs to find patterns. ClariX’s C pipeline initially missed P12B and P16B because unavailable CRM fields were omitted from clarification. See `context_reliability.py::clarify_with_reliability`.

**Ground truth** is the reference label used for scoring. It is stored as `expected_decision` in the synthetic JSONL. It can itself be wrong: P17B says “home,” CRM says “office,” yet expects ready. Ask human reviewers to adjudicate; never silently relabel.

**Overfitting** is tuning rules to examples that are later used to evaluate them. The challenge set may have influenced this rule engine, so its accuracy is development agreement. **Generalization** means performing well on new, independently authored cases; this benchmark cannot establish it.

**Data leakage** happens when answers enter inference or training. The benchmark passes message/context to engines and reads expected labels afterward, so no direct label argument is passed. Shared development history still risks evaluation contamination.

**Regression testing** reruns a focused test after a fix. Two new tests ensure unavailable and unauthorized CRM do not produce ready decisions when required fields are absent. The full ML suite has 27 passing tests.

A **false positive** depends on the positive class: if “ready” is positive, incorrectly predicting ready is a false positive and can skip verification. A **false negative** can mean incorrectly withholding ready status, causing extra clarification. Always define the class first.

**Annotation ambiguity** is disagreement or inconsistency in labels. P17B is an example. **Business cost** varies: unauthorized reuse or skipped confirmation is high risk; an extra clarification is usually lower risk. **Research reproducibility** requires saved inputs, code, environment, commands, and outputs; logs are under `evaluation/logs/phase_3_5a`.

## Placement questions and answers

1. **What is error analysis?** Categorizing model mistakes to guide fixes, as with unavailable-context decisions in ClariX.
2. **What is ground truth?** The reference outcome used to evaluate predictions; it must be independently reviewed.
3. **Why have a baseline?** It provides a comparison point. ClariX A has no CRM reuse; B and C add context logic.
4. **Define false positive.** A positive prediction when the truth is negative, after defining the positive class.
5. **Define false negative.** A missed positive case; operational cost depends on the task.
6. **What is regression testing?** Tests that catch reintroduced defects after code changes.
7. **What is overfitting?** Matching development examples without learning robust rules.
8. **How test generalization?** Use a frozen, independent, representative held-out set.
9. **What is data leakage?** Evaluation or target information improperly influences training or inference.
10. **How handle annotation disagreement?** Preserve independent labels, adjudicate with policy, record rationale.
11. **Why can accuracy mislead?** It hides class-specific errors and unequal business costs.
12. **What does a paired scenario control?** It holds message/family constant while varying CRM context.
13. **Why keep security gates outside ablations?** Privacy and authorization must remain enforced in every variant.
14. **What makes an experiment reproducible?** Versioned code/data, environment, commands, and outputs.
15. **What is human-in-the-loop verification?** A person reviews uncertain or high-impact cases before action.
