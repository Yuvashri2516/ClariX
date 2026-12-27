"""Reusable classification metrics for ClariX benchmark result tables."""
from __future__ import annotations
from pathlib import Path
from typing import Iterable
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix

REQUIRED_COLUMNS = {"system", "scenario_id", "expected_decision", "actual_decision"}
OPTIONAL_GROUP_COLUMNS = ("language", "challenge_category")

def load_results(path: str | Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    validate_results(frame)
    return frame

def validate_results(frame: pd.DataFrame) -> None:
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing: raise ValueError(f"Missing required columns: {sorted(missing)}")
    if frame.empty: raise ValueError("Benchmark results are empty")
    if frame[list(REQUIRED_COLUMNS)].isna().any().any(): raise ValueError("Missing pipeline, case ID, or expected label")
    if frame["actual_decision"].isna().any(): raise ValueError("Missing predictions are not allowed")
    dup = frame.duplicated(["system", "scenario_id"], keep=False)
    if dup.any(): raise ValueError(f"Duplicate case/pipeline combinations: {frame.loc[dup, ['system','scenario_id']].to_dict('records')}")

def _metrics(y_true: Iterable[str], y_pred: Iterable[str], labels: list[str]) -> dict:
    yt=list(y_true); yp=list(y_pred)
    if not yt: raise ValueError("Cannot calculate metrics on empty data")
    pr,rc,f1,sup=precision_recall_fscore_support(yt,yp,labels=labels,average=None,zero_division=0)
    pm,rm,fm,_=precision_recall_fscore_support(yt,yp,labels=labels,average="macro",zero_division=0)
    pw,rw,fw,_=precision_recall_fscore_support(yt,yp,labels=labels,average="weighted",zero_division=0)
    return {"n":len(yt),"correct":int(sum(a==b for a,b in zip(yt,yp))),"accuracy":float(accuracy_score(yt,yp)),"precision_macro":float(pm),"recall_macro":float(rm),"macro_f1":float(fm),"weighted_f1":float(fw),"per_class":pd.DataFrame({"label":labels,"precision":pr,"recall":rc,"f1":f1,"support":sup.astype(int)})}

def evaluate_results(frame: pd.DataFrame, labels: list[str], exclude_case_ids: Iterable[str]=()) -> tuple[pd.DataFrame,pd.DataFrame,dict[str,np.ndarray]]:
    validate_results(frame)
    if not labels or len(labels)!=len(set(labels)): raise ValueError("Labels must be a non-empty unique ordered list")
    if not set(frame.expected_decision).union(frame.actual_decision).issubset(set(labels)): raise ValueError("Observed decisions missing from shared label set")
    data=frame.loc[~frame.scenario_id.astype(str).isin(set(map(str,exclude_case_ids)))].copy()
    if data.empty: raise ValueError("No records remain after exclusions")
    summaries=[]; classes=[]; matrices={}
    for system,part in data.groupby("system",sort=True):
        m=_metrics(part.expected_decision,part.actual_decision,labels)
        summaries.append({"system":system,**{k:v for k,v in m.items() if k!="per_class"}})
        for _,row in m["per_class"].iterrows(): classes.append({"system":system,**row.to_dict()})
        matrices[system]=confusion_matrix(part.expected_decision,part.actual_decision,labels=labels)
    return pd.DataFrame(summaries),pd.DataFrame(classes),matrices

def grouped_metrics(frame: pd.DataFrame, labels: list[str], group_column: str) -> pd.DataFrame:
    if group_column not in frame: return pd.DataFrame()
    rows=[]
    for (system,group),part in frame.groupby(["system",group_column],dropna=False,sort=True):
        m=_metrics(part.expected_decision,part.actual_decision,labels)
        rows.append({"system":system,group_column:group,**{k:v for k,v in m.items() if k!="per_class"}})
    return pd.DataFrame(rows)
