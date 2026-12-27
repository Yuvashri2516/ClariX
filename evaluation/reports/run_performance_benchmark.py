from __future__ import annotations
import csv,json,platform,statistics,subprocess,sys,time,tracemalloc,os
from pathlib import Path
import numpy as np,pandas as pd,psutil
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt,seaborn as sns
from evaluation.performance_benchmark import ROOT,SYSTEMS,load_cases,run_decision,summary_ns,timer_overhead_ns
OUT=ROOT/"evaluation/reports"; LOG=ROOT/"evaluation/logs/phase_3_5b_2"; CH=ROOT/"evaluation/charts/performance"
def main():
 LOG.mkdir(parents=True,exist_ok=True); CH.mkdir(parents=True,exist_ok=True); cases=load_cases(); warm=10; rounds=30; rows=[]; raw=[]; cpu=[]
 # fixed rotated order, identical case order; no tracing or I/O inside the timed loops
 for r in range(warm+rounds):
  order=SYSTEMS[r%3:]+SYSTEMS[:r%3]
  for system in order:
   for c in cases:
    t=time.perf_counter_ns(); run_decision(system,c); dt=time.perf_counter_ns()-t
    if r>=warm: raw.append({"pipeline":system,"round":r-warm,"case_id":c['scenario_id'],"latency_ns":dt})
 for s in SYSTEMS:
  vals=[x['latency_ns'] for x in raw if x['pipeline']==s]; sm=summary_ns(vals,1); rows.append({"pipeline":s,"n_cases":len(cases),"measured_rounds":rounds,**sm,"mean_ms":sm['mean_ns']/1e6,"median_ms":sm['median_ns']/1e6,"p95_ms":sm['p95_ns']/1e6,"p99_ms":sm['p99_ns']/1e6})
  t0=time.process_time_ns(); w0=time.perf_counter_ns()
  for _ in range(30):
   for c in cases: run_decision(s,c)
  cpu_ns=time.process_time_ns()-t0; wall=time.perf_counter_ns()-w0; cpu.append({"pipeline":s,"decisions":len(cases)*30,"cpu_total_ns":cpu_ns,"cpu_per_decision_ns":cpu_ns/(len(cases)*30),"wall_ns":wall,"cpu_ms_per_decision":cpu_ns/(len(cases)*30)/1e6,"wall_ms":wall/1e6})
 pd.DataFrame(raw).to_csv(OUT/'raw_latency_measurements.csv',index=False); perf=pd.DataFrame(rows); perf.to_csv(OUT/'performance_benchmark.csv',index=False); pd.DataFrame(cpu).to_csv(OUT/'cpu_benchmark.csv',index=False)
 # separate memory tracing pass
 mem=[]; proc=psutil.Process();
 for s in SYSTEMS:
  rss0=proc.memory_info().rss; tracemalloc.start(); base=tracemalloc.get_traced_memory()[0]
  for _ in range(10):
   for c in cases: run_decision(s,c)
  cur,peak=tracemalloc.get_traced_memory(); tracemalloc.stop(); rss1=proc.memory_info().rss
  mem.append({"pipeline":s,"baseline_rss_bytes":rss0,"final_rss_bytes":rss1,"rss_change_bytes":rss1-rss0,"current_python_bytes":cur-base,"peak_python_bytes":peak-base,"peak_python_kb":(peak-base)/1024,"process_rss_mb":rss1/1048576})
 pd.DataFrame(mem).to_csv(OUT/'memory_benchmark.csv',index=False)
 # cold subprocess repeated import+first decision
 cold=[]
 code="import time,json; from evaluation.performance_benchmark import run_decision,load_cases,SYSTEMS; c=load_cases()[0]; s=SYSTEMS[int(__import__('sys').argv[1])]; t=time.perf_counter_ns(); run_decision(s,c); print(time.perf_counter_ns()-t)"
 for i,s in enumerate(SYSTEMS):
  for rep in range(10):
   t=time.perf_counter_ns(); q=subprocess.run([sys.executable,'-c',code,str(i)],cwd=ROOT,capture_output=True,text=True); total=time.perf_counter_ns()-t
   cold.append({"pipeline":s,"repetition":rep,"parent_observed_process_start_ms":total/1e6,"child_first_decision_ns":int(q.stdout.strip()) if q.returncode==0 else None,"returncode":q.returncode})
 pd.DataFrame(cold).to_csv(OUT/'cold_start_benchmark.csv',index=False)
 # scalability 100..10k; 3 repeats, same cycled case list, wall and CPU
 scale=[]
 for n in [100,500,1000,5000,10000]:
  workload=[cases[i%len(cases)] for i in range(n)]
  for s in SYSTEMS:
   for rep in range(3):
    c0=time.process_time_ns(); w0=time.perf_counter_ns()
    for c in workload: run_decision(s,c)
    cpu_ns=time.process_time_ns()-c0; wall=time.perf_counter_ns()-w0
    scale.append({"pipeline":s,"workload_decisions":n,"repeat":rep,"wall_ns":wall,"wall_ms":wall/1e6,"cpu_ns":cpu_ns,"cpu_ms":cpu_ns/1e6,"mean_ms":wall/n/1e6,"throughput_decisions_sec":n/(wall/1e9)})
 pd.DataFrame(scale).to_csv(OUT/'scalability_benchmark.csv',index=False)
 # classification values read from existing report
 cls=pd.read_csv(OUT/'classification_metrics.csv'); perf=perf.merge(cls[['system','accuracy','macro_f1']],left_on='pipeline',right_on='system',how='left').drop(columns='system'); perf.to_csv(OUT/'performance_benchmark.csv',index=False)
 env={"python":platform.python_version(),"platform":platform.platform(terse=True),"processor":platform.processor(),"logical_cpus":os.cpu_count(),"ram_total_gb":round(psutil.virtual_memory().total/1e9,2),"timer":"perf_counter_ns/process_time_ns","timer_overhead_median_ns":timer_overhead_ns(),"warmup_rounds":warm,"measured_rounds":rounds,"cases":len(cases),"pipelines":len(SYSTEMS),"psutil_available":True,"gpu_used":False}
 (OUT/'benchmark_environment.json').write_text(json.dumps(env,indent=2),encoding='utf8')
 # charts
 sns.set_theme(style='whitegrid'); names=[x.replace('_',' ') for x in perf.pipeline]
 def bar(col,title,fn,ylabel):
  fig,ax=plt.subplots(figsize=(8,5)); ax.bar(names,perf[col],color=['#17324D','#087E8B','#20A39E']); ax.set_title(title+' â€” local synthetic development benchmark'); ax.set_ylabel(ylabel); ax.tick_params(axis='x',rotation=15); fig.tight_layout(); fig.savefig(CH/(fn+'.png'),dpi=300); fig.savefig(CH/(fn+'.svg')); plt.close(fig)
 bar('mean_ms','Mean latency','mean_latency','ms/decision'); bar('p95_ms','P95 latency','p95_latency','ms/decision'); bar('p99_ms','P99 latency','p99_latency','ms/decision'); bar('throughput_decisions_sec','Throughput','throughput','decisions/s')
 cp=pd.DataFrame(cpu); fig,ax=plt.subplots(); ax.bar(names,cp.cpu_ms_per_decision,color='#087E8B'); ax.set_ylabel('CPU ms/decision');ax.set_title('CPU time â€” local synthetic development benchmark');fig.tight_layout();fig.savefig(CH/'cpu_time.png',dpi=300);fig.savefig(CH/'cpu_time.svg');plt.close(fig)
 md=pd.DataFrame(mem); bar2=md.peak_python_kb; fig,ax=plt.subplots();ax.bar(names,bar2,color='#20A39E');ax.set_ylabel('Peak traced Python KB');ax.set_title('Python allocation memory â€” local benchmark');fig.tight_layout();fig.savefig(CH/'python_memory.png',dpi=300);fig.savefig(CH/'python_memory.svg');plt.close(fig)
 fig,ax=plt.subplots();ax.bar(names,md.process_rss_mb,color='#17324D');ax.set_ylabel('Process RSS MB');ax.set_title('Process memory â€” local benchmark');fig.tight_layout();fig.savefig(CH/'process_memory.png',dpi=300);fig.savefig(CH/'process_memory.svg');plt.close(fig)
 fig,ax=plt.subplots();sc=pd.read_csv(OUT/'scalability_benchmark.csv').groupby(['pipeline','workload_decisions']).wall_ms.mean().reset_index();
 for s,g in sc.groupby('pipeline'):ax.plot(g.workload_decisions,g.wall_ms,marker='o',label=s)
 ax.set_xlabel('Repeated decisions');ax.set_ylabel('Mean total wall ms');ax.set_title('Sequential scalability â€” synthetic local workload');ax.legend(fontsize=7);fig.tight_layout();fig.savefig(CH/'scalability.png',dpi=300);fig.savefig(CH/'scalability.svg');plt.close(fig)
 for y,file,title in [('accuracy','accuracy_latency','Accuracy vs latency'),('macro_f1','f1_cpu','Macro F1 vs CPU')]:
  fig,ax=plt.subplots(); xx=perf.mean_ms if y=='accuracy' else cp.cpu_ms_per_decision;ax.scatter(xx,perf[y],s=100,c=['#17324D','#087E8B','#20A39E']);
  for j,nm in enumerate(names):ax.annotate(nm,(xx.iloc[j],perf[y].iloc[j]))
  ax.set_xlabel('Mean latency ms' if y=='accuracy' else 'CPU ms/decision');ax.set_ylabel(y);ax.set_title(title+' â€” synthetic development set');fig.tight_layout();fig.savefig(CH/(file+'.png'),dpi=300);fig.savefig(CH/(file+'.svg'));plt.close(fig)
 report='# Phase 3.5B-2 performance benchmark\n\nDecision-engine benchmark only; no trained ML inference, network calls, or database calls are included. Primary timed run: 10 warm-up rounds, 30 measured rounds, 60 scenarios each; perf_counter_ns, memory tracing disabled. CPU/memory/scalability are separate passes. Process start subprocess includes OS/module cache effects.\n\n'+perf[['pipeline','n_cases','mean_ms','median_ms','p95_ms','p99_ms','throughput_decisions_sec','accuracy','macro_f1']].to_string(index=False)+'\n\nCPU ms/decision: '+str(dict(zip(cp.pipeline,cp.cpu_ms_per_decision.round(6))))+'\n\nPeak traced Python KB: '+str(dict(zip(md.pipeline,md.peak_python_kb.round(2))))+'\n\nProcess RSS MB: '+str(dict(zip(md.pipeline,md.process_rss_mb.round(2))))+'\n\nScalability is sequential repeated synthetic cases, not concurrent traffic. `tracemalloc` measures Python allocations, not total RAM. No GPU use.\n\nReproduce: `.venv\\Scripts\\python.exe -m evaluation.reports.run_performance_benchmark`.'
 (OUT/'performance_benchmark.md').write_text(report,encoding='utf8')
 print(perf[['pipeline','mean_ms','median_ms','p95_ms','p99_ms','throughput_decisions_sec','accuracy','macro_f1']].to_string(index=False));print('cpu',cp[['pipeline','cpu_ms_per_decision']].to_dict('records'));print('memory',md[['pipeline','peak_python_kb','process_rss_mb']].to_dict('records'))
if __name__=='__main__':main()
