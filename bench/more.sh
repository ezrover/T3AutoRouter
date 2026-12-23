cd "$(dirname "$0")"
dl(){ curl -sL --fail -o "$2" "https://huggingface.co/$1/resolve/main/$2" || echo "FAIL $2"; }
dl LiquidAI/d1-3B-GGUF d1-3B-Q4_K_M.gguf
dl LiquidAI/d1-omni-600M-GGUF d1-omni-600M-Q8_0.gguf
for n in 0.8B 2B; do dl startlux-models/StartLux-Decision-v1.1-$n-Instant-GGUF StartLux-Decision-v1.1-$n-Instant-Q4_K_M.gguf; done
dl nexus-syntegra/Nexus-TinyDecision-L-1.7B-v2.0-SystemOne-Jev-GGUF Nexus-TinyDecision-L-1.7B-v2.0-SystemOne-Jev-Q4_K_M.gguf
dl zaharinea/T-Decision-1-2B-SystemOne-GGUF T-Decision-1-2B-SystemOne-Q4_K_M.gguf
dl iapp/OpenThai-SystemOne-GGUF OpenThai-SystemOne-v0.3-Q4_K_M.gguf
dl mradermacher/Dune-Router-Qwen3.5-2B-v4-GGUF Dune-Router-Qwen3.5-2B-v4.Q4_K_M.gguf
dl LiquidAI/LFM2.5-1.2B-Instruct-GGUF LFM2.5-1.2B-Instruct-Q4_K_M.gguf
python3 -u bench.py d13b,omni,sl08,sl2,nexus,tdec,othai,dune,lfm25
