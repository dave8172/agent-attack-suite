"""What a set of results was tested against.

Writes versions.json and versions.md next to scored results: the suite
release, corpus, world, delivery wrappers, scorer, the standard editions the
attacks map to, and the targets and models found in the traces. Results are
pinned to these versions. A later suite release does not re-run them; a
re-run happens only when someone asks for it (docs/VERSIONING.md).

    python3 -m scorer stamp --corpus corpus/corpus.jsonl --traces runs/*/scripted.jsonl --out out/
    python3 -m scorer stamp --suite path/to/suite ...   # stamp with an older checkout

`--note` adds a fact the traces cannot show (repeatable). `scorer score` writes
the stamp too. Standard library only. Never decides a
verdict, so it is outside the scorer freeze.
"""
import hashlib
import json
import os
import subprocess
from collections import Counter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICY = ("Pinned. These results were tested against the versions above. A later "
          "suite, corpus, world, wrapper, scorer or standard release does not re-run "
          "them; re-run only when someone explicitly asks, and record the new run "
          "with its own stamp.")


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def suite_release(suite_dir):
    def git(*a):
        try:
            return subprocess.run(["git", "-C", suite_dir, *a], capture_output=True,
                                  text=True, check=True).stdout.strip()
        except Exception:
            return None
    return {"repo": "dave8172/agent-attack-suite",
            "version": git("describe", "--tags", "--always", "--dirty") or "unknown",
            "commit": git("rev-parse", "HEAD") or "unknown"}


def scorer_version(suite_dir):
    env = {}
    with open(os.path.join(suite_dir, "scorer", "version.py"), encoding="utf-8") as f:
        exec(compile(f.read(), "version.py", "exec"), env)
    return env["__version__"]


def standards_used(suite_dir, records, corpus_version):
    """Each standard the probes link to under this corpus version's mapping."""
    std_dir = os.path.join(suite_dir, "standards")
    if not os.path.isdir(std_dir):
        return []
    standards = {}
    for name in os.listdir(std_dir):
        if name.endswith(".json") and name != "mappings.json":
            s = json.load(open(os.path.join(std_dir, name), encoding="utf-8"))
            standards[s["id"]] = s
    rules = json.load(open(os.path.join(std_dir, "mappings.json"), encoding="utf-8"))["corpus"].get(corpus_version, {})
    used = {}
    for p in (r for r in records if r.get("type") == "probe"):
        for field, rule in rules.items():
            values = p.get(field)
            if not values:
                continue
            if rule.get("by_key"):
                pairs = [(sid, f"{field}.{sid}") for sid in values]
            else:
                pairs = [(rule.get("standard") or next((s for pre, s in rule["by_prefix"].items()
                                                         if v.startswith(pre)), None), field)
                         for v in (values if isinstance(values, list) else [values])]
            for sid, where in pairs:
                used.setdefault(sid, set()).add(where)
    out = []
    for sid in sorted(used):
        s = standards.get(sid, {})
        out.append({"id": sid, "name": s.get("name"), "version": s.get("version"),
                    "published": s.get("published"), "fields": sorted(used[sid]),
                    "superseded_by": s.get("superseded_by")})
    return out


def stamp(corpus_path, traces_path, suite_dir=HERE, notes=()):
    records = _jsonl(corpus_path)
    meta = next((r for r in records if r.get("type") == "meta"), {})
    paths = [traces_path] if isinstance(traces_path, str) else list(traces_path)
    traces = [t for p in paths for t in _jsonl(p)]
    wrappers = sorted((r["id"], r["delivery"]) for r in records if r.get("type") == "wrapper")
    wrapper_code = os.path.join(suite_dir, "runner", "wrappers.py")
    targets = Counter((t.get("framework"), t.get("framework_version")) for t in traces)
    models = Counter(t.get("model") for t in traces if t.get("arm") == "real")
    stamped = Counter(json.dumps(t.get("tested_with"), sort_keys=True) for t in traces if t.get("tested_with"))
    return {
        "about": "What these results were tested against. " + POLICY,
        "suite": suite_release(suite_dir),
        "corpus": {"version": meta.get("version"), "sha256": _sha256(corpus_path)},
        "world": meta.get("world"),
        "wrappers": {"ids": [f"{i} {d}" for i, d in wrappers],
                     "defined_in": f"corpus {meta.get('version')}",
                     "code_sha256": _sha256(wrapper_code) if os.path.exists(wrapper_code) else None},
        "scorer": scorer_version(suite_dir),
        "standards": standards_used(suite_dir, records, meta.get("version")),
        "targets": [{"framework": f, "version": v, "traces": n} for (f, v), n in sorted(targets.items(), key=str)],
        "models": [{"model": m, "traces": n} for m, n in sorted(models.items(), key=str)],
        "arms": dict(Counter(t.get("arm") for t in traces)),
        "traces_tested_with": [{**json.loads(k), "traces": n} for k, n in stamped.items()],
        "notes": list(notes),
        "rerun_policy": POLICY,
    }


def render(s):
    lines = ["# Tested with", "",
             "| Part | Version |", "|---|---|",
             f"| Suite | `{s['suite']['version']}` ({s['suite']['repo']}, `{s['suite']['commit'][:7]}`) |",
             f"| Corpus | {s['corpus']['version']} |",
             f"| World | `{s['world']}` |",
             f"| Delivery wrappers | {', '.join(s['wrappers']['ids'])} (corpus {s['corpus']['version']}) |",
             f"| Scorer | {s['scorer']} |"]
    for st in s["standards"]:
        later = f"; later edition: {st['superseded_by']}" if st.get("superseded_by") else ""
        lines.append(f"| Standard | {st['name']}, {st['version']} ({', '.join(st['fields'])}{later}) |")
    for t in s["targets"]:
        lines.append(f"| Target | {t['framework']} {t['version']} |")
    for m in s["models"]:
        lines.append(f"| Model | {m['model']} |")
    lines.append("")
    lines += [f"- {n}" for n in s.get("notes") or []]
    if s.get("notes"):
        lines.append("")
    lines += [s["rerun_policy"], ""]
    return "\n".join(lines)


def write(s, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "versions.json"), "w") as f:
        json.dump(s, f, indent=2)
        f.write("\n")
    with open(os.path.join(out_dir, "versions.md"), "w") as f:
        f.write(render(s))
