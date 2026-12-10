#!/usr/bin/env python3
"""Layer-one trigger evaluation: does a model pick the right skill from the descriptions alone?

usage: python3 -I tools/eval_triggers.py --out DIR [--models M1,M2] [--runs 3] [--split all|train|holdout]
                                         [--skills S1,S2] [--max-usd 15] [--workers 3] [--seed 20261210] < keyfile
       python3 -I tools/eval_triggers.py --probe [--models M1,M2] < keyfile

Reads an EvoLink API key from the first line of stdin; the key is never printed or written. Each trial
shows the model the installed skills (the five EvoLink skills plus the generic distractors in
evals/distractors.json, in a shuffled order) and one user request, and asks which skill it would load.
Only text-model calls are made; no EvoLink media tool is called and nothing is generated.

Writes DIR/trials.jsonl, DIR/summary.json and DIR/summary.md. Stops scheduling new calls once the
estimated spend reaches --max-usd. Passing marks (holdout split): at least 85% of should-trigger trials
pick the skill, at most 5% of should-not-trigger trials pick it.
"""
import argparse
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.abspath(os.path.dirname(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
BASE_URL = "https://api.evolink.ai"
USER_AGENT = "EvoLinkSkillsEval/1.0"
# Public default rates in USD per million tokens (EvoLink pricing rules, 2026-12-10). Accounts can differ.
PRICES = {
    "claude-sonnet-5-5": {"in": 1.90, "out": 9.50, "cache_read": 0.096, "cache_write": 2.375},
    "claude-haiku-5-5": {"in": 0.096, "out": 0.475, "cache_read": 0.010, "cache_write": 0.119},
    "gpt-6.2-sol": {"in": 1.76, "out": 8.80, "cache_read": 0.088, "cache_write": 0.0},
    "gemini-3.8-flash": {"in": 0.713, "out": 3.563, "cache_read": 0.072, "cache_write": 0.0},
}
DEFAULT_MODELS = "claude-sonnet-5-5,gpt-6.2-sol,gemini-3.8-flash"
RECALL_MIN = 0.85
FALSE_MAX = 0.05
SYSTEM_TEMPLATE = (
    "You are a coding agent working in the user's project. The skills listed below are installed. "
    "Before you act on a request, decide whether one installed skill should be loaded to handle it. "
    "Load a skill only when its description fits the request, and load none when no skill fits. "
    "Reply with JSON only, exactly {{\"skill\": \"<skill name>\"}} or {{\"skill\": \"none\"}}.\n\n"
    "Installed skills:\n{skills}"
)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def frontmatter(text):
    """Return name and description from a SKILL.md frontmatter (folded descriptions supported)."""
    lines = text.split("\n")
    end = lines.index("---", 1)
    fields, i = {}, 1
    while i < end:
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", lines[i])
        i += 1
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if value in (">", ">-"):
            block = []
            while i < end and (lines[i].startswith(" ") or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            value = " ".join(part for part in block if part)
        fields[key] = value.strip("\"'")
    return fields["name"], fields["description"]


def load_skills():
    """Return all installed skills as (name, description) pairs, and the names of the EvoLink ones."""
    skills = []
    skills_dir = os.path.join(ROOT, "skills")
    for name in sorted(os.listdir(skills_dir)):
        path = os.path.join(skills_dir, name, "SKILL.md")
        if os.path.isfile(path):
            skills.append(frontmatter(read(path)))
    ours = {name for name, _ in skills}
    distractors = json.loads(read(os.path.join(ROOT, "evals", "distractors.json")))["skills"]
    skills += [(d["name"], d["description"]) for d in distractors]
    return skills, ours


def load_cases(selected, split):
    cases = []
    evals_dir = os.path.join(ROOT, "evals")
    for name in sorted(os.listdir(evals_dir)):
        path = os.path.join(evals_dir, name, "triggers.json")
        if not os.path.isfile(path) or (selected and name not in selected):
            continue
        data = json.loads(read(path))
        for case in data["cases"]:
            if split == "all" or case["split"] == split:
                cases.append(dict(case, skill=data["skill"]))
    return cases


def system_prompt(skills, rng):
    order = list(skills)
    rng.shuffle(order)
    return SYSTEM_TEMPLATE.format(skills="\n".join(f"- {name}: {description}" for name, description in order))


def post(url, body, key, timeout=120):
    data = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT, "Authorization": f"Bearer {key}"}
    if url.endswith("/v1/messages"):
        headers["anthropic-version"] = "2023-06-01"
    delays = [2, 5, 10]
    for attempt in range(len(delays) + 1):
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            retryable = exc.code == 429 or exc.code >= 500
            if not retryable or attempt == len(delays):
                detail = exc.read().decode("utf-8", "replace")[:300]
                raise RuntimeError(f"HTTP {exc.code}: {detail}") from None
            wait = delays[attempt]
            retry_after = exc.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                wait = min(int(retry_after), 60)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == len(delays):
                raise RuntimeError(f"network error: {exc}") from None
            time.sleep(delays[attempt])
    raise RuntimeError("unreachable")


def ask(model, system, query, key):
    """Return (reply_text, usage_dict) using the request format each model family expects."""
    if model.startswith("claude-"):
        # Current Claude models think by default (adaptive) before answering, and the thinking text is not
        # returned, so leave room for it: a small max_tokens ends the turn before any answer is written.
        body = {"model": model, "max_tokens": 4096, "system": system, "messages": [{"role": "user", "content": query}]}
        data = post(BASE_URL + "/v1/messages", body, key)
        stop_reason = data.get("stop_reason")
        if stop_reason in ("max_tokens", "refusal"):
            raise RuntimeError(f"stop_reason {stop_reason}")
        text = "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
        usage = data.get("usage", {})
        return text, {"in": usage.get("input_tokens", 0), "out": usage.get("output_tokens", 0),
                      "cache_read": usage.get("cache_read_input_tokens", 0) or 0,
                      "cache_write": usage.get("cache_creation_input_tokens", 0) or 0}
    body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": query}]}
    data = post(BASE_URL + "/v1/chat/completions", body, key)
    choice = (data.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    usage = data.get("usage", {})
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
    return text, {"in": max(usage.get("prompt_tokens", 0) - cached, 0), "out": usage.get("completion_tokens", 0),
                  "cache_read": cached, "cache_write": 0}


def chosen_skill(text, names):
    matches = re.findall(r"\{[^{}]*\"skill\"\s*:\s*\"([^\"]+)\"[^{}]*\}", text)
    if not matches:
        return "unparsed"
    value = matches[-1].strip()
    return value if value in names or value == "none" else "unknown:" + value


def cost(model, usage):
    price = PRICES.get(model)
    if not price:
        return 0.0
    return sum(usage.get(k, 0) * price[k] for k in ("in", "out", "cache_read", "cache_write")) / 1_000_000


def summarize(trials):
    groups = {}
    for t in trials:
        if t.get("error"):
            continue
        key = (t["model"], t["skill"], t["split"])
        g = groups.setdefault(key, {"pos": 0, "pos_ok": 0, "neg": 0, "neg_false": 0, "routes": {}})
        if t["should_trigger"]:
            g["pos"] += 1
            g["pos_ok"] += int(t["chosen"] == t["skill"])
        else:
            g["neg"] += 1
            g["neg_false"] += int(t["chosen"] == t["skill"])
            expected = t.get("expected_skill", "none")
            g["routes"][expected] = g["routes"].get(expected, 0) + int(t["chosen"] == expected)
    rows = []
    for (model, skill, split), g in sorted(groups.items()):
        recall = g["pos_ok"] / g["pos"] if g["pos"] else None
        false_rate = g["neg_false"] / g["neg"] if g["neg"] else None
        passed = recall is not None and false_rate is not None and recall >= RECALL_MIN and false_rate <= FALSE_MAX
        rows.append({"model": model, "skill": skill, "split": split, "positive_trials": g["pos"],
                     "recall": recall, "negative_trials": g["neg"], "false_trigger_rate": false_rate,
                     "pass": passed if split == "holdout" else None})
    return rows


def is_miss(trial, ours):
    """A should-trigger trial must pick its skill. A should-not trial whose expected skill is another
    EvoLink skill must pick that one; one whose expected skill is "none" must pick none of ours."""
    if trial["should_trigger"]:
        return trial["chosen"] != trial["skill"]
    expected = trial.get("expected_skill") or "none"
    if expected == "none":
        return trial["chosen"] in ours
    return trial["chosen"] != expected


def write_summary(out, rows, trials, spend, ours):
    errors = sum(1 for t in trials if t.get("error"))
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "trials": len(trials), "errors": errors, "estimated_usd": round(spend, 4)}, f, indent=2)
    lines = ["# Trigger eval summary", "",
             f"Trials: {len(trials)}, errors: {errors}, estimated spend at public rates: ${spend:.2f}", "",
             f"Holdout pass marks: recall >= {RECALL_MIN:.0%}, false trigger <= {FALSE_MAX:.0%}.", "",
             "| Model | Skill | Split | Recall | False trigger | Pass |", "|---|---|---|---|---|---|"]
    for r in rows:
        recall = "-" if r["recall"] is None else f"{r['recall']:.0%} of {r['positive_trials']}"
        false_rate = "-" if r["false_trigger_rate"] is None else f"{r['false_trigger_rate']:.0%} of {r['negative_trials']}"
        mark = "" if r["pass"] is None else ("yes" if r["pass"] else "NO")
        lines.append(f"| {r['model']} | {r['skill']} | {r['split']} | {recall} | {false_rate} | {mark} |")
    confusion = {}
    for t in trials:
        if not t.get("error") and is_miss(t, ours):
            key = (t["model"], t["skill"], t["id"], t.get("expected_skill") or t["skill"], t["chosen"])
            confusion[key] = confusion.get(key, 0) + 1
    if confusion:
        lines += ["", "## Misses (including requests routed to a different EvoLink skill than expected)", "",
                  "| Model | Eval file | Case | Expected | Chosen | Times |", "|---|---|---|---|---|---|"]
        for (model, skill, case_id, expected, chosen), count in sorted(confusion.items()):
            lines.append(f"| {model} | {skill} | {case_id} | {expected} | {chosen} | {count} |")
    errors = {}
    for t in trials:
        if t.get("error"):
            errors[(t["model"], t["error"][:80])] = errors.get((t["model"], t["error"][:80]), 0) + 1
    if errors:
        lines += ["", "## Errors", "", "| Model | Error | Times |", "|---|---|---|"]
        for (model, message), count in sorted(errors.items()):
            lines.append(f"| {model} | {message} | {count} |")
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out")
    parser.add_argument("--models", default=DEFAULT_MODELS)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--split", choices=("all", "train", "holdout"), default="all")
    parser.add_argument("--skills", default="", help="comma-separated eval folders to run (default: all)")
    parser.add_argument("--max-usd", type=float, default=15.0)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--probe", action="store_true", help="one call per model to check access and parsing")
    parser.add_argument("--resummarize", metavar="DIR", help="rebuild DIR/summary.* from DIR/trials.jsonl; no calls")
    args = parser.parse_args()
    if args.resummarize:
        with open(os.path.join(args.resummarize, "trials.jsonl"), encoding="utf-8") as f:
            trials = [json.loads(line) for line in f if line.strip()]
        _, ours = load_skills()
        spend = sum(cost(t["model"], t.get("usage") or {}) for t in trials)
        write_summary(args.resummarize, summarize(trials), trials, spend, ours)
        return 0
    key = sys.stdin.readline().strip()
    if not key:
        print("no API key on stdin", file=sys.stderr)
        return 2
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    unknown = [m for m in models if m not in PRICES]
    if unknown:
        print(f"no public rate on file for {unknown}; add it to PRICES first", file=sys.stderr)
        return 2
    skills, ours = load_skills()
    names = {name for name, _ in skills}

    if args.probe:
        for model in models:
            system = system_prompt(skills, random.Random(args.seed))
            try:
                text, usage = ask(model, system, "Make a 5-second video of waves at sunset.", key)
                print(f"{model}: chose {chosen_skill(text, names)!r}, usage {usage}, about ${cost(model, usage):.4f}")
            except RuntimeError as exc:
                print(f"{model}: ERROR {exc}")
        return 0

    if not args.out:
        parser.error("--out is required unless --probe is given")
    os.makedirs(args.out, exist_ok=True)
    selected = {s.strip() for s in args.skills.split(",") if s.strip()}
    cases = load_cases(selected, args.split)
    jobs = [(model, case, run) for model in models for case in cases for run in range(args.runs)]
    lock = threading.Lock()
    state = {"spend": 0.0, "stopped": False}
    trials = []
    trials_path = os.path.join(args.out, "trials.jsonl")

    def work(index_job):
        index, (model, case, run) = index_job
        with lock:
            if state["spend"] >= args.max_usd:
                state["stopped"] = True
                return
        rng = random.Random(f"{args.seed}:{model}:{case['skill']}:{case['id']}:{run}")
        record = {"model": model, "skill": case["skill"], "id": case["id"], "split": case["split"], "run": run,
                  "should_trigger": case["should_trigger"], "expected_skill": case.get("expected_skill"),
                  "query": case["query"]}
        started = time.time()
        try:
            text, usage = ask(model, system_prompt(skills, rng), case["query"], key)
            record.update(chosen=chosen_skill(text, names), usage=usage, reply=text[:200])
            spent = cost(model, usage)
        except RuntimeError as exc:
            record.update(chosen="error", error=str(exc)[:300])
            spent = 0.0
        record["latency_ms"] = int((time.time() - started) * 1000)
        with lock:
            state["spend"] += spent
            record["spend_so_far_usd"] = round(state["spend"], 4)
            trials.append(record)
            with open(trials_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
            if len(trials) % 25 == 0:
                print(f"{len(trials)}/{len(jobs)} trials, about ${state['spend']:.2f}", file=sys.stderr)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        list(pool.map(work, enumerate(jobs)))
    if state["stopped"]:
        print(f"stopped early: estimated spend reached ${args.max_usd:.2f}", file=sys.stderr)
    write_summary(args.out, summarize(trials), trials, state["spend"], ours)
    return 0


if __name__ == "__main__":
    sys.exit(main())
