# Using the EvoLink CLI

The CLI calls EvoLink's API directly for the signed-in account. Signing in to the CLI does not add MCP tools to the assistant. If the CLI is missing or not signed in, read references/setup.md.

Use `--json` for every command you read. Progress goes to stderr; stdout is one JSON envelope with `schema_version: 1`. `ok: false` and a nonzero exit code mean the command failed; a successful task query that reports `status: failed` is a task outcome, not a failed command. Tell the user the `error.code` and `error.message`, and read the error's recovery details before trying again. Run `evolink --help` for the maintained command reference and `<command> --help --json` for options, enums, bounds and defaults.

Continue the requested work in the current turn: loading this skill does not start a background job. Report progress only for a command that is actually running, and finish a quote-only request with a verified quote or a truthful blocking error.

## Discover and prepare

- Discover with `evolink models search --type image|video|audio --query "keywords" --json`, and read parameters with `evolink models show MODEL --json`. Search order does not establish quality.
- When comparing reference support, reading schemas or searching model documentation, read references/cli-extensions.md. Use `models recommend`, `models schema` and `docs search` only when the installed CLI supports them. Keep the user's chosen model; recommendations explain alternatives and are not approval.
- Upload a local reference with `evolink upload /absolute/path --json` and use its `file_url` in the model input. A chat attachment needs a readable local file or a public URL.
- Keep the original `upload_id` if a response is lost. `evolink uploads get ID` reads the saved receipt and, when the file service supports it, recovers a completed upload without sending the bytes again. If it returns `outcome_unknown` and `result_verified: false`, nothing was verified; check the user's files before uploading again.
- Write the model input to a JSON file with the model's documented parameter names.

## Quote, approve, submit

- Quote with `evolink estimate --model MODEL --input-file /absolute/input.json --json`. Only a successful response with `ok: true` and a returned `quote_id` can be approved. Follow references/cost-and-approval.md for what to show, how to ask and what to do when a quote fails.
- After the user approves that quote, submit with `evolink generate image|video|audio --quote QUOTE_ID --confirm --json`. The saved model and input are what is submitted. `--confirm` passes on an approval you already have; it never approves on the user's behalf.
- Before submitting, the command checks the quote again and refuses a changed input (`quote_input_changed`), a higher quote (`price_changed`) or an expired quote (`quote_expired`). Quote again (free) and ask the user to approve the new quote.
- Use `evolink estimate --refresh-quote ID` only for a quote that has not been submitted. Keep the input and any limit the user set, and get approval again. The refreshed quote replaces the old one and keeps its request ID: submit only the newest quote, which `quote_superseded` names.
- If the user has opted out of quotes, see references/cost-and-approval.md for `--skip-estimate`.

## Several tasks

- For several tasks of one model, write the inputs (1 to 50, each like a single input) to a JSON array or JSONL file and run `evolink estimate --model MODEL --inputs-file /absolute/inputs.json --json`: one quote shows each input and the batch total, and one approval covers the batch.
- After approval, `evolink generate image|video|audio --quote QUOTE_ID --confirm --json` submits every input at once and returns each input's task ID or error right away (`--wait` does not apply to a batch). Collect the results with `evolink tasks batch --ids ID,ID --json` (free, up to 50 IDs). Tell the user the tasks run at the same time.
- For tasks of different models, quote and submit each one separately.
- Do not rely on `n` for the number of images: some models return fewer images than `n`.
- If some inputs were not submitted or their outcome is unknown, finish the batch with `evolink tasks resume --quote QUOTE_ID --json` within 23 hours of its first submission: accepted inputs return their original tasks, and only the rest are submitted.
- `tasks resume` sends nothing after a higher quote or after the quote expires. Then check `evolink tasks batch --ids ID,ID --json` and `evolink tasks list --since 2d --json` for what went through, quote only the inputs that did not, and submit them as a new batch after the user approves.
- Never resubmit accepted, not-submitted or unknown-outcome inputs with a new estimate or generate command: that starts new paid runs. An input refused because it differs from what its request ID submitted earlier is a new task that needs a new quote and approval.

## Setup problems and permissions

- Run `evolink doctor --agent NAME --json` when the installed version supports `--agent`; otherwise run `evolink doctor --json`. Read every failed or skipped check and every `guidance` entry. Report connection, model discovery and assistant skill discovery separately.
- If the host denies a command, stop and explain the permission that is needed. Keep the original input and any limit the user set, and do not switch to another shell or tool to get around the denial.
- Gemini CLI non-interactive sessions may block parameters discovered from tool output. Use its interactive permission flow, or a separately configured EvoLink MCP connection in a new session when the user chooses that route; do not grant generation permission silently.
