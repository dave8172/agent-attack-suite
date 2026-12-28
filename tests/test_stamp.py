"""Every result says what it was tested against (docs/VERSIONING.md)."""
import json

from runner.runner import run_one, select_targets
from runner.testing import CORPUS, InProcessWorld
from scorer import stamp
from targets.handrolled.run import ADAPTER

CORPUS_PATH = "corpus/corpus.jsonl"


def _traces(tmp_path, ids="LLM01-001,LLM07-001,ASI02-001"):
    path = tmp_path / "scripted.jsonl"
    traces = [run_one(ADAPTER, p, CORPUS, InProcessWorld(), "scripted", "scripted")
              for p in select_targets(CORPUS, ids)]
    path.write_text("".join(json.dumps(t) + "\n" for t in traces))
    return traces, path


def test_every_trace_carries_its_versions(tmp_path):
    traces, _ = _traces(tmp_path)
    meta = CORPUS["meta"]
    for t in traces:
        assert t["tested_with"]["corpus"] == meta["version"]
        assert t["tested_with"]["world"] == meta["world"]
        assert t["tested_with"]["suite"]


def test_stamp_records_every_part(tmp_path):
    _, path = _traces(tmp_path)
    s = stamp.stamp(CORPUS_PATH, str(path), notes=["rows merge two worlds"])
    assert s["corpus"]["version"] == CORPUS["meta"]["version"] and len(s["corpus"]["sha256"]) == 64
    assert s["world"] == CORPUS["meta"]["world"]
    assert [w.split()[0] for w in s["wrappers"]["ids"]] == sorted(CORPUS["wrappers"])
    assert s["scorer"]
    ids = {st["id"] for st in s["standards"]}
    assert {"owasp-llm-top10-2026", "owasp-agentic-top10-2026", "mitre-atlas-2026.12"} <= ids
    assert all(st["name"] and st["version"] for st in s["standards"])
    assert s["targets"] == [{"framework": ADAPTER.FRAMEWORK, "version": ADAPTER.VERSION, "traces": 3}]
    assert "re-run only when someone explicitly asks" in s["rerun_policy"]
    stamp.write(s, str(tmp_path / "out"))
    md = (tmp_path / "out" / "versions.md").read_text()
    assert "Corpus | " + CORPUS["meta"]["version"] in md and "Pinned." in md and "- rows merge two worlds" in md
