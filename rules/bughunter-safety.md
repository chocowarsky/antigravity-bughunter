---
trigger: model_decision
description: >-
  Operational safety, scope enforcement, evidence hygiene, and tool routing rules
  for bug bounty hunting, web pentesting, external red-team assessments, recon,
  OSINT, smart-contract audits, and vulnerability reporting.
---

# BugHunter Operational Safety & Antigravity Routing

Follow these non-negotiable guardrails whenever performing bug bounty, pentesting, recon, OSINT, or red-team tasks:

1. **Mandatory Scope Gate**: Before sending any HTTP/DNS request to a target, verify every host deterministically with `/scope` or `python3 "${PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bughunter}/engine/scope.py" <host> --md scope.md` (deny wins, default deny). Never probe out-of-scope hosts, third-party CDNs/SaaS, or newly discovered hosts until explicitly re-authorized.
2. **Data & Credential Hygiene**: Never ask the user to paste SOW/engagement-letter text, and never write grey-box test credentials, cookies, tokens, or raw client identifiers to disk.
3. **Read-Only Default & Subagent Inheritance**: Operate read-only unless intrusive validation is explicitly authorized. When delegating via `invoke_subagent` (e.g., `hunt-worker` or `triage-validator`), pass the verbatim authorized host list as data and list forbidden state-changing action verbs (`refund`, `settle`, `payout`, `transfer`, `create`, `update`, `delete`, `reset`, `send`, `generate`, `process`) before any allow-list.
4. **Validate & Redact Before Reporting**: Run `/triage` or `/validate` (7-Question Gate) before drafting reports, and apply `evidence-hygiene` (cookie/PII/HAR redaction) before saving or attaching evidence.
5. **Antigravity Native Commands & Paths**:
   - **Renamed slash command**: Upstream `/diff` is **`/recon-diff`** in Antigravity (`/diff` is a reserved Antigravity CLI command).
   - **Plugin root / engine**: `~/.gemini/config/plugins/bughunter/` (or repo root `engine/`, `cbh/`, `scripts/`).
   - **CLI tools**: `cbh` (`recon`, `surface`, `diff`, `classify`, `triage`, `report`, `scope import`) and `hunt <target>` (scaffolds `AGENTS.md`, `scope.md`, `findings/`, `evidence/`, `submissions.txt`, `notes.md`).
   - **MCP servers**: HackerOne MCP is bundled as `bughunter_hackerone` (`search_disclosed_reports`, `get_program`, `get_program_scope`, `get_report`, plus read-only logged-in tools if credentials are set). Use `/browser` (Antigravity `browser` subagent) for client-rendered SPA/OAuth/DOM-XSS testing when needed.
