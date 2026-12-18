import json,subprocess,time,statistics,sys,re
from prompts import P
src=open("bench.py").read()
exec(src[src.index("T=["):src.index("def post")])
S="Classify how difficult the user's request is. Do not answer it and use no tools. Reply with exactly one word: trivial, standard, hard or extreme.\n"+"\n".join(f"{k}: {v}" for k,v in D.items())
def cmd(who,p):
    if who=="haiku-5-5-low":
        return ["claude","-p","--model","claude-haiku-5-5","--effort","low","--tools","","--strict-mcp-config","--setting-sources","","--no-session-persistence","--system-prompt",S,"Request: "+p]
    return ["agy","--model","gemini-4-hydrogen-low","--mode","plan","--sandbox","--print-timeout","90s","-p",S+"\n\nRequest: "+p]
def run(who,limit=None):
    rows=[]
    for tier in T:
        for i,p in enumerate(P[tier][:limit]):
            s=time.time()
            r=subprocess.run(cmd(who,p),capture_output=True,text=True,timeout=150,cwd="empty",stdin=subprocess.DEVNULL)
            w=re.findall("|".join(T),r.stdout.lower())
            rows.append(dict(split="dev" if i<10 else "test",tier=tier,got=w[-1] if w else "invalid",sec=time.time()-s,prompt=p,raw=(r.stdout+r.stderr)[:300]))
            if len(rows)==4 and all(x["got"]=="invalid" for x in rows): print(who,"all invalid:",rows[-1]["raw"]); return
            if limit: print(who,tier,rows[-1]["got"],round(rows[-1]["sec"],1),rows[-1]["raw"][:100])
    if limit: return
    json.dump(rows,open(f"res-{who}.json","w"))
    for sp in ("dev","test"):
        R=[r for r in rows if r["split"]==sp]; big=[r for r in R if r["tier"] in ("hard","extreme")]
        under=sum(r["got"] in T and T.index(r["got"])<T.index(r["tier"]) for r in big)
        lat=sorted(r["sec"] for r in R)
        print(f"{who:24} {sp:4} exact={sum(r['got']==r['tier'] for r in R)/len(R):.0%} big_underrouted={under}/{len(big)} invalid={sum(r['got']=='invalid' for r in R)} med={statistics.median(lat):.1f}s p95={lat[int(len(lat)*.95)]:.1f}s",flush=True)
lim=int(sys.argv[1]) if len(sys.argv)>1 else None
run("haiku-5-5-low",lim)
