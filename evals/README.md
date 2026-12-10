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
python3 -I tools/eval_triggers.py --out results/run-1 --max-usd 15 < evolink.key
```

## Layer two: a real agent

The final descriptions are checked once in a real agent (Claude Code, headless) with the five skills installed from a local folder. Only the first skill call is read; shell and file tools are disabled, and the agent is not connected to EvoLink, so nothing can be generated. Its pick rate should stay within 10 percentage points of layer one.

Results of each release are summarized in `results/` (pick rates only).
