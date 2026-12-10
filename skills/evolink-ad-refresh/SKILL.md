---
name: evolink-ad-refresh
description: >-
  Give an ad the user owns a new opening hook through EvoLink while keeping its original footage,
  optionally with a new end card, in one to three versions. Use when the user wants to refresh, re-hook
  or test new openings for an existing product video ad of 6 to 30 seconds that they own, using their
  product photos. Needs a signed-in EvoLink MCP connection or EvoLink CLI login. NOT for remaking a
  different ad's structure with new footage (use evolink-ad-rebuild), for re-editing the middle of the
  ad, or for ads the user does not own.
license: Apache-2.0
compatibility: Needs a signed-in EvoLink MCP connection (https://mcp.evolink.ai/mcp) or a signed-in EvoLink CLI (@evolinkai/cli). No API key.
metadata:
  version: "0.1.0"
---

# EvoLink Ad Refresh

Use a signed-in EvoLink connection. If the hosted tools are missing, ask the user to connect their account; with the EvoLink CLI instead of MCP tools, read [references/cli.md](references/cli.md). Read the Ad Refresh guide with `get_media_workflow` (`workflow: "ad-refresh"`). A rules lookup and a quote are free. Never ask for an API key.

1. Ask for the user's own MP4 or MOV (6 to 30 seconds, up to 100 MB) and one to three clear product photos (up to 30 MB each). Offer a new opening alone or an opening plus an end card. For the end card, send `end_card` only with wording the user supplies, and don't insist on it; without it, the end card is made from their ad. Offer the ten hook styles by their display names. The user may choose up to one distinct style per version. Send them in version order. The service picks a different style for each remaining version. With no choices, omit `hook_style`. The user can add a prompt of up to 2,000 characters, choose the same part of the ad to keep in every version (from/to in seconds), and choose 480p, 720p or 1080p for the new hook (default 720p). Leave the voice language out to match the ad, with English as the fallback.
2. Upload the files, then use `ad_refresh_quote`. Read [references/cost.md](references/cost.md), then show the single estimate for every version and its expiry, including the quote's explanation of what happens if a hook fails. Wait for the user to say **Generate** before calling `ad_refresh_generate` with the quoted amount.
3. Keep the project ID and the confirmation's request ID. Check progress with `ad_refresh_status`. Use the same identifiers after a lost response. For a funding pause, use `ad_refresh_resume` after the issue is resolved. Show any replacement estimate and get approval before continuing with it.
4. Use `ad_refresh_result` to deliver each MP4 link followed by its own deadline and time zone, and the kept footage. Public download links are valid for 7 days. Each completed version can have two MP4s, the finished ad and its new hook. Use `hook_video_url` and `hook_expires_at` for the standalone hook. If the finished ad has expired, deliver any available hook. Older projects may have only the finished ad. Keep the returned version numbers and the tool's line for each unsuccessful version. If the whole project failed, show its single failure summary and public error code. For each `hook_clips` entry, relay the reason from `failed_stage` and its separate download instructions, even when every finished version failed or expired. Show the hook link and deadline when available. With an expired link, give its original deadline and task ID. If it never had a link, give the task ID and the same-account dashboard lookup. Both completed and failed end polling. Offer continuation only for an eligible pause. When its deadline has passed, use the returned expiry explanation.

## Hand-offs

- A remake based on the structure of another ad, with new footage: evolink-ad-rebuild.

## Network and privacy

This skill adds no request headers and sends no telemetry of its own. The Ad Refresh guide comes from the signed-in EvoLink service at run time.
