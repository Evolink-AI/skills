# Ad Refresh with the EvoLink CLI

For a new opening on an ad the user owns (6 to 30 seconds, up to 100 MB), quote with:

`evolink ad-refresh quote --ad AD.mp4 --photo PRODUCT.png --mode hook_only`

- Repeat `--photo` to add product photos.
- Optional settings: `--hook-style` (repeat for up to one distinct style per version, in order; omit for automatic selection), `--prompt`, `--keep-from` and `--keep-to` in seconds, and `--resolution` (480p, 720p or 1080p, default 720p).
- Without `--language`, the voice follows the original ad, with English as the fallback.
- For a new ending, use `--mode hook_and_end_card`. Add `--end-card-line1 "Exact text"` and an optional `--end-card-line2` only when the user gives the exact end card wording; don't ask the user to write it. Without them, the end card is made from the ad.

Show the estimate as references/cost.md describes, and wait for approval before `evolink ad-refresh generate --quote QUOTE_ID --confirm`.

- Progress: `evolink ad-refresh status RUN_ID`.
- Results: list the results first to find the original number of each available MP4. Then `evolink ad-refresh result RUN_ID --index 1 --output version-1.mp4` saves the finished version and its standalone hook. With `--output` alone, the available standalone hooks are also saved beside the finished video; `--index N` saves only the video or hook for version N.
- Public download links are valid for 7 days. Show each link with its own deadline.
- Relay the stage shown for each failed version. If the hook never had a link, show its task ID and the dashboard lookup. If the link expired, show the original deadline and task ID.
- Stop checking after a completed or failed project; a failed version cannot be continued.
