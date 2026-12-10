#!/usr/bin/env python3
"""Layer-two trigger evaluation in a real agent: Claude Code, headless.

usage: python3 -I tools/eval_host_claude_code.py --out DIR --claude PATH [--model claude-sonnet-5-5]
           [--runs 1] [--split all|train|holdout] [--max-turns 4] [--no-files] [--max-usd 8]
           [--stop-at-daily-credits N] [--min-free-mb N] [--resume] [--limit N] [--only S/ID,...]
           [--seed S] < keyfile

Builds an isolated HOME under DIR with the five EvoLink skills (copied from skills/) and the generic
distractor skills from evals/distractors.json in ~/.claude/skills. Each request runs in a fresh project
folder that holds placeholder copies of the files it mentions (evals/layer2-files.json), with
`claude -p` and up to --max-turns turns. A run is stopped at its first Skill tool call, which is the only
thing recorded. Shell, file-writing and web tools are disabled and the agent is not connected to EvoLink,
so nothing can be generated. The API key is read from the first line of stdin, passed to Claude Code
through its environment, and never printed or written.

Stopping between requests: create DIR/STOP to stop before the next request. --stop-at-daily-credits N
stops once the key's usage today, read from /v1/credits (free), reaches N credits. --min-free-mb N waits
while the machine has less memory available (Linux only). --resume skips requests that already have a
finished record in DIR/trials.jsonl, so a stopped run can be completed later.

Writes DIR/trials.jsonl, DIR/summary.json and DIR/summary.md, and removes the isolated HOME at the end.
"""
import argparse
import json
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zlib

HERE = os.path.abspath(os.path.dirname(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
BASE_URL = "https://api.evolink.ai"
USER_AGENT = "EvoLinkSkillsEval/1.0 (+https://github.com/Evolink-AI/skills)"
# Public default rates in USD per million tokens (EvoLink pricing rules, 2026-12-10). Accounts can differ.
PRICES = {
    "claude-sonnet-5-5": {"in": 1.90, "out": 9.50, "cache_read": 0.096, "cache_write": 2.375},
    "claude-haiku-5-5": {"in": 0.096, "out": 0.475, "cache_read": 0.010, "cache_write": 0.119},
}
DISALLOWED = "Bash,Edit,Write,MultiEdit,NotebookEdit,WebFetch,WebSearch,Task,TodoWrite"
# An MP4 stand-in: a file-type box and an empty media box, with no movie box, so it cannot be played.
VIDEO_STANDIN = (struct.pack(">I", 24) + b"ftypmp42" + b"\x00\x00\x00\x00" + b"mp42isom"
                 + struct.pack(">I", 8 + 2048) + b"mdat" + bytes(2048))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def placeholder_png(width=256, height=192):
    """A small picture (sky, ground and a round object), built with the standard library only."""
    horizon = height * 2 // 3
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            if y < horizon:
                t = y / horizon
                pixel = (int(120 + 100 * t), int(170 + 70 * t), 235)
            else:
                pixel = (90, 150, 80)
            dx, dy = x - width // 2, y - horizon + 10
            if dx * dx + dy * dy < 40 * 40:
                pixel = (200, 90, 60)
            row += bytes(pixel)
        rows.append(bytes(row))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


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


def load_file_plan(all_cases):
    """Return ({"<skill>/<id>": [relative names]}, {name: text}) after checking every entry."""
    data = json.loads(read(os.path.join(ROOT, "evals", "layer2-files.json")))
    texts, plan = data.get("texts", {}), data.get("cases", {})
    known = {f"{c['skill']}/{c['id']}" for c in all_cases}
    for key, names in plan.items():
        if key not in known:
            raise SystemExit(f"layer2-files.json: unknown case {key!r}")
        for name in names:
            parts = name.split("/")
            if name.startswith("/") or ".." in parts or "" in parts:
                raise SystemExit(f"layer2-files.json: {name!r} must be a relative path inside the project")
            if name not in texts and not name.endswith((".png", ".mp4")):
                raise SystemExit(f"layer2-files.json: no content for {name!r} (add it to texts)")
    return plan, texts


def make_project(path, names, texts, image):
    os.makedirs(path)
    for name in names:
        target = os.path.join(path, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if name in texts:
            with open(target, "w", encoding="utf-8") as f:
                f.write(texts[name])
        else:
            with open(target, "wb") as f:
                f.write(image if name.endswith(".png") else VIDEO_STANDIN)


def skill_call(event):
    """The skill named by a Skill tool call in an assistant event, or None."""
    if event.get("type") != "assistant":
        return None
    for part in (event.get("message") or {}).get("content") or []:
        if part.get("type") == "tool_use" and part.get("name") == "Skill":
            tool_input = part.get("input") or {}
            name = tool_input.get("skill") or tool_input.get("command") or tool_input.get("name") or "unparsed"
            return name.split(":")[-1].strip().lstrip("/")
    return None


def usage_of(events):
    """Token usage: from the final result event when there is one, otherwise summed over assistant messages."""
    for event in events:
        if event.get("type") == "result" and event.get("usage"):
            return event["usage"]
    per_message = {}
    for index, event in enumerate(events):
        if event.get("type") != "assistant":
            continue
        message = event.get("message") or {}
        seen = per_message.setdefault(message.get("id") or index, {})
        for field, value in (message.get("usage") or {}).items():
            if isinstance(value, (int, float)):
                seen[field] = max(seen.get(field, 0), value)
    total = {}
    for usage in per_message.values():
        for field, value in usage.items():
            total[field] = total.get(field, 0) + value
    return total


def stop_group(proc):
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass


def run_claude(command, project, env, timeout):
    """Run one request; stop it at the first Skill call or at the timeout. Returns a dict of results."""
    with tempfile.TemporaryFile(mode="w+") as err:
        proc = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=err, universal_newlines=True, start_new_session=True)
        timed_out = threading.Event()
        timer = threading.Timer(timeout, lambda: (timed_out.set(), stop_group(proc)))
        timer.start()
        events, chosen = [], "none"
        try:
            for line in proc.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                events.append(event)
                picked = skill_call(event)
                if picked:
                    chosen = picked
                    stop_group(proc)
                    break
        finally:
            timer.cancel()
            proc.stdout.close()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait()
            err.seek(0)
            stderr = err.read()
    return {"chosen": chosen, "events": events, "exit_code": proc.returncode, "timed_out": timed_out.is_set(),
            "stderr": stderr, "saw_result": any(e.get("type") == "result" for e in events)}


def cost(model, usage):
    price = PRICES[model]
    return (usage.get("input_tokens", 0) * price["in"] + usage.get("output_tokens", 0) * price["out"]
            + usage.get("cache_read_input_tokens", 0) * price["cache_read"]
            + usage.get("cache_creation_input_tokens", 0) * price["cache_write"]) / 1_000_000


def daily_used_credits(key):
    """The key's usage today from /v1/credits (a free call), or None when it cannot be read.

    Tries four times over about a minute and prints why a try failed (never the key)."""
    request = urllib.request.Request(BASE_URL + "/v1/credits", headers={
        "Authorization": f"Bearer {key}", "Accept": "application/json", "User-Agent": USER_AGENT})
    pauses = (5, 15, 30, 0)
    for attempt, pause in enumerate(pauses, 1):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            value = ((data.get("data") or {}).get("token") or {}).get("daily_used_credits")
            if value is not None:
                return float(value)
            reason = "no daily_used_credits in the response"
        except urllib.error.HTTPError as error:
            reason = f"HTTP {error.code}"
        except (OSError, ValueError, TypeError, AttributeError) as error:
            reason = type(error).__name__
        print(f"credits check {attempt}/{len(pauses)} failed: {reason}", file=sys.stderr)
        time.sleep(pause)
    return None


def available_mb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def wait_for_memory(min_mb, checks=20, pause=30):
    """True once at least min_mb is available (or memory cannot be read); False after about ten minutes."""
    for _ in range(checks):
        free = available_mb()
        if free is None or free >= min_mb:
            return True
        print(f"waiting: {free} MB available, need {min_mb} MB", file=sys.stderr)
        time.sleep(pause)
    return False


def load_previous(path):
    records = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            records = [json.loads(line) for line in f if line.strip()]
    return records


def summarize(trials, model, spend, credits_start, credits_end):
    latest = {}
    for t in trials:
        key = (t["skill"], t["id"], t["run"])
        if key not in latest or not t.get("error") or latest[key].get("error"):
            latest[key] = t
    done = [t for t in latest.values() if not t.get("error")]
    rows, groups, misses, wrong, file_groups = [], {}, [], [], {}
    for t in done:
        g = groups.setdefault((t["skill"], t["split"]), {"pos": 0, "ok": 0, "neg": 0, "false": 0})
        if t["should_trigger"]:
            g["pos"] += 1
            g["ok"] += int(t["chosen"] == t["skill"])
            f = file_groups.setdefault(bool(t.get("files")), [0, 0])
            f[0] += 1
            f[1] += int(t["chosen"] == t["skill"])
            if t["chosen"] != t["skill"]:
                misses.append(t)
        else:
            g["neg"] += 1
            g["false"] += int(t["chosen"] == t["skill"])
            if t["chosen"] == t["skill"]:
                wrong.append(t)
    errors = sum(1 for t in latest.values() if t.get("error"))
    lines = ["# Claude Code trigger eval", "",
             f"Model {model}; requests recorded {len(latest)}; finished {len(done)}; errors {errors}; "
             f"stopped at the first skill call {sum(1 for t in done if t.get('stopped_at_skill'))}", "",
             "| Skill | Split | Picked when it should | Picked when it should not |", "|---|---|---|---|"]
    for (skill, split), g in sorted(groups.items()):
        recall = g["ok"] / g["pos"] if g["pos"] else None
        false_rate = g["false"] / g["neg"] if g["neg"] else None
        rows.append({"skill": skill, "split": split, "recall": recall, "false_trigger_rate": false_rate,
                     "positive_trials": g["pos"], "negative_trials": g["neg"]})
        recall_text = "-" if recall is None else f"{recall:.0%} of {g['pos']}"
        false_text = "-" if false_rate is None else f"{false_rate:.0%} of {g['neg']}"
        lines.append(f"| {skill} | {split} | {recall_text} | {false_text} |")
    for has_files, (n, ok) in sorted(file_groups.items()):
        label = "with placeholder files" if has_files else "without files"
        lines.append(f"\nShould-trigger requests {label}: {ok}/{n} picked")
    lines += ["", "Should-trigger requests not picked:"]
    lines += [f"- {t['skill']} {t['id']} [{t['split']}] -> {t['chosen']}: {t['query']}" for t in misses] or ["- none"]
    lines += ["", "Should-not requests that picked the skill under test:"]
    lines += [f"- {t['skill']} {t['id']} [{t['split']}]: {t['query']}" for t in wrong] or ["- none"]
    lines += ["", f"Estimated spend at public rates this invocation: ${spend:.2f}"]
    if credits_start is not None and credits_end is not None:
        lines.append(f"Key usage today: {credits_start:.2f} -> {credits_end:.2f} credits (includes any other use of the key)")
    summary = {"rows": rows, "requests": len(latest), "finished": len(done), "errors": errors,
               "estimated_usd": round(spend, 4), "credits_today_start": credits_start, "credits_today_end": credits_end}
    return summary, lines


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--claude", required=True, help="path to the claude executable")
    parser.add_argument("--model", default="claude-sonnet-5-5", choices=sorted(PRICES))
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--split", choices=("all", "train", "holdout"), default="all")
    parser.add_argument("--max-turns", type=int, default=4)
    parser.add_argument("--no-files", action="store_true", help="run every request in an empty project folder")
    parser.add_argument("--max-usd", type=float, default=8.0, help="stop when the estimated spend reaches this")
    parser.add_argument("--stop-at-daily-credits", type=float, default=0,
                        help="stop when the key's usage today reaches this many credits (0: off)")
    parser.add_argument("--min-free-mb", type=int, default=0, help="wait while less memory is available (0: off)")
    parser.add_argument("--resume", action="store_true", help="skip requests already finished in DIR/trials.jsonl")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--limit", type=int, default=0, help="run only the first N requests (a probe)")
    parser.add_argument("--only", default="", help="comma-separated <skill>/<case id> requests to run (a probe)")
    parser.add_argument("--seed", type=int, default=20261210, help="request order")
    args = parser.parse_args()
    key = sys.stdin.readline().strip()
    if not key:
        print("no API key on stdin", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    trials_path = os.path.join(args.out, "trials.jsonl")
    previous = load_previous(trials_path) if args.resume else []
    if not args.resume and os.path.exists(trials_path):
        print(f"{trials_path} exists; use --resume or a new --out", file=sys.stderr)
        return 2
    all_cases = load_cases("all")
    plan, texts = load_file_plan(all_cases)
    cases = load_cases(args.split)
    random.Random(args.seed).shuffle(cases)
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        unknown = wanted - {f"{c['skill']}/{c['id']}" for c in all_cases}
        if unknown:
            print(f"--only: unknown requests {sorted(unknown)}", file=sys.stderr)
            return 2
        cases = [c for c in cases if f"{c['skill']}/{c['id']}" in wanted]
    if args.limit:
        cases = cases[:args.limit]
    finished = {(t["skill"], t["id"], t["run"]) for t in previous if not t.get("error")}
    image = placeholder_png()
    work = tempfile.mkdtemp(prefix="cc-eval-", dir=args.out)
    home = os.path.join(work, "home")
    build_home(home)
    env = {"HOME": home, "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8",
           "ANTHROPIC_BASE_URL": BASE_URL, "ANTHROPIC_AUTH_TOKEN": key, "ANTHROPIC_API_KEY": "",
           "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_ERROR_REPORTING": "1",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    spend, trials, stop_reason, count = 0.0, list(previous), None, 0
    credits_start = credits_now = daily_used_credits(key) if args.stop_at_daily_credits else None
    if args.stop_at_daily_credits and credits_start is None:
        stop_reason = "cannot read the key's usage today from /v1/credits"
    try:
        for case in cases:
            for run in range(args.runs):
                if stop_reason:
                    break
                if (case["skill"], case["id"], run) in finished:
                    continue
                if os.path.exists(os.path.join(args.out, "STOP")):
                    stop_reason = "STOP file found"
                    break
                if spend >= args.max_usd:
                    stop_reason = f"estimated spend reached ${args.max_usd:.2f}"
                    break
                if args.stop_at_daily_credits:
                    credits_now = daily_used_credits(key)
                    if credits_now is None:
                        stop_reason = "cannot read the key's usage today from /v1/credits"
                        break
                    if credits_now >= args.stop_at_daily_credits:
                        stop_reason = f"key usage today reached {credits_now:.2f} credits"
                        break
                if args.min_free_mb and not wait_for_memory(args.min_free_mb):
                    stop_reason = f"less than {args.min_free_mb} MB memory available for ten minutes"
                    break
                names = [] if args.no_files else plan.get(f"{case['skill']}/{case['id']}", [])
                count += 1
                project = os.path.join(work, f"project-{count}")
                make_project(project, names, texts, image)
                command = [args.claude, "-p", case["query"], "--output-format", "stream-json", "--verbose",
                           "--max-turns", str(args.max_turns), "--model", args.model, "--disallowedTools", DISALLOWED]
                record = {"model": args.model, "skill": case["skill"], "id": case["id"], "split": case["split"],
                          "run": run, "should_trigger": case["should_trigger"],
                          "expected_skill": case.get("expected_skill"), "query": case["query"], "files": names,
                          "max_turns": args.max_turns, "credits_today_before": credits_now}
                started = time.time()
                result = run_claude(command, project, env, args.timeout)
                shutil.rmtree(project, ignore_errors=True)
                usage = usage_of(result["events"])
                stopped_at_skill = result["chosen"] != "none"
                messages = {(e.get("message") or {}).get("id") for e in result["events"] if e.get("type") == "assistant"}
                record.update(chosen=result["chosen"], usage=usage, exit_code=result["exit_code"],
                              saw_result=result["saw_result"], stopped_at_skill=stopped_at_skill,
                              assistant_messages=len(messages))
                if result["timed_out"] and not stopped_at_skill:
                    record["error"] = "timeout"
                elif not result["saw_result"] and not stopped_at_skill:
                    record["error"] = (result["stderr"] or "no result event")[-300:].replace(key, "[key]")
                spend += cost(args.model, usage)
                record["latency_ms"] = int((time.time() - started) * 1000)
                record["spend_so_far_usd"] = round(spend, 4)
                trials.append(record)
                with open(trials_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record) + "\n")
                print(f"{count} {case['skill']} {case['id']}: {record['chosen']} (about ${spend:.2f})", file=sys.stderr)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if stop_reason:
        print(f"stopped early: {stop_reason}", file=sys.stderr)
    credits_end = daily_used_credits(key) if args.stop_at_daily_credits else None
    summary, lines = summarize(trials, args.model, spend, credits_start, credits_end)
    summary["stopped_early"] = stop_reason
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
