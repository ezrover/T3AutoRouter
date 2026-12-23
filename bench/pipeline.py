import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'harness/skill/t3-router')); sys.dont_write_bytecode=True
import t3route; from prompts import P
T=t3route.TIERS; got=[(t3route.decide(p,strict=True)["tier"],t) for t in T for p in P[t][10:]]
json.dump(got,open("res-pipeline.json","w"))
print("pipeline exact=%d/80 low=%d/40 over=%d/80"%(sum(g==t for g,t in got),sum(T.index(g)<T.index(t) for g,t in got if t in T[2:]),sum(T.index(g)>T.index(t) for g,t in got)))
