"""Zero-shot tier classification by a chat GGUF served with llama-server.

Usage: python3 chat9b.py LABEL MODEL.gguf [PORT]
Scores the 120 test prompts (index >= 10 per tier in prompts.py) the same way
bench/fair.py does: exact tier, hard/extreme sent too low, too high, median time.
Writes res-LABEL.json. Fixed prompt, no tuning on the test split.
"""
import json, os, re, statistics, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prompts import P
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench.py")).read()
exec(src[src.index("T=["):src.index("def post")])
label, model = sys.argv[1], sys.argv[2]
port = sys.argv[3] if len(sys.argv) > 3 else "8791"
test = [(t, p) for t in T for i, p in enumerate(P[t]) if i >= 10]
SYS = ("Classify how difficult the user's request is. Do not answer it and use no tools. "
       "Reply with exactly one word: trivial, standard, hard or extreme.\n"
       + "\n".join(f"{k}: {v}" for k, v in D.items()))
srv = subprocess.Popen(["llama-server", "-m", model, "--port", port, "-c", "4096", "--jinja"], stdout=open(f"log-{label}.txt", "w"), stderr=subprocess.STDOUT)
try:
    while True:
        try: urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2); break
        except Exception:
            if srv.poll() is not None: sys.exit(f"{label}: server exited, see log-{label}.txt")
            time.sleep(1)
    got, secs = [], []
    for _, p in test:
        body = {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": "Request: " + p}],
                "max_tokens": 8, "temperature": 0,
                "chat_template_kwargs": {"enable_thinking": False}}
        s = time.time()
        r = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                   {"Content-Type": "application/json"})
        out = json.load(urllib.request.urlopen(r, timeout=300))["choices"][0]["message"]["content"]
        secs.append(time.time() - s)
        w = re.findall("|".join(T), out.lower()); got.append(w[0] if w else "invalid")
finally:
    srv.kill(); srv.wait()
json.dump([dict(tier=t, got=g, prompt=p) for g, (t, p) in zip(got, test)], open(f"res-{label}.json", "w"))
big = [(g, t) for g, (t, _) in zip(got, test) if t in T[2:]]
n = len(test)
print(f"{label}: exact={sum(g == t for g, (t, _) in zip(got, test))}/{n} "
      f"too_low={sum(g in T and T.index(g) < T.index(t) for g, t in big)}/{len(big)} "
      f"too_high={sum(g in T and T.index(g) > T.index(t) for g, (t, _) in zip(got, test))}/{n} "
      f"invalid={got.count('invalid')} median={statistics.median(secs):.2f}s")
