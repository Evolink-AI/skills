# Connecting EvoLink

EvoLink works through the hosted EvoLink MCP server or the EvoLink CLI. Both sign in to the user's EvoLink account in the browser; neither needs an API key. Never ask the user for an API key, token or password, and never ask them to paste one into the chat.

## EvoLink MCP (hosted, browser sign-in)

Server: `https://mcp.evolink.ai/mcp` (Streamable HTTP). Add it once; the user then signs in and approves the connection in the browser.

- Claude Code: run `claude mcp add --transport http --scope user evolink https://mcp.evolink.ai/mcp`. Signing in needs the user: in Claude Code they type `/mcp`, choose `evolink` and select **Authenticate**, or run `claude mcp login evolink` in their own terminal. It needs a real terminal, so do not run it for them.
- Codex: run `codex mcp add evolink --url https://mcp.evolink.ai/mcp`. It opens the browser sign-in; if no browser opens, the user runs `codex mcp login evolink`.
- Cursor: add `"evolink": {"url": "https://mcp.evolink.ai/mcp"}` under `mcpServers` in `~/.cursor/mcp.json`. The user then clicks **Connect** next to `evolink` in Cursor's MCP settings.
- Gemini CLI: run `gemini extensions install https://github.com/Evolink-AI/mcp-plugin`, then `/mcp auth evolink` if Gemini CLI asks for sign-in.
- Other clients: see https://evolink.ai/mcp

A newly added MCP server often appears only in a new session or after a reload. After the user signs in, check the connection with free calls: `check_balance`, then `search_models`.

## EvoLink CLI (terminal)

Needs Node.js 22 or later and npm.

1. Check: `evolink --version` (in PowerShell, `Get-Command evolink -ErrorAction SilentlyContinue`). A missing command on first use is a normal setup result, not a service failure.
2. Install only when the user agrees: `npm install -g @evolinkai/cli`, then run `evolink --version` again. If an install was already reported successful, check PATH and the active Node.js and npm before reinstalling. Do not hide a failed install, an unsupported Node.js version or a denied install.
3. Sign in: the user runs `evolink auth login` and approves in the browser. If no browser opens, show the printed link. Keep the login process running until it finishes (supported versions accept `--timeout SECONDS`, 30 to 900). After a timeout or an interruption, start a new login and use its new link. A browser approval page alone does not prove the connection.
4. Check for free: `evolink balance --json`, then `evolink models search --limit 1 --json`.

`evolink auth status` works offline. It reports the saved login and when the short-lived access token expires; the CLI renews that token by itself, so an elapsed time there is not a reason to sign in again. Sign in again only on `authenticated: false`, `login_required` or `login_expired`. For a network error with a saved login, retry the failed free check instead of signing in again.

The CLI keeps the login in the operating system's credential store. Do not create a plaintext token file, read other applications' tokens or pass a key on the command line. On Linux, login and later commands need the same unlocked Secret Service session; over SSH, opening the link on another computer needs the loopback callback port forwarded.

When the CLI reports that a newer version is available, tell the user; the notice is not a command failure. Upgrade with `npm install -g @evolinkai/cli@latest` once they agree and no quote, task or download is in progress. `EVOLINK_CLI_UPDATE_CHECK=0` turns the check off; change it only when the user asks.

## Keeping these skills current

These skills are installed with the open-source skills CLI (`npx -y skills add Evolink-AI/skills -g -y`); `evolink setup` and `evolink skills install` are not needed for them. Update them with `npx -y skills update -g -y`. A skill that is already loaded in a conversation changes only in a new session.
