#!/usr/bin/env python3
"""Layer-two trigger evaluation in a real agent: Claude Code, headless.

usage: python3 -I tools/eval_host_claude_code.py --out DIR --claude PATH [--model claude-sonnet-5-5]
                                                 [--runs 1] [--split all|train|holdout] [--max-usd 8] < keyfile

Builds an isolated HOME under DIR with the five EvoLink skills (copied from skills/) and the generic
distractor skills from evals/distractors.json in ~/.claude/skills, then runs each eval request once with
`claude -p`. Only the first Skill tool call is read. Shell, file-writing and web tools are disabled and
the agent is not connected to EvoLink, so nothing can be generated. The API key is read from the first
line of stdin, passed to Claude Code through its environment, and never printed or written.

Writes DIR/trials.jsonl, DIR/summary.json and DIR/summary.md, and removes the isolated HOME at the end.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.abspath(os.path.dirname(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
BASE_URL = "https://api.evolink.ai"
# Public default rates in USD per million tokens (EvoLink pricing rules, 2026-12-10). Accounts can differ.
PRICES = {
    "claude-sonnet-5-5": {"in": 1.90, "out": 9.50, "cache_read": 0.096, "cache_write": 2.375},
    "claude-haiku-5-5": {"in": 0.096, "out": 0.475, "cache_read": 0.010, "cache_write": 0.119},
}
DISALLOWED = "Bash,Edit,Write,MultiEdit,NotebookEdit,WebFetch,WebSearch,Task,TodoWrite"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def build_home(home):
    skills_target = os.path.join(home, ".claude", "skills")
    os.makedirs(skills_target)
    skills_dir = os.path.join(ROOT, "skills")
    for name in sorted(os.listdir(skills_dir)):
        if os.path.isfile(os.path.join(skills_dir, name, "SKILL.md")):
            shutil.copytree(os.path.join(skills_dir, name), os.path.join(skills_target, name))
    for item in json.loads(read(os.path.join(ROOT, "evals", "distractors.json")))["skills"]:
        folder = os.path.join(skills_target, item["name"])
        os.makedirs(folder)
        with open(os.path.join(folder, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(f"---\nname: {item['name']}\ndescription: {json.dumps(item['description'])}\n---\n\n"
                    f"# {item['name']}\n\nFollow the user's request.\n")
    with open(os.path.join(home, ".claude.json"), "w", encoding="utf-8") as f:
        json.dump({"hasCompletedOnboarding": True}, f)


def load_cases(split):
    cases = []
    evals_dir = os.path.join(ROOT, "evals")
    for name in sorted(os.listdir(evals_dir)):
        path = os.path.join(evals_dir, name, "triggers.json")
        if os.path.isfile(path):
            data = json.loads(read(path))
            cases += [dict(c, skill=data["skill"]) for c in data["cases"] if split == "all" or c["split"] == split]
    return cases


def first_skill_call(stdout):
    """Return (skill_name_or_none, usage_dict, saw_result) from Claude Code's stream-json output.

    Claude Code exits with code 1 when it stops at --max-turns, so the exit code does not tell a failed
    run from a finished one; a final "result" event does."""
    chosen, usage, saw_result = "none", {}, False
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant" and chosen == "none":
            for part in (event.get("message") or {}).get("content") or []:
                if part.get("type") == "tool_use" and part.get("name") == "Skill":
                    tool_input = part.get("input") or {}
                    chosen = tool_input.get("skill") or tool_input.get("command") or tool_input.get("name") or "unparsed"
                    chosen = chosen.split(":")[-1].strip().lstrip("/")
                    break
        if event.get("type") == "result":
            usage = event.get("usage") or {}
            saw_result = True
    return chosen, usage, saw_result


def cost(model, usage):
    price = PRICES[model]
    return (usage.get("input_tokens", 0) * price["in"] + usage.get("output_tokens", 0) * price["out"]
            + usage.get("cache_read_input_tokens", 0) * price["cache_read"]
            + usage.get("cache_creation_input_tokens", 0) * price["cache_write"]) / 1_000_000


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--claude", required=True, help="path to the claude executable")
    parser.add_argument("--model", default="claude-sonnet-5-5", choices=sorted(PRICES))
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--split", choices=("all", "train", "holdout"), default="all")
    parser.add_argument("--max-usd", type=float, default=8.0)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--limit", type=int, default=0, help="run only the first N requests (a probe)")
    args = parser.parse_args()
    key = sys.stdin.readline().strip()
    if not key:
        print("no API key on stdin", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="cc-eval-", dir=args.out)
    home, project = os.path.join(work, "home"), os.path.join(work, "project")
    os.makedirs(project)
    build_home(home)
    env = {"HOME": home, "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8",
           "ANTHROPIC_BASE_URL": BASE_URL, "ANTHROPIC_AUTH_TOKEN": key, "ANTHROPIC_API_KEY": "",
           "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_ERROR_REPORTING": "1",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    spend, trials = 0.0, []
    trials_path = os.path.join(args.out, "trials.jsonl")
    cases = load_cases(args.split)
    if args.limit:
        cases = cases[:args.limit]
    try:
        for case in cases:
            for run in range(args.runs):
                if spend >= args.max_usd:
                    print(f"stopped early: estimated spend reached ${args.max_usd:.2f}", file=sys.stderr)
                    break
                command = [args.claude, "-p", case["query"], "--output-format", "stream-json", "--verbose",
                           "--max-turns", "2", "--model", args.model, "--disallowedTools", DISALLOWED]
                started = time.time()
                record = {"model": args.model, "skill": case["skill"], "id": case["id"], "split": case["split"],
                          "run": run, "should_trigger": case["should_trigger"],
                          "expected_skill": case.get("expected_skill"), "query": case["query"]}
                try:
                    result = subprocess.run(command, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                            universal_newlines=True, timeout=args.timeout)
                    chosen, usage, saw_result = first_skill_call(result.stdout)
                    record.update(chosen=chosen, usage=usage, exit_code=result.returncode, saw_result=saw_result)
                    if not saw_result:
                        record["error"] = (result.stderr or result.stdout)[-300:].replace(key, "[key]")
                    spend += cost(args.model, usage)
                except subprocess.TimeoutExpired:
                    record.update(chosen="error", error="timeout")
                record["latency_ms"] = int((time.time() - started) * 1000)
                record["spend_so_far_usd"] = round(spend, 4)
                trials.append(record)
                with open(trials_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record) + "\n")
                print(f"{len(trials)} {case['skill']} {case['id']}: {record['chosen']} (about ${spend:.2f})", file=sys.stderr)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    rows, groups = [], {}
    for t in trials:
        if t.get("error"):
            continue
        g = groups.setdefault((t["skill"], t["split"]), {"pos": 0, "ok": 0, "neg": 0, "false": 0})
        if t["should_trigger"]:
            g["pos"] += 1
            g["ok"] += int(t["chosen"] == t["skill"])
        else:
            g["neg"] += 1
            g["false"] += int(t["chosen"] == t["skill"])
    lines = ["# Claude Code trigger eval", "", f"Model {args.model}; trials {len(trials)}; "
             f"errors {sum(1 for t in trials if t.get('error'))}; estimated spend at public rates ${spend:.2f}", "",
             "| Skill | Split | Picked when it should | Picked when it should not |", "|---|---|---|---|"]
    for (skill, split), g in sorted(groups.items()):
        recall = g["ok"] / g["pos"] if g["pos"] else None
        false_rate = g["false"] / g["neg"] if g["neg"] else None
        rows.append({"skill": skill, "split": split, "recall": recall, "false_trigger_rate": false_rate,
                     "positive_trials": g["pos"], "negative_trials": g["neg"]})
        recall_text = "-" if recall is None else f"{recall:.0%} of {g['pos']}"
        false_text = "-" if false_rate is None else f"{false_rate:.0%} of {g['neg']}"
        lines.append(f"| {skill} | {split} | {recall_text} | {false_text} |")
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "trials": len(trials), "estimated_usd": round(spend, 4)}, f, indent=2)
    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
