---
name: evolink-nano-banana-3
description: >-
  Use Google's Nano Banana 3 image models on EvoLink: image generation and editing up to 8K with
  transparent backgrounds and masked edits, upscaling existing images to 8K, and editable SVG with grouped
  layers. Use when the user names Nano Banana 3, NB3 or a gemini-nano-banana-3 model ID for an image, or
  asks for 8K output, an 8K upscale or a layered, editable SVG. Reads parameters from the live EvoLink
  catalog instead of this file and confirms a quote once before any paid run. NOT for ordinary images or
  upscales at 4K or below that do not name Nano Banana 3, for image assets for a website, game or app the
  user is building (use evolink-web-game-assets), for other Nano Banana versions, or for video, even when
  the user names Nano Banana 3.
license: Apache-2.0
compatibility: Needs the EvoLink MCP server (https://mcp.evolink.ai/mcp, browser sign-in) or the EvoLink CLI (@evolinkai/cli, Node.js 22 or later). No API key.
metadata:
  version: "0.1.0"
---

# Nano Banana 3 on EvoLink

Nano Banana 3 is Google's image model family. On EvoLink it has three routes:

| Route | Model ID | What it does |
|---|---|---|
| Generate and edit | `gemini-nano-banana-3` | Generate or edit images at 1K, 2K, 4K or 8K, create transparent PNGs, or edit a selected area with a mask. |
| Upscale | `gemini-nano-banana-3-upscale` | Enlarge existing images toward a 2K, 4K or 8K target while preserving their aspect ratio. |
| Layered SVG | `gemini-nano-banana-3-svg` | Turn a prompt and optional reference images into an editable SVG with grouped layers and editable text. |

This file does not list parameters, because they change. Read them from the live catalog every time.

## Before you call it

1. If the EvoLink MCP tools or the EvoLink CLI are not connected yet, read [references/setup.md](references/setup.md) and stop until the user has signed in. Never ask for an API key.
2. Confirm the route is still listed and read its parameters: MCP `get_model` (or `search_models` with "nano banana 3"); CLI `evolink models show gemini-nano-banana-3 --json`. Use exactly the parameter names and values the catalog returns.
3. If the user asked for 8K, a transparent background or a masked edit, find the matching option in those parameters before quoting. If it is not there, say so instead of guessing.
4. Read [references/cost-nb3.md](references/cost-nb3.md) and [references/cost-and-approval.md](references/cost-and-approval.md) before the first quote.

## Choosing the route

- A new image, or an edit of an existing image: the generate route. For a local change, use its mask option and describe what must stay unchanged.
- A bigger version of an existing image: the upscale route.
- Editable vector artwork with layers, such as a logo, an icon or an illustration the user will edit or animate: the SVG route. Deliver the `.svg`; if the result also includes a preview image, deliver that as well.
- If the user names another Nano Banana version, use that model instead; this skill covers Nano Banana 3 only.

## Run and deliver

- With MCP tools: quote with `estimate_cost`, submit with `generate_image` after approval, and follow the task with `get_task` until it is `completed` or `failed`.
- With the CLI: `evolink estimate --model MODEL --input-file /absolute/input.json --json`, then after approval `evolink generate image --quote QUOTE_ID --confirm --json`, then `evolink tasks wait TASK_ID --json`.
- Never call a generate tool or command again to check progress: that starts a new paid run.
- The generate route can return several images for one request, for example when it splits layers or extracts several objects. Deliver every returned file.
- Deliver the original links right away; they expire after 7 days.

## Network and privacy

This skill adds no request headers and sends no telemetry of its own.
