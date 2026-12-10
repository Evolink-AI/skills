#!/usr/bin/env python3
"""Validate the EvoLink skills (rules R1-R16) and the two top-level docs.

usage: python3 -I tools/validate_skills.py [--root DIR] [--catalog-file FILE | --no-catalog]
                                          [--private-terms FILE]

Skill checks read only skills/ (plus evals/ for the routing-pair check). The docs check reads only
README.md and INSTALL_FOR_AGENTS.md, so other top-level folders (for example catalog/) are never
touched. Rules and lists live in tools/policy.json.

Private terms: words that must never appear in public text are kept out of this repository. Pass them
with --private-terms FILE or in the SKILLS_PRIVATE_TERMS environment variable (CI reads a repository
secret), one case-insensitive regular expression per line; blank lines and lines starting with # are
skipped. A match is reported by entry number only, never by the word. Without a list the check is
skipped with a warning.

Output: one line per problem, "R<n> <path>[:<line>]: <message>", then a summary. Exit code 0 when no
rule fails, 1 when any rule fails, 2 on a usage error. Warnings never fail the run.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
NAME_RE = re.compile(r"^evolink(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
LINK_TARGET_RE = re.compile(r"\]\([^)]*\)")
REF_MENTION_RE = re.compile(r"(?<![\w/.-])(references/[A-Za-z0-9._-]+\.md)\b")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
SUNO_CODE_RE = re.compile(r"`suno-[^`\n]*`", re.I)
FENCE_RE = re.compile(r"^\s*(```|~~~)\s*([A-Za-z0-9_+-]*)")
SKILL_TOKEN_RE = re.compile(r"(?<![\w/@.-])(evolink(?:-[a-z0-9]+)+)(?![\w/-])")
MODEL_TOKEN_RE = re.compile(r"(?<![\w/@.-])([a-z0-9]+(?:[.-][a-z0-9]+)+)(?![\w/-])")
LOCAL_PATH_RE = re.compile(r"/Users/[A-Za-z]|/home/[a-z]|[A-Za-z]:\\\\Users")
DOWNLOAD_EXEC_RES = [
    re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z|k|da)?sh\b"),
    re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?python[0-9.]*\b"),
    re.compile(r"\b(?:ba|z)?sh\s+<\(\s*(?:curl|wget)\b"),
    re.compile(r"\bsh\s+-c\s+[\"']?\$\(\s*(?:curl|wget)\b"),
    re.compile(r"\b(?:iex|Invoke-Expression)\b", re.I),
]
NPX_RE = re.compile(r"\bnpx\s+(?!-y\b)")
SKILLS_CMD_RE = re.compile(r"\bskills\s+(add|update|remove)\b")
SHELL_LANGS = {"", "sh", "bash", "shell", "console", "zsh", "text"}
EXEMPT_FILES = {"LICENSE", "NOTICE"}
TEXT_SUFFIXES = (".md", ".txt", ".json", ".yaml", ".yml", ".sh", ".py", ".js", ".mjs", ".ts")
PRIVATE_TERMS_ENV = "SKILLS_PRIVATE_TERMS"


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, rule, path, message, line=None):
        self.errors.append((rule, path, line, message))

    def warn(self, rule, path, message, line=None):
        self.warnings.append((rule, path, line, message))

    @staticmethod
    def _fmt(item):
        rule, path, line, message = item
        where = path if line is None else f"{path}:{line}"
        return f"{rule} {where}: {message}"

    def print(self):
        for item in sorted(self.errors, key=lambda x: (int(x[0][1:]), x[1], x[2] or 0)):
            print(self._fmt(item))
        for item in self.warnings:
            print("warning " + self._fmt(item))
        print(f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text):
    """Parse the restricted YAML used in SKILL.md. Returns (fields, body, first_body_line)."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a --- frontmatter block")
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        raise ValueError("the frontmatter block is not closed")
    fields = {}
    i = 1
    while i < end:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            raise ValueError(f"line {i + 1}: unsupported frontmatter syntax")
        key, value = match.group(1), match.group(2).rstrip()
        i += 1
        if value in (">", ">-", "|", "|-"):
            block = []
            while i < end and (lines[i].startswith(" ") or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            if value.startswith(">"):
                fields[key] = " ".join(part for part in block if part)
            else:
                fields[key] = "\n".join(block)
        elif value == "":
            nested = {}
            while i < end and lines[i].startswith(" "):
                nested_match = re.match(r"^\s+([A-Za-z0-9_.-]+):\s*(.*)$", lines[i])
                if not nested_match:
                    raise ValueError(f"line {i + 1}: unsupported nested frontmatter syntax")
                nested[nested_match.group(1)] = unquote(nested_match.group(2))
                i += 1
            fields[key] = nested
        else:
            fields[key] = unquote(value)
    return fields, "\n".join(lines[end + 1:]), end + 2


def files_under(directory):
    found = []
    for base, dirs, names in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(names):
            found.append(os.path.join(base, name))
    return found


def section_lines(body_lines, heading):
    """Indexes of the lines inside the section that starts with the given '## ' heading."""
    inside, result = False, set()
    for index, line in enumerate(body_lines):
        if line.startswith("## "):
            inside = line.strip() == heading
            continue
        if inside:
            result.add(index)
    return result


def iter_fenced(text):
    """Yield (line_number, line, fence_language_or_None) for each line of a Markdown text."""
    language = None
    for number, line in enumerate(text.split("\n"), 1):
        fence = FENCE_RE.match(line)
        if fence:
            language = None if language is not None else fence.group(2).lower()
            yield number, line, "fence"
            continue
        yield number, line, language


def load_catalog(args, policy, report):
    """Return {model_id_or_alias: lifecycle or None for aliases} and the primary IDs, or (None, None)."""
    if args.no_catalog:
        report.warn("R12", "catalog", "catalog check skipped (--no-catalog)")
        return None, None
    try:
        if args.catalog_file:
            data = json.loads(read(args.catalog_file))
        else:
            request = urllib.request.Request(policy["catalog_url"], headers={"User-Agent": policy["user_agent"]})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        report.warn("R12", "catalog", f"catalog unavailable, model ID checks skipped: {exc}")
        return None, None
    names, primary = {}, {}
    for model in data.get("models", []):
        model_id = model.get("model_id")
        if not model_id:
            continue
        primary[model_id] = model.get("lifecycle")
        names[model_id] = model_id
        for alias in model.get("aliases") or []:
            names.setdefault(alias, model_id)
    print(f"catalog: {len(primary)} models, {len(names) - len(primary)} more aliases")
    return names, primary


def load_private_terms(args, report):
    """Return the compiled private terms, [] when none were given, or None when an entry is invalid."""
    if args.private_terms:
        text, source = read(args.private_terms), "file"
    elif os.environ.get(PRIVATE_TERMS_ENV, "").strip():
        text, source = os.environ[PRIVATE_TERMS_ENV], PRIVATE_TERMS_ENV
    else:
        report.warn("R13", "private terms", f"no list given (--private-terms or {PRIVATE_TERMS_ENV}), private-term check skipped")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=Private terms::{PRIVATE_TERMS_ENV} is not set, so the private-term check was skipped.")
        return []
    entries = [line.strip() for line in text.splitlines()]
    entries = [entry for entry in entries if entry and not entry.startswith("#")]
    patterns = []
    for number, entry in enumerate(entries, 1):
        try:
            patterns.append(re.compile(entry, re.I))
        except re.error:
            print(f"private term #{number} is not a valid regular expression", file=sys.stderr)
            return None
    print(f"private terms: {len(patterns)} entries from {source}")
    return patterns


class Validator:
    def __init__(self, root, policy, report, catalog_names, catalog_primary, private_terms=()):
        self.root = root
        self.policy = policy
        self.report = report
        self.catalog_names = catalog_names
        self.catalog_primary = catalog_primary
        self.private_terms = list(private_terms)
        skills = policy["skills"]
        self.model_skills = skills["model"]
        self.registered = list(skills["core"]) + list(skills["scenario"]) + list(self.model_skills)
        self.no_model_ids = set(skills["core"]) | set(skills["scenario"])
        self.money_re = re.compile(policy["money"]["terms_regex"], re.I)
        self.cost_file_re = re.compile(policy["money"]["cost_file_regex"])
        self.price_res = [re.compile(p, re.I) for p in policy["price_number_regexes"]]
        self.cjk_re = re.compile(policy["cjk_regex"])
        self.blocked = [(re.compile(item["regex"], re.I), item["reason"]) for item in policy["blocked"]]
        self.key_request_re = re.compile(policy["key_request_regex"], re.I)
        self.negation_re = re.compile(policy["negation_regex"], re.I)
        self.header_re = re.compile(policy["header_regex"])
        self.edges = {}
        self.version = None

    def rel(self, path):
        return os.path.relpath(path, self.root)

    def run(self):
        self.check_version_file()
        skills_dir = os.path.join(self.root, "skills")
        present = sorted(d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d))) \
            if os.path.isdir(skills_dir) else []
        for name in present:
            if name not in self.registered:
                self.report.error("R16", f"skills/{name}", "skill folder is not registered in tools/policy.json")
        for name in self.registered:
            if name not in present:
                self.report.error("R16", f"skills/{name}", "registered skill folder is missing")
        for name in present:
            if name in self.registered:
                self.check_skill(name, os.path.join(skills_dir, name))
        self.check_graph()
        self.check_shared_files()
        self.check_stray_skills()
        self.check_docs()

    # R4 -----------------------------------------------------------------
    def check_version_file(self):
        path = os.path.join(self.root, "VERSION")
        if not os.path.isfile(path):
            self.report.error("R4", "VERSION", "VERSION file is missing")
            return
        version = read(path).strip()
        if not SEMVER.match(version):
            self.report.error("R4", "VERSION", f"not a MAJOR.MINOR.PATCH version: {version!r}")
            return
        self.version = version

    # one skill ------------------------------------------------------------
    def check_skill(self, name, sdir):
        skill_md = os.path.join(sdir, "SKILL.md")
        rel_skill = self.rel(skill_md)
        if not os.path.isfile(skill_md):
            self.report.error("R1", rel_skill, "SKILL.md is missing")
            return
        text = read(skill_md)
        try:
            fields, body, first_body_line = parse_frontmatter(text)
        except ValueError as exc:
            self.report.error("R1", rel_skill, str(exc))
            return

        # R1 name
        skill_name = fields.get("name")
        if skill_name != name:
            self.report.error("R1", rel_skill, f"name {skill_name!r} does not match folder {name!r}")
        if not NAME_RE.match(name) or len(name) > 64:
            self.report.error("R1", rel_skill, "name must be 'evolink' or start with 'evolink-', use a-z 0-9 and hyphens, at most 64 characters")

        # R2 description
        description = fields.get("description")
        if not isinstance(description, str) or not description.strip():
            self.report.error("R2", rel_skill, "description is missing")
            description = ""
        else:
            if len(description) > 1024:
                self.report.error("R2", rel_skill, f"description is {len(description)} characters (limit 1024)")
            for needed in ("Use when", "NOT for"):
                if needed not in description:
                    self.report.error("R2", rel_skill, f"description must contain {needed!r}")

        # R3 length
        body_line_count = len(body.split("\n"))
        if body_line_count >= 500:
            self.report.error("R3", rel_skill, f"body has {body_line_count} lines (must be under 500)")
        elif body_line_count > 300:
            self.report.warn("R3", rel_skill, f"body has {body_line_count} lines (aim for 300 or fewer)")

        # R4 version
        metadata = fields.get("metadata")
        version = metadata.get("version") if isinstance(metadata, dict) else None
        if self.version and version != self.version:
            self.report.error("R4", rel_skill, f"metadata.version {version!r} does not match VERSION {self.version!r}")

        files = [p for p in files_under(sdir) if os.path.basename(p) not in EXEMPT_FILES]
        texts = {}
        for path in files:
            if path.endswith(TEXT_SUFFIXES) or "." not in os.path.basename(path):
                try:
                    texts[path] = read(path)
                except UnicodeDecodeError:
                    self.report.error("R13", self.rel(path), "file is not UTF-8 text")

        self.check_references(name, sdir, files, texts)
        self.check_skill_mentions(name, skill_md, description, body, first_body_line, texts)
        self.check_security(name, sdir, texts)
        self.check_money(name, sdir, skill_md, description, body, first_body_line, texts)
        self.check_model_ids(name, sdir, texts)
        self.check_public_text(name, skill_md, description, body, first_body_line, texts)
        self.check_commands(texts)
        self.check_workflow_steps(name, skill_md, body)

    # R5, R6 -----------------------------------------------------------------
    def check_references(self, name, sdir, files, texts):
        reached = set()
        queue = [os.path.join(sdir, "SKILL.md")]
        while queue:
            current = queue.pop()
            if current in reached:
                continue
            reached.add(current)
            text = texts.get(current, "")
            rel_current = self.rel(current)
            for number, line in enumerate(text.split("\n"), 1):
                if "../" in line:
                    self.report.error("R5", rel_current, "uses '../' to reach outside the skill folder", number)
                if LOCAL_PATH_RE.search(line):
                    self.report.error("R5", rel_current, "contains a local absolute path", number)
                targets = []
                for target in LINK_RE.findall(line):
                    if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                        continue
                    targets.append(os.path.normpath(os.path.join(os.path.dirname(current), target)))
                for mention in REF_MENTION_RE.findall(line):
                    targets.append(os.path.normpath(os.path.join(sdir, mention)))
                for target in targets:
                    if not target.startswith(sdir + os.sep):
                        self.report.error("R5", rel_current, f"reference leaves the skill folder: {self.rel(target)}", number)
                    elif not os.path.isfile(target):
                        self.report.error("R5", rel_current, f"referenced file does not exist: {self.rel(target)}", number)
                    elif target.endswith(".md") and target not in reached:
                        queue.append(target)
        for path in files:
            if path not in reached:
                self.report.error("R6", self.rel(path), "file is not referenced from SKILL.md or its references (orphan)")

    # R7, R8 -----------------------------------------------------------------
    def check_skill_mentions(self, name, skill_md, description, body, first_body_line, texts):
        non_skill = self.policy["non_skill_tokens"]
        body_lines = body.split("\n")
        handoff = section_lines(body_lines, self.policy["handoff_heading"])
        targets = set()

        def classify(token):
            if token == name:
                return None
            if token in self.registered:
                return token
            if any(token == p or token.startswith(p + "-") for p in non_skill):
                return None
            return "unknown"

        for token in SKILL_TOKEN_RE.findall(description):
            kind = classify(token)
            if kind == "unknown":
                self.report.error("R7", self.rel(skill_md), f"description names a skill that does not exist: {token}")
            elif kind:
                targets.add(kind)
        for index, line in enumerate(body_lines):
            for token in SKILL_TOKEN_RE.findall(line):
                kind = classify(token)
                if kind == "unknown":
                    self.report.error("R7", self.rel(skill_md), f"names a skill that does not exist: {token}", first_body_line + index)
                elif kind:
                    if index not in handoff:
                        self.report.error("R8", self.rel(skill_md), f"mentions {token} outside the description and '{self.policy['handoff_heading']}'", first_body_line + index)
                    targets.add(kind)
        for path, text in texts.items():
            if path == skill_md:
                continue
            for number, line in enumerate(text.split("\n"), 1):
                for token in SKILL_TOKEN_RE.findall(line):
                    kind = classify(token)
                    if kind == "unknown":
                        self.report.error("R7", self.rel(path), f"names a skill that does not exist: {token}", number)
                    elif kind:
                        self.report.error("R8", self.rel(path), f"reference files must not point to other skills ({token})", number)
        self.edges[name] = targets

    def check_graph(self):
        pairs = {frozenset(pair) for pair in self.policy["routing_pairs"]}
        graph = {node: {t for t in targets if frozenset((node, t)) not in pairs}
                 for node, targets in self.edges.items()}
        state = {}
        cycles = []

        def visit(node, stack):
            state[node] = "active"
            stack.append(node)
            for nxt in sorted(graph.get(node, ())):
                if state.get(nxt) == "active":
                    cycles.append(stack[stack.index(nxt):] + [nxt])
                elif nxt not in state:
                    visit(nxt, stack)
            stack.pop()
            state[node] = "done"

        for node in sorted(graph):
            if node not in state:
                visit(node, [])
        for cycle in cycles:
            self.report.error("R8", "skills", "skills point to each other in a cycle: " + " -> ".join(cycle))

        for pair in self.policy["routing_pairs"]:
            for a, b in (pair, pair[::-1]):
                path = os.path.join(self.root, "evals", a, "triggers.json")
                try:
                    cases = json.loads(read(path)).get("cases", [])
                except (OSError, ValueError):
                    self.report.error("R8", self.rel(path), f"routing pair {a} / {b} needs an eval file")
                    continue
                if not any(c.get("should_trigger") is False and c.get("expected_skill") == b for c in cases):
                    self.report.error("R8", self.rel(path), f"routing pair: needs a should-not-trigger case whose expected_skill is {b}")

    # R9, R10 ------------------------------------------------------------------
    def check_security(self, name, sdir, texts):
        network_path = os.path.join(sdir, self.policy["network_file"])
        network_text = texts.get(network_path, "")
        for path, text in texts.items():
            for number, line in enumerate(text.split("\n"), 1):
                for pattern in DOWNLOAD_EXEC_RES:
                    if pattern.search(line):
                        self.report.error("R9", self.rel(path), "download-and-execute step is not allowed", number)
                        break
                for header in sorted(set(self.header_re.findall(line))):
                    if not network_text:
                        self.report.error("R10", self.rel(path), f"request header {header} is used but the skill has no {self.policy['network_file']}", number)
                    elif header.lower() not in network_text.lower():
                        self.report.error("R10", self.rel(path), f"request header {header} is not listed in {self.policy['network_file']}", number)

    # R11 ----------------------------------------------------------------------
    def allowed_phrases(self, name, rel_in_skill):
        allowed = self.policy["money"]["allowed_phrases"]
        return list(allowed.get("*", [])) + list(allowed.get(f"{name}/{rel_in_skill}", []))

    def money_hits(self, line, phrases):
        cleaned = line
        for phrase in phrases:
            cleaned = cleaned.replace(phrase, " ")
        cleaned = INLINE_CODE_RE.sub(" ", cleaned)
        cleaned = LINK_TARGET_RE.sub("]", cleaned)
        cleaned = REF_MENTION_RE.sub(" ", cleaned)
        return sorted({m.group(0) for m in self.money_re.finditer(cleaned)})

    def check_money(self, name, sdir, skill_md, description, body, first_body_line, texts):
        rel_skill = self.rel(skill_md)
        phrases = self.allowed_phrases(name, "SKILL.md")
        hits = self.money_hits(description, phrases)
        if hits:
            self.report.error("R11", rel_skill, f"money words in the description: {', '.join(hits)}")
        for index, line in enumerate(body.split("\n")):
            hits = self.money_hits(line, phrases)
            if hits:
                self.report.error("R11", rel_skill, f"money words belong in references/cost*.md: {', '.join(hits)}", first_body_line + index)
        for path, text in texts.items():
            rel_in_skill = os.path.relpath(path, sdir).replace(os.sep, "/")
            if path != skill_md and not self.cost_file_re.match(rel_in_skill) and path.endswith(".md"):
                file_phrases = self.allowed_phrases(name, rel_in_skill)
                for number, line in enumerate(text.split("\n"), 1):
                    hits = self.money_hits(line, file_phrases)
                    if hits:
                        self.report.error("R11", self.rel(path), f"money words belong in references/cost*.md: {', '.join(hits)}", number)
            for number, line in enumerate(text.split("\n"), 1):
                for pattern in self.price_res:
                    match = pattern.search(line)
                    if match:
                        self.report.error("R11", self.rel(path), f"price number is not allowed: {match.group(0)!r}", number)
                        break

    # R12 ----------------------------------------------------------------------
    def check_model_ids(self, name, sdir, texts):
        if name in self.no_model_ids:
            for path, text in texts.items():
                for number, line in enumerate(text.split("\n"), 1):
                    for word in self.policy["family_warn"]:
                        if word in line:
                            self.report.warn("R12", self.rel(path), f"names a model family ({word}); prefer the live catalog", number)
            if self.catalog_names is None:
                return
            for path, text in texts.items():
                for number, line in enumerate(text.split("\n"), 1):
                    for token in MODEL_TOKEN_RE.findall(line):
                        if token in self.catalog_names:
                            self.report.error("R12", self.rel(path), f"hard-coded model ID {token!r}; core and scenario skills must use the live catalog", number)
            return
        prefix = self.model_skills.get(name, {}).get("family_prefix")
        if not prefix or self.catalog_primary is None:
            return
        for path, text in texts.items():
            for number, line in enumerate(text.split("\n"), 1):
                for token in MODEL_TOKEN_RE.findall(line):
                    if token == prefix or token.startswith(prefix + "-"):
                        if token not in self.catalog_primary:
                            self.report.error("R12", self.rel(path), f"model ID {token!r} is not in the live catalog", number)
                        elif self.catalog_primary[token] not in (None, "active"):
                            self.report.error("R12", self.rel(path), f"model ID {token!r} is {self.catalog_primary[token]!r}, not active", number)

    # R13 ----------------------------------------------------------------------
    def public_text_line(self, path, number, line):
        for pattern, reason in self.blocked:
            if pattern.search(line):
                self.report.error("R13", self.rel(path), reason, number)
        for entry, pattern in enumerate(self.private_terms, 1):
            if pattern.search(line):
                self.report.error("R13", self.rel(path), f"matches private term #{entry}", number)
        for match in self.key_request_re.finditer(line):
            start = max(line.rfind(". ", 0, match.start()) + 1, 0)
            if not self.negation_re.search(line[start:match.start()]):
                self.report.error("R13", self.rel(path), "asks the user for a key, token or password", number)
        cleaned = line
        for allowed in self.policy["cjk_allowed"]:
            cleaned = cleaned.replace(allowed, "")
        if self.cjk_re.search(cleaned):
            self.report.error("R13", self.rel(path), "public text must be English (no CJK characters)", number)

    def check_public_text(self, name, skill_md, description, body, first_body_line, texts):
        rel_skill = self.rel(skill_md)
        if re.search(r"suno", name + " " + description, re.I):
            self.report.error("R13", rel_skill, "the name and description must not say Suno")
        for index, line in enumerate(body.split("\n")):
            if line.startswith("#") and re.search(r"suno", line, re.I):
                self.report.error("R13", rel_skill, "headings must not say Suno", first_body_line + index)
        self.public_text_line(skill_md, 0, description)
        for path, text in texts.items():
            for number, line in enumerate(text.split("\n"), 1):
                if re.search(r"\bsuno\b", SUNO_CODE_RE.sub(" ", line), re.I):
                    self.report.error("R13", self.rel(path), "Suno may appear only as a legacy ID such as `suno-*`", number)
                self.public_text_line(path, number, line)

    # R14 ----------------------------------------------------------------------
    def check_commands(self, texts):
        for path, text in texts.items():
            if not path.endswith(".md"):
                continue
            self.check_command_text(path, text)

    def check_command_text(self, path, text):
        for number, line, language in iter_fenced(text):
            if language == "fence":
                continue
            code_parts = [line] if language is not None else [m.group(0)[1:-1] for m in INLINE_CODE_RE.finditer(line)]
            for part in code_parts:
                if NPX_RE.search(part):
                    self.report.error("R14", self.rel(path), "npx must be followed by -y", number)
                if SKILLS_CMD_RE.search(part):
                    words = part.split()
                    if not (("-g" in words or "--global" in words) and ("-y" in words or "--yes" in words)):
                        self.report.error("R14", self.rel(path), "skills add/update/remove commands need -g and -y", number)
            if language in SHELL_LANGS and line.rstrip().endswith("\\"):
                self.report.error("R14", self.rel(path), "commands for people must fit on one line (no trailing backslash)", number)

    # R15 ----------------------------------------------------------------------
    def check_workflow_steps(self, name, skill_md, body):
        steps = self.policy["workflow_steps"].get(name)
        if not steps:
            return
        lines = [line.strip() for line in body.split("\n")]
        last = -1
        for step in steps:
            if step not in lines:
                self.report.error("R15", self.rel(skill_md), f"workflow step line is missing or changed: {step!r}")
                continue
            position = lines.index(step)
            if position < last:
                self.report.error("R15", self.rel(skill_md), f"workflow step is out of order: {step!r}")
            last = position

    # R16 ----------------------------------------------------------------------
    def check_shared_files(self):
        shared = self.policy["shared_files"]
        canonical_dir = os.path.join(self.root, "skills", shared["canonical_skill"])
        for rel_path, copies in shared["files"].items():
            canonical = os.path.join(canonical_dir, rel_path)
            if not os.path.isfile(canonical):
                self.report.error("R16", self.rel(canonical), "canonical shared file is missing")
                continue
            digest = sha256(canonical)
            for skill in copies:
                copy = os.path.join(self.root, "skills", skill, rel_path)
                if not os.path.isfile(copy):
                    self.report.error("R16", self.rel(copy), f"shared copy of {shared['canonical_skill']}/{rel_path} is missing")
                elif sha256(copy) != digest:
                    self.report.error("R16", self.rel(copy), f"differs from {shared['canonical_skill']}/{rel_path}; copy it again")

    def check_stray_skills(self):
        candidates = [os.path.join(self.root, "SKILL.md")]
        for folder in (".agents/skills", ".claude/skills", ".github/skills"):
            directory = os.path.join(self.root, folder)
            if os.path.isdir(directory):
                candidates += [p for p in files_under(directory) if os.path.basename(p) == "SKILL.md"]
        for path in candidates:
            if not os.path.isfile(path):
                continue
            try:
                fields, _, _ = parse_frontmatter(read(path))
            except ValueError:
                fields = {}
            metadata = fields.get("metadata") if isinstance(fields.get("metadata"), dict) else {}
            if str(metadata.get("internal", "")).lower() != "true":
                self.report.error("R16", self.rel(path), "skills outside skills/ are installed for users; mark maintenance skills metadata.internal: true")

    # docs -------------------------------------------------------------------------
    def check_docs(self):
        docs = self.policy["docs"]
        for name in docs["files"]:
            path = os.path.join(self.root, name)
            if not os.path.isfile(path):
                self.report.error("R10", name, "file is missing")
                continue
            text = read(path)
            for needed in docs["must_contain"]:
                if needed not in text:
                    self.report.error("R10", name, f"must mention {needed} (install telemetry and how to turn it off)")
            for number, line in enumerate(text.split("\n"), 1):
                for pattern in DOWNLOAD_EXEC_RES:
                    if pattern.search(line):
                        self.report.error("R9", name, "download-and-execute step is not allowed", number)
                        break
                self.public_text_line(path, number, line)
            self.check_command_text(path, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--catalog-file", help="read the model catalog from a JSON file instead of the network")
    group.add_argument("--no-catalog", action="store_true", help="skip the model ID checks")
    parser.add_argument("--private-terms", help=f"file of private terms (otherwise read from {PRIVATE_TERMS_ENV})")
    args = parser.parse_args()
    root = os.path.abspath(args.root)
    policy_path = os.path.join(root, "tools", "policy.json")
    try:
        policy = json.loads(read(policy_path))
    except (OSError, ValueError) as exc:
        print(f"cannot read {policy_path}: {exc}", file=sys.stderr)
        return 2
    report = Report()
    try:
        private_terms = load_private_terms(args, report)
    except (OSError, ValueError):
        print("cannot read the private-term list", file=sys.stderr)
        return 2
    if private_terms is None:
        return 2
    names, primary = load_catalog(args, policy, report)
    Validator(root, policy, report, names, primary, private_terms).run()
    report.print()
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
