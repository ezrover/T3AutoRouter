import sys,json,subprocess,re,time
NO="Answer from this message alone. Do not use any tools or touch files. "
TASKS={ # model: (task suited to its documented strength, regex the right answer must match)
"claude-haiku-5-5":("Extraction: from 'Order #A-4471 shipped 2026-03-09 to Lima, total $58.20' output JSON with keys order, date, city, total.",r'(?s)A-4471.*2026-03-09.*Lima.*58\.2'),
"claude-sonnet-5-6":("Fix this Python bug and show the corrected line only: def last_n(xs, n): return xs[-n:]  # must return [] when n == 0",r'n\s*(==\s*0|else|>\s*0|<=\s*0|if n)|len\(xs\)\s*-\s*n'),
"claude-opus-5-6":("Two threads run `if balance >= amt: balance -= amt` with balance=100, amt=80, no lock. State the worst final balance and the one-word name of this bug class.",r'(?s)(-60|−60).*(race|TOCTOU)|(race|TOCTOU).*(-60|−60)'),
"claude-fable-5-2":("How many integers n from 1 to 1000 make n^2+n+1 divisible by 7? Reply with the number.",r'\b286\b'),
"gemini-4-neon":("A job takes 6 workers 10 days. After 4 days, 2 workers leave. Total days to finish? Reply with the number.",r'\b13\b')}
rows=[]
for model,(task,want) in TASKS.items():
    g=model.startswith("gemini")
    for effort in (["low","medium","high","xhigh"] if g else ["low","medium","high","xhigh","max"]):
        s=time.time()
        cmd=["t3","thread","start",__import__("os").path.abspath(".."),NO+task,"--provider","antigravity" if g else "claudeAgent","--model",model,"--option",("thought_level=" if g else "effort=")+effort,"--title",f"router test {model} {effort}","--wait","--json"]
        try:
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=300); out=r.stdout+r.stderr; rc=r.returncode
        except subprocess.TimeoutExpired: out="timeout"; rc=-1
        tid=re.search(r'"threadId":\s*"([^"]+)"',out) or re.search(r'Thread (\S+)',out)
        try:
            j=json.loads(out[out.index("{"):out.rindex("}")+1]); text=json.dumps({k:v for k,v in j.items() if k not in("threadId","runId")})
        except Exception: text=out
        ok=rc==0 and bool(re.search(want,text,re.I))
        rows.append(dict(model=model,effort=effort,ok=ok,rc=rc,sec=round(time.time()-s),thread=tid.group(1) if tid else None,out=out[-600:]))
        print(model,effort,"PASS" if ok else f"FAIL rc={rc}",rows[-1]["sec"],"s",flush=True)
        json.dump(rows,open("res-matrix.json","w"),indent=1)
        if g and not ok: print(out[-400:])
