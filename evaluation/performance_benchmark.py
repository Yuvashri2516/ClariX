"""Performance measurement primitives and existing ClariX pipeline dispatch."""
from __future__ import annotations
import copy,importlib,statistics,time
from pathlib import Path
import numpy as np
from clarix.intelligence.crm_clarification import clarify_with_crm
from clarix.intelligence.context_reliability import clarify_with_reliability
SYSTEMS=["A_Conventional_No_CRM","B_Existing_CRM_Aware","C_CRM_Plus_Reliability"]
ROOT=Path(__file__).resolve().parents[1]
def run_decision(system:str,case:dict)->dict:
    msg=case["message"]; sid=case["scenario_id"]; crm=copy.deepcopy(case["crm_record"]); auth=case["authorized"]; svc=case["service_available"]
    if system==SYSTEMS[0]: return clarify_with_crm(msg,case_id=sid,crm_record=None)
    if system==SYSTEMS[1]:
        try: return clarify_with_crm(msg,case_id=sid,crm_record=crm if svc else None,authorized=auth)
        except ValueError as exc: return {"decision":"REVIEW","missing_fields":[],"reused_crm_fields":{},"question":None,"conflicts":[str(exc)]}
    if system==SYSTEMS[2]: return clarify_with_reliability(msg,crm_record=crm,case_id=sid,authorized=auth,service_available=svc,prior_questions=list(case.get("prior_questions",[])))
    raise ValueError(f"Unknown pipeline: {system}")
def load_cases(path:Path|None=None)->list[dict]:
    import json
    p=path or ROOT/"datasets/synthetic/crm_challenge_cases.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf8").splitlines() if x.strip()]
def summary_ns(samples:list[int],operations:int)->dict:
    if not samples: raise ValueError("No timing samples")
    if operations<=0: raise ValueError("operations must be positive")
    a=np.asarray(samples,dtype=float)/operations
    q=np.percentile(a,[50,90,95,99]); mean=float(np.mean(a)); elapsed=sum(samples)
    return {"mean_ns":mean,"median_ns":float(np.median(a)),"min_ns":float(np.min(a)),"max_ns":float(np.max(a)),"std_ns":float(np.std(a,ddof=1)) if len(a)>1 else 0.0,"p50_ns":float(q[0]),"p90_ns":float(q[1]),"p95_ns":float(q[2]),"p99_ns":float(q[3]),"iqr_ns":float(np.percentile(a,75)-np.percentile(a,25)),"throughput_decisions_sec":operations/(elapsed/1e9) if elapsed else float('inf')}
def timer_overhead_ns(n=10000):
    return statistics.median(time.perf_counter_ns() for _ in []) if n<=0 else _timer_overhead(n)
def _timer_overhead(n):
    v=[]
    for _ in range(n):
        a=time.perf_counter_ns(); b=time.perf_counter_ns(); v.append(b-a)
    return int(statistics.median(v))
def conversions(ns:int): return {"milliseconds":ns/1e6,"microseconds":ns/1e3,"seconds":ns/1e9}
def rotated_order(items,round_id):
    if not items:return []
    k=round_id%len(items); return items[k:]+items[:k]
def cold_import(module):
    start=time.perf_counter_ns(); importlib.import_module(module); return time.perf_counter_ns()-start
