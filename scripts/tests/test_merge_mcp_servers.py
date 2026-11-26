#!/usr/bin/env python3
"""Behavior tests for scripts/merge_mcp_servers.py."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "merge_mcp_servers.py"


class MergeMcpServersTests(unittest.TestCase):
    """WHEN declared MCP servers are merged into a runtime-owned harness config."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "desired.json"
        self.target = self.root / "live.json"

    def merge(self, desired: str) -> subprocess.CompletedProcess[str]:
        self.src.write_text(desired)
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.src), str(self.target)], capture_output=True, text=True
        )

    def test_SHOULD_reject_invalid_documents_without_writing_live_bytes(self) -> None:
        valid = '{"mcpServers":{"declared":{"command":"safe"}}}'
        cases = list(itertools.product(('{"runtime_state":"preserve",', "[]", '{"mcpServers":[]}'), (False, True))) + [
            ("", True),
            ("   \n", True),
        ]
        for invalid, source_invalid in cases:
            with self.subTest(invalid=invalid, source_invalid=source_invalid):
                current = valid if source_invalid else invalid
                self.target.write_text(current)
                result = self.merge(invalid if source_invalid else valid)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.target.read_text(), current)
                self.assertIn("Error:", result.stderr)

    def test_SHOULD_bootstrap_missing_or_empty_targets_as_private_files(self) -> None:
        for servers, current in itertools.product(({}, {"declared": {"command": "safe"}}), (None, "")):
            with self.subTest(servers=servers, current=current):
                self.target.unlink(missing_ok=True)
                if current is not None:
                    self.target.write_text(current)
                    self.target.chmod(0o600)
                old = os.umask(0o022)
                try:
                    result = self.merge(json.dumps({"mcpServers": servers}))
                finally:
                    os.umask(old)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(self.target.read_text()), {"mcpServers": servers})
                self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)

    def test_SHOULD_keep_runtime_keys_mode_and_symlink_and_skip_an_identical_rewrite(self) -> None:
        real = self.root / "real.json"
        real.write_text('{"runtime_state":{"nested":"preserve"},"mcpServers":{"retired":{"command":"old"}}}')
        real.chmod(0o640)
        self.target.symlink_to(real)
        desired = '{"mcpServers":{"declared":{"command":"safe"}}}'

        self.assertEqual(self.merge(desired).returncode, 0)

        self.assertTrue(self.target.is_symlink())
        self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        self.assertEqual(
            json.loads(real.read_text()),
            {"runtime_state": {"nested": "preserve"}, "mcpServers": {"declared": {"command": "safe"}}},
        )
        before = (real.read_bytes(), real.stat().st_mtime_ns)
        self.merge(desired)
        self.assertEqual((real.read_bytes(), real.stat().st_mtime_ns), before)


if __name__ == "__main__":
    unittest.main()
