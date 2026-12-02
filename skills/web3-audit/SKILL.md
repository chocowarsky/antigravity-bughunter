---
name: web3-audit
description: "Smart contract security audit across 10 DeFi bug classes (accounting, access control, incomplete paths, off-by-one, oracle, ERC4626, reentrancy, flash loan, signature replay, proxy) with Foundry PoC. Usage: /web3-audit <contract>"
sources: public_research, community, bughunter-command
---

# WEB3 SMART CONTRACT AUDIT

10 bug classes. Pre-dive kill signals. Foundry PoC template. Real paid examples.

---

## Usage (`/web3-audit`)

```text
/web3-audit VulnerableContract.sol
/web3-audit https://github.com/protocol/contracts
/web3-audit [paste contract code]
```

Quick checklist (for rapid command-driven sweeps, see [references/command-workflow.md](references/command-workflow.md)):
1. Run **Pre-Dive Kill Signals** below before reading code (skip if score < 6/10 or max payout < $10K).
2. Walk the 10 bug classes: accounting desync -> access control -> incomplete code paths -> off-by-one -> oracle manipulation -> ERC4626 -> reentrancy -> flash loan -> signature replay -> proxy/upgrade.
3. Validate with the 5-question Foundry gate and produce a single `forge test --match-test test_exploit -vvvv` PoC.

## Reference Modules (Load on Demand via `read_file`)

| Module | Contents | Link |
|---|---|---|
| Command Quick Workflow | `/web3-audit` fast grep commands per step + 5-point Foundry confirmation gate + starter PoC | [command-workflow.md](references/command-workflow.md) |
| 10 Bug Classes Deep Checklist | Full Solidity/Rust patterns, real Immunefi paid examples, and grep recipes for classes 1–10 | [bug-classes-checklist.md](references/bug-classes-checklist.md) |
| Foundry PoC & Operator Notes | Full Foundry test harness, cheatcodes, Related Skills & Chains, and 2026 EIP-1153/7702/4337 notes | [foundry-and-operator-notes.md](references/foundry-and-operator-notes.md) |

## PRE-DIVE KILL SIGNALS (check BEFORE any code review)

> ZKsync lesson: $322M TVL + OZ audit + 750K LOC + 5 sessions = 0 findings. Large well-audited bridges are extremely hard.

1. **TVL < $500K** → max payout capped too low for effort
2. **2+ top-tier audits** (Halborn, ToB, Cyfrin, OpenZeppelin) on simple protocol → bugs already found
3. **Protocol < 500 lines, single A→B→C flow** → minimal attack surface
4. **Formula**: `max_realistic_payout = min(10% × TVL, program_cap)` — if < $10K, skip

**Soft kill:** OZ/ToB/Cyfrin audit on current version + codebase > 500K LOC → expect 40+ hours for maybe 1 finding. Only proceed if bounty floor > $50K AND you have protocol-specific expertise.

**Target scoring (go if >= 6/10):**
- TVL > $10M: +2
- Immunefi program with Critical >= $50K: +2
- No top-tier audit on current version: +2
- < 30 days since deploy: +1
- Protocol you've hunted before: +1
- Source code + natspec comments: +1
- Upgradeable proxies: +1

---

## THE ONE RULE

> "Read ALL sibling functions. If `vote()` has a modifier, check `poke()`, `reset()`, `harvest()`. The missing modifier on the sibling IS the bug."

This single rule explains 19% of all Critical findings.

---
