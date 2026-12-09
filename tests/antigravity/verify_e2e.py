#!/usr/bin/env python3
"""
End-to-end Antigravity native verification suite for `antigravity-bughunter`.

Runs deterministically across Linux and Windows without probing unauthorized external
targets. Exercises real subprocesses, real loopback HTTP servers (127.0.0.1 /
localhost), real stdio JSON-RPC against mcp/hackerone/server.py, and optional live
Antigravity (`agy`) / public HackerOne GraphQL checks when explicitly enabled:

  python tests/antigravity/verify_e2e.py
  python tests/antigravity/verify_e2e.py --validate-installed --h1-online --live-agy
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "engine"))


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    input_text: str | None = None,
    timeout: int = 60,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd or REPO),
        env=env,
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"Command failed (exit={proc.returncode}): {' '.join(cmd)}\n"
            f"--- STDOUT ---\n{proc.stdout}\n--- STDERR ---\n{proc.stderr}"
        )
    return proc


def verify_bundle_integrity(validate_installed: bool) -> dict:
    plugin_json = json.loads((REPO / "plugin.json").read_text(encoding="utf-8"))
    assert plugin_json["name"] == "bughunter", plugin_json
    assert plugin_json["version"] == "2.1.0", plugin_json
    assert (REPO / plugin_json["logo"]).is_file(), "plugin logo missing"
    assert len(plugin_json.get("suggestedPrompts", [])) == 3

    mcp_cfg = json.loads((REPO / "mcp_config.json").read_text(encoding="utf-8"))
    h1_cfg = mcp_cfg["mcpServers"]["hackerone"]
    assert h1_cfg["args"] == ["${PLUGIN_ROOT}/mcp/hackerone/server.py"], h1_cfg
    assert (REPO / "mcp" / "hackerone" / "server.py").is_file()

    agents = sorted(p.stem for p in (REPO / "agents").glob("*.md"))
    assert agents == ["bughunter", "hunt-worker", "triage-validator"], agents
    assert (REPO / "rules" / "bughunter-safety.md").is_file()

    # Core repo gates (100 skills, 58 hunt-*, 16 commands, 0 errors/warnings)
    for script in (
        [sys.executable, "scripts/lint_skills.py"],
        [sys.executable, "scripts/check_doc_counts.py"],
        [sys.executable, "scripts/gen_skill_index.py", "--check"],
        [sys.executable, "scripts/gen_skill_catalog.py", "--check"],
        [sys.executable, "scripts/scan_identifiers.py"],
        [sys.executable, "engine/skill_map.py"],
    ):
        run_cmd(script)

    agy_bin = shutil.which("agy")
    agy_strict = False
    if agy_bin:
        run_cmd([agy_bin, "plugin", "validate", "--strict", str(REPO)])
        agy_strict = True
        if validate_installed:
            installed_dir = Path.home() / ".gemini" / "config" / "plugins" / "bughunter"
            installed_manifest = installed_dir / "plugin.json"
            assert installed_manifest.is_file(), f"Installed plugin missing: {installed_manifest}"
            installed_skills = sum(
                1 for d in (installed_dir / "skills").iterdir() if d.is_dir() and (d / "SKILL.md").is_file()
            )
            assert installed_skills == 100, f"Installed plugin expected 100 skills, found {installed_skills}"
            assert (installed_dir / "skills" / "recon" / "SKILL.md").is_file(), "Installed plugin missing skills/recon/SKILL.md"
            run_cmd([agy_bin, "plugin", "validate", "--strict", str(installed_manifest)])
            agents_out = run_cmd([agy_bin, "agents"]).stdout
            assert "bughunter" in agents_out, f"bughunter missing from `agy agents`: {agents_out}"
    elif validate_installed:
        raise AssertionError("--validate-installed requested but `agy` is not on PATH")

    skills_count = sum(1 for d in (REPO / "skills").iterdir() if d.is_dir() and (d / "SKILL.md").is_file())
    assert skills_count == 100, f"Expected 100 skills, found {skills_count}"
    return {
        "skills": skills_count,
        "agents": agents,
        "rules": ["bughunter-safety.md"],
        "agy_strict_validated": agy_strict,
    }


def _mcp_exchange(messages: list[dict], env: dict[str, str]) -> list[dict]:
    proc = subprocess.Popen(
        [sys.executable, str(REPO / "mcp" / "hackerone" / "server.py")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
    )
    payload = "\n".join(json.dumps(m) for m in messages) + "\n"
    out, err = proc.communicate(payload, timeout=30)
    assert proc.returncode == 0, f"MCP server exited {proc.returncode}: {err}"
    assert err == "", f"Unexpected MCP stderr: {err}"
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def verify_hackerone_mcp(h1_online: bool) -> dict:
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("HACKERONE_API_USERNAME", "HACKERONE_API_TOKEN", "BUGHUNTER_H1_ENV_FILE", "BUGHUNTER_PLUGIN_DATA")
    }
    with tempfile.TemporaryDirectory() as tmp:
        clean_env["HOME"] = tmp
        clean_env["USERPROFILE"] = tmp

        # 1. Keyless stdio handshake + 4 public tools + JSON-RPC error boundaries
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_report", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 6, "method": "no/such/method"},
        ]
        resps = {r["id"]: r for r in _mcp_exchange(msgs, clean_env)}
        assert resps[1]["result"]["protocolVersion"] == "2025-06-18"
        assert resps[1]["result"]["serverInfo"]["name"] == "hackerone"
        assert resps[2]["result"] == {}
        public_names = [t["name"] for t in resps[3]["result"]["tools"]]
        assert public_names == ["search_disclosed_reports", "get_program", "get_program_scope", "get_report"], public_names
        assert resps[4]["error"]["code"] == -32602
        assert resps[5]["result"]["isError"] is True
        assert resps[6]["error"]["code"] == -32601

        # 2. BUGHUNTER_PLUGIN_DATA hackerone.env unlocks 3 read-only logged-in tools
        env_dir = Path(tmp) / "plugin_data"
        env_dir.mkdir()
        (env_dir / "hackerone.env").write_text(
            "HACKERONE_API_USERNAME=synthetic_user\nHACKERONE_API_TOKEN=synthetic_tok\n",
            encoding="utf-8",
        )
        authed_env = {**clean_env, "BUGHUNTER_PLUGIN_DATA": str(env_dir)}
        resps_auth = {
            r["id"]: r
            for r in _mcp_exchange(
                [
                    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                ],
                authed_env,
            )
        }
        all_names = [t["name"] for t in resps_auth[2]["result"]["tools"]]
        assert len(all_names) == 7 and "list_my_programs" in all_names, all_names

    # 3. Loopback HTTP HackerOne GraphQL + paginated scope + report JSON via real HTTP server
    h1_port = free_port()

    class MockH1Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            q = body.get("query", "")
            if "CompleteHacktivityReportIndex" in q:
                resp = {
                    "data": {
                        "search": {
                            "total_count": 1,
                            "nodes": [
                                {
                                    "severity_rating": "high",
                                    "cwe": "CWE-918",
                                    "cve_ids": [],
                                    "total_awarded_amount": 500,
                                    "currency": "usd",
                                    "votes": 12,
                                    "reporter": {"username": "tester"},
                                    "team": {"handle": "synthetic"},
                                    "report": {"title": "Synthetic SSRF", "url": "https://hackerone.com/reports/826361"},
                                }
                            ],
                        }
                    }
                }
            elif "structured_scopes" in q and 'after: "cursor-1"' in q:
                resp = {
                    "data": {
                        "team": {
                            "handle": "synthetic",
                            "name": "Synthetic Corp",
                            "policy": "Only synthetic host",
                            "structured_scopes": {
                                "total_count": 2,
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "asset_type": "URL",
                                        "asset_identifier": "admin.synthetic.invalid",
                                        "eligible_for_bounty": False,
                                        "eligible_for_submission": False,
                                        "max_severity": "none",
                                        "instruction": "",
                                    }
                                ],
                            },
                        }
                    }
                }
            elif "structured_scopes" in q:
                resp = {
                    "data": {
                        "team": {
                            "handle": "synthetic",
                            "name": "Synthetic Corp",
                            "policy": "Only synthetic host",
                            "structured_scopes": {
                                "total_count": 2,
                                "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                                "nodes": [
                                    {
                                        "asset_type": "WILDCARD",
                                        "asset_identifier": "*.synthetic.invalid",
                                        "eligible_for_bounty": True,
                                        "eligible_for_submission": True,
                                        "max_severity": "critical",
                                        "instruction": "",
                                    }
                                ],
                            },
                        }
                    }
                }
            else:
                resp = {"data": {}}
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", h1_port), MockH1Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        child = (
            "import json, sys; "
            f"sys.path.insert(0, {str(REPO)!r}); "
            "import mcp.hackerone.server as srv; "
            f"srv.GRAPHQL_URL = 'http://127.0.0.1:{h1_port}/graphql'; "
            "r1 = srv.search_disclosed_reports({'query': 'ssrf', 'limit': 1}); "
            "r2 = srv.get_program_scope({'program': 'synthetic'}); "
            "print(json.dumps({'matches': r1['total_matches'], 'in': len(r2['in_scope']), 'out': len(r2['out_of_scope'])}))"
        )
        res = json.loads(run_cmd([sys.executable, "-c", child]).stdout)
        assert res == {"matches": 1, "in": 1, "out": 1}, res
    finally:
        srv.shutdown()
        srv.server_close()

    online_receipt = None
    if h1_online:
        resps_live = {
            r["id"]: r
            for r in _mcp_exchange(
                [
                    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {"name": "search_disclosed_reports", "arguments": {"query": "ssrf", "limit": 1}},
                    },
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "get_program", "arguments": {"program": "security"}},
                    },
                ],
                clean_env,
            )
        }
        r2_body = json.loads(resps_live[2]["result"]["content"][0]["text"])
        r3_body = json.loads(resps_live[3]["result"]["content"][0]["text"])
        assert r2_body["total_matches"] > 0 and len(r2_body["reports"]) == 1, r2_body
        assert r3_body["program"] == "security", r3_body
        online_receipt = {
            "total_ssrf_matches": r2_body["total_matches"],
            "sample_url": r2_body["reports"][0]["url"],
            "program_security_resolved": r3_body["resolved_reports"],
        }

    return {
        "public_tools": public_names,
        "authed_tools": all_names,
        "loopback_paginated_scope": res,
        "h1_online": online_receipt,
    }


def verify_loopback_workflow() -> dict:
    in_port = free_port()
    oos_port = free_port()
    oos_hits: list[str] = []
    admin_status = {"code": 403}

    class InScopeHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/":
                body = (
                    "<html><title>Synthetic Target</title><body>"
                    "<a href='/api/users?id=1'>users</a>"
                    "<script src='/app.js'></script>"
                    "</body></html>"
                )
                self._send(200, "text/html", body)
            elif path == "/app.js":
                js = "const ep='/api/v1/orders?id=7'; const g='/graphql';\n"
                self._send(200, "application/javascript", js)
            elif path == "/robots.txt":
                self._send(200, "text/plain", "User-agent: *\nDisallow: /admin\n")
            elif path == "/openapi.json":
                spec = {
                    "openapi": "3.0.0",
                    "paths": {
                        "/api/v1/orders": {"get": {"summary": "List orders"}},
                        f"@localhost:{oos_port}/evil": {"get": {"summary": "Off-scope trap"}},
                    },
                }
                self._send(200, "application/json", json.dumps(spec))
            elif path == "/.well-known/openid-configuration":
                oidc = {
                    "issuer": f"http://127.0.0.1:{in_port}",
                    "authorization_endpoint": f"http://127.0.0.1:{in_port}/oauth/authorize",
                    "token_endpoint": f"http://localhost:{oos_port}/oauth/token",
                }
                self._send(200, "application/json", json.dumps(oidc))
            elif path == "/admin":
                self._send(admin_status["code"], "text/plain", f"admin={admin_status['code']}")
            elif path == "/.env":
                self._send(200, "text/plain", "APP_ENV=synthetic\n")
            else:
                self._send(404, "text/plain", "not found")

        def _send(self, code: int, ctype: str, body: str):
            raw = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    class OosDecoyHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            oos_hits.append(self.path)
            self.send_response(200)
            self.end_headers()

    in_srv = http.server.ThreadingHTTPServer(("127.0.0.1", in_port), InScopeHandler)
    oos_srv = http.server.ThreadingHTTPServer(("127.0.0.1", oos_port), OosDecoyHandler)
    threading.Thread(target=in_srv.serve_forever, daemon=True).start()
    threading.Thread(target=oos_srv.serve_forever, daemon=True).start()

    cbh_env = {**os.environ, "PYTHONPATH": str(REPO) + os.pathsep + str(REPO / "engine")}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Deterministic /scope checks + `cbh scope import`
            scope_md = root / "scope.md"
            sample_h1 = {
                "program": "synthetic",
                "in_scope": [
                    {"asset_type": "IP_ADDRESS", "asset_identifier": "127.0.0.1", "eligible_for_submission": True},
                    {"asset_type": "URL", "asset_identifier": "https://app.synthetic.invalid/only-this-path/*", "eligible_for_submission": True},
                ],
                "out_of_scope": [
                    {"asset_type": "URL", "asset_identifier": "localhost", "eligible_for_submission": False},
                    {"asset_type": "CIDR", "asset_identifier": "10.9.0.0/16 # corp range", "eligible_for_submission": False},
                ],
                "policy": "Read-only verification scope.",
            }
            h1_json = root / "h1_scope.json"
            h1_json.write_text(json.dumps(sample_h1), encoding="utf-8")
            run_cmd([sys.executable, "-m", "cbh.cli", "scope", "import", "--json", str(h1_json), "-o", str(scope_md)], env=cbh_env)
            scope_text = scope_md.read_text(encoding="utf-8")
            assert "## Needs manual review" in scope_text and "only-this-path" in scope_text

            run_cmd([sys.executable, str(REPO / "engine" / "scope.py"), "127.0.0.1", "--md", str(scope_md)], env=cbh_env)
            oos_res = run_cmd([sys.executable, str(REPO / "engine" / "scope.py"), "localhost", "--md", str(scope_md)], env=cbh_env, check=False)
            assert oos_res.returncode != 0, "Expected localhost to fail scope check"

            # 2. Loopback recon + strict out-of-scope enforcement against OIDC/OpenAPI traps
            recon_script = (
                "import json, sys; "
                f"sys.path.insert(0, {str(REPO / 'engine')!r}); "
                "from scope import Scope; import recon as R; "
                f"sc = Scope(in_scope=['127.0.0.1'], out_of_scope=['localhost'], seeds=['http://127.0.0.1:{in_port}'], name='loopback'); "
                "quiet = lambda *_: None; "
                "plat = R.platform_recon(sc, log=quiet); "
                "api = R.openapi_recon(sc, log=quiet); "
                "eps, oos = R.spa_recon(sc, log=quiet); "
                "print(json.dumps({'plat': len(plat), 'api': len(api), 'eps': len(eps), 'plat_urls': [x['url'] for x in plat], 'api_urls': [x['url'] for x in api]}))"
            )
            recon_data = json.loads(run_cmd([sys.executable, "-c", recon_script], env=cbh_env).stdout)
            assert recon_data["plat"] >= 1 and recon_data["api"] >= 1, recon_data
            assert not any("localhost" in u for u in recon_data["plat_urls"] + recon_data["api_urls"]), recon_data
            assert oos_hits == [], f"Out-of-scope decoy received HTTP requests: {oos_hits}"

            # 3. `cbh surface` + `cbh diff` (403 -> 200 status flip across snapshots)
            recon_dir = root / "recon" / "synthetic.invalid"
            recon_dir.mkdir(parents=True)
            m1 = {
                "schema_version": "1.0",
                "target": "synthetic.invalid",
                "generated_at": "2026-12-01T00:00:00Z",
                "producers": ["cbh-recon/2.1.0"],
                "counts": {"subdomains": 1, "resolved": 1, "live": 1},
                "assets": [{"host": "admin.synthetic.invalid", "ips": ["127.0.0.1"], "url": "https://admin.synthetic.invalid/admin", "status": 403, "server": "nginx", "title": "Forbidden", "tech": ["nginx"]}],
                "ranked_surface": [{"priority": "P2", "host": "admin.synthetic.invalid", "url": "https://admin.synthetic.invalid/admin", "bug_classes": ["hunt-auth-bypass"], "rationale": "admin path"}],
                "secrets": [],
                "identity_fabric": {},
            }
            manifest_path = recon_dir / "manifest.json"
            manifest_path.write_text(json.dumps(m1), encoding="utf-8")
            surf_out = run_cmd([sys.executable, "-m", "cbh.cli", "surface", "synthetic.invalid", "--manifest", str(manifest_path)], env=cbh_env).stdout
            assert "admin.synthetic.invalid" in surf_out
            run_cmd([sys.executable, "-m", "cbh.cli", "diff", "synthetic.invalid", "--manifest", str(manifest_path)], env=cbh_env)

            admin_status["code"] = 200
            m2 = {
                **m1,
                "generated_at": "2026-12-02T00:00:00Z",
                "assets": [
                    {**m1["assets"][0], "status": 200, "tech": ["nginx", "next.js"]},
                    {"host": "api.synthetic.invalid", "ips": ["127.0.0.1"], "url": "https://api.synthetic.invalid/graphql", "status": 200, "server": "node", "title": "GraphQL", "tech": ["graphql"]},
                ],
                "ranked_surface": m1["ranked_surface"] + [
                    {"priority": "P1", "host": "api.synthetic.invalid", "url": "https://api.synthetic.invalid/graphql", "bug_classes": ["hunt-graphql"], "rationale": "graphql"}
                ],
            }
            manifest_path.write_text(json.dumps(m2), encoding="utf-8")
            diff_out = run_cmd([sys.executable, "-m", "cbh.cli", "diff", "synthetic.invalid", "--manifest", str(manifest_path)], env=cbh_env).stdout
            reg_md = (recon_dir / "REGRESSION.md").read_text(encoding="utf-8")
            assert "403" in reg_md and "200" in reg_md and "api.synthetic.invalid" in reg_md, diff_out

            # 4. `cbh classify`, `cbh triage` (PASS + KILL), `cbh report` (H1 + Bugcrowd)
            cls_out = run_cmd(
                [sys.executable, "-m", "cbh.cli", "classify", f"http://127.0.0.1:{in_port}/api/users?id=1&next=https://evil.invalid"],
                env=cbh_env,
            ).stdout
            assert "hunt-idor" in cls_out and "hunt-ssrf" in cls_out, cls_out

            good_finding = root / "good.md"
            good_finding.write_text(
                "# IDOR in /api/v1/orders\n"
                "- Target: http://synthetic.invalid (in scope)\n"
                "- Severity: high (impact: critical cross-account PII leak)\n"
                "- Attacker: low-priv session\n"
                "- Not duplicate: novel report verified against H1 disclosures\n"
                "- Proof: GET /api/v1/orders?id=2 HTTP/1.1\n"
                "- Evidence: leaked email and billing address for another user\n",
                encoding="utf-8",
            )
            triage_pass = run_cmd([sys.executable, "-m", "cbh.cli", "triage", str(good_finding)], env=cbh_env).stdout
            assert "PASS" in triage_pass, triage_pass

            bad_finding = root / "bad.md"
            bad_finding.write_text("# Missing X-Frame-Options header\nLooks theoretically interesting.\n", encoding="utf-8")
            triage_kill = run_cmd([sys.executable, "-m", "cbh.cli", "triage", str(bad_finding)], env=cbh_env, check=False)
            assert triage_kill.returncode != 0 and "KILL" in triage_kill.stdout, triage_kill.stdout

            report_out = root / "h1_draft.md"
            run_cmd([sys.executable, "-m", "cbh.cli", "report", str(good_finding), "--platform", "h1", "--out", "h1_draft.md"], cwd=root, env=cbh_env)
            assert report_out.is_file() and "IDOR" in report_out.read_text(encoding="utf-8")
            bc_out = root / "bc_draft.md"
            run_cmd([sys.executable, "-m", "cbh.cli", "report", str(good_finding), "--platform", "bugcrowd", "--out", "bc_draft.md"], cwd=root, env=cbh_env)
            assert bc_out.is_file() and "VRT" in bc_out.read_text(encoding="utf-8")

            # 5. Deterministic engine mock flow & eval harness sanity (fp_app loopback)
            mem_dir = root / "memory"
            run_cmd(
                [sys.executable, str(REPO / "engine" / "engine.py"), "--scope", str(REPO / "engine" / "engagement.example.json"), "--base", str(root), "--mock", "--hunt"],
                env={**cbh_env, "BUGHUNTER_MEMORY_DIR": str(mem_dir)},
            )
            assert (root / ".mock" / "demo-local" / "arsenal.md").is_file()
            assert (root / ".mock" / "demo-local" / "report.md").is_file()
            run_cmd([sys.executable, str(REPO / "eval" / "oracle_portswigger.py")], env=cbh_env)
            run_cmd([sys.executable, str(REPO / "eval" / "test_harness.py")], env=cbh_env)

            # 6. Target scaffold (`hunt.ps1` / `hunt.sh`) + path-traversal block
            hunt_base = root / "Targets"
            if os.name == "nt":
                ps = shutil.which("pwsh") or "powershell"
                run_cmd([
                    ps, "-NoProfile", "-Command",
                    f"$global:LASTEXITCODE = 0; $env:HUNT_BASE='{hunt_base}'; . '{REPO / 'scripts' / 'hunt.ps1'}'; hunt acme.verify '{manifest_path}'; if ($LASTEXITCODE -ne 0) {{ exit 1 }}; hunt '../evil' 2>$null; if ($LASTEXITCODE -eq 0) {{ exit 2 }}; $global:LASTEXITCODE = 0",
                ])
            else:
                run_cmd(
                    ["bash", str(REPO / "scripts" / "hunt.sh"), "acme.verify", str(manifest_path)],
                    env={**cbh_env, "HUNT_BASE": str(hunt_base)},
                )
                bad_hunt = run_cmd(
                    ["bash", str(REPO / "scripts" / "hunt.sh"), "../evil"],
                    env={**cbh_env, "HUNT_BASE": str(hunt_base)},
                    check=False,
                )
                assert bad_hunt.returncode != 0
            assert (hunt_base / "acme.verify" / "AGENTS.md").is_file()
            assert (hunt_base / "acme.verify" / "scope.md").is_file()
            assert not (root / "evil").exists()

            return {
                "recon_platform_findings": recon_data["plat"],
                "recon_openapi_findings": recon_data["api"],
                "oos_decoy_hits": len(oos_hits),
                "diff_detected_flip": True,
                "triage_pass": True,
                "triage_kill_missing_headers": True,
                "engine_mock_hunt": True,
                "eval_harness_sanity": True,
                "scaffold_created_and_traversal_blocked": True,
            }
    finally:
        in_srv.shutdown()
        in_srv.server_close()
        oos_srv.shutdown()
        oos_srv.server_close()


def verify_live_agy() -> dict:
    agy_bin = shutil.which("agy")
    assert agy_bin, "--live-agy requires `agy` on PATH"
    prompt = "Reply with strictly the word READY and list the names of your two subagents (hunt-worker and triage-validator)."
    res = run_cmd([agy_bin, "--agent", "bughunter", "-p", prompt, "--output-format", "json", "--disable-slash-commands", "--print-timeout", "60s"], timeout=75)
    payload = json.loads(res.stdout)
    assert payload.get("status") == "SUCCESS", payload
    return {
        "status": payload.get("status"),
        "duration_seconds": payload.get("duration_seconds"),
        "num_turns": payload.get("num_turns"),
        "has_response": bool((payload.get("response") or "").strip()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validate-installed", action="store_true", help="also validate installed ~/.gemini/config/plugins/bughunter via `agy`")
    ap.add_argument("--h1-online", action="store_true", help="run read-only live HackerOne public GraphQL check through MCP server")
    ap.add_argument("--live-agy", action="store_true", help="invoke headless `agy --agent bughunter -p` verification")
    args = ap.parse_args()

    t0 = time.monotonic()
    summary = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "bundle": verify_bundle_integrity(args.validate_installed),
        "hackerone_mcp": verify_hackerone_mcp(args.h1_online),
        "loopback_workflow": verify_loopback_workflow(),
    }
    if args.live_agy:
        summary["live_agy"] = verify_live_agy()
    summary["elapsed_s"] = round(time.monotonic() - t0, 2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
