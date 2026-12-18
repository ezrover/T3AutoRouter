import json,sys,time,subprocess,urllib.request,statistics,os
from prompts import P
T=["trivial","standard","hard","extreme"]
D={"trivial":"A quick fact, chat reply, or one tiny obvious edit or command",
"standard":"An ordinary, well-defined task: a feature, script, test, document or simple bug fix",
"hard":"Difficult work needing investigation or care: unclear bugs, security, data migrations, concurrency, production risk, multi-part refactors",
"extreme":"A very large or research-level effort: designing or building a whole system, formal proofs, or work spanning weeks"}
def post(path,body):
    r=urllib.request.Request("http://127.0.0.1:8765"+path,json.dumps(body).encode(),{"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=120))
def chat(msgs,schema):
    b={"messages":msgs,"temperature":0,"max_tokens":30,"chat_template_kwargs":{"enable_thinking":False}}
    if schema: b["response_format"]={"type":"json_schema","json_schema":{"name":"r","schema":schema}}
    return post("/v1/chat/completions",b)["choices"][0]["message"]["content"]
def gen(p):
    s="Classify how difficult the user's request is. Do not answer it.\n"+"\n".join(f"{k}: {v}" for k,v in D.items())
    c=chat([{"role":"system","content":s},{"role":"user","content":"Request: "+p}],{"type":"object","properties":{"tier":{"enum":T}},"required":["tier"],"additionalProperties":False})
    return json.loads(c)["tier"],None
def arch(p):
    routes=json.dumps([{"name":k,"description":v} for k,v in D.items()])
    u=f"""You are a helpful assistant designed to find the best suited route.
You are provided with route description within <routes></routes> XML tags:
<routes>
{routes}
</routes>

<conversation>
{json.dumps([{"role":"user","content":p}])}
</conversation>

Your task is to decide which route is best suit with user intent on the conversation in <conversation></conversation> XML tags.  Follow the instruction:
1. If the latest intent from user is irrelevant or user intent is full filled, response with other route {{"route": "other"}}.
2. You must analyze the route descriptions and find the best match route for user latest intent.
3. You only response the name of the route that best matches the user's request, use the exact name in the <routes></routes>.

Based on your analysis, provide your response in the following JSON formats if you decide to match any route:
{{"route": "route_name"}}
"""
    c=chat([{"role":"user","content":u}],None)
    try: return json.loads(c.strip().replace("'",'"'))["route"],None
    except Exception: return "invalid",None
def d1(kind):
    def f(p):
        q={"type":kind,"instructions":"How difficult is this request for an AI assistant to carry out well?",
           "criteria":D if kind=="choice" else [D[t] for t in T]}
        a=post("/v1/systemone",{"state":p,"questions":{"t":q}})["answers"]["t"]
        if kind=="choice": return a["choice"],a["confidence"]
        pr=a["probabilities"]; v=list(pr.values()) if isinstance(pr,dict) else pr
        return T[max(range(4),key=lambda i:v[i])],max(v)
    return f
def run(name,model,fns,extra):
    t0=time.time()
    srv=subprocess.Popen(["llama-server","-m",model,"--port","8765","-c","4096","-b","4096","-ub","4096"]+extra,stdout=open(f"log-{name}.txt","w"),stderr=subprocess.STDOUT)
    try:
        while True:
            if srv.poll() is not None: print(name,"SERVER FAILED",flush=True); return
            try: urllib.request.urlopen("http://127.0.0.1:8765/health",timeout=2); break
            except Exception: time.sleep(0.5)
        load=time.time()-t0
        for label,fn in fns:
            rows=[]
            for tier in T:
                for i,p in enumerate(P[tier]):
                    s=time.time()
                    try: got,conf=fn(p)
                    except Exception as e: got,conf="invalid",None; err=str(e)
                    rows.append(dict(split="dev" if i<10 else "test",tier=tier,got=got,conf=conf,sec=time.time()-s,prompt=p))
                    if len(rows)==8 and all(r["got"]=="invalid" for r in rows): print(label,"all invalid:",err,flush=True); return
            json.dump(rows,open(f"res-{label}.json","w"))
            for sp in ("dev","test"):
                R=[r for r in rows if r["split"]==sp]
                acc=sum(r["got"]==r["tier"] for r in R)/len(R)
                big=[r for r in R if r["tier"] in ("hard","extreme")]
                under=sum(r["got"] in T and T.index(r["got"])<T.index(r["tier"]) for r in big)
                near=sum(r["got"] in T and abs(T.index(r["got"])-T.index(r["tier"]))<=1 for r in R)/len(R)
                lat=sorted(r["sec"] for r in R)
                print(f"{label:22} {sp:4} exact={acc:.0%} within1={near:.0%} big_underrouted={under}/{len(big)} med={statistics.median(lat):.2f}s p95={lat[int(len(lat)*.95)]:.2f}s load={load:.1f}s",flush=True)
    finally: srv.kill(); srv.wait()
M={"d1q4":("d1-2B-Q4_K_M.gguf",[("d1-q4-choice",d1("choice")),("d1-q4-score",d1("score"))]),
"d1q8":("d1-2B-Q8_0.gguf",[("d1-q8-choice",d1("choice")),("d1-q8-score",d1("score"))]),
"lfm3":("LFM3-1.7B-Q4_K_M.gguf",[("lfm3-1.7b",gen)]),
"q08":("Qwen3.5-0.8B-Q4_K_M.gguf",[("qwen3.5-0.8b",gen)]),
"q2":("Qwen3.5-2B-Q4_K_M.gguf",[("qwen3.5-2b",gen)]),
"arch":("Arch-Router-1.5B-Q4_K_M.gguf",[("arch-router-1.5b",arch)])}
def s1(k,f): return (f,[(k+"-choice",d1("choice")),(k+"-score",d1("score"))])
def g(k,f): return (f,[(k,gen)])
M.update({"d13b":s1("d1-3b","d1-3B-Q4_K_M.gguf"),
"omni":s1("d1-omni-600m","d1-omni-600M-Q8_0.gguf"),
"sl08":s1("startlux-0.8b","StartLux-Decision-v1.1-0.8B-Instant-Q4_K_M.gguf"),
"sl2":s1("startlux-2b","StartLux-Decision-v1.1-2B-Instant-Q4_K_M.gguf"),
"nexus":s1("nexus-1.7b","Nexus-TinyDecision-L-1.7B-v2.0-SystemOne-Jev-Q4_K_M.gguf"),
"tdec":s1("t-decision-2b","T-Decision-1-2B-SystemOne-Q4_K_M.gguf"),
"othai":s1("openthai-0.8b","OpenThai-SystemOne-v0.3-Q4_K_M.gguf"),
"dune":g("dune-router-2b","Dune-Router-Qwen3.5-2B-v4.Q4_K_M.gguf"),
"lfm25":g("lfm2.5-1.2b","LFM2.5-1.2B-Instruct-Q4_K_M.gguf")})
extra=sys.argv[2:]
for k in sys.argv[1].split(","): run(k,M[k][0],M[k][1],extra)
