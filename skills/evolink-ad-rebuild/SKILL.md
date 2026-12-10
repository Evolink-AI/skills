---
name: evolink-ad-rebuild
description: >-
  Rebuild a reference ad with the user's own product and creator through EvoLink: read the reference,
  build keyframes, generate one complete video with sound, and deliver it with a keyframe contact sheet,
  a short check summary and any open issues. Use when the user wants to remake the structure, hook and
  rhythm of a competitor's or a viral ad for their own product, including UGC-style product ads, try-ons
  and product demos. Needs a signed-in EvoLink MCP connection or EvoLink CLI login; EvoLink sends the
  step-by-step rules after sign-in. NOT for giving an ad the user already owns a new opening (use
  evolink-ad-refresh), for copying the reference's people, footage or audio, or for analyzing an ad
  without making a new one.
license: Apache-2.0
compatibility: Needs a signed-in EvoLink MCP connection (https://mcp.evolink.ai/mcp) or a signed-in EvoLink CLI (@evolinkai/cli). No API key.
metadata:
  version: "0.1.0"
---

# EvoLink Ad Rebuild

Rebuild a reference ad as a new ad with the user's product and creator. The structure, hook and rhythm stay; the person, product, room, words and music are new. The result is one finished vertical video with sound, generated in a single video task and delivered with a keyframe contact sheet, a brief summary of the checks and any important open issues. Give shot-by-shot verdicts only when the user asks for them.

Name it Ad Rebuild when you speak English with the user and 广告复刻 when you speak Chinese, and keep one name for the whole conversation. The user's source video is the reference ad; it is not what this skill is called.

This skill is only the entry point. EvoLink sends the working rules for each step after sign-in. Fetch them and follow them; do not improvise the steps from this page.

## What you need from the user

- The reference ad: a video of 30 seconds or less. If it is longer, ask for a segment of 30 seconds or less.
- Product images, one line on what the product does, and which claims are verified.
- A creator photo if a specific person should appear. Without one, a fictional adult creator is prepared when the ad needs a person.
- Choices that cannot be inferred: language, on-camera speech or voiceover, music, aspect ratio and length (up to 30 seconds). Do not ask for the resolution up front: without one, the estimate is made for 720p, and 480p, 1080p, 4K or a 480p draft first are offered next to it.

The user must own the product and creator material or have the rights to use it.

## Before you start

- The EvoLink connection must be signed in. With MCP tools, `get_media_workflow` must be listed; with the EvoLink CLI, `evolink balance --json` must succeed. If neither works, tell the user how to sign in, then stop:
  - Claude Code: run `/mcp`, choose `evolink` and select **Authenticate**.
  - Codex: run `codex mcp login evolink`.
  - EvoLink CLI: run `evolink auth login`.
  - Other clients: see https://evolink.ai/mcp
- Never ask for an API key.
- With the EvoLink CLI instead of MCP tools, read [references/cli.md](references/cli.md). The rules name EvoLink tools, and that file gives the command for each. If `evolink workflow rules ad-rebuild --json` reports `workflow_unavailable`, the workflow is not offered for this login yet: say so and stop.
- Frames: with a shell, use local ffmpeg and ffprobe; if they are missing, ask before installing them, or use `make_frames` when it is listed. Without a shell, use `make_frames`. When there is no shell and `make_frames` is not among the tools, this rebuild cannot run here: say that it needs an assistant able to run commands, and go no further.

## Steps

Call `get_media_workflow` with `workflow` set to `ad-rebuild` to start. It returns the overview, a `run_id` and the list of sections. Pass that `run_id` on every later workflow call. When the service lists `generate_workflow_media`, use it for every paid generation in this workflow, with the issued run ID and the generation step; when it does not, generate as usual. Fetch the section of each step as you reach it (`section`), and ask for the estimated total with `estimate` once the output length, the resolution (720p unless the user named another) and the number of shots are known.

0. Check inputs and confirm the cost
1. Read the reference
2. Write the target
3. Plan the whole ad
4. Build and check all keyframes
5. Build the complete video input
6. Generate and check
7. Deliver

Read [references/cost.md](references/cost.md) before step 0: one estimate and one confirmation cover the whole rebuild.

## If something stops the run

- **A generation fails.** Retry at most twice for a temporary failure. Then stop and tell the user that the ad is not finished and that they can continue from the failed step later; references/cost.md says what to tell them about the steps already done.
- **A step is refused because of the account or a limit.** Follow references/cost.md.
- **The connection drops or the conversation restarts.** Fetch the rules again with the run ID, and look for submitted tasks (MCP `list_tasks`; CLI `evolink tasks list --json`) before submitting anything again. Result links stay available for 7 days; uploaded files are valid for 72 hours.

## Rights and limits

- The reference guides structure only. The new ad must not show the reference's people, faces, clothing, room, brand or audio.
- Do not invent logos, prices, statistics or product claims. Use only claims the user confirmed.
- Some image and video models refuse inputs that look like real people. Report a refusal; never reword a prompt to get past review.
- One creator and one product per run unless the user asks otherwise.

## Hand-offs

- New opening hooks for an ad the user already owns, keeping its footage: evolink-ad-refresh.

## Network and privacy

This skill adds no request headers and sends no telemetry of its own. The step-by-step rules come from the signed-in EvoLink service at run time.
