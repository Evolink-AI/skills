# Network and privacy

These skills are instructions only. They contain no scripts that call a network, add no request headers and send no telemetry of their own. Everything below is sent by the EvoLink tools the skills ask the agent to use, or by the open-source skills CLI that installs them.

## EvoLink MCP server

- The agent's MCP client sends tool calls to the hosted server at `https://mcp.evolink.ai/mcp`, with the OAuth access token from the user's browser sign-in in the `Authorization` header.
- The hosted server calls EvoLink's API for the signed-in account. The skills do not see or set the headers of that server-to-server call.

## EvoLink CLI

The CLI (`@evolinkai/cli`) calls EvoLink's API directly for the signed-in account. Requests carry:

- `Authorization`: the signed-in session's access token, sent only to EvoLink.
- `Accept`, `Content-Type` and, for uploads, `Content-Length`: standard request headers.
- `User-Agent`: the CLI's own product name and version.
- `X-Evo-Client`, `X-Evo-Client-Version` and, when known, `X-Evo-Client-Name`: which EvoLink client and which assistant made the call.
- `X-Evo-Tool`: which command or tool made the call.
- `Idempotency-Key` and `X-Evo-Run-Id`: a request ID on paid submissions and uploads, so a retried request cannot start a second task.
- `X-Evo-Upload-Id`: the upload's own request ID, so a lost upload reply can be checked later without sending the file again.
- `X-EvoLink-Workflow-Run`, `X-EvoLink-Workflow-Step` and `X-EvoLink-Source` (value `mcp_workflow`): only on calls made inside a guided workflow run, such as Ad Rebuild, so those calls can be told apart from ordinary ones.

The CLI also checks the npm registry for a newer version at most once a day; `EVOLINK_CLI_UPDATE_CHECK=0` turns that off.

## Result downloads

When the agent downloads a result for the user, it sends a truthful `User-Agent` such as `EvoLinkClient/1.0` (see references/results-and-recovery.md). It never forwards an `Authorization` header or an API key to media URLs.

## Installing these skills

The open-source skills CLI, which installs these skills, sends an anonymous install count to skills.sh when it installs from a public GitHub repository: the source repository, the skill names, the agent type, whether the install is global, the skills CLI version and whether it runs in CI. Set `DISABLE_TELEMETRY=1` or `DO_NOT_TRACK=1` to turn it off. Installing from a local folder sends nothing.
