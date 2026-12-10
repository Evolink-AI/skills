#!/usr/bin/env python3
"""Compare the model skills with the live EvoLink catalog.

usage: python3 -I tools/model_drift.py [--catalog-file FILE] [--report FILE]

For every model skill in tools/policy.json, checks that:
  - each model ID it names (IDs starting with its family prefix) is still a primary, active catalog model;
  - every primary catalog model with that family prefix is named in the skill (a new route has appeared).
For the core skill, checks that the legacy ID pattern it mentions (`suno-*`) still matches a catalog alias.

Exit code 0 when nothing drifted, 1 when something drifted (the report says what), 2 when the catalog
could not be read. Reads only skills/ and tools/policy.json.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.abspath(os.path.dirname(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
MODEL_TOKEN_RE = re.compile(r"(?<![\w/@.-])([a-z0-9]+(?:[.-][a-z0-9]+)+)(?![\w/-])")
LEGACY_PATTERN_RE = re.compile(r"`([a-z0-9]+)-\*`")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def skill_text(skill):
    parts = []
    for base, dirs, names in os.walk(os.path.join(ROOT, "skills", skill)):
        dirs.sort()
        for name in sorted(names):
            if name.endswith(".md"):
                parts.append(read(os.path.join(base, name)))
    return "\n".join(parts)


def load_catalog(args, policy):
    if args.catalog_file:
        return json.loads(read(args.catalog_file))
    request = urllib.request.Request(policy["catalog_url"], headers={"User-Agent": policy["user_agent"]})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--catalog-file", help="read the catalog from a JSON file instead of the network")
    parser.add_argument("--report", help="also write the report to this Markdown file")
    args = parser.parse_args()
    policy = json.loads(read(os.path.join(HERE, "policy.json")))
    try:
        catalog = load_catalog(args, policy)
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print(f"catalog unavailable: {exc}", file=sys.stderr)
        return 2

    primary, aliases = {}, set()
    for model in catalog.get("models", []):
        if model.get("model_id"):
            primary[model["model_id"]] = model
            aliases.update(model.get("aliases") or [])

    findings = []
    for skill, settings in sorted(policy["skills"]["model"].items()):
        prefix = settings["family_prefix"]
        text = skill_text(skill)
        named = {t for t in MODEL_TOKEN_RE.findall(text) if t == prefix or t.startswith(prefix + "-")}
        for model_id in sorted(named):
            model = primary.get(model_id)
            if model is None:
                note = "now an alias of another model" if model_id in aliases else "no longer in the catalog"
                findings.append(f"`{skill}` names `{model_id}`, which is {note}.")
            elif model.get("lifecycle") not in (None, "active"):
                findings.append(f"`{skill}` names `{model_id}`, whose lifecycle is `{model.get('lifecycle')}`.")
            elif model.get("deprecates_at"):
                findings.append(f"`{skill}` names `{model_id}`, which is scheduled for removal on {model['deprecates_at']}.")
        for model_id in sorted(primary):
            if (model_id == prefix or model_id.startswith(prefix + "-")) and model_id not in named:
                findings.append(f"The catalog has `{model_id}`, which `{skill}` does not mention yet (a new route?).")

    for skill in policy["skills"]["core"]:
        for stem in sorted(set(LEGACY_PATTERN_RE.findall(skill_text(skill)))):
            if not any(name.startswith(stem + "-") for name in list(aliases) + list(primary)):
                findings.append(f"`{skill}` says legacy `{stem}-*` IDs still work, but the catalog has none.")

    lines = ["# Model drift report", ""]
    if findings:
        lines += [f"- {item}" for item in findings]
        lines += ["", "Update the model skill (or tools/policy.json) in a pull request, then close this issue."]
    else:
        lines.append("No drift: the model skills match the live catalog.")
    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
