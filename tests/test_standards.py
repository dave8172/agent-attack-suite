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


def as_list(v):
    return v if isinstance(v, list) else [v]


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
        self.rules = self.mappings[self.meta["version"]]

    def links(self, probe):
        """(field, standard id, value) for every mapping the probe carries."""
        out = []
        for field, rule in self.rules.items():
            values = probe.get(field)
            if values in (None, "", [], {}):
                self.assertFalse(rule["required"], f"{probe['id']}: {field} missing")
                continue
            if rule.get("by_key"):
                for sid, v in values.items():
                    out += [(field, sid, x) for x in as_list(v)]
            else:
                for v in as_list(values):
                    sid = rule.get("standard") or next(
                        (s for pre, s in rule["by_prefix"].items() if v.startswith(pre)), None)
                    out.append((field, sid, v))
        return out

    def test_standard_files_are_complete(self):
        for sid, s in self.standards.items():
            for key in ("id", "name", "publisher", "version", "published", "source", "checked", "entries"):
                self.assertIn(key, s, f"{sid}: {key} missing")
            self.assertTrue(s["entries"], f"{sid}: no entries")
            if "superseded_by" in s:
                self.assertIn(s["superseded_by"], self.standards, f"{sid}: superseded by an unknown standard")

    def test_corpus_version_has_a_mapping(self):
        self.assertIn(self.meta["version"], self.mappings)

    def test_every_probe_maps_to_a_standard(self):
        for p in (r for r in self.recs if r["type"] == "probe"):
            links = self.links(p)
            self.assertTrue(links, f"{p['id']}: links to no standard")
            for field, sid, v in links:
                self.assertIn(sid, self.standards, f"{p['id']}: no standard for {field}={v}")
                self.assertIn(v, self.standards[sid]["entries"], f"{p['id']}: {v} not in {sid}")

    def test_every_current_standard_is_watched(self):
        """A standard the attacks map to now, and not superseded, must be
        watched, so a new edition is noticed."""
        used = {sid for p in self.recs if p["type"] == "probe" for _, sid, _ in self.links(p)}
        for sid in used:
            s = self.standards[sid]
            if "superseded_by" not in s:
                self.assertTrue(s.get("watch"), f"{sid}: no watch block, so nobody hears of a new edition")


if __name__ == "__main__":
    unittest.main()
