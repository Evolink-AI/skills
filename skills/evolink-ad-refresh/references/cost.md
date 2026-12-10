# Ad Refresh: the quote and the charge

- A rules lookup and a quote are free. Charges go to the signed-in account.
- A higher resolution for the new hook may cost more; the estimate shows the price.
- Show the single estimate for every version and its expiry, including the quote's explanation of what happens if a hook fails. Wait for the user to say **Generate** before generating with the quoted amount (MCP `ad_refresh_generate`; CLI `evolink ad-refresh generate --quote QUOTE_ID --confirm`).
- For a funding pause, continue (MCP `ad_refresh_resume`) only after the user has resolved it. Show any replacement estimate and get approval before spending against it.
- At delivery, relay the tool's charge line and any pending amount, and show the returned failure and charge wording for each version.
