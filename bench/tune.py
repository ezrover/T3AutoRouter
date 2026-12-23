"""Sweep router settings. Selection uses leave-one-out on the 120 old prompts only; holdout.json is scored once."""
import json,math,os,re,subprocess,sys,time,urllib.request,itertools,collections
from pathlib import Path
import numpy as np
from prompts import P
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"harness/skill/t3-router"))
sys.dont_write_bytecode=True
import t3route
T=["trivial","standard","hard","extreme"]
old=[(p,T.index(t)) for t in T for p in P[t]]
new=[(x["prompt"],T.index(x["tier"])) for x in json.load(open("../evals/holdout.json"))]
PREFIX={
"current":"Instruct: Classify how difficult this request is for an AI assistant\nQuery: ",
"none":"",
"effort":"Instruct: Rate how much reasoning effort a coding agent needs for this task\nQuery: ",
"tiers":"Instruct: Decide whether this task is trivial, standard, hard or extreme to carry out\nQuery: ",
"judge":"Instruct: Judge the judgment, investigation and risk this task involves, ignoring its length\nQuery: ",
"scope":"Instruct: Identify the scope of work: one step, a routine task, an investigation, or a whole system\nQuery: ",
"wrong":"Instruct: How costly and hard to notice would a mistake be on this task\nQuery: ",
"route":"Instruct: Select which size of language model should handle this message\nQuery: ",
}
srv=None
def vectors(name):
    cache=Path(f"vec-{name}.npz")
    texts=[p for p,_ in old+new]
    if cache.exists(): return np.load(cache)["v"]
    out=[]
    for p in texts:
        r=urllib.request.Request("http://127.0.0.1:8767/v1/embeddings",json.dumps({"input":PREFIX[name]+p}).encode(),{"Content-Type":"application/json"})
        out.append(json.load(urllib.request.urlopen(r,timeout=120))["data"][0]["embedding"])
    v=np.array(out,dtype=np.float32); v/=np.linalg.norm(v,axis=1,keepdims=True); np.savez(cache,v=v); return v
def predict(kind,arg,X,y,Q):
    if kind=="centroid":
        M=np.stack([X[y==t].mean(0) for t in range(4)]); M/=np.linalg.norm(M,axis=1,keepdims=True); s=Q@M.T
    elif kind=="knn":
        S=Q@X.T; s=np.zeros((len(Q),4))
        for i,row in enumerate(S):
            for j in np.argsort(row)[::-1][:arg]: s[i,y[j]]+=row[j]
    elif kind=="soft":
        S=Q@X.T; W=np.exp(S/arg); s=np.stack([W[:,y==t].sum(1)/(y==t).sum() for t in range(4)],1)
    elif kind in ("ridge","ordinal"):
        mu=X.mean(0); A=X-mu; G=A@A.T+arg*np.eye(len(X))
        Y=np.eye(4)[y]-.25 if kind=="ridge" else (y-y.mean())[:,None]
        W=A.T@np.linalg.solve(G,Y); out=(Q-mu)@W
        if kind=="ordinal": return np.clip(np.rint(out[:,0]+y.mean()),0,3).astype(int)
        s=out
    return s.argmax(1)
RISK=re.compile(t3route.ROUTES["risk"],re.I)
NARROW=re.compile(r"\b(double charge\w*|leaked?|breach\w*|data loss|corrupt\w*|race condition|vulnerab\w+|take ?over|production database)\b",re.I)
FLOOR={"none":None,"current":RISK,"narrow":NARROW}
def apply(pred,texts,floor,length_min):
    pred=pred.copy()
    for i,p in enumerate(texts):
        if FLOOR[floor] is not None and FLOOR[floor].search(p): pred[i]=max(pred[i],2)
    return pred
def stats(pred,y):
    big=y>=2
    return dict(exact=float((pred==y).mean()),within1=float((abs(pred-y)<=1).mean()),low=float((pred<y)[big].mean()),high=float((pred>y).mean()))
def main():
    SCORERS=[("centroid",None)]+[("knn",k) for k in (1,3,5,7,9,15,25)]+[("soft",t) for t in (.02,.05,.1)]+[("ridge",l) for l in (.1,.3,1,3,10)]+[("ordinal",l) for l in (.1,.3,1,3,10)]
    yo=np.array([y for _,y in old]); texts=[p for p,_ in old]
    runs=[]
    for name in PREFIX:
        V=vectors(name); Xo=V[:len(old)]
        for kind,arg in SCORERS:
            pred=np.array([predict(kind,arg,np.delete(Xo,i,0),np.delete(yo,i),Xo[i:i+1])[0] for i in range(len(old))])
            for floor in FLOOR:
                s=stats(apply(pred,texts,floor,0),yo); runs.append(dict(prefix=name,scorer=kind,arg=arg,floor=floor,**s,score=s["exact"]-.5*s["low"]))
    runs.sort(key=lambda r:-r["score"]); json.dump(runs,open("results/tune-runs.json","w"),indent=0)
    print(len(runs),"runs; best five on the old prompts:")
    for r in runs[:5]: print({k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()})
    yn=np.array([y for _,y in new]); tn=[p for p,_ in new]
    def hold(label,prefix,kind,arg,floor,train):
        V=vectors(prefix); Xo=V[:len(old)]
        idx=[i for i in range(len(old)) if i%30<10] if train==40 else list(range(len(old)))
        pred=apply(predict(kind,arg,Xo[idx],yo[idx],V[len(old):]),tn,floor,0)
        s=stats(pred,yn); print(f"HOLDOUT {label:8} exact={s['exact']:.0%} within1={s['within1']:.0%} too_low={s['low']:.0%} too_high={s['high']:.0%}",flush=True)
        json.dump(pred.tolist(),open(f"results/holdout-{label}.json","w"))
    hold("built","current","centroid",None,"current",40)
    b=runs[0]; hold("tuned",b["prefix"],b["scorer"],b["arg"],b["floor"],120)
    other=json.load(open(sys.argv[1])); o=np.array([T.index(other[str(i)]) for i in range(len(new))])
    s=stats(o,yn); print(f"SECOND LABELLER agreement exact={s['exact']:.0%} within1={s['within1']:.0%} too_low={s['low']:.0%}")
    L=np.array([len(p) for p in texts]); th=max(itertools.combinations_with_replacement(range(10,400,8),3),key=lambda th:(sum((L>x).astype(int) for x in th)==yo).mean())
    s=stats(sum((np.array([len(p) for p in tn])>x).astype(int) for x in th),yn); print(f"LENGTH ONLY exact={s['exact']:.0%}")
main()
