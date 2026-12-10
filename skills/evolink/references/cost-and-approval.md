# Quotes, confirmation and limits

Generation is charged to the signed-in EvoLink account at EvoLink's prices. Discovery, quotes, task checks and account checks are free; only paid runs (MCP `generate_image`, `generate_video`, `generate_audio`; CLI `evolink generate`) cost money. A failed task is not charged: the credits reserved at submission are returned automatically. Do not say they have already been returned unless the task's billing shows it. There is no cancel tool, so confirm before submitting.

## The confirmation

Before each new paid run, quote the exact model and input you plan to send (MCP `estimate_cost`; CLI `evolink estimate`). Show the model, the output settings and the estimated cost, explain any partial estimate or unknown final cost, then end the reply and wait for the user's explicit approval of that quoted task.

Use this layout, in English unless the user explicitly asks for another language. Fill it from the exact model and input you quoted, summarize the content in one sentence, and render it as normal text and bullets:

```text
Ready to generate with these settings:
- Model: {model name}
- Output: {applicable count, duration, resolution, aspect ratio and format}
- Content: {brief content and reference summary}
- Cost: {estimated credits and approximate USD, or why the cost is unknown}

Reply "Confirm generation" and I will submit this generation task.
```

- Include only output settings the selected model supports. Do not invent settings, prices or totals.
- For a complete estimate, show the amount or range in credits and approximate USD that the estimate returns, labeled as an estimate, not a guaranteed final charge.
- When the estimate returns `effective_input` or `defaults_applied`, show them. A model may apply defaults, for example a draft mode quoted at a lower resolution. Never copy one model's rules to another.
- For a partial estimate, label it "Partial estimate", state what is excluded, and say it is neither the total nor an upper bound.
- For a batch (MCP `inputs`, CLI `--inputs-file`), use one confirmation for the whole batch: in Output give the number of items and what differs between them, and in Cost the total plus the price per item, or the range when items differ. One approval covers exactly that batch.
- Do not add a separate cap or `max_cost_usd` to the default confirmation. If the user gave a budget, say whether the estimate fits it, and pause if it does not. A budget comparison does not limit the final charge.
- The suggested reply is not a required command; any clear approval of the quoted task counts. Do not ask again when an existing approval already covers the request.
- Keep routine confirmations about the task and its cost. Do not add skill paths, file names or quoted internal rules unless the user asks or higher-priority host instructions require them.

## What counts as approval

- A prior approval applies only if the user explicitly approved the task or batch and a budget that still covers this request. Track the remaining budget, and ask again when the scope changes or the budget no longer covers it.
- Your own suggested budget, a model recommendation, a sufficient balance or a general request to generate is not approval. For example, after you suggest a small trial and the user asks to change a video's background, quote that exact edit and wait for approval.
- A new variation, regeneration or retry after a failed task is a new paid run: confirm again unless an explicit batch approval covers it. Checking an existing task needs no new approval.
- A quote approval holds for 24 hours from the estimate, at the approved price or lower. A changed input, a higher price or an expired quote needs a new estimate (free) and a new approval.
- Never remove or raise a spending cap the user set without explicit approval. A partial or unavailable quote cannot prove that a fixed budget covers the request: explain the gap and ask before going ahead without the cap.
- These are assistant instructions. Client approval prompts depend on the client's settings, and the server does not enforce this approval.

## When the user opts out of quotes

When the user explicitly says not to estimate or not to confirm (for example "generate directly", "no need to estimate", "stop asking", "from now on just generate"), skip the quote and the confirmation within the scope they gave: this task, this batch, or every later generation in this conversation. If the scope is unclear, apply it to this task only. Never infer it from silence, the balance or your own suggestion.

- MCP: pass `skip_estimate: true` to the generate tool.
- CLI: `evolink generate image|video|audio --model MODEL --input-file /absolute/input.json --skip-estimate --json` (or `--inputs-file` for a batch). Invalid input is still refused, and a `--max-cost-usd` budget the user gave is still checked; when no price can be computed it is refused, and you ask the user whether to go ahead without that budget. The command saves a record with its own request ID and returns its `quote_id`: recover an uncertain submission with `evolink tasks resume --quote QUOTE_ID`, never by running the command again.
- When the user opts out for the rest of the conversation, tell them once, clearly, that later generations in this conversation will be submitted without asking, and that they can start a new conversation or ask you to restore quotes.
- Skipping the quote does not set aside a budget the user gave, does not approve enabling web or image search, and does not change what is charged. After submitting, tell the user what was reserved or charged (`get_task`, CLI `tasks get`).

## When a quote fails

- If the estimate fails for a reason other than invalid input, or returns no total, there is no usable quote; catalog starting prices cannot replace a task total. When the user has opted out of quotes, submit without one as above. Otherwise ask once, in one sentence, whether to generate anyway with the cost settled by actual usage, and on yes submit without a quote (MCP `skip_estimate: true`; CLI `--skip-estimate`), keeping any budget the user gave.
- For invalid input, unavailable pricing, insufficient balance or a cap that cannot be checked, report the error and correct that problem before quoting again with the same budget. Do not invent a total or a quote ID, do not submit with `--confirm`, and do not turn off the host's permission controls.
- If the host denies an estimate command by policy, stop this task for the current turn and tell the user that the quote needs permission. Do not issue another estimate with fewer flags, a different shell or another tool; resume only after the host's normal permission flow allows the original request with its unchanged budget.
- If the user set a fixed cap that cannot be checked, explain the gap and replace the usual closing with an explicit question about going ahead without that cap. A generic "Confirm generation" is not consent to remove or raise a cap.

## Budgets the user gives

Only when the user explicitly gives a budget: compare the estimate with it and keep it on every attempt. With the CLI, `--max-cost-usd` carries this comparison; it checks the estimate and does not limit the final charge, so never derive it from the quote. Pause if the estimate exceeds the budget or is incomplete. If the user requires a guaranteed final maximum, explain that the final charge is not capped before submission and get approval for any changed requirement. Do not remove or increase a budget to make a request succeed. A partial subtotal cannot check a budget. If pricing rules are unavailable or change, pause and keep the budget.

## Web and image search

Some models can search the web or images while generating, and each search is billed on top of the generation. Keep search off unless the user explicitly asks for it or approves it; never turn it on yourself or because a copied example enables it. If you think search is needed, first explain its extra per-search rates and that the total is unknown, end the reply and wait for consent. Approval of a task without search does not cover adding search; changed search settings need a new estimate and approval.

When search is enabled and the estimate returns `search_charges`, show each enabled search type and its per-search rate before asking for approval, even when the user asked for search. An estimate without search counts is a partial subtotal that assumes zero searches and excludes search fees; one task may search several times or not at all, and the counts are unknown before it runs. Do not invent expected counts; an expected count is not an execution limit. Do not add a search notice when search is off.

## Token-billed models and media lengths

- When the estimate is `token_billed`, show the reference price in credits and approximate USD and say: "Reference price {credits} (about {USD}); billed by actual token usage and settled when the task finishes, so the final charge may be lower or slightly higher." When the size is `auto` (except a GIF, whose frames have a fixed size), add that setting a size gives a closer reference price. With the CLI, a `--max-cost-usd` budget must cover 1.5 times a token-billed reference price.
- If an estimate still needs token usage, say: "Billed by actual token usage; the total is unknown before generation." and include the unit rates it returns. Unit rates per token are not a per-image quote or a guaranteed total. Supply known billing usage with `pricing_parameters` (CLI `--pricing-parameters JSON`); never invent token counts or media lengths.
- When the estimate needs the length of an input or reference video, pass it as `media_seconds` (CLI `--media-seconds`; for several reference videos, the longest one). It is an estimation hint, not the model's `duration` parameter and not a billing guarantee. If the estimate lists a price for each input resolution, show them.
- Some audio models are billed by input length or by an output duration that is unknown in advance: show the rates and that uncertainty before asking for approval.
- If no price is available, say so rather than assuming token billing.

## Pricing rules

Pricing rules (MCP `get_pricing_rules`; CLI `evolink models pricing --model MODEL --view full --json`) are reference rates: the signed-in account's own rates when the platform offers them (`price_scope: account`), otherwise the public defaults. They are not a quote or a spending cap; use the estimate for the actual task. Missing rules do not mean free. Keep exact decimal strings, bounds, allowed values, lookup tables, tiers, minimum charges, price scope and validity as returned. `meta.price_selection: route_priority` marks a reference aligned with the website; without it, the rates are legacy minimum configuration prices. Public rates may differ from account prices.

## Refusals for money

When a call is refused for money, tell the user which reason the error names: the EvoLink MCP spending limit or daily limit they set, EvoLink MCP being paused, or the account balance. They need different fixes, so never call an MCP limit a low balance. Give the link from the error and do not retry until the user has acted.

## Balance and usage

- Balance: MCP `check_balance` shows the balance and what EvoLink MCP has spent; CLI `evolink balance --json` reports the balance and the calling key's limits.
- Usage over a period: MCP `get_task_usage`; CLI `evolink usage --since 30d --max-pages 5 --json` (add `--until` or `--model` to narrow it). These summarize the reported cost of retained completed tasks. They exclude reservations, payments, refunds and charges that are not tasks, and they are not invoices or a transactions record.
- Show the interval, the account-wide scope, the completed-task cost, the number of tasks with a missing cost, and the coverage. A truncated scan, invalid rows or concurrent changes prevent claiming a full total. Never turn a missing cost into zero or infer a refund from a failed or cancelled status. Amounts in USD are approximate.
- A dashboard link proves nothing about charges or refunds: do not infer them from it.

## After delivery

Report the final charge that the task reports (MCP `get_task`; CLI `tasks get`). For a failed task, say it was not charged; do not describe a refund as completed unless the task's billing shows it.
