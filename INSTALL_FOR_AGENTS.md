# Set up EvoLink (for AI agents)

These steps are for an AI agent setting up EvoLink for its user. Run the commands yourself when your host allows it, and stop where the user has to act. Never ask the user for an API key, token or password, and never ask them to paste one into the chat.

## 1. See what is already there

- If tools such as `search_models` and `estimate_cost` are available, the EvoLink MCP server is connected: go to step 3.
- If you can run shell commands, run `evolink --version`. If it prints a version, the EvoLink CLI is installed: check the sign-in with `evolink balance --json`; if that reports `login_required`, do step 2b's sign-in, otherwise go to step 3.

## 2. Connect EvoLink (one way is enough)

### 2a. EvoLink MCP (hosted, browser sign-in)

Server: `https://mcp.evolink.ai/mcp`

- Claude Code: run `claude mcp add --transport http --scope user evolink https://mcp.evolink.ai/mcp`. Then ask the user to type `/mcp` in Claude Code, choose `evolink` and select **Authenticate**. Do not run `claude mcp login` yourself: it needs a real terminal.
- Codex: run `codex mcp add evolink --url https://mcp.evolink.ai/mcp`. It opens the browser sign-in; if no browser opens, ask the user to run `codex mcp login evolink`.
- Cursor: add `"evolink": {"url": "https://mcp.evolink.ai/mcp"}` under `mcpServers` in `~/.cursor/mcp.json`, then ask the user to click **Connect** next to `evolink` in Cursor's MCP settings.
- Gemini CLI: run `gemini extensions install https://github.com/Evolink-AI/mcp-plugin`, then ask the user to run `/mcp auth evolink` if Gemini CLI asks for sign-in.
- Other clients: https://evolink.ai/mcp

A newly added MCP server often appears only in a new session; tell the user if they need to restart or reload.

### 2b. EvoLink CLI (terminal)

1. It needs Node.js 22 or later. With the user's agreement, install it: `npm install -g @evolinkai/cli`
2. Ask the user to run `evolink auth login` and approve in the browser. If no browser opens, show them the printed link.

## 3. Install the skills

```sh
npx -y skills add Evolink-AI/skills -g -y
```

The open-source skills CLI sends an anonymous install count to skills.sh. If the user prefers not, run the same command with `DISABLE_TELEMETRY=1` in front of it. New skills often load only in a new session.

## 4. Check, for free

- MCP: call `check_balance`, then `search_models` with a simple query.
- CLI: `evolink balance --json`, then `evolink models search --limit 1 --json`.

Do not generate anything during setup.

## 5. Tell the user

Say that EvoLink is ready, and give two or three example requests, such as "Make a 5-second video of waves at sunset", "Create a transparent PNG icon of a rocket" or "Turn this paragraph into a voiceover". Mention that generation is paid from their EvoLink account and that you will quote each paid run before it starts. Do not explain the internals.
