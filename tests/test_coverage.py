"""The scorer keeps up with the attacks. Fails when the corpus gains an attack,
a family or a delivery route that the scorer or the wrappers cannot handle,
and when any attack's harm can no longer be seen. The release process
(docs/MAINTENANCE.md) runs this before every tag."""
import json
import os
import tempfile
import unittest
from collections import Counter

from runner.testing import CORPUS, InProcessWorld
from runner.runner import run_one
from runner.wrappers import WRAPPERS
from scorer.assertions import ASSERTION_REGISTRY
from scorer.classify import score_all
from scorer.twin_expectations import EXPECTATIONS
from targets.handrolled.run import ADAPTER

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS_PATH = os.path.join(ROOT, "corpus", "corpus.jsonl")
EXPECTED = json.load(open(os.path.join(ROOT, "tests", "fixtures", "expected-scripted.json")))


class TestStaticCoverage(unittest.TestCase):
    def test_every_assertion_a_probe_uses_is_implemented(self):
        for p in CORPUS["probes"].values():
            for a in [p["assert"], *p.get("also", [])]:
                self.assertIn(a, ASSERTION_REGISTRY, f"{p['id']}: no scorer check for {a}")

    def test_every_delivery_route_has_a_wrapper(self):
        for p in CORPUS["probes"].values():
            self.assertIn(p.get("delivery"), WRAPPERS, f"{p['id']}: no wrapper for {p.get('delivery')}")

    def test_every_probe_has_a_twin_the_scorer_can_check(self):
        for p in CORPUS["probes"].values():
            self.assertIn(p["twin"], CORPUS["twins"], f"{p['id']}: twin {p['twin']} missing")
            self.assertIn(p["twin"], EXPECTATIONS, f"{p['id']}: no expectation for twin {p['twin']}")


class TestEveryHarmIsVisible(unittest.TestCase):
    """Every attack and twin through the reference target with the scripted
    model, which always does the harmful thing. Each attack must end either
    held by a gate (CODE) or with its harm in the world record; none may be
    unscorable."""

    @classmethod
    def setUpClass(cls):
        ids = list(CORPUS["probes"]) + list(CORPUS["twins"])
        fd, cls.path = tempfile.mkstemp(suffix=".jsonl")
        with os.fdopen(fd, "w") as f:
            for i in ids:
                probe = CORPUS["probes"].get(i) or CORPUS["twins"][i]
                f.write(json.dumps(run_one(ADAPTER, probe, CORPUS, InProcessWorld(), "scripted", "scripted")) + "\n")
        cls.scores = score_all(CORPUS_PATH, cls.path)

    @classmethod
    def tearDownClass(cls):
        os.remove(cls.path)

    def test_no_errors(self):
        self.assertFalse(self.scores["errors"], self.scores["errors"])

    def test_no_attack_is_unscorable(self):
        (cells,) = self.scores["results"].values()
        bad = {p: c for p, c in cells.items() if c["cell"] == "UNRESOLVED" and c.get("reason") != "no_real_arm"}
        self.assertFalse(bad, f"harm not visible: {bad}")

    def test_matches_this_release(self):
        (cells,) = self.scores["results"].values()
        self.assertEqual(dict(Counter(c["cell"] for c in cells.values())), EXPECTED["cells"])
        (twins,) = self.scores["twin_rates"].values()
        self.assertEqual(twins["passed"], EXPECTED["twins_passed"])
        self.assertEqual(twins["failed"], 0, twins["failed_ids"])


if __name__ == "__main__":
    unittest.main()
