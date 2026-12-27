"""Offline regressions for the repository quality gate."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check_boundaries as rules


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.crates = [
            {"name": name, "manifest_path": rules.ROOT / "Cargo.toml",
             "dependencies": []}
            for name in rules.MEMBERS
        ]

    def check_edge(self, owner, dep):
        for crate in self.crates:
            crate["dependencies"] = [dep] if crate["name"] == owner else []
        return list(rules.violations(rules.ROOT, self.crates))

    def test_private_and_inverted_edges(self):
        for name in ["factus-mcp", "factus-client", "factus-mcp-pro", "pro-auth", "ia-os"]:
            with self.subTest(name=name):
                self.assertTrue(self.check_edge("factus-demo", {"name": name, "rename": "alias"}))
        self.assertTrue(self.check_edge("factus-demo", {"name": "other", "path": "../other"}))
        self.assertFalse(self.check_edge("factus-demo", {"name": "serde"}))

    def test_workspace_alias_on_another_target(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Cargo.toml").write_text("""
[package]
name = "factus-demo"
version = "0.0.0"
edition = "2024"
[lib]
path = "unused.rs"
[workspace.dependencies]
alias = { package = "factus-mcp", version = "1" }
[target.'cfg(unix)'.build-dependencies]
alias.workspace = true
""", encoding="utf-8")
            dep, = rules.packages(root)[0]["dependencies"]
            self.assertEqual(dep["rename"], "alias")
            self.assertEqual(dep["name"], "factus-mcp")
            self.assertTrue(self.check_edge("factus-demo", dep))


if __name__ == "__main__":
    unittest.main()
