# Results, downloads and recovery

## Delivering results

- Deliver the original result links as soon as they are ready, using `delivery_markdown` when the MCP tools supply it.
- Result links expire after 7 days, and uploaded reference files are kept for 72 hours. Tell the user to save anything they want to keep.
- A generation request alone does not authorize local editing, compositing, repair or transcoding. Label any separately authorized edited result and keep the originals.
- Keep optional embedded MCP previews; do not construct remote-image placeholders from preview metadata.
- Some resource tasks return reusable identifiers (`voice`, `voice_id`, `persona_id` or `result_id`) instead of links. Keep them, and check the next model's actual input parameter before passing one on. Returning an identifier does not prove a separate voice library or training product.

## Downloading results

Download only when the user asks. Downloading is optional and must not delay delivery of the original links. Downloading or compositing must not silently change the generated content.

- CLI: `evolink download TASK_ID --output /absolute/new-file --json` (`--index N` for additional results). For several results, read references/cli-extensions.md. Report the returned path and show local media in the host's supported format. Do not claim a download or a preview succeeded without evidence.
- If a CLI download reports `invalid_download_content`, keep the task ID: the file service may have returned an error page. Retry only the download after resolving the error, and never start a replacement task. For missing directories, permissions or a full disk, fix the local path before retrying.
- With Python `urllib`, set a truthful product User-Agent explicitly:

```python
from shutil import copyfileobj
from urllib.request import Request, urlopen

request = Request(result_url, headers={"User-Agent": "EvoLinkClient/1.0"})
with urlopen(request, timeout=60) as response:
    with open(output_path, "wb") as output:
        copyfileobj(response, output)
```

Use the original returned media URL and the requested output path, and your application's real name and version in the User-Agent; do not pretend to be a browser or curl. Never send API keys or Authorization headers to media URLs. If 403 or 1010 persists, report the download error rather than generating again or retrying blindly. Third-party preview loaders may not allow custom headers and need separate verification.

## Following tasks and recovering

- MCP: after a lost connection, use `list_tasks` to find recent tasks instead of submitting again.
- CLI: keep `quote_id`, `client_request_id` and `task_id`. If a submission's outcome is unknown, use `evolink tasks resume --quote QUOTE_ID --json` or `evolink tasks list --since 30m --json`. Do not create a new quote or request ID to retry an uncertain submission.
- `tasks resume` replays the original request ID only within 23 hours of the first submission; after that (`recovery_window_passed`), check recent tasks instead. It also sends nothing after a higher quote (`price_changed`) or after the quote expires (`quote_expired`): check `evolink tasks list --since 2d --json` first, and only if the task did not go through, quote again and ask for approval. A known refused request can be corrected and quoted again.
- `tasks resume` is only for a submission whose reply was lost or whose outcome is unknown; it is not a quote-status command. If it returns `submission_not_started`, no task exists: submit the original approved quote with `evolink generate`, without creating another quote.
- Poll with `evolink tasks get TASK_ID --json` or `evolink tasks wait TASK_ID --json`. Ctrl-C and the `tasks wait --timeout` limit stop only local waiting; they do not cancel the task. A `wait_timeout` error reports `status_check`: `verified` gives the last status read (`last_status`, read at `read_at`), not a live status; `unverified` means the latest status could not be read. Continue with the returned `recovery` command, never with a new generation.
- `evolink tasks list --status` accepts only the case-sensitive filters `processing`, `completed`, `failed` and `cancelled`; `processing` includes queued tasks. Do not use `pending`, `queued`, `canceled` or `all` as filter values, even though a task response may report `pending`. Omit `--status` to read recent tasks across states, especially when recovering an uncertain submission. `cancelled` is a read filter, not a cancellation feature.
- For active tasks use `evolink tasks list --status processing --json`; for recent finished videos, `evolink tasks list --status completed --type video --limit 50 --json`. `--type` accepts only `image`, `video` or `audio`; `--limit` is 1 to 50 (default 20); `--since` accepts ISO 8601, Unix seconds or a relative time such as `30m`, `2h` or `1d`, and filters the selected page, not the whole history. Use `--page` and follow `next_page`; `--model` and `--until` narrow the results; `total` is counted before time filtering. An empty list does not prove that no task was submitted: keep the original IDs and use recovery.
- For `invalid_status`, use `error.details.allowed_values` and correct only the free query. Never guess an enum, read an empty list as a service failure, or resubmit a paid task to fix a query error.
- For `task_response_invalid`, `task_identity_mismatch`, `task_status_unknown`, `task_query_timeout` or `status_check: unverified`, keep the original task and request IDs, tell the user the latest state could not be verified, and retry only the free query. This is not evidence of a failed generation. `submission_state: accepted` proves a task was accepted even when its status is unavailable: use `tasks get` or the saved quote's `tasks resume`, never a new generation.
- Missing optional fields are not zero; inspect `response_warnings`. For `partial: true`, keep the verified tasks and the base page, disclose the missing coverage, and query the `missing` or `details_missing` IDs: retry `details_retry_task_ids` with `tasks batch --ids`, and check rows whose `details_reason` is `not_returned` with `tasks get`. Never use incomplete results as a full total.

## Dashboard

To check a task, a result or an account record, show the returned `dashboard_guidance` and `dashboard_url` as [Open EvoLink Dashboard](https://evolink.ai/dashboard). Ask the user to sign in with the same EvoLink account and to keep the original task ID. Do not invent task deep links, put credentials in a URL, infer a task's outcome from this link, or start a replacement task to repair a read.
