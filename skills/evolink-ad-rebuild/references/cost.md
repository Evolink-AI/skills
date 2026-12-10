# Ad Rebuild: one estimate, one confirmation

Charges go to the signed-in account. Never ask for an API key.

## Before the user confirms

- Do only free work: sign-in and balance, the reference's duration and aspect ratio, frames and shot count, rules and prices. The rules and the estimated total are free. Reading a video (`analyze_video`; CLI `evolink video analyze`) is paid and belongs to a workflow step; do not use it for other media analysis.
- Present one estimated total and what it covers, and ask once. The total depends mostly on the length and resolution of the video. If the user named no resolution, that total is for 720p and the other choices follow it; when the user picks one of them, estimate it (free) and present that single total instead.
- If the client can show a question with answers to pick, ask through it: the suggested answer first, and room for the user to type a different one. Otherwise ask in one short message.

## After the user confirms

- Charges are made step by step as the work runs: steps finished before a stop or a failure stay charged.
- That confirmation approves the quotes inside the total. After it, quote each generation and submit it without asking again, as long as the running total stays within the estimate. With the CLI: estimate each generation with `--run` and `--step`, then submit it with `--confirm`.
- Run through to delivery. Ask again only when the total would be exceeded, when a decision is the user's, when the finished ad needs a new attempt, or, on the draft route, once the draft is delivered: then ask whether to convert it to 1080p or 4K. Quote and confirm each conversion on its own; it is not part of the total, so the first confirmation does not cover it.
- At delivery, show the actual charge next to the estimated total. If the user wants detail, break the charge down by task; they can also list their tasks, or sign in to the dashboard with the same EvoLink account, where every call is listed: https://evolink.ai/dashboard

## If a step is refused or fails

- **Balance too low.** Nothing is charged for the refused step. Give the top-up link from the error. After the user tops up, continue from the same step; finished steps are reused.
- **A generation fails.** That generation is not charged; the steps finished before it stay charged. After at most two retries of a temporary failure, tell the user that the ad is not finished, what has been charged so far, and that they can continue from the failed step later without paying again for the finished steps.
- **A video read fails** (CLI). Repeating exactly the same command when the error says so returns a finished read without a new charge.
