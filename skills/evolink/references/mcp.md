# Using the EvoLink MCP tools

## Tools

- Discovery, free: `search_models`, `recommend_models`, `get_model`, `search_docs`, `get_pricing_rules`.
- Quote, free: `estimate_cost`.
- Paid runs: `generate_image`, `generate_video`, `generate_audio`. These are the only tools that start paid work.
- Tasks, free: `get_task`, `list_tasks`, `get_task_usage`.
- Account, free: `check_balance`.
- Reference files: `upload_file`, `prepare_upload`, `get_upload`.

Some connections also list workflow tools, such as `get_media_workflow`. Use them only through the skill for that workflow.

## Flow

1. Find models with `search_models`, or let `recommend_models` compare candidates for the request and its reference inputs. Read parameters with `get_model` and the official model references with `search_docs`.
2. Pass `model` as its own argument and every other parameter inside `input`, named exactly as `get_model` lists them.
3. Quote with `estimate_cost` using the exact `model` and `input` you plan to send, then follow references/cost-and-approval.md.
4. Submit with `generate_image`, `generate_video` or `generate_audio`:
   - `generate_image` waits up to 40 seconds and returns the links when ready, otherwise a `task_id`.
   - `generate_video` and `generate_audio` return a `task_id` at once.
   - `wait_seconds` (0 to 40) changes the wait for any of them; 0 returns the `task_id` right after submitting.
5. For every `task_id`, call `get_task` (it waits up to 45 seconds per call) until the status is `completed` or `failed`. Never call a generate tool again to check progress.
6. Give the user the result links right away, using `delivery_markdown` when it is supplied.

## Several images or tasks

- For several tasks of one model, pass `inputs` (up to 50 items, each like `input`) to `estimate_cost` and then, with its `pricing_quote`, to the generate tool: one quote, one confirmation and one call that submits every item and returns each `task_id` at once. `media_seconds` and `pricing_parameters` apply to every item.
- For tasks of different models, submit one task per item with `wait_seconds: 0`.
- Either way, collect the results with `list_tasks` (`task_ids`, up to 50 per call). It is free and read-only, so these calls can run in parallel. Tell the user the tasks run at the same time.
- Do not rely on `n` for the number of images: some models return fewer images than `n`.
- To finish a batch, call the generate tool again with the same `client_request_id` and exactly the same `inputs` within 24 hours of its first submission. The items its result lists as not yet submitted are then submitted, and accepted items return their original tasks without starting new paid runs. For an item with an unknown outcome, retry later the same way or check `list_tasks`.
- Within those 24 hours, never resubmit accepted, not-submitted or unknown-outcome items under a new `client_request_id`: that starts new paid runs. After 24 hours the same `client_request_id` no longer prevents a duplicate: check `list_tasks` first, then submit only the items that did not go through, as a new batch with a new `client_request_id`.
- An item refused because it differs from what that `client_request_id` submitted earlier is a new task: it needs a new quote, a new confirmation and a new `client_request_id`.

## Reference files

Reference images, audio and video are passed as public http(s) links inside `input`. A remote connection cannot read local paths or chat attachments.

- Use `upload_file` for a public URL or a small file within its base64 limit.
- For a larger local file, use `prepare_upload` when it is listed, run its upload command on the user's computer, and call `get_upload` to get the reference URL.
- If no upload route is available, ask for a public link.

Uploading does not approve a later paid run.

## Useful habits

- After a lost connection, use `list_tasks` to find recent tasks instead of submitting again.
- For account and usage questions, read references/cost-and-approval.md.
- Other errors include a next step; follow it instead of retrying blindly.
