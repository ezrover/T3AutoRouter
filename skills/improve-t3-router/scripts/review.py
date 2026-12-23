#!/usr/bin/env python3
"""Daily review helper for the router's own activity log (see SKILL.md).

  review.py digest [DAY]     counts, anomalies and the prompts worth reading for one day (default: yesterday)
  review.py journal JSON     append one entry to the improvement journal (kind review/change/verdict)
  review.py pending          changes from earlier days that still need a verdict today
  review.py show DAY KIND    print the full events of one kind for a day, for reading the raw prompts and replies
The log folder is the router's (T3_ROUTER_LOG_DIR, default <T3_ROUTER_CACHE>/logs). It holds private prompts."""
import collections, json, os, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "harness/skill/t3-router"))
sys.dont_write_bytecode = True
import routerlog

CACHE = Path(os.environ.get("T3_ROUTER_CACHE", Path.home() / ".cache/t3-router"))
JOURNAL = "journal"  # events of this kind in the day log are the self-improvement record


def short(text, n=160):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n] + "..."


def digest(day):
    events = routerlog.read_day(CACHE, day)
    if not events:
        return {"day": day, "events": 0, "note": "no activity logged"}
    kinds = collections.Counter(e["kind"] for e in events)
    decisions = [e for e in events if e["kind"] == "decision"]
    launches = {e["thread"]: e for e in events if e["kind"] == "launch"}
    results = {e["thread"]: e for e in events if e["kind"] == "result" and e.get("settled")}
    outcomes = {e["thread"]: e["outcome"] for e in events if e["kind"] == "outcome"}
    tool_fail = [e for e in events if e["kind"] == "tool" and (e.get("returncode") or e.get("error"))]
    by_pair = collections.Counter(f'{d.get("tier") or "override"} -> {d["model"]} {d["effort"]}' for d in decisions)
    flags = []
    for d in decisions:
        t = d.get("trace", {})
        why = []
        if t.get("classifier_error"):
            why.append("classifier unavailable: " + short(t["classifier_error"], 80))
        if t.get("override"):
            why.append("user override !" + t["override"])
        if t.get("raised_from"):
            why.append(f'risk word "{t.get("risk_word")}" raised {t["raised_from"]} to hard')
        if t.get("lowered_from"):
            why.append(f'bounded question lowered {t["lowered_from"]} to standard')
        if t.get("skipped"):
            why.append("skipped " + ", ".join(t["skipped"]))
        if why:
            flags.append({"ts": d["ts"], "prompt": short(d.get("prompt")), "chose": f'{d["model"]} {d["effort"]}', "why": why})
    failed = [t for t, o in outcomes.items() if o in ("fail", "rework")]
    unfinished = [t for t in launches if t not in results]
    thread_rows = []
    for t, r in results.items():
        st = r.get("state", {})
        last = next((m for m in reversed(r.get("messages", [])) if m.get("role") == "assistant"), {})
        thread_rows.append({"thread": t, "model": launches.get(t, {}).get("model"), "tier": launches.get(t, {}).get("tier"),
                            "status": st.get("status"), "runs": st.get("runCount"), "outcome": outcomes.get(t),
                            "last_reply": short(last.get("text"), 240)})
    return {"day": day, "events": len(events), "by_kind": dict(kinds), "routes": dict(by_pair),
            "launched": len(launches), "results_logged": len(results), "unfinished_threads": unfinished,
            "outcomes": dict(collections.Counter(outcomes.values())), "failed_or_rework_threads": failed,
            "tool_failures": [{"ts": e["ts"], "name": e.get("name"), "error": short(e.get("error") or e.get("stderr"), 200)} for e in tool_fail],
            "hook_replies_that_started_nothing": [short(e["reply"], 160) for e in events
                                                 if e["kind"] == "hook_reply" and not e.get("thread")],
            "flagged_decisions": flags, "threads": thread_rows}


def journal_entries():
    out = []
    for day in routerlog.days(CACHE):
        out += [e for e in routerlog.read_day(CACHE, day) if e["kind"] == JOURNAL]
    return out


def pending(today):
    """Changes whose verify_on date has come and that no later verdict closes."""
    entries = journal_entries()
    closed = {e.get("change_id") for e in entries if e.get("entry") == "verdict"}
    return [e for e in entries if e.get("entry") == "change" and e.get("id") not in closed
            and e.get("verify_on", "") <= today]


def main(argv):
    if not argv or argv[0] not in ("digest", "journal", "pending", "show"):
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    if cmd == "digest":
        print(json.dumps(digest(rest[0] if rest else routerlog.previous_day()), indent=1, ensure_ascii=False))
    elif cmd == "journal":
        entry = json.loads(rest[0])
        if entry.get("entry") not in ("review", "change", "verdict"):
            raise SystemExit('entry must be "review", "change" or "verdict"')
        routerlog.write(CACHE, JOURNAL, **entry)
        print("journal entry written")
    elif cmd == "pending":
        print(json.dumps(pending(today), indent=1, ensure_ascii=False))
    elif cmd == "show":
        for e in routerlog.read_day(CACHE, rest[0]):
            if e["kind"] == rest[1]:
                print(json.dumps(e, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
