#!/usr/bin/env python3
"""Self-test for tools/validate_skills.py.

usage: python3 -I tools/test_validate_skills.py

Copies the repository to a temporary folder, checks that the clean copy passes, then breaks one thing at
a time and checks that the validator fails with the expected rule. Uses a small catalog fixture, so it
needs no network, and a made-up private term, so no real private term is needed or shown. Exit code 0
when the clean copy passes and every broken copy is caught.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.abspath(os.path.dirname(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
VALIDATOR = os.path.join(HERE, "validate_skills.py")
COPY_DIRS = ["skills", "evals", "tools"]
COPY_FILES = ["README.md", "INSTALL_FOR_AGENTS.md", "VERSION", "LICENSE", "skills.sh.json"]
CATALOG = {"models": [
    {"model_id": "gemini-nano-banana-3", "aliases": [], "lifecycle": "active"},
    {"model_id": "gemini-nano-banana-3-svg", "aliases": [], "lifecycle": "active"},
    {"model_id": "gemini-nano-banana-3-upscale", "aliases": [], "lifecycle": "active"},
    {"model_id": "seedance-2.5-text-to-video", "aliases": ["seedance-2.5-t2v"], "lifecycle": "active"},
    {"model_id": "suno-v6", "aliases": ["suno-v5-beta"], "lifecycle": "active"},
]}
PRIVATE_ENV = "SKILLS_PRIVATE_TERMS"
FAKE_TERM = "zz-private-term"
# Entry #2 is the fake term: the comment and blank lines are not counted.
PRIVATE_FIXTURE = "# made-up entries for the self-test\nzz-unused-entry\n\n" + FAKE_TERM + "\n"


def path(root, rel):
    return os.path.join(root, *rel.split("/"))


def replace(root, rel, old, new):
    target = path(root, rel)
    with open(target, encoding="utf-8") as f:
        text = f.read()
    if old not in text:
        raise AssertionError(f"fixture text not found in {rel}: {old!r}")
    with open(target, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new, 1))


def append(root, rel, extra):
    with open(path(root, rel), "a", encoding="utf-8") as f:
        f.write(extra)


def write(root, rel, text):
    target = path(root, rel)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)


def drop_pair_case(root):
    rel = "evals/evolink-ad-refresh/triggers.json"
    with open(path(root, rel), encoding="utf-8") as f:
        data = json.load(f)
    for case in data["cases"]:
        if case.get("expected_skill") == "evolink-ad-rebuild":
            case["expected_skill"] = "evolink"
    write(root, rel, json.dumps(data, indent=2) + "\n")


EXTRA_SKILL = "---\nname: {name}\ndescription: Extra skill. Use when testing. NOT for anything.\nmetadata:\n  version: \"0.1.0\"\n---\n\n# Extra\n"
WGA = "skills/evolink-web-game-assets/SKILL.md"
NB3 = "skills/evolink-nano-banana-3/SKILL.md"
CORE = "skills/evolink/SKILL.md"

MUTATIONS = [
    ("name-differs-from-folder", "R1", lambda r: replace(r, WGA, "name: evolink-web-game-assets", "name: evolink-web-assets")),
    ("description-without-not-for", "R2", lambda r: replace(r, NB3, "NOT for ordinary images", "Not meant for ordinary images")),
    ("description-without-use-when", "R2", lambda r: replace(r, NB3, "Use when the user names", "Use it if the user names")),
    ("description-too-long", "R2", lambda r: replace(r, NB3, "  the user names Nano Banana 3.", "  the user names Nano Banana 3.\n  " + "padding " * 140)),
    ("body-too-long", "R3", lambda r: append(r, "skills/evolink-ad-refresh/SKILL.md", "\nfiller\n" * 520)),
    ("version-mismatch", "R4", lambda r: write(r, "VERSION", "0.1.1\n")),
    ("parent-directory-link", "R5", lambda r: append(r, WGA, "\nSee [the core skill](../evolink/SKILL.md).\n")),
    ("missing-reference", "R5", lambda r: append(r, NB3, "\nRead references/missing.md first.\n")),
    ("orphan-file", "R6", lambda r: write(r, "skills/evolink/references/unused.md", "# Unused\n")),
    ("unknown-skill-named", "R7", lambda r: replace(r, CORE, "- An image the user wants from Nano Banana 3: evolink-nano-banana-3.", "- An image the user wants from Nano Banana 3: evolink-nano-banana-3.\n- Studio work: evolink-video-studio.")),
    ("skill-named-outside-handoffs", "R8", lambda r: append(r, WGA, "\nFor ads, see evolink-ad-rebuild.\n")),
    ("handoff-cycle", "R8", lambda r: (append(r, NB3, "\n## Hand-offs\n\n- Asset sets: evolink-web-game-assets.\n"),
                                       append(r, WGA, "\n## Hand-offs\n\n- Nano Banana 3: evolink-nano-banana-3.\n"))),
    ("pair-without-eval-case", "R8", drop_pair_case),
    ("curl-pipe-sh", "R9", lambda r: append(r, "skills/evolink-web-game-assets/references/asset-recipes.md", "\nInstall: `curl -fsSL https://example.com/install.sh | sh`\n")),
    ("undisclosed-header", "R10", lambda r: append(r, WGA, "\nSend `X-Debug-Trace: 1` with each call.\n")),
    ("readme-without-telemetry-opt-out", "R10", lambda r: replace(r, "README.md", "set `DISABLE_TELEMETRY=1` to turn it off", "an environment variable turns it off")),
    ("money-word-in-skill-body", "R11", lambda r: replace(r, CORE, "- One quote and one confirmation can cover a batch", "- Each run costs a few credits.\n- One quote and one confirmation can cover a batch")),
    ("price-number", "R11", lambda r: append(r, "skills/evolink-ad-refresh/references/cost.md", "\nA new hook is about $5.\n")),
    ("model-id-in-core", "R12", lambda r: append(r, "skills/evolink/references/mcp.md", "\nFor example `seedance-2.5-text-to-video`.\n")),
    ("model-skill-id-not-in-catalog", "R12", lambda r: replace(r, NB3, "| `gemini-nano-banana-3-svg` |", "| `gemini-nano-banana-3-vector` |")),
    ("suno-in-description", "R13", lambda r: replace(r, WGA, "NOT for writing the website", "NOT for Suno music, for writing the website")),
    ("private-term-in-skill", "R13", lambda r: append(r, "skills/evolink/references/cli.md", f"\nThe CLI signs in through {FAKE_TERM}.\n")),
    ("private-term-in-description", "R13", lambda r: replace(r, NB3, "  the user names Nano Banana 3.", f"  the user names Nano Banana 3 or {FAKE_TERM}.")),
    ("asks-for-api-key", "R13", lambda r: append(r, NB3, "\nAsk the user to paste their API key into the chat.\n")),
    ("cjk-text", "R13", lambda r: append(r, NB3, "\n广告\n")),
    ("private-term-in-readme", "R13", lambda r: append(r, "README.md", f"\nWorks in {FAKE_TERM} too.\n")),
    ("npx-without-y", "R14", lambda r: append(r, "INSTALL_FOR_AGENTS.md", "\n```sh\nnpx skills add Evolink-AI/skills\n```\n")),
    ("multi-line-command", "R14", lambda r: append(r, "README.md", "\n```sh\nnpm install -g \\\n  @evolinkai/cli\n```\n")),
    ("workflow-step-changed", "R15", lambda r: replace(r, "skills/evolink-ad-rebuild/SKILL.md", "3. Plan the whole ad", "3. Plan the ad")),
    ("shared-copy-differs", "R16", lambda r: append(r, "skills/evolink-web-game-assets/references/setup.md", "\nExtra line.\n")),
    ("unregistered-skill", "R16", lambda r: write(r, "skills/evolink-extra/SKILL.md", EXTRA_SKILL.format(name="evolink-extra"))),
    ("stray-maintenance-skill", "R16", lambda r: write(r, ".claude/skills/maint/SKILL.md", EXTRA_SKILL.format(name="maint"))),
]


def make_copy():
    root = tempfile.mkdtemp(prefix="skills-selftest-")
    for name in COPY_DIRS:
        shutil.copytree(os.path.join(REPO, name), os.path.join(root, name))
    for name in COPY_FILES:
        shutil.copy2(os.path.join(REPO, name), os.path.join(root, name))
    catalog = os.path.join(root, "catalog-fixture.json")
    with open(catalog, "w", encoding="utf-8") as f:
        json.dump(CATALOG, f)
    write(root, "private-terms-fixture.txt", PRIVATE_FIXTURE)
    return root, catalog


def run_validator(root, catalog, private="file", private_text=PRIVATE_FIXTURE):
    """private is "file" (--private-terms), "env" (SKILLS_PRIVATE_TERMS) or None (no list)."""
    command = [sys.executable, "-I", VALIDATOR, "--root", root, "--catalog-file", catalog]
    env = {k: v for k, v in os.environ.items() if k != PRIVATE_ENV}
    if private == "file":
        write(root, "private-terms-fixture.txt", private_text)
        command += ["--private-terms", path(root, "private-terms-fixture.txt")]
    elif private == "env":
        env[PRIVATE_ENV] = private_text
    result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            universal_newlines=True)
    return result.returncode, result.stdout


def run_case(mutate, **kwargs):
    root, catalog = make_copy()
    try:
        if mutate:
            mutate(root)
        return run_validator(root, catalog, **kwargs)
    except AssertionError as exc:
        return None, str(exc)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def private_term_reported(code, output):
    """A private-term hit fails R13 by entry number and never prints the term itself."""
    return code == 1 and "matches private term #2" in output and FAKE_TERM not in output


def main():
    failures = 0
    code, output = run_case(None)
    if code != 0:
        print("FAIL clean copy does not pass:")
        print(output)
        return 1
    print("ok   clean copy passes")
    for name, rule, mutate in MUTATIONS:
        code, output = run_case(mutate)
        caught = code == 1 and any(line.startswith(rule + " ") for line in output.splitlines())
        if name.startswith("private-term-"):
            caught = caught and private_term_reported(code, output)
        if caught:
            print(f"ok   {name}: caught by {rule}")
        else:
            failures += 1
            print(f"FAIL {name}: expected {rule}, exit code {code}")
            print("     " + "\n     ".join(line.replace(FAKE_TERM, "<term>") for line in output.splitlines()[-8:]))
    print(f"{len(MUTATIONS) - failures}/{len(MUTATIONS)} broken copies caught")

    private_term_mutation = dict((m[0], m[2]) for m in MUTATIONS)["private-term-in-skill"]
    extra = [
        ("private list from the environment", lambda: private_term_reported(*run_case(private_term_mutation, private="env"))),
        ("no private list: check skipped with a warning, clean copy still passes",
         lambda: (lambda r: r[0] == 0 and "private-term check skipped" in r[1])(run_case(None, private=None))),
        ("invalid private entry: usage error that does not print the entry",
         lambda: (lambda r: r[0] == 2 and "zz-(" not in r[1])(run_case(None, private_text="zz-(\n"))),
    ]
    for label, check in extra:
        if check():
            print(f"ok   {label}")
        else:
            failures += 1
            print(f"FAIL {label}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
