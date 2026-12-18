import json,subprocess,time,urllib.request,statistics,math
from prompts import P
T=["trivial","standard","hard","extreme"]
def post(body):
    r=urllib.request.Request("http://127.0.0.1:8766/v1/embeddings",json.dumps(body).encode(),{"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=120))["data"][0]["embedding"]
def norm(v):
    n=math.sqrt(sum(x*x for x in v)); return [x/n for x in v]
def run(name,model,prefix,extra):
    srv=subprocess.Popen(["llama-server","-m",model,"--port","8766","--embedding","-c","4096","-b","4096","-ub","4096"]+extra,stdout=open(f"log-{name}.txt","w"),stderr=subprocess.STDOUT)
    try:
        while True:
            if srv.poll() is not None: print(name,"SERVER FAILED",flush=True); return
            try: urllib.request.urlopen("http://127.0.0.1:8766/health",timeout=2); break
            except Exception: time.sleep(0.5)
        X=[]
        for t in T:
            for i,p in enumerate(P[t]):
                s=time.time(); v=norm(post({"input":prefix+p})); X.append((i<10,t,v,time.time()-s))
        train=[x for x in X if x[0]]; test=[x for x in X if not x[0]]
        med=statistics.median(x[3] for x in X)
        def sim(a,b): return sum(i*j for i,j in zip(a,b))
        def knn(k,v,pool):
            sc={}
            for s,t in sorted(((sim(v,x[2]),x[1]) for x in pool),reverse=True)[:k]: sc[t]=sc.get(t,0)+s
            return max(sc,key=sc.get)
        def centroid(v,pool):
            return max(T,key=lambda t:sim(v,norm([sum(c) for c in zip(*[x[2] for x in pool if x[1]==t])])))
        for label,f in [("knn5",lambda v,pool:knn(5,v,pool)),("knn9",lambda v,pool:knn(9,v,pool)),("centroid",centroid)]:
            for split,pairs in [("test(40 examples)",[(x,train) for x in test]),("leave-one-out(119)",[(x,X[:i]+X[i+1:]) for i,x in enumerate(X)])]:
                got=[(f(x[2],pool),x[1]) for x,pool in pairs]
                big=[(g,t) for g,t in got if t in ("hard","extreme")]
                print(f"{name+' '+label:28} {split:20} exact={sum(g==t for g,t in got)/len(got):.0%} big_underrouted={sum(T.index(g)<T.index(t) for g,t in big)}/{len(big)} med={med:.2f}s",flush=True)
    finally: srv.kill(); srv.wait()
run("embeddinggemma-2","embeddinggemma-2-Q8_0.gguf","task: classification | query: ",[])
run("qwen3-emb-0.6b","Qwen3-Embedding-0.6B-Q8_0.gguf","Instruct: Classify how difficult this request is for an AI assistant\nQuery: ",["--pooling","last"])
