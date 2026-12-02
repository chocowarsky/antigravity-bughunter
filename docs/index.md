---
title: Home
layout: home
nav_order: 1
description: An Antigravity-native skill bundle (100 skills) for bug hunting and external red-team operations.
permalink: /
---

<!-- The landing page is rendered by docs/_layouts/home.html (bespoke hero).
     The content below is a no-JS / crawler fallback only. -->

# antigravity-bughunter (`bughunter`)
{: .fs-9 }

An Antigravity-native bug-hunting plugin and [Agent Skills](https://github.com/chocowarsky/antigravity-bughunter)
bundle (ported from `elementalsouls/Claude-BugHunter`) — it knows the techniques,
the chain templates, the VRT mappings, the platform CVE chains, and the hygiene,
and it stays in scope.
{: .fs-6 .fw-300 }

[Get started](#quickstart){: .btn .btn-primary .mr-2 }
[Browse the skill catalog](./skills.html){: .btn }
[View on GitHub](https://github.com/chocowarsky/antigravity-bughunter){: .btn }

---

## What you get

- **100 skills** across recon, 58 web-app vuln-class + framework skills, 15 slash-command
  workflow skills (16 commands total), enterprise platform attack, red-team tradecraft,
  and reporting — all **auto-loading by topic**.
- **681 disclosed-report patterns** curated from public HackerOne reports — 608 now individually cited & auditable.
- **Enterprise attack matrices** — M365/Entra, Okta, SharePoint, vCenter, SSL-VPN,
  Android APK, supply-chain — with current 2024–2026 CVE chains.
- **Reporting + validation** — 7-Question Gate, VRT mapping, evidence hygiene,
  and a client-facing red-team deliverable format.
- **Native agents (`bughunter`, `hunt-worker`, `triage-validator`), HackerOne MCP, Burp MCP support, `cbh`, and `hunt`.**

## Quickstart

```bash
# macOS / Linux — install native Antigravity plugin + cbh + hunt CLI
git clone https://github.com/chocowarsky/antigravity-bughunter.git
cd antigravity-bughunter
bash scripts/install.sh
```

```powershell
# Windows (PowerShell)
git clone https://github.com/chocowarsky/antigravity-bughunter.git
cd antigravity-bughunter
pwsh ./scripts/install.ps1
```

Then open Antigravity and describe what you're testing in plain English —
the relevant skill loads automatically:

```
> I'm testing acme.com, an in-scope HackerOne target. Start recon and
  rank the attack surface.
```

See the full [Installation guide](https://github.com/elementalsouls/Claude-BugHunter/blob/main/INSTALL.md)
and [Usage guide](https://github.com/elementalsouls/Claude-BugHunter/blob/main/USAGE.md).

## Stay in scope

This bundle is for assets you **own** or are **authorized to assess** (in-scope
bug-bounty programs, signed-RoE pentests, CTFs, your own lab). It ships
validation gates that auto-trigger on ambiguity. See the
[Security policy](https://github.com/elementalsouls/Claude-BugHunter/blob/main/SECURITY.md).

---

## Sponsored by

[ApiSmart](https://www.apismart.ai/) unifies leading LLM, image, and video models
through one OpenAI-compatible API. Use one key to switch models, simplify billing,
and improve reliability with automatic failover.
