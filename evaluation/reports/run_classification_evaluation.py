"""Generate synthetic development-set classification metrics and plots."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from evaluation.classification_evaluator import load_results,evaluate_results,grouped_metrics
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"evaluation/reports/context_reliability_results.csv"
OUT=ROOT/"evaluation/reports"; CHART=ROOT/"evaluation/charts/classification"
LABELS=["CLARIFY","ENQUIRY","READY_FOR_CONFIRMATION_CHECK","REVIEW","UNSUPPORTED"]
PRETTY={"A_Conventional_No_CRM":"Pipeline A","B_Existing_CRM_Aware":"Pipeline B","C_CRM_Plus_Reliability":"Pipeline C"}
def main():
    data=load_results(SOURCE); metrics,perclass,mats=evaluate_results(data,LABELS)
    metrics.to_csv(OUT/"classification_metrics.csv",index=False); perclass.to_csv(OUT/"per_class_metrics.csv",index=False)
    lang=grouped_metrics(data,LABELS,"language"); cat=grouped_metrics(data,LABELS,"challenge_category")
    if not lang.empty: lang.to_csv(OUT/"per_language_metrics.csv",index=False)
    if not cat.empty: cat.to_csv(OUT/"per_category_metrics.csv",index=False)
    for system,mat in mats.items():
        short=system[0]; pd.DataFrame(mat,index=LABELS,columns=LABELS).to_csv(OUT/"confusion_matrices"/f"pipeline_{short}.csv")
    report=["# Classification evaluation (synthetic development set)","","Primary metrics use all 60 cases per pipeline. P17B remains included with its original expected label.","","| Pipeline | N | Accuracy | Precision macro | Recall macro | Macro F1 | Weighted F1 |","|---|---:|---:|---:|---:|---:|---:|"]
    for _,r in metrics.iterrows(): report.append(f"| {PRETTY.get(r.system,r.system)} | {r.n} | {r.accuracy:.4f} | {r.precision_macro:.4f} | {r.recall_macro:.4f} | {r.macro_f1:.4f} | {r.weighted_f1:.4f} |")
    sm,_,_=evaluate_results(data,LABELS,exclude_case_ids=["P17B"]); report += ["","## Sensitivity analysis (P17B excluded; secondary only)","","| Pipeline | N | Accuracy | Precision macro | Recall macro | Macro F1 | Weighted F1 |","|---|---:|---:|---:|---:|---:|---:|"]
    for _,r in sm.iterrows(): report.append(f"| {PRETTY.get(r.system,r.system)} | {r.n} | {r.accuracy:.4f} | {r.precision_macro:.4f} | {r.recall_macro:.4f} | {r.macro_f1:.4f} | {r.weighted_f1:.4f} |")
    report += ["","Per-language metrics are in `per_language_metrics.csv`; category metrics are in `per_category_metrics.csv`. Undefined class metrics use zero_division=0 and retain the class with zero support in per-class outputs."]
    (OUT/"classification_report.md").write_text("\n".join(report)+"\n",encoding="utf8")
    sns.set_theme(style="whitegrid",font_scale=1.05); colors=["#17324D","#087E8B","#20A39E"]
    for metric,title,file in [("accuracy","Accuracy comparison","accuracy_comparison"),("macro_f1","Macro F1 comparison","macro_f1_comparison")]:
        fig,ax=plt.subplots(figsize=(8,5)); ax.bar([PRETTY.get(x,x) for x in metrics.system],metrics[metric],color=colors); ax.set_ylim(0,1); ax.set_ylabel(metric.replace('_',' ').title()); ax.set_title(title+" — synthetic development set");
        for i,v in enumerate(metrics[metric]): ax.text(i,v+0.015,f"{v:.3f}",ha="center")
        fig.tight_layout(); fig.savefig(CHART/f"{file}.png",dpi=300); fig.savefig(CHART/f"{file}.svg"); plt.close(fig)
    for system,mat in mats.items():
        fig,ax=plt.subplots(figsize=(8,6)); sns.heatmap(mat,annot=True,fmt="d",cmap="Blues",xticklabels=LABELS,yticklabels=LABELS,ax=ax); ax.set_xlabel("Predicted decision"); ax.set_ylabel("Expected decision"); ax.set_title(PRETTY.get(system,system)+" confusion matrix — synthetic development set"); fig.tight_layout(); key=system[0]; fig.savefig(CHART/f"pipeline_{key}_confusion.png",dpi=300); fig.savefig(CHART/f"pipeline_{key}_confusion.svg"); plt.close(fig)
    print(metrics.to_string(index=False)); print('sensitivity\n',sm.to_string(index=False)); print('languages',len(lang),'categories',len(cat))
if __name__=='__main__': main()
