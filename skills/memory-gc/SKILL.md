---
name: memory-gc
description: "Inspect, rotate, or purge backups in the autopilot ledger (~/.gemini/config/bughunter/memory/). Usage: /memory-gc [--rotate|--purge-backups]"
sources: bughunter-command
---

# /memory-gc

Garbage-collect the autopilot ledger (`~/.gemini/config/bughunter/memory/`). Reports current sizes, rotates oversized files past a configurable cap, or purges old backups.

## Usage

```
/memory-gc                       # report only
/memory-gc --rotate              # rotate files above 10 MB (default cap)
/memory-gc --rotate --max-mb 5   # custom cap
/memory-gc --purge-backups       # delete all .1/.2/.3 backups
/memory-gc --dir <path>          # scan a non-default ledger dir
```

## Implementation

The agent shells out to, from the repo root:

```bash
python3 "${PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bughunter}/engine/memory.py" --gc [--rotate] [--purge-backups] [--dir PATH] [--max-mb N]
```

## Defaults

- **Rotation cap:** 10 MB per file · **Backups kept:** 3 (`<file>.1` newest → `<file>.3` oldest)
- **Scope:** every `*.jsonl` under the ledger dir (`findings.jsonl`, `negatives.jsonl`)

Rotation also fires automatically on append inside the ledger writer, so files stay bounded without any session-end hook.

> **Note:** When running inside the repository checkout, `engine/` paths resolve relative to repo root as well.
