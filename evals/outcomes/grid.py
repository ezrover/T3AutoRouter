"""Run every task on every setting through `t3 thread start`, grade with the hidden tests, delete the thread.
Usage: python3 grid.py WORKERS [setting,setting|all] [task,task|all]. Resumable: finished cells are skipped."""
import json,os,shutil,subprocess,sys,time,threading,queue
import tempfile
here=os.path.dirname(os.path.abspath(__file__)); tdir=f"{here}/tasks"; res=os.environ.get("T3_OUTCOMES_RESULTS",f"{here}/results.jsonl")
root=os.environ.get("T3_OUTCOMES_WORK") or os.path.join(tempfile.gettempdir(),"t3-outcomes")
CONFIGS={
 "haiku-low":("claudeAgent","claude-haiku-5-5",["effort=low"]),
 "haiku-medium":("claudeAgent","claude-haiku-5-5",["effort=medium"]),
 "sonnet-medium":("claudeAgent","claude-sonnet-5-6",["effort=medium"]),
 "sonnet-high":("claudeAgent","claude-sonnet-5-6",["effort=high"]),
 "opus-medium":("claudeAgent","claude-opus-5-6",["effort=medium"]),
 "opus-high":("claudeAgent","claude-opus-5-6",["effort=high"]),
 "fable-medium":("claudeAgent","claude-fable-5-2",["effort=medium"]),
 "fable-high":("claudeAgent","claude-fable-5-2",["effort=high"]),
 "astra-medium":("codex","gpt-6.3-astra",["reasoningEffort=medium"]),
 "astra-high":("codex","gpt-6.3-astra",["reasoningEffort=high"]),
 "sol-medium":("codex","gpt-6.2-sol",["reasoningEffort=medium"]),
 "gemini-medium":("antigravity","gemini-4-neon",["thought_level=medium"]),
 "gemini-high":("antigravity","gemini-4-neon",["thought_level=high"]),
 "plan-opus":("claudeAgent","claude-opus-5-6",["effort=medium"]),  # plan mode: Opus plans, cheaper Claude agents work
 "plan-sonnet":("claudeAgent","claude-sonnet-5-6",["effort=medium"]),  # the same plan, with a cheaper planner
}
T3=shutil.which("t3") or "t3"  # Windows installs t3.cmd, which a bare name does not find
def plan_message(task_text):
    """The plan-mode message: plan.md with Claude-only workers, plus how this host spawns them."""
    sys.path.insert(0,os.path.join(here,"..","..","harness","skill","t3-router")); import t3route
    t3route.ROUTES["exclude"]=[m for m in ("gemini-4-neon","gpt-6.3-astra","gpt-6.2-sol")]
    note="\n\n(Host: spawn each worker with the Agent tool and set its model field to haiku, sonnet or opus to match the table.)"
    return t3route.planned(task_text)["prompt"].replace("\n\nTask:\n",note+"\n\nTask:\n",1)
lock=threading.Lock()
def done():
    s=set()
    if os.path.exists(res):
        for l in open(res):
            r=json.loads(l)
            if not r.get("infra"): s.add((r["task"],r["config"]))
    return s
def run(task,label):
    prov,model,opts=CONFIGS[label]
    d=f"{root}/runs/{task}__{label}"
    shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
    src=f"{tdir}/{task}"
    shutil.copytree(f"{src}/files",d,dirs_exist_ok=True)
    prompt=open(f"{src}/prompt.md").read().strip()
    subprocess.run("git init -q && git add -A && git -c user.name=p -c user.email=p@p commit -qm base",shell=True,cwd=d,capture_output=True)
    subprocess.run([T3,"project","add","--title",f"grid-{task}-{label}",d],capture_output=True,text=True)
    cmd=[T3,"thread","start","--wait","--json","--provider",prov,"--model",model]
    for o in opts: cmd+=["--option",o]
    cmd+=[d,"-"]  # the message goes through stdin: a .cmd wrapper would mangle quotes and newlines in an argument
    message=prompt+"\n\nWork only in this folder. Do not ask questions."
    if label.startswith("plan"): message=plan_message(message)
    t=time.time()
    try: r=subprocess.run(cmd,input=message,capture_output=True,text=True,encoding="utf-8",timeout=1500); code=r.returncode; so=r.stdout; se=r.stderr
    except subprocess.TimeoutExpired: code=-9; so=""; se="timeout"
    el=time.time()-t
    shutil.copy(f"{src}/hidden_test.py",f"{d}/_hidden_test.py")
    try: g=subprocess.run([sys.executable,"-m","pytest","-q","-x","-p","no:cacheprovider","_hidden_test.py"],cwd=d,capture_output=True,text=True,timeout=90)
    except subprocess.TimeoutExpired: g=subprocess.CompletedProcess([],1,"hidden-test timeout","")
    try: j=json.loads(so); status=j.get("status"); tid=j.get("threadId")
    except Exception: status=None; tid=None
    out={"task":task,"config":label,"exit":code,"status":status,"sec":round(el,1),"pass":g.returncode==0,
         "infra": status is None or code in (-9,) or (code!=0 and "rate" in (se+so).lower()),
         "tail":g.stdout[-300:],"err":se[-200:],"thread":None}  # thread ids are private to one machine; do not record them
    subprocess.run([T3,"project","remove","--force",d],capture_output=True,text=True)
    with lock: open(res,"a").write(json.dumps(out)+"\n")
    shutil.rmtree(d,ignore_errors=True)
def main(tasks,labels,workers):
    os.makedirs(root,exist_ok=True)
    have=done(); q=queue.Queue()
    for t in tasks:
        for l in labels:
            if (t,l) not in have: q.put((t,l))
    def w():
        while True:
            try: t,l=q.get_nowait()
            except queue.Empty: return
            try: run(t,l)
            except Exception as e:
                with lock: open(res,"a").write(json.dumps({"task":t,"config":l,"infra":True,"err":repr(e)[:200]})+"\n")
    ths=[threading.Thread(target=w) for _ in range(workers)]
    [x.start() for x in ths]; [x.join() for x in ths]
if __name__=="__main__":
    ts=sorted(x for x in os.listdir(tdir) if os.path.isdir(f"{tdir}/{x}"))
    labels=sys.argv[2].split(",") if len(sys.argv)>2 and sys.argv[2]!="all" else list(CONFIGS)
    if len(sys.argv)>3 and sys.argv[3]!="all": ts=sys.argv[3].split(",")
    main(ts,labels,int(sys.argv[1]))
