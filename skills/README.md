[← Back to Root Repository](../README.md) | [CLI Manual](../docs/cli_manual.md) | [MCP Manual](../docs/mcp_manual.md) | [Provider Plugins](../docs/provider_plugins.md)

# Agent Skills (`skills/`)

Reusable agent skills for working with and contributing to `stock-fetcher` (Python SDK, Typer CLI, MCP v2 stdio server, provider plugins, and repository verification).

## Available Skills

| Skill | Purpose |
| :--- | :--- |
| [stock-fetcher-sdk](stock-fetcher-sdk/SKILL.md) | Use the Python SDK (`ClientFactory`, `StockImage` license/attribution fields, caching, cursor pagination, credential-scoped rate limiting, keyless web fallbacks) |
| [stock-fetcher-cli](stock-fetcher-cli/SKILL.md) | Run `stock-fetcher` CLI commands (`search`, `find`, `download`, `--include-license`, key precedence, download safety) |
| [stock-fetcher-mcp](stock-fetcher-mcp/SKILL.md) | Configure, run, and verify the MCP v2 (`MCPServer`) stdio server and structured JSON `search_images` tool |
| [stock-fetcher-provider-plugin](stock-fetcher-provider-plugin/SKILL.md) | Build, register, and test custom `ProviderClient` / `HTTPProviderClient` plugins |
| [stock-fetcher-dev-and-release](stock-fetcher-dev-and-release/SKILL.md) | Run `make check`, offline VCR `unittest` suites, `pre-commit`, Bruno checks, and Release Please conventions |

## Using These Skills

- **Workspace discovery**: Copy any skill folder into `.agents/skills/` (project-scoped) or `~/.gemini/config/skills/` (machine-local).
- **Skills CLI**: `npx skills add AtaCanYmc/stock-fetcher`

## Agent & Marketplace Configs

| Platform | Files |
| :--- | :--- |
| **Claude Code** | [`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json), [`.claude-plugin/plugin.json`](../.claude-plugin/plugin.json), [`.mcp.json`](../.mcp.json) |
| **Google Antigravity** | [`plugin.json`](../plugin.json), [`mcp_config.json`](../mcp_config.json), [`.agents/skills.json`](../.agents/skills.json) |
| **ChatGPT / Codex** | [`.agents/plugins/marketplace.json`](../.agents/plugins/marketplace.json), [`.codex-plugin/plugin.json`](../.codex-plugin/plugin.json), [`.mcp.json`](../.mcp.json) |
