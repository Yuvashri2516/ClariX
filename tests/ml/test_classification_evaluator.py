import pandas as pd
import pytest
from evaluation.classification_evaluator import evaluate_results,validate_results
L=["A","B"]
def df(y,p,ids=None,systems=None): return pd.DataFrame({"system":systems or ["P"]*len(y),"scenario_id":ids or [str(i) for i in range(len(y))],"expected_decision":y,"actual_decision":p})
def test_perfect(): assert evaluate_results(df(["A","B"],["A","B"]),L)[0].iloc[0].accuracy==1
def test_completely_incorrect(): assert evaluate_results(df(["A","B"],["B","A"]),L)[0].iloc[0].accuracy==0
def test_mixed(): assert evaluate_results(df(["A","A","B"],["A","B","B"]),L)[0].iloc[0].correct==2
def test_missing_label():
 with pytest.raises(ValueError): validate_results(pd.DataFrame({"system":["P"],"scenario_id":["1"],"expected_decision":[None],"actual_decision":["A"]}))
def test_missing_prediction():
 with pytest.raises(ValueError): validate_results(pd.DataFrame({"system":["P"],"scenario_id":["1"],"expected_decision":["A"],"actual_decision":[None]}))
def test_empty():
 with pytest.raises(ValueError): evaluate_results(pd.DataFrame(columns=["system","scenario_id","expected_decision","actual_decision"]),L)
def test_duplicate_pair():
 with pytest.raises(ValueError,match="Duplicate"): validate_results(df(["A","A"],["A","A"],["x","x"]))
def test_zero_denominator_retains_zero_metrics():
 c=evaluate_results(df(["A","A"],["A","A"]),L)[1]; b=c[c.label=="B"].iloc[0]; assert b.support==0 and b.precision==0 and b.recall==0
def test_multiclass(): assert len(evaluate_results(df(["A","B","C"],["A","B","C"]),["A","B","C"])[1])==3
def test_shared_ordering_confusion():
 m=evaluate_results(df(["B","A"],["A","A"]),["B","A"])[2]["P"]; assert m.tolist()==[[0,1],[0,1]]
def test_confusion_correctness(): assert evaluate_results(df(["A","A","B"],["A","B","B"]),L)[2]["P"].tolist()==[[1,1],[0,1]]
def test_p17b_sensitivity_all_pipelines():
 x=df(["A","B","A","B","A","B"],["A","B","B","B","A","A"],["P17B","x","P17B","x","P17B","x"],["A","A","B","B","C","C"]); primary,_,_=evaluate_results(x,L); sens,_,_=evaluate_results(x,L,["P17B"]); assert (primary.n==2).all() and (sens.n==1).all()
