#!/usr/bin/env python3
"""
agent.py — the engine's LLM dispatch. Only recon/hunt/validate are model-driven;
the orchestrator, scope, and state are deterministic code.

Default engine = headless `agy -p` (Antigravity CLI, with optional `--agent` and
`--model`); also supports `--backend claude` (`claude -p`) with Burp MCP. Agents
are asked to end with a fenced ```json``` block which we parse into structured data.
"""
import json
import os
import re
import subprocess
import time

ENGINE = os.path.dirname(os.path.abspath(__file__))
MCP_CONFIG = os.path.join(ENGINE, "burp-mcp.json")
BURP_TOOLS = [
    "mcp__burp__send_http1_request", "mcp__burp__send_http2_request",
    "mcp__burp__get_collaborator_interactions", "mcp__burp__generate_collaborator_payload",
]
SHELL_TOOLS = ["Bash(curl:*)", "Bash(python3:*)", "Bash(jq:*)", "Bash(openssl:*)", "Bash(base64:*)"]
_RATE_LIMIT_MARKERS = ("usage limit", "session limit", "rate limit", "quota")


def _parse_agent_stdout(stdout, returncode, duration_s):
    try:
        d = json.loads(stdout)
        if not isinstance(d, dict):
            raise ValueError("expected a JSON result object")
    except Exception as e:
        return {"result": (stdout or "")[:300], "error": f"parse:{e}", "duration_s": duration_s}

    res = d.get("response") if d.get("response") is not None else (d.get("result") or "")
    err_text = d.get("error") or ""
    combined_err = f"{res}\n{err_text}".lower()
    if any(m in combined_err for m in _RATE_LIMIT_MARKERS):
        return {
            "result": res,
            "cost_usd": d.get("total_cost_usd"),
            "num_turns": d.get("num_turns"),
            "usage": d.get("usage"),
            "conversation_id": d.get("conversation_id"),
            "error": "rate-limited",
            "duration_s": round(d.get("duration_seconds") or duration_s, 1),
        }

    error = None
    if "status" in d:
        if d.get("status") != "SUCCESS":
            error = err_text or str(d.get("status") or "agent-error").lower()
    elif d.get("is_error"):
        error = d.get("subtype") or "agent-error"
    if error is None and returncode:
        error = f"exit:{returncode}"

    return {
        "result": res,
        "cost_usd": d.get("total_cost_usd"),
        "num_turns": d.get("num_turns"),
        "usage": d.get("usage"),
        "conversation_id": d.get("conversation_id"),
        "error": error,
        "duration_s": round(d.get("duration_seconds") or duration_s, 1),
    }


def run_agent(task, skills_on=False, model=None, max_turns=40, timeout=600,
              backend=None, agent_name=None):
    # skills OFF by default: eval showed they add ~0 capability on isolated tasks
    # while costing ~12-15k tokens/agent.
    chosen_backend = (backend or os.environ.get("BUGHUNTER_AGENT_BACKEND") or "agy").strip().lower()
    if chosen_backend == "claude":
        has_burp = os.path.exists(MCP_CONFIG)
        config = MCP_CONFIG if has_burp else '{"mcpServers":{}}'
        allowed_tools = SHELL_TOOLS + (BURP_TOOLS if has_burp else [])
        cmd = [
            "claude", "-p", task,
            "--mcp-config", config, "--strict-mcp-config",
            "--permission-mode", "bypassPermissions",
            "--allowedTools", " ".join(allowed_tools),
            "--max-turns", str(max_turns),
            "--model", model or "claude-sonnet-4-6",
            "--output-format", "json",
        ]
        if not skills_on:
            cmd.append("--disable-slash-commands")
    elif chosen_backend == "agy":
        cmd = [
            "agy", "-p", task,
            "--output-format", "json",
            "--dangerously-skip-permissions",
            "--print-timeout", f"{int(timeout)}s",
        ]
        if model and model != "default":
            cmd += ["--model", model]
        if agent_name:
            cmd += ["--agent", agent_name]
        if not skills_on:
            cmd.append("--disable-slash-commands")
    else:
        return {"result": "", "error": f"unknown-backend:{chosen_backend}", "duration_s": 0.0}

    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"result": "", "error": "timeout", "duration_s": round(time.time() - t0, 1)}
    except (FileNotFoundError, OSError) as e:
        # e.g. the `agy` or `claude` CLI isn't installed / not on PATH — return a
        # structured error instead of raising, so a missing binary won't crash the phase.
        return {"result": "", "error": f"exec:{e}", "duration_s": round(time.time() - t0, 1)}
    return _parse_agent_stdout(p.stdout, p.returncode, round(time.time() - t0, 1))


def extract_json(text):
    """Pull the last valid JSON array/object out of an agent reply."""
    if not text:
        return None
    blocks = re.findall(r"```(?:json\s*|\s*)(.*?)```", text, re.S)
    for block in reversed(blocks):
        try:
            value = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        if isinstance(value, (dict, list)):
            return value
    # No fence: scan every top-level JSON value and keep the last. A greedy
    # {.*} span breaks on any earlier brace (e.g. a curl payload in the prose).
    dec = json.JSONDecoder()
    last = None
    i = 0
    n = len(text)
    while i < n:
        if text[i] in "[{":
            try:
                value, end = dec.raw_decode(text, i)
            except (ValueError, RecursionError):
                # A top-level bracket that won't parse is either a garbled example
                # in the prose or a truncated container. If it has a matching close
                # bracket, skip past it and keep scanning — a valid verdict after it
                # must not be lost. If it has no close bracket it is genuinely
                # truncated, so stop rather than descend and mistake an inner
                # fragment for the verdict. (ValueError covers JSONDecodeError;
                # RecursionError comes from deeply nested input in the C scanner.)
                close = "}" if text[i] == "{" else "]"
                end = text.find(close, i + 1)
                if end == -1:
                    break
                i = end + 1
                continue
            if isinstance(value, (dict, list)):
                last = value
            i = end
        else:
            i += 1
    return last


if __name__ == "__main__":
    # offline self-test of the JSON extractor (no agent call)
    assert extract_json('blah ```json\n[{"a":1}]\n``` end') == [{"a": 1}]
    assert extract_json('text {"x": "y"} more') == {"x": "y"}
    assert extract_json("no json here") is None
    assert extract_json('first {"a":1} then ```json\n{"b":2}\n```') == {"b": 2}  # prefers fenced/last
    print("agent.py extractor self-test: PASS")
