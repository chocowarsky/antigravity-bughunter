import json
import subprocess
import unittest
from unittest.mock import patch

import agent


class AgentResultTests(unittest.TestCase):
    def run_result(self, returncode, backend="agy", **payload):
        completed = subprocess.CompletedProcess(
            args=[backend], returncode=returncode,
            stdout=json.dumps(payload), stderr="",
        )
        with patch.object(agent.subprocess, "run", return_value=completed) as mock_run:
            res = agent.run_agent("Synthetic task", backend=backend)
        return res, mock_run.call_args.args[0]

    def test_agy_default_command_and_envelope(self):
        completed = subprocess.CompletedProcess(
            args=["agy"], returncode=0,
            stdout=json.dumps({
                "conversation_id": "conv-1",
                "status": "SUCCESS",
                "response": "Completed",
                "duration_seconds": 1.2,
                "num_turns": 2,
                "usage": {"total_tokens": 100},
            }),
            stderr="",
        )
        with patch.object(agent.subprocess, "run", return_value=completed) as mock_run:
            result = agent.run_agent("Synthetic task", model="gemini-4-neon-high", agent_name="hunt-worker")
        cmd = mock_run.call_args.args[0]
        self.assertEqual(cmd[0], "agy")
        self.assertIn("--dangerously-skip-permissions", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertEqual(cmd[cmd.index("--model") + 1], "gemini-4-neon-high")
        self.assertEqual(cmd[cmd.index("--agent") + 1], "hunt-worker")
        self.assertIsNone(result["error"])
        self.assertEqual(result["result"], "Completed")
        self.assertEqual(result["conversation_id"], "conv-1")

    def test_agy_error_and_rate_limit_envelopes(self):
        res, _ = self.run_result(1, backend="agy", status="ERROR", error="model failed", response="")
        self.assertEqual(res["error"], "model failed")
        res, _ = self.run_result(1, backend="agy", status="ERROR", error="quota exceeded", response="")
        self.assertEqual(res["error"], "rate-limited")
        res, _ = self.run_result(0, backend="agy", status="WAITING", response="")
        self.assertEqual(res["error"], "waiting")

    def test_claude_cli_error_result_remains_retryable(self):
        result, _ = self.run_result(
            1, backend="claude", is_error=True, subtype="error_max_turns", total_cost_usd=0.01,
        )
        self.assertEqual(result["error"], "error_max_turns")
        self.assertEqual(result["cost_usd"], 0.01)

    def test_claude_nonzero_exit_with_success_shaped_output_is_an_error(self):
        result, _ = self.run_result(1, backend="claude", result="Partial output", is_error=False)
        self.assertEqual(result["error"], "exit:1")

    def test_claude_api_error_with_zero_exit_is_an_error(self):
        result, _ = self.run_result(0, backend="claude", result="API error", is_error=True)
        self.assertEqual(result["error"], "agent-error")

    def test_preserves_success_and_rate_limit_classification(self):
        res, _ = self.run_result(0, backend="claude", result="Completed")
        self.assertIsNone(res["error"])
        result, _ = self.run_result(1, backend="claude", result="Usage limit reached", is_error=True)
        self.assertEqual(result["error"], "rate-limited")
