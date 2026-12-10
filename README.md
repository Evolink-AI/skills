# EvoLink skills

[![skills.sh](https://skills.sh/b/evolink-ai/skills)](https://skills.sh/evolink-ai/skills)

Official agent skills for [EvoLink](https://evolink.ai): generate and edit images, video, music and speech from your coding agent, with browser sign-in and no API key. The skills work through the hosted EvoLink MCP server or the EvoLink CLI, check the live model catalog before choosing a model, and ask you to confirm a quote before anything paid runs.

## Install

```sh
npx -y skills add Evolink-AI/skills -g -y
```

This uses the open-source [skills CLI](https://github.com/vercel-labs/skills) and works with Claude Code, Codex, Cursor, Gemini CLI, OpenCode, GitHub Copilot and other agents it supports.

### Or paste this into your agent

```text
Set up EvoLink for me so you can generate images, video, music and speech from here: read https://raw.githubusercontent.com/Evolink-AI/skills/main/INSTALL_FOR_AGENTS.md and follow it. Don't ask me for an API key; tell me when to sign in to EvoLink in my browser.
```

The skills need EvoLink itself, connected in one of two ways: the hosted MCP server (`https://mcp.evolink.ai/mcp`, browser sign-in) or the EvoLink CLI (`npm install -g @evolinkai/cli`). [INSTALL_FOR_AGENTS.md](INSTALL_FOR_AGENTS.md) has the steps, and https://evolink.ai/mcp has a guide for each client.

## Skills

| Skill | Use it for |
|---|---|
| [evolink](skills/evolink/SKILL.md) | Generate or edit images, video, music and speech; find the right EvoLink model; quotes, tasks and results. |
| [evolink-web-game-assets](skills/evolink-web-game-assets/SKILL.md) | Transparent sprites, icon and UI sets, layered SVG, textures and upscales for websites, games and apps. |
| [evolink-ad-rebuild](skills/evolink-ad-rebuild/SKILL.md) | Remake a reference ad's structure and hook with your own product and creator. |
| [evolink-ad-refresh](skills/evolink-ad-refresh/SKILL.md) | New opening hooks, and an optional end card, for an ad you own. |
| [evolink-nano-banana-3](skills/evolink-nano-banana-3/SKILL.md) | Nano Banana 3: 8K output, 8K upscaling and layered, editable SVG. |

Paid runs are charged to your EvoLink account at EvoLink's prices. Finding models, quotes and task checks are free.

## For your project's AGENTS.md

```text
Use EvoLink (MCP or CLI) for image, video, music and speech generation; check the live catalog and quote before any paid run.
```

## Update

```sh
npx -y skills update -g -y
```

A skill that is already loaded in a conversation changes only in a new session.

## Replacing an older EvoLink skill

If you installed the older `evolink-mcp` skill from the plugin repository, or the EvoLink CLI installed a skill named `evolink-cli` for your assistant, remove them after installing these, so only one EvoLink skill answers:

```sh
npx -y skills remove evolink-mcp evolink-cli -g -y
```

If you use the EvoLink plugin for Claude Code, Codex, Cursor or Gemini CLI, it brings its own EvoLink skills, so you do not need to install these separately.

## Privacy

These skills are instructions only: no scripts that call a network, no tracking headers and no telemetry of their own. The skills CLI sends an anonymous install count to skills.sh when you install from GitHub; set `DISABLE_TELEMETRY=1` to turn it off. What the EvoLink MCP server and CLI send is listed in [network-and-privacy.md](skills/evolink/references/network-and-privacy.md).

## Links

- Documentation: https://evolink.ai/docs/en/mcp/overview
- EvoLink MCP plugin for Claude Code, Codex, Cursor and Gemini CLI: https://github.com/Evolink-AI/mcp-plugin
- EvoLink CLI: https://github.com/Evolink-AI/evolink-cli
- Support: support@evolink.ai

## License

[Apache-2.0](LICENSE)
