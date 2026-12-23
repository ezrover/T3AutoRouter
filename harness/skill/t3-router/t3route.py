#!/usr/bin/env python3
"""Pick a model and effort for a prompt and start a T3 Code thread with them."""
import argparse, functools, hashlib, json, math, operator, os, re, shlex, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import engine, routerlog

HERE = Path(__file__).resolve().parent
PREFIX = "Instruct: Classify how difficult this request is for an AI assistant\nQuery: "
TIERS = ["trivial", "standard", "hard", "extreme"]
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
EMBED_TIMEOUT = 60
ROUTES = json.loads((HERE / "routes.json").read_bytes())
COSTS_FILE = HERE / "costs.json"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("embedding redirects disabled")


def embed(text):
    endpoint = engine.external()
    url, model = endpoint or (engine.base() + "/v1/embeddings", engine.model_file().name)
    headers = {"Content-Type": "application/json"}
    if endpoint and os.environ.get("T3_ROUTER_EMBED_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["T3_ROUTER_EMBED_KEY"]
    request = urllib.request.Request(url, json.dumps({"input": PREFIX + text, "model": model}).encode(), headers)
    send = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open if endpoint else engine.LOCAL.open
    with send(request, timeout=EMBED_TIMEOUT) as response:
        vector = json.load(response)["data"][0]["embedding"]
    norm = math.sqrt(sum(x * x for x in vector))
    if not norm or not math.isfinite(norm):
        raise ValueError("invalid embedding")
    return [x / norm for x in vector]


def solve(matrix, targets):
    """Gauss-Jordan elimination with partial pivoting: return X where matrix X = targets."""
    n = len(matrix)
    rows = [matrix[i] + targets[i] for i in range(n)]
    for column in range(n):
        pivot = max(range(column, n), key=lambda r: abs(rows[r][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        lead = rows[column][column]
        rows[column] = [x / lead for x in rows[column]]
        for r in range(n):
            if r != column and rows[r][column]:
                factor = rows[r][column]
                rows[r] = [x - factor * y for x, y in zip(rows[r], rows[column])]
    return [row[n:] for row in rows]


def fit(vectors, labels, ridge=0.3):
    """Ridge regression from prompt vectors to tiers. Return (mean, one weight vector per tier)."""
    mean = [sum(c) / len(vectors) for c in zip(*vectors)]
    centred = [[x - m for x, m in zip(v, mean)] for v in vectors]
    gram = [[sum(map(operator.mul, a, b)) + (ridge if i == j else 0) for j, b in enumerate(centred)]
            for i, a in enumerate(centred)]
    targets = [[(label == t) - 1 / len(TIERS) for t in range(len(TIERS))] for label in labels]
    alpha = solve(gram, targets)
    weights = [[sum(map(operator.mul, column, (a[t] for a in alpha))) for column in zip(*centred)]
               for t in range(len(TIERS))]
    return mean, weights


def trained_model():
    source = (HERE / "examples.json").read_bytes()
    cached = engine.CACHE / f"ridge-{engine.model_tag()}-{hashlib.sha256(source).hexdigest()[:12]}.json"
    try:
        return json.loads(cached.read_bytes())
    except (FileNotFoundError, ValueError):
        pass
    examples = [(p, TIERS.index(tier)) for tier, prompts in json.loads(source).items() for p in prompts]
    vectors = [embed(p) for p, _ in examples]
    mean, weights = fit(vectors, [label for _, label in examples])
    model = {"mean": mean, "weights": weights, "examples": [[p, v] for (p, _), v in zip(examples, vectors)]}
    with engine.atomic_output(cached) as temp:
        temp.write_text(json.dumps(model))
    return model


def classify(prompt):
    """Return (tier, closest examples): the tier the fitted regression scores highest."""
    engine.ensure_server()
    if engine.external() or (engine.model_size() == "0.6B" and os.environ.get("T3_ROUTER_POLICY", "hybrid") == "hybrid"):
        head = json.loads((HERE / "hybrid.json").read_bytes())
        query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
        return hybrid_choice(head, query, prompt)
    model = trained_model()
    query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
    if len(query) != len(model["mean"]):
        raise ValueError("embedding dimension differs from the fitted model")
    centred = [x - m for x, m in zip(query, model["mean"])]
    scores = [sum(map(operator.mul, centred, w)) for w in model["weights"]]
    closest = sorted(((sum(map(operator.mul, query, v)), p) for p, v in model["examples"]), reverse=True)
    return TIERS[scores.index(max(scores))], [p for _, p in closest[:3]]


def _sigmoid(z):
    z = max(-40.0, min(40.0, float(z)))
    return 1.0 / (1.0 + math.exp(-z))


def _pass_prob_for(model, pass_probs):
    """Look up a calibrated P(pass | prompt, model) by exact model ID only (never map across generations)."""
    if not pass_probs or model not in pass_probs:
        return None
    return pass_probs[model]


def hybrid_choice(head, vector, prompt):
    features = vector + [math.log1p(len(prompt))]
    if any(len(w) != len(features) for w in head["weights"]):
        raise ValueError("the hybrid requires Qwen3-Embedding-0.6B with 1024 dimensions")
    scores = {name: bias + sum(map(operator.mul, features, weights))
              for name, bias, weights in zip(head["models"], head["bias"], head["weights"])}
    tiers = {"claude-sonnet-4-6": "standard", "claude-opus-4-6": "hard"}
    winner = max(tiers, key=scores.__getitem__)
    detail = {"hybrid": winner, "scores": scores}
    cal = head.get("calibration")
    if isinstance(cal, dict) and cal.get("models"):
        lmean = float(cal.get("length_mean", 0.0))
        lstd = float(cal.get("length_std", 1.0)) or 1.0
        cal_features = vector + [(math.log1p(len(prompt)) - lmean) / lstd]
        if all(len(w) == len(cal_features) for w in cal["weights"]):
            shifts = cal.get("shift") or [0.0] * len(cal["models"])
            detail["pass_probs"] = {
                name: round(_sigmoid(scale * (bias + sum(map(operator.mul, cal_features, weights))) + shift), 4)
                for name, bias, scale, shift, weights in zip(cal["models"], cal["bias"], cal["scale"], shifts, cal["weights"])
            }
    return tiers[winner], detail


def small_edit(prompt):
    """True when the four-tier ridge model on the example prompts calls this prompt trivial.
    The default head only ranks Sonnet against Opus, so it cannot reach the trivial tier by itself.
    The model saw only short prompts: a longer one is outside what it can judge, so it gets no vote."""
    model = trained_model()
    if len(prompt) > max(len(text) for text, _ in model["examples"]):
        return False
    query = embed(prompt[:4000] + prompt[-2000:] if len(prompt) > 6000 else prompt)
    if len(query) != len(model["mean"]):
        return False
    centred = [x - m for x, m in zip(query, model["mean"])]
    scores = [sum(map(operator.mul, centred, w)) for w in model["weights"]]
    return TIERS[scores.index(max(scores))] == "trivial"


_T3_WRAPPER_RE = re.compile(
    r"^\s*(?:<external_[^>]*>.*?</external_[^>]*>\s*)*"
    r"<t3_code_instructions>.*?</t3_code_instructions>\s*"
    r"<user_request>\s*(.*)\s*</user_request>"
    r"(?:\s*<(?:runtime_info|pull_request_linking|t3_[a-z0-9_]+)>.*?</(?:runtime_info|pull_request_linking|t3_[a-z0-9_]+)>)*\s*$",
    re.S,
)


def strip_notice(prompt):
    """Drop T3's anchored ACP instruction wrapper and leading notice line without touching plain user text."""
    text = prompt or ""
    match = _T3_WRAPPER_RE.match(text)
    if match:
        text = match.group(1)
    return re.sub(r"^\s*\[T3 Code:[^\]]*\]\s*", "", text).strip()


def effective_effort(model, effort, capabilities=None):
    spec = provider_spec(model, capabilities=capabilities)
    efforts = spec.get("efforts")
    if not efforts:
        return effort
    if effort in efforts:
        return effort
    # Fall back to the closest lower supported effort in EFFORTS order, else "medium" if supported, else first.
    if effort in EFFORTS:
        idx = EFFORTS.index(effort)
        for cand in reversed(EFFORTS[:idx]):
            if cand in efforts:
                return cand
    return "medium" if "medium" in efforts else efforts[0]


SELF_ROUTER_IDS = {"claudeRouter"}
SELF_ROUTER_NAMES = {"t3 router", "t3 auto router", "auto router"}
CANONICAL_PROVIDER_IDS = {"claudeAgent", "codex", "antigravity"}
EFFORT_OPTION_IDS = ("effort", "reasoningEffort", "thought_level")


def _unwrap_mcp_payload(payload):
    """Unwrap T3 `acp-mcp-call` envelopes (`structuredContent` or JSON text content) if present."""
    if not isinstance(payload, dict):
        return None
    if isinstance(payload.get("providers"), list):
        return payload
    sc = payload.get("structuredContent")
    if isinstance(sc, dict) and isinstance(sc.get("providers"), list):
        return sc
    content = payload.get("content")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                try:
                    inner = json.loads(item["text"])
                except ValueError:
                    continue
                if isinstance(inner, dict) and isinstance(inner.get("providers"), list):
                    return inner
    return None


def _is_self_router(pid, driver, display, prov_models):
    self_id = os.environ.get("T3_ROUTER_SELF_PROVIDER_ID", "").strip()
    if self_id and pid == self_id:
        return True
    if pid in SELF_ROUTER_IDS:
        return True
    if display in SELF_ROUTER_NAMES or re.search(r"\bt3[- ]?(?:auto[- ]?)?router\b", display):
        return True
    if driver == "acpRegistry" and all(isinstance(m, dict) and m.get("id") == "auto" for m in prov_models):
        return True
    return False


def _parse_capabilities(payload):
    """Normalize orchestrator_capabilities JSON (bare or MCP-enveloped) into enabled model specs."""
    data = _unwrap_mcp_payload(payload)
    if not data:
        return None
    models = {}
    by_driver = {}
    # Process canonical provider IDs first so a secondary/custom instance never overwrites them.
    providers = sorted(
        (p for p in data["providers"] if isinstance(p, dict)),
        key=lambda p: (0 if p.get("providerInstanceId") in CANONICAL_PROVIDER_IDS else 1),
    )
    for prov in providers:
        pid = prov.get("providerInstanceId")
        driver = prov.get("driverKind")
        display = str(prov.get("displayName") or "").strip().lower()
        constraints = prov.get("constraints") or []
        prov_models = prov.get("models") or []
        if not pid or not prov_models:
            continue
        if _is_self_router(pid, driver, display, prov_models):
            continue
        if any("disabled" in str(c).lower() for c in constraints):
            continue
        if prov.get("canRunChildTask") is False:
            continue
        for entry in prov_models:
            if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
                continue
            mid = entry["id"]
            if mid in models:
                continue  # first (canonical) provider wins; never overwrite silently
            option_id, efforts = None, None
            for opt in entry.get("options") or []:
                if isinstance(opt, dict) and opt.get("id") in EFFORT_OPTION_IDS:
                    option_id = opt["id"]
                    vals = [v for v in (opt.get("values") or []) if isinstance(v, str)]
                    if vals:
                        efforts = vals
                    break
            models[mid] = {
                "provider": pid,
                "driver": driver or pid,
                "option": option_id,
                "efforts": efforts,
            }
            by_driver.setdefault(driver or pid, []).append(mid)
    runtime_mode = data.get("runtimeMode") if isinstance(data.get("runtimeMode"), str) else None
    if not models and runtime_mode is None:
        return None
    return {"models": models, "by_driver": by_driver, "runtime_mode": runtime_mode}


_CAPABILITIES_CACHE = {"ts": 0.0, "ttl": 0.0, "value": None}
_CAPABILITIES_TTL = 60.0
_CAPABILITIES_ERROR_TTL = 5.0


def clear_capabilities_cache():
    _CAPABILITIES_CACHE.update(ts=0.0, ttl=0.0, value=None)


def live_capabilities(*, force_refresh=False):
    """Query enabled T3 Code providers/models via the ACP MCP bridge when running inside T3 Code."""
    now = time.time()
    if not force_refresh and _CAPABILITIES_CACHE["ts"] and (now - _CAPABILITIES_CACHE["ts"]) < _CAPABILITIES_CACHE["ttl"]:
        return _CAPABILITIES_CACHE["value"]
    node = os.environ.get("T3_ACP_MCP_NODE")
    win_call = os.environ.get("T3_ACP_MCP_CALL")
    if not node and not win_call:
        return None
    try:
        if node:
            entrypoint = os.environ.get("T3_ACP_MCP_ENTRYPOINT")
            cmd = [node] + ([entrypoint] if entrypoint else []) + ["acp-mcp-call", "orchestrator_capabilities", "{}"]
            env = {**os.environ, "ELECTRON_RUN_AS_NODE": "1"}
            result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5, env=env)
        else:
            result = subprocess.run([win_call, "orchestrator_capabilities", "-"], input="{}",
                                    capture_output=True, text=True, timeout=5)
        if result.returncode != 0 or not result.stdout:
            event("capabilities_error", returncode=result.returncode, stderr=(result.stderr or "")[:300])
            _CAPABILITIES_CACHE.update(ts=now, ttl=_CAPABILITIES_ERROR_TTL, value=None)
            return None
        start = result.stdout.find("{")
        if start < 0:
            event("capabilities_error", error="no JSON object in output")
            _CAPABILITIES_CACHE.update(ts=now, ttl=_CAPABILITIES_ERROR_TTL, value=None)
            return None
        parsed = _parse_capabilities(json.loads(result.stdout[start:]))
        ttl = _CAPABILITIES_TTL if parsed is not None else _CAPABILITIES_ERROR_TTL
        if parsed is None:
            event("capabilities_error", error="unrecognized orchestrator_capabilities payload")
        _CAPABILITIES_CACHE.update(ts=now, ttl=ttl, value=parsed)
        return parsed
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        event("capabilities_error", error=f"{type(error).__name__}: {error}")
        _CAPABILITIES_CACHE.update(ts=now, ttl=_CAPABILITIES_ERROR_TTL, value=None)
        return None


def t3_usage_limits():
    """Read cached subscription limits from `t3 usage limits` (never consumes resets)."""
    if not (ROUTES.get("use_t3_limits") or os.environ.get("T3_ROUTER_USE_T3_LIMITS") == "1"):
        return None
    try:
        result = subprocess.run([t3_command(), "usage", "limits"], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=5)
        if result.returncode != 0 or not result.stdout:
            return None
        start = result.stdout.find("{")
        if start < 0:
            return None
        data = json.loads(result.stdout[start:])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    accounts = data.get("accounts") if isinstance(data, dict) else None
    if not isinstance(accounts, list):
        return None
    # Keep per-account window maps under each driver so multiple accounts never overwrite each other.
    by_driver = {}
    for acct in accounts:
        if not isinstance(acct, dict):
            continue
        driver = acct.get("driver")
        limits_obj = acct.get("limits")
        if not driver or not isinstance(limits_obj, dict):
            continue
        windows = limits_obj.get("windows")
        if not isinstance(windows, list):
            continue
        acct_windows = {}
        for win in windows:
            if not isinstance(win, dict):
                continue
            rem = win.get("remainingPercent")
            if isinstance(rem, (int, float)):
                wid = str(win.get("id") or "")
                acct_windows[wid] = float(rem)
        if acct_windows:
            by_driver.setdefault(driver, []).append(acct_windows)
    return by_driver or None


def provider_spec(model, decision_provider=None, capabilities=None):
    """Resolve (provider, option, efforts) for a model. An explicit decision_provider is preserved."""
    if capabilities and model in capabilities.get("models", {}):
        cap = capabilities["models"][model]
        if not decision_provider or decision_provider == cap["provider"]:
            return cap
        return {**cap, "provider": decision_provider}
    other = ROUTES["other_providers"].get(model)
    if other:
        if decision_provider and decision_provider != other["provider"]:
            return {**other, "provider": decision_provider}
        return other
    if decision_provider == "codex":
        return {"provider": "codex", "option": "reasoningEffort", "efforts": ["low", "medium", "high", "xhigh"]}
    return {"provider": decision_provider or ROUTES["provider"], "option": "effort", "efforts": EFFORTS}


def bounded_question(prompt):
    """Recognize a single lookup or explanation after optional background."""
    if len(prompt) > 700 or prompt.count("?") > 1 or len(prompt.splitlines()) > 3:
        return False
    # Do not discount action requests, investigations, proofs or sensitive decisions
    # just because they end with a request for an explanation.
    if re.search(
        r"\b(?:proof|prove|disprove|derive|research|investigate|design|architect\w*|implement\w*|"
        r"build|deploy\w*|migrat\w*|debug|fix|diagnos\w*|root cause|fail\w*|intermittent|"
        r"secur\w*|auth\w*|encryption|production|database|distributed|algorithm\w*|optimal\w*|"
        r"update|change|delete|remove|write|execute|run|install|configure|refactor|calculate|"
        r"patient|symptoms?|medical|legal|laws?|payment\w*|financial|safety|risk\w*|duty|abuse)\b|"
        r"https?://|[{}]|\\(?:begin|frac|sum)\b", prompt, re.I
    ):
        return False
    return bool(re.search(
        r"(?:^|[.!]\s+)(?:please |briefly )?(?:"
        r"(?:what (?:is the (?:meaning|definition|difference)|does .+? mean)|who wrote)\b[^?!.]*\?$|"
        r"(?:explain|define|identify|name|list|summarize|translate)\b[^.!?]*[.?]?$)",
        prompt, re.I))


def worker_table(check=None):
    """The models a planner may hand work to, cheapest expected cost first, from costs.json."""
    check = check or quota_checker()
    try:
        costs = json.loads(COSTS_FILE.read_bytes())["tiers"]
    except (OSError, ValueError, KeyError):
        costs = {}
    best = {}
    for tier in TIERS:
        for row in costs.get(tier, []) or [{"model": ROUTES["tiers"][tier][0], "effort": ROUTES["tiers"][tier][1],
                                            "expected": float("inf")}]:
            key = (row["model"], row["effort"])
            if check(row["model"])[0] and key not in best:
                best[key] = row["expected"]
    ranked = sorted(best, key=best.__getitem__)
    return "\n".join(f"- {m}, effort {e}" + ("" if best[m, e] == float("inf") else f" (expected cost {best[m, e]:.2f} Sonnet-medium runs)")
                     for m, e in ranked)


def planned(task, effort=None, check=None):
    """A decision that starts the planner model with the plan instructions and the worker table."""
    model, tier_effort = ROUTES.get("plan", {}).get("planner", ROUTES["tiers"]["hard"])
    text = (HERE / "plan.md").read_text(encoding="utf-8").replace("{workers}", worker_table(check))
    return {"model": model, "effort": effective_effort(model, effort or tier_effort), "prompt": text + task,
            "reason": "plan mode: " + model + " plans, cheaper agents do and are verified"}


def event(kind, **data):
    """Add one event to today's daily log (routerlog.py). Never raises."""
    return routerlog.write(engine.CACHE, kind, **data)


def decide(prompt, *, strict=False, trace=None, capabilities=None):
    """Return the decision for a prompt: override, then classifier, then risk floor.
    `trace`, when given, collects the router's reasoning steps for the daily log.
    `capabilities`, when given (or when T3_ROUTER_LIVE_CAPABILITIES=1), restricts and enables
    models according to live enabled T3 Code providers."""
    started = time.time()
    trace = {} if trace is None else trace
    if capabilities is None and os.environ.get("T3_ROUTER_LIVE_CAPABILITIES") == "1":
        capabilities = live_capabilities()
    try:
        decision = _decide(prompt, strict, trace, capabilities=capabilities)
    except Exception as error:
        event("decision_failed", prompt=prompt, error=f"{type(error).__name__}: {error}", trace=trace)
        raise
    event("decision", prompt=prompt, tier=decision.get("tier"), model=decision["model"], effort=decision["effort"],
          provider=decision.get("provider"), reason=decision["reason"], trace=trace,
          routed_prompt=decision["prompt"] if decision["prompt"] != strip_notice(prompt) else None,
          seconds=round(time.time() - started, 2))
    return decision


def override(prompt, trace, check=None):
    """The decision for a message that starts with !model or !plan, or None. It skips every rule below."""
    match = re.match(r"!(\w+)(?:[ \t]+(" + "|".join(EFFORTS) + r"))?(?=\s|$)", prompt)
    name = match.group(1) if match else None
    plan = name == "plan" and "plan" not in ROUTES["aliases"]
    if not plan and name not in ROUTES["aliases"]:
        return None
    task = prompt[match.end():].strip()
    if not task:
        raise ValueError("the message has no task")
    if plan:
        return {**planned(task, match.group(2), check=check), "reason": "your override: plan mode"}
    model = ROUTES["aliases"][name]
    trace["override"] = name
    return {"model": model, "effort": match.group(2) or "medium",
            "prompt": task, "reason": "your override"}


def first_tier(prompt, strict, trace):
    """Return (tier, reason, detail) from the classifier. When it fails, the standard tier, unless strict."""
    try:
        tier, closest = classify(prompt)
    except Exception as error:  # the router must still answer when the model is unavailable
        if strict:
            raise
        trace["classifier_error"] = f"{type(error).__name__}: {error}"
        return "standard", f"classifier unavailable ({type(error).__name__}), used the default", None
    trace["classifier_tier"] = tier
    trace["classifier"] = closest
    if isinstance(closest, dict):
        return tier, "Qwen + prompt length, preferred " + tier + " tier", closest
    return tier, "closest examples: " + "; ".join(f'"{c}"' for c in closest), closest


def lower_small_edit(prompt, tier, risk, closest, trace):
    if risk or tier == "trivial" or not isinstance(closest, dict):
        return None
    try:
        small = small_edit(prompt)
    except Exception as error:  # the default head's answer stands
        trace["small_edit_error"] = f"{type(error).__name__}: {error}"
        return None
    return ("trivial", "small, fully specified edit (four-tier model); no risk word") if small else None


def lower_bounded_question(prompt, tier, risk, closest, trace):
    if not risk and tier in ("hard", "extreme") and bounded_question(prompt):
        return "standard", "one explanation or lookup with limited scope"


def raise_to_risk_floor(prompt, tier, risk, closest, trace):
    if risk and TIERS.index(tier) < TIERS.index("hard"):
        return "hard", f'risk word "{risk.group(0)}" sets the minimum to hard'


# Applied in order. Each returns (new tier, reason) or None. The risk floor stays last, so no rule can lower its answer.
TIER_RULES = (lower_small_edit, lower_bounded_question, raise_to_risk_floor)


def _decide(prompt, strict, trace, capabilities=None):
    prompt = strip_notice(prompt)
    if not prompt:
        raise ValueError("the message has no task")
    caps = capabilities
    check = quota_checker(capabilities=caps)
    chosen = override(prompt, trace, check=check)
    if chosen:
        spec = provider_spec(chosen["model"], chosen.get("provider"), capabilities=caps)
        chosen["effort"] = effective_effort(chosen["model"], chosen["effort"], capabilities=caps)
        chosen["provider"] = spec["provider"]
        chosen["option"] = spec.get("option")
        return chosen
    tier, reason, closest = first_tier(prompt, strict, trace)
    risk = re.search(ROUTES["risk"], prompt, re.I)
    trace["risk_word"] = risk.group(0) if risk else None
    trace["prompt_chars"] = len(prompt)
    codex = os.environ.get("T3_ROUTER_CODEX_MODEL")
    if (codex and not risk and not bounded_question(prompt)
            and isinstance(closest, dict) and max(closest["scores"], key=closest["scores"].get) == "gpt-5.4"
            and check(codex)[0]):
        spec = provider_spec(codex, "codex", capabilities=caps)
        return {"tier": tier, "model": codex, "effort": effective_effort(codex, "medium", capabilities=caps),
                "prompt": prompt, "provider": spec["provider"], "option": spec.get("option"),
                "reason": "Qwen + prompt length, Codex preference"}
    for rule in TIER_RULES:
        change = rule(prompt, tier, risk, closest, trace)
        if change:
            trace["raised_from" if TIERS.index(change[0]) > TIERS.index(tier) else "lowered_from"] = tier
            tier, reason = change
    if not risk and tier in ROUTES.get("plan", {}).get("tiers", []):
        try:
            plan_decision = planned(prompt, check=check)
            spec = provider_spec(plan_decision["model"], capabilities=caps)
            return {**plan_decision, "provider": spec["provider"], "option": spec.get("option"), "tier": tier,
                    "reason": reason + f"; {tier} work runs in plan mode"}
        except (OSError, ValueError):
            pass  # no plan text or no usable planner: route as usual
    pass_probs = closest.get("pass_probs") if isinstance(closest, dict) else None
    model, effort, skipped = choose(tier, risky=bool(risk), check=check, pass_probs=pass_probs, capabilities=caps)
    trace["skipped"] = skipped
    own_model, own_effort = ROUTES["tiers"][tier]
    if (ROUTES.get("cost_aware") and (model, effort) != (own_model, own_effort)
            and (model, effort) in {tuple(x) for x in ROUTES.get("peers", {}).get(tier, [])}):
        trace["peer_over"] = own_model
        reason += f"; cost-aware peer over {own_model}"
    if skipped:
        reason += f"; skipped {', '.join(skipped)}"
    spec = provider_spec(model, capabilities=caps)
    return {"tier": tier, "model": model, "effort": effective_effort(model, effort, capabilities=caps),
            "provider": spec["provider"], "option": spec.get("option"), "prompt": prompt, "reason": reason}


USAGE_FILE = "usage.jsonl"


def threads_started(model, hours):
    """How many threads this router started with the model in the last `hours` hours."""
    cutoff, count = time.time() - hours * 3600, 0
    try:
        for line in (engine.CACHE / USAGE_FILE).read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("model") == model and row.get("t", 0) >= cutoff:
                count += 1
    except OSError:
        pass
    return count


def record_use(model, **detail):
    """Log one started thread: model plus tier, effort and thread id, so a later outcome can be matched to it."""
    try:
        engine.CACHE.mkdir(parents=True, exist_ok=True)
        with open(engine.CACHE / USAGE_FILE, "a") as f:
            f.write(json.dumps({"t": round(time.time()), "model": model, **detail}) + "\n")
    except OSError:
        pass  # the count is advice for later choices; never fail a launch over it


OUTCOMES = ("pass", "fail", "rework")


def record_outcome(thread, outcome):
    """Log how a routed thread turned out: pass, fail, or rework (usable, but someone had to fix it)."""
    if outcome not in OUTCOMES:
        raise ValueError("outcome must be one of " + ", ".join(OUTCOMES))
    engine.CACHE.mkdir(parents=True, exist_ok=True)
    with open(engine.CACHE / USAGE_FILE, "a") as f:
        f.write(json.dumps({"t": round(time.time()), "thread": thread, "outcome": outcome}) + "\n")
    event("outcome", thread=thread, outcome=outcome)


def _account_remaining_percent(model, driver, windows):
    """Minimum applicable remaining percentage for one account's window map."""
    if not windows:
        return None
    if driver == "claudeAgent":
        vals = []
        for k, v in windows.items():
            if k.startswith("seven_day_"):
                family = k[len("seven_day_"):]
                if family in model:
                    vals.append(v)
            else:
                vals.append(v)
        return min(vals) if vals else min(windows.values())
    if driver == "antigravity":
        gemini_vals = [v for k, v in windows.items() if k.startswith("gemini-")]
        if gemini_vals:
            return min(gemini_vals)
    return min(windows.values())


def _t3_remaining_percent(model, t3_limits, capabilities=None):
    """Conservative remaining quota percentage for a model across accounts from `t3 usage limits`, or None."""
    if not t3_limits:
        return None
    spec = provider_spec(model, capabilities=capabilities)
    driver = spec.get("driver") or spec.get("provider")
    account_list = t3_limits.get(driver)
    if not account_list:
        return None
    per_account = [_account_remaining_percent(model, driver, w) for w in account_list]
    per_account = [v for v in per_account if v is not None]
    return min(per_account) if per_account else None


def quota(model, capabilities=None, t3_limits=None):
    """Return (usable, why not, fraction of quota left or None). A model is skipped when excluded, when
    live T3 capabilities report it unavailable, when its local thread budget is spent, or when its
    remaining quota is below min_remaining_percent. A failing command never blocks."""
    if model in ROUTES.get("exclude", []):
        return False, "excluded in routes.json", None
    if capabilities is not None and model not in capabilities.get("models", {}):
        return False, "not available in enabled T3 providers", None
    limit = ROUTES.get("limits", {}).get(model) or {}
    left = None
    if "max_threads" in limit:
        hours = limit.get("per_hours", 24)
        used = threads_started(model, hours)
        if used >= limit["max_threads"]:
            return False, f"{used} of {limit['max_threads']} threads used in the last {hours} h", None
        left = 1 - used / limit["max_threads"]
    if limit.get("remaining_command"):
        try:
            out = subprocess.run(shlex.split(limit["remaining_command"]), stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=10).stdout
            remaining = float(out.strip().split()[0])
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return True, "", left
        if remaining < limit.get("min_remaining_percent", 0):
            return False, f"{remaining:g}% remaining, below {limit.get('min_remaining_percent', 0)}%", None
        left = min(left, remaining / 100) if left is not None else remaining / 100
    else:
        rem = _t3_remaining_percent(model, t3_limits, capabilities=capabilities)
        if rem is not None:
            min_pct = limit.get("min_remaining_percent", ROUTES.get("min_remaining_percent", 0))
            if (min_pct == 0 and rem <= 0) or (min_pct > 0 and rem < min_pct):
                why = f"{rem:g}% remaining" if min_pct == 0 else f"{rem:g}% remaining, below {min_pct}%"
                return False, why, None
            left = min(left, rem / 100) if left is not None else rem / 100
    return True, "", left


def quota_checker(capabilities=None):
    """quota() that asks about each model once. Use one per decision: a remaining_command may take 10 seconds,
    and every step of a decision should see the same answer."""
    limits = t3_usage_limits()
    if capabilities is None and limits is None:
        return functools.lru_cache(maxsize=None)(quota)
    return functools.lru_cache(maxsize=None)(lambda m: quota(m, capabilities=capabilities, t3_limits=limits))


def cost_ranked(tier, check, pass_probs=None):
    """The tier's setting and its declared peers, cheapest first, or None when cost-aware choice is off.

    Order = expected cost / quota left: a model with half its quota left costs twice as much to use, so
    scarce quota is spared for work that needs it. Expected cost comes from costs.json (evals/outcomes/costs.py),
    or when calibrated per-prompt pass probabilities and `run` cost are available, from
    `run + (1 - P(pass | prompt, model)) * failure_cost`. Only counts entries routes.json still lists for the tier."""
    if not ROUTES.get("cost_aware"):
        return None
    try:
        costs_data = json.loads(COSTS_FILE.read_bytes())
        rows = costs_data["tiers"][tier]
    except (OSError, ValueError, KeyError):
        return None
    failure_cost = float(costs_data.get("failure_cost", ROUTES.get("failure_cost_runs", 5.0)))
    allowed = {tuple(ROUTES["tiers"][tier])} | {tuple(x) for x in ROUTES.get("peers", {}).get(tier, [])}
    candidates = [row for row in rows if (row["model"], row["effort"]) in allowed]
    if not candidates:
        return None
    # Use per-prompt probabilities only when every candidate in the tier has an exact-ID probability and run cost,
    # so repository-based and grid/observed costs are never mixed in the same ranking.
    use_probs = all(_pass_prob_for(row["model"], pass_probs) is not None and "run" in row for row in candidates)
    ranked = []
    for row in candidates:
        entry = (row["model"], row["effort"])
        exp_cost = (row["run"] + (1.0 - _pass_prob_for(row["model"], pass_probs)) * failure_cost) if use_probs else row["expected"]
        ranked.append((exp_cost / max(check(row["model"])[2] or 1.0, 0.05), entry))
    return [entry for _, entry in sorted(ranked)] or None


def choose(tier, *, risky=False, check=None, pass_probs=None, capabilities=None):
    """Return (model, effort, skipped) for a tier: its own entry, then its fallbacks, then cheaper tiers,
    then enabled cross-provider fallbacks when live T3 capabilities are present."""
    check = check or quota_checker(capabilities=capabilities)
    chain = (cost_ranked(tier, check, pass_probs=pass_probs) or [tuple(ROUTES["tiers"][tier])]) + [tuple(x) for x in ROUTES.get("fallbacks", {}).get(tier, [])]
    chain += [tuple(ROUTES["tiers"][t]) for t in reversed(TIERS[:TIERS.index(tier)])]
    if capabilities is not None:
        seen = {m for m, _ in chain}
        for model in ROUTES.get("other_providers", {}):
            if model not in seen and model in capabilities.get("models", {}):
                chain.append((model, effective_effort(model, "medium", capabilities=capabilities)))
                seen.add(model)
    # R12: risky prompts stay on the hard/extreme tier models (plus any owner-configured risk_floor_models).
    floor = {ROUTES["tiers"][t][0] for t in ("hard", "extreme")} | set(ROUTES.get("risk_floor_models", []))
    skipped = []
    for model, effort in chain:
        if risky and model not in floor:
            skipped.append(f"{model} (below risk floor)")
            continue
        usable, why, _ = check(model)
        if usable:
            return model, effort, skipped
        if f"{model} ({why})" not in skipped:
            skipped.append(f"{model} ({why})")
    raise ValueError("no model is available: " + "; ".join(skipped))


def thread_args(decision):
    """The provider, model and effort options of `t3 thread start` for a decision."""
    spec = provider_spec(decision["model"], decision.get("provider"))
    option = decision["option"] if "option" in decision else spec.get("option", "effort")
    args = ["--provider", spec["provider"], "--model", decision["model"]]
    if option:
        args += ["--option", f"{option}={decision['effort']}"]
    return args


def decision_json(decision):
    """Structured decision payload for --router-check --json and external callers."""
    spec = provider_spec(decision["model"], decision.get("provider"))
    option = decision["option"] if "option" in decision else spec.get("option", "effort")
    return {
        "provider": spec["provider"],
        "model": decision["model"],
        "effort": decision["effort"],
        "option": option,
        "tier": decision.get("tier", "override"),
        "reason": decision["reason"],
    }


def t3_command():
    """The t3 executable. which() finds t3.cmd on Windows; an explicit PATH keeps it from also searching the current folder."""
    t3 = os.environ.get("T3_ROUTER_T3", "t3")
    return shutil.which(t3, path=os.environ.get("PATH", os.defpath)) or t3


def launch(decision, project):
    effort = decision["effort"]
    command = [t3_command(), "thread", "start", project, "-", *thread_args(decision), "--json"]
    if command[0].lower().endswith((".cmd", ".bat")) and any(set("&|<>^%") & set(a) for a in command[1:]):
        raise RuntimeError("the project path has a character that the Windows command shell would run")
    began = time.time()
    try:
        result = subprocess.run(command, input=decision["prompt"], capture_output=True, encoding="utf-8", timeout=90)
    except Exception as error:
        event("tool", name="t3 thread start", argv=command[1:], model=decision["model"], effort=effort,
              error=f"{type(error).__name__}: {error}", seconds=round(time.time() - began, 2))
        raise
    event("tool", name="t3 thread start", argv=command[1:], model=decision["model"], effort=effort,
          returncode=result.returncode, stdout=result.stdout, stderr=result.stderr,
          seconds=round(time.time() - began, 2))
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[:500])
    thread = json.loads(result.stdout[result.stdout.index("{"):])["threadId"]
    if not isinstance(thread, str) or not thread.strip():
        raise ValueError("T3 returned no thread ID")
    event("launch", thread=thread, model=decision["model"], effort=effort, tier=decision.get("tier"), project=project)
    record_use(decision["model"], tier=decision.get("tier"), effort=effort, thread=thread)
    return thread


def thread_snapshot(thread, messages=40):
    """The thread's state and latest messages from `t3 thread show --json`, or an error note."""
    command = [t3_command(), "thread", "show", thread, "--messages", str(messages), "--json"]
    began = time.time()
    try:
        out = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60)
        event("tool", name="t3 thread show", argv=command[1:], returncode=out.returncode,
              stderr=out.stderr, seconds=round(time.time() - began, 2))
        if out.returncode:
            return {"error": (out.stderr or out.stdout).strip()[:500]}
        data = json.loads(out.stdout[out.stdout.index("{"):])
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"}
    state = data.get("thread", {})
    keep = ("status", "model", "runCount", "itemCount", "settled", "settledAt", "createdAt", "updatedAt", "title")
    return {"state": {k: state.get(k) for k in keep}, "messages": data.get("messages", [])}


def collect(days_back=3):
    """Log the final state and messages of routed threads that have settled and whose result is not logged yet.
    Returns how many results were logged. Threads that are still running are looked at again next time."""
    done, started = set(), {}
    for day in routerlog.days(engine.CACHE)[-(days_back + 1):]:
        for e in routerlog.read_day(engine.CACHE, day):
            if e.get("kind") == "result" and e.get("settled"):
                done.add(e.get("thread"))
            elif e.get("kind") == "launch":
                started[e["thread"]] = e
    logged = 0
    for thread in started:
        if thread in done:
            continue
        snap = thread_snapshot(thread)
        settled = bool(snap.get("state", {}).get("settled"))
        event("result", thread=thread, settled=settled, **snap)
        logged += settled
    return logged


def describe(decision):
    tier = decision.get("tier", "override")
    return f"{decision['model']}, effort {decision['effort']} ({tier}).\nWhy: {decision['reason']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="the task, or - to read stdin")
    parser.add_argument("--status", action="store_true", help="show which models the router can use right now")
    parser.add_argument("--project", default=os.getcwd())
    parser.add_argument("--dry-run", action="store_true", help="show the choice, start nothing")
    parser.add_argument("--collect", action="store_true",
                        help="log the final messages of routed threads that finished, and drop day logs past the retention")
    parser.add_argument("--outcome", nargs=2, metavar=("THREAD", "RESULT"),
                        help="record how a routed thread turned out: pass, fail or rework")
    args = parser.parse_args()
    if args.status:
        check = quota_checker()
        for tier in TIERS:
            for model, effort in [ROUTES["tiers"][tier]] + ROUTES.get("fallbacks", {}).get(tier, []):
                usable, why, _ = check(model)
                print(f"{tier:9s} {model} {effort}: {'available' if usable else 'skipped, ' + why}")
        return
    if args.collect:
        print(f"Logged {collect()} finished thread result(s); pruned {len(routerlog.prune(engine.CACHE))} old day log(s).")
        return
    if args.outcome:
        try:
            record_outcome(*args.outcome)
        except ValueError as error:
            parser.error(str(error))
        return
    if not args.prompt:
        parser.error("give a task, or use --status or --outcome")
    try:
        decision = decide(sys.stdin.read() if args.prompt == "-" else args.prompt, strict=args.dry_run)
    except ValueError as error:
        parser.error(str(error))
    print(describe(decision))
    if not args.dry_run:
        print("Thread:", launch(decision, args.project))


if __name__ == "__main__":
    main()
