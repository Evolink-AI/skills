---
name: evolink-web-game-assets
description: >-
  Make visual building blocks for websites, games, apps and VR scenes with EvoLink: transparent-background
  sprites and cutouts, icon and UI sets in one consistent style, layered or editable SVG, textures and
  backgrounds, and upscaled or mask-edited versions of existing assets. Use when the user is building a
  site, game or app and needs image assets to drop into it, or wants its existing assets enlarged or
  edited, including transparent PNGs, sprite or icon sets and vector layers, with any model the user
  names. Chooses models by capability from the live EvoLink catalog, quotes a whole
  asset set once, checks transparency, size and format before delivery, and keeps the original files.
  NOT for writing the website, game or app code itself, for one-off illustrations or photos that are not
  meant as assets, or for video, music or speech.
license: Apache-2.0
compatibility: Needs the EvoLink MCP server (https://mcp.evolink.ai/mcp, browser sign-in) or the EvoLink CLI (@evolinkai/cli, Node.js 22 or later). No API key.
metadata:
  version: "0.1.0"
---

# EvoLink web and game assets

Produce image assets that a website, game, app or VR scene can use directly, through EvoLink. The host agent builds the project; this skill makes the files that go into it. Installing this skill does not approve any paid run.

If the EvoLink MCP tools or the EvoLink CLI are not connected yet, read [references/setup.md](references/setup.md) and stop until the user has signed in. Never ask the user for an API key.

## 1. Pin down the asset list

Ask only for what you cannot read from the project or the request:

- Where the assets go: the framework or engine, and the folder the project uses for assets.
- Each asset: what it shows, pixel size or aspect ratio, transparent or opaque background, and file format (PNG, WebP, JPEG or SVG).
- How many, and what must stay the same across the set: palette, line weight, lighting, camera angle, character design.
- Existing assets to match, edit or enlarge.

Write the list back as a short table and get it confirmed together with the quote.

## 2. Choose models by capability

Search the live EvoLink catalog for the capabilities the list needs: a transparent background, SVG or layered vector output, upscaling, masked or region edits, and reference images for a consistent style.

- With MCP tools: `search_models` or `recommend_models`, then `get_model` for the parameters.
- With the CLI: `evolink models search --type image --query "transparent background" --json` (or `evolink models recommend`), then `evolink models show MODEL --json`.

Follow the user's explicit model choice first, then the recommendations the tools return. Do not pick a model from memory, and do not assume a model offers transparency, SVG or a size until its parameters say so. [references/asset-recipes.md](references/asset-recipes.md) lists what to look for per asset type.

## 3. Quote the set once

Use one model per batch where possible, so that one quote and one confirmation cover the whole set (MCP `inputs`; CLI `--inputs-file`). Read [references/cost-and-approval.md](references/cost-and-approval.md) before the first quote. Regenerating a failed or rejected asset later is a new paid run with its own quote.

## 4. Generate and check

After approval, submit and collect the results as in [references/asset-recipes.md](references/asset-recipes.md). Before you tell the user the set is done, check each file without changing it:

- Transparency: a PNG or WebP that should be transparent has an alpha channel, and the background actually looks transparent.
- SVG: the file is an SVG with a `viewBox`, and has the groups or layers the user asked for.
- Size and aspect ratio match the list.

Report any asset that fails a check, and offer to regenerate it.

## 5. Deliver

Give the original result links first. Links expire after 7 days, so offer to download the files into the project's asset folder. Name files by what they are, not by task ID. Resizing, cropping, packing a sprite sheet, converting formats or compressing are local edits: ask once before doing them, and keep the originals next to the edited files.

## Network and privacy

This skill adds no request headers and sends no telemetry of its own. The checks in references/asset-recipes.md read local files only.
