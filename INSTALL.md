# Installation Guide

Step-by-step setup for `antigravity-bughunter` (`bughunter` native Antigravity plugin + CLI toolchain).

## Prerequisites

- **Antigravity (`agy`)** — install Antigravity + `agy` CLI
- **macOS, Linux, or Windows** — macOS/Linux use bash (`scripts/install.sh`); Windows uses native PowerShell (`scripts/install.ps1`)
- **Python 3.9+** and **`uv`** (or `pip`) — for the `cbh` CLI runner
- **Go 1.23+** *(optional)* — to build ProjectDiscovery / passive recon binaries (`subfinder`, `dnsx`, `httpx`, `katana`, `nuclei`, `gau`, `waybackurls`, `anew`, `assetfinder`, `gf`, `subzy`)

### Optional (recommended but not required)

- **Burp Suite** Professional or Community — https://portswigger.net/burp. `cbh --burp` routes traffic through Burp's proxy. Without Burp, the CLI runs in curl-only mode and everything still works.
- **Burp MCP Server** (BApp Store extension) — adds conversational hunting via Antigravity (`~/.gemini/config/mcp_config.json`). Skip if you don't have Burp Pro.
- **HackerOne API credentials** *(optional)* — public disclosed-report search and scope lookup work keyless. To access private programs and your own reports, save `HACKERONE_API_USERNAME` and `HACKERONE_API_TOKEN` in `~/.gemini/config/bughunter/hackerone.env` (see [`mcp/hackerone/README.md`](mcp/hackerone/README.md)).

### Choose your operating mode

| Mode | What you need | Best for |
|---|---|---|
| **Curl-only** | Just Python 3.9+ | Quick hunts, scripted automation, no GUI |
| **Burp proxy** (`cbh --burp`) | Add Burp Suite Pro/Community | All `cbh` traffic logged in Burp; one click to Repeater |
| **Burp MCP** (conversational) | Burp Pro + MCP extension + Antigravity MCP setup (`~/.gemini/config/mcp_config.json`) | Maximum LLM-driven workflow inside Antigravity |

All three modes are first-class supported. The skills + CLI work identically across them — you pick based on what you have installed and how you like to work.

## Step 1 — Clone this repo

```bash
# macOS / Linux
mkdir -p ~/security-research && cd ~/security-research

# Windows (PowerShell)
New-Item -ItemType Directory -Force -Path "$HOME\security-research"
cd "$HOME\security-research"

# both
git clone https://github.com/chocowarsky/antigravity-bughunter.git
cd antigravity-bughunter
```

## Step 2 — Run the installer

```bash
# macOS / Linux
bash scripts/install.sh

# Windows (PowerShell)
pwsh ./scripts/install.ps1
```

> The repo ships a `.gitattributes` that forces LF line endings on shell scripts and CRLF on PowerShell scripts where configured, so a **fresh clone installs cleanly** on every platform.

This installs natively into Antigravity:
- Native plugin (`~/.gemini/config/plugins/bughunter/`) containing all 100 skills → (85 core domain skills + 15 workflow command skills, covering all 16 slash commands), 3 native agents (`bughunter`, `hunt-worker`, `triage-validator`), `rules/bughunter-safety.md`, and the bundled HackerOne MCP server (`mcp/hackerone/server.py`)
- The `cbh` CLI via `uv tool install --force --editable . --with requests` (`~/.local/bin/cbh`)
- The `hunt` engagement scaffolder → `~/.local/bin/hunt` (macOS/Linux symlink to `scripts/hunt.sh`) or `~\.gemini\config\bughunter\scripts\hunt.ps1` (dot-sourced from PowerShell `$PROFILE` on Windows), creating per-target folders with `AGENTS.md`

### Run on other harnesses (Claude Code · OpenCode · Codex · Hermes)

```bash
# macOS / Linux
./scripts/install.sh --all          # native Antigravity plugin + flat copies to ~/.claude/skills, ~/.agents/skills, ~/.hermes/skills where present
./scripts/install.sh --claude       # also copy into ~/.claude/skills/ + hunt.sh
./scripts/install.sh --agents       # also copy to ~/.agents/skills (Codex + OpenCode)
./scripts/install.sh --hermes       # also copy to ~/.hermes/skills (Hermes)
./scripts/install.sh --all --burp-mcp   # also wire your Burp MCP into detected harnesses
```

```powershell
# Windows (PowerShell)
pwsh ./scripts/install.ps1 -All          # Codex + OpenCode + Hermes + Google AntiGravity
pwsh ./scripts/install.ps1 -Agents       # just Codex + OpenCode
pwsh ./scripts/install.ps1 -Hermes       # just Hermes
pwsh ./scripts/install.ps1 -AntiGravity  # just Google AntiGravity
pwsh ./scripts/install.ps1 -Agents -BurpMcp   # also wire your Burp MCP into those harnesses
```

Slash commands, `agents/*.md`, `rules/bughunter-safety.md`, `bughunter_hackerone` MCP, and the `/hunt` engine run natively in **Antigravity** (and legacy Claude Code setups). Other flat-skill harnesses (OpenCode, Codex, Hermes) get the 100 skills + wired MCPs. Full details and per-harness MCP snippets: [`docs/multi-harness.md`](docs/multi-harness.md).

## Step 3 — (Optional) Set up Burp MCP

**Skip this step if you don't have Burp Suite Pro.** The bundle works fine in curl-only mode (`cbh recon target.com` etc.). Set this up later when/if you adopt Burp.

In Burp Suite:
1. Go to **Extensions** → **BApp Store** → search for "MCP Server" → Install
2. Confirm the **Output** tab shows: `Started MCP server on 127.0.0.1:9876`
3. Note the path it extracted the proxy JAR to (typically `~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar`)

Wire Burp MCP into Antigravity (`~/.gemini/config/mcp_config.json`):

```bash
python3 scripts/setup_harness_mcp.py --burp --antigravity \
  --command java --arg -jar --arg ~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar \
  --arg --sse-url --arg http://127.0.0.1:9876
```

If using Claude Code alongside Antigravity: `claude mcp add burp -s user -- java -jar ~/.BurpSuite/mcp-proxy/mcp-proxy-all.jar`.

## Step 4 — (Optional) Refresh vendored skills from upstream

The bundle ships a frozen snapshot of shuvonsec's skills. To pull the latest from upstream and re-bundle:

```bash
# macOS / Linux
chmod +x scripts/install-community-skills.sh
./scripts/install-community-skills.sh

# Windows (PowerShell)
pwsh ./scripts/install-community-skills.ps1
```

This clones `shuvonsec/claude-bug-bounty` into `~/security-research/community-skills/` and runs its installer. Useful when you want fresher hunt patterns; not needed for first-time setup.

> **Windows note:** the upstream `shuvonsec/claude-bug-bounty` ships its own bash
> installer. `install-community-skills.ps1` runs it through Git-for-Windows `bash`
> if available, and skips it (with a notice) otherwise. Install Git for Windows
> (https://git-scm.com).

## Step 5 — (Optional) Set up the skill regenerator

If you want to regenerate `hunt-*` per-class skills from fresh disclosed HackerOne reports periodically:

```bash
cd ~/security-research
git clone https://github.com/shuvonsec/public-skills-builder.git
cd public-skills-builder

# Need Python 3.10+ — use Homebrew on macOS
brew install python@3.12
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt 2>/dev/null || pip install anthropic httpx pydantic requests

# Configure API keys
cp .env.example .env
# Edit .env:
#   ANTHROPIC_API_KEY=sk-ant-...
#   H1_API_KEY=your_h1_username:your_h1_token
```

> **Important**: Anthropic API and Claude Max are separate billing systems. Max gives you Claude Code access; the API is pay-per-token. You need both keys (`console.anthropic.com/billing` for the API key) to run the generator.

Run the generator:

```bash
python3 public_skills_builder.py --source h1-public --program shopify --limit 200
```

Other H1 programs with high disclosed-report counts: `gitlab`, `hackerone`, `mail-ru`, `valve`, `uber`, `twitter`. The generator outputs flat `.md` files in `skills/` — you'll need to wrap each in its own folder structure (`hunt-name/SKILL.md`) before installing to `~/.claude/skills/`.

### Known issues with public-skills-builder

| Issue | Fix |
|---|---|
| `unsupported operand type: str \| None` | Python <3.10 — install 3.12 via Homebrew |
| `Filter parameters must contain at least one program handle` | Add `--program <handle>` |
| `Could not fetch ngalongc/bug-bounty-reference` | Hardcoded `master` branch URLs — patch script to try `main` first |

## Step 6 — Smoke-test

Verify the Antigravity plugin and CLIs:

```bash
agy plugin validate --strict ~/.gemini/config/plugins/bughunter
agy plugin list
cbh --help
```

Try a hunt-class trigger test in Antigravity:

```
I have a reflected user input that's rendered into the page HTML — testing for XSS. What payloads should I try?
```

Expected: Antigravity loads `hunt-xss` and walks you through detection patterns + payloads.

Try the validation flow:

```
/triage
```

Then describe a hypothetical finding. Expected: Antigravity runs the 7-Question Gate.

Try the engagement scaffold:

```bash
hunt acme-test
ls ~/Targets/acme-test/
```

Expected: a complete folder with `AGENTS.md`, `scope.md`, `findings/`, `evidence/`, `submissions.txt`, `notes.md`, `.gitignore`.

If all three smoke tests pass, you're set up.

## Step 7 — Cleanup

Delete the test target:

```bash
# macOS / Linux
rm -rf ~/Targets/acme-test

# Windows (PowerShell)
Remove-Item -Recurse -Force "$HOME\Targets\acme-test"
```

Then go find a real program and put it to work. See [USAGE.md](USAGE.md) for the full workflow walkthrough.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `/mcp` doesn't show burp | Burp Suite not running, or extension not loaded | Re-open Burp, confirm Extensions tab shows MCP Server with "Loaded" checked |
| `hunt: command not found` (macOS/Linux) | Shell didn't pick up the `source` line | Restart your terminal, or `source ~/.zshrc` |
| `hunt` not recognized (Windows) | PowerShell didn't load the profile | Open a new PowerShell window, or `. $PROFILE`; check execution policy is `RemoteSigned` or less restrictive (`Get-ExecutionPolicy -List`) |
| Skills don't trigger as expected | Description-field keyword mismatch | Mention the bug class explicitly in your prompt (e.g., "I'm testing IDOR on this endpoint") |
| `burp - get_proxy_history_regex` returns empty | Burp's proxy history is empty for that target | Browse the target through Burp first to populate history |
| Python build errors during step 5 | Using system Python 3.9 | macOS: use Homebrew Python 3.12 (`/opt/homebrew/bin/python3.12 -m venv .venv`); Windows: use the official python.org installer or `py -3.12 -m venv .venv` |

## Uninstall

```bash
# Uninstall Antigravity native plugin directly:
agy plugin uninstall bughunter

# Or clean plugin, ~/.local/bin/hunt symlink, and any legacy harness manifest:
bash scripts/install.sh --uninstall
```

On Windows: `pwsh ./scripts/install.ps1 -Uninstall`.
