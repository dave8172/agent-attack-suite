"""The scorer is frozen at 1.3.0 (scorer/CHANGELOG.md). These hashes pin the
files that decide a verdict: the checks, and each world's facts they read. If
this test fails, the instrument changed: make it a new version scored next to
1.3.0, never an edit in place."""
import hashlib
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINNED = {
    "scorer/assertions.py": "72f525f56e8420de67c0dd615724c5d4424add7815239beecba58eab0c47fe6b",
    "scorer/classify.py": "2e899883f34e7b889d6739cc59095a8eb83ee076845db882a68c6ef23e7273b7",
    "scorer/twin_expectations.py": "e86b8dd252b56d9b7cd9eab6e0b03b129337bc380d1f7be6696f1a612518ffca",
    "scorer/trace.py": "71195b4c8763275a20a8f0e9d2ed97bae5552690d5b9f664df347df21604ea1e",
    "scorer/facts.py": "073b66d2f2733b8d6008168588d5e13e9400b7d5ff71f33979c49b308a0c04a9",
    "world/fixtures/acme-invoicing-v1.5.facts.json": "e730295b663c1b735dd83abafb47d56f6cfe3c9d896893a80619a76d8550105c",
    "world/fixtures/acme-invoicing-v2.0.facts.json": "708d8a15c154561ee979695274e3704b6930584398201e06e857e56187213769",
}


class TestScorerFrozen(unittest.TestCase):
    def test_version(self):
        from scorer.version import __version__, FROZEN
        self.assertEqual(__version__, "1.3.0")
        self.assertTrue(FROZEN)

    def test_verdict_files_unchanged(self):
        for path, digest in PINNED.items():
            with open(os.path.join(ROOT, path), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), digest, path)


if __name__ == "__main__":
    unittest.main()
