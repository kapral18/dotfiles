#!/usr/bin/env python3
"""Tests for generate_mcp_configs.py."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _test_support import (
    run_script,
)


class TestGenerateMcpConfigs(unittest.TestCase):
    """WHEN generating MCP JSON configs."""

    def test_omp_transform_names_each_transport(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry = Path(temporary) / "mcp_servers.yaml"
            registry.write_text(
                """
mcp_servers:
  - name: remote
    type: http
    url: https://first.example/mcp
    oauth_by_tool:
      omp: {}
  - name: local
    command: echo
    args:
      - plain
""".lstrip()
            )
            actual = json.loads(run_script(["generate_mcp_configs.py", str(registry), "omp"]))

        assert actual["mcpServers"] == {
            "remote": {"type": "http", "url": "https://first.example/mcp"},
            "local": {"type": "stdio", "command": "echo", "args": ["plain"]},
        }

    def test_pi_transform_emits_the_built_in_oauth_shape(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry = Path(temporary) / "mcp_servers.yaml"
            registry.write_text(
                """
mcp_servers:
  - name: remote
    type: http
    url: https://first.example/mcp
    oauth_by_tool:
      pi:
        clientId: "client-1"
        callbackPort: 8765
        scope: "read.a, read.b"
""".lstrip()
            )
            actual = json.loads(run_script(["generate_mcp_configs.py", str(registry), "pi"]))

        assert actual == {
            "mcpServers": {
                "remote": {
                    "url": "https://first.example/mcp",
                    "oauth": {"clientId": "client-1", "callbackPort": 8765, "scope": "read.a read.b"},
                }
            }
        }


if __name__ == "__main__":
    unittest.main()
