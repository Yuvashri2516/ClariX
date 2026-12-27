# Classification metrics: ClariX learning guide

The evaluator uses the actual expected and predicted decision columns from the synthetic development benchmark. The formulas below are one-vs-rest for each class.

- **Accuracy** = correct predictions / all predictions. ClariX primary results: A 36/60, B 54/60, C 59/60.
- **Precision** = TP/(TP+FP): of predictions for a class, how many were right. A false “ready” prediction may be costly.
- **Recall** = TP/(TP+FN): of true class cases, how many were found. Low recall for REVIEW can miss cases needing a person.
- **F1** = 2·precision·recall/(precision+recall), with zero when denominator is zero here.
- **Macro F1** averages class F1 equally, so rare classes count as much as common ones.
- **Weighted F1** weights class F1 by true support, so common classes matter more.
- **Confusion matrix** has expected classes as rows and predicted classes as columns.
- **TP/TN/FP/FN:** for chosen positive class, TP is correct positive; TN correct negative; FP incorrectly positive; FN missed positive. For multiclass reports these are one-vs-rest.
- **Class imbalance** means some labels have many more examples. Accuracy can then look good while a rare but important class is missed.

Example: if 10 cases truly need REVIEW and a system finds 8, recall is 8/10=.80. If it predicted REVIEW 10 times and 8 were correct, precision is .80. F1 is .80. ClariX has only 60 synthetic cases per pipeline; metrics describe this inspected development set, not unseen customers. P17B’s original label stays in primary metrics; the report separately excludes it for sensitivity analysis.

## Interview questions

1. **When is accuracy useful?** When class frequencies and error costs are reasonably balanced; otherwise inspect class metrics.
2. **What does precision answer?** How trustworthy positive predictions are.
3. **What does recall answer?** How many actual positives were detected.
4. **Why use F1?** It balances precision and recall through their harmonic mean.
5. **Macro vs weighted F1?** Macro gives each class equal weight; weighted uses support.
6. **How read a confusion matrix?** Compare each expected row with predicted columns; diagonal cells are correct.
7. **What is a false positive?** A negative truth predicted positive, after defining the positive class.
8. **What is a false negative?** A positive truth predicted negative.
9. **Why share label ordering?** It makes pipeline confusion matrices directly comparable and prevents class-index mismatch.
10. **Why report P17B sensitivity separately?** It is an unresolved annotation disagreement; keep primary evaluation intact and show label sensitivity transparently.
