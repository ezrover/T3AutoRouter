import json,subprocess,time,urllib.request,statistics,math,re
from prompts import P
T=["trivial","standard","hard","extreme"]
rows=[(i<10,t,p) for t in T for i,p in enumerate(P[t])]
dev=[r for r in rows if r[0]]; test=[r for r in rows if not r[0]]
def score(name,got,pairs):
    R=[(g,t) for g,(_,t,_) in zip(got,pairs)]; big=[x for x in R if x[1] in T[2:]]
    ex=sum(g==t for g,t in R); n=len(R); ph=ex/n; z=1.96; d=1+z*z/n
    c=(ph+z*z/2/n)/d; h=z*math.sqrt(ph*(1-ph)/n+z*z/4/n/n)/d
    print(f"{name:26} exact={ph:.0%} ({c-h:.0%}-{c+h:.0%}) low={sum(g in T and T.index(g)<T.index(t) for g,t in big)}/{len(big)} over={sum(g in T and T.index(g)>T.index(t) for g,t in R)}/{n}")
# length baseline: cut points fitted on dev
import itertools
L=lambda p:len(p); c=sorted({L(p) for _,_,p in dev}); c=[(a+b)/2 for a,b in zip(c,c[1:])]
th=max(itertools.combinations_with_replacement(c,3),key=lambda th:sum(sum(L(p)>x for x in th)==T.index(t) for _,t,p in dev))
score("length-only",[T[sum(L(p)>x for x in th)] for _,_,p in test],test)
# qwen embedding: variant picked by leave-one-out on dev only
srv=subprocess.Popen(["llama-server","-m",__import__("os").path.expanduser("~/.cache/t3-router/Qwen3-Embedding-0.6B-Q8_0.gguf"),"--port","8766","--embedding","--pooling","last","-c","4096","-b","4096","-ub","4096"],stdout=open("log-fair.txt","w"),stderr=subprocess.STDOUT)
try:
    while True:
        try: urllib.request.urlopen("http://127.0.0.1:8766/health",timeout=2); break
        except Exception: time.sleep(0.5)
    def emb(p):
        r=urllib.request.Request("http://127.0.0.1:8766/v1/embeddings",json.dumps({"input":"Instruct: Classify how difficult this request is for an AI assistant\nQuery: "+p}).encode(),{"Content-Type":"application/json"})
        v=json.load(urllib.request.urlopen(r,timeout=120))["data"][0]["embedding"]; n=math.sqrt(sum(x*x for x in v)); return [x/n for x in v]
    V={p:emb(p) for _,_,p in rows}
finally: srv.kill(); srv.wait()
sim=lambda a,b:sum(x*y for x,y in zip(a,b))
def knn(k):
    def f(p,pool):
        sc={}
        for s,t in sorted(((sim(V[p],V[q]),t) for _,t,q in pool),reverse=True)[:k]: sc[t]=sc.get(t,0)+s
        return max(T[::-1],key=lambda t:sc.get(t,0))
    return f
def centroid(p,pool):
    def m(t):
        v=[sum(c) for c in zip(*[V[q] for _,u,q in pool if u==t])]; return sim(V[p],v)/math.sqrt(sim(v,v))
    return max(T,key=m)
F={"knn5":knn(5),"knn9":knn(9),"centroid":centroid}
loo={n:sum(f(r[2],dev[:i]+dev[i+1:])==r[1] for i,r in enumerate(dev)) for n,f in F.items()}
best=max(loo,key=loo.get); print("dev leave-one-out",loo,"-> pick",best)
got=[F[best](p,dev) for _,_,p in test]; score("qwen-emb "+best,got,test)
json.dump([dict(tier=t,got=g,prompt=p) for g,(_,t,p) in zip(got,test)],open("res-qwen3-emb.json","w"))
# Haiku given the same 40 examples
src=open("bench.py").read(); exec(src[src.index("T=["):src.index("def post")])
S="Classify how difficult the user's request is. Do not answer it and use no tools. Reply with exactly one word: trivial, standard, hard or extreme.\n"+"\n".join(f"{k}: {v}" for k,v in D.items())+"\nLabelled examples:\n"+"\n".join(f"{p} => {t}" for _,t,p in dev)
got=[]
for _,_,p in test:
    r=subprocess.run(["claude","-p","--model","claude-haiku-5-5","--effort","low","--tools","","--strict-mcp-config","--setting-sources","","--no-session-persistence","--system-prompt",S,"Request: "+p],capture_output=True,text=True,timeout=150,cwd="empty",stdin=subprocess.DEVNULL)
    w=re.findall("|".join(T),r.stdout.lower()); got.append(w[-1] if w else "invalid")
json.dump([dict(tier=t,got=g,prompt=p) for g,(_,t,p) in zip(got,test)],open("res-haiku-fewshot.json","w"))
score("haiku + 40 examples",got,test)
for n in ("haiku-5-5-low","d1-3b-score"):
    R={r["prompt"]:r["got"] for r in json.load(open(f"res-{n}.json"))}; score(n+" (no examples)",[R[p] for _,_,p in test],test)
