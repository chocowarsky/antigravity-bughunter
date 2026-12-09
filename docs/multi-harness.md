---
title: Multi-harness install
nav_order: 3
description: Run the BugHunter skills natively on Antigravity plus Claude Code, OpenCode, Codex, and Hermes Agent.
---

# Multi-harness install

The 100 skills are plain **Agent Skills** (`SKILL.md` = `name` + `description` frontmatter + Markdown, under 24 KB bodies). That format is an open standard, so in addition to running as a **native Antigravity plugin** (`bughunter` in `~/.gemini/config/plugins/bughunter/` with agents, rules, and HackerOne MCP), the skills also run on **Claude Code**, **OpenCode**, **OpenAI Codex CLI**, and **Hermes Agent**.

> **What ports everywhere vs. native-only.** All **100 skills** (payloads, methodology, bypass tables, disclosed-report patterns, and the 15 slash-command workflows) copy cleanly to flat skill folders (`--all`). Native subagent definitions (`agents/*.md`), `rules/bughunter-safety.md`, and bundled plugin MCP wiring (`plugin.json` + `mcp_config.json`) run on **Antigravity** (default install). Both **Burp MCP** and **HackerOne MCP** wire into OpenCode, Codex, Hermes, and Antigravity via `scripts/setup_harness_mcp.py`.

## Compatibility matrix

| Harness | Reads `SKILL.md`? | Skill path it loads | MCP (Burp + HackerOne) | Slash commands |
|---|---|---|---|---|
| **Antigravity** (primary) | ✅ native plugin | `~/.gemini/config/plugins/bughunter/` | ✅ bundled + `mcp_config.json` | ✅ (`SKILL.md` workflows, `/recon-diff`) |
| **Claude Code** | ✅ native | `~/.claude/skills/` (`--claude`) | ✅ `~/.claude.json` | ✅ |
| **OpenCode** | ✅ native | reads `~/.claude/skills/` **and** `~/.agents/skills/` | ✅ `opencode.json` | ✅ own format |
| **Codex CLI** | ✅ native | `~/.agents/skills/` (does *not* read `~/.claude/`) | ✅ `~/.codex/config.toml` | ✅ own format |
| **Hermes Agent** | ✅ (agentskills.io) | `~/.hermes/skills/` | ✅ | ✅ own format |

**Key:** `~/.gemini/config/plugins/bughunter/` is the primary native Antigravity install (`scripts/install.sh` default). Adding `--all` also populates `~/.claude/skills/`, `~/.agents/skills/`, and `~/.hermes/skills/` for detected harnesses. Required frontmatter (`name` lowercase-hyphen ≤64, `description` ≤1024, body ≤24 KB) is enforced by `scripts/lint_skills.py`.

## Install

One command installs the Antigravity plugin and detects/copies to any sibling harnesses present:

```bash
# macOS / Linux
git clone https://github.com/chocowarsky/antigravity-bughunter.git
cd antigravity-bughunter
bash scripts/install.sh --all          # Antigravity plugin + ~/.claude/skills + ~/.agents/skills + ~/.hermes/skills where present
```

```powershell
# Windows (PowerShell)
git clone https://github.com/chocowarsky/antigravity-bughunter.git
cd antigravity-bughunter
pwsh ./scripts/install.ps1 -All
```

Pick specific harnesses instead:

```bash
# macOS / Linux
bash scripts/install.sh                 # Antigravity native plugin + cbh + hunt (default)
bash scripts/install.sh --claude        # + Claude Code (~/.claude/skills)
bash scripts/install.sh --agents        # + Codex & OpenCode (~/.agents/skills)
bash scripts/install.sh --hermes        # + Hermes Agent (~/.hermes/skills)
bash scripts/install.sh --antigravity   # + flat copy into ~/.gemini/config/skills
```

```powershell
# Windows (PowerShell)
pwsh ./scripts/install.ps1              # Antigravity native plugin + cbh + hunt (default)
pwsh ./scripts/install.ps1 -Claude      # + Claude Code
pwsh ./scripts/install.ps1 -Agents      # + Codex & OpenCode (~/.agents/skills)
pwsh ./scripts/install.ps1 -Hermes      # + Hermes Agent (~/.hermes/skills)
pwsh ./scripts/install.ps1 -AntiGravity # + flat copy into ~/.gemini/config/skills
```

- **OpenCode** already reads `~/.claude/skills/` (`--claude`), so you only need `--agents` if you also use Codex CLI. If both are populated, OpenCode logs harmless duplicate-name warnings and loads one copy — all 100 skills still work.
- **Codex is the strict parser**: `--agents` auto-truncates any description > 1024 to ≤1024 in `~/.agents/skills/` only. All shipped descriptions are already compact (≤260 chars).

## Burp MCP on other harnesses

Your Burp MCP is a stdio command, so it translates 1:1. `--burp-mcp` (`-BurpMcp`, with a harness flag) wires it automatically by translating your **existing** Claude Code Burp definition (from `~/.claude.json`) — it backs up each config first:

```bash
# macOS / Linux
bash scripts/install.sh --all --burp-mcp     # writes OpenCode, Codex, and AntiGravity MCP config; prints Hermes guidance
```

```powershell
# Windows (PowerShell)
pwsh ./scripts/install.ps1 -All -BurpMcp      # writes OpenCode, Codex, and AntiGravity MCP config; prints Hermes guidance
```

Or do it manually (replace the jar path / port with yours):

**OpenCode** — `~/.config/opencode/opencode.json`
```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "burp": {
      "type": "local",
      "command": ["java", "-jar", "~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar", "--sse-url", "http://127.0.0.1:9876"],
      "enabled": true
    }
  }
}
```

**Codex** — `~/.codex/config.toml`
```toml
[mcp_servers.burp]
command = "java"
args = ["-jar", "~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar", "--sse-url", "http://127.0.0.1:9876"]
```

**Google AntiGravity** — `~/.gemini/config/mcp_config.json`
```json
{
  "mcpServers": {
    "burp": {
      "command": "java",
      "args": ["-jar", "~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar", "--sse-url", "http://127.0.0.1:9876"]
    }
  }
}
```

**Hermes** — see the [Hermes MCP guide](https://hermes-agent.nousresearch.com/docs/guides/use-mcp-with-hermes); use the same `java -jar … --sse-url …` command.

## HackerOne MCP on other harnesses

The in-repo HackerOne MCP (`mcp/hackerone/server.py`, stdlib-only stdio) also translates 1:1. `--hackerone-mcp` wires it automatically (public tools need no key; set `HACKERONE_API_USERNAME` / `HACKERONE_API_TOKEN` before running to carry the logged-in tools into the config):

```bash
# macOS / Linux — wire both MCPs into every detected harness
bash scripts/install.sh --all --burp-mcp --hackerone-mcp
```

Or manually (replace `/path/to/antigravity-bughunter` with your clone):

**OpenCode** — `~/.config/opencode/opencode.json`
```json
{
  "mcp": {
    "hackerone": {
      "type": "local",
      "command": ["python3", "/path/to/antigravity-bughunter/mcp/hackerone/server.py"],
      "enabled": true
    }
  }
}
```

**Codex** — `~/.codex/config.toml`
```toml
[mcp_servers.hackerone]
command = "python3"
args = ["/path/to/antigravity-bughunter/mcp/hackerone/server.py"]
```

**Google AntiGravity** — `~/.gemini/config/mcp_config.json`
```json
{
  "mcpServers": {
    "hackerone": {
      "command": "python3",
      "args": ["/path/to/antigravity-bughunter/mcp/hackerone/server.py"]
    }
  }
}
```

**Hermes** — same stdio command under the `mcp_servers:` block; see the Hermes MCP guide. On Windows give the full path to `python.exe` (`python3` there is often the Store stub).

## Verify it loaded
- **OpenCode / Codex / Hermes / Google AntiGravity:** open the tool and describe a task (e.g. *"test this endpoint for SSRF"*) — the matching `hunt-*` skill should auto-load by its description, same as in Claude Code.
- **Hermes:** `hermes skills` should list the bundle from `~/.hermes/skills/`.
