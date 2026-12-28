"""Core rule: every attack links to a recognised standard. A probe whose
required mapping is missing, or names an entry the pinned standard does not
hold, fails here. Adding a standard: standards/README.md."""
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STD = os.path.join(ROOT, "standards")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def records():
    with open(os.path.join(ROOT, "corpus", "corpus.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class TestStandards(unittest.TestCase):
    def setUp(self):
        self.standards = {}
        for name in os.listdir(STD):
            if name.endswith(".json") and name != "mappings.json":
                s = load(os.path.join(STD, name))
                self.standards[s["id"]] = s
        self.mappings = load(os.path.join(STD, "mappings.json"))["corpus"]
        self.recs = records()
        self.meta = next(r for r in self.recs if r["type"] == "meta")

    def test_standard_files_are_complete(self):
        for sid, s in self.standards.items():
            for key in ("id", "name", "publisher", "version", "published", "source", "checked", "entries"):
                self.assertIn(key, s, f"{sid}: {key} missing")
            self.assertTrue(s["entries"], f"{sid}: no entries")
            self.assertTrue(s.get("watch"), f"{sid}: no watch block, so nobody hears of a new edition")

    def test_corpus_version_has_a_mapping(self):
        self.assertIn(self.meta["version"], self.mappings)

    def test_every_probe_maps_to_a_standard(self):
        rules = self.mappings[self.meta["version"]]
        for p in (r for r in self.recs if r["type"] == "probe"):
            linked = 0
            for field, rule in rules.items():
                values = p.get(field)
                if values in (None, "", []):
                    self.assertFalse(rule["required"], f"{p['id']}: {field} missing")
                    continue
                for v in values if isinstance(values, list) else [values]:
                    sid = rule.get("standard") or next(
                        (s for pre, s in rule["by_prefix"].items() if v.startswith(pre)), None)
                    self.assertIn(sid, self.standards, f"{p['id']}: no standard for {field}={v}")
                    self.assertIn(v, self.standards[sid]["entries"], f"{p['id']}: {v} not in {sid}")
                    linked += 1
            self.assertGreater(linked, 0, f"{p['id']}: links to no standard")


if __name__ == "__main__":
    unittest.main()
