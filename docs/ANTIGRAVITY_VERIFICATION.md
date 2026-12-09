# Antigravity Native Verification & Audit Proof

Reproducible verification receipt for [`chocowarsky/antigravity-bughunter`](https://github.com/chocowarsky/antigravity-bughunter), proving upstream parity, native Antigravity plugin/agent/rule/MCP integration, CLI runners (`cbh` / `hunt`), and end-to-end 6-phase security workflow execution.

---

## Audit Findings & Fixes Applied

| Component | Pre-Audit Gap | Fix & Verification |
|---|---|---|
| `/recon` slash command | Upstream `commands/recon.md` was dropped in commit `6eb0034` without committing `skills/recon/SKILL.md` because unanchored `recon/` in `.gitignore` silently hid `skills/recon/`, leaving 99 skills / 15 commands on disk and causing **38 errors** in `check_doc_counts.py` plus stale `gen_skill_index.py` / `gen_skill_catalog.py` checks | Anchored `.gitignore` to `/recon/` and restored [`skills/recon/SKILL.md`](../skills/recon/SKILL.md) (`sources: bughunter-command`) matching the manifest/index spec (`100` skills, `58` `hunt-*`, `16` slash commands); all doc count, index, catalog, and skill-map checks pass with `0` errors |
| `install-smoke.yml` CI | Still tested pre-fork default (`~/.claude/skills`) instead of default native Antigravity (`~/.gemini/config/plugins/bughunter/`) and omitted `-NoCbh` / `-Uninstall` smoke paths on Windows | Rewrote [`.github/workflows/install-smoke.yml`](../.github/workflows/install-smoke.yml) to exercise default native Antigravity install/uninstall AND multi-harness (`--claude`, `--agents`, `--burp-mcp`, `--hackerone-mcp`) on Ubuntu and Windows |
| `doc-count-check.yml` CI | Ignored changes to `plugin.json`, `assets/banner-v2.svg`, `docs/_config.yml`, `docs/index.md`, `docs/multi-harness.md`, and `docs/_layouts/home.html` | Added all checked files to `pull_request.paths` and `push.paths` in [`.github/workflows/doc-count-check.yml`](../.github/workflows/doc-count-check.yml) |
| Windows installer (`install.ps1` / `hunt.ps1`) | `-BurpMcp` skipped Antigravity when `-AntiGravity` wasn't passed; `install.ps1` didn't check `$LASTEXITCODE` on `agy plugin install` / `uv` / `pip` (printing success when an active IDE lock blocked directory rename); `hunt.ps1` left `$LASTEXITCODE` unset after success | Fixed `-BurpMcp` target wiring (`$DO_ANTIGRAVITY -or $DO_MCP`), checked `$LASTEXITCODE` with safe in-place sync fallback in [`scripts/install.ps1`](../scripts/install.ps1), and reset `$global:LASTEXITCODE = 0` on success in [`scripts/hunt.ps1`](../scripts/hunt.ps1) |
| POSIX installer (`install.sh`) | `pip install --user --editable` aborted under `set -e` on PEP 668 (`externally-managed-environment`) hosts without `uv` | Added non-fatal fallback message matching `uv` absence in [`scripts/install.sh`](../scripts/install.sh) |
| Antigravity prose & tool names | `skills/redteam-mindset/SKILL.md` referenced `AskUserQuestion`; `USAGE.md`, `INSTALL.md`, `docs/cbh-cli.md`, `docs/multi-harness.md` still had residual Claude Code runtime phrasing | Updated `ask_question`, Antigravity walkthrough steps, and `antigravity-bughunter` paths |
| Python 3.14 cleanliness | `DeprecationWarning` (`re.split(..., maxsplit=1)`) in `engine/scope.py` and `ResourceWarning` unclosed file handles in `engine/` / `eval/` / `scripts/` / `tests/` | Converted to `maxsplit=1` and `with open(...)` context managers |

---

## Local Live Verification Receipt (Windows 11 + Python 3.14.6 + `agy`)

Reproduce locally:

```powershell
pwsh ./scripts/verify-antigravity.ps1 -ValidateInstalled -H1Online -LiveAgy
```

Or cross-platform (Linux / macOS / Windows CI mode):

```bash
python3 tests/antigravity/verify_e2e.py
```

Observed results from `pwsh ./scripts/verify-antigravity.ps1 -ValidateInstalled -H1Online -LiveAgy`:

- **Engine unit suite (`unittest discover -s engine`)**: `198` tests passed (`OK`).
- **Regression suite (`unittest discover -s tests`)**: `159` tests passed (`OK`, `1` POSIX-only symlink test skipped on Windows).
- **Research report pipeline (`research/reports/test_pipeline.py`, `test_citation_identity.py`)**: passed (`OK`).
- **Native Antigravity plugin & strict validation (`agy plugin validate --strict`, `agy agents`)**:
  - `100` skills (`58` `hunt-*`, `16` slash commands including `/recon` and `/recon-diff`)
  - `3` agents (`bughunter` mainAgent + `hunt-worker`, `triage-validator` subagents)
  - `1` rule (`rules/bughunter-safety.md`)
  - `1` bundled MCP server (`bughunter_hackerone`)
  - Strict validation passed on both repo `plugin.json` and installed `~/.gemini/config/plugins/bughunter/plugin.json`.
- **HackerOne MCP (`mcp/hackerone/server.py`) real stdio JSON-RPC**:
  - Keyless `initialize` (`2025-06-18`) + `tools/list` exposed exact 4 public tools (`search_disclosed_reports`, `get_program`, `get_program_scope`, `get_report`).
  - `BUGHUNTER_PLUGIN_DATA/hackerone.env` exposed all 7 tools (`+ list_my_programs`, `get_my_program`, `list_my_reports`).
  - Loopback GraphQL server verified cursor pagination for `get_program_scope` (`in_scope: 1`, `out_of_scope: 1` tail deny preserved).
  - Live online HackerOne GraphQL (`--h1-online`) returned `370` matches for `search_disclosed_reports(query="ssrf", limit=1)` (`https://hackerone.com/reports/1057531`) and `1048` resolved reports for `get_program(program="security")`; live IDE `call_mcp_tool(bughunter_hackerone)` confirmed identically inside Antigravity.
- **6-Phase Security Workflow against Real Loopback HTTP Target (`127.0.0.1` + OOS `localhost` decoy)**:
  - **Scope (`/scope`)**: `cbh scope import --json` failed closed on path-limited assets (`## Needs manual review`); `engine/scope.py` admitted `127.0.0.1`, rejected `localhost` & inline-comment CIDRs.
  - **Recon (`/recon`)**: `engine/recon.py` found `3` platform items + `1` OpenAPI endpoint on `127.0.0.1`, blocked OIDC `token_endpoint` and OpenAPI `@localhost:<port>` off-scope traps (`oos_decoy_hits: 0`).
  - **Surface & Regression Diff (`/surface`, `/recon-diff`)**: `cbh surface` ranked P1/P2 endpoints; `cbh diff` across Snapshot 1 (`403`) and Snapshot 2 (`200`) wrote `REGRESSION.md` flagging the `403 -> 200` status flip.
  - **Classify, Triage & Report (`cbh classify`, `/triage`, `/report`)**: `cbh classify` matched `hunt-idor` + `hunt-ssrf`; `cbh triage` passed valid findings and killed missing-header findings; `cbh report` generated both HackerOne and Bugcrowd drafts.
  - **Engine & Eval**: `engine/engine.py --mock --hunt` produced `arsenal.md` + `report.md`; `eval/test_harness.py` started loopback `eval/fp_app.py` and verified oracle + all trap routes; `hunt.ps1` / `hunt.sh` ingested `manifest.json` and blocked `../evil` traversal.
- **Live Antigravity Headless CLI (`--live-agy`)**:
  - `agy --agent bughunter -p ... --output-format json` returned `"status": "SUCCESS"`, `num_turns: 1`, `duration_seconds: 8.69`.

---

## Explicit Verification Boundaries

1. **No external unauthorized targets probed**: Active HTTP recon, redirect/diff verification, and FP-trap checks run exclusively against local loopback (`127.0.0.1` / `localhost`) test servers; public network calls during `--h1-online` only query HackerOne's read-only public GraphQL/Hacktivity endpoints.
2. **Eval benchmark & commercial Burp runtime**: Full Docker OWASP Juice Shop, PortSwigger Academy solves (`eval/run_eval*.py`), and commercial Burp Pro MCP (`127.0.0.1:9876`) require external commercial/container runtimes outside CI and are verified at the harness/envelope/wire layer (`eval/test_harness.py`, `engine/test_agent.py`, `tests/test_eval_agent_failures.py`, live `agy` envelope test).
3. **Logged-in HackerOne Hacker API**: Keyless 4-tool public paths are tested live; the 3 authenticated Hacker API tools (`list_my_programs`, `get_my_program`, `list_my_reports`) are verified at stdio tool-registration and schema level via `BUGHUNTER_PLUGIN_DATA/hackerone.env` without committing live personal API tokens.

---

- Also fixed `scripts/install.sh` (`NO_SHELL` shellcheck SC2034) and re-verified on `ubuntu-latest` + `windows-latest`.

## GitHub Actions CI Receipts

| Workflow | Scope & Jobs | Commit Tested | Run ID | Duration | Result |
|---|---|---|---|---|---|
| [`antigravity-plugin.yml`](../.github/workflows/antigravity-plugin.yml) | Antigravity E2E (`ubuntu-latest` `15s`, `windows-latest` `27s`): `verify_e2e.py` + `engine` + `tests` + `research` suites | `a42dfd1` | [`48359782227`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359782227) | `30s` | `success` |
| [`install-smoke.yml`](../.github/workflows/install-smoke.yml) | `shellcheck` + `bash -n`, temp-`HOME` Linux default Antigravity & multi-harness install/uninstall (`11s`), Windows PowerShell AST + default & multi-harness smoke (`15s`) | `a42dfd1` | [`48359782231`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359782231) | `19s` | `success` |
| [`leak-guard.yml`](../.github/workflows/leak-guard.yml) | Repo-wide client/engagement identifier scan (`493+` files) + fail-closed self-test | `a42dfd1` | [`48359782544`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359782544) | `9s` | `success` |
| [`doc-count-check.yml`](../.github/workflows/doc-count-check.yml) | 38 doc count assertions + 2 structural sums (`100` skills, `58` `hunt-*`, `16` commands) | `46c4038` | [`48359236152`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359236152) | `10s` | `success` |
| [`skill-lint.yml`](../.github/workflows/skill-lint.yml) | 100-skill lint + `skill_map.py` + `gen_skill_index.py --check` + `gen_skill_catalog.py --check` | `46c4038` | [`48359235837`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359235837) | `10s` | `success` |
| [`runtime-tests.yml`](../.github/workflows/runtime-tests.yml) | Python `3.9` & `3.12` deterministic engine self-tests + mock orchestration + `engine` & `tests` unittests | `46c4038` | [`48359235518`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359235518) | `23s` | `success` |
| [`eval-harness.yml`](../.github/workflows/eval-harness.yml) | `py_compile eval/*.py`, `oracle_portswigger.py`, live `fp_app.py` harness sanity | `46c4038` | [`48359235409`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359235409) | `11s` | `success` |
| [`research-tools.yml`](../.github/workflows/research-tools.yml) | Report harvest pipeline `test_pipeline.py` & `test_citation_identity.py` | `46c4038` | [`48359321391`](https://github.com/chocowarsky/antigravity-bughunter/actions/runs/48359321391) | `13s` | `success` |
