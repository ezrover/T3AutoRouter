import re
src=open("bench.py").read(); exec(src[:src.index("M={")])
S="You are a query difficulty classifier for an LLM routing system.\nClassify each query as easy, medium, or hard based on the cognitive depth and domain expertise required to answer correctly.\nRespond with ONLY one word: easy, medium, or hard."
def f(p):
    w=re.findall("easy|medium|hard",chat([{"role":"system","content":S},{"role":"user","content":"Classify: "+p}],None).lower())
    return {"easy":"trivial","medium":"standard","hard":"hard"}[w[0]],None
run("brick","brick-complexity-2-eco-Q4_K_M.gguf",[("brick-eco (3 levels only)",f)],[])
