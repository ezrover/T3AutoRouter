import json,re,sys,time,statistics,itertools,torch,numpy as np
from prompts import P
src=open("bench.py").read(); exec(src[src.index("T=["):src.index("def post")])
rows=[(i<10,t,p) for t in T for i,p in enumerate(P[t])]
def report(name,got,secs,note=""):
    for sp,dev in (("test",False),):
        R=[(g,t) for g,(d,t,_) in zip(got,rows) if d==dev]; big=[(g,t) for g,t in R if t in ("hard","extreme")]
        print(f"{name:30} test exact={sum(g==t for g,t in R)/len(R):.0%} big_underrouted={sum(T.index(g)<T.index(t) for g,t in big)}/{len(big)} med={statistics.median(secs):.2f}s {note}",flush=True)
def timed(f):
    out=[];secs=[]
    for _,_,p in rows:
        s=time.time(); out.append(f(p)); secs.append(time.time()-s)
    return out,secs
def fit(scores):
    dev=[(s,T.index(t)) for s,(d,t,_) in zip(scores,rows) if d]
    c=sorted({s for s,_ in dev}); c=[(a+b)/2 for a,b in zip(c,c[1:])]
    best=max(itertools.combinations_with_replacement(c,3),key=lambda th:sum(sum(s>x for x in th)==y for s,y in dev))
    return [T[sum(s>x for x in best)] for s in scores]
def tamarillo(size):
    from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
    d=f"hf/prompt-complexity-router-{size}"; tk=AutoTokenizer.from_pretrained(d); m=M.from_pretrained(d).eval()
    def f(p):
        with torch.no_grad(): pr=m(**tk(p,return_tensors="pt",truncation=True,max_length=512)).logits.softmax(-1)[0]
        return float(pr[0]-pr[-1])
    s,t=timed(f); report("tamarillo-"+size,fit(s),t,"(cut points fitted on 40)")
def nvidia():
    import torch.nn as nn
    from transformers import AutoModel,AutoTokenizer,AutoConfig
    from huggingface_hub import PyTorchModelHubMixin
    d="hf/prompt-task-and-complexity-classifier"
    md=open(d+"/README.md").read(); code=md[md.index("class MeanPooling"):]; code=code[:code.index("config = AutoConfig")]
    code=code.replace('"microsoft/DeBERTa-v3-base"','"hf/DeBERTa-v3-base"')
    g={"nn":nn,"torch":torch,"np":np,"AutoModel":AutoModel,"PyTorchModelHubMixin":PyTorchModelHubMixin}; exec(code,g)
    cfg=AutoConfig.from_pretrained(d)
    m=g["CustomModel"](target_sizes=cfg.target_sizes,task_type_map=cfg.task_type_map,weights_map=cfg.weights_map,divisor_map=cfg.divisor_map)
    from safetensors.torch import load_file
    miss=m.load_state_dict(load_file(d+"/model.safetensors"),strict=False); m.eval()
    tk=AutoTokenizer.from_pretrained(d)
    dims=["reasoning","creativity_scope","constraint_ct","domain_knowledge","contextual_knowledge","number_of_few_shots"]
    def f(p):
        with torch.no_grad(): r=m(tk(p,return_tensors="pt",truncation=True,max_length=512))
        keys=[k for k in r if k in dims or k.replace("_scope","") in dims]
        v=r.get("prompt_complexity_score")
        return float(v[0]) if v else float(np.mean([r[k][0] for k in keys]))
    s,t=timed(f); report("nvidia-complexity",fit(s),t,f"(cut points fitted on 40; missing={len(miss.missing_keys)} unexpected={len(miss.unexpected_keys)})")
def lfm():
    from transformers import AutoModel,AutoTokenizer
    d="hf/LFM2.5-Encoder-350M-Prompt-Router"
    from transformers import PreTrainedTokenizerFast
    c=json.load(open(d+"/tokenizer_config.json"))
    tk=PreTrainedTokenizerFast(tokenizer_file=d+"/tokenizer.json",**{k:v for k,v in c.items() if k.endswith("_token") and isinstance(v,str)}); m=AutoModel.from_pretrained(d,trust_remote_code=True).eval()
    routes=list(D.values())
    def f(p):
        r=m.route(p,routes,tokenizer=tk)
        if isinstance(r,dict): best=max(r,key=r.get)
        elif isinstance(r[0],(tuple,list)): best=max(r,key=lambda x:x[1])[0]
        elif isinstance(r[0],dict): b=max(r,key=lambda x:x["score"]); best=b.get("route") or b.get("label")
        else: best=r[0]
        return T[routes.index(best)]
    g,t=timed(f); report("lfm2.5-encoder-350m",g,t)
def gli():
    from gliclass import GLiClassModel,ZeroShotClassificationPipeline
    from transformers import AutoTokenizer
    d="hf/gliclass-v4-edge"; m=GLiClassModel.from_pretrained(d).eval(); tk=AutoTokenizer.from_pretrained(d)
    pipe=ZeroShotClassificationPipeline(m,tk,classification_type="single-label",device="cpu")
    labels=list(D.values())
    def f(p):
        r=pipe(p,labels,threshold=0.0)[0]; return T[labels.index(max(r,key=lambda x:x["score"])["label"])]
    g,t=timed(f); report("gliclass-v4-edge",g,t)
for n,fn in [("lfm",lfm)]:
    try: fn()
    except Exception as e: print(n,"FAILED",type(e).__name__,str(e)[:300],flush=True)
