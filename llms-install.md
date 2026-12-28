# Install Best MCP

Best MCP is a remote MCP server (Streamable HTTP). Nothing to install or build, no API key, no account. Do not run any command or proxy package.

## Cline

Add this entry to `mcpServers` in the Cline MCP settings file (`cline_mcp_settings.json`), keeping the other servers:

```json
{
  "mcpServers": {
    "bestmcp": {
      "type": "streamableHttp",
      "url": "https://bestmcp.it/mcp"
    }
  }
}
```

## Verify

Call `search_servers` with `{"query": "postgres"}`. `get_server` takes a result URL and returns a summary with the link to the listing page, where the install command and endpoint are.

Limits: 5 tool calls per minute and 50 per day per IP.
