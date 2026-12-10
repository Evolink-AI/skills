# Trigger evals

Each skill has 18 requests in `<skill>/triggers.json`: 9 that should load the skill and 9 that should not. At least four of the nine "should not" requests are close to another EvoLink skill, and `expected_skill` names the skill (or `none`) that should handle them instead. Requests are split 60/40: `train` cases may be used to tune descriptions, `holdout` cases only to report results.

`distractors.json` holds generic skills that an agent might also have installed, so a request can also go to "none of ours".

## Pass marks (holdout split, each model separately)

- At least 85% of should-trigger trials load the skill.
- At most 5% of should-not-trigger trials load it.

## Layer one: descriptions only

`tools/eval_triggers.py` shows a model the installed skills (in a shuffled order) and one request, and asks which skill it would load. Each request runs three times per model. It calls text models only; no EvoLink media tool is called and nothing is generated. The API key is read from stdin and never written anywhere.

```sh
python3 -I tools/eval_triggers.py --probe < evolink.key
python3 -I tools/eval_triggers.py --out runs/l1-1 --max-usd 15 < evolink.key
```

## Layer two: a real agent

The final descriptions are checked once in a real agent (Claude Code, headless) with the five skills and the generic distractor skills installed from a local folder. Each request runs in a fresh project folder that holds placeholder copies of the files it mentions, listed in `layer2-files.json`: small generated pictures, short text files and MP4 stand-ins that cannot be played. The agent gets up to four turns, and the run stops at its first skill call, which is the only thing recorded. Shell, file-writing and web tools are disabled and the agent is not connected to EvoLink, so nothing can be generated. Its pick rate should stay within 10 percentage points of layer one.

```sh
python3 -I tools/eval_host_claude_code.py --out runs/l2-1 --claude "$(command -v claude)" < evolink.key
```

A run can stop between requests (a `STOP` file in the output folder, `--stop-at-daily-credits`, `--min-free-mb`) and be finished later with `--resume`.

Raw runs go to `runs/`, which git ignores. Results of each release are summarized in `results/` (pick rates only).
