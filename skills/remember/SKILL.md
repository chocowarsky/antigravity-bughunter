---
name: remember
description: "Append an optional manual note to a target rollup in the opt-in autopilot memory ledger. Usage: /remember"
sources: bughunter-command
---

# /remember

> **Capture is opt-in.** During an engine/autopilot run started with `--use-memory`,
> every confirmed finding is written to the ledger
> (`~/.gemini/config/bughunter/memory/findings.jsonl`) with no action from you. **A default
> run (no `--use-memory`) persists nothing target-identifying across engagements** —
> that is the data-isolation default. `/remember` is only for adding an **optional
> manual note** — a technique detail or follow-up idea — that automatic capture would
> not include.

## Usage

```
/remember   # then describe the note; it is appended to the target's rollup
```

## What It Is Not

This is no longer the primary way findings enter memory — the engine captures those
deterministically. Use it sparingly for human context.
